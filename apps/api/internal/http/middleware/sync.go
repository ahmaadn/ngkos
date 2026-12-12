package middleware

import (
	"context"
	"log/slog"
	"net/http"
)

// SyncAfterWrite invokes afterWrite after mutating HTTP requests (POST, PUT, PATCH, DELETE)
// that complete without a 5xx server error.
func SyncAfterWrite(logger *slog.Logger, afterWrite func(context.Context) error) Middleware {
	if afterWrite == nil {
		return nil
	}
	if logger == nil {
		logger = slog.Default()
	}

	return func(next http.Handler) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if !isMutatingMethod(r.Method) {
				next.ServeHTTP(w, r)
				return
			}

			rec := &statusRecorder{ResponseWriter: w, status: http.StatusOK}
			next.ServeHTTP(rec, r)

			if rec.status >= http.StatusInternalServerError {
				return
			}

			if err := afterWrite(context.WithoutCancel(r.Context())); err != nil {
				logger.WarnContext(r.Context(), "turso auto-push after request failed",
					"method", r.Method,
					"path", r.URL.Path,
					"request_id", GetRequestID(r.Context()),
					"error", err,
				)
			}
		})
	}
}

func isMutatingMethod(method string) bool {
	switch method {
	case http.MethodPost, http.MethodPut, http.MethodPatch, http.MethodDelete:
		return true
	default:
		return false
	}
}
