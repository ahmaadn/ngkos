package middleware

import (
	"math"
	"net"
	"net/http"
	"strconv"
	"strings"
	"sync"
	"time"

	"ngkos/api/internal/http/httpx"
)

// RateLimitConfig configures a per-key fixed-window HTTP rate limiter.
type RateLimitConfig struct {
	MaxRequests int
	Window      time.Duration
	KeyFunc     func(*http.Request) string
	Now         func() time.Time
	Message     string
}

type rateBucket struct {
	count   int
	resetAt time.Time
}

// RateLimit enforces a per-key fixed-window request limit and responds with 429 RATE_LIMITED when exceeded.
func RateLimit(cfg RateLimitConfig) Middleware {
	if cfg.MaxRequests <= 0 || cfg.Window <= 0 {
		return func(next http.Handler) http.Handler { return next }
	}

	keyFn := cfg.KeyFunc
	if keyFn == nil {
		keyFn = ClientIP
	}
	nowFn := cfg.Now
	if nowFn == nil {
		nowFn = func() time.Time { return time.Now().UTC() }
	}
	message := strings.TrimSpace(cfg.Message)
	if message == "" {
		message = "Terlalu banyak permintaan. Coba lagi nanti."
	}

	var (
		mu          sync.Mutex
		buckets     = make(map[string]*rateBucket)
		lastCleanup = nowFn()
	)

	return func(next http.Handler) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			key := strings.TrimSpace(keyFn(r))
			if key == "" {
				key = "unknown"
			}

			now := nowFn().UTC()

			mu.Lock()
			if len(buckets) > 0 && !now.Before(lastCleanup.Add(cfg.Window)) {
				for k, b := range buckets {
					if !now.Before(b.resetAt) {
						delete(buckets, k)
					}
				}
				lastCleanup = now
			}

			bucket, exists := buckets[key]
			if !exists || !now.Before(bucket.resetAt) {
				bucket = &rateBucket{
					count:   0,
					resetAt: now.Add(cfg.Window),
				}
				buckets[key] = bucket
			}

			if bucket.count >= cfg.MaxRequests {
				retryAfter := int(math.Ceil(bucket.resetAt.Sub(now).Seconds()))
				if retryAfter < 1 {
					retryAfter = 1
				}
				resetUnix := bucket.resetAt.Unix()
				mu.Unlock()

				w.Header().Set("X-RateLimit-Limit", strconv.Itoa(cfg.MaxRequests))
				w.Header().Set("X-RateLimit-Remaining", "0")
				w.Header().Set("X-RateLimit-Reset", strconv.FormatInt(resetUnix, 10))
				w.Header().Set("Retry-After", strconv.Itoa(retryAfter))
				httpx.Error(w, http.StatusTooManyRequests, "RATE_LIMITED", message)
				return
			}

			bucket.count++
			remaining := cfg.MaxRequests - bucket.count
			resetUnix := bucket.resetAt.Unix()
			mu.Unlock()

			w.Header().Set("X-RateLimit-Limit", strconv.Itoa(cfg.MaxRequests))
			w.Header().Set("X-RateLimit-Remaining", strconv.Itoa(remaining))
			w.Header().Set("X-RateLimit-Reset", strconv.FormatInt(resetUnix, 10))
			next.ServeHTTP(w, r)
		})
	}
}

// ClientIP extracts the client IP from r.RemoteAddr without trusting spoofable forwarding headers.
func ClientIP(r *http.Request) string {
	raw := strings.TrimSpace(r.RemoteAddr)
	if raw == "" {
		return "unknown"
	}
	if host, _, err := net.SplitHostPort(raw); err == nil && strings.TrimSpace(host) != "" {
		return strings.TrimSpace(host)
	}
	return raw
}
