package categories

import (
	"strconv"
	"strings"

	"github.com/go-playground/validator/v10"

	"ngkos/api/internal/http/httpx"
)

// Validator validates category HTTP inputs using go-playground/validator/v10.
type Validator struct {
	validate *validator.Validate
}

// NewValidator constructs a category Validator.
func NewValidator() *Validator {
	return &Validator{validate: httpx.NewValidator()}
}

// ValidateListQuery validates query parameters for listing categories.
func (v *Validator) ValidateListQuery(q ListQuery) (ListFilter, error) {
	q.Type = strings.TrimSpace(q.Type)
	q.ActiveOnly = strings.TrimSpace(q.ActiveOnly)

	if err := v.validate.Struct(q); err != nil {
		details := httpx.FormatValidationErrors(err)
		msg := "Parameter query tidak valid."
		if len(details) == 1 {
			switch details[0].Field {
			case "type":
				msg = "Parameter type tidak valid."
			case "active_only":
				msg = "Parameter active_only tidak valid."
			}
		}
		return ListFilter{}, &httpx.ValidationFailure{
			Message: msg,
			Details: details,
		}
	}

	var filter ListFilter
	if q.Type != "" {
		t := CategoryType(q.Type)
		filter.Type = &t
	}
	if q.ActiveOnly != "" {
		parsed, err := strconv.ParseBool(q.ActiveOnly)
		if err != nil {
			return ListFilter{}, &httpx.ValidationFailure{
				Message: "Parameter active_only tidak valid.",
				Details: []httpx.ErrorDetail{{Field: "active_only", Reason: "must be a boolean"}},
			}
		}
		filter.ActiveOnly = parsed
	}
	return filter, nil
}

// ValidateCreate validates a CreateRequest and normalizes it into CreateInput.
func (v *Validator) ValidateCreate(req CreateRequest) (CreateInput, error) {
	if err := v.validate.Struct(req); err != nil {
		return CreateInput{}, &httpx.ValidationFailure{
			Message: "Input tidak valid.",
			Details: httpx.FormatValidationErrors(err),
		}
	}

	isActive := true
	if req.IsActive != nil {
		isActive = *req.IsActive
	}

	return CreateInput{
		Name:     strings.TrimSpace(req.Name),
		Type:     req.Type,
		IsActive: isActive,
	}, nil
}

// ValidateUpdate validates an UpdateRequest and normalizes it into UpdateInput.
func (v *Validator) ValidateUpdate(req UpdateRequest) (UpdateInput, error) {
	if req.Name == nil && req.Type == nil && req.IsActive == nil {
		return UpdateInput{}, &httpx.ValidationFailure{
			Message: "Minimal satu field harus diisi untuk update.",
		}
	}

	if err := v.validate.Struct(req); err != nil {
		return UpdateInput{}, &httpx.ValidationFailure{
			Message: "Input tidak valid.",
			Details: httpx.FormatValidationErrors(err),
		}
	}

	var out UpdateInput
	if req.Name != nil {
		trimmed := strings.TrimSpace(*req.Name)
		out.Name = &trimmed
	}
	out.Type = req.Type
	out.IsActive = req.IsActive
	return out, nil
}
