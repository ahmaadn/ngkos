// Package router wires HTTP endpoints and global middleware.
package router

import (
	"log/slog"
	"net/http"

	"ngkos/api/internal/handler"
	"ngkos/api/internal/http/httpx"
	"ngkos/api/internal/http/middleware"
)

// Dependencies holds the handlers and middleware configuration required by the router.
type Dependencies struct {
	Health         *handler.HealthHandler
	Categories     *handler.CategoryHandler
	Logger         *slog.Logger
	AllowedOrigins []string
}

// New constructs the root http.Handler mounted at /api/v1 with global middleware.
func New(deps Dependencies) http.Handler {
	v1 := http.NewServeMux()
	v1.HandleFunc("GET /health", deps.Health.Get)

	if deps.Categories != nil {
		v1.HandleFunc("GET /categories", deps.Categories.List)
		v1.HandleFunc("POST /categories", deps.Categories.Create)
		v1.HandleFunc("GET /categories/{categoryId}", deps.Categories.GetByID)
		v1.HandleFunc("PATCH /categories/{categoryId}", deps.Categories.Update)
		v1.HandleFunc("DELETE /categories/{categoryId}", deps.Categories.Delete)
	}

	v1.HandleFunc("/", notFound)

	root := http.NewServeMux()
	root.Handle("/api/v1/", http.StripPrefix("/api/v1", v1))
	root.HandleFunc("/", notFound)

	return middleware.Chain(
		root,
		middleware.Recover(deps.Logger),
		middleware.RequestID,
		middleware.Logger(deps.Logger),
		middleware.CORS(deps.AllowedOrigins),
	)
}

func notFound(w http.ResponseWriter, _ *http.Request) {
	httpx.Error(w, http.StatusNotFound, "NOT_FOUND", "Endpoint tidak ditemukan.")
}
