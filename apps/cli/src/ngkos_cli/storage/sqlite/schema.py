"""SQLite schema definitions, ordered migrations, seed SQL, and legacy migration."""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from typing import Final

type MigrationStep = str | Callable[[sqlite3.Connection], None]

# Versioned schema migrations (v1+)
MIGRATIONS: Final[dict[int, MigrationStep]] = {
    1: """
    CREATE TABLE IF NOT EXISTS accounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE COLLATE NOCASE,
        type TEXT NOT NULL CHECK (type IN ('cash', 'bank', 'ewallet')),
        initial_balance INTEGER NOT NULL DEFAULT 0,
        is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
        created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    );

    CREATE TABLE IF NOT EXISTS categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL COLLATE NOCASE,
        type TEXT NOT NULL CHECK (type IN ('income', 'expense')),
        is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
        UNIQUE(name, type)
    );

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

    CREATE TABLE IF NOT EXISTS budgets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        category_id INTEGER NOT NULL,
        month TEXT NOT NULL CHECK (month GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
        limit_amount INTEGER NOT NULL CHECK (limit_amount > 0),
        FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE,
        UNIQUE(category_id, month)
    );

    CREATE INDEX IF NOT EXISTS idx_transactions_date_desc
        ON transactions(transaction_date DESC, id DESC);
    CREATE INDEX IF NOT EXISTS idx_transactions_type_date
        ON transactions(type, transaction_date);
    CREATE INDEX IF NOT EXISTS idx_transactions_category
        ON transactions(category_id);
    CREATE INDEX IF NOT EXISTS idx_transactions_bill
        ON transactions(recurring_bill_id, transaction_date);

    CREATE TRIGGER IF NOT EXISTS trg_transactions_updated_at
    AFTER UPDATE ON transactions
    FOR EACH ROW
    BEGIN
        UPDATE transactions
        SET updated_at = datetime('now', 'localtime')
        WHERE id = OLD.id;
    END;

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
    """,
    2: """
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

    CREATE TRIGGER IF NOT EXISTS trg_plan_groups_updated_at
    AFTER UPDATE ON plan_groups
    FOR EACH ROW
    WHEN NEW.updated_at = OLD.updated_at
    BEGIN
        UPDATE plan_groups
        SET updated_at = datetime('now', 'localtime')
        WHERE id = OLD.id;
    END;

    CREATE TRIGGER IF NOT EXISTS trg_plans_updated_at
    AFTER UPDATE ON plans
    FOR EACH ROW
    WHEN NEW.updated_at = OLD.updated_at
    BEGIN
        UPDATE plans
        SET updated_at = datetime('now', 'localtime')
        WHERE id = OLD.id;
    END;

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

    INSERT OR IGNORE INTO plan_groups (name, description, sort_order) VALUES
        ('Umum', 'Rencana pembelian umum', 0);
    """,
    3: """
    CREATE TABLE IF NOT EXISTS tracks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE COLLATE NOCASE,
        description TEXT NOT NULL DEFAULT '',
        sort_order INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
        updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    );

    CREATE TABLE IF NOT EXISTS track_categories (
        track_id INTEGER NOT NULL,
        category_id INTEGER NOT NULL,
        PRIMARY KEY (track_id, category_id),
        FOREIGN KEY (track_id) REFERENCES tracks(id) ON DELETE CASCADE,
        FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE
    );

    CREATE INDEX IF NOT EXISTS idx_tracks_sort
        ON tracks(sort_order, name);
    CREATE INDEX IF NOT EXISTS idx_track_categories_category
        ON track_categories(category_id);

    CREATE TRIGGER IF NOT EXISTS trg_tracks_updated_at
    AFTER UPDATE ON tracks
    FOR EACH ROW
    WHEN NEW.updated_at = OLD.updated_at
    BEGIN
        UPDATE tracks
        SET updated_at = datetime('now', 'localtime')
        WHERE id = OLD.id;
    END;
    """,
    4: """
    ALTER TABLE transactions
        ADD COLUMN parent_transaction_id INTEGER
        REFERENCES transactions(id) ON DELETE CASCADE;

    CREATE INDEX IF NOT EXISTS idx_transactions_parent
        ON transactions(parent_transaction_id);

    CREATE TRIGGER IF NOT EXISTS trg_transactions_validate_parent_insert
    BEFORE INSERT ON transactions
    FOR EACH ROW
    WHEN NEW.parent_transaction_id IS NOT NULL
    BEGIN
        SELECT RAISE(ABORT, 'Only expense transactions can be detail rows')
        WHERE NEW.type != 'expense';

        SELECT RAISE(ABORT, 'Detail transactions cannot reference recurring bills')
        WHERE NEW.recurring_bill_id IS NOT NULL;

        SELECT RAISE(ABORT, 'Parent transaction must be a top-level expense')
        WHERE NOT EXISTS (
            SELECT 1 FROM transactions p
            WHERE p.id = NEW.parent_transaction_id
              AND p.parent_transaction_id IS NULL
              AND p.type = 'expense'
        );
    END;

    CREATE TRIGGER IF NOT EXISTS trg_transactions_validate_parent_update
    BEFORE UPDATE OF parent_transaction_id, type, recurring_bill_id ON transactions
    FOR EACH ROW
    BEGIN
        SELECT RAISE(ABORT, 'Transaction cannot be its own parent')
        WHERE NEW.parent_transaction_id = NEW.id;

        SELECT RAISE(ABORT, 'Detail transactions must be expense without recurring bill')
        WHERE NEW.parent_transaction_id IS NOT NULL
          AND (NEW.type != 'expense' OR NEW.recurring_bill_id IS NOT NULL);

        SELECT RAISE(ABORT, 'Parent transaction must be a top-level expense')
        WHERE NEW.parent_transaction_id IS NOT NULL
          AND NOT EXISTS (
              SELECT 1 FROM transactions p
              WHERE p.id = NEW.parent_transaction_id
                AND p.parent_transaction_id IS NULL
                AND p.type = 'expense'
          );

        SELECT RAISE(ABORT, 'Transaction with detail rows cannot become a child or non-expense')
        WHERE (NEW.parent_transaction_id IS NOT NULL OR NEW.type != 'expense')
          AND EXISTS (
              SELECT 1 FROM transactions c WHERE c.parent_transaction_id = NEW.id
          );
    END;

    DROP VIEW IF EXISTS v_account_balances;
    CREATE VIEW v_account_balances AS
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
        ON t.parent_transaction_id IS NULL
        AND (a.id = t.account_id OR a.id = t.to_account_id)
    WHERE a.is_active = 1
    GROUP BY a.id, a.name, a.type, a.initial_balance;

    DROP VIEW IF EXISTS v_monthly_summary;
    CREATE VIEW v_monthly_summary AS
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
    WHERE parent_transaction_id IS NULL
    GROUP BY strftime('%Y-%m', transaction_date)
    ORDER BY month DESC;

    DROP VIEW IF EXISTS v_effective_transactions;
    CREATE VIEW v_effective_transactions AS
    SELECT
        t.id,
        t.parent_transaction_id,
        t.type,
        t.amount - COALESCE(child_sum.allocated_amount, 0) AS amount,
        t.account_id,
        t.to_account_id,
        t.category_id,
        t.recurring_bill_id,
        t.note,
        t.transaction_date,
        t.created_at,
        t.updated_at,
        COALESCE(child_sum.child_count, 0) AS detail_count,
        COALESCE(child_sum.allocated_amount, 0) AS allocated_amount,
        CASE WHEN COALESCE(child_sum.child_count, 0) > 0 THEN 1 ELSE 0 END AS is_remainder
    FROM transactions t
    LEFT JOIN (
        SELECT
            parent_transaction_id,
            COUNT(*) AS child_count,
            SUM(amount) AS allocated_amount
        FROM transactions
        WHERE parent_transaction_id IS NOT NULL
        GROUP BY parent_transaction_id
    ) child_sum ON child_sum.parent_transaction_id = t.id
    WHERE t.parent_transaction_id IS NULL
      AND t.amount - COALESCE(child_sum.allocated_amount, 0) > 0
    UNION ALL
    SELECT
        c.id,
        c.parent_transaction_id,
        c.type,
        c.amount,
        c.account_id,
        c.to_account_id,
        c.category_id,
        c.recurring_bill_id,
        c.note,
        c.transaction_date,
        c.created_at,
        c.updated_at,
        0 AS detail_count,
        0 AS allocated_amount,
        0 AS is_remainder
    FROM transactions c
    WHERE c.parent_transaction_id IS NOT NULL;

    DROP VIEW IF EXISTS v_budget_status;
    CREATE VIEW v_budget_status AS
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
    LEFT JOIN v_effective_transactions t
        ON t.category_id = b.category_id
        AND t.type = 'expense'
        AND strftime('%Y-%m', t.transaction_date) = b.month
    GROUP BY b.id, b.month, c.id, c.name, b.limit_amount;
    """,
}


SEED_SQL: Final[str] = """
INSERT OR IGNORE INTO accounts (name, type, initial_balance) VALUES
    ('Tunai', 'cash', 0),
    ('Rekening Utama', 'bank', 0),
    ('E-Wallet', 'ewallet', 0);

INSERT OR IGNORE INTO categories (name, type) VALUES
    ('Bayar Kos', 'expense'),
    ('Makan & Minum', 'expense'),
    ('Listrik & Air', 'expense'),
    ('Internet & Pulsa', 'expense'),
    ('Laundry', 'expense'),
    ('Transportasi', 'expense'),
    ('Kebutuhan Harian', 'expense'),
    ('Jajan & Nongkrong', 'expense'),
    ('Lain-lain', 'expense'),
    ('Kiriman Orang Tua', 'income'),
    ('Gaji / Freelance', 'income'),
    ('Beasiswa', 'income'),
    ('Lain-lain', 'income');
"""

_LEGACY_CATEGORY_MAP: Final[dict[tuple[str, str], str]] = {
    ("makan", "expense"): "Makan & Minum",
    ("belanja", "expense"): "Kebutuhan Harian",
    ("bensin", "expense"): "Transportasi",
    ("kos", "expense"): "Bayar Kos",
    ("listrik & air", "expense"): "Listrik & Air",
    ("pulsa & internet", "expense"): "Internet & Pulsa",
    ("transport", "expense"): "Transportasi",
    ("laundry", "expense"): "Laundry",
    ("hiburan", "expense"): "Jajan & Nongkrong",
    ("kesehatan", "expense"): "Kebutuhan Harian",
    ("lainnya", "expense"): "Lain-lain",
    ("uang ortu", "income"): "Kiriman Orang Tua",
    ("gaji", "income"): "Gaji / Freelance",
    ("lainnya", "income"): "Lain-lain",
}


def migrate_legacy_v1(conn: sqlite3.Connection) -> int:
    """Migrate rows from the legacy `transaksi` table into the new schema.

    Assumes v1 schema tables and seed data have already been created on `conn`.
    Returns the number of migrated rows.
    """
    account_row = conn.execute("SELECT id FROM accounts WHERE name = 'Tunai' LIMIT 1").fetchone()
    if account_row is None:
        conn.execute(
            "INSERT INTO accounts (name, type, initial_balance) VALUES ('Tunai', 'cash', 0)"
        )
        account_id = int(
            conn.execute("SELECT id FROM accounts WHERE name = 'Tunai' LIMIT 1").fetchone()[0]
        )
    else:
        account_id = int(account_row[0])

    legacy_rows = conn.execute(
        "SELECT id, tanggal, jenis, kategori, jumlah, catatan, dibuat "
        "FROM transaksi ORDER BY id ASC"
    ).fetchall()

    migrated = 0
    for row in legacy_rows:
        tx_type = "income" if row["jenis"] == "masuk" else "expense"
        raw_category = (row["kategori"] or "").strip() or "Lain-lain"
        mapped_category = _LEGACY_CATEGORY_MAP.get((raw_category.lower(), tx_type), raw_category)

        cat_row = conn.execute(
            "SELECT id FROM categories WHERE name = ? AND type = ? LIMIT 1",
            (mapped_category, tx_type),
        ).fetchone()
        if cat_row is None:
            conn.execute(
                "INSERT INTO categories (name, type) VALUES (?, ?)",
                (mapped_category, tx_type),
            )
            category_id = int(
                conn.execute(
                    "SELECT id FROM categories WHERE name = ? AND type = ? LIMIT 1",
                    (mapped_category, tx_type),
                ).fetchone()[0]
            )
        else:
            category_id = int(cat_row[0])

        raw_note = (row["catatan"] or "").strip()
        note = raw_note if raw_note else mapped_category
        created_at = row["dibuat"] or ""

        conn.execute(
            "INSERT INTO transactions "
            "(type, amount, account_id, to_account_id, category_id, "
            "recurring_bill_id, note, transaction_date, created_at, updated_at) "
            "VALUES (?, ?, ?, NULL, ?, NULL, ?, ?, "
            "COALESCE(NULLIF(?, ''), datetime('now', 'localtime')), "
            "COALESCE(NULLIF(?, ''), datetime('now', 'localtime')))",
            (
                tx_type,
                int(row["jumlah"]),
                account_id,
                category_id,
                note,
                row["tanggal"],
                created_at,
                created_at,
            ),
        )
        migrated += 1

    conn.execute("DROP TABLE transaksi;")
    conn.execute("DROP INDEX IF EXISTS idx_transaksi_tanggal;")
    return migrated
