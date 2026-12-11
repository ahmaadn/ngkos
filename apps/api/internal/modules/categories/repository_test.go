package categories

import (
	"context"
	"errors"
	"testing"
	"time"

	"ngkos/api/internal/config"
	"ngkos/api/internal/database"
)

func openTestRepository(t *testing.T) *SQLRepository {
	t.Helper()
	ctx := context.Background()

	db, err := database.Open(ctx, config.DatabaseConfig{
		Path:            ":memory:",
		MaxOpenConns:    1,
		MaxIdleConns:    1,
		ConnMaxLifetime: time.Minute,
		PingTimeout:     5 * time.Second,
	})
	if err != nil {
		t.Fatalf("database.Open() error: %v", err)
	}
	t.Cleanup(func() {
		if err := db.Close(); err != nil {
			t.Errorf("db.Close() error: %v", err)
		}
	})

	if err := database.Migrate(ctx, db); err != nil {
		t.Fatalf("database.Migrate() error: %v", err)
	}
	return NewRepository(db)
}

func TestRepositoryCRUD(t *testing.T) {
	ctx := context.Background()
	repo := openTestRepository(t)

	// Create
	cat, err := repo.Create(ctx, CreateInput{
		Name:     "Makan & Minum",
		Type:     TypeExpense,
		IsActive: true,
	})
	if err != nil {
		t.Fatalf("Create() error: %v", err)
	}
	if cat.ID <= 0 || cat.Name != "Makan & Minum" || !cat.IsActive {
		t.Fatalf("unexpected created category: %+v", cat)
	}

	// Duplicate case-insensitive conflict
	if _, err := repo.Create(ctx, CreateInput{
		Name:     "makan & minum",
		Type:     TypeExpense,
		IsActive: true,
	}); !errors.Is(err, database.ErrConflict) {
		t.Fatalf("duplicate Create() error = %v, want ErrConflict", err)
	}

	// Same name with different type is allowed
	inc, err := repo.Create(ctx, CreateInput{
		Name:     "Bonus",
		Type:     TypeIncome,
		IsActive: false,
	})
	if err != nil {
		t.Fatalf("Create(income) error: %v", err)
	}

	// List filters
	exp := TypeExpense
	expList, err := repo.List(ctx, ListFilter{Type: &exp, ActiveOnly: true})
	if err != nil || len(expList) != 1 {
		t.Fatalf("List(expense, activeOnly) = (%d, %v), want 1", len(expList), err)
	}

	allList, err := repo.List(ctx, ListFilter{})
	if err != nil || len(allList) != 2 {
		t.Fatalf("List(all) = (%d, %v), want 2", len(allList), err)
	}

	// Update
	newName := "Kopi & Snack"
	active := true
	updated, err := repo.Update(ctx, inc.ID, UpdateInput{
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
	if _, err := repo.GetByID(ctx, inc.ID); !errors.Is(err, database.ErrNotFound) {
		t.Fatalf("GetByID after Delete error = %v, want ErrNotFound", err)
	}
}
