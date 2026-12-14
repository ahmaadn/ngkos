package books

import (
	"context"
	"errors"
	"testing"
	"time"

	"ngkos/api/internal/config"
	"ngkos/api/internal/database"
)

func openTestBooksService(t *testing.T) (*Service, database.DB) {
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
	t.Cleanup(func() { _ = db.Close() })

	if err := database.Migrate(ctx, db); err != nil {
		t.Fatalf("database.Migrate() error: %v", err)
	}
	return NewService(NewRepository(db)), db
}

func TestBooksServiceCRUDAndUserIsolation(t *testing.T) {
	ctx := context.Background()
	svc, db := openTestBooksService(t)

	if _, err := db.SQL().ExecContext(
		ctx,
		`INSERT INTO users (id, name, email, password_hash) VALUES (2, 'Budi', 'budi@example.com', 'hash'), (3, 'Sari', 'sari@example.com', 'hash')`,
	); err != nil {
		t.Fatalf("insert test users error: %v", err)
	}

	created, err := svc.Create(ctx, 2, CreateRequest{
		Name:  "Kos Bandung",
		Color: "emerald",
	})
	if err != nil {
		t.Fatalf("Create() error: %v", err)
	}
	if created.Slug != "kos-bandung" || created.Color != "emerald" {
		t.Fatalf("unexpected created book: %+v", created)
	}

	// Cannot delete last remaining book
	if err := svc.Delete(ctx, 2, created.ID); !errors.Is(err, ErrLastBookDelete) {
		t.Fatalf("Delete(last book) error = %v, want ErrLastBookDelete", err)
	}

	second, err := svc.Create(ctx, 2, CreateRequest{Name: "Tabungan"})
	if err != nil {
		t.Fatalf("Create(second) error: %v", err)
	}

	// User 3 cannot see or update User 2's books
	otherBooks, err := svc.List(ctx, 3)
	if err != nil || len(otherBooks) != 0 {
		t.Fatalf("List(user 3) = (%+v, %v), want empty", otherBooks, err)
	}
	newName := "Hack"
	if _, err := svc.Update(ctx, 3, created.ID, UpdateRequest{Name: &newName}); !errors.Is(err, database.ErrNotFound) {
		t.Fatalf("Update(cross-user) error = %v, want ErrNotFound", err)
	}

	updatedName := "Kos Baru"
	updated, err := svc.Update(ctx, 2, created.ID, UpdateRequest{Name: &updatedName})
	if err != nil || updated.Name != "Kos Baru" {
		t.Fatalf("Update() = (%+v, %v)", updated, err)
	}

	if err := svc.Delete(ctx, 2, second.ID); err != nil {
		t.Fatalf("Delete(second) error: %v", err)
	}
}
