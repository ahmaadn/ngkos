package handler

import (
	"errors"
	"fmt"
	"log/slog"
	"net/http"
	"strconv"
	"strings"

	"ngkos/api/internal/domain"
	"ngkos/api/internal/http/httpx"
	"ngkos/api/internal/repository"
)

// CategoryHandler exposes HTTP CRUD endpoints for categories.
type CategoryHandler struct {
	repo   repository.CategoryRepository
	logger *slog.Logger
}

// NewCategoryHandler constructs a CategoryHandler backed by repo.
func NewCategoryHandler(repo repository.CategoryRepository, logger *slog.Logger) *CategoryHandler {
	if logger == nil {
		logger = slog.Default()
	}
	return &CategoryHandler{repo: repo, logger: logger}
}

type createCategoryRequest struct {
	Name     string              `json:"name"`
	Type     domain.CategoryType `json:"type"`
	IsActive *bool               `json:"is_active"`
}

type updateCategoryRequest struct {
	Name     *string              `json:"name"`
	Type     *domain.CategoryType `json:"type"`
	IsActive *bool                `json:"is_active"`
}

// List handles GET /api/v1/categories.
func (h *CategoryHandler) List(w http.ResponseWriter, r *http.Request) {
	q := r.URL.Query()

	var catType *domain.CategoryType
	if rawType := strings.TrimSpace(q.Get("type")); rawType != "" {
		t := domain.CategoryType(rawType)
		if !t.IsValid() {
			httpx.Error(w, http.StatusUnprocessableEntity, "VALIDATION_ERROR", "Parameter type tidak valid.",
				httpx.ErrorDetail{Field: "type", Reason: "must be 'income' or 'expense'"})
			return
		}
		catType = &t
	}

	activeOnly := false
	if rawActive := strings.TrimSpace(q.Get("active_only")); rawActive != "" {
		parsed, err := strconv.ParseBool(rawActive)
		if err != nil {
			httpx.Error(w, http.StatusUnprocessableEntity, "VALIDATION_ERROR", "Parameter active_only tidak valid.",
				httpx.ErrorDetail{Field: "active_only", Reason: "must be a boolean"})
			return
		}
		activeOnly = parsed
	}

	items, err := h.repo.List(r.Context(), catType, activeOnly)
	if err != nil {
		h.handleRepoError(w, r, err)
		return
	}
	httpx.JSON(w, http.StatusOK, map[string]any{"items": items})
}

// Create handles POST /api/v1/categories.
func (h *CategoryHandler) Create(w http.ResponseWriter, r *http.Request) {
	var req createCategoryRequest
	if err := httpx.DecodeJSON(w, r, &req); err != nil {
		httpx.Error(w, http.StatusBadRequest, "BAD_REQUEST", "Request body harus berupa JSON yang valid.")
		return
	}

	var details []httpx.ErrorDetail
	name := strings.TrimSpace(req.Name)
	if name == "" {
		details = append(details, httpx.ErrorDetail{Field: "name", Reason: "must not be empty"})
	}
	if !req.Type.IsValid() {
		details = append(details, httpx.ErrorDetail{Field: "type", Reason: "must be 'income' or 'expense'"})
	}
	if len(details) > 0 {
		httpx.Error(w, http.StatusUnprocessableEntity, "VALIDATION_ERROR", "Input tidak valid.", details...)
		return
	}

	isActive := true
	if req.IsActive != nil {
		isActive = *req.IsActive
	}

	cat, err := h.repo.Create(r.Context(), domain.CreateCategoryInput{
		Name:     name,
		Type:     req.Type,
		IsActive: isActive,
	})
	if err != nil {
		h.handleRepoError(w, r, err)
		return
	}

	w.Header().Set("Location", fmt.Sprintf("/api/v1/categories/%d", cat.ID))
	httpx.JSON(w, http.StatusCreated, cat)
}

// GetByID handles GET /api/v1/categories/{categoryId}.
func (h *CategoryHandler) GetByID(w http.ResponseWriter, r *http.Request) {
	id, ok := parseIDParam(w, r, "categoryId")
	if !ok {
		return
	}

	cat, err := h.repo.GetByID(r.Context(), id)
	if err != nil {
		h.handleRepoError(w, r, err)
		return
	}
	httpx.JSON(w, http.StatusOK, cat)
}

// Update handles PATCH /api/v1/categories/{categoryId}.
func (h *CategoryHandler) Update(w http.ResponseWriter, r *http.Request) {
	id, ok := parseIDParam(w, r, "categoryId")
	if !ok {
		return
	}

	var req updateCategoryRequest
	if err := httpx.DecodeJSON(w, r, &req); err != nil {
		httpx.Error(w, http.StatusBadRequest, "BAD_REQUEST", "Request body harus berupa JSON yang valid.")
		return
	}

	if req.Name == nil && req.Type == nil && req.IsActive == nil {
		httpx.Error(w, http.StatusUnprocessableEntity, "VALIDATION_ERROR", "Minimal satu field harus diisi untuk update.")
		return
	}

	var details []httpx.ErrorDetail
	if req.Name != nil && strings.TrimSpace(*req.Name) == "" {
		details = append(details, httpx.ErrorDetail{Field: "name", Reason: "must not be empty"})
	}
	if req.Type != nil && !req.Type.IsValid() {
		details = append(details, httpx.ErrorDetail{Field: "type", Reason: "must be 'income' or 'expense'"})
	}
	if len(details) > 0 {
		httpx.Error(w, http.StatusUnprocessableEntity, "VALIDATION_ERROR", "Input tidak valid.", details...)
		return
	}

	cat, err := h.repo.Update(r.Context(), id, domain.UpdateCategoryInput{
		Name:     req.Name,
		Type:     req.Type,
		IsActive: req.IsActive,
	})
	if err != nil {
		h.handleRepoError(w, r, err)
		return
	}
	httpx.JSON(w, http.StatusOK, cat)
}

// Delete handles DELETE /api/v1/categories/{categoryId}.
func (h *CategoryHandler) Delete(w http.ResponseWriter, r *http.Request) {
	id, ok := parseIDParam(w, r, "categoryId")
	if !ok {
		return
	}

	if err := h.repo.Delete(r.Context(), id); err != nil {
		h.handleRepoError(w, r, err)
		return
	}
	w.WriteHeader(http.StatusNoContent)
}

func parseIDParam(w http.ResponseWriter, r *http.Request, name string) (int64, bool) {
	raw := r.PathValue(name)
	id, err := strconv.ParseInt(raw, 10, 64)
	if err != nil || id <= 0 {
		httpx.Error(w, http.StatusBadRequest, "BAD_REQUEST", "ID tidak valid.")
		return 0, false
	}
	return id, true
}

func (h *CategoryHandler) handleRepoError(w http.ResponseWriter, r *http.Request, err error) {
	switch {
	case errors.Is(err, repository.ErrNotFound):
		httpx.Error(w, http.StatusNotFound, "NOT_FOUND", "Data kategori tidak ditemukan.")
	case errors.Is(err, repository.ErrConflict), errors.Is(err, repository.ErrForeignKey):
		httpx.Error(w, http.StatusConflict, "CONFLICT", "Kategori sudah ada atau sedang digunakan.")
	default:
		h.logger.ErrorContext(r.Context(), "category handler error", "error", err)
		httpx.Error(w, http.StatusInternalServerError, "INTERNAL_ERROR", "Terjadi kesalahan pada server.")
	}
}
