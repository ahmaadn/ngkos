-- +goose NO TRANSACTION
-- +goose Up
PRAGMA foreign_keys = OFF;

-- +goose StatementBegin
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL COLLATE NOCASE CHECK (length(trim(name)) > 0),
    email TEXT NOT NULL UNIQUE COLLATE NOCASE CHECK (length(trim(email)) > 0),
    password_hash TEXT NOT NULL CHECK (length(trim(password_hash)) > 0),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
-- +goose StatementEnd

-- +goose StatementBegin
CREATE TABLE IF NOT EXISTS books (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL DEFAULT 1,
    name TEXT NOT NULL COLLATE NOCASE CHECK (length(trim(name)) > 0),
    description TEXT NOT NULL DEFAULT '',
    is_archived INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    archived_at TEXT CHECK (archived_at IS NULL OR datetime(archived_at) IS NOT NULL),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),

    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    UNIQUE(user_id, name),
    CHECK (is_archived = 1 OR archived_at IS NULL)
);
-- +goose StatementEnd

CREATE INDEX IF NOT EXISTS idx_users_active
    ON users(is_active);
CREATE INDEX IF NOT EXISTS idx_books_user_archived
    ON books(user_id, is_archived, id);

-- +goose StatementBegin
CREATE TRIGGER IF NOT EXISTS trg_users_updated_at
AFTER UPDATE ON users
FOR EACH ROW
WHEN NEW.updated_at = OLD.updated_at
BEGIN
    UPDATE users
    SET updated_at = datetime('now', 'localtime')
    WHERE id = OLD.id;
END;
-- +goose StatementEnd

-- +goose StatementBegin
CREATE TRIGGER IF NOT EXISTS trg_books_updated_at
AFTER UPDATE ON books
FOR EACH ROW
WHEN NEW.updated_at = OLD.updated_at
BEGIN
    UPDATE books
    SET updated_at = datetime('now', 'localtime')
    WHERE id = OLD.id;
END;
-- +goose StatementEnd

INSERT OR IGNORE INTO users (id, name, email, password_hash, is_active)
VALUES (1, 'Default User', 'default@ngkos.local', '$disabled$default-user-no-login', 1);

INSERT OR IGNORE INTO books (id, user_id, name, description)
VALUES (1, 1, 'Buku Utama', 'Buku kas default');

-- Drop dependent views before rebuilding tables with book_id
DROP VIEW IF EXISTS v_plans_detail;
DROP VIEW IF EXISTS v_plan_groups_summary;
DROP VIEW IF EXISTS v_budget_status;
DROP VIEW IF EXISTS v_monthly_summary;
DROP VIEW IF EXISTS v_account_balances;

-- Rebuild 00001_initial_schema tables with NOT NULL DEFAULT 1 book_id
-- +goose StatementBegin
CREATE TABLE accounts_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER NOT NULL DEFAULT 1,
    name TEXT NOT NULL COLLATE NOCASE,
    type TEXT NOT NULL CHECK (type IN ('cash', 'bank', 'ewallet')),
    initial_balance INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE,
    UNIQUE(book_id, name)
);
-- +goose StatementEnd
INSERT INTO accounts_new (id, book_id, name, type, initial_balance, is_active, created_at)
SELECT id, 1, name, type, initial_balance, is_active, created_at FROM accounts;
DROP TABLE accounts;
ALTER TABLE accounts_new RENAME TO accounts;
CREATE INDEX IF NOT EXISTS idx_accounts_book_active
    ON accounts(book_id, is_active, id);

-- +goose StatementBegin
CREATE TABLE categories_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER NOT NULL DEFAULT 1,
    name TEXT NOT NULL COLLATE NOCASE,
    type TEXT NOT NULL CHECK (type IN ('income', 'expense')),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE,
    UNIQUE(book_id, name, type)
);
-- +goose StatementEnd
INSERT INTO categories_new (id, book_id, name, type, is_active)
SELECT id, 1, name, type, is_active FROM categories;
DROP TABLE categories;
ALTER TABLE categories_new RENAME TO categories;
CREATE INDEX IF NOT EXISTS idx_categories_book_active
    ON categories(book_id, is_active, type, id);

-- +goose StatementBegin
CREATE TABLE recurring_bills_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER NOT NULL DEFAULT 1,
    name TEXT NOT NULL COLLATE NOCASE,
    amount INTEGER NOT NULL CHECK (amount > 0),
    category_id INTEGER NOT NULL,
    default_account_id INTEGER,
    due_day INTEGER NOT NULL CHECK (due_day BETWEEN 1 AND 31),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT,
    FOREIGN KEY (default_account_id) REFERENCES accounts(id) ON DELETE SET NULL,
    UNIQUE(book_id, name)
);
-- +goose StatementEnd
INSERT INTO recurring_bills_new (id, book_id, name, amount, category_id, default_account_id, due_day, is_active)
SELECT id, 1, name, amount, category_id, default_account_id, due_day, is_active FROM recurring_bills;
DROP TABLE recurring_bills;
ALTER TABLE recurring_bills_new RENAME TO recurring_bills;
CREATE INDEX IF NOT EXISTS idx_recurring_bills_book_active
    ON recurring_bills(book_id, is_active, due_day);

-- +goose StatementBegin
CREATE TABLE transactions_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER NOT NULL DEFAULT 1,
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

    FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE,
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
INSERT INTO transactions_new (
    id, book_id, type, amount, account_id, to_account_id, category_id, recurring_bill_id,
    note, transaction_date, created_at, updated_at
)
SELECT
    id, 1, type, amount, account_id, to_account_id, category_id, recurring_bill_id,
    note, transaction_date, created_at, updated_at
FROM transactions;
DROP TABLE transactions;
ALTER TABLE transactions_new RENAME TO transactions;
CREATE INDEX IF NOT EXISTS idx_transactions_date_desc
    ON transactions(transaction_date DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_transactions_type_date
    ON transactions(type, transaction_date);
CREATE INDEX IF NOT EXISTS idx_transactions_category
    ON transactions(category_id);
CREATE INDEX IF NOT EXISTS idx_transactions_bill
    ON transactions(recurring_bill_id, transaction_date);
CREATE INDEX IF NOT EXISTS idx_transactions_book_date
    ON transactions(book_id, transaction_date DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_transactions_book_type_date
    ON transactions(book_id, type, transaction_date);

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
CREATE TABLE budgets_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER NOT NULL DEFAULT 1,
    category_id INTEGER NOT NULL,
    month TEXT NOT NULL CHECK (month GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
    limit_amount INTEGER NOT NULL CHECK (limit_amount > 0),
    FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE,
    UNIQUE(category_id, month)
);
-- +goose StatementEnd
INSERT INTO budgets_new (id, book_id, category_id, month, limit_amount)
SELECT id, 1, category_id, month, limit_amount FROM budgets;
DROP TABLE budgets;
ALTER TABLE budgets_new RENAME TO budgets;
CREATE INDEX IF NOT EXISTS idx_budgets_book_month
    ON budgets(book_id, month);

-- Rebuild 00002_plans_schema tables (plan_groups, plans) with NOT NULL DEFAULT 1 book_id
-- +goose StatementBegin
CREATE TABLE plan_groups_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER NOT NULL DEFAULT 1,
    name TEXT NOT NULL COLLATE NOCASE,
    description TEXT NOT NULL DEFAULT '',
    target_month TEXT CHECK (
        target_month IS NULL
        OR target_month GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'
    ),
    is_archived INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE,
    UNIQUE(book_id, name)
);
-- +goose StatementEnd
INSERT INTO plan_groups_new (
    id, book_id, name, description, target_month, is_archived, sort_order, created_at, updated_at
)
SELECT
    id, 1, name, description, target_month, is_archived, sort_order, created_at, updated_at
FROM plan_groups;
DROP TABLE plan_groups;
ALTER TABLE plan_groups_new RENAME TO plan_groups;
CREATE INDEX IF NOT EXISTS idx_plan_groups_sort
    ON plan_groups(is_archived, sort_order, name);
CREATE INDEX IF NOT EXISTS idx_plan_groups_book_sort
    ON plan_groups(book_id, is_archived, sort_order, name);

-- +goose StatementBegin
CREATE TRIGGER IF NOT EXISTS trg_plan_groups_updated_at
AFTER UPDATE ON plan_groups
FOR EACH ROW
WHEN NEW.updated_at = OLD.updated_at
BEGIN
    UPDATE plan_groups
    SET updated_at = datetime('now', 'localtime')
    WHERE id = OLD.id;
END;
-- +goose StatementEnd

-- +goose StatementBegin
CREATE TABLE plans_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER NOT NULL DEFAULT 1,
    group_id INTEGER,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    quantity INTEGER NOT NULL DEFAULT 1 CHECK (quantity > 0),
    min_budget INTEGER NOT NULL DEFAULT 0 CHECK (min_budget >= 0),
    max_budget INTEGER CHECK (max_budget IS NULL OR max_budget >= min_budget),
    actual_price INTEGER CHECK (actual_price IS NULL OR actual_price > 0),
    status TEXT NOT NULL DEFAULT 'planned' CHECK (status IN ('planned', 'bought', 'skipped')),
    priority TEXT NOT NULL DEFAULT 'medium' CHECK (priority IN ('low', 'medium', 'high')),
    category_id INTEGER,
    account_id INTEGER,
    transaction_id INTEGER,
    target_date TEXT CHECK (
        target_date IS NULL OR (
            target_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
            AND date(target_date) IS NOT NULL
        )
    ),
    purchased_at TEXT CHECK (
        purchased_at IS NULL OR (
            purchased_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
            AND date(purchased_at) IS NOT NULL
        )
    ),
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),

    FOREIGN KEY (book_id) REFERENCES books(id) ON DELETE CASCADE,
    FOREIGN KEY (group_id) REFERENCES plan_groups(id) ON DELETE SET NULL,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL,
    FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE SET NULL,
    FOREIGN KEY (transaction_id) REFERENCES transactions(id) ON DELETE SET NULL,

    CHECK (
        status = 'bought'
        OR (actual_price IS NULL AND purchased_at IS NULL AND transaction_id IS NULL)
    )
);
-- +goose StatementEnd
INSERT INTO plans_new (
    id, book_id, group_id, name, quantity, min_budget, max_budget, actual_price,
    status, priority, category_id, account_id, transaction_id, target_date,
    purchased_at, note, created_at, updated_at
)
SELECT
    id, 1, group_id, name, quantity, min_budget, max_budget, actual_price,
    status, priority, category_id, account_id, transaction_id, target_date,
    purchased_at, note, created_at, updated_at
FROM plans;
DROP TABLE plans;
ALTER TABLE plans_new RENAME TO plans;
CREATE INDEX IF NOT EXISTS idx_plans_group_status
    ON plans(group_id, status);
CREATE INDEX IF NOT EXISTS idx_plans_status_priority
    ON plans(status, priority, target_date);
CREATE INDEX IF NOT EXISTS idx_plans_category
    ON plans(category_id);
CREATE INDEX IF NOT EXISTS idx_plans_transaction
    ON plans(transaction_id);
CREATE INDEX IF NOT EXISTS idx_plans_book_status
    ON plans(book_id, status, priority, target_date);

-- +goose StatementBegin
CREATE TRIGGER IF NOT EXISTS trg_plans_updated_at
AFTER UPDATE ON plans
FOR EACH ROW
WHEN NEW.updated_at = OLD.updated_at
BEGIN
    UPDATE plans
    SET updated_at = datetime('now', 'localtime')
    WHERE id = OLD.id;
END;
-- +goose StatementEnd

-- Recreate views with book_id awareness
-- +goose StatementBegin
CREATE VIEW IF NOT EXISTS v_account_balances AS
SELECT
    a.id,
    a.book_id,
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
GROUP BY a.id, a.book_id, a.name, a.type, a.initial_balance;
-- +goose StatementEnd

-- +goose StatementBegin
CREATE VIEW IF NOT EXISTS v_monthly_summary AS
SELECT
    book_id,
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
GROUP BY book_id, strftime('%Y-%m', transaction_date)
ORDER BY month DESC;
-- +goose StatementEnd

-- +goose StatementBegin
CREATE VIEW IF NOT EXISTS v_budget_status AS
SELECT
    b.id AS budget_id,
    b.book_id,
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
    AND t.book_id = b.book_id
    AND t.type = 'expense'
    AND strftime('%Y-%m', t.transaction_date) = b.month
GROUP BY b.id, b.book_id, b.month, c.id, c.name, b.limit_amount;
-- +goose StatementEnd

-- +goose StatementBegin
CREATE VIEW IF NOT EXISTS v_plan_groups_summary AS
SELECT
    pg.id AS group_id,
    pg.book_id,
    pg.name AS group_name,
    pg.description,
    pg.target_month,
    pg.is_archived,
    pg.sort_order,
    COUNT(p.id) AS total_items,
    COALESCE(SUM(CASE WHEN p.status = 'planned' THEN 1 ELSE 0 END), 0) AS planned_count,
    COALESCE(SUM(CASE WHEN p.status = 'bought' THEN 1 ELSE 0 END), 0) AS bought_count,
    COALESCE(SUM(CASE WHEN p.status = 'skipped' THEN 1 ELSE 0 END), 0) AS skipped_count,
    COALESCE(
        SUM(CASE WHEN p.status = 'planned' THEN p.min_budget ELSE 0 END), 0
    ) AS planned_min_total,
    COALESCE(
        SUM(
            CASE
                WHEN p.status = 'planned' THEN COALESCE(p.max_budget, p.min_budget)
                ELSE 0
            END
        ),
        0
    ) AS planned_max_total,
    COALESCE(
        SUM(CASE WHEN p.status = 'bought' THEN COALESCE(p.actual_price, 0) ELSE 0 END), 0
    ) AS actual_spent_total
FROM plan_groups pg
LEFT JOIN plans p ON p.group_id = pg.id
GROUP BY pg.id, pg.book_id, pg.name, pg.description, pg.target_month, pg.is_archived, pg.sort_order
ORDER BY pg.is_archived ASC, pg.sort_order ASC, pg.name ASC;
-- +goose StatementEnd

-- +goose StatementBegin
CREATE VIEW IF NOT EXISTS v_plans_detail AS
SELECT
    p.id,
    p.book_id,
    p.group_id,
    pg.name AS group_name,
    p.name,
    p.quantity,
    p.min_budget,
    p.max_budget,
    p.actual_price,
    p.status,
    p.priority,
    p.category_id,
    c.name AS category_name,
    p.account_id,
    a.name AS account_name,
    p.transaction_id,
    p.target_date,
    p.purchased_at,
    p.note,
    (SELECT COUNT(*) FROM plan_links pl WHERE pl.plan_id = p.id) AS link_count,
    (
        SELECT pl.url
        FROM plan_links pl
        WHERE pl.plan_id = p.id
        ORDER BY pl.is_primary DESC, pl.id ASC
        LIMIT 1
    ) AS primary_link,
    p.created_at,
    p.updated_at
FROM plans p
LEFT JOIN plan_groups pg ON pg.id = p.group_id
LEFT JOIN categories c ON c.id = p.category_id
LEFT JOIN accounts a ON a.id = p.account_id;
-- +goose StatementEnd

PRAGMA foreign_keys = ON;

-- +goose Down
PRAGMA foreign_keys = OFF;

DROP VIEW IF EXISTS v_plans_detail;
DROP VIEW IF EXISTS v_plan_groups_summary;
DROP VIEW IF EXISTS v_budget_status;
DROP VIEW IF EXISTS v_monthly_summary;
DROP VIEW IF EXISTS v_account_balances;

-- Restore 00002 tables without book_id
DROP TRIGGER IF EXISTS trg_plans_updated_at;
DROP INDEX IF EXISTS idx_plans_book_status;
DROP INDEX IF EXISTS idx_plans_transaction;
DROP INDEX IF EXISTS idx_plans_category;
DROP INDEX IF EXISTS idx_plans_status_priority;
DROP INDEX IF EXISTS idx_plans_group_status;

-- +goose StatementBegin
CREATE TABLE plans_old (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id INTEGER,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    quantity INTEGER NOT NULL DEFAULT 1 CHECK (quantity > 0),
    min_budget INTEGER NOT NULL DEFAULT 0 CHECK (min_budget >= 0),
    max_budget INTEGER CHECK (max_budget IS NULL OR max_budget >= min_budget),
    actual_price INTEGER CHECK (actual_price IS NULL OR actual_price > 0),
    status TEXT NOT NULL DEFAULT 'planned' CHECK (status IN ('planned', 'bought', 'skipped')),
    priority TEXT NOT NULL DEFAULT 'medium' CHECK (priority IN ('low', 'medium', 'high')),
    category_id INTEGER,
    account_id INTEGER,
    transaction_id INTEGER,
    target_date TEXT CHECK (
        target_date IS NULL OR (
            target_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
            AND date(target_date) IS NOT NULL
        )
    ),
    purchased_at TEXT CHECK (
        purchased_at IS NULL OR (
            purchased_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
            AND date(purchased_at) IS NOT NULL
        )
    ),
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),

    FOREIGN KEY (group_id) REFERENCES plan_groups(id) ON DELETE SET NULL,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL,
    FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE SET NULL,
    FOREIGN KEY (transaction_id) REFERENCES transactions(id) ON DELETE SET NULL,

    CHECK (
        status = 'bought'
        OR (actual_price IS NULL AND purchased_at IS NULL AND transaction_id IS NULL)
    )
);
-- +goose StatementEnd
INSERT INTO plans_old (
    id, group_id, name, quantity, min_budget, max_budget, actual_price,
    status, priority, category_id, account_id, transaction_id, target_date,
    purchased_at, note, created_at, updated_at
)
SELECT
    id, group_id, name, quantity, min_budget, max_budget, actual_price,
    status, priority, category_id, account_id, transaction_id, target_date,
    purchased_at, note, created_at, updated_at
FROM plans;
DROP TABLE plans;
ALTER TABLE plans_old RENAME TO plans;
CREATE INDEX IF NOT EXISTS idx_plans_group_status
    ON plans(group_id, status);
CREATE INDEX IF NOT EXISTS idx_plans_status_priority
    ON plans(status, priority, target_date);
CREATE INDEX IF NOT EXISTS idx_plans_category
    ON plans(category_id);
CREATE INDEX IF NOT EXISTS idx_plans_transaction
    ON plans(transaction_id);

-- +goose StatementBegin
CREATE TRIGGER IF NOT EXISTS trg_plans_updated_at
AFTER UPDATE ON plans
FOR EACH ROW
WHEN NEW.updated_at = OLD.updated_at
BEGIN
    UPDATE plans
    SET updated_at = datetime('now', 'localtime')
    WHERE id = OLD.id;
END;
-- +goose StatementEnd

DROP TRIGGER IF EXISTS trg_plan_groups_updated_at;
DROP INDEX IF EXISTS idx_plan_groups_book_sort;
DROP INDEX IF EXISTS idx_plan_groups_sort;

-- +goose StatementBegin
CREATE TABLE plan_groups_old (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    description TEXT NOT NULL DEFAULT '',
    target_month TEXT CHECK (
        target_month IS NULL
        OR target_month GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'
    ),
    is_archived INTEGER NOT NULL DEFAULT 0 CHECK (is_archived IN (0, 1)),
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
-- +goose StatementEnd
INSERT INTO plan_groups_old (
    id, name, description, target_month, is_archived, sort_order, created_at, updated_at
)
SELECT
    id, name, description, target_month, is_archived, sort_order, created_at, updated_at
FROM plan_groups;
DROP TABLE plan_groups;
ALTER TABLE plan_groups_old RENAME TO plan_groups;
CREATE INDEX IF NOT EXISTS idx_plan_groups_sort
    ON plan_groups(is_archived, sort_order, name);

-- +goose StatementBegin
CREATE TRIGGER IF NOT EXISTS trg_plan_groups_updated_at
AFTER UPDATE ON plan_groups
FOR EACH ROW
WHEN NEW.updated_at = OLD.updated_at
BEGIN
    UPDATE plan_groups
    SET updated_at = datetime('now', 'localtime')
    WHERE id = OLD.id;
END;
-- +goose StatementEnd

-- Restore 00001 tables without book_id
DROP INDEX IF EXISTS idx_budgets_book_month;
-- +goose StatementBegin
CREATE TABLE budgets_old (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER NOT NULL,
    month TEXT NOT NULL CHECK (month GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
    limit_amount INTEGER NOT NULL CHECK (limit_amount > 0),
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE,
    UNIQUE(category_id, month)
);
-- +goose StatementEnd
INSERT INTO budgets_old (id, category_id, month, limit_amount)
SELECT id, category_id, month, limit_amount FROM budgets;
DROP TABLE budgets;
ALTER TABLE budgets_old RENAME TO budgets;

DROP TRIGGER IF EXISTS trg_transactions_updated_at;
DROP INDEX IF EXISTS idx_transactions_book_type_date;
DROP INDEX IF EXISTS idx_transactions_book_date;
DROP INDEX IF EXISTS idx_transactions_bill;
DROP INDEX IF EXISTS idx_transactions_category;
DROP INDEX IF EXISTS idx_transactions_type_date;
DROP INDEX IF EXISTS idx_transactions_date_desc;

-- +goose StatementBegin
CREATE TABLE transactions_old (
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
INSERT INTO transactions_old (
    id, type, amount, account_id, to_account_id, category_id, recurring_bill_id,
    note, transaction_date, created_at, updated_at
)
SELECT
    id, type, amount, account_id, to_account_id, category_id, recurring_bill_id,
    note, transaction_date, created_at, updated_at
FROM transactions;
DROP TABLE transactions;
ALTER TABLE transactions_old RENAME TO transactions;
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

DROP INDEX IF EXISTS idx_recurring_bills_book_active;
-- +goose StatementBegin
CREATE TABLE recurring_bills_old (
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
INSERT INTO recurring_bills_old (id, name, amount, category_id, default_account_id, due_day, is_active)
SELECT id, name, amount, category_id, default_account_id, due_day, is_active FROM recurring_bills;
DROP TABLE recurring_bills;
ALTER TABLE recurring_bills_old RENAME TO recurring_bills;

DROP INDEX IF EXISTS idx_categories_book_active;
-- +goose StatementBegin
CREATE TABLE categories_old (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL COLLATE NOCASE,
    type TEXT NOT NULL CHECK (type IN ('income', 'expense')),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    UNIQUE(name, type)
);
-- +goose StatementEnd
INSERT INTO categories_old (id, name, type, is_active)
SELECT id, name, type, is_active FROM categories;
DROP TABLE categories;
ALTER TABLE categories_old RENAME TO categories;

DROP INDEX IF EXISTS idx_accounts_book_active;
-- +goose StatementBegin
CREATE TABLE accounts_old (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    type TEXT NOT NULL CHECK (type IN ('cash', 'bank', 'ewallet')),
    initial_balance INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
-- +goose StatementEnd
INSERT INTO accounts_old (id, name, type, initial_balance, is_active, created_at)
SELECT id, name, type, initial_balance, is_active, created_at FROM accounts;
DROP TABLE accounts;
ALTER TABLE accounts_old RENAME TO accounts;

-- Recreate original 00001 and 00002 views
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

-- +goose StatementBegin
CREATE VIEW IF NOT EXISTS v_plan_groups_summary AS
SELECT
    pg.id AS group_id,
    pg.name AS group_name,
    pg.description,
    pg.target_month,
    pg.is_archived,
    pg.sort_order,
    COUNT(p.id) AS total_items,
    COALESCE(SUM(CASE WHEN p.status = 'planned' THEN 1 ELSE 0 END), 0) AS planned_count,
    COALESCE(SUM(CASE WHEN p.status = 'bought' THEN 1 ELSE 0 END), 0) AS bought_count,
    COALESCE(SUM(CASE WHEN p.status = 'skipped' THEN 1 ELSE 0 END), 0) AS skipped_count,
    COALESCE(
        SUM(CASE WHEN p.status = 'planned' THEN p.min_budget ELSE 0 END), 0
    ) AS planned_min_total,
    COALESCE(
        SUM(
            CASE
                WHEN p.status = 'planned' THEN COALESCE(p.max_budget, p.min_budget)
                ELSE 0
            END
        ),
        0
    ) AS planned_max_total,
    COALESCE(
        SUM(CASE WHEN p.status = 'bought' THEN COALESCE(p.actual_price, 0) ELSE 0 END), 0
    ) AS actual_spent_total
FROM plan_groups pg
LEFT JOIN plans p ON p.group_id = pg.id
GROUP BY pg.id, pg.name, pg.description, pg.target_month, pg.is_archived, pg.sort_order
ORDER BY pg.is_archived ASC, pg.sort_order ASC, pg.name ASC;
-- +goose StatementEnd

-- +goose StatementBegin
CREATE VIEW IF NOT EXISTS v_plans_detail AS
SELECT
    p.id,
    p.group_id,
    pg.name AS group_name,
    p.name,
    p.quantity,
    p.min_budget,
    p.max_budget,
    p.actual_price,
    p.status,
    p.priority,
    p.category_id,
    c.name AS category_name,
    p.account_id,
    a.name AS account_name,
    p.transaction_id,
    p.target_date,
    p.purchased_at,
    p.note,
    (SELECT COUNT(*) FROM plan_links pl WHERE pl.plan_id = p.id) AS link_count,
    (
        SELECT pl.url
        FROM plan_links pl
        WHERE pl.plan_id = p.id
        ORDER BY pl.is_primary DESC, pl.id ASC
        LIMIT 1
    ) AS primary_link,
    p.created_at,
    p.updated_at
FROM plans p
LEFT JOIN plan_groups pg ON pg.id = p.group_id
LEFT JOIN categories c ON c.id = p.category_id
LEFT JOIN accounts a ON a.id = p.account_id;
-- +goose StatementEnd

DROP TRIGGER IF EXISTS trg_books_updated_at;
DROP TRIGGER IF EXISTS trg_users_updated_at;
DROP INDEX IF EXISTS idx_books_user_archived;
DROP INDEX IF EXISTS idx_users_active;
DROP TABLE IF EXISTS books;
DROP TABLE IF EXISTS users;

PRAGMA foreign_keys = ON;
