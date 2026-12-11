package categories

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
	"strings"

	"ngkos/api/internal/database"
)

// Repository defines persistence operations for categories.
type Repository interface {
	List(ctx context.Context, filter ListFilter) ([]Category, error)
	GetByID(ctx context.Context, id int64) (*Category, error)
	Create(ctx context.Context, in CreateInput) (*Category, error)
	Update(ctx context.Context, id int64, in UpdateInput) (*Category, error)
	Delete(ctx context.Context, id int64) error
}

// SQLRepository implements Repository using database.Store.
type SQLRepository struct {
	store *database.Store
}

// NewRepository constructs a SQLRepository backed by db.
func NewRepository(db database.DB) *SQLRepository {
	return &SQLRepository{store: database.NewStore(db)}
}

func (r *SQLRepository) List(ctx context.Context, filter ListFilter) ([]Category, error) {
	var clauses []string
	var args []any

	if filter.Type != nil {
		clauses = append(clauses, "type = ?")
		args = append(args, *filter.Type)
	}
	if filter.ActiveOnly {
		clauses = append(clauses, "is_active = ?")
		args = append(args, true)
	}

	query := `SELECT id, name, type, is_active FROM categories`
	if len(clauses) > 0 {
		query += ` WHERE ` + strings.Join(clauses, " AND ")
	}
	query += ` ORDER BY is_active DESC, type ASC, id ASC`

	rows, err := r.store.SQL().QueryContext(ctx, query, args...)
	if err != nil {
		return nil, database.MapDBError(err)
	}
	defer rows.Close()

	out := []Category{}
	for rows.Next() {
		var c Category
		if err := rows.Scan(&c.ID, &c.Name, &c.Type, &c.IsActive); err != nil {
			return nil, database.MapDBError(err)
		}
		out = append(out, c)
	}
	return out, database.MapDBError(rows.Err())
}

func (r *SQLRepository) GetByID(ctx context.Context, id int64) (*Category, error) {
	var c Category
	err := r.store.SQL().QueryRowContext(
		ctx,
		`SELECT id, name, type, is_active FROM categories WHERE id = ?`,
		id,
	).Scan(&c.ID, &c.Name, &c.Type, &c.IsActive)
	if err != nil {
		return nil, database.MapDBError(err)
	}
	return &c, nil
}

func (r *SQLRepository) Create(ctx context.Context, in CreateInput) (*Category, error) {
	name := strings.TrimSpace(in.Name)
	if err := r.ensureUniqueNameType(ctx, 0, name, in.Type); err != nil {
		return nil, err
	}

	id, err := r.store.InsertID(
		ctx,
		`INSERT INTO categories (name, type, is_active) VALUES (?, ?, ?)`,
		name, in.Type, in.IsActive,
	)
	if err != nil {
		return nil, err
	}
	return r.GetByID(ctx, id)
}

func (r *SQLRepository) Update(ctx context.Context, id int64, in UpdateInput) (*Category, error) {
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

	if err := r.store.ExecAffected(
		ctx,
		`UPDATE categories SET name = ?, type = ?, is_active = ? WHERE id = ?`,
		cur.Name, cur.Type, cur.IsActive, id,
	); err != nil {
		return nil, err
	}
	return r.GetByID(ctx, id)
}

func (r *SQLRepository) Delete(ctx context.Context, id int64) error {
	return r.store.ExecAffected(ctx, `DELETE FROM categories WHERE id = ?`, id)
}

func (r *SQLRepository) ensureUniqueNameType(ctx context.Context, excludeID int64, name string, catType CategoryType) error {
	var existingID int64
	err := r.store.SQL().QueryRowContext(
		ctx,
		`SELECT id FROM categories WHERE LOWER(name) = LOWER(?) AND type = ? AND id != ?`,
		name, catType, excludeID,
	).Scan(&existingID)
	if err == nil {
		return fmt.Errorf("%w: kategori '%s' (%s) sudah ada", database.ErrConflict, name, catType)
	}
	if errors.Is(err, sql.ErrNoRows) {
		return nil
	}
	return database.MapDBError(err)
}
