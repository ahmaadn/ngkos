// Package categories implements the category domain, persistence, validation, and HTTP handlers.
package categories

// CategoryType identifies whether a category tracks income or expenses.
type CategoryType string

const (
	TypeIncome  CategoryType = "income"
	TypeExpense CategoryType = "expense"
)

// Category represents an income or expense category.
type Category struct {
	ID       int64        `json:"id"`
	Name     string       `json:"name"`
	Type     CategoryType `json:"type"`
	IsActive bool         `json:"is_active"`
}

// ListFilter holds validated query parameters for listing categories.
type ListFilter struct {
	Type       *CategoryType
	ActiveOnly bool
}

// CreateInput holds validated fields required to create a category.
type CreateInput struct {
	Name     string
	Type     CategoryType
	IsActive bool
}

// UpdateInput holds validated optional fields for partially updating a category.
type UpdateInput struct {
	Name     *string
	Type     *CategoryType
	IsActive *bool
}

// ListQuery represents raw query parameters for GET /categories.
type ListQuery struct {
	Type       string `json:"type" validate:"omitempty,oneof=income expense"`
	ActiveOnly string `json:"active_only" validate:"omitempty,boolean"`
}

// CreateRequest represents the JSON payload for POST /categories.
type CreateRequest struct {
	Name     string       `json:"name" validate:"required,notblank"`
	Type     CategoryType `json:"type" validate:"required,oneof=income expense"`
	IsActive *bool        `json:"is_active"`
}

// UpdateRequest represents the JSON payload for PATCH /categories/{categoryId}.
type UpdateRequest struct {
	Name     *string       `json:"name" validate:"omitnil,notblank"`
	Type     *CategoryType `json:"type" validate:"omitnil,oneof=income expense"`
	IsActive *bool         `json:"is_active"`
}

// ListResponse represents the JSON payload for GET /categories.
type ListResponse struct {
	Items []Category `json:"items"`
}
