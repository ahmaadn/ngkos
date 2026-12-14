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
	"ngkos/api/internal/http/httpx"
	"ngkos/api/internal/http/middleware"
	"ngkos/api/internal/modules/auth"
	"ngkos/api/internal/modules/books"
	"ngkos/api/internal/modules/categories"
	"ngkos/api/internal/modules/health"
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
			Path:            ":memory:",
			MaxOpenConns:    1,
			MaxIdleConns:    1,
			ConnMaxLifetime: time.Minute,
			PingTimeout:     2 * time.Second,
			AutoMigrate:     true,
		},
		Auth: config.AuthConfig{
			JWT: config.JWTConfig{
				SecretKey:        "test-jwt-access-secret-key-32-chars!!",
				RefreshSecret:    "test-jwt-refresh-secret-key-32-chars!",
				Algorithm:        "HS256",
				ExpiresIn:        15 * time.Minute,
				RefreshExpiresIn: 7 * 24 * time.Hour,
				Issuer:           "ngkos-api",
				Audience:         "ngkos-client",
			},
			APIKey: config.APIKeyConfig{
				Prefix:             "ngk_",
				HashSecret:         "test-api-key-hash-secret-32-chars-min",
				DefaultExpiresDays: 90,
			},
			Session: config.SessionConfig{
				CookieName:         "ngkos_session",
				TTL:                7 * 24 * time.Hour,
				CookieSecure:       false,
				CookieSameSite:     "lax",
				LoginMaxAttempts:   5,
				LoginAttemptWindow: 15 * time.Minute,
				PasswordResetTTL:   30 * time.Minute,
			},
			RateLimit: config.RateLimitConfig{
				RegisterMax:    5,
				RegisterWindow: time.Minute,
				LoginMax:       10,
				LoginWindow:    time.Minute,
			},
		},
	}
}

func registerAndGetCookie(t *testing.T, c *app.Container, name, email, password string) (*http.Cookie, auth.AuthResponse) {
	t.Helper()
	payload := fmt.Sprintf(`{"name":%q,"email":%q,"password":%q}`, name, email, password)
	req := httptest.NewRequest(http.MethodPost, "/api/v1/auth/register", bytes.NewBufferString(payload))
	req.Header.Set("Content-Type", "application/json")
	rec := httptest.NewRecorder()
	c.Handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusCreated {
		t.Fatalf("POST /auth/register status = %d, want 201 (body: %s)", rec.Code, rec.Body.String())
	}

	var sessionCookie *http.Cookie
	for _, ck := range rec.Result().Cookies() {
		if ck.Name == c.Config.Auth.Session.CookieName {
			sessionCookie = ck
			break
		}
	}
	if sessionCookie == nil || sessionCookie.Value == "" || !sessionCookie.HttpOnly {
		t.Fatalf("expected HttpOnly session cookie %q, got %+v", c.Config.Auth.Session.CookieName, sessionCookie)
	}

	var body auth.AuthResponse
	if err := json.Unmarshal(rec.Body.Bytes(), &body); err != nil {
		t.Fatalf("Unmarshal register response error: %v", err)
	}
	return sessionCookie, body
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
	if got := rec.Header().Get("Access-Control-Allow-Credentials"); got != "true" {
		t.Fatalf("Access-Control-Allow-Credentials = %q, want true", got)
	}

	var body health.Status
	if err := json.Unmarshal(rec.Body.Bytes(), &body); err != nil {
		t.Fatalf("json.Unmarshal() error: %v", err)
	}
	if body.Status != "ok" || body.APIVersion != "1.0.0" || body.SchemaVersion != 2 {
		t.Fatalf("unexpected health body: %+v", body)
	}
}

func TestCategoryEndpointsCRUD(t *testing.T) {
	c := newTestContainer(t)

	// Unauthenticated request must return 401
	reqUnauth := httptest.NewRequest(http.MethodGet, "/api/v1/categories", nil)
	recUnauth := httptest.NewRecorder()
	c.Handler.ServeHTTP(recUnauth, reqUnauth)
	if recUnauth.Code != http.StatusUnauthorized {
		t.Fatalf("unauthenticated GET /categories status = %d, want 401", recUnauth.Code)
	}

	cookie, _ := registerAndGetCookie(t, c, "Budi", "budi@example.com", "password-12345")

	// 1. Create
	req := httptest.NewRequest(http.MethodPost, "/api/v1/categories", bytes.NewBufferString(`{"name":"Makan","type":"expense"}`))
	req.Header.Set("Content-Type", "application/json")
	req.AddCookie(cookie)
	rec := httptest.NewRecorder()
	c.Handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusCreated {
		t.Fatalf("POST /categories status = %d, want 201 (body: %s)", rec.Code, rec.Body.String())
	}
	var created categories.Category
	if err := json.Unmarshal(rec.Body.Bytes(), &created); err != nil {
		t.Fatalf("Unmarshal created category error: %v", err)
	}
	if created.ID <= 0 || created.Name != "Makan" || created.Type != categories.TypeExpense || !created.IsActive {
		t.Fatalf("unexpected created category: %+v", created)
	}
	if loc := rec.Header().Get("Location"); loc != fmt.Sprintf("/api/v1/categories/%d", created.ID) {
		t.Fatalf("Location = %q, want /api/v1/categories/%d", loc, created.ID)
	}

	// 2. Duplicate conflict (409)
	reqDup := httptest.NewRequest(http.MethodPost, "/api/v1/categories", bytes.NewBufferString(`{"name":"makan","type":"expense"}`))
	reqDup.AddCookie(cookie)
	recDup := httptest.NewRecorder()
	c.Handler.ServeHTTP(recDup, reqDup)
	if recDup.Code != http.StatusConflict {
		t.Fatalf("duplicate POST status = %d, want 409", recDup.Code)
	}

	// 3. List
	reqList := httptest.NewRequest(http.MethodGet, "/api/v1/categories?type=expense&active_only=true", nil)
	reqList.AddCookie(cookie)
	recList := httptest.NewRecorder()
	c.Handler.ServeHTTP(recList, reqList)
	if recList.Code != http.StatusOK {
		t.Fatalf("GET /categories status = %d, want 200", recList.Code)
	}
	var listResp categories.ListResponse
	if err := json.Unmarshal(recList.Body.Bytes(), &listResp); err != nil {
		t.Fatalf("Unmarshal list error: %v", err)
	}
	if len(listResp.Items) != 1 || listResp.Items[0].ID != created.ID {
		t.Fatalf("unexpected list response: %+v", listResp)
	}

	// 4. GetByID
	reqGet := httptest.NewRequest(http.MethodGet, fmt.Sprintf("/api/v1/categories/%d", created.ID), nil)
	reqGet.AddCookie(cookie)
	recGet := httptest.NewRecorder()
	c.Handler.ServeHTTP(recGet, reqGet)
	if recGet.Code != http.StatusOK {
		t.Fatalf("GET /categories/{id} status = %d, want 200", recGet.Code)
	}

	// 5. Patch
	reqPatch := httptest.NewRequest(http.MethodPatch, fmt.Sprintf("/api/v1/categories/%d", created.ID), bytes.NewBufferString(`{"name":"Makan & Minum","is_active":false}`))
	reqPatch.AddCookie(cookie)
	recPatch := httptest.NewRecorder()
	c.Handler.ServeHTTP(recPatch, reqPatch)
	if recPatch.Code != http.StatusOK {
		t.Fatalf("PATCH /categories/{id} status = %d, want 200 (body: %s)", recPatch.Code, recPatch.Body.String())
	}
	var updated categories.Category
	if err := json.Unmarshal(recPatch.Body.Bytes(), &updated); err != nil {
		t.Fatalf("Unmarshal updated category error: %v", err)
	}
	if updated.Name != "Makan & Minum" || updated.IsActive {
		t.Fatalf("unexpected updated category: %+v", updated)
	}

	// 6. Delete
	reqDel := httptest.NewRequest(http.MethodDelete, fmt.Sprintf("/api/v1/categories/%d", created.ID), nil)
	reqDel.AddCookie(cookie)
	recDel := httptest.NewRecorder()
	c.Handler.ServeHTTP(recDel, reqDel)
	if recDel.Code != http.StatusNoContent {
		t.Fatalf("DELETE /categories/{id} status = %d, want 204", recDel.Code)
	}

	// 7. Get after delete -> 404
	reqGetAfter := httptest.NewRequest(http.MethodGet, fmt.Sprintf("/api/v1/categories/%d", created.ID), nil)
	reqGetAfter.AddCookie(cookie)
	recGetAfter := httptest.NewRecorder()
	c.Handler.ServeHTTP(recGetAfter, reqGetAfter)
	if recGetAfter.Code != http.StatusNotFound {
		t.Fatalf("GET deleted category status = %d, want 404", recGetAfter.Code)
	}
}

func TestCategoryValidationErrors(t *testing.T) {
	c := newTestContainer(t)
	cookie, _ := registerAndGetCookie(t, c, "Budi", "budi@example.com", "password-12345")

	req := httptest.NewRequest(http.MethodPost, "/api/v1/categories", bytes.NewBufferString(`{"name":"","type":"invalid"}`))
	req.AddCookie(cookie)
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

func TestAuthWebSessionCLITokenAndJWTFlows(t *testing.T) {
	c := newTestContainer(t)

	// 1. Register user + receive HttpOnly cookie + JWT tokens
	cookie, regBody := registerAndGetCookie(t, c, "Budi Kos", "budi@example.com", "password-aman-123")
	if regBody.AccessToken == "" || regBody.RefreshToken == "" || regBody.TokenType != "Bearer" {
		t.Fatalf("expected JWT access & refresh tokens in register response, got %+v", regBody)
	}

	// 2. Web session cookie accesses /auth/me
	reqMe := httptest.NewRequest(http.MethodGet, "/api/v1/auth/me", nil)
	reqMe.AddCookie(cookie)
	recMe := httptest.NewRecorder()
	c.Handler.ServeHTTP(recMe, reqMe)
	if recMe.Code != http.StatusOK {
		t.Fatalf("GET /auth/me (cookie) status = %d, want 200 (body: %s)", recMe.Code, recMe.Body.String())
	}
	var meSess auth.IdentityResponse
	if err := json.Unmarshal(recMe.Body.Bytes(), &meSess); err != nil {
		t.Fatalf("Unmarshal /auth/me error: %v", err)
	}
	if meSess.AuthMethod != auth.MethodSession || meSess.User.Email != "budi@example.com" {
		t.Fatalf("unexpected /auth/me session identity: %+v", meSess)
	}

	// 3. Logged-in web user creates CLI API token ("laptop-windows")
	reqCreateTok := httptest.NewRequest(http.MethodPost, "/api/v1/auth/tokens", bytes.NewBufferString(`{"name":"laptop-windows"}`))
	reqCreateTok.AddCookie(cookie)
	recCreateTok := httptest.NewRecorder()
	c.Handler.ServeHTTP(recCreateTok, reqCreateTok)
	if recCreateTok.Code != http.StatusCreated {
		t.Fatalf("POST /auth/tokens status = %d, want 201 (body: %s)", recCreateTok.Code, recCreateTok.Body.String())
	}
	var tokResp auth.CreateTokenResponse
	if err := json.Unmarshal(recCreateTok.Body.Bytes(), &tokResp); err != nil {
		t.Fatalf("Unmarshal create token error: %v", err)
	}
	if tokResp.PlainTextKey == "" || tokResp.APIKey.TokenPrefix == "" {
		t.Fatalf("unexpected create token response: %+v", tokResp)
	}

	// 4. CLI uses Bearer ngk_... on /me and /categories
	reqCLIMe := httptest.NewRequest(http.MethodGet, "/api/v1/me", nil)
	reqCLIMe.Header.Set("Authorization", "Bearer "+tokResp.PlainTextKey)
	recCLIMe := httptest.NewRecorder()
	c.Handler.ServeHTTP(recCLIMe, reqCLIMe)
	if recCLIMe.Code != http.StatusOK {
		t.Fatalf("GET /me (Bearer ngk_) status = %d, want 200 (body: %s)", recCLIMe.Code, recCLIMe.Body.String())
	}
	var meCLI auth.IdentityResponse
	if err := json.Unmarshal(recCLIMe.Body.Bytes(), &meCLI); err != nil {
		t.Fatalf("Unmarshal /me error: %v", err)
	}
	if meCLI.AuthMethod != auth.MethodAPIToken || meCLI.APIKeyID == nil || *meCLI.APIKeyID != tokResp.APIKey.ID {
		t.Fatalf("unexpected CLI identity: %+v", meCLI)
	}

	// 5. JWT Bearer auth & refresh rotation
	reqJWTMe := httptest.NewRequest(http.MethodGet, "/api/v1/auth/me", nil)
	reqJWTMe.Header.Set("Authorization", "Bearer "+regBody.AccessToken)
	recJWTMe := httptest.NewRecorder()
	c.Handler.ServeHTTP(recJWTMe, reqJWTMe)
	if recJWTMe.Code != http.StatusOK {
		t.Fatalf("GET /auth/me (JWT) status = %d, want 200", recJWTMe.Code)
	}
	var meJWT auth.IdentityResponse
	if err := json.Unmarshal(recJWTMe.Body.Bytes(), &meJWT); err != nil {
		t.Fatalf("Unmarshal /auth/me JWT error: %v", err)
	}
	if meJWT.AuthMethod != auth.MethodJWT {
		t.Fatalf("expected jwt auth_method, got %q", meJWT.AuthMethod)
	}

	reqRefresh := httptest.NewRequest(http.MethodPost, "/api/v1/auth/refresh", bytes.NewBufferString(fmt.Sprintf(`{"refresh_token":%q}`, regBody.RefreshToken)))
	recRefresh := httptest.NewRecorder()
	c.Handler.ServeHTTP(recRefresh, reqRefresh)
	if recRefresh.Code != http.StatusOK {
		t.Fatalf("POST /auth/refresh status = %d, want 200 (body: %s)", recRefresh.Code, recRefresh.Body.String())
	}

	// 6. Logout deletes web_sessions row and clears cookie; old cookie fails with 401
	reqLogout := httptest.NewRequest(http.MethodPost, "/api/v1/auth/logout", nil)
	reqLogout.AddCookie(cookie)
	recLogout := httptest.NewRecorder()
	c.Handler.ServeHTTP(recLogout, reqLogout)
	if recLogout.Code != http.StatusNoContent {
		t.Fatalf("POST /auth/logout status = %d, want 204", recLogout.Code)
	}
	reqMeAfterLogout := httptest.NewRequest(http.MethodGet, "/api/v1/auth/me", nil)
	reqMeAfterLogout.AddCookie(cookie)
	recMeAfterLogout := httptest.NewRecorder()
	c.Handler.ServeHTTP(recMeAfterLogout, reqMeAfterLogout)
	if recMeAfterLogout.Code != http.StatusUnauthorized {
		t.Fatalf("GET /auth/me after logout status = %d, want 401", recMeAfterLogout.Code)
	}

	// 7. Re-login issues a new session cookie, then revoke CLI token
	reqLogin := httptest.NewRequest(http.MethodPost, "/api/v1/auth/login", bytes.NewBufferString(`{"email":"budi@example.com","password":"password-aman-123"}`))
	recLogin := httptest.NewRecorder()
	c.Handler.ServeHTTP(recLogin, reqLogin)
	if recLogin.Code != http.StatusOK {
		t.Fatalf("POST /auth/login status = %d, want 200 (body: %s)", recLogin.Code, recLogin.Body.String())
	}
	var newCookie *http.Cookie
	for _, ck := range recLogin.Result().Cookies() {
		if ck.Name == c.Config.Auth.Session.CookieName && ck.Value != "" {
			newCookie = ck
			break
		}
	}
	if newCookie == nil {
		t.Fatal("expected new session cookie after login")
	}

	reqRevoke := httptest.NewRequest(http.MethodDelete, fmt.Sprintf("/api/v1/auth/tokens/%d", tokResp.APIKey.ID), nil)
	reqRevoke.AddCookie(newCookie)
	recRevoke := httptest.NewRecorder()
	c.Handler.ServeHTTP(recRevoke, reqRevoke)
	if recRevoke.Code != http.StatusNoContent {
		t.Fatalf("DELETE /auth/tokens/{id} status = %d, want 204", recRevoke.Code)
	}

	reqCLIRevoked := httptest.NewRequest(http.MethodGet, "/api/v1/me", nil)
	reqCLIRevoked.Header.Set("Authorization", "Bearer "+tokResp.PlainTextKey)
	recCLIRevoked := httptest.NewRecorder()
	c.Handler.ServeHTTP(recCLIRevoked, reqCLIRevoked)
	if recCLIRevoked.Code != http.StatusUnauthorized {
		t.Fatalf("GET /me with revoked CLI token status = %d, want 401", recCLIRevoked.Code)
	}
}

func TestAuthEndpointsRateLimiting(t *testing.T) {
	cfg := testConfig()
	cfg.Auth.RateLimit = config.RateLimitConfig{
		RegisterMax:    2,
		RegisterWindow: time.Minute,
		LoginMax:       2,
		LoginWindow:    time.Minute,
	}
	c, err := app.New(context.Background(), cfg, discardLogger())
	if err != nil {
		t.Fatalf("app.New() error: %v", err)
	}
	t.Cleanup(func() { _ = c.Close() })

	// 1-2. Register allows up to RegisterMax=2 from same IP
	for i := 1; i <= 2; i++ {
		body := fmt.Sprintf(`{"name":"User %d","email":"user%d@example.com","password":"password-12345"}`, i, i)
		req := httptest.NewRequest(http.MethodPost, "/api/v1/auth/register", bytes.NewBufferString(body))
		req.RemoteAddr = "198.51.100.10:1234"
		rec := httptest.NewRecorder()
		c.Handler.ServeHTTP(rec, req)
		if rec.Code != http.StatusCreated {
			t.Fatalf("register #%d status = %d, want 201 (body: %s)", i, rec.Code, rec.Body.String())
		}
	}

	// 3rd register from same IP returns 429 RATE_LIMITED
	reqRegLimited := httptest.NewRequest(http.MethodPost, "/api/v1/auth/register", bytes.NewBufferString(`{"name":"User 3","email":"user3@example.com","password":"password-12345"}`))
	reqRegLimited.RemoteAddr = "198.51.100.10:5678"
	recRegLimited := httptest.NewRecorder()
	c.Handler.ServeHTTP(recRegLimited, reqRegLimited)
	if recRegLimited.Code != http.StatusTooManyRequests {
		t.Fatalf("3rd register status = %d, want 429", recRegLimited.Code)
	}

	// 1-2. Login allows up to LoginMax=2 from same IP
	for i := 1; i <= 2; i++ {
		req := httptest.NewRequest(http.MethodPost, "/api/v1/auth/login", bytes.NewBufferString(`{"email":"user1@example.com","password":"password-12345"}`))
		req.RemoteAddr = "198.51.100.11:1234"
		rec := httptest.NewRecorder()
		c.Handler.ServeHTTP(rec, req)
		if rec.Code != http.StatusOK {
			t.Fatalf("login #%d status = %d, want 200 (body: %s)", i, rec.Code, rec.Body.String())
		}
	}

	// 3rd login from same IP returns 429 RATE_LIMITED
	reqLoginLimited := httptest.NewRequest(http.MethodPost, "/api/v1/auth/login", bytes.NewBufferString(`{"email":"user1@example.com","password":"password-12345"}`))
	reqLoginLimited.RemoteAddr = "198.51.100.11:9999"
	recLoginLimited := httptest.NewRecorder()
	c.Handler.ServeHTTP(recLoginLimited, reqLoginLimited)
	if recLoginLimited.Code != http.StatusTooManyRequests {
		t.Fatalf("3rd login status = %d, want 429", recLoginLimited.Code)
	}
}

type failingPinger struct{}

func (failingPinger) Ping(context.Context) error {
	return errors.New("db down")
}

func TestHealthEndpointReturns503WhenDBUnavailable(t *testing.T) {
	h := health.NewHandler(health.NewService("1.0.0", 2, failingPinger{}))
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
	if got := rec.Header().Get("Access-Control-Allow-Credentials"); got != "true" {
		t.Fatalf("Access-Control-Allow-Credentials = %q, want true", got)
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

func TestPasswordResetRequestEndpoint(t *testing.T) {
	c := newTestContainer(t)
	registerAndGetCookie(t, c, "Sari", "sari@example.com", "password-aman-123")

	req := httptest.NewRequest(http.MethodPost, "/api/v1/auth/password-reset/request", bytes.NewBufferString(`{"email":"sari@example.com"}`))
	req.Header.Set("Content-Type", "application/json")
	rec := httptest.NewRecorder()
	c.Handler.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("POST /auth/password-reset/request status = %d, want 200 (body: %s)", rec.Code, rec.Body.String())
	}

	reqBad := httptest.NewRequest(http.MethodPost, "/api/v1/auth/password-reset/request", bytes.NewBufferString(`{"email":"not-an-email"}`))
	reqBad.Header.Set("Content-Type", "application/json")
	recBad := httptest.NewRecorder()
	c.Handler.ServeHTTP(recBad, reqBad)

	if recBad.Code != http.StatusUnprocessableEntity {
		t.Fatalf("invalid email status = %d, want 422 (body: %s)", recBad.Code, recBad.Body.String())
	}
}

func TestOnboardingAndBooksEndpoints(t *testing.T) {
	c := newTestContainer(t)

	// 1. Initial onboarding check: needs_onboarding=true
	reqOnboard1 := httptest.NewRequest(http.MethodGet, "/api/v1/auth/onboarding", nil)
	recOnboard1 := httptest.NewRecorder()
	c.Handler.ServeHTTP(recOnboard1, reqOnboard1)
	if recOnboard1.Code != http.StatusOK {
		t.Fatalf("GET /auth/onboarding status = %d, want 200", recOnboard1.Code)
	}
	var st1 auth.OnboardingStatusResponse
	if err := json.Unmarshal(recOnboard1.Body.Bytes(), &st1); err != nil {
		t.Fatalf("unmarshal onboarding: %v", err)
	}
	if !st1.NeedsOnboarding || st1.HasUsers {
		t.Fatalf("initial onboarding = %+v, want NeedsOnboarding=true", st1)
	}

	// 2. Register first user -> seeds default book; onboarding becomes false
	cookie, authRes := registerAndGetCookie(t, c, "Ahmad", "ahmad@example.com", "password-aman-123")

	reqOnboard2 := httptest.NewRequest(http.MethodGet, "/api/v1/auth/onboarding", nil)
	recOnboard2 := httptest.NewRecorder()
	c.Handler.ServeHTTP(recOnboard2, reqOnboard2)
	var st2 auth.OnboardingStatusResponse
	if err := json.Unmarshal(recOnboard2.Body.Bytes(), &st2); err != nil {
		t.Fatalf("unmarshal onboarding after register: %v", err)
	}
	if st2.NeedsOnboarding || !st2.HasUsers {
		t.Fatalf("after register onboarding = %+v, want NeedsOnboarding=false", st2)
	}

	// 3. List books using Bearer JWT -> returns seeded Buku Utama
	reqBooks := httptest.NewRequest(http.MethodGet, "/api/v1/books", nil)
	reqBooks.Header.Set("Authorization", "Bearer "+authRes.AccessToken)
	recBooks := httptest.NewRecorder()
	c.Handler.ServeHTTP(recBooks, reqBooks)
	if recBooks.Code != http.StatusOK {
		t.Fatalf("GET /books status = %d, want 200 (body: %s)", recBooks.Code, recBooks.Body.String())
	}
	var listRes books.ListResponse
	if err := json.Unmarshal(recBooks.Body.Bytes(), &listRes); err != nil {
		t.Fatalf("unmarshal books: %v", err)
	}
	if len(listRes.Items) != 1 || listRes.Items[0].Name != "Buku Utama" {
		t.Fatalf("unexpected initial books: %+v", listRes.Items)
	}

	// 4. Create second book using session cookie
	reqCreate := httptest.NewRequest(http.MethodPost, "/api/v1/books", bytes.NewBufferString(`{"name":"Kos Jakarta","color":"amber"}`))
	reqCreate.Header.Set("Content-Type", "application/json")
	reqCreate.AddCookie(cookie)
	recCreate := httptest.NewRecorder()
	c.Handler.ServeHTTP(recCreate, reqCreate)
	if recCreate.Code != http.StatusCreated {
		t.Fatalf("POST /books status = %d, want 201 (body: %s)", recCreate.Code, recCreate.Body.String())
	}
}
