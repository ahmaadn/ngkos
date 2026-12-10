package migrations

import (
	"context"
	"database/sql"
	"testing"

	"github.com/pressly/goose/v3"
	_ "modernc.org/sqlite"
	_ "turso.tech/database/tursogo"
)

func TestMigrationsUpDownAndSeed(t *testing.T) {
	for _, tc := range []struct {
		name   string
		driver string
		dsn    string
	}{
		{name: "turso", driver: "turso", dsn: ":memory:"},
		{name: "sqlite", driver: "sqlite", dsn: ":memory:"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			ctx := context.Background()
			db, err := sql.Open(tc.driver, tc.dsn)
			if err != nil {
				t.Fatalf("sql.Open(%s) error: %v", tc.driver, err)
			}
			defer db.Close()

			results, err := Up(ctx, db, goose.WithLogger(goose.NopLogger()))
			if err != nil {
				t.Fatalf("Up() error: %v", err)
			}
			if len(results) != 2 {
				t.Fatalf("applied %d migrations, want 2", len(results))
			}

			ver, err := Version(ctx, db, goose.WithLogger(goose.NopLogger()))
			if err != nil {
				t.Fatalf("Version() error: %v", err)
			}
			if ver != 2 {
				t.Fatalf("db version = %d, want 2", ver)
			}

			statuses, err := Status(ctx, db, goose.WithLogger(goose.NopLogger()))
			if err != nil {
				t.Fatalf("Status() error: %v", err)
			}
			if len(statuses) != 2 {
				t.Fatalf("status len = %d, want 2", len(statuses))
			}

			// Verify default plan group from v2
			var groupName string
			if err := db.QueryRowContext(ctx, `SELECT name FROM plan_groups WHERE name = 'Umum'`).Scan(&groupName); err != nil {
				t.Fatalf("query plan_groups error: %v", err)
			}

			// Verify Seed is idempotent
			if err := Seed(ctx, db); err != nil {
				t.Fatalf("Seed() first call error: %v", err)
			}
			if err := Seed(ctx, db); err != nil {
				t.Fatalf("Seed() second call error: %v", err)
			}

			var accountCount, categoryCount int
			if err := db.QueryRowContext(ctx, `SELECT COUNT(*) FROM accounts`).Scan(&accountCount); err != nil {
				t.Fatalf("count accounts error: %v", err)
			}
			if accountCount != 3 {
				t.Fatalf("accountCount = %d, want 3", accountCount)
			}
			if err := db.QueryRowContext(ctx, `SELECT COUNT(*) FROM categories`).Scan(&categoryCount); err != nil {
				t.Fatalf("count categories error: %v", err)
			}
			if categoryCount != 13 {
				t.Fatalf("categoryCount = %d, want 13", categoryCount)
			}

			// Verify runtime DML, triggers, and views
			if _, err := db.ExecContext(ctx, `INSERT INTO recurring_bills (name, amount, category_id, default_account_id, due_day) VALUES ('Kos', 1000000, 1, 2, 1)`); err != nil {
				t.Fatalf("insert recurring_bills error: %v", err)
			}
			if _, err := db.ExecContext(ctx, `
				INSERT INTO transactions (type, amount, account_id, category_id, note, transaction_date)
				VALUES ('expense', 25000, 1, 2, 'Nasi padang', '2026-12-10');
				INSERT INTO transactions (type, amount, account_id, to_account_id, category_id, note, transaction_date)
				VALUES ('transfer', 50000, 2, 1, NULL, 'Tarik tunai', '2026-12-10');
			`); err != nil {
				t.Fatalf("insert transactions error: %v", err)
			}
			if _, err := db.ExecContext(ctx, `UPDATE transactions SET note = 'Nasi padang + es teh' WHERE id = 1`); err != nil {
				t.Fatalf("update transaction (trigger) error: %v", err)
			}
			if _, err := db.ExecContext(ctx, `INSERT INTO budgets (category_id, month, limit_amount) VALUES (2, '2026-12', 500000)`); err != nil {
				t.Fatalf("insert budgets error: %v", err)
			}
			if _, err := db.ExecContext(ctx, `INSERT INTO plans (group_id, name, min_budget, category_id, account_id) VALUES (1, 'Kursi kerja', 300000, 7, 2)`); err != nil {
				t.Fatalf("insert plans error: %v", err)
			}
			if _, err := db.ExecContext(ctx, `UPDATE plans SET note = 'prioritas' WHERE id = 1`); err != nil {
				t.Fatalf("update plans (trigger) error: %v", err)
			}
			if _, err := db.ExecContext(ctx, `INSERT INTO plan_links (plan_id, title, url, listed_price, is_primary) VALUES (1, 'Tokopedia', 'https://example.com', 350000, 1)`); err != nil {
				t.Fatalf("insert plan_links error: %v", err)
			}

			for _, view := range []string{
				"v_account_balances",
				"v_monthly_summary",
				"v_budget_status",
				"v_plan_groups_summary",
				"v_plans_detail",
			} {
				rows, err := db.QueryContext(ctx, "SELECT * FROM "+view)
				if err != nil {
					t.Fatalf("query view %s error: %v", view, err)
				}
				rows.Close()
			}

			// Verify PRAGMA foreign_keys works and is enforced
			if _, err := db.ExecContext(ctx, `PRAGMA foreign_keys = ON;`); err != nil {
				t.Fatalf("PRAGMA foreign_keys = ON error: %v", err)
			}
			if _, err := db.ExecContext(ctx, `INSERT INTO budgets (category_id, month, limit_amount) VALUES (999, '2026-12', 1000)`); err == nil {
				t.Fatalf("expected foreign key error for non-existent category_id, got nil")
			}

			// Verify single step Down and full DownTo(0), then Up again
			if _, err := Down(ctx, db, goose.WithLogger(goose.NopLogger())); err != nil {
				t.Fatalf("Down() error: %v", err)
			}
			if ver, err := Version(ctx, db, goose.WithLogger(goose.NopLogger())); err != nil || ver != 1 {
				t.Fatalf("Version() after Down = (%d, %v), want 1", ver, err)
			}
			if _, err := DownTo(ctx, db, 0, goose.WithLogger(goose.NopLogger())); err != nil {
				t.Fatalf("DownTo(0) error: %v", err)
			}
			if _, err := Up(ctx, db, goose.WithLogger(goose.NopLogger())); err != nil {
				t.Fatalf("re-apply Up() error: %v", err)
			}
		})
	}
}
