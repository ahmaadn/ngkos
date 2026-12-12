package securities

import (
	"crypto/rand"
	"crypto/subtle"
	"encoding/base64"
	"fmt"
	"strings"

	"golang.org/x/crypto/argon2"
)

const (
	argonMemoryKB uint32 = 64 * 1024
	argonTime     uint32 = 3
	argonThreads  uint8  = 2
	argonKeyLen   uint32 = 32
	argonSaltLen         = 16
)

// HashPassword hashes plainPassword using Argon2id and encodes it in PHC string format.
func HashPassword(plainPassword string) (string, error) {
	if plainPassword == "" {
		return "", fmt.Errorf("password must not be empty")
	}

	salt := make([]byte, argonSaltLen)
	if _, err := rand.Read(salt); err != nil {
		return "", fmt.Errorf("generate password salt: %w", err)
	}

	hash := argon2.IDKey([]byte(plainPassword), salt, argonTime, argonMemoryKB, argonThreads, argonKeyLen)
	return fmt.Sprintf(
		"$argon2id$v=%d$m=%d,t=%d,p=%d$%s$%s",
		argon2.Version,
		argonMemoryKB,
		argonTime,
		argonThreads,
		base64.RawStdEncoding.EncodeToString(salt),
		base64.RawStdEncoding.EncodeToString(hash),
	), nil
}

// VerifyPassword checks plainPassword against a PHC-encoded Argon2id hash in constant time.
// Non-Argon2id values (such as disabled sentinel hashes) return (false, nil).
func VerifyPassword(plainPassword, encodedHash string) (bool, error) {
	if plainPassword == "" || !strings.HasPrefix(encodedHash, "$argon2id$") {
		return false, nil
	}

	parts := strings.Split(encodedHash, "$")
	if len(parts) != 6 {
		return false, nil
	}

	var version int
	if _, err := fmt.Sscanf(parts[2], "v=%d", &version); err != nil || version != argon2.Version {
		return false, nil
	}

	var memory, timeCost uint32
	var threads uint8
	if _, err := fmt.Sscanf(parts[3], "m=%d,t=%d,p=%d", &memory, &timeCost, &threads); err != nil {
		return false, nil
	}
	if memory == 0 || timeCost == 0 || threads == 0 {
		return false, nil
	}

	salt, err := base64.RawStdEncoding.DecodeString(parts[4])
	if err != nil {
		return false, nil
	}
	expectedHash, err := base64.RawStdEncoding.DecodeString(parts[5])
	if err != nil || len(expectedHash) == 0 {
		return false, nil
	}

	computed := argon2.IDKey([]byte(plainPassword), salt, timeCost, memory, threads, uint32(len(expectedHash)))
	return subtle.ConstantTimeCompare(computed, expectedHash) == 1, nil
}
