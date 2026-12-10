// Package handler implements HTTP endpoint handlers.
package handler

import (
	"context"
	"net/http"

	"ngkos/api/internal/http/httpx"
)

// DBPinger checks database availability.
type DBPinger interface {
	Ping(ctx context.Context) error
}

// HealthStatus represents the GET /health response payload.
type HealthStatus struct {
	Status        string `json:"status"`
	APIVersion    string `json:"api_version"`
	SchemaVersion int    `json:"schema_version"`
}

// HealthHandler serves service liveness and schema metadata.
type HealthHandler struct {
	apiVersion    string
	schemaVersion int
	db            DBPinger
}

// NewHealthHandler constructs a HealthHandler with contract metadata and an optional database pinger.
func NewHealthHandler(apiVersion string, schemaVersion int, db DBPinger) *HealthHandler {
	return &HealthHandler{
		apiVersion:    apiVersion,
		schemaVersion: schemaVersion,
		db:            db,
	}
}

// Get handles GET /api/v1/health.
func (h *HealthHandler) Get(w http.ResponseWriter, r *http.Request) {
	if h.db != nil {
		if err := h.db.Ping(r.Context()); err != nil {
			httpx.Error(w, http.StatusServiceUnavailable, "SERVICE_UNAVAILABLE", "Database tidak dapat dijangkau.")
			return
		}
	}

	httpx.JSON(w, http.StatusOK, HealthStatus{
		Status:        "ok",
		APIVersion:    h.apiVersion,
		SchemaVersion: h.schemaVersion,
	})
}
