package migrations

import (
	"context"
	"database/sql"
	"testing"

	"github.com/pressly/goose/v3"
	_ "turso.tech/database/tursogo"
)

func TestMigrationsUpDownAndSeed(t *testing.T) {
	ctx := context.Background()
	db, err := sql.Open("turso", ":memory:")
	if err != nil {
		t.Fatalf("sql.Open(turso) error: %v", err)
	}
	defer db.Close()

			results, err := Up(ctx, db, goose.WithLogger(goose.NopLogger()))
			if err != nil {
				t.Fatalf("Up() error: %v", err)
			}
			if len(results) != 3 {
				t.Fatalf("applied %d migrations, want 3", len(results))
			}

			ver, err := Version(ctx, db, goose.WithLogger(goose.NopLogger()))
			if err != nil {
				t.Fatalf("Version() error: %v", err)
			}
			if ver != 3 {
				t.Fatalf("db version = %d, want 3", ver)
			}

			statuses, err := Status(ctx, db, goose.WithLogger(goose.NopLogger()))
			if err != nil {
				t.Fatalf("Status() error: %v", err)
			}
			if len(statuses) != 3 {
				t.Fatalf("status len = %d, want 3", len(statuses))
			}

	// Verify default user, default book, and default plan group from v2/v3
	var defaultUserID int64
	if err := db.QueryRowContext(ctx, `SELECT id FROM users WHERE id = 1`).Scan(&defaultUserID); err != nil {
		t.Fatalf("query default user error: %v", err)
	}
	var defaultBookUserID int64
	if err := db.QueryRowContext(ctx, `SELECT user_id FROM books WHERE id = 1`).Scan(&defaultBookUserID); err != nil {
		t.Fatalf("query default book error: %v", err)
	}
	if defaultBookUserID != 1 {
		t.Fatalf("default book user_id = %d, want 1", defaultBookUserID)
	}
	var groupBookID int64
	var groupName string
	if err := db.QueryRowContext(ctx, `SELECT book_id, name FROM plan_groups WHERE name = 'Umum'`).Scan(&groupBookID, &groupName); err != nil {
		t.Fatalf("query plan_groups error: %v", err)
	}
	if groupBookID != 1 {
		t.Fatalf("Umum plan_group book_id = %d, want 1", groupBookID)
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
			if ver, err := Version(ctx, db, goose.WithLogger(goose.NopLogger())); err != nil || ver != 2 {
				t.Fatalf("Version() after Down = (%d, %v), want 2", ver, err)
			}
			if _, err := DownTo(ctx, db, 0, goose.WithLogger(goose.NopLogger())); err != nil {
				t.Fatalf("DownTo(0) error: %v", err)
			}
	if _, err := Up(ctx, db, goose.WithLogger(goose.NopLogger())); err != nil {
		t.Fatalf("re-apply Up() error: %v", err)
	}
}

func TestUserBooksSchemaV3(t *testing.T) {
	ctx := context.Background()
	db, err := sql.Open("turso", ":memory:")
	if err != nil {
		t.Fatalf("sql.Open(turso) error: %v", err)
	}
	defer db.Close()

	if _, err := Up(ctx, db, goose.WithLogger(goose.NopLogger())); err != nil {
		t.Fatalf("Up() error: %v", err)
	}
	if _, err := db.ExecContext(ctx, `PRAGMA foreign_keys = ON;`); err != nil {
		t.Fatalf("PRAGMA foreign_keys = ON error: %v", err)
	}

	// Default user id=1 and default book id=1 exist
	var defaultBookUserID int64
	if err := db.QueryRowContext(ctx, `SELECT user_id FROM books WHERE id = 1`).Scan(&defaultBookUserID); err != nil {
		t.Fatalf("default book id=1 missing: %v", err)
	}
	if defaultBookUserID != 1 {
		t.Fatalf("default book user_id = %d, want 1", defaultBookUserID)
	}

	if _, err := db.ExecContext(ctx, `
		INSERT INTO users (name, email, password_hash) VALUES ('Budi', 'budi@example.com', 'hash1');
		INSERT INTO users (name, email, password_hash) VALUES ('Sari', 'sari@example.com', 'hash2');
		INSERT INTO books (user_id, name, description) VALUES (2, 'Buku Kos', 'Keuangan kos bulanan');
		INSERT INTO books (user_id, name, description) VALUES (3, 'Buku Kos', 'Buku Sari');
	`); err != nil {
		t.Fatalf("insert users/books error: %v", err)
	}

	// Case-insensitive unique checks, NOT NULL & FK checks on users and books
	if _, err := db.ExecContext(ctx, `INSERT INTO users (name, email, password_hash) VALUES ('Budi 2', 'BUDI@example.com', 'hash3')`); err == nil {
		t.Fatalf("expected unique email conflict for case-insensitive email, got nil")
	}
	if _, err := db.ExecContext(ctx, `INSERT INTO books (user_id, name) VALUES (2, 'buku kos')`); err == nil {
		t.Fatalf("expected unique (user_id, name) conflict for same user, got nil")
	}
	if _, err := db.ExecContext(ctx, `INSERT INTO books (user_id, name) VALUES (NULL, 'NullUser')`); err == nil {
		t.Fatalf("expected NOT NULL error when user_id IS NULL, got nil")
	}
	if _, err := db.ExecContext(ctx, `INSERT INTO books (user_id, name) VALUES (999, 'Invalid')`); err == nil {
		t.Fatalf("expected foreign key error for non-existent user_id, got nil")
	}
	if _, err := db.ExecContext(ctx, `INSERT INTO books (user_id, name, is_archived, archived_at) VALUES (2, 'Bad Archive', 0, '2026-12-11 10:00:00')`); err == nil {
		t.Fatalf("expected check constraint error when is_archived = 0 with archived_at, got nil")
	}

	// Default book (1) + user books (2, 3) allow identical names across different books
	if _, err := db.ExecContext(ctx, `
		INSERT INTO accounts (name, type, initial_balance) VALUES ('Tunai', 'cash', 50000);
		INSERT INTO accounts (book_id, name, type, initial_balance) VALUES (2, 'Tunai', 'cash', 100000);
		INSERT INTO accounts (book_id, name, type, initial_balance) VALUES (3, 'Tunai', 'cash', 200000);
		INSERT INTO categories (name, type) VALUES ('Makan', 'expense');
		INSERT INTO categories (book_id, name, type) VALUES (2, 'Makan', 'expense');
		INSERT INTO categories (book_id, name, type) VALUES (3, 'Makan', 'expense');
		INSERT INTO recurring_bills (book_id, name, amount, category_id, default_account_id, due_day) VALUES (2, 'Kos', 1000000, 2, 2, 1);
		INSERT INTO recurring_bills (book_id, name, amount, category_id, default_account_id, due_day) VALUES (3, 'Kos', 1200000, 3, 3, 5);
		INSERT INTO transactions (book_id, type, amount, account_id, category_id, note, transaction_date) VALUES (2, 'expense', 25000, 2, 2, 'Sarapan', '2026-12-11');
		INSERT INTO transactions (book_id, type, amount, account_id, category_id, note, transaction_date) VALUES (3, 'expense', 50000, 3, 3, 'Makan siang', '2026-12-11');
		INSERT INTO budgets (book_id, category_id, month, limit_amount) VALUES (2, 2, '2026-12', 500000);
		INSERT INTO budgets (book_id, category_id, month, limit_amount) VALUES (3, 3, '2026-12', 600000);
		INSERT INTO plan_groups (book_id, name) VALUES (2, 'Umum');
		INSERT INTO plan_groups (book_id, name) VALUES (3, 'Umum');
		INSERT INTO plans (book_id, group_id, name, min_budget, category_id, account_id) VALUES (2, 2, 'Meja belajar', 300000, 2, 2);
	`); err != nil {
		t.Fatalf("insert book-scoped rows across default and user books error: %v", err)
	}

	// Same-book duplicates, NULL book_id, & invalid book_id FK must fail
	if _, err := db.ExecContext(ctx, `INSERT INTO accounts (book_id, name, type) VALUES (2, 'tunai', 'cash')`); err == nil {
		t.Fatalf("expected unique (book_id, name) conflict on accounts, got nil")
	}
	if _, err := db.ExecContext(ctx, `INSERT INTO categories (book_id, name, type) VALUES (2, 'makan', 'expense')`); err == nil {
		t.Fatalf("expected unique (book_id, name, type) conflict on categories, got nil")
	}
	if _, err := db.ExecContext(ctx, `INSERT INTO recurring_bills (book_id, name, amount, category_id, due_day) VALUES (2, 'kos', 500000, 2, 1)`); err == nil {
		t.Fatalf("expected unique (book_id, name) conflict on recurring_bills, got nil")
	}
	if _, err := db.ExecContext(ctx, `INSERT INTO plan_groups (book_id, name) VALUES (2, 'umum')`); err == nil {
		t.Fatalf("expected unique (book_id, name) conflict on plan_groups, got nil")
	}
	if _, err := db.ExecContext(ctx, `INSERT INTO accounts (book_id, name, type) VALUES (NULL, 'NullBook', 'cash')`); err == nil {
		t.Fatalf("expected NOT NULL error for NULL book_id, got nil")
	}
	if _, err := db.ExecContext(ctx, `INSERT INTO accounts (book_id, name, type) VALUES (999, 'Invalid', 'cash')`); err == nil {
		t.Fatalf("expected foreign key error for non-existent book_id, got nil")
	}

	// Triggers & views return book-scoped rows
	if _, err := db.ExecContext(ctx, `UPDATE users SET name = 'Budi Santoso' WHERE id = 1; UPDATE books SET description = 'Updated' WHERE id = 2;`); err != nil {
		t.Fatalf("update users/books (trigger) error: %v", err)
	}

	var monthExpense int
	if err := db.QueryRowContext(ctx, `SELECT total_expense FROM v_monthly_summary WHERE book_id = 2 AND month = '2026-12'`).Scan(&monthExpense); err != nil {
		t.Fatalf("query v_monthly_summary for book 2 error: %v", err)
	}
	if monthExpense != 25000 {
		t.Fatalf("book 2 monthly expense = %d, want 25000", monthExpense)
	}

	var planBookID int
	if err := db.QueryRowContext(ctx, `SELECT book_id FROM v_plans_detail WHERE name = 'Meja belajar'`).Scan(&planBookID); err != nil {
		t.Fatalf("query v_plans_detail error: %v", err)
	}
	if planBookID != 2 {
		t.Fatalf("plan book_id = %d, want 2", planBookID)
	}
}
