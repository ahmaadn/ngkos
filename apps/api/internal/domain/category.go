// Package domain defines core business entities and value types.
package domain

// CategoryType identifies whether a category tracks income or expenses.
type CategoryType string

const (
	CategoryIncome  CategoryType = "income"
	CategoryExpense CategoryType = "expense"
)

// IsValid reports whether t is a supported CategoryType.
func (t CategoryType) IsValid() bool {
	return t == CategoryIncome || t == CategoryExpense
}

// Category represents an income or expense category.
type Category struct {
	ID       int64        `json:"id"`
	Name     string       `json:"name"`
	Type     CategoryType `json:"type"`
	IsActive bool         `json:"is_active"`
}

// CreateCategoryInput holds fields required to create a category.
type CreateCategoryInput struct {
	Name     string
	Type     CategoryType
	IsActive bool
}

// UpdateCategoryInput holds optional fields for partially updating a category.
type UpdateCategoryInput struct {
	Name     *string
	Type     *CategoryType
	IsActive *bool
}
