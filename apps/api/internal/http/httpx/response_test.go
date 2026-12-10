package httpx

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestDecodeJSON(t *testing.T) {
	type payload struct {
		Name string `json:"name"`
	}

	t.Run("valid json", func(t *testing.T) {
		req := httptest.NewRequest(http.MethodPost, "/", strings.NewReader(`{"name":"ngkos"}`))
		rec := httptest.NewRecorder()
		var got payload
		if err := DecodeJSON(rec, req, &got); err != nil {
			t.Fatalf("DecodeJSON() error: %v", err)
		}
		if got.Name != "ngkos" {
			t.Fatalf("Name = %q, want ngkos", got.Name)
		}
	})

	t.Run("rejects unknown field", func(t *testing.T) {
		req := httptest.NewRequest(http.MethodPost, "/", strings.NewReader(`{"name":"ngkos","extra":1}`))
		rec := httptest.NewRecorder()
		var got payload
		if err := DecodeJSON(rec, req, &got); err == nil {
			t.Fatal("expected error for unknown field")
		}
	})

	t.Run("rejects trailing data", func(t *testing.T) {
		req := httptest.NewRequest(http.MethodPost, "/", strings.NewReader(`{"name":"ngkos"}{"name":"two"}`))
		rec := httptest.NewRecorder()
		var got payload
		if err := DecodeJSON(rec, req, &got); err == nil {
			t.Fatal("expected error for trailing JSON")
		}
	})
}

func TestErrorResponseShape(t *testing.T) {
	rec := httptest.NewRecorder()
	Error(rec, http.StatusUnprocessableEntity, "VALIDATION_ERROR", "Input tidak valid.",
		ErrorDetail{Field: "amount", Reason: "must be greater than 0"})

	if rec.Code != http.StatusUnprocessableEntity {
		t.Fatalf("status = %d, want 422", rec.Code)
	}
	var got ErrorResponse
	if err := json.Unmarshal(rec.Body.Bytes(), &got); err != nil {
		t.Fatalf("json.Unmarshal() error: %v", err)
	}
	if got.Error.Code != "VALIDATION_ERROR" || len(got.Error.Details) != 1 {
		t.Fatalf("unexpected ErrorResponse: %+v", got)
	}
}
