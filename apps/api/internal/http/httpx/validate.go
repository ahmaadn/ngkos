package httpx

import (
	"errors"
	"fmt"
	"net/http"
	"reflect"
	"strconv"
	"strings"

	"github.com/go-playground/validator/v10"
)

// ValidationFailure represents a structured 422 validation error with field details.
type ValidationFailure struct {
	Message string
	Details []ErrorDetail
}

// Error implements the error interface.
func (v *ValidationFailure) Error() string {
	return v.Message
}

// NewValidator constructs a configured validator/v10 instance using JSON tag names.
func NewValidator() *validator.Validate {
	v := validator.New(validator.WithRequiredStructEnabled())
	v.RegisterTagNameFunc(func(fld reflect.StructField) string {
		name := strings.SplitN(fld.Tag.Get("json"), ",", 2)[0]
		if name == "-" || name == "" {
			return fld.Name
		}
		return name
	})
	_ = v.RegisterValidation("notblank", func(fl validator.FieldLevel) bool {
		return strings.TrimSpace(fl.Field().String()) != ""
	})
	return v
}

// FormatValidationErrors converts validator.ValidationErrors into ErrorDetail items.
func FormatValidationErrors(err error) []ErrorDetail {
	var vErrs validator.ValidationErrors
	if !errors.As(err, &vErrs) {
		return nil
	}

	details := make([]ErrorDetail, 0, len(vErrs))
	for _, fe := range vErrs {
		details = append(details, ErrorDetail{
			Field:  fe.Field(),
			Reason: reasonForFieldError(fe),
		})
	}
	return details
}

func reasonForFieldError(fe validator.FieldError) string {
	switch fe.Tag() {
	case "required":
		return "is required"
	case "notblank":
		return "must not be empty"
	case "oneof":
		return fmt.Sprintf("must be one of: %s", strings.Join(strings.Fields(fe.Param()), ", "))
	case "boolean":
		return "must be a boolean"
	case "email":
		return "must be a valid email address"
	case "min":
		return fmt.Sprintf("must be at least %s characters", fe.Param())
	case "max":
		return fmt.Sprintf("must be at most %s characters", fe.Param())
	default:
		return fmt.Sprintf("failed %s validation", fe.Tag())
	}
}

// WriteValidationError writes a 422 VALIDATION_ERROR response from err when possible.
func WriteValidationError(w http.ResponseWriter, err error) bool {
	var vf *ValidationFailure
	if errors.As(err, &vf) {
		Error(w, http.StatusUnprocessableEntity, "VALIDATION_ERROR", vf.Message, vf.Details...)
		return true
	}

	if details := FormatValidationErrors(err); len(details) > 0 {
		Error(w, http.StatusUnprocessableEntity, "VALIDATION_ERROR", "Input tidak valid.", details...)
		return true
	}
	return false
}

// ParseIDParam parses a positive int64 path parameter or writes a 400 BAD_REQUEST error.
func ParseIDParam(w http.ResponseWriter, r *http.Request, name string) (int64, bool) {
	raw := r.PathValue(name)
	id, err := strconv.ParseInt(raw, 10, 64)
	if err != nil || id <= 0 {
		Error(w, http.StatusBadRequest, "BAD_REQUEST", "ID tidak valid.")
		return 0, false
	}
	return id, true
}
