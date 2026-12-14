// Package router wires module HTTP endpoints and global middleware.
package router

import (
	"context"
	"log/slog"
	"net/http"

	"ngkos/api/internal/http/httpx"
	"ngkos/api/internal/http/middleware"
)

// RouteRegistrar registers a module's HTTP routes onto a ServeMux.
type RouteRegistrar interface {
	RegisterRoutes(mux *http.ServeMux)
}

// Dependencies holds the module route registrars and global middleware configuration required by the router.
type Dependencies struct {
	Modules        []RouteRegistrar
	Logger         *slog.Logger
	AllowedOrigins []string
	AfterWrite     func(context.Context) error
}

// New constructs the root http.Handler mounted at /api/v1 with global middleware.
func New(deps Dependencies) http.Handler {
	logger := deps.Logger
	if logger == nil {
		logger = slog.Default()
	}

	v1 := http.NewServeMux()
	for _, m := range deps.Modules {
		if m != nil {
			m.RegisterRoutes(v1)
		}
	}
	v1.HandleFunc("/", notFound)

	root := http.NewServeMux()
	root.Handle("/api/v1/", http.StripPrefix("/api/v1", v1))
	root.HandleFunc("/", notFound)

	return middleware.Chain(
		root,
		middleware.Recover(logger),
		middleware.RequestID,
		middleware.Logger(logger),
		middleware.CORS(deps.AllowedOrigins),
		middleware.SyncAfterWrite(logger, deps.AfterWrite),
	)
}

func notFound(w http.ResponseWriter, _ *http.Request) {
	httpx.Error(w, http.StatusNotFound, "NOT_FOUND", "Endpoint tidak ditemukan.")
}
