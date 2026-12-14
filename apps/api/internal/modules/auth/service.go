package auth

import (
	"context"
	"errors"
	"fmt"
	"net/http"
	"net/url"
	"strings"
	"time"

	"ngkos/api/internal/config"
	"ngkos/api/internal/database"
	"ngkos/api/internal/http/middleware"
	"ngkos/api/internal/mailer"
	"ngkos/api/internal/securities"
)

var (
	// ErrInvalidCredentials indicates an unknown email, mismatched password, or inactive account.
	ErrInvalidCredentials = errors.New("invalid credentials")
	// ErrRateLimited indicates too many failed login attempts within the configured window.
	ErrRateLimited = errors.New("too many login attempts")
	// ErrUnauthorized indicates missing, expired, or revoked authentication credentials.
	ErrUnauthorized = errors.New("unauthorized")
	// ErrJWTDisabled indicates JWT refresh was called while JWT secrets are unconfigured.
	ErrJWTDisabled = errors.New("jwt mode is not configured")
	// ErrRegistrationClosed indicates public registration is disabled after the first user exists.
	ErrRegistrationClosed = errors.New("registration is closed after initial onboarding")
)

// ClientMetadata captures request network and user-agent attributes for sessions and login audits.
type ClientMetadata struct {
	IPAddress string
	UserAgent string
}

// SessionCookieResult wraps an AuthResponse with the raw session cookie value when a web session was created.
type SessionCookieResult struct {
	Response     AuthResponse
	SessionToken string
	ExpiresAt    time.Time
}

// Service orchestrates registration, login, session cookies, JWTs, CLI API tokens, and request authentication.
type Service struct {
	repo      Repository
	validator *Validator
	jwt       *securities.JWTManager
	apiKeys   *securities.APIKeyManager
	mailer    mailer.Sender
	emailCfg  config.EmailConfig
	cfg       config.AuthConfig
	now       func() time.Time
}

// NewService constructs an auth Service.
func NewService(
	repo Repository,
	jwtMgr *securities.JWTManager,
	apiKeyMgr *securities.APIKeyManager,
	cfg config.AuthConfig,
) *Service {
	return &Service{
		repo:      repo,
		validator: NewValidator(),
		jwt:       jwtMgr,
		apiKeys:   apiKeyMgr,
		cfg:       cfg,
		now:       func() time.Time { return time.Now().UTC() },
	}
}

// WithMailer configures outbound transactional email delivery and Resend template aliases for auth flows.
func (s *Service) WithMailer(sender mailer.Sender, emailCfg config.EmailConfig) *Service {
	if strings.TrimSpace(emailCfg.TemplatePasswordReset) == "" {
		emailCfg.TemplatePasswordReset = "password-reset"
	}
	if strings.TrimSpace(emailCfg.TemplateWelcome) == "" {
		emailCfg.TemplateWelcome = "welcome"
	}
	if strings.TrimSpace(emailCfg.TemplatePasswordChanged) == "" {
		emailCfg.TemplatePasswordChanged = "password-changed"
	}
	emailCfg.AppBaseURL = strings.TrimRight(strings.TrimSpace(emailCfg.AppBaseURL), "/")
	s.mailer = sender
	s.emailCfg = emailCfg
	return s
}

// CookieConfig returns the configured browser session cookie parameters.
func (s *Service) CookieConfig() config.SessionConfig {
	return s.cfg.Session
}

// OnboardingStatus reports whether the system still requires first-account onboarding.
func (s *Service) OnboardingStatus(ctx context.Context) (*OnboardingStatusResponse, error) {
	count, err := s.repo.CountActiveRealUsers(ctx)
	if err != nil {
		return nil, err
	}
	return &OnboardingStatusResponse{
		NeedsOnboarding: count == 0,
		HasUsers:        count > 0,
	}, nil
}

// Register creates a new user account, seeds its default book, starts a web session, and issues JWTs when enabled.
func (s *Service) Register(ctx context.Context, req RegisterRequest, meta ClientMetadata) (*SessionCookieResult, error) {
	if s.cfg.FirstUserOnly {
		count, err := s.repo.CountActiveRealUsers(ctx)
		if err != nil {
			return nil, err
		}
		if count > 0 {
			return nil, ErrRegistrationClosed
		}
	}

	in, err := s.validator.ValidateRegister(req)
	if err != nil {
		return nil, err
	}

	pwHash, err := securities.HashPassword(in.Password)
	if err != nil {
		return nil, fmt.Errorf("hash password: %w", err)
	}

	user, err := s.repo.CreateUserWithDefaultBook(ctx, in.Name, in.Email, pwHash)
	if err != nil {
		return nil, err
	}

	res, err := s.createAuthSession(ctx, *user, meta)
	if err != nil {
		return nil, err
	}
	if s.mailer != nil {
		s.sendWelcomeEmail(ctx, user)
	}
	return res, nil
}

// Login verifies email/password with Argon2id, enforces login_attempts rate limits, and creates a web session (+ optional JWTs).
func (s *Service) Login(ctx context.Context, req LoginRequest, meta ClientMetadata) (*SessionCookieResult, error) {
	in, err := s.validator.ValidateLogin(req)
	if err != nil {
		return nil, err
	}

	now := s.now()
	sinceStr := formatDBTimestamp(now.Add(-s.cfg.Session.LoginAttemptWindow))
	failedCount, err := s.repo.CountRecentFailedLogins(ctx, in.Email, meta.IPAddress, sinceStr)
	if err != nil {
		return nil, err
	}
	if failedCount >= s.cfg.Session.LoginMaxAttempts {
		return nil, ErrRateLimited
	}

	user, err := s.repo.GetUserByEmail(ctx, in.Email)
	if err != nil {
		if errors.Is(err, database.ErrNotFound) {
			_ = s.repo.RecordLoginAttempt(ctx, in.Email, meta.IPAddress, false, formatDBTimestamp(now))
			return nil, ErrInvalidCredentials
		}
		return nil, err
	}

	ok, err := securities.VerifyPassword(in.Password, user.PasswordHash)
	if err != nil {
		return nil, fmt.Errorf("verify password: %w", err)
	}
	if !ok || !user.IsActive {
		_ = s.repo.RecordLoginAttempt(ctx, in.Email, meta.IPAddress, false, formatDBTimestamp(now))
		return nil, ErrInvalidCredentials
	}

	_ = s.repo.RecordLoginAttempt(ctx, in.Email, meta.IPAddress, true, formatDBTimestamp(now))
	return s.createAuthSession(ctx, *user, meta)
}

// Logout deletes the web_sessions record matching the raw session cookie token.
func (s *Service) Logout(ctx context.Context, rawSessionToken string) error {
	trimmed := strings.TrimSpace(rawSessionToken)
	if trimmed == "" {
		return nil
	}
	return s.repo.DeleteWebSessionByHash(ctx, securities.HashOpaqueToken(trimmed))
}

// Refresh rotates an access/refresh JWT pair when JWT mode is configured.
func (s *Service) Refresh(ctx context.Context, req RefreshRequest) (*AuthResponse, error) {
	in, err := s.validator.ValidateRefresh(req)
	if err != nil {
		return nil, err
	}
	if s.jwt == nil || !s.jwt.IsRefreshEnabled() || !s.jwt.IsAccessEnabled() {
		return nil, ErrJWTDisabled
	}

	claims, err := s.jwt.VerifyRefreshToken(in.RefreshToken)
	if err != nil {
		return nil, ErrUnauthorized
	}

	user, err := s.repo.GetUserByID(ctx, claims.UserID)
	if err != nil {
		if errors.Is(err, database.ErrNotFound) {
			return nil, ErrUnauthorized
		}
		return nil, err
	}
	if !user.IsActive {
		return nil, ErrUnauthorized
	}

	accessTok, expiresIn, err := s.jwt.IssueAccessToken(user.ID, user.Email)
	if err != nil {
		return nil, err
	}
	refreshTok, err := s.jwt.IssueRefreshToken(user.ID, user.Email)
	if err != nil {
		return nil, err
	}

	return &AuthResponse{
		AccessToken:  accessTok,
		RefreshToken: refreshTok,
		TokenType:    "Bearer",
		ExpiresIn:    expiresIn,
		User:         user.ToProfile(),
	}, nil
}

// CreateAPIToken mints a prefixed CLI token (e.g. ngk_...), stores its hash in api_tokens, and returns the plaintext once.
func (s *Service) CreateAPIToken(ctx context.Context, userID int64, req CreateTokenRequest) (*CreateTokenResponse, error) {
	in, err := s.validator.ValidateCreateToken(req)
	if err != nil {
		return nil, err
	}

	gen, err := s.apiKeys.Generate()
	if err != nil {
		return nil, err
	}

	now := s.now()
	var expiresAt *string
	days := s.apiKeys.DefaultExpiresDays()
	if in.ExpiresInDays != nil {
		days = *in.ExpiresInDays
	}
	if days > 0 {
		expStr := formatDBTimestamp(now.Add(time.Duration(days) * 24 * time.Hour))
		expiresAt = &expStr
	}

	tok, err := s.repo.CreateAPIToken(ctx, userID, in.Name, gen.TokenPrefix, gen.TokenHash, expiresAt)
	if err != nil {
		return nil, err
	}

	return &CreateTokenResponse{
		APIKey:       tok.ToSummary(now),
		PlainTextKey: gen.PlainText,
	}, nil
}

// ListAPITokens returns active (non-revoked) API token summaries owned by userID.
func (s *Service) ListAPITokens(ctx context.Context, userID int64) ([]APITokenSummary, error) {
	tokens, err := s.repo.ListAPITokensByUser(ctx, userID)
	if err != nil {
		return nil, err
	}
	now := s.now()
	out := make([]APITokenSummary, 0, len(tokens))
	for _, tok := range tokens {
		out = append(out, tok.ToSummary(now))
	}
	return out, nil
}

// RevokeAPIToken marks an API token as revoked for userID.
func (s *Service) RevokeAPIToken(ctx context.Context, userID, tokenID int64) error {
	return s.repo.RevokeAPIToken(ctx, tokenID, userID, formatDBTimestamp(s.now()))
}

// Me returns the authenticated user's profile and credential metadata.
func (s *Service) Me(ctx context.Context, principal *middleware.Principal) (*IdentityResponse, error) {
	if principal == nil {
		return nil, ErrUnauthorized
	}
	user, err := s.repo.GetUserByID(ctx, principal.UserID)
	if err != nil {
		if errors.Is(err, database.ErrNotFound) {
			return nil, ErrUnauthorized
		}
		return nil, err
	}
	if !user.IsActive {
		return nil, ErrUnauthorized
	}

	return &IdentityResponse{
		User:       user.ToProfile(),
		AuthMethod: AuthMethod(principal.AuthMethod),
		APIKeyID:   principal.APITokenID,
	}, nil
}

// RequestPasswordReset creates a short-lived reset token for an active user, delivers it via mailer if configured, and returns the plaintext token.
func (s *Service) RequestPasswordReset(ctx context.Context, email string) (string, error) {
	in, err := s.validator.ValidatePasswordResetRequest(PasswordResetRequest{Email: email})
	if err != nil {
		return "", err
	}

	user, err := s.repo.GetUserByEmail(ctx, in.Email)
	if err != nil {
		if errors.Is(err, database.ErrNotFound) {
			return "", nil
		}
		return "", err
	}
	if !user.IsActive {
		return "", nil
	}

	plain, hash, err := securities.GenerateOpaqueToken()
	if err != nil {
		return "", err
	}
	expiresAt := formatDBTimestamp(s.now().Add(s.cfg.Session.PasswordResetTTL))
	if err := s.repo.CreatePasswordResetToken(ctx, hash, user.ID, expiresAt); err != nil {
		return "", err
	}

	if s.mailer != nil {
		if err := s.sendPasswordResetEmail(ctx, user, plain); err != nil {
			return "", err
		}
	}
	return plain, nil
}

func (s *Service) sendPasswordResetEmail(ctx context.Context, user *User, token string) error {
	ttlMinutes := int(s.cfg.Session.PasswordResetTTL.Minutes())
	if ttlMinutes <= 0 {
		ttlMinutes = 30
	}

	resetLink := ""
	if s.emailCfg.AppBaseURL != "" {
		resetLink = fmt.Sprintf("%s/reset-password?token=%s", s.emailCfg.AppBaseURL, url.QueryEscape(token))
	}

	if _, err := s.mailer.Send(ctx, mailer.Message{
		To:      []string{user.Email},
		Subject: "Reset Kata Sandi - Ngkos",
		Template: &mailer.Template{
			ID: s.emailCfg.TemplatePasswordReset,
			Variables: map[string]any{
				"NAME":            user.Name,
				"RESET_URL":       resetLink,
				"TOKEN":           token,
				"EXPIRES_MINUTES": ttlMinutes,
			},
		},
		Tags: map[string]string{"category": "password_reset"},
	}); err != nil {
		return fmt.Errorf("send password reset email: %w", err)
	}
	return nil
}

func (s *Service) sendWelcomeEmail(ctx context.Context, user *User) {
	_, _ = s.mailer.Send(ctx, mailer.Message{
		To:      []string{user.Email},
		Subject: "Selamat Datang di Ngkos",
		Template: &mailer.Template{
			ID: s.emailCfg.TemplateWelcome,
			Variables: map[string]any{
				"NAME":    user.Name,
				"APP_URL": s.emailCfg.AppBaseURL,
			},
		},
		Tags: map[string]string{"category": "welcome"},
	})
}

func (s *Service) sendPasswordChangedEmail(ctx context.Context, user *User, changedAt time.Time) {
	_, _ = s.mailer.Send(ctx, mailer.Message{
		To:      []string{user.Email},
		Subject: "Kata Sandi Berhasil Diubah - Ngkos",
		Template: &mailer.Template{
			ID: s.emailCfg.TemplatePasswordChanged,
			Variables: map[string]any{
				"NAME":       user.Name,
				"CHANGED_AT": changedAt.UTC().Format("02 Jan 2006 15:04 UTC"),
			},
		},
		Tags: map[string]string{"category": "password_changed"},
	})
}

// ConfirmPasswordReset verifies the reset token, updates the Argon2id password hash, and invalidates existing sessions.
func (s *Service) ConfirmPasswordReset(ctx context.Context, req PasswordResetConfirmRequest) error {
	in, err := s.validator.ValidatePasswordResetConfirm(req)
	if err != nil {
		return err
	}

	pwHash, err := securities.HashPassword(in.NewPassword)
	if err != nil {
		return fmt.Errorf("hash password: %w", err)
	}

	now := s.now()
	userID, err := s.repo.ConsumePasswordResetToken(ctx, securities.HashOpaqueToken(in.Token), formatDBTimestamp(now), pwHash)
	if errors.Is(err, database.ErrNotFound) {
		return ErrUnauthorized
	}
	if err != nil {
		return err
	}
	if s.mailer != nil {
		if user, lookupErr := s.repo.GetUserByID(ctx, userID); lookupErr == nil {
			s.sendPasswordChangedEmail(ctx, user, now)
		}
	}
	return nil
}

// AuthenticateRequest implements middleware.Authenticator for Bearer ngk_... API tokens, Bearer JWTs, X-API-Key, and HttpOnly session cookies.
func (s *Service) AuthenticateRequest(r *http.Request) (*middleware.Principal, error) {
	ctx := r.Context()
	nowStr := formatDBTimestamp(s.now())

	if bearer, ok := extractBearerToken(r.Header.Get("Authorization")); ok {
		if s.apiKeys.HasPrefix(bearer) {
			return s.authenticateAPIToken(ctx, bearer, nowStr)
		}
		if s.jwt != nil && s.jwt.IsAccessEnabled() {
			return s.authenticateJWT(ctx, bearer)
		}
		return nil, ErrUnauthorized
	}

	if apiKey := strings.TrimSpace(r.Header.Get("X-API-Key")); apiKey != "" {
		return s.authenticateAPIToken(ctx, apiKey, nowStr)
	}

	if cookie, err := r.Cookie(s.cfg.Session.CookieName); err == nil && strings.TrimSpace(cookie.Value) != "" {
		return s.authenticateSession(ctx, cookie.Value, nowStr)
	}

	return nil, ErrUnauthorized
}

func (s *Service) authenticateAPIToken(ctx context.Context, rawToken, nowStr string) (*middleware.Principal, error) {
	lookup, err := s.repo.FindActiveAPITokenByHash(ctx, s.apiKeys.Hash(rawToken), nowStr)
	if err != nil {
		if errors.Is(err, database.ErrNotFound) {
			return nil, ErrUnauthorized
		}
		return nil, err
	}

	_ = s.repo.TouchAPIToken(ctx, lookup.Token.ID, nowStr)
	tokenID := lookup.Token.ID
	return &middleware.Principal{
		UserID:     lookup.User.ID,
		Name:       lookup.User.Name,
		Email:      lookup.User.Email,
		AuthMethod: string(MethodAPIToken),
		APITokenID: &tokenID,
	}, nil
}

func (s *Service) authenticateJWT(ctx context.Context, token string) (*middleware.Principal, error) {
	claims, err := s.jwt.VerifyAccessToken(token)
	if err != nil {
		return nil, ErrUnauthorized
	}

	user, err := s.repo.GetUserByID(ctx, claims.UserID)
	if err != nil {
		if errors.Is(err, database.ErrNotFound) {
			return nil, ErrUnauthorized
		}
		return nil, err
	}
	if !user.IsActive {
		return nil, ErrUnauthorized
	}

	return &middleware.Principal{
		UserID:     user.ID,
		Name:       user.Name,
		Email:      user.Email,
		AuthMethod: string(MethodJWT),
	}, nil
}

func (s *Service) authenticateSession(ctx context.Context, rawCookie, nowStr string) (*middleware.Principal, error) {
	lookup, err := s.repo.FindActiveSessionByHash(ctx, securities.HashOpaqueToken(rawCookie), nowStr)
	if err != nil {
		if errors.Is(err, database.ErrNotFound) {
			return nil, ErrUnauthorized
		}
		return nil, err
	}

	_ = s.repo.TouchWebSession(ctx, lookup.Session.TokenHash, nowStr)
	return &middleware.Principal{
		UserID:     lookup.User.ID,
		Name:       lookup.User.Name,
		Email:      lookup.User.Email,
		AuthMethod: string(MethodSession),
	}, nil
}

func (s *Service) createAuthSession(ctx context.Context, user User, meta ClientMetadata) (*SessionCookieResult, error) {
	plainSess, sessHash, err := securities.GenerateOpaqueToken()
	if err != nil {
		return nil, err
	}

	now := s.now()
	expiresAt := now.Add(s.cfg.Session.TTL)
	nowStr := formatDBTimestamp(now)

	if err := s.repo.CreateWebSession(ctx, WebSession{
		TokenHash:  sessHash,
		UserID:     user.ID,
		CreatedAt:  nowStr,
		LastUsedAt: nowStr,
		ExpiresAt:  formatDBTimestamp(expiresAt),
		IPAddress:  meta.IPAddress,
		UserAgent:  meta.UserAgent,
	}); err != nil {
		return nil, err
	}

	resp := AuthResponse{User: user.ToProfile()}
	if s.jwt != nil && s.jwt.IsAccessEnabled() {
		accessTok, expiresIn, err := s.jwt.IssueAccessToken(user.ID, user.Email)
		if err != nil {
			return nil, err
		}
		resp.AccessToken = accessTok
		resp.TokenType = "Bearer"
		resp.ExpiresIn = expiresIn

		if s.jwt.IsRefreshEnabled() {
			refreshTok, err := s.jwt.IssueRefreshToken(user.ID, user.Email)
			if err != nil {
				return nil, err
			}
			resp.RefreshToken = refreshTok
		}
	}

	return &SessionCookieResult{
		Response:     resp,
		SessionToken: plainSess,
		ExpiresAt:    expiresAt,
	}, nil
}

func extractBearerToken(header string) (string, bool) {
	parts := strings.Fields(strings.TrimSpace(header))
	if len(parts) != 2 || !strings.EqualFold(parts[0], "Bearer") || parts[1] == "" {
		return "", false
	}
	return parts[1], true
}
