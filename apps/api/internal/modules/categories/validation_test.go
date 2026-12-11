package categories

import (
	"errors"
	"testing"

	"ngkos/api/internal/http/httpx"
)

func TestValidator(t *testing.T) {
	v := NewValidator()

	t.Run("ValidateCreate defaults is_active to true and trims name", func(t *testing.T) {
		in, err := v.ValidateCreate(CreateRequest{
			Name: "  Makan  ",
			Type: TypeExpense,
		})
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if in.Name != "Makan" || !in.IsActive {
			t.Fatalf("unexpected CreateInput: %+v", in)
		}
	})

	t.Run("ValidateCreate rejects blank name and invalid type", func(t *testing.T) {
		_, err := v.ValidateCreate(CreateRequest{
			Name: "   ",
			Type: CategoryType("invalid"),
		})
		var vf *httpx.ValidationFailure
		if !errors.As(err, &vf) {
			t.Fatalf("expected *httpx.ValidationFailure, got %T (%v)", err, err)
		}
		if len(vf.Details) != 2 {
			t.Fatalf("len(Details) = %d, want 2 (%+v)", len(vf.Details), vf.Details)
		}
	})

	t.Run("ValidateUpdate rejects empty payload", func(t *testing.T) {
		_, err := v.ValidateUpdate(UpdateRequest{})
		var vf *httpx.ValidationFailure
		if !errors.As(err, &vf) {
			t.Fatalf("expected *httpx.ValidationFailure, got %v", err)
		}
	})

	t.Run("ValidateUpdate rejects pointer to blank name", func(t *testing.T) {
		blank := "   "
		_, err := v.ValidateUpdate(UpdateRequest{Name: &blank})
		var vf *httpx.ValidationFailure
		if !errors.As(err, &vf) {
			t.Fatalf("expected *httpx.ValidationFailure, got %v", err)
		}
		if len(vf.Details) != 1 || vf.Details[0].Field != "name" {
			t.Fatalf("unexpected details: %+v", vf.Details)
		}
	})

	t.Run("ValidateListQuery validates type and active_only", func(t *testing.T) {
		filter, err := v.ValidateListQuery(ListQuery{Type: " income ", ActiveOnly: " true "})
		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if filter.Type == nil || *filter.Type != TypeIncome || !filter.ActiveOnly {
			t.Fatalf("unexpected filter: %+v", filter)
		}

		_, err = v.ValidateListQuery(ListQuery{Type: "transfer", ActiveOnly: "notabool"})
		var vf *httpx.ValidationFailure
		if !errors.As(err, &vf) || len(vf.Details) != 2 {
			t.Fatalf("expected 2 validation details, got %+v", err)
		}
	})
}
