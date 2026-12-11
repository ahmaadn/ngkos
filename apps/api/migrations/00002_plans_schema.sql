-- +goose Up
-- +goose StatementBegin
CREATE TABLE IF NOT EXISTS plan_groups (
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

-- +goose StatementBegin
CREATE TABLE IF NOT EXISTS plans (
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

-- +goose StatementBegin
CREATE TABLE IF NOT EXISTS plan_links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id INTEGER NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    url TEXT NOT NULL CHECK (length(trim(url)) > 0),
    listed_price INTEGER CHECK (listed_price IS NULL OR listed_price > 0),
    is_primary INTEGER NOT NULL DEFAULT 0 CHECK (is_primary IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),

    FOREIGN KEY (plan_id) REFERENCES plans(id) ON DELETE CASCADE
);
-- +goose StatementEnd

CREATE INDEX IF NOT EXISTS idx_plan_groups_sort
    ON plan_groups(is_archived, sort_order, name);
CREATE INDEX IF NOT EXISTS idx_plans_group_status
    ON plans(group_id, status);
CREATE INDEX IF NOT EXISTS idx_plans_status_priority
    ON plans(status, priority, target_date);
CREATE INDEX IF NOT EXISTS idx_plans_category
    ON plans(category_id);
CREATE INDEX IF NOT EXISTS idx_plans_transaction
    ON plans(transaction_id);
CREATE INDEX IF NOT EXISTS idx_plan_links_plan
    ON plan_links(plan_id, is_primary DESC, id ASC);
CREATE UNIQUE INDEX IF NOT EXISTS idx_plan_links_single_primary
    ON plan_links(plan_id) WHERE is_primary = 1;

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

INSERT OR IGNORE INTO plan_groups (name, description, sort_order) VALUES
    ('Umum', 'Rencana pembelian umum', 0);

-- +goose Down
DROP VIEW IF EXISTS v_plans_detail;
DROP VIEW IF EXISTS v_plan_groups_summary;
DROP TRIGGER IF EXISTS trg_plans_updated_at;
DROP TRIGGER IF EXISTS trg_plan_groups_updated_at;
DROP INDEX IF EXISTS idx_plan_links_single_primary;
DROP INDEX IF EXISTS idx_plan_links_plan;
DROP INDEX IF EXISTS idx_plans_transaction;
DROP INDEX IF EXISTS idx_plans_category;
DROP INDEX IF EXISTS idx_plans_status_priority;
DROP INDEX IF EXISTS idx_plans_group_status;
DROP INDEX IF EXISTS idx_plan_groups_sort;
DROP TABLE IF EXISTS plan_links;
DROP TABLE IF EXISTS plans;
DROP TABLE IF EXISTS plan_groups;
