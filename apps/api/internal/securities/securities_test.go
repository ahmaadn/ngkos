package securities

import (
	"errors"
	"strings"
	"testing"
	"time"

	"ngkos/api/internal/config"
)

func TestJWTManagerLifecycle(t *testing.T) {
	now := time.Date(2026, 12, 12, 10, 0, 0, 0, time.UTC)
	mgr, err := NewJWTManager(config.JWTConfig{
		SecretKey:        "access-secret-key-at-least-32-chars!!",
		RefreshSecret:    "refresh-secret-key-at-least-32-chars!",
		Algorithm:        "HS256",
		ExpiresIn:        15 * time.Minute,
		RefreshExpiresIn: 7 * 24 * time.Hour,
		Issuer:           "ngkos-api",
		Audience:         "ngkos-client",
	})
	if err != nil {
		t.Fatalf("NewJWTManager() error: %v", err)
	}
	mgr.now = func() time.Time { return now }

	accessTok, expiresIn, err := mgr.IssueAccessToken(42, "budi@example.com")
	if err != nil {
		t.Fatalf("IssueAccessToken() error: %v", err)
	}
	if expiresIn != 900 {
		t.Fatalf("expiresIn = %d, want 900", expiresIn)
	}

	claims, err := mgr.VerifyAccessToken(accessTok)
	if err != nil {
		t.Fatalf("VerifyAccessToken() error: %v", err)
	}
	if claims.UserID != 42 || claims.Email != "budi@example.com" || claims.TokenType != TokenTypeAccess {
		t.Fatalf("unexpected access claims: %+v", claims)
	}

	// Refresh token cannot be used as access token and vice versa
	refreshTok, err := mgr.IssueRefreshToken(42, "budi@example.com")
	if err != nil {
		t.Fatalf("IssueRefreshToken() error: %v", err)
	}
	if _, err := mgr.VerifyAccessToken(refreshTok); !errors.Is(err, ErrInvalidToken) {
		t.Fatalf("expected ErrInvalidToken when passing refresh token as access token, got %v", err)
	}
	if _, err := mgr.VerifyRefreshToken(accessTok); !errors.Is(err, ErrInvalidToken) {
		t.Fatalf("expected ErrInvalidToken when passing access token as refresh token, got %v", err)
	}

	refreshClaims, err := mgr.VerifyRefreshToken(refreshTok)
	if err != nil || refreshClaims.UserID != 42 {
		t.Fatalf("VerifyRefreshToken() = (%+v, %v), want UserID 42", refreshClaims, err)
	}

	// Expiration check
	mgr.now = func() time.Time { return now.Add(16 * time.Minute) }
	if _, err := mgr.VerifyAccessToken(accessTok); !errors.Is(err, ErrExpiredToken) {
		t.Fatalf("expected ErrExpiredToken after TTL, got %v", err)
	}
}

func TestJWTManagerNotConfigured(t *testing.T) {
	mgr, err := NewJWTManager(config.JWTConfig{Algorithm: "HS256"})
	if err != nil {
		t.Fatalf("NewJWTManager() error: %v", err)
	}
	if mgr.IsAccessEnabled() || mgr.IsRefreshEnabled() {
		t.Fatal("expected JWTManager without secrets to report disabled")
	}
	if _, _, err := mgr.IssueAccessToken(1, "a@b.c"); !errors.Is(err, ErrJWTNotConfigured) {
		t.Fatalf("expected ErrJWTNotConfigured, got %v", err)
	}
}

func TestAPIKeyManager(t *testing.T) {
	plainMgr := NewAPIKeyManager(config.APIKeyConfig{Prefix: "ngk_", DefaultExpiresDays: 90})
	gen, err := plainMgr.Generate()
	if err != nil {
		t.Fatalf("Generate() error: %v", err)
	}
	if !strings.HasPrefix(gen.PlainText, "ngk_") || !strings.HasPrefix(gen.TokenPrefix, "ngk_") {
		t.Fatalf("unexpected prefix on generated key: %+v", gen)
	}
	if !plainMgr.HasPrefix(gen.PlainText) || plainMgr.HasPrefix("jwt.abc.def") {
		t.Fatal("HasPrefix() failed")
	}
	if plainMgr.Hash(gen.PlainText) != gen.TokenHash || len(gen.TokenHash) != 64 {
		t.Fatalf("Hash() mismatch or invalid length: %q", gen.TokenHash)
	}

	// Secret pepper produces a distinct HMAC hash
	pepperedMgr := NewAPIKeyManager(config.APIKeyConfig{
		Prefix:     "ngk_",
		HashSecret: "pepper-secret-at-least-32-characters",
	})
	if pepperedMgr.Hash(gen.PlainText) == gen.TokenHash {
		t.Fatal("expected HMAC hash with secret to differ from plain SHA-256")
	}
}

func TestArgon2PasswordHashAndVerify(t *testing.T) {
	hash, err := HashPassword("rahasia-anak-kos-2026")
	if err != nil {
		t.Fatalf("HashPassword() error: %v", err)
	}
	if !strings.HasPrefix(hash, "$argon2id$") {
		t.Fatalf("expected PHC argon2id prefix, got %q", hash)
	}

	ok, err := VerifyPassword("rahasia-anak-kos-2026", hash)
	if err != nil || !ok {
		t.Fatalf("VerifyPassword(correct) = (%v, %v), want (true, nil)", ok, err)
	}

	ok, err = VerifyPassword("salah", hash)
	if err != nil || ok {
		t.Fatalf("VerifyPassword(wrong) = (%v, %v), want (false, nil)", ok, err)
	}

	// Sentinel disabled hash from default user seed must fail safely
	ok, err = VerifyPassword("anything", "$disabled$default-user-no-login")
	if err != nil || ok {
		t.Fatalf("VerifyPassword(disabled sentinel) = (%v, %v), want (false, nil)", ok, err)
	}
}

func TestOpaqueToken(t *testing.T) {
	plain, hash, err := GenerateOpaqueToken()
	if err != nil {
		t.Fatalf("GenerateOpaqueToken() error: %v", err)
	}
	if plain == "" || len(hash) != 64 || HashOpaqueToken(plain) != hash {
		t.Fatalf("unexpected opaque token output: plain=%q hash=%q", plain, hash)
	}
}
