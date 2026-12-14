package books

import (
	"errors"
	"fmt"
	"log/slog"
	"net/http"

	"ngkos/api/internal/database"
	"ngkos/api/internal/http/httpx"
	"ngkos/api/internal/http/middleware"
)

// Handler exposes HTTP CRUD endpoints for user cashbooks.
type Handler struct {
	svc    *Service
	logger *slog.Logger
	authMW middleware.Middleware
}

// NewHandler constructs a books Handler backed by svc and route auth middleware.
func NewHandler(svc *Service, logger *slog.Logger, authMW middleware.Middleware) *Handler {
	if logger == nil {
		logger = slog.Default()
	}
	return &Handler{
		svc:    svc,
		logger: logger,
		authMW: authMW,
	}
}

// RegisterRoutes registers authenticated /books endpoints on mux.
func (h *Handler) RegisterRoutes(mux *http.ServeMux) {
	mux.Handle("GET /books", middleware.Wrap(h.List, h.authMW))
	mux.Handle("POST /books", middleware.Wrap(h.Create, h.authMW))
	mux.Handle("PATCH /books/{bookId}", middleware.Wrap(h.Update, h.authMW))
	mux.Handle("DELETE /books/{bookId}", middleware.Wrap(h.Delete, h.authMW))
}

// List handles GET /api/v1/books.
func (h *Handler) List(w http.ResponseWriter, r *http.Request) {
	principal := middleware.PrincipalFromContext(r.Context())
	if principal == nil {
		httpx.Error(w, http.StatusUnauthorized, "UNAUTHORIZED", "Autentikasi diperlukan.")
		return
	}

	items, err := h.svc.List(r.Context(), principal.UserID)
	if err != nil {
		h.handleError(w, r, err)
		return
	}
	httpx.Ok(w, ListResponse{Items: items})
}

// Create handles POST /api/v1/books.
func (h *Handler) Create(w http.ResponseWriter, r *http.Request) {
	principal := middleware.PrincipalFromContext(r.Context())
	if principal == nil {
		httpx.Error(w, http.StatusUnauthorized, "UNAUTHORIZED", "Autentikasi diperlukan.")
		return
	}

	var req CreateRequest
	if err := httpx.DecodeJSON(w, r, &req); err != nil {
		httpx.Error(w, http.StatusBadRequest, "BAD_REQUEST", "Request body harus berupa JSON yang valid.")
		return
	}

	book, err := h.svc.Create(r.Context(), principal.UserID, req)
	if err != nil {
		h.handleError(w, r, err)
		return
	}

	w.Header().Set("Location", fmt.Sprintf("/api/v1/books/%d", book.ID))
	httpx.Created(w, book)
}

// Update handles PATCH /api/v1/books/{bookId}.
func (h *Handler) Update(w http.ResponseWriter, r *http.Request) {
	principal := middleware.PrincipalFromContext(r.Context())
	if principal == nil {
		httpx.Error(w, http.StatusUnauthorized, "UNAUTHORIZED", "Autentikasi diperlukan.")
		return
	}

	bookID, ok := httpx.ParseIDParam(w, r, "bookId")
	if !ok {
		return
	}

	var req UpdateRequest
	if err := httpx.DecodeJSON(w, r, &req); err != nil {
		httpx.Error(w, http.StatusBadRequest, "BAD_REQUEST", "Request body harus berupa JSON yang valid.")
		return
	}

	book, err := h.svc.Update(r.Context(), principal.UserID, bookID, req)
	if err != nil {
		h.handleError(w, r, err)
		return
	}
	httpx.Ok(w, book)
}

// Delete handles DELETE /api/v1/books/{bookId}.
func (h *Handler) Delete(w http.ResponseWriter, r *http.Request) {
	principal := middleware.PrincipalFromContext(r.Context())
	if principal == nil {
		httpx.Error(w, http.StatusUnauthorized, "UNAUTHORIZED", "Autentikasi diperlukan.")
		return
	}

	bookID, ok := httpx.ParseIDParam(w, r, "bookId")
	if !ok {
		return
	}

	if err := h.svc.Delete(r.Context(), principal.UserID, bookID); err != nil {
		h.handleError(w, r, err)
		return
	}
	httpx.NoContent(w)
}

func (h *Handler) handleError(w http.ResponseWriter, r *http.Request, err error) {
	if httpx.WriteValidationError(w, err) {
		return
	}

	switch {
	case errors.Is(err, database.ErrNotFound):
		httpx.Error(w, http.StatusNotFound, "NOT_FOUND", "Buku tidak ditemukan.")
	case errors.Is(err, database.ErrConflict):
		httpx.Error(w, http.StatusConflict, "CONFLICT", "Nama buku sudah terdaftar.")
	case errors.Is(err, ErrLastBookDelete):
		httpx.Error(w, http.StatusConflict, "LAST_BOOK_CONFLICT", "Minimal satu buku kas harus tersisa.")
	default:
		h.logger.ErrorContext(r.Context(), "books handler error", "error", err)
		httpx.Error(w, http.StatusInternalServerError, "INTERNAL_ERROR", "Terjadi kesalahan pada server.")
	}
}
