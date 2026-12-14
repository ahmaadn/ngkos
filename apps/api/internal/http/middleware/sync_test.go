package middleware

import (
	"context"
	"errors"
	"io"
	"log/slog"
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestSyncAfterWriteMiddleware(t *testing.T) {
	logger := slog.New(slog.NewTextHandler(io.Discard, nil))

	t.Run("nil callback returns next unchanged", func(t *testing.T) {
		if mw := SyncAfterWrite(logger, nil); mw != nil {
			t.Fatal("expected nil middleware when callback is nil")
		}
	})

	cases := []struct {
		name       string
		method     string
		statusCode int
		pushErr    error
		wantCalls  int
	}{
		{name: "GET skipped", method: http.MethodGet, statusCode: http.StatusOK, wantCalls: 0},
		{name: "OPTIONS skipped", method: http.MethodOptions, statusCode: http.StatusNoContent, wantCalls: 0},
		{name: "POST 201 triggers push", method: http.MethodPost, statusCode: http.StatusCreated, wantCalls: 1},
		{name: "POST 401 still triggers push", method: http.MethodPost, statusCode: http.StatusUnauthorized, wantCalls: 1},
		{name: "PATCH 200 triggers push", method: http.MethodPatch, statusCode: http.StatusOK, wantCalls: 1},
		{name: "PUT 200 triggers push", method: http.MethodPut, statusCode: http.StatusOK, wantCalls: 1},
		{name: "DELETE 204 triggers push", method: http.MethodDelete, statusCode: http.StatusNoContent, wantCalls: 1},
		{name: "POST 500 skipped", method: http.MethodPost, statusCode: http.StatusInternalServerError, wantCalls: 0},
		{name: "push error does not fail response", method: http.MethodPost, statusCode: http.StatusCreated, pushErr: errors.New("offline"), wantCalls: 1},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			calls := 0
			mw := SyncAfterWrite(logger, func(ctx context.Context) error {
				if ctx.Err() != nil {
					t.Fatalf("expected non-canceled context, got %v", ctx.Err())
				}
				calls++
				return tc.pushErr
			})

			h := mw(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
				w.WriteHeader(tc.statusCode)
			}))

			ctx, cancel := context.WithCancel(context.Background())
			req := httptest.NewRequest(tc.method, "/api/v1/categories", nil).WithContext(ctx)
			cancel() // simulate client disconnect after response write
			rec := httptest.NewRecorder()
			h.ServeHTTP(rec, req)

			if rec.Code != tc.statusCode {
				t.Fatalf("status = %d, want %d", rec.Code, tc.statusCode)
			}
			if calls != tc.wantCalls {
				t.Fatalf("afterWrite calls = %d, want %d", calls, tc.wantCalls)
			}
		})
	}
}
