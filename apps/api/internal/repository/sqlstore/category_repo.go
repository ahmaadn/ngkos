package sqlstore

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
	"strings"

	"ngkos/api/internal/database"
	"ngkos/api/internal/domain"
	"ngkos/api/internal/repository"
)

// CategoryRepo implements repository.CategoryRepository using database/sql.
type CategoryRepo struct {
	store *Store
}

// NewCategoryRepo constructs a CategoryRepo backed by db.
func NewCategoryRepo(db *database.DB) *CategoryRepo {
	return &CategoryRepo{store: New(db)}
}

func (r *CategoryRepo) List(ctx context.Context, categoryType *domain.CategoryType, activeOnly bool) ([]domain.Category, error) {
	var clauses []string
	var args []any

	if categoryType != nil {
		clauses = append(clauses, "type = ?")
		args = append(args, *categoryType)
	}
	if activeOnly {
		clauses = append(clauses, "is_active = ?")
		args = append(args, true)
	}

	query := `SELECT id, name, type, is_active FROM categories`
	if len(clauses) > 0 {
		query += ` WHERE ` + strings.Join(clauses, " AND ")
	}
	query += ` ORDER BY is_active DESC, type ASC, id ASC`

	rows, err := r.store.db.SQL().QueryContext(ctx, r.store.rebind(query), args...)
	if err != nil {
		return nil, mapDBError(err)
	}
	defer rows.Close()

	out := []domain.Category{}
	for rows.Next() {
		var c domain.Category
		if err := rows.Scan(&c.ID, &c.Name, &c.Type, &c.IsActive); err != nil {
			return nil, mapDBError(err)
		}
		out = append(out, c)
	}
	return out, mapDBError(rows.Err())
}

func (r *CategoryRepo) GetByID(ctx context.Context, id int64) (*domain.Category, error) {
	var c domain.Category
	err := r.store.db.SQL().QueryRowContext(
		ctx,
		r.store.rebind(`SELECT id, name, type, is_active FROM categories WHERE id = ?`),
		id,
	).Scan(&c.ID, &c.Name, &c.Type, &c.IsActive)
	if err != nil {
		return nil, mapDBError(err)
	}
	return &c, nil
}

func (r *CategoryRepo) Create(ctx context.Context, in domain.CreateCategoryInput) (*domain.Category, error) {
	name := strings.TrimSpace(in.Name)
	if err := r.ensureUniqueNameType(ctx, 0, name, in.Type); err != nil {
		return nil, err
	}

	id, err := r.store.insertReturningID(
		ctx,
		`INSERT INTO categories (name, type, is_active) VALUES (?, ?, ?)`,
		name, in.Type, in.IsActive,
	)
	if err != nil {
		return nil, err
	}
	return r.GetByID(ctx, id)
}

func (r *CategoryRepo) Update(ctx context.Context, id int64, in domain.UpdateCategoryInput) (*domain.Category, error) {
	cur, err := r.GetByID(ctx, id)
	if err != nil {
		return nil, err
	}
	if in.Name != nil {
		cur.Name = strings.TrimSpace(*in.Name)
	}
	if in.Type != nil {
		cur.Type = *in.Type
	}
	if in.IsActive != nil {
		cur.IsActive = *in.IsActive
	}

	if err := r.ensureUniqueNameType(ctx, id, cur.Name, cur.Type); err != nil {
		return nil, err
	}

	res, err := r.store.db.SQL().ExecContext(
		ctx,
		r.store.rebind(`UPDATE categories SET name = ?, type = ?, is_active = ? WHERE id = ?`),
		cur.Name, cur.Type, cur.IsActive, id,
	)
	if err != nil {
		return nil, mapDBError(err)
	}
	if n, _ := res.RowsAffected(); n == 0 {
		return nil, repository.ErrNotFound
	}
	return r.GetByID(ctx, id)
}

func (r *CategoryRepo) Delete(ctx context.Context, id int64) error {
	res, err := r.store.db.SQL().ExecContext(
		ctx,
		r.store.rebind(`DELETE FROM categories WHERE id = ?`),
		id,
	)
	if err != nil {
		return mapDBError(err)
	}
	if n, _ := res.RowsAffected(); n == 0 {
		return repository.ErrNotFound
	}
	return nil
}

func (r *CategoryRepo) ensureUniqueNameType(ctx context.Context, excludeID int64, name string, catType domain.CategoryType) error {
	var existingID int64
	err := r.store.db.SQL().QueryRowContext(
		ctx,
		r.store.rebind(`SELECT id FROM categories WHERE LOWER(name) = LOWER(?) AND type = ? AND id != ?`),
		name, catType, excludeID,
	).Scan(&existingID)
	if err == nil {
		return fmt.Errorf("%w: kategori '%s' (%s) sudah ada", repository.ErrConflict, name, catType)
	}
	if errors.Is(err, sql.ErrNoRows) {
		return nil
	}
	return mapDBError(err)
}
