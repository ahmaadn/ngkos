package middleware

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"ngkos/api/internal/http/httpx"
)

func TestRateLimitMiddleware(t *testing.T) {
	now := time.Date(2026, 12, 12, 14, 0, 0, 0, time.UTC)
	mw := RateLimit(RateLimitConfig{
		MaxRequests: 2,
		Window:      time.Minute,
		Now:         func() time.Time { return now },
	})

	h := mw(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusOK)
	}))

	sendFrom := func(remoteAddr string) *httptest.ResponseRecorder {
		req := httptest.NewRequest(http.MethodPost, "/api/v1/auth/login", nil)
		req.RemoteAddr = remoteAddr
		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, req)
		return rec
	}

	// 1st and 2nd requests succeed for IP A
	if rec := sendFrom("192.0.2.10:1234"); rec.Code != http.StatusOK || rec.Header().Get("X-RateLimit-Remaining") != "1" {
		t.Fatalf("1st request = (%d, remaining=%q), want (200, 1)", rec.Code, rec.Header().Get("X-RateLimit-Remaining"))
	}
	if rec := sendFrom("192.0.2.10:5678"); rec.Code != http.StatusOK || rec.Header().Get("X-RateLimit-Remaining") != "0" {
		t.Fatalf("2nd request = (%d, remaining=%q), want (200, 0)", rec.Code, rec.Header().Get("X-RateLimit-Remaining"))
	}

	// 3rd request from IP A hits 429 RATE_LIMITED
	recBlocked := sendFrom("192.0.2.10:9999")
	if recBlocked.Code != http.StatusTooManyRequests {
		t.Fatalf("3rd request status = %d, want 429", recBlocked.Code)
	}
	if recBlocked.Header().Get("Retry-After") != "60" {
		t.Fatalf("Retry-After = %q, want 60", recBlocked.Header().Get("Retry-After"))
	}
	var env httpx.ErrorResponse
	if err := json.Unmarshal(recBlocked.Body.Bytes(), &env); err != nil {
		t.Fatalf("Unmarshal error: %v", err)
	}
	if env.Error.Code != "RATE_LIMITED" {
		t.Fatalf("error.code = %q, want RATE_LIMITED", env.Error.Code)
	}

	// Different IP B still has its own quota
	if rec := sendFrom("192.0.2.20:1111"); rec.Code != http.StatusOK {
		t.Fatalf("other IP status = %d, want 200", rec.Code)
	}

	// Advancing past window resets quota for IP A
	now = now.Add(61 * time.Second)
	if rec := sendFrom("192.0.2.10:1234"); rec.Code != http.StatusOK || rec.Header().Get("X-RateLimit-Remaining") != "1" {
		t.Fatalf("after window reset = (%d, remaining=%q), want (200, 1)", rec.Code, rec.Header().Get("X-RateLimit-Remaining"))
	}
}
