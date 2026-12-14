package middleware

import (
	"context"
	"net/http"

	"ngkos/api/internal/http/httpx"
)

const principalKey contextKey = "auth_principal"

// Principal represents the authenticated caller attached to a request context.
type Principal struct {
	UserID     int64
	Name       string
	Email      string
	AuthMethod string
	APITokenID *int64
}

// Authenticator validates an incoming HTTP request and resolves the authenticated Principal.
type Authenticator interface {
	AuthenticateRequest(r *http.Request) (*Principal, error)
}

// WithPrincipal attaches principal to ctx.
func WithPrincipal(ctx context.Context, principal *Principal) context.Context {
	return context.WithValue(ctx, principalKey, principal)
}

// PrincipalFromContext retrieves the authenticated Principal from ctx, or nil if unauthenticated.
func PrincipalFromContext(ctx context.Context) *Principal {
	p, _ := ctx.Value(principalKey).(*Principal)
	return p
}

// RequireAuth enforces authentication via auth and stores the resolved Principal in request context.
func RequireAuth(auth Authenticator) Middleware {
	return func(next http.Handler) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if auth == nil {
				httpx.Error(w, http.StatusInternalServerError, "INTERNAL_ERROR", "Autentikasi belum dikonfigurasi.")
				return
			}

			principal, err := auth.AuthenticateRequest(r)
			if err != nil || principal == nil {
				httpx.Error(w, http.StatusUnauthorized, "UNAUTHORIZED", "Sesi, token JWT, atau API key tidak valid atau sudah kedaluwarsa.")
				return
			}

			next.ServeHTTP(w, r.WithContext(WithPrincipal(r.Context(), principal)))
		})
	}
}
