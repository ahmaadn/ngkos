package securities

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"strings"

	"ngkos/api/internal/config"
)

const apiKeyRandomBytes = 24 // 48 hex characters

// APIKeyManager generates, identifies, and hashes CLI API tokens (e.g. ngk_...).
type APIKeyManager struct {
	prefix             string
	hashSecret         []byte
	defaultExpiresDays int
}

// GeneratedAPIKey holds a newly minted API key before storage. PlainText is shown once.
type GeneratedAPIKey struct {
	PlainText   string
	TokenPrefix string
	TokenHash   string
}

// NewAPIKeyManager constructs an APIKeyManager from cfg.
func NewAPIKeyManager(cfg config.APIKeyConfig) *APIKeyManager {
	prefix := strings.TrimSpace(cfg.Prefix)
	if prefix == "" {
		prefix = "ngk_"
	}
	days := cfg.DefaultExpiresDays
	if days < 0 {
		days = 0
	}
	return &APIKeyManager{
		prefix:             prefix,
		hashSecret:         []byte(strings.TrimSpace(cfg.HashSecret)),
		defaultExpiresDays: days,
	}
}

// Prefix returns the configured API key prefix (e.g. "ngk_").
func (m *APIKeyManager) Prefix() string {
	return m.prefix
}

// DefaultExpiresDays returns the default expiry duration in days (0 means no default expiry).
func (m *APIKeyManager) DefaultExpiresDays() int {
	return m.defaultExpiresDays
}

// HasPrefix reports whether rawToken starts with the configured API key prefix.
func (m *APIKeyManager) HasPrefix(rawToken string) bool {
	return strings.HasPrefix(strings.TrimSpace(rawToken), m.prefix)
}

// Generate creates a cryptographically random API key, its non-secret display prefix, and its hash.
func (m *APIKeyManager) Generate() (GeneratedAPIKey, error) {
	secretPart, err := randomHex(apiKeyRandomBytes)
	if err != nil {
		return GeneratedAPIKey{}, fmt.Errorf("generate api token: %w", err)
	}

	plain := m.prefix + secretPart
	displayLen := len(m.prefix) + 8
	if displayLen > len(plain) {
		displayLen = len(plain)
	}

	return GeneratedAPIKey{
		PlainText:   plain,
		TokenPrefix: plain[:displayLen],
		TokenHash:   m.Hash(plain),
	}, nil
}

// Hash returns the deterministic hex digest stored in api_tokens.token_hash.
// Uses HMAC-SHA256 when API_KEY_HASH_SECRET is set, or plain SHA-256 otherwise.
func (m *APIKeyManager) Hash(rawToken string) string {
	trimmed := strings.TrimSpace(rawToken)
	if len(m.hashSecret) > 0 {
		mac := hmac.New(sha256.New, m.hashSecret)
		_, _ = mac.Write([]byte(trimmed))
		return hex.EncodeToString(mac.Sum(nil))
	}
	sum := sha256.Sum256([]byte(trimmed))
	return hex.EncodeToString(sum[:])
}
