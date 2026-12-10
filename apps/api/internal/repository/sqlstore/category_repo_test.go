package sqlstore

import (
	"context"
	"errors"
	"strings"
	"testing"
	"time"

	"ngkos/api/internal/config"
	"ngkos/api/internal/database"
	"ngkos/api/internal/domain"
	"ngkos/api/internal/repository"
)

func openTestCategoryRepo(t *testing.T, driver string) *CategoryRepo {
	t.Helper()
	ctx := context.Background()

	db, err := database.Open(ctx, config.DatabaseConfig{
		Driver:          driver,
		Path:            ":memory:",
		MaxOpenConns:    1,
		MaxIdleConns:    1,
		ConnMaxLifetime: time.Minute,
		PingTimeout:     5 * time.Second,
	})
	if err != nil {
		t.Fatalf("database.Open(%s) error: %v", driver, err)
	}
	t.Cleanup(func() {
		if err := db.Close(); err != nil {
			t.Errorf("db.Close() error: %v", err)
		}
	})

	if err := Migrate(ctx, db); err != nil {
		t.Fatalf("Migrate(%s) error: %v", driver, err)
	}
	return NewCategoryRepo(db)
}

func TestRebindQueryAndSchemaDialects(t *testing.T) {
	in := "SELECT * FROM categories WHERE name = ? AND type = ?"
	gotPG := rebindQuery(database.DialectPostgres, in)
	wantPG := "SELECT * FROM categories WHERE name = $1 AND type = $2"
	if gotPG != wantPG {
		t.Fatalf("rebindQuery(postgres) = %q, want %q", gotPG, wantPG)
	}

	for _, d := range []database.Dialect{database.DialectSQLite, database.DialectTurso, database.DialectPostgres, database.DialectMySQL} {
		stmts := schemaStatements(d)
		if len(stmts) != 1 {
			t.Fatalf("schemaStatements(%s) len = %d, want 1", d, len(stmts))
		}
		if strings.Contains(stmts[0], "{{") {
			t.Fatalf("schemaStatements(%s) left unresolved template token", d)
		}
	}
}

func TestCategoryRepoCRUD(t *testing.T) {
	for _, driver := range []string{"sqlite", "turso"} {
		t.Run(driver, func(t *testing.T) {
			ctx := context.Background()
			repo := openTestCategoryRepo(t, driver)

			// Create
			cat, err := repo.Create(ctx, domain.CreateCategoryInput{
				Name:     "Makan & Minum",
				Type:     domain.CategoryExpense,
				IsActive: true,
			})
			if err != nil {
				t.Fatalf("Create() error: %v", err)
			}
			if cat.ID <= 0 || cat.Name != "Makan & Minum" || !cat.IsActive {
				t.Fatalf("unexpected created category: %+v", cat)
			}

			// Duplicate case-insensitive conflict
			if _, err := repo.Create(ctx, domain.CreateCategoryInput{
				Name:     "makan & minum",
				Type:     domain.CategoryExpense,
				IsActive: true,
			}); !errors.Is(err, repository.ErrConflict) {
				t.Fatalf("duplicate Create() error = %v, want ErrConflict", err)
			}

			// Same name with different type is allowed
			inc, err := repo.Create(ctx, domain.CreateCategoryInput{
				Name:     "Bonus",
				Type:     domain.CategoryIncome,
				IsActive: false,
			})
			if err != nil {
				t.Fatalf("Create(income) error: %v", err)
			}

			// List filters
			exp := domain.CategoryExpense
			expList, err := repo.List(ctx, &exp, true)
			if err != nil || len(expList) != 1 {
				t.Fatalf("List(expense, activeOnly) = (%d, %v), want 1", len(expList), err)
			}

			allList, err := repo.List(ctx, nil, false)
			if err != nil || len(allList) != 2 {
				t.Fatalf("List(all) = (%d, %v), want 2", len(allList), err)
			}

			// Update
			newName := "Kopi & Snack"
			active := true
			updated, err := repo.Update(ctx, inc.ID, domain.UpdateCategoryInput{
				Name:     &newName,
				IsActive: &active,
			})
			if err != nil {
				t.Fatalf("Update() error: %v", err)
			}
			if updated.Name != "Kopi & Snack" || !updated.IsActive {
				t.Fatalf("unexpected updated category: %+v", updated)
			}

			// Delete
			if err := repo.Delete(ctx, inc.ID); err != nil {
				t.Fatalf("Delete() error: %v", err)
			}
			if _, err := repo.GetByID(ctx, inc.ID); !errors.Is(err, repository.ErrNotFound) {
				t.Fatalf("GetByID after Delete error = %v, want ErrNotFound", err)
			}
		})
	}
}
