package middleware

import (
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"testing"

	"ngkos/api/internal/http/httpx"
)

type stubAuthenticator struct {
	principal *Principal
	err       error
}

func (s stubAuthenticator) AuthenticateRequest(*http.Request) (*Principal, error) {
	if s.err != nil {
		return nil, s.err
	}
	return s.principal, nil
}

func TestRequireAuthMiddleware(t *testing.T) {
	t.Run("rejects unauthenticated request with 401 envelope", func(t *testing.T) {
		called := false
		h := RequireAuth(stubAuthenticator{err: errors.New("missing")})(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			called = true
			w.WriteHeader(http.StatusOK)
		}))

		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/v1/categories", nil))

		if called {
			t.Fatal("downstream handler should not be called when unauthorized")
		}
		if rec.Code != http.StatusUnauthorized {
			t.Fatalf("status = %d, want 401", rec.Code)
		}
		var env httpx.ErrorResponse
		if err := json.Unmarshal(rec.Body.Bytes(), &env); err != nil {
			t.Fatalf("Unmarshal error: %v", err)
		}
		if env.Error.Code != "UNAUTHORIZED" {
			t.Fatalf("error.code = %q, want UNAUTHORIZED", env.Error.Code)
		}
	})

	t.Run("attaches principal on valid auth", func(t *testing.T) {
		var gotPrincipal *Principal
		h := RequireAuth(stubAuthenticator{
			principal: &Principal{UserID: 7, Name: "Budi", Email: "budi@example.com", AuthMethod: "session"},
		})(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			gotPrincipal = PrincipalFromContext(r.Context())
			w.WriteHeader(http.StatusOK)
		}))

		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/api/v1/categories", nil))

		if rec.Code != http.StatusOK {
			t.Fatalf("status = %d, want 200", rec.Code)
		}
		if gotPrincipal == nil || gotPrincipal.UserID != 7 || gotPrincipal.AuthMethod != "session" {
			t.Fatalf("unexpected principal in context: %+v", gotPrincipal)
		}
	})
}
