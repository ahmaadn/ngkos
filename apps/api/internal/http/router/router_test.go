package router

import (
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"testing"

	"ngkos/api/internal/http/middleware"
)

type testModule struct {
	register func(mux *http.ServeMux)
}

func (m testModule) RegisterRoutes(mux *http.ServeMux) {
	m.register(mux)
}

func TestRouterExplicitPerRouteMiddlewares(t *testing.T) {
	logger := slog.New(slog.NewTextHandler(io.Discard, nil))
	requireHeader := func(header, expected string, status int) middleware.Middleware {
		return func(next http.Handler) http.Handler {
			return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
				if r.Header.Get(header) != expected {
					w.WriteHeader(status)
					return
				}
				next.ServeHTTP(w, r)
			})
		}
	}

	authMW := requireHeader("X-User", "ok", http.StatusUnauthorized)
	adminMW := requireHeader("X-Admin", "true", http.StatusForbidden)

	h := New(Dependencies{
		Logger: logger,
		Modules: []RouteRegistrar{
			testModule{register: func(mux *http.ServeMux) {
				// Same /admin path prefix can have both public and admin-protected routes explicitly defined
				mux.HandleFunc("GET /admin/ping", func(w http.ResponseWriter, _ *http.Request) {
					w.WriteHeader(http.StatusOK)
				})
				mux.Handle("GET /admin/users", middleware.Wrap(func(w http.ResponseWriter, _ *http.Request) {
					w.WriteHeader(http.StatusOK)
				}, authMW, adminMW))
				mux.Handle("GET /profile", middleware.Wrap(func(w http.ResponseWriter, _ *http.Request) {
					w.WriteHeader(http.StatusOK)
				}, authMW))
			}},
		},
	})

	cases := []struct {
		name    string
		path    string
		headers map[string]string
		want    int
	}{
		{name: "public route even under /admin prefix", path: "/api/v1/admin/ping", want: http.StatusOK},
		{name: "protected route unauthenticated", path: "/api/v1/profile", want: http.StatusUnauthorized},
		{name: "protected route authenticated", path: "/api/v1/profile", headers: map[string]string{"X-User": "ok"}, want: http.StatusOK},
		{name: "admin route unauthenticated", path: "/api/v1/admin/users", want: http.StatusUnauthorized},
		{name: "admin route non-admin", path: "/api/v1/admin/users", headers: map[string]string{"X-User": "ok"}, want: http.StatusForbidden},
		{name: "admin route authorized", path: "/api/v1/admin/users", headers: map[string]string{"X-User": "ok", "X-Admin": "true"}, want: http.StatusOK},
		{name: "unknown route returns 404", path: "/api/v1/unknown", want: http.StatusNotFound},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			req := httptest.NewRequest(http.MethodGet, tc.path, nil)
			for k, v := range tc.headers {
				req.Header.Set(k, v)
			}
			rec := httptest.NewRecorder()
			h.ServeHTTP(rec, req)
			if rec.Code != tc.want {
				t.Fatalf("status = %d, want %d", rec.Code, tc.want)
			}
		})
	}
}
