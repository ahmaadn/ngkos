package app_test

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"ngkos/api/internal/app"
	"ngkos/api/internal/config"
	"ngkos/api/internal/domain"
	"ngkos/api/internal/handler"
	"ngkos/api/internal/http/httpx"
	"ngkos/api/internal/http/middleware"
)

func testConfig() *config.Config {
	return &config.Config{
		Env:               "test",
		Port:              "8000",
		APIVersion:        "1.0.0",
		SchemaVersion:     2,
		AllowedOrigins:    []string{"http://localhost:5173"},
		ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout:       10 * time.Second,
		WriteTimeout:      10 * time.Second,
		IdleTimeout:       30 * time.Second,
		ShutdownTimeout:   5 * time.Second,
		LogLevel:          slog.LevelError,
		Database: config.DatabaseConfig{
			Driver:          "sqlite",
			Path:            ":memory:",
			MaxOpenConns:    1,
			MaxIdleConns:    1,
			ConnMaxLifetime: time.Minute,
			PingTimeout:     2 * time.Second,
			AutoMigrate:     true,
		},
	}
}

func discardLogger() *slog.Logger {
	return slog.New(slog.NewTextHandler(io.Discard, nil))
}

func newTestContainer(t *testing.T) *app.Container {
	t.Helper()
	c, err := app.New(context.Background(), testConfig(), discardLogger())
	if err != nil {
		t.Fatalf("app.New() error: %v", err)
	}
	t.Cleanup(func() {
		if err := c.Close(); err != nil {
			t.Errorf("Container.Close() error: %v", err)
		}
	})
	return c
}

func TestContainerHealthEndpoint(t *testing.T) {
	c := newTestContainer(t)
	if c.Categories == nil {
		t.Fatal("expected container Categories repository to be wired")
	}

	req := httptest.NewRequest(http.MethodGet, "/api/v1/health", nil)
	req.Header.Set("Origin", "http://localhost:5173")
	rec := httptest.NewRecorder()
	c.Handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("status = %d, want 200 (body: %s)", rec.Code, rec.Body.String())
	}
	if got := rec.Header().Get("X-Request-ID"); got == "" {
		t.Fatal("expected X-Request-ID header to be set")
	}
	if got := rec.Header().Get("Access-Control-Allow-Origin"); got != "http://localhost:5173" {
		t.Fatalf("Access-Control-Allow-Origin = %q, want %q", got, "http://localhost:5173")
	}

	var body handler.HealthStatus
	if err := json.Unmarshal(rec.Body.Bytes(), &body); err != nil {
		t.Fatalf("json.Unmarshal() error: %v", err)
	}
	if body.Status != "ok" || body.APIVersion != "1.0.0" || body.SchemaVersion != 2 {
		t.Fatalf("unexpected health body: %+v", body)
	}
}

func TestCategoryEndpointsCRUD(t *testing.T) {
	c := newTestContainer(t)

	// 1. Create
	req := httptest.NewRequest(http.MethodPost, "/api/v1/categories", bytes.NewBufferString(`{"name":"Makan","type":"expense"}`))
	req.Header.Set("Content-Type", "application/json")
	rec := httptest.NewRecorder()
	c.Handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusCreated {
		t.Fatalf("POST /categories status = %d, want 201 (body: %s)", rec.Code, rec.Body.String())
	}
	var created domain.Category
	if err := json.Unmarshal(rec.Body.Bytes(), &created); err != nil {
		t.Fatalf("Unmarshal created category error: %v", err)
	}
	if created.ID <= 0 || created.Name != "Makan" || created.Type != domain.CategoryExpense || !created.IsActive {
		t.Fatalf("unexpected created category: %+v", created)
	}
	if loc := rec.Header().Get("Location"); loc != fmt.Sprintf("/api/v1/categories/%d", created.ID) {
		t.Fatalf("Location = %q, want /api/v1/categories/%d", loc, created.ID)
	}

	// 2. Duplicate conflict (409)
	reqDup := httptest.NewRequest(http.MethodPost, "/api/v1/categories", bytes.NewBufferString(`{"name":"makan","type":"expense"}`))
	recDup := httptest.NewRecorder()
	c.Handler.ServeHTTP(recDup, reqDup)
	if recDup.Code != http.StatusConflict {
		t.Fatalf("duplicate POST status = %d, want 409", recDup.Code)
	}

	// 3. List
	reqList := httptest.NewRequest(http.MethodGet, "/api/v1/categories?type=expense&active_only=true", nil)
	recList := httptest.NewRecorder()
	c.Handler.ServeHTTP(recList, reqList)
	if recList.Code != http.StatusOK {
		t.Fatalf("GET /categories status = %d, want 200", recList.Code)
	}
	var listResp struct {
		Items []domain.Category `json:"items"`
	}
	if err := json.Unmarshal(recList.Body.Bytes(), &listResp); err != nil {
		t.Fatalf("Unmarshal list error: %v", err)
	}
	if len(listResp.Items) != 1 || listResp.Items[0].ID != created.ID {
		t.Fatalf("unexpected list response: %+v", listResp)
	}

	// 4. GetByID
	reqGet := httptest.NewRequest(http.MethodGet, fmt.Sprintf("/api/v1/categories/%d", created.ID), nil)
	recGet := httptest.NewRecorder()
	c.Handler.ServeHTTP(recGet, reqGet)
	if recGet.Code != http.StatusOK {
		t.Fatalf("GET /categories/{id} status = %d, want 200", recGet.Code)
	}

	// 5. Patch
	reqPatch := httptest.NewRequest(http.MethodPatch, fmt.Sprintf("/api/v1/categories/%d", created.ID), bytes.NewBufferString(`{"name":"Makan & Minum","is_active":false}`))
	recPatch := httptest.NewRecorder()
	c.Handler.ServeHTTP(recPatch, reqPatch)
	if recPatch.Code != http.StatusOK {
		t.Fatalf("PATCH /categories/{id} status = %d, want 200 (body: %s)", recPatch.Code, recPatch.Body.String())
	}
	var updated domain.Category
	if err := json.Unmarshal(recPatch.Body.Bytes(), &updated); err != nil {
		t.Fatalf("Unmarshal updated category error: %v", err)
	}
	if updated.Name != "Makan & Minum" || updated.IsActive {
		t.Fatalf("unexpected updated category: %+v", updated)
	}

	// 6. Delete
	reqDel := httptest.NewRequest(http.MethodDelete, fmt.Sprintf("/api/v1/categories/%d", created.ID), nil)
	recDel := httptest.NewRecorder()
	c.Handler.ServeHTTP(recDel, reqDel)
	if recDel.Code != http.StatusNoContent {
		t.Fatalf("DELETE /categories/{id} status = %d, want 204", recDel.Code)
	}

	// 7. Get after delete -> 404
	reqGetAfter := httptest.NewRequest(http.MethodGet, fmt.Sprintf("/api/v1/categories/%d", created.ID), nil)
	recGetAfter := httptest.NewRecorder()
	c.Handler.ServeHTTP(recGetAfter, reqGetAfter)
	if recGetAfter.Code != http.StatusNotFound {
		t.Fatalf("GET deleted category status = %d, want 404", recGetAfter.Code)
	}
}

func TestCategoryValidationErrors(t *testing.T) {
	c := newTestContainer(t)

	req := httptest.NewRequest(http.MethodPost, "/api/v1/categories", bytes.NewBufferString(`{"name":"","type":"invalid"}`))
	rec := httptest.NewRecorder()
	c.Handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusUnprocessableEntity {
		t.Fatalf("status = %d, want 422", rec.Code)
	}
	var env httpx.ErrorResponse
	if err := json.Unmarshal(rec.Body.Bytes(), &env); err != nil {
		t.Fatalf("Unmarshal error: %v", err)
	}
	if env.Error.Code != "VALIDATION_ERROR" || len(env.Error.Details) != 2 {
		t.Fatalf("unexpected validation error: %+v", env)
	}
}

type failingPinger struct{}

func (failingPinger) Ping(context.Context) error {
	return errors.New("db down")
}

func TestHealthEndpointReturns503WhenDBUnavailable(t *testing.T) {
	h := handler.NewHealthHandler("1.0.0", 2, failingPinger{})
	req := httptest.NewRequest(http.MethodGet, "/api/v1/health", nil)
	rec := httptest.NewRecorder()
	h.Get(rec, req)

	if rec.Code != http.StatusServiceUnavailable {
		t.Fatalf("status = %d, want 503", rec.Code)
	}
	var env httpx.ErrorResponse
	if err := json.Unmarshal(rec.Body.Bytes(), &env); err != nil {
		t.Fatalf("json.Unmarshal() error: %v", err)
	}
	if env.Error.Code != "SERVICE_UNAVAILABLE" {
		t.Fatalf("error.code = %q, want SERVICE_UNAVAILABLE", env.Error.Code)
	}
}

func TestContainerNotFoundEnvelope(t *testing.T) {
	c := newTestContainer(t)

	for _, path := range []string{"/api/v1/does-not-exist", "/unknown"} {
		req := httptest.NewRequest(http.MethodGet, path, nil)
		rec := httptest.NewRecorder()
		c.Handler.ServeHTTP(rec, req)

		if rec.Code != http.StatusNotFound {
			t.Fatalf("%s status = %d, want 404", path, rec.Code)
		}

		var env httpx.ErrorResponse
		if err := json.Unmarshal(rec.Body.Bytes(), &env); err != nil {
			t.Fatalf("%s json.Unmarshal() error: %v", path, err)
		}
		if env.Error.Code != "NOT_FOUND" {
			t.Fatalf("%s error.code = %q, want NOT_FOUND", path, env.Error.Code)
		}
	}
}

func TestContainerCORSPreflight(t *testing.T) {
	c := newTestContainer(t)

	req := httptest.NewRequest(http.MethodOptions, "/api/v1/health", nil)
	req.Header.Set("Origin", "http://localhost:5173")
	rec := httptest.NewRecorder()
	c.Handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusNoContent {
		t.Fatalf("OPTIONS status = %d, want 204", rec.Code)
	}
	if got := rec.Header().Get("Access-Control-Allow-Origin"); got != "http://localhost:5173" {
		t.Fatalf("Access-Control-Allow-Origin = %q, want %q", got, "http://localhost:5173")
	}
}

func TestRecoverMiddleware(t *testing.T) {
	panicking := http.HandlerFunc(func(http.ResponseWriter, *http.Request) {
		panic("boom")
	})
	h := middleware.Chain(panicking, middleware.Recover(discardLogger()))

	req := httptest.NewRequest(http.MethodGet, "/", nil)
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)

	if rec.Code != http.StatusInternalServerError {
		t.Fatalf("status = %d, want 500", rec.Code)
	}
	var env httpx.ErrorResponse
	if err := json.Unmarshal(rec.Body.Bytes(), &env); err != nil {
		t.Fatalf("json.Unmarshal() error: %v", err)
	}
	if env.Error.Code != "INTERNAL_ERROR" {
		t.Fatalf("error.code = %q, want INTERNAL_ERROR", env.Error.Code)
	}
}
