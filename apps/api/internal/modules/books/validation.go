package books

import (
	"strings"
	"unicode"

	"github.com/go-playground/validator/v10"

	"ngkos/api/internal/http/httpx"
)

// Validator validates book HTTP payloads.
type Validator struct {
	validate *validator.Validate
}

// NewValidator constructs a books Validator.
func NewValidator() *Validator {
	return &Validator{validate: httpx.NewValidator()}
}

// ValidateCreate validates and normalizes CreateRequest.
func (v *Validator) ValidateCreate(req CreateRequest) (CreateRequest, error) {
	req.Name = strings.TrimSpace(req.Name)
	req.Slug = slugify(req.Slug)
	req.Color = strings.ToLower(strings.TrimSpace(req.Color))
	req.Description = strings.TrimSpace(req.Description)

	if err := v.validate.Struct(req); err != nil {
		return CreateRequest{}, &httpx.ValidationFailure{
			Message: "Input buku tidak valid.",
			Details: httpx.FormatValidationErrors(err),
		}
	}
	if req.Slug == "" {
		req.Slug = slugify(req.Name)
	}
	if req.Color == "" {
		req.Color = ColorBlue
	}
	return req, nil
}

// ValidateUpdate validates and normalizes UpdateRequest.
func (v *Validator) ValidateUpdate(req UpdateRequest) (UpdateRequest, error) {
	if req.Name != nil {
		trimmed := strings.TrimSpace(*req.Name)
		req.Name = &trimmed
	}
	if req.Slug != nil {
		s := slugify(*req.Slug)
		req.Slug = &s
	}
	if req.Color != nil {
		c := strings.ToLower(strings.TrimSpace(*req.Color))
		req.Color = &c
	}
	if req.Description != nil {
		d := strings.TrimSpace(*req.Description)
		req.Description = &d
	}

	if err := v.validate.Struct(req); err != nil {
		return UpdateRequest{}, &httpx.ValidationFailure{
			Message: "Input pembaruan buku tidak valid.",
			Details: httpx.FormatValidationErrors(err),
		}
	}
	if req.Name == nil && req.Slug == nil && req.Color == nil && req.Description == nil {
		return UpdateRequest{}, &httpx.ValidationFailure{
			Message: "Minimal satu field buku harus diisi untuk diperbarui.",
		}
	}
	return req, nil
}

func slugify(raw string) string {
	var b strings.Builder
	lastDash := false
	for _, r := range strings.ToLower(strings.TrimSpace(raw)) {
		if (r >= 'a' && r <= 'z') || (r >= '0' && r <= '9') {
			b.WriteRune(r)
			lastDash = false
			continue
		}
		if (unicode.IsSpace(r) || r == '-' || r == '_') && !lastDash && b.Len() > 0 {
			b.WriteByte('-')
			lastDash = true
		}
	}
	out := strings.Trim(b.String(), "-")
	if out == "" && strings.TrimSpace(raw) != "" {
		return "buku"
	}
	return out
}
