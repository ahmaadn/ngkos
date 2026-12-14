package auth

import (
	"context"
	"database/sql"
	"errors"
	"fmt"
	"strings"

	"ngkos/api/internal/database"
)

// SessionLookup pairs an active web_sessions record with its owning user.
type SessionLookup struct {
	Session WebSession
	User    User
}

// APITokenLookup pairs an active api_tokens record with its owning user.
type APITokenLookup struct {
	Token APIToken
	User  User
}

// Repository defines persistence operations for users, web_sessions, api_tokens, password_reset_tokens, and login_attempts.
type Repository interface {
	CountActiveRealUsers(ctx context.Context) (int, error)
	CreateUserWithDefaultBook(ctx context.Context, name, email, passwordHash string) (*User, error)
	GetUserByEmail(ctx context.Context, email string) (*User, error)
	GetUserByID(ctx context.Context, id int64) (*User, error)

	CountRecentFailedLogins(ctx context.Context, email, ipAddress, since string) (int, error)
	RecordLoginAttempt(ctx context.Context, email, ipAddress string, wasSuccess bool, attemptedAt string) error

	CreateWebSession(ctx context.Context, s WebSession) error
	FindActiveSessionByHash(ctx context.Context, tokenHash, now string) (*SessionLookup, error)
	TouchWebSession(ctx context.Context, tokenHash, now string) error
	DeleteWebSessionByHash(ctx context.Context, tokenHash string) error
	DeleteWebSessionsByUserID(ctx context.Context, userID int64) error

	CreateAPIToken(ctx context.Context, userID int64, name, tokenPrefix, tokenHash string, expiresAt *string) (*APIToken, error)
	ListAPITokensByUser(ctx context.Context, userID int64) ([]APIToken, error)
	FindActiveAPITokenByHash(ctx context.Context, tokenHash, now string) (*APITokenLookup, error)
	TouchAPIToken(ctx context.Context, tokenID int64, now string) error
	RevokeAPIToken(ctx context.Context, tokenID, userID int64, revokedAt string) error

	CreatePasswordResetToken(ctx context.Context, tokenHash string, userID int64, expiresAt string) error
	ConsumePasswordResetToken(ctx context.Context, tokenHash, now, newPasswordHash string) (int64, error)
}

// SQLRepository implements Repository using database.Store.
type SQLRepository struct {
	store *database.Store
}

// NewRepository constructs a SQLRepository backed by db.
func NewRepository(db database.DB) *SQLRepository {
	return &SQLRepository{store: database.NewStore(db)}
}

func (r *SQLRepository) CountActiveRealUsers(ctx context.Context) (int, error) {
	var count int
	err := r.store.SQL().QueryRowContext(
		ctx,
		`SELECT COUNT(*) FROM users
		 WHERE password_hash NOT LIKE '$disabled$%'
		   AND LOWER(email) != 'default@ngkos.local'`,
	).Scan(&count)
	if err != nil {
		return 0, database.MapDBError(err)
	}
	return count, nil
}

func (r *SQLRepository) CreateUserWithDefaultBook(ctx context.Context, name, email, passwordHash string) (*User, error) {
	trimmedName := strings.TrimSpace(name)
	trimmedEmail := strings.ToLower(strings.TrimSpace(email))

	var existingID int64
	err := r.store.SQL().QueryRowContext(
		ctx,
		`SELECT id FROM users WHERE LOWER(email) = LOWER(?)`,
		trimmedEmail,
	).Scan(&existingID)
	if err == nil {
		return nil, fmt.Errorf("%w: email '%s' sudah terdaftar", database.ErrConflict, trimmedEmail)
	}
	if !errors.Is(err, sql.ErrNoRows) {
		return nil, database.MapDBError(err)
	}

	tx, err := r.store.SQL().BeginTx(ctx, nil)
	if err != nil {
		return nil, database.MapDBError(err)
	}
	defer func() { _ = tx.Rollback() }()

	res, err := tx.ExecContext(
		ctx,
		`INSERT INTO users (name, email, password_hash, is_active) VALUES (?, ?, ?, 1)`,
		trimmedName, trimmedEmail, passwordHash,
	)
	if err != nil {
		return nil, database.MapDBError(err)
	}
	userID, err := res.LastInsertId()
	if err != nil {
		return nil, fmt.Errorf("user last insert id: %w", err)
	}

	if _, err := tx.ExecContext(
		ctx,
		`INSERT INTO books (user_id, name, description) VALUES (?, 'Buku Utama', 'Buku kas default')`,
		userID,
	); err != nil {
		return nil, database.MapDBError(err)
	}

	if err := tx.Commit(); err != nil {
		return nil, database.MapDBError(err)
	}
	return r.GetUserByID(ctx, userID)
}

func (r *SQLRepository) GetUserByEmail(ctx context.Context, email string) (*User, error) {
	var u User
	err := r.store.SQL().QueryRowContext(
		ctx,
		`SELECT id, name, email, password_hash, is_active, created_at, updated_at
		 FROM users WHERE LOWER(email) = LOWER(?)`,
		strings.TrimSpace(email),
	).Scan(&u.ID, &u.Name, &u.Email, &u.PasswordHash, &u.IsActive, &u.CreatedAt, &u.UpdatedAt)
	if err != nil {
		return nil, database.MapDBError(err)
	}
	return &u, nil
}

func (r *SQLRepository) GetUserByID(ctx context.Context, id int64) (*User, error) {
	var u User
	err := r.store.SQL().QueryRowContext(
		ctx,
		`SELECT id, name, email, password_hash, is_active, created_at, updated_at
		 FROM users WHERE id = ?`,
		id,
	).Scan(&u.ID, &u.Name, &u.Email, &u.PasswordHash, &u.IsActive, &u.CreatedAt, &u.UpdatedAt)
	if err != nil {
		return nil, database.MapDBError(err)
	}
	return &u, nil
}

func (r *SQLRepository) CountRecentFailedLogins(ctx context.Context, email, ipAddress, since string) (int, error) {
	var count int
	err := r.store.SQL().QueryRowContext(
		ctx,
		`SELECT COUNT(*) FROM login_attempts
		 WHERE was_success = 0
		   AND attempted_at >= ?
		   AND (LOWER(email) = LOWER(?) OR (? != '' AND ip_address = ?))`,
		since, strings.TrimSpace(email), ipAddress, ipAddress,
	).Scan(&count)
	if err != nil {
		return 0, database.MapDBError(err)
	}
	return count, nil
}

func (r *SQLRepository) RecordLoginAttempt(ctx context.Context, email, ipAddress string, wasSuccess bool, attemptedAt string) error {
	successInt := 0
	if wasSuccess {
		successInt = 1
	}
	var ipParam any
	if strings.TrimSpace(ipAddress) != "" {
		ipParam = strings.TrimSpace(ipAddress)
	}
	_, err := r.store.SQL().ExecContext(
		ctx,
		`INSERT INTO login_attempts (email, ip_address, was_success, attempted_at) VALUES (?, ?, ?, ?)`,
		strings.ToLower(strings.TrimSpace(email)), ipParam, successInt, attemptedAt,
	)
	return database.MapDBError(err)
}

func (r *SQLRepository) CreateWebSession(ctx context.Context, s WebSession) error {
	var ipParam, uaParam any
	if strings.TrimSpace(s.IPAddress) != "" {
		ipParam = strings.TrimSpace(s.IPAddress)
	}
	if strings.TrimSpace(s.UserAgent) != "" {
		uaParam = strings.TrimSpace(s.UserAgent)
	}
	_, err := r.store.SQL().ExecContext(
		ctx,
		`INSERT INTO web_sessions (token_hash, user_id, created_at, last_used_at, expires_at, ip_address, user_agent)
		 VALUES (?, ?, ?, ?, ?, ?, ?)`,
		s.TokenHash, s.UserID, s.CreatedAt, s.LastUsedAt, s.ExpiresAt, ipParam, uaParam,
	)
	return database.MapDBError(err)
}

func (r *SQLRepository) FindActiveSessionByHash(ctx context.Context, tokenHash, now string) (*SessionLookup, error) {
	var out SessionLookup
	var ip, ua sql.NullString
	err := r.store.SQL().QueryRowContext(
		ctx,
		`SELECT
			s.token_hash, s.user_id, s.created_at, s.last_used_at, s.expires_at, s.ip_address, s.user_agent,
			u.id, u.name, u.email, u.password_hash, u.is_active, u.created_at, u.updated_at
		 FROM web_sessions s
		 JOIN users u ON u.id = s.user_id
		 WHERE s.token_hash = ? AND s.expires_at > ? AND u.is_active = 1`,
		tokenHash, now,
	).Scan(
		&out.Session.TokenHash, &out.Session.UserID, &out.Session.CreatedAt, &out.Session.LastUsedAt, &out.Session.ExpiresAt, &ip, &ua,
		&out.User.ID, &out.User.Name, &out.User.Email, &out.User.PasswordHash, &out.User.IsActive, &out.User.CreatedAt, &out.User.UpdatedAt,
	)
	if err != nil {
		return nil, database.MapDBError(err)
	}
	out.Session.IPAddress = ip.String
	out.Session.UserAgent = ua.String
	return &out, nil
}

func (r *SQLRepository) TouchWebSession(ctx context.Context, tokenHash, now string) error {
	_, err := r.store.SQL().ExecContext(
		ctx,
		`UPDATE web_sessions SET last_used_at = ? WHERE token_hash = ?`,
		now, tokenHash,
	)
	return database.MapDBError(err)
}

func (r *SQLRepository) DeleteWebSessionByHash(ctx context.Context, tokenHash string) error {
	_, err := r.store.SQL().ExecContext(
		ctx,
		`DELETE FROM web_sessions WHERE token_hash = ?`,
		tokenHash,
	)
	return database.MapDBError(err)
}

func (r *SQLRepository) DeleteWebSessionsByUserID(ctx context.Context, userID int64) error {
	_, err := r.store.SQL().ExecContext(
		ctx,
		`DELETE FROM web_sessions WHERE user_id = ?`,
		userID,
	)
	return database.MapDBError(err)
}

func (r *SQLRepository) CreateAPIToken(ctx context.Context, userID int64, name, tokenPrefix, tokenHash string, expiresAt *string) (*APIToken, error) {
	var expParam any
	if expiresAt != nil {
		expParam = *expiresAt
	}
	id, err := r.store.InsertID(
		ctx,
		`INSERT INTO api_tokens (user_id, name, token_prefix, token_hash, expires_at) VALUES (?, ?, ?, ?, ?)`,
		userID, strings.TrimSpace(name), tokenPrefix, tokenHash, expParam,
	)
	if err != nil {
		return nil, err
	}
	return r.getAPITokenByID(ctx, id)
}

func (r *SQLRepository) getAPITokenByID(ctx context.Context, id int64) (*APIToken, error) {
	var t APIToken
	var lastUsed, expiresAt, revokedAt sql.NullString
	err := r.store.SQL().QueryRowContext(
		ctx,
		`SELECT id, user_id, name, token_prefix, token_hash, created_at, last_used_at, expires_at, revoked_at
		 FROM api_tokens WHERE id = ?`,
		id,
	).Scan(&t.ID, &t.UserID, &t.Name, &t.TokenPrefix, &t.TokenHash, &t.CreatedAt, &lastUsed, &expiresAt, &revokedAt)
	if err != nil {
		return nil, database.MapDBError(err)
	}
	t.LastUsedAt = nullStringPtr(lastUsed)
	t.ExpiresAt = nullStringPtr(expiresAt)
	t.RevokedAt = nullStringPtr(revokedAt)
	return &t, nil
}

func (r *SQLRepository) ListAPITokensByUser(ctx context.Context, userID int64) ([]APIToken, error) {
	rows, err := r.store.SQL().QueryContext(
		ctx,
		`SELECT id, user_id, name, token_prefix, token_hash, created_at, last_used_at, expires_at, revoked_at
		 FROM api_tokens
		 WHERE user_id = ? AND revoked_at IS NULL
		 ORDER BY id DESC`,
		userID,
	)
	if err != nil {
		return nil, database.MapDBError(err)
	}
	defer rows.Close()

	out := []APIToken{}
	for rows.Next() {
		var t APIToken
		var lastUsed, expiresAt, revokedAt sql.NullString
		if err := rows.Scan(&t.ID, &t.UserID, &t.Name, &t.TokenPrefix, &t.TokenHash, &t.CreatedAt, &lastUsed, &expiresAt, &revokedAt); err != nil {
			return nil, database.MapDBError(err)
		}
		t.LastUsedAt = nullStringPtr(lastUsed)
		t.ExpiresAt = nullStringPtr(expiresAt)
		t.RevokedAt = nullStringPtr(revokedAt)
		out = append(out, t)
	}
	return out, database.MapDBError(rows.Err())
}

func (r *SQLRepository) FindActiveAPITokenByHash(ctx context.Context, tokenHash, now string) (*APITokenLookup, error) {
	var out APITokenLookup
	var lastUsed, expiresAt, revokedAt sql.NullString
	err := r.store.SQL().QueryRowContext(
		ctx,
		`SELECT
			t.id, t.user_id, t.name, t.token_prefix, t.token_hash, t.created_at, t.last_used_at, t.expires_at, t.revoked_at,
			u.id, u.name, u.email, u.password_hash, u.is_active, u.created_at, u.updated_at
		 FROM api_tokens t
		 JOIN users u ON u.id = t.user_id
		 WHERE t.token_hash = ?
		   AND t.revoked_at IS NULL
		   AND (t.expires_at IS NULL OR t.expires_at > ?)
		   AND u.is_active = 1`,
		tokenHash, now,
	).Scan(
		&out.Token.ID, &out.Token.UserID, &out.Token.Name, &out.Token.TokenPrefix, &out.Token.TokenHash,
		&out.Token.CreatedAt, &lastUsed, &expiresAt, &revokedAt,
		&out.User.ID, &out.User.Name, &out.User.Email, &out.User.PasswordHash, &out.User.IsActive, &out.User.CreatedAt, &out.User.UpdatedAt,
	)
	if err != nil {
		return nil, database.MapDBError(err)
	}
	out.Token.LastUsedAt = nullStringPtr(lastUsed)
	out.Token.ExpiresAt = nullStringPtr(expiresAt)
	out.Token.RevokedAt = nullStringPtr(revokedAt)
	return &out, nil
}

func (r *SQLRepository) TouchAPIToken(ctx context.Context, tokenID int64, now string) error {
	_, err := r.store.SQL().ExecContext(
		ctx,
		`UPDATE api_tokens SET last_used_at = ? WHERE id = ?`,
		now, tokenID,
	)
	return database.MapDBError(err)
}

func (r *SQLRepository) RevokeAPIToken(ctx context.Context, tokenID, userID int64, revokedAt string) error {
	return r.store.ExecAffected(
		ctx,
		`UPDATE api_tokens SET revoked_at = ? WHERE id = ? AND user_id = ? AND revoked_at IS NULL`,
		revokedAt, tokenID, userID,
	)
}

func (r *SQLRepository) CreatePasswordResetToken(ctx context.Context, tokenHash string, userID int64, expiresAt string) error {
	_, err := r.store.SQL().ExecContext(
		ctx,
		`INSERT INTO password_reset_tokens (token_hash, user_id, expires_at) VALUES (?, ?, ?)`,
		tokenHash, userID, expiresAt,
	)
	return database.MapDBError(err)
}

func (r *SQLRepository) ConsumePasswordResetToken(ctx context.Context, tokenHash, now, newPasswordHash string) (int64, error) {
	tx, err := r.store.SQL().BeginTx(ctx, nil)
	if err != nil {
		return 0, database.MapDBError(err)
	}
	defer func() { _ = tx.Rollback() }()

	var userID int64
	err = tx.QueryRowContext(
		ctx,
		`SELECT user_id FROM password_reset_tokens
		 WHERE token_hash = ? AND used_at IS NULL AND expires_at > ?`,
		tokenHash, now,
	).Scan(&userID)
	if err != nil {
		return 0, database.MapDBError(err)
	}

	res, err := tx.ExecContext(
		ctx,
		`UPDATE password_reset_tokens SET used_at = ? WHERE token_hash = ? AND used_at IS NULL`,
		now, tokenHash,
	)
	if err != nil {
		return 0, database.MapDBError(err)
	}
	if n, _ := res.RowsAffected(); n == 0 {
		return 0, database.ErrNotFound
	}

	if _, err := tx.ExecContext(
		ctx,
		`UPDATE users SET password_hash = ? WHERE id = ?`,
		newPasswordHash, userID,
	); err != nil {
		return 0, database.MapDBError(err)
	}

	if _, err := tx.ExecContext(
		ctx,
		`DELETE FROM web_sessions WHERE user_id = ?`,
		userID,
	); err != nil {
		return 0, database.MapDBError(err)
	}

	if err := tx.Commit(); err != nil {
		return 0, database.MapDBError(err)
	}
	return userID, nil
}

func nullStringPtr(ns sql.NullString) *string {
	if !ns.Valid {
		return nil
	}
	s := ns.String
	return &s
}
