-- +goose Up
-- +goose StatementBegin
CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    type TEXT NOT NULL CHECK (type IN ('cash', 'bank', 'ewallet')),
    initial_balance INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
-- +goose StatementEnd

-- +goose StatementBegin
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL COLLATE NOCASE,
    type TEXT NOT NULL CHECK (type IN ('income', 'expense')),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    UNIQUE(name, type)
);
-- +goose StatementEnd

-- +goose StatementBegin
CREATE TABLE IF NOT EXISTS recurring_bills (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    amount INTEGER NOT NULL CHECK (amount > 0),
    category_id INTEGER NOT NULL,
    default_account_id INTEGER,
    due_day INTEGER NOT NULL CHECK (due_day BETWEEN 1 AND 31),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT,
    FOREIGN KEY (default_account_id) REFERENCES accounts(id) ON DELETE SET NULL
);
-- +goose StatementEnd

-- +goose StatementBegin
CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    type TEXT NOT NULL CHECK (type IN ('income', 'expense', 'transfer')),
    amount INTEGER NOT NULL CHECK (amount > 0),
    account_id INTEGER NOT NULL,
    to_account_id INTEGER,
    category_id INTEGER,
    recurring_bill_id INTEGER,
    note TEXT NOT NULL CHECK (length(trim(note)) > 0),
    transaction_date TEXT NOT NULL CHECK (
        transaction_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
        AND date(transaction_date) IS NOT NULL
    ),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),

    FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE RESTRICT,
    FOREIGN KEY (to_account_id) REFERENCES accounts(id) ON DELETE RESTRICT,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT,
    FOREIGN KEY (recurring_bill_id) REFERENCES recurring_bills(id) ON DELETE SET NULL,

    CHECK (
        (
            type = 'transfer'
            AND to_account_id IS NOT NULL
            AND to_account_id != account_id
            AND category_id IS NULL
        )
        OR (type IN ('income', 'expense') AND to_account_id IS NULL AND category_id IS NOT NULL)
    )
);
-- +goose StatementEnd

-- +goose StatementBegin
CREATE TABLE IF NOT EXISTS budgets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER NOT NULL,
    month TEXT NOT NULL CHECK (month GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
    limit_amount INTEGER NOT NULL CHECK (limit_amount > 0),
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE,
    UNIQUE(category_id, month)
);
-- +goose StatementEnd

CREATE INDEX IF NOT EXISTS idx_transactions_date_desc
    ON transactions(transaction_date DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_transactions_type_date
    ON transactions(type, transaction_date);
CREATE INDEX IF NOT EXISTS idx_transactions_category
    ON transactions(category_id);
CREATE INDEX IF NOT EXISTS idx_transactions_bill
    ON transactions(recurring_bill_id, transaction_date);

-- +goose StatementBegin
CREATE TRIGGER IF NOT EXISTS trg_transactions_updated_at
AFTER UPDATE ON transactions
FOR EACH ROW
BEGIN
    UPDATE transactions
    SET updated_at = datetime('now', 'localtime')
    WHERE id = OLD.id;
END;
-- +goose StatementEnd

-- +goose StatementBegin
CREATE VIEW IF NOT EXISTS v_account_balances AS
SELECT
    a.id,
    a.name,
    a.type,
    a.initial_balance,
    a.initial_balance + COALESCE(SUM(
        CASE
            WHEN t.type = 'income' AND t.account_id = a.id THEN t.amount
            WHEN t.type = 'expense' AND t.account_id = a.id THEN -t.amount
            WHEN t.type = 'transfer' AND t.account_id = a.id THEN -t.amount
            WHEN t.type = 'transfer' AND t.to_account_id = a.id THEN t.amount
            ELSE 0
        END
    ), 0) AS current_balance
FROM accounts a
LEFT JOIN transactions t
    ON a.id = t.account_id OR a.id = t.to_account_id
WHERE a.is_active = 1
GROUP BY a.id, a.name, a.type, a.initial_balance;
-- +goose StatementEnd

-- +goose StatementBegin
CREATE VIEW IF NOT EXISTS v_monthly_summary AS
SELECT
    strftime('%Y-%m', transaction_date) AS month,
    COALESCE(SUM(CASE WHEN type = 'income' THEN amount ELSE 0 END), 0) AS total_income,
    COALESCE(SUM(CASE WHEN type = 'expense' THEN amount ELSE 0 END), 0) AS total_expense,
    COALESCE(SUM(
        CASE
            WHEN type = 'income' THEN amount
            WHEN type = 'expense' THEN -amount
            ELSE 0
        END
    ), 0) AS net_cashflow
FROM transactions
GROUP BY strftime('%Y-%m', transaction_date)
ORDER BY month DESC;
-- +goose StatementEnd

-- +goose StatementBegin
CREATE VIEW IF NOT EXISTS v_budget_status AS
SELECT
    b.id AS budget_id,
    b.month,
    c.id AS category_id,
    c.name AS category_name,
    b.limit_amount,
    COALESCE(SUM(t.amount), 0) AS spent_amount,
    b.limit_amount - COALESCE(SUM(t.amount), 0) AS remaining_amount,
    ROUND((COALESCE(SUM(t.amount), 0) * 100.0) / b.limit_amount, 1) AS usage_percent
FROM budgets b
JOIN categories c ON c.id = b.category_id
LEFT JOIN transactions t
    ON t.category_id = b.category_id
    AND t.type = 'expense'
    AND strftime('%Y-%m', t.transaction_date) = b.month
GROUP BY b.id, b.month, c.id, c.name, b.limit_amount;
-- +goose StatementEnd

-- +goose Down
DROP VIEW IF EXISTS v_budget_status;
DROP VIEW IF EXISTS v_monthly_summary;
DROP VIEW IF EXISTS v_account_balances;
DROP TRIGGER IF EXISTS trg_transactions_updated_at;
DROP INDEX IF EXISTS idx_transactions_bill;
DROP INDEX IF EXISTS idx_transactions_category;
DROP INDEX IF EXISTS idx_transactions_type_date;
DROP INDEX IF EXISTS idx_transactions_date_desc;
DROP TABLE IF EXISTS budgets;
DROP TABLE IF EXISTS transactions;
DROP TABLE IF EXISTS recurring_bills;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS accounts;
