// Package auth implements user registration, login/logout sessions, JWT rotation, CLI API tokens, and password resets.
package auth

import "time"

// AuthMethod identifies which credential type authenticated a request.
type AuthMethod string

const (
	MethodSession  AuthMethod = "session"
	MethodAPIToken AuthMethod = "api_token"
	MethodJWT      AuthMethod = "jwt"
)

// User represents a row in the users table.
type User struct {
	ID           int64  `json:"id"`
	Name         string `json:"name"`
	Email        string `json:"email"`
	PasswordHash string `json:"-"`
	IsActive     bool   `json:"is_active"`
	CreatedAt    string `json:"created_at"`
	UpdatedAt    string `json:"updated_at"`
}

// UserProfile represents the public user profile returned in auth responses.
type UserProfile struct {
	ID        int64  `json:"id"`
	Name      string `json:"name"`
	Email     string `json:"email"`
	IsActive  bool   `json:"is_active"`
	CreatedAt string `json:"created_at"`
}

// ToProfile converts a User into its public UserProfile representation.
func (u User) ToProfile() UserProfile {
	return UserProfile{
		ID:        u.ID,
		Name:      u.Name,
		Email:     u.Email,
		IsActive:  u.IsActive,
		CreatedAt: formatAPITimestamp(u.CreatedAt),
	}
}

// WebSession represents a row in web_sessions.
type WebSession struct {
	TokenHash  string
	UserID     int64
	CreatedAt  string
	LastUsedAt string
	ExpiresAt  string
	IPAddress  string
	UserAgent  string
}

// APIToken represents a row in api_tokens.
type APIToken struct {
	ID          int64
	UserID      int64
	Name        string
	TokenPrefix string
	TokenHash   string
	CreatedAt   string
	LastUsedAt  *string
	ExpiresAt   *string
	RevokedAt   *string
}

// APITokenSummary represents the non-secret API token metadata returned to clients.
type APITokenSummary struct {
	ID          int64   `json:"id"`
	Name        string  `json:"name"`
	TokenPrefix string  `json:"key_prefix"`
	IsActive    bool    `json:"is_active"`
	LastUsedAt  *string `json:"last_used_at,omitempty"`
	ExpiresAt   *string `json:"expires_at,omitempty"`
	CreatedAt   string  `json:"created_at"`
}

// ToSummary converts an APIToken into its non-secret summary DTO.
func (t APIToken) ToSummary(now time.Time) APITokenSummary {
	active := t.RevokedAt == nil
	if active && t.ExpiresAt != nil {
		if exp, ok := parseDBTimestamp(*t.ExpiresAt); ok && !exp.After(now) {
			active = false
		}
	}
	return APITokenSummary{
		ID:          t.ID,
		Name:        t.Name,
		TokenPrefix: t.TokenPrefix,
		IsActive:    active,
		LastUsedAt:  formatOptionalTimestamp(t.LastUsedAt),
		ExpiresAt:   formatOptionalTimestamp(t.ExpiresAt),
		CreatedAt:   formatAPITimestamp(t.CreatedAt),
	}
}

// RegisterRequest represents POST /auth/register payload.
type RegisterRequest struct {
	Name     string `json:"name" validate:"required,notblank,max=100"`
	Email    string `json:"email" validate:"required,email,max=255"`
	Password string `json:"password" validate:"required,min=8,max=128"`
}

// LoginRequest represents POST /auth/login payload.
type LoginRequest struct {
	Email    string `json:"email" validate:"required,email,max=255"`
	Password string `json:"password" validate:"required,min=1,max=128"`
}

// RefreshRequest represents POST /auth/refresh payload.
type RefreshRequest struct {
	RefreshToken string `json:"refresh_token" validate:"required,notblank"`
}

// CreateTokenRequest represents POST /auth/tokens and POST /auth/api-keys payload.
type CreateTokenRequest struct {
	Name          string `json:"name" validate:"required,notblank,max=80"`
	ExpiresInDays *int   `json:"expires_in_days" validate:"omitempty,min=1,max=3650"`
}

// PasswordResetRequest represents POST /auth/password-reset/request payload.
type PasswordResetRequest struct {
	Email string `json:"email" validate:"required,email,max=255"`
}

// PasswordResetRequestResponse represents POST /auth/password-reset/request response.
type PasswordResetRequestResponse struct {
	Message string `json:"message"`
}

// OnboardingStatusResponse represents GET /auth/onboarding response.
type OnboardingStatusResponse struct {
	NeedsOnboarding bool `json:"needs_onboarding"`
	HasUsers        bool `json:"has_users"`
}

// PasswordResetConfirmRequest represents POST /auth/password-reset/confirm payload.
type PasswordResetConfirmRequest struct {
	Token       string `json:"token" validate:"required,notblank"`
	NewPassword string `json:"new_password" validate:"required,min=8,max=128"`
}

// AuthResponse represents the payload returned by register, login, and refresh.
type AuthResponse struct {
	AccessToken  string      `json:"access_token,omitempty"`
	RefreshToken string      `json:"refresh_token,omitempty"`
	TokenType    string      `json:"token_type,omitempty"`
	ExpiresIn    int         `json:"expires_in,omitempty"`
	User         UserProfile `json:"user"`
}

// IdentityResponse represents GET /auth/me and GET /me response.
type IdentityResponse struct {
	User       UserProfile `json:"user"`
	AuthMethod AuthMethod  `json:"auth_method"`
	APIKeyID   *int64      `json:"api_key_id"`
}

// CreateTokenResponse represents the response returned when minting a new CLI API token.
type CreateTokenResponse struct {
	APIKey       APITokenSummary `json:"api_key"`
	PlainTextKey string          `json:"plain_text_key"`
}

// ListTokensResponse represents GET /auth/tokens and GET /auth/api-keys response.
type ListTokensResponse struct {
	Items []APITokenSummary `json:"items"`
}

const dbTimestampLayout = "2006-01-02 15:04:05"

func formatDBTimestamp(t time.Time) string {
	return t.UTC().Format(dbTimestampLayout)
}

func parseDBTimestamp(raw string) (time.Time, bool) {
	if t, err := time.ParseInLocation(dbTimestampLayout, raw, time.UTC); err == nil {
		return t.UTC(), true
	}
	if t, err := time.Parse(time.RFC3339, raw); err == nil {
		return t.UTC(), true
	}
	return time.Time{}, false
}

func formatAPITimestamp(raw string) string {
	if t, ok := parseDBTimestamp(raw); ok {
		return t.UTC().Format(time.RFC3339)
	}
	return raw
}

func formatOptionalTimestamp(raw *string) *string {
	if raw == nil {
		return nil
	}
	formatted := formatAPITimestamp(*raw)
	return &formatted
}
