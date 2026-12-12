package securities

import (
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"fmt"
	"strings"
)

const opaqueTokenBytes = 32

// GenerateOpaqueToken creates a URL-safe random token (for cookies or reset links) and its SHA-256 hex hash.
func GenerateOpaqueToken() (plainText string, tokenHash string, err error) {
	b := make([]byte, opaqueTokenBytes)
	if _, err := rand.Read(b); err != nil {
		return "", "", fmt.Errorf("generate opaque token: %w", err)
	}
	plain := base64.RawURLEncoding.EncodeToString(b)
	return plain, HashOpaqueToken(plain), nil
}

// HashOpaqueToken computes the SHA-256 hex digest of an opaque session or reset token.
func HashOpaqueToken(plainText string) string {
	sum := sha256.Sum256([]byte(strings.TrimSpace(plainText)))
	return hex.EncodeToString(sum[:])
}
