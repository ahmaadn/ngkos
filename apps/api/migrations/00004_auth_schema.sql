-- +goose Up
-- Browser login sessions
-- +goose StatementBegin
CREATE TABLE IF NOT EXISTS web_sessions (
    token_hash TEXT PRIMARY KEY CHECK (length(trim(token_hash)) > 0),
    user_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    last_used_at TEXT NOT NULL DEFAULT (datetime('now')),
    expires_at TEXT NOT NULL CHECK (datetime(expires_at) IS NOT NULL),
    ip_address TEXT,
    user_agent TEXT,

    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
-- +goose StatementEnd

CREATE INDEX IF NOT EXISTS idx_web_sessions_user_id
    ON web_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_web_sessions_expires_at
    ON web_sessions(expires_at);

-- CLI API tokens (e.g. ngk_...)
-- +goose StatementBegin
CREATE TABLE IF NOT EXISTS api_tokens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL COLLATE NOCASE CHECK (length(trim(name)) > 0),
    token_prefix TEXT NOT NULL CHECK (length(trim(token_prefix)) > 0),
    token_hash TEXT NOT NULL UNIQUE CHECK (length(trim(token_hash)) > 0),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    last_used_at TEXT CHECK (last_used_at IS NULL OR datetime(last_used_at) IS NOT NULL),
    expires_at TEXT CHECK (expires_at IS NULL OR datetime(expires_at) IS NOT NULL),
    revoked_at TEXT CHECK (revoked_at IS NULL OR datetime(revoked_at) IS NOT NULL),

    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
-- +goose StatementEnd

CREATE INDEX IF NOT EXISTS idx_api_tokens_user_id
    ON api_tokens(user_id, revoked_at);

-- Password reset tokens via email
-- +goose StatementBegin
CREATE TABLE IF NOT EXISTS password_reset_tokens (
    token_hash TEXT PRIMARY KEY CHECK (length(trim(token_hash)) > 0),
    user_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    expires_at TEXT NOT NULL CHECK (datetime(expires_at) IS NOT NULL),
    used_at TEXT CHECK (used_at IS NULL OR datetime(used_at) IS NOT NULL),

    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
-- +goose StatementEnd

CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_user_id
    ON password_reset_tokens(user_id);
CREATE INDEX IF NOT EXISTS idx_password_reset_tokens_expires_at
    ON password_reset_tokens(expires_at);

-- Login attempt audit / rate limiting
-- +goose StatementBegin
CREATE TABLE IF NOT EXISTS login_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL COLLATE NOCASE CHECK (length(trim(email)) > 0),
    ip_address TEXT,
    was_success INTEGER NOT NULL CHECK (was_success IN (0, 1)),
    attempted_at TEXT NOT NULL DEFAULT (datetime('now'))
);
-- +goose StatementEnd

CREATE INDEX IF NOT EXISTS idx_login_attempts_email_time
    ON login_attempts(email, attempted_at);
CREATE INDEX IF NOT EXISTS idx_login_attempts_ip_time
    ON login_attempts(ip_address, attempted_at);

-- +goose Down
DROP INDEX IF EXISTS idx_login_attempts_ip_time;
DROP INDEX IF EXISTS idx_login_attempts_email_time;
DROP TABLE IF EXISTS login_attempts;

DROP INDEX IF EXISTS idx_password_reset_tokens_expires_at;
DROP INDEX IF EXISTS idx_password_reset_tokens_user_id;
DROP TABLE IF EXISTS password_reset_tokens;

DROP INDEX IF EXISTS idx_api_tokens_user_id;
DROP TABLE IF EXISTS api_tokens;

DROP INDEX IF EXISTS idx_web_sessions_expires_at;
DROP INDEX IF EXISTS idx_web_sessions_user_id;
DROP TABLE IF EXISTS web_sessions;
