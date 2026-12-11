package categories

import (
	"errors"
	"fmt"
	"log/slog"
	"net/http"

	"ngkos/api/internal/database"
	"ngkos/api/internal/http/httpx"
)

// Handler exposes HTTP CRUD endpoints for categories.
type Handler struct {
	svc    *Service
	logger *slog.Logger
}

// NewHandler constructs a category Handler backed by svc.
func NewHandler(svc *Service, logger *slog.Logger) *Handler {
	if logger == nil {
		logger = slog.Default()
	}
	return &Handler{
		svc:    svc,
		logger: logger,
	}
}

// RegisterRoutes registers category endpoints on mux.
func (h *Handler) RegisterRoutes(mux *http.ServeMux) {
	mux.HandleFunc("GET /categories", h.List)
	mux.HandleFunc("POST /categories", h.Create)
	mux.HandleFunc("GET /categories/{categoryId}", h.GetByID)
	mux.HandleFunc("PATCH /categories/{categoryId}", h.Update)
	mux.HandleFunc("DELETE /categories/{categoryId}", h.Delete)
}

// List handles GET /api/v1/categories.
func (h *Handler) List(w http.ResponseWriter, r *http.Request) {
	q := r.URL.Query()
	items, err := h.svc.List(r.Context(), ListQuery{
		Type:       q.Get("type"),
		ActiveOnly: q.Get("active_only"),
	})
	if err != nil {
		h.handleError(w, r, err)
		return
	}
	httpx.JSON(w, http.StatusOK, ListResponse{Items: items})
}

// Create handles POST /api/v1/categories.
func (h *Handler) Create(w http.ResponseWriter, r *http.Request) {
	var req CreateRequest
	if err := httpx.DecodeJSON(w, r, &req); err != nil {
		httpx.Error(w, http.StatusBadRequest, "BAD_REQUEST", "Request body harus berupa JSON yang valid.")
		return
	}

	cat, err := h.svc.Create(r.Context(), req)
	if err != nil {
		h.handleError(w, r, err)
		return
	}

	w.Header().Set("Location", fmt.Sprintf("/api/v1/categories/%d", cat.ID))
	httpx.JSON(w, http.StatusCreated, cat)
}

// GetByID handles GET /api/v1/categories/{categoryId}.
func (h *Handler) GetByID(w http.ResponseWriter, r *http.Request) {
	id, ok := httpx.ParseIDParam(w, r, "categoryId")
	if !ok {
		return
	}

	cat, err := h.svc.GetByID(r.Context(), id)
	if err != nil {
		h.handleError(w, r, err)
		return
	}
	httpx.JSON(w, http.StatusOK, cat)
}

// Update handles PATCH /api/v1/categories/{categoryId}.
func (h *Handler) Update(w http.ResponseWriter, r *http.Request) {
	id, ok := httpx.ParseIDParam(w, r, "categoryId")
	if !ok {
		return
	}

	var req UpdateRequest
	if err := httpx.DecodeJSON(w, r, &req); err != nil {
		httpx.Error(w, http.StatusBadRequest, "BAD_REQUEST", "Request body harus berupa JSON yang valid.")
		return
	}

	cat, err := h.svc.Update(r.Context(), id, req)
	if err != nil {
		h.handleError(w, r, err)
		return
	}
	httpx.JSON(w, http.StatusOK, cat)
}

// Delete handles DELETE /api/v1/categories/{categoryId}.
func (h *Handler) Delete(w http.ResponseWriter, r *http.Request) {
	id, ok := httpx.ParseIDParam(w, r, "categoryId")
	if !ok {
		return
	}

	if err := h.svc.Delete(r.Context(), id); err != nil {
		h.handleError(w, r, err)
		return
	}
	w.WriteHeader(http.StatusNoContent)
}

func (h *Handler) handleError(w http.ResponseWriter, r *http.Request, err error) {
	if httpx.WriteValidationError(w, err) {
		return
	}

	switch {
	case errors.Is(err, database.ErrNotFound):
		httpx.Error(w, http.StatusNotFound, "NOT_FOUND", "Data kategori tidak ditemukan.")
	case errors.Is(err, database.ErrConflict), errors.Is(err, database.ErrForeignKey):
		httpx.Error(w, http.StatusConflict, "CONFLICT", "Kategori sudah ada atau sedang digunakan.")
	default:
		h.logger.ErrorContext(r.Context(), "category handler error", "error", err)
		httpx.Error(w, http.StatusInternalServerError, "INTERNAL_ERROR", "Terjadi kesalahan pada server.")
	}
}
