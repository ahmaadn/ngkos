package books

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
	"strings"

	"ngkos/api/internal/database"
)

// Repository defines persistence operations for user cashbooks.
type Repository interface {
	ListByUser(ctx context.Context, userID int64) ([]Book, error)
	GetByIDForUser(ctx context.Context, userID, bookID int64) (*Book, error)
	Create(ctx context.Context, userID int64, req CreateRequest) (*Book, error)
	Update(ctx context.Context, userID, bookID int64, req UpdateRequest) (*Book, error)
	Delete(ctx context.Context, userID, bookID int64) error
}

// SQLRepository implements Repository using database.Store.
type SQLRepository struct {
	store *database.Store
}

// NewRepository constructs a SQLRepository backed by db.
func NewRepository(db database.DB) *SQLRepository {
	return &SQLRepository{store: database.NewStore(db)}
}

func (r *SQLRepository) ListByUser(ctx context.Context, userID int64) ([]Book, error) {
	rows, err := r.store.SQL().QueryContext(
		ctx,
		`SELECT id, user_id, name, slug, color, description, is_archived, created_at, updated_at
		 FROM books
		 WHERE user_id = ? AND is_archived = 0
		 ORDER BY id ASC`,
		userID,
	)
	if err != nil {
		return nil, database.MapDBError(err)
	}
	defer func() { _ = rows.Close() }()

	items := make([]Book, 0)
	for rows.Next() {
		b, err := scanBook(rows)
		if err != nil {
			return nil, database.MapDBError(err)
		}
		items = append(items, b)
	}
	if err := rows.Err(); err != nil {
		return nil, database.MapDBError(err)
	}
	return items, nil
}

func (r *SQLRepository) GetByIDForUser(ctx context.Context, userID, bookID int64) (*Book, error) {
	row := r.store.SQL().QueryRowContext(
		ctx,
		`SELECT id, user_id, name, slug, color, description, is_archived, created_at, updated_at
		 FROM books
		 WHERE id = ? AND user_id = ? AND is_archived = 0`,
		bookID, userID,
	)
	b, err := scanBook(row)
	if err != nil {
		return nil, database.MapDBError(err)
	}
	return &b, nil
}

func (r *SQLRepository) Create(ctx context.Context, userID int64, req CreateRequest) (*Book, error) {
	var existingID int64
	err := r.store.SQL().QueryRowContext(
		ctx,
		`SELECT id FROM books WHERE user_id = ? AND LOWER(name) = LOWER(?)`,
		userID, strings.TrimSpace(req.Name),
	).Scan(&existingID)
	if err == nil {
		return nil, fmt.Errorf("%w: nama buku sudah ada", database.ErrConflict)
	}
	if !errors.Is(err, sql.ErrNoRows) {
		return nil, database.MapDBError(err)
	}

	res, err := r.store.SQL().ExecContext(
		ctx,
		`INSERT INTO books (user_id, name, slug, color, description) VALUES (?, ?, ?, ?, ?)`,
		userID, req.Name, req.Slug, req.Color, req.Description,
	)
	if err != nil {
		return nil, database.MapDBError(err)
	}
	bookID, err := res.LastInsertId()
	if err != nil {
		return nil, fmt.Errorf("book last insert id: %w", err)
	}
	return r.GetByIDForUser(ctx, userID, bookID)
}

func (r *SQLRepository) Update(ctx context.Context, userID, bookID int64, req UpdateRequest) (*Book, error) {
	current, err := r.GetByIDForUser(ctx, userID, bookID)
	if err != nil {
		return nil, err
	}

	name := current.Name
	if req.Name != nil {
		name = *req.Name
	}
	slug := current.Slug
	if req.Slug != nil {
		slug = *req.Slug
	}
	if slug == "" {
		slug = slugify(name)
	}
	color := current.Color
	if req.Color != nil {
		color = *req.Color
	}
	description := current.Description
	if req.Description != nil {
		description = *req.Description
	}

	var conflictID int64
	err = r.store.SQL().QueryRowContext(
		ctx,
		`SELECT id FROM books WHERE user_id = ? AND LOWER(name) = LOWER(?) AND id != ?`,
		userID, name, bookID,
	).Scan(&conflictID)
	if err == nil {
		return nil, fmt.Errorf("%w: nama buku sudah ada", database.ErrConflict)
	}
	if !errors.Is(err, sql.ErrNoRows) {
		return nil, database.MapDBError(err)
	}

	if _, err := r.store.SQL().ExecContext(
		ctx,
		`UPDATE books SET name = ?, slug = ?, color = ?, description = ? WHERE id = ? AND user_id = ?`,
		name, slug, color, description, bookID, userID,
	); err != nil {
		return nil, database.MapDBError(err)
	}
	return r.GetByIDForUser(ctx, userID, bookID)
}

func (r *SQLRepository) Delete(ctx context.Context, userID, bookID int64) error {
	if _, err := r.GetByIDForUser(ctx, userID, bookID); err != nil {
		return err
	}

	var total int
	if err := r.store.SQL().QueryRowContext(
		ctx,
		`SELECT COUNT(*) FROM books WHERE user_id = ? AND is_archived = 0`,
		userID,
	).Scan(&total); err != nil {
		return database.MapDBError(err)
	}
	if total <= 1 {
		return ErrLastBookDelete
	}

	res, err := r.store.SQL().ExecContext(
		ctx,
		`DELETE FROM books WHERE id = ? AND user_id = ?`,
		bookID, userID,
	)
	if err != nil {
		return database.MapDBError(err)
	}
	if n, _ := res.RowsAffected(); n == 0 {
		return database.ErrNotFound
	}
	return nil
}

type scanner interface {
	Scan(dest ...any) error
}

func scanBook(s scanner) (Book, error) {
	var b Book
	if err := s.Scan(
		&b.ID,
		&b.UserID,
		&b.Name,
		&b.Slug,
		&b.Color,
		&b.Description,
		&b.IsArchived,
		&b.CreatedAt,
		&b.UpdatedAt,
	); err != nil {
		return Book{}, err
	}
	if b.Slug == "" {
		b.Slug = slugify(b.Name)
	}
	if b.Color == "" {
		b.Color = ColorBlue
	}
	b.CreatedAt = formatAPITimestamp(b.CreatedAt)
	b.UpdatedAt = formatAPITimestamp(b.UpdatedAt)
	return b, nil
}
