// Package books implements user-scoped cashbook management.
package books

import "time"

// Allowed book colors matching the web client palette.
const (
	ColorBlue    = "blue"
	ColorEmerald = "emerald"
	ColorAmber   = "amber"
	ColorRose    = "rose"
	ColorViolet  = "violet"
	ColorSlate   = "slate"
)

// Book represents a cashbook owned by an authenticated user.
type Book struct {
	ID          int64  `json:"id"`
	UserID      int64  `json:"user_id"`
	Name        string `json:"name"`
	Slug        string `json:"slug"`
	Color       string `json:"color"`
	Description string `json:"description"`
	IsArchived  bool   `json:"is_archived"`
	CreatedAt   string `json:"created_at"`
	UpdatedAt   string `json:"updated_at"`
}

// CreateRequest represents POST /books payload.
type CreateRequest struct {
	Name        string `json:"name" validate:"required,notblank,max=80"`
	Slug        string `json:"slug" validate:"omitempty,max=80"`
	Color       string `json:"color" validate:"omitempty,oneof=blue emerald amber rose violet slate"`
	Description string `json:"description" validate:"max=255"`
}

// UpdateRequest represents PATCH /books/{bookId} payload.
type UpdateRequest struct {
	Name        *string `json:"name" validate:"omitempty,notblank,max=80"`
	Slug        *string `json:"slug" validate:"omitempty,max=80"`
	Color       *string `json:"color" validate:"omitempty,oneof=blue emerald amber rose violet slate"`
	Description *string `json:"description" validate:"omitempty,max=255"`
}

// ListResponse represents GET /books response.
type ListResponse struct {
	Items []Book `json:"items"`
}

func formatAPITimestamp(raw string) string {
	for _, layout := range []string{"2006-01-02 15:04:05", time.RFC3339} {
		if t, err := time.ParseInLocation(layout, raw, time.UTC); err == nil {
			return t.UTC().Format(time.RFC3339)
		}
	}
	return raw
}
