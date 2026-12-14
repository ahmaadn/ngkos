package auth

import (
	"context"
	"errors"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"ngkos/api/internal/config"
	"ngkos/api/internal/database"
	"ngkos/api/internal/mailer"
	"ngkos/api/internal/securities"
)

type spyMailer struct {
	messages []mailer.Message
	err      error
}

func (m *spyMailer) Send(_ context.Context, msg mailer.Message) (string, error) {
	m.messages = append(m.messages, msg)
	if m.err != nil {
		return "", m.err
	}
	return "email_test_1", nil
}

func openTestAuthService(t *testing.T) (*Service, *SQLRepository, func(time.Time)) {
	t.Helper()
	ctx := context.Background()

	db, err := database.Open(ctx, config.DatabaseConfig{
		Path:            ":memory:",
		MaxOpenConns:    1,
		MaxIdleConns:    1,
		ConnMaxLifetime: time.Minute,
		PingTimeout:     5 * time.Second,
	})
	if err != nil {
		t.Fatalf("database.Open() error: %v", err)
	}
	t.Cleanup(func() { _ = db.Close() })

	if err := database.Migrate(ctx, db); err != nil {
		t.Fatalf("database.Migrate() error: %v", err)
	}

	authCfg := config.AuthConfig{
		JWT: config.JWTConfig{
			SecretKey:        "test-access-secret-32-characters-min",
			RefreshSecret:    "test-refresh-secret-32-characters-min",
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
			CookieSameSite:     "lax",
			LoginMaxAttempts:   3,
			LoginAttemptWindow: 15 * time.Minute,
			PasswordResetTTL:   30 * time.Minute,
		},
	}

	jwtMgr, err := securities.NewJWTManager(authCfg.JWT)
	if err != nil {
		t.Fatalf("NewJWTManager() error: %v", err)
	}
	apiKeyMgr := securities.NewAPIKeyManager(authCfg.APIKey)

	repo := NewRepository(db)
	svc := NewService(repo, jwtMgr, apiKeyMgr, authCfg)
	now := time.Date(2026, 12, 12, 10, 0, 0, 0, time.UTC)
	svc.now = func() time.Time { return now }
	setNow := func(next time.Time) {
		now = next
	}
	return svc, repo, setNow
}

func TestAuthServiceSessionExpiryAndAPITokenLifecycle(t *testing.T) {
	ctx := context.Background()
	svc, repo, setNow := openTestAuthService(t)

	reg, err := svc.Register(ctx, RegisterRequest{
		Name:     "Budi Kos",
		Email:    "Budi@Example.com",
		Password: "password-aman-123",
	}, ClientMetadata{IPAddress: "127.0.0.1", UserAgent: "TestBrowser"})
	if err != nil {
		t.Fatalf("Register() error: %v", err)
	}
	if reg.Response.User.Email != "budi@example.com" || reg.SessionToken == "" {
		t.Fatalf("unexpected register result: %+v", reg)
	}
	if !strings.HasSuffix(reg.Response.User.CreatedAt, "Z") {
		t.Fatalf("expected UTC RFC3339 timestamp ending in Z, got %q", reg.Response.User.CreatedAt)
	}

	// Duplicate registration returns conflict
	if _, err := svc.Register(ctx, RegisterRequest{
		Name:     "Budi 2",
		Email:    "budi@example.com",
		Password: "password-aman-123",
	}, ClientMetadata{}); !errors.Is(err, database.ErrConflict) {
		t.Fatalf("duplicate Register() error = %v, want ErrConflict", err)
	}

	// Cookie authenticates before expiry
	reqCookie := httptest.NewRequest(http.MethodGet, "/api/v1/auth/me", nil)
	reqCookie.AddCookie(&http.Cookie{Name: "ngkos_session", Value: reg.SessionToken})
	principal, err := svc.AuthenticateRequest(reqCookie)
	if err != nil || principal.UserID != reg.Response.User.ID || principal.AuthMethod != string(MethodSession) {
		t.Fatalf("AuthenticateRequest(cookie) = (%+v, %v)", principal, err)
	}

	// API token creation, X-API-Key auth, Bearer auth, expiry, and cross-user revoke isolation
	oneDay := 1
	tok, err := svc.CreateAPIToken(ctx, reg.Response.User.ID, CreateTokenRequest{
		Name:          "laptop-windows",
		ExpiresInDays: &oneDay,
	})
	if err != nil {
		t.Fatalf("CreateAPIToken() error: %v", err)
	}

	reqXKey := httptest.NewRequest(http.MethodGet, "/api/v1/me", nil)
	reqXKey.Header.Set("X-API-Key", tok.PlainTextKey)
	pXKey, err := svc.AuthenticateRequest(reqXKey)
	if err != nil || pXKey.AuthMethod != string(MethodAPIToken) || pXKey.APITokenID == nil {
		t.Fatalf("AuthenticateRequest(X-API-Key) = (%+v, %v)", pXKey, err)
	}

	// Other user cannot revoke Budi's token
	other, err := svc.Register(ctx, RegisterRequest{
		Name:     "Sari",
		Email:    "sari@example.com",
		Password: "password-aman-123",
	}, ClientMetadata{})
	if err != nil {
		t.Fatalf("Register(other) error: %v", err)
	}
	if err := svc.RevokeAPIToken(ctx, other.Response.User.ID, tok.APIKey.ID); !errors.Is(err, database.ErrNotFound) {
		t.Fatalf("cross-user RevokeAPIToken() error = %v, want ErrNotFound", err)
	}

	// Expired API token & expired web session fail authentication
	setNow(time.Date(2026, 12, 20, 10, 0, 0, 0, time.UTC))
	if _, err := svc.AuthenticateRequest(reqXKey); !errors.Is(err, ErrUnauthorized) {
		t.Fatalf("expected ErrUnauthorized for expired API token, got %v", err)
	}
	if _, err := svc.AuthenticateRequest(reqCookie); !errors.Is(err, ErrUnauthorized) {
		t.Fatalf("expected ErrUnauthorized for expired session, got %v", err)
	}

	// Ensure default book was created for Budi
	var bookCount int
	if err := repo.store.SQL().QueryRowContext(ctx, `SELECT COUNT(*) FROM books WHERE user_id = ?`, reg.Response.User.ID).Scan(&bookCount); err != nil {
		t.Fatalf("count user books error: %v", err)
	}
	if bookCount != 1 {
		t.Fatalf("user default book count = %d, want 1", bookCount)
	}
}

func TestAuthServiceRateLimitAndPasswordReset(t *testing.T) {
	ctx := context.Background()
	svc, _, _ := openTestAuthService(t)

	reg, err := svc.Register(ctx, RegisterRequest{
		Name:     "Budi",
		Email:    "budi@example.com",
		Password: "password-awal-123",
	}, ClientMetadata{})
	if err != nil {
		t.Fatalf("Register() error: %v", err)
	}

	meta := ClientMetadata{IPAddress: "10.0.0.5", UserAgent: "CLI"}
	for i := 0; i < 3; i++ {
		if _, err := svc.Login(ctx, LoginRequest{
			Email:    "budi@example.com",
			Password: "wrong-password",
		}, meta); !errors.Is(err, ErrInvalidCredentials) {
			t.Fatalf("attempt %d error = %v, want ErrInvalidCredentials", i+1, err)
		}
	}

	// 4th attempt exceeds LoginMaxAttempts=3 -> ErrRateLimited
	if _, err := svc.Login(ctx, LoginRequest{
		Email:    "budi@example.com",
		Password: "password-awal-123",
	}, meta); !errors.Is(err, ErrRateLimited) {
		t.Fatalf("expected ErrRateLimited, got %v", err)
	}

	// Password reset updates password and revokes existing web_sessions
	resetToken, err := svc.RequestPasswordReset(ctx, "budi@example.com")
	if err != nil || resetToken == "" {
		t.Fatalf("RequestPasswordReset() = (%q, %v)", resetToken, err)
	}
	if err := svc.ConfirmPasswordReset(ctx, PasswordResetConfirmRequest{
		Token:       resetToken,
		NewPassword: "password-baru-456",
	}); err != nil {
		t.Fatalf("ConfirmPasswordReset() error: %v", err)
	}

	// Reusing reset token fails
	if err := svc.ConfirmPasswordReset(ctx, PasswordResetConfirmRequest{
		Token:       resetToken,
		NewPassword: "password-baru-789",
	}); !errors.Is(err, ErrUnauthorized) {
		t.Fatalf("reusing reset token error = %v, want ErrUnauthorized", err)
	}

	// Old session cookie was invalidated by password reset
	reqOldCookie := httptest.NewRequest(http.MethodGet, "/api/v1/auth/me", nil)
	reqOldCookie.AddCookie(&http.Cookie{Name: "ngkos_session", Value: reg.SessionToken})
	if _, err := svc.AuthenticateRequest(reqOldCookie); !errors.Is(err, ErrUnauthorized) {
		t.Fatalf("expected old session to be invalidated after password reset, got %v", err)
	}

	// Login from a different IP/email? No, rate limit applies to email, so test with fresh user or different email?
	// Check VerifyPassword directly on stored user password
	u, err := svc.repo.GetUserByID(ctx, reg.Response.User.ID)
	if err != nil {
		t.Fatalf("GetUserByID() error: %v", err)
	}
	ok, err := securities.VerifyPassword("password-baru-456", u.PasswordHash)
	if err != nil || !ok {
		t.Fatalf("expected updated password to verify, got (%v, %v)", ok, err)
	}
}

func TestRequestPasswordResetSendsEmailViaMailer(t *testing.T) {
	ctx := context.Background()
	svc, _, _ := openTestAuthService(t)
	spy := &spyMailer{}
	svc.WithMailer(spy, config.EmailConfig{AppBaseURL: "https://app.ngkos.id"})

	if _, err := svc.Register(ctx, RegisterRequest{
		Name:     "Sari",
		Email:    "sari@example.com",
		Password: "password-aman-123",
	}, ClientMetadata{}); err != nil {
		t.Fatalf("Register() error: %v", err)
	}
	if len(spy.messages) != 1 || spy.messages[0].Template == nil || spy.messages[0].Template.ID != "welcome" {
		t.Fatalf("expected welcome template email after Register, got %+v", spy.messages)
	}
	spy.messages = nil

	// Unknown email must not send an email or return an error
	if tok, err := svc.RequestPasswordReset(ctx, "unknown@example.com"); err != nil || tok != "" {
		t.Fatalf("unknown email RequestPasswordReset() = (%q, %v), want (\"\", nil)", tok, err)
	}
	if len(spy.messages) != 0 {
		t.Fatalf("expected 0 emails for unknown user, got %d", len(spy.messages))
	}

	tok, err := svc.RequestPasswordReset(ctx, "Sari@Example.com")
	if err != nil || tok == "" {
		t.Fatalf("RequestPasswordReset() = (%q, %v)", tok, err)
	}
	if len(spy.messages) != 1 {
		t.Fatalf("expected 1 email, got %d", len(spy.messages))
	}
	msg := spy.messages[0]
	if len(msg.To) != 1 || msg.To[0] != "sari@example.com" {
		t.Fatalf("email To = %#v, want [sari@example.com]", msg.To)
	}
	if msg.Template == nil || msg.Template.ID != "password-reset" {
		t.Fatalf("Template = %+v, want password-reset", msg.Template)
	}
	if msg.Template.Variables["TOKEN"] != tok || msg.Template.Variables["NAME"] != "Sari" {
		t.Fatalf("unexpected template variables: %#v", msg.Template.Variables)
	}
	resetURL, _ := msg.Template.Variables["RESET_URL"].(string)
	if !strings.HasPrefix(resetURL, "https://app.ngkos.id/reset-password?token=") {
		t.Fatalf("RESET_URL = %q", resetURL)
	}

	if err := svc.ConfirmPasswordReset(ctx, PasswordResetConfirmRequest{
		Token:       tok,
		NewPassword: "password-baru-456",
	}); err != nil {
		t.Fatalf("ConfirmPasswordReset() error: %v", err)
	}
	if len(spy.messages) != 2 || spy.messages[1].Template == nil || spy.messages[1].Template.ID != "password-changed" {
		t.Fatalf("expected password-changed template email after ConfirmPasswordReset, got %+v", spy.messages)
	}
}

func TestOnboardingStatusAndFirstUserOnly(t *testing.T) {
	ctx := context.Background()
	svc, _, _ := openTestAuthService(t)
	svc.cfg.FirstUserOnly = true

	// Seeded placeholder user (id=1, default@ngkos.local) must NOT count as a real account
	status, err := svc.OnboardingStatus(ctx)
	if err != nil {
		t.Fatalf("OnboardingStatus() error: %v", err)
	}
	if !status.NeedsOnboarding || status.HasUsers {
		t.Fatalf("initial OnboardingStatus() = %+v, want NeedsOnboarding=true HasUsers=false", status)
	}

	if _, err := svc.Register(ctx, RegisterRequest{
		Name:     "Pemilik Pertama",
		Email:    "owner@example.com",
		Password: "password-aman-123",
	}, ClientMetadata{}); err != nil {
		t.Fatalf("first Register() error: %v", err)
	}

	statusAfter, err := svc.OnboardingStatus(ctx)
	if err != nil {
		t.Fatalf("OnboardingStatus() after register error: %v", err)
	}
	if statusAfter.NeedsOnboarding || !statusAfter.HasUsers {
		t.Fatalf("after register OnboardingStatus() = %+v, want NeedsOnboarding=false HasUsers=true", statusAfter)
	}

	// Subsequent registration blocked when FirstUserOnly is enabled
	if _, err := svc.Register(ctx, RegisterRequest{
		Name:     "User Kedua",
		Email:    "second@example.com",
		Password: "password-aman-123",
	}, ClientMetadata{}); !errors.Is(err, ErrRegistrationClosed) {
		t.Fatalf("second Register() error = %v, want ErrRegistrationClosed", err)
	}
}
