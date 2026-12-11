package health

import (
	"errors"
	"net/http"

	"ngkos/api/internal/http/httpx"
)

// Handler serves service liveness and schema metadata.
type Handler struct {
	svc *Service
}

// NewHandler constructs a health Handler backed by svc.
func NewHandler(svc *Service) *Handler {
	return &Handler{svc: svc}
}

// RegisterRoutes registers health endpoints on mux.
func (h *Handler) RegisterRoutes(mux *http.ServeMux) {
	mux.HandleFunc("GET /health", h.Get)
}

// Get handles GET /api/v1/health.
func (h *Handler) Get(w http.ResponseWriter, r *http.Request) {
	status, err := h.svc.Check(r.Context())
	if err != nil {
		if errors.Is(err, ErrUnavailable) {
			httpx.Error(w, http.StatusServiceUnavailable, "SERVICE_UNAVAILABLE", "Database tidak dapat dijangkau.")
			return
		}
		httpx.Error(w, http.StatusInternalServerError, "INTERNAL_ERROR", "Terjadi kesalahan pada server.")
		return
	}

	httpx.JSON(w, http.StatusOK, status)
}
