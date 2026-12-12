// Package securities provides JWT, API key, opaque session token, and Argon2id password utilities.
package securities

import (
	"crypto/hmac"
	"crypto/rand"
	"crypto/sha256"
	"crypto/sha512"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"hash"
	"strconv"
	"strings"
	"time"

	"ngkos/api/internal/config"
)

var (
	// ErrJWTNotConfigured indicates JWT signing or verification was invoked without a secret key.
	ErrJWTNotConfigured = errors.New("jwt secret key is not configured")
	// ErrInvalidToken indicates a malformed, tampered, or untrusted token.
	ErrInvalidToken = errors.New("invalid token")
	// ErrExpiredToken indicates the token has passed its expiration timestamp.
	ErrExpiredToken = errors.New("token expired")
)

const (
	TokenTypeAccess  = "access"
	TokenTypeRefresh = "refresh"
)

// JWTClaims represents the signed payload carried by ngkos JWT access and refresh tokens.
type JWTClaims struct {
	UserID    int64  `json:"uid"`
	Email     string `json:"email"`
	TokenType string `json:"token_type"`
	Subject   string `json:"sub"`
	Issuer    string `json:"iss,omitempty"`
	Audience  string `json:"aud,omitempty"`
	IssuedAt  int64  `json:"iat"`
	ExpiresAt int64  `json:"exp"`
	JTI       string `json:"jti"`
}

type jwtHeader struct {
	Alg string `json:"alg"`
	Typ string `json:"typ"`
}

// JWTManager issues and verifies HMAC-signed access and refresh JWTs.
type JWTManager struct {
	accessSecret  []byte
	refreshSecret []byte
	algorithm     string
	accessTTL     time.Duration
	refreshTTL    time.Duration
	issuer        string
	audience      string
	now           func() time.Time
}

// NewJWTManager constructs a JWTManager from cfg.
func NewJWTManager(cfg config.JWTConfig) (*JWTManager, error) {
	alg := strings.ToUpper(strings.TrimSpace(cfg.Algorithm))
	if alg == "" {
		alg = "HS256"
	}
	if _, err := hmacHashFunc(alg); err != nil {
		return nil, err
	}

	accessTTL := cfg.ExpiresIn
	if accessTTL <= 0 {
		accessTTL = 15 * time.Minute
	}
	refreshTTL := cfg.RefreshExpiresIn
	if refreshTTL <= 0 {
		refreshTTL = 7 * 24 * time.Hour
	}

	return &JWTManager{
		accessSecret:  []byte(strings.TrimSpace(cfg.SecretKey)),
		refreshSecret: []byte(strings.TrimSpace(cfg.RefreshSecret)),
		algorithm:     alg,
		accessTTL:     accessTTL,
		refreshTTL:    refreshTTL,
		issuer:        strings.TrimSpace(cfg.Issuer),
		audience:      strings.TrimSpace(cfg.Audience),
		now:           func() time.Time { return time.Now().UTC() },
	}, nil
}

// IsAccessEnabled reports whether access JWT signing and verification is configured.
func (m *JWTManager) IsAccessEnabled() bool {
	return m != nil && len(m.accessSecret) > 0
}

// IsRefreshEnabled reports whether refresh JWT signing and verification is configured.
func (m *JWTManager) IsRefreshEnabled() bool {
	return m != nil && len(m.refreshSecret) > 0
}

// IssueAccessToken creates a signed short-lived JWT access token and returns its TTL in seconds.
func (m *JWTManager) IssueAccessToken(userID int64, email string) (string, int, error) {
	if !m.IsAccessEnabled() {
		return "", 0, ErrJWTNotConfigured
	}
	tok, err := m.issue(m.accessSecret, userID, email, TokenTypeAccess, m.accessTTL)
	if err != nil {
		return "", 0, err
	}
	return tok, int(m.accessTTL.Seconds()), nil
}

// IssueRefreshToken creates a signed refresh JWT using the separate refresh secret.
func (m *JWTManager) IssueRefreshToken(userID int64, email string) (string, error) {
	if !m.IsRefreshEnabled() {
		return "", ErrJWTNotConfigured
	}
	return m.issue(m.refreshSecret, userID, email, TokenTypeRefresh, m.refreshTTL)
}

// VerifyAccessToken validates signature, claims, expiration, and token_type=access.
func (m *JWTManager) VerifyAccessToken(token string) (*JWTClaims, error) {
	if !m.IsAccessEnabled() {
		return nil, ErrJWTNotConfigured
	}
	return m.verify(m.accessSecret, token, TokenTypeAccess)
}

// VerifyRefreshToken validates signature, claims, expiration, and token_type=refresh.
func (m *JWTManager) VerifyRefreshToken(token string) (*JWTClaims, error) {
	if !m.IsRefreshEnabled() {
		return nil, ErrJWTNotConfigured
	}
	return m.verify(m.refreshSecret, token, TokenTypeRefresh)
}

func (m *JWTManager) issue(secret []byte, userID int64, email, tokenType string, ttl time.Duration) (string, error) {
	if userID <= 0 {
		return "", fmt.Errorf("userID must be positive")
	}
	jti, err := randomHex(16)
	if err != nil {
		return "", fmt.Errorf("generate jti: %w", err)
	}

	now := m.now().UTC()
	claims := JWTClaims{
		UserID:    userID,
		Email:     strings.TrimSpace(email),
		TokenType: tokenType,
		Subject:   strconv.FormatInt(userID, 10),
		Issuer:    m.issuer,
		Audience:  m.audience,
		IssuedAt:  now.Unix(),
		ExpiresAt: now.Add(ttl).Unix(),
		JTI:       jti,
	}

	headerBytes, err := json.Marshal(jwtHeader{Alg: m.algorithm, Typ: "JWT"})
	if err != nil {
		return "", fmt.Errorf("marshal jwt header: %w", err)
	}
	payloadBytes, err := json.Marshal(claims)
	if err != nil {
		return "", fmt.Errorf("marshal jwt claims: %w", err)
	}

	enc := base64.RawURLEncoding
	signingInput := enc.EncodeToString(headerBytes) + "." + enc.EncodeToString(payloadBytes)
	sig, err := signHMAC(m.algorithm, secret, signingInput)
	if err != nil {
		return "", err
	}
	return signingInput + "." + enc.EncodeToString(sig), nil
}

func (m *JWTManager) verify(secret []byte, token, expectedType string) (*JWTClaims, error) {
	parts := strings.Split(strings.TrimSpace(token), ".")
	if len(parts) != 3 {
		return nil, ErrInvalidToken
	}

	enc := base64.RawURLEncoding
	headerBytes, err := enc.DecodeString(parts[0])
	if err != nil {
		return nil, ErrInvalidToken
	}
	var hdr jwtHeader
	if err := json.Unmarshal(headerBytes, &hdr); err != nil {
		return nil, ErrInvalidToken
	}
	if hdr.Alg != m.algorithm || (hdr.Typ != "" && !strings.EqualFold(hdr.Typ, "JWT")) {
		return nil, ErrInvalidToken
	}

	sigBytes, err := enc.DecodeString(parts[2])
	if err != nil {
		return nil, ErrInvalidToken
	}
	signingInput := parts[0] + "." + parts[1]
	expectedSig, err := signHMAC(m.algorithm, secret, signingInput)
	if err != nil {
		return nil, ErrInvalidToken
	}
	if !hmac.Equal(sigBytes, expectedSig) {
		return nil, ErrInvalidToken
	}

	payloadBytes, err := enc.DecodeString(parts[1])
	if err != nil {
		return nil, ErrInvalidToken
	}
	var claims JWTClaims
	if err := json.Unmarshal(payloadBytes, &claims); err != nil {
		return nil, ErrInvalidToken
	}

	if claims.UserID <= 0 || claims.TokenType != expectedType {
		return nil, ErrInvalidToken
	}
	if m.issuer != "" && claims.Issuer != m.issuer {
		return nil, ErrInvalidToken
	}
	if m.audience != "" && claims.Audience != m.audience {
		return nil, ErrInvalidToken
	}
	nowUnix := m.now().UTC().Unix()
	if claims.ExpiresAt <= nowUnix {
		return nil, ErrExpiredToken
	}

	return &claims, nil
}

func signHMAC(alg string, secret []byte, signingInput string) ([]byte, error) {
	hashFn, err := hmacHashFunc(alg)
	if err != nil {
		return nil, err
	}
	mac := hmac.New(hashFn, secret)
	_, _ = mac.Write([]byte(signingInput))
	return mac.Sum(nil), nil
}

func hmacHashFunc(alg string) (func() hash.Hash, error) {
	switch alg {
	case "HS256":
		return sha256.New, nil
	case "HS384":
		return sha512.New384, nil
	case "HS512":
		return sha512.New, nil
	default:
		return nil, fmt.Errorf("unsupported JWT algorithm %q", alg)
	}
}

func randomHex(numBytes int) (string, error) {
	b := make([]byte, numBytes)
	if _, err := rand.Read(b); err != nil {
		return "", err
	}
	return hex.EncodeToString(b), nil
}
