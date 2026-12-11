package httpx

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestNewValidatorAndFormatValidationErrors(t *testing.T) {
	type sample struct {
		Name     string  `json:"name" validate:"required,notblank"`
		Type     string  `json:"type" validate:"required,oneof=income expense"`
		Optional *string `json:"optional" validate:"omitnil,notblank"`
	}

	v := NewValidator()

	t.Run("valid payload", func(t *testing.T) {
		in := sample{Name: "Makan", Type: "expense"}
		if err := v.Struct(in); err != nil {
			t.Fatalf("unexpected validation error: %v", err)
		}
	})

	t.Run("rejects blank and invalid oneof using json field names", func(t *testing.T) {
		blank := "   "
		in := sample{Name: "   ", Type: "other", Optional: &blank}
		err := v.Struct(in)
		if err == nil {
			t.Fatal("expected validation error")
		}
		details := FormatValidationErrors(err)
		if len(details) != 3 {
			t.Fatalf("len(details) = %d, want 3 (%+v)", len(details), details)
		}
		if details[0].Field != "name" || details[1].Field != "type" || details[2].Field != "optional" {
			t.Fatalf("unexpected field names: %+v", details)
		}
	})

	t.Run("WriteValidationError formats 422 response", func(t *testing.T) {
		rec := httptest.NewRecorder()
		err := &ValidationFailure{
			Message: "Input tidak valid.",
			Details: []ErrorDetail{{Field: "name", Reason: "must not be empty"}},
		}
		if ok := WriteValidationError(rec, err); !ok {
			t.Fatal("expected WriteValidationError to handle *ValidationFailure")
		}
		if rec.Code != http.StatusUnprocessableEntity {
			t.Fatalf("status = %d, want 422", rec.Code)
		}
		var env ErrorResponse
		if err := json.Unmarshal(rec.Body.Bytes(), &env); err != nil {
			t.Fatalf("Unmarshal error: %v", err)
		}
		if env.Error.Code != "VALIDATION_ERROR" || len(env.Error.Details) != 1 {
			t.Fatalf("unexpected ErrorResponse: %+v", env)
		}
	})
}
