package repository

import (
	"context"

	"ngkos/api/internal/domain"
)

// CategoryRepository defines persistence operations for categories.
type CategoryRepository interface {
	List(ctx context.Context, categoryType *domain.CategoryType, activeOnly bool) ([]domain.Category, error)
	GetByID(ctx context.Context, id int64) (*domain.Category, error)
	Create(ctx context.Context, in domain.CreateCategoryInput) (*domain.Category, error)
	Update(ctx context.Context, id int64, in domain.UpdateCategoryInput) (*domain.Category, error)
	Delete(ctx context.Context, id int64) error
}
