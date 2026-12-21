"""Unit tests for repository initialization, backups, and automatic migrations."""

from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import pytest

from ngkos_cli import config
from ngkos_cli.exceptions import DatabaseVersionError
from ngkos_cli.storage.sqlite import schema
from ngkos_cli.storage.sqlite.connection import resolve_db_path
from ngkos_cli.storage.sqlite.repository import SqliteRepository


def test_fresh_memory_db_initializes_and_seeds(memory_repo: SqliteRepository) -> None:
    accounts = memory_repo.list_accounts(active_only=False)
    categories = memory_repo.list_categories(active_only=False)
    assert [a.name for a in accounts] == ["Tunai", "Rekening Utama", "E-Wallet"]
    assert len(categories) >= 13
    with memory_repo.connection() as conn:
        version = conn.execute("PRAGMA user_version;").fetchone()[0]
        assert version == config.DB_SCHEMA_VERSION


def test_resolve_db_path_priority(tmp_path: Path) -> None:
    explicit = tmp_path / "explicit.db"
    env_db = tmp_path / "env.db"
    with patch.dict(os.environ, {config.ENV_DB_PATH: str(env_db)}):
        assert resolve_db_path(explicit) == explicit.resolve()
        assert resolve_db_path(None) == env_db.resolve()
        assert resolve_db_path(":memory:") == Path(":memory:")


def test_auto_migrates_legacy_v1_transaksi_table_with_backup(tmp_path: Path) -> None:
    db_path = tmp_path / "legacy.db"
    with closing(sqlite3.connect(db_path)) as conn:
        conn.executescript(
            """
            CREATE TABLE transaksi (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                tanggal  TEXT    NOT NULL,
                jenis    TEXT    NOT NULL CHECK (jenis IN ('masuk', 'keluar')),
                kategori TEXT    NOT NULL,
                jumlah   INTEGER NOT NULL CHECK (jumlah > 0),
                catatan  TEXT    NOT NULL DEFAULT '',
                dibuat   TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
            );
            INSERT INTO transaksi (tanggal, jenis, kategori, jumlah, catatan)
            VALUES
                ('2026-11-10', 'masuk', 'Uang Ortu', 1500000, 'Transfer bulanan'),
                ('2026-11-12', 'keluar', 'Makan', 25000, ''),
                ('2026-11-13', 'keluar', 'Hobi Unik', 40000, 'Beli senar gitar');
            PRAGMA user_version = 1;
            """
        )
        conn.commit()

    repo = SqliteRepository(db_path)
    try:
        backups = list(tmp_path.glob("legacy.v1_*.bak"))
        assert len(backups) == 1

        txs = repo.list_transactions()
        assert len(txs) == 3

        notes_by_amount = {tx.amount: tx for tx in txs}
        assert notes_by_amount[1500000].type == "income"
        assert notes_by_amount[1500000].category_name == "Kiriman Orang Tua"
        assert notes_by_amount[25000].type == "expense"
        assert notes_by_amount[25000].category_name == "Makan & Minum"
        # Empty legacy note gets fallback non-empty category label
        assert notes_by_amount[25000].note == "Makan & Minum"
        assert notes_by_amount[40000].category_name == "Hobi Unik"

        balances = {b.name: b.current_balance for b in repo.list_account_balances()}
        assert balances["Tunai"] == 1500000 - 25000 - 40000

        with repo.connection() as check_conn:
            tables = {
                row[0]
                for row in check_conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            assert "transaksi" not in tables
            assert "transactions" in tables
    finally:
        repo.close()


def test_future_schema_version_raises_error(tmp_path: Path) -> None:
    db_path = tmp_path / "newer.db"
    with closing(sqlite3.connect(db_path)) as conn:
        conn.execute(f"PRAGMA user_version = {config.DB_SCHEMA_VERSION + 5};")

    with pytest.raises(DatabaseVersionError):
        SqliteRepository(db_path)


def test_v2_plans_migration_from_v1_and_constraints(tmp_path: Path) -> None:
    db_path = tmp_path / "upgrade_v2.db"
    with closing(sqlite3.connect(db_path)) as conn:
        conn.executescript(str(schema.MIGRATIONS[1]))
        conn.executescript(schema.SEED_SQL)
        conn.execute("PRAGMA user_version = 1;")
        conn.commit()

    upgraded = SqliteRepository(db_path)
    try:
        backups = list(tmp_path.glob("upgrade_v2.v1_*.bak"))
        assert len(backups) == 1

        with upgraded.connection() as conn:
            version = conn.execute("PRAGMA user_version;").fetchone()[0]
            assert version == config.DB_SCHEMA_VERSION

            groups = conn.execute("SELECT id, name FROM plan_groups ORDER BY id").fetchall()
            assert [g["name"] for g in groups] == ["Umum"]

            conn.execute(
                "INSERT INTO plan_groups (name, description, target_month) "
                "VALUES ('Setup Kos', 'Perlengkapan kamar', '2027-01')"
            )
            group_id = conn.execute(
                "SELECT id FROM plan_groups WHERE name = 'Setup Kos'"
            ).fetchone()[0]
            cat_id = conn.execute(
                "SELECT id FROM categories WHERE type = 'expense' LIMIT 1"
            ).fetchone()[0]
            acc_id = conn.execute("SELECT id FROM accounts LIMIT 1").fetchone()[0]

            conn.execute(
                """
                INSERT INTO plans (
                    group_id, name, quantity, min_budget, max_budget,
                    priority, category_id, account_id, target_date, note
                )
                VALUES (
                    ?, 'Kursi Ergonomis', 1, 500000, 800000,
                    'high', ?, ?, '2027-01-15', 'Cari promo'
                )
                """,
                (group_id, cat_id, acc_id),
            )
            plan_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]

            conn.execute(
                "INSERT INTO plan_links (plan_id, title, url, listed_price, is_primary) "
                "VALUES (?, 'Tokopedia', 'https://tokopedia.com/item1', 650000, 1)",
                (plan_id,),
            )
            conn.execute(
                "INSERT INTO plan_links (plan_id, title, url, listed_price, is_primary) "
                "VALUES (?, 'Shopee', 'https://shopee.co.id/item1', 680000, 0)",
                (plan_id,),
            )

            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO plan_links (plan_id, title, url, is_primary) "
                    "VALUES (?, 'Blibli', 'https://blibli.com/item1', 1)",
                    (plan_id,),
                )

            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO plans (group_id, name, min_budget, max_budget) "
                    "VALUES (?, 'Invalid Budget', 500000, 300000)",
                    (group_id,),
                )

            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO plans (group_id, name, min_budget, actual_price, status) "
                    "VALUES (?, 'Invalid Status', 100000, 90000, 'planned')",
                    (group_id,),
                )

            detail = conn.execute(
                "SELECT * FROM v_plans_detail WHERE id = ?", (plan_id,)
            ).fetchone()
            assert detail["group_name"] == "Setup Kos"
            assert detail["link_count"] == 2
            assert detail["primary_link"] == "https://tokopedia.com/item1"

            summary_before = conn.execute(
                "SELECT * FROM v_plan_groups_summary WHERE group_id = ?",
                (group_id,),
            ).fetchone()
            assert summary_before["planned_count"] == 1
            assert summary_before["planned_min_total"] == 500000
            assert summary_before["planned_max_total"] == 800000

            conn.execute(
                "UPDATE plans SET status = 'bought', actual_price = 640000, "
                "purchased_at = '2027-01-10' WHERE id = ?",
                (plan_id,),
            )
            summary_after = conn.execute(
                "SELECT * FROM v_plan_groups_summary WHERE group_id = ?",
                (group_id,),
            ).fetchone()
            assert summary_after["planned_count"] == 0
            assert summary_after["bought_count"] == 1
            assert summary_after["actual_spent_total"] == 640000
    finally:
        upgraded.close()


def test_v4_parent_child_migration_from_v3_preserves_data_and_triggers(tmp_path: Path) -> None:
    db_path = tmp_path / "upgrade_v4.db"
    with closing(sqlite3.connect(db_path)) as conn:
        conn.executescript(str(schema.MIGRATIONS[1]))
        conn.executescript(schema.SEED_SQL)
        conn.executescript(str(schema.MIGRATIONS[2]))
        conn.executescript(str(schema.MIGRATIONS[3]))
        conn.execute("PRAGMA user_version = 3;")

        ewallet_id = conn.execute("SELECT id FROM accounts WHERE name = 'E-Wallet'").fetchone()[0]
        harian_id = conn.execute(
            "SELECT id FROM categories WHERE name = 'Kebutuhan Harian' AND type = 'expense'"
        ).fetchone()[0]
        makan_id = conn.execute(
            "SELECT id FROM categories WHERE name = 'Makan & Minum' AND type = 'expense'"
        ).fetchone()[0]
        gaji_id = conn.execute(
            "SELECT id FROM categories WHERE name = 'Gaji / Freelance' AND type = 'income'"
        ).fetchone()[0]

        conn.execute(
            "INSERT INTO transactions (type, amount, account_id, category_id, note, "
            "transaction_date) VALUES ('expense', 100000, ?, ?, 'Superindo', '2026-11-10')",
            (ewallet_id, harian_id),
        )
        parent_tx_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.execute(
            "INSERT INTO transactions (type, amount, account_id, category_id, note, "
            "transaction_date) VALUES ('income', 500000, ?, ?, 'Bonus', '2026-11-01')",
            (ewallet_id, gaji_id),
        )
        income_tx_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.execute(
            "INSERT INTO recurring_bills (name, amount, category_id, due_day) "
            "VALUES ('Internet', 100000, ?, 10)",
            (harian_id,),
        )
        bill_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.execute(
            "INSERT INTO plans (name, min_budget, actual_price, status, transaction_id, "
            "purchased_at) VALUES ('Belanja Bulanan', 100000, 100000, 'bought', ?, '2026-11-10')",
            (parent_tx_id,),
        )
        conn.commit()

    upgraded = SqliteRepository(db_path)
    try:
        backups = list(tmp_path.glob("upgrade_v4.v3_*.bak"))
        assert len(backups) == 1

        with upgraded.connection(foreign_keys=True) as conn:
            assert conn.execute("PRAGMA user_version;").fetchone()[0] == 4
            assert conn.execute("PRAGMA foreign_key_check;").fetchall() == []

            plan_row = conn.execute(
                "SELECT transaction_id FROM plans WHERE name = 'Belanja Bulanan'"
            ).fetchone()
            assert plan_row["transaction_id"] == parent_tx_id

            balance_row = conn.execute(
                "SELECT current_balance FROM v_account_balances WHERE id = ?",
                (ewallet_id,),
            ).fetchone()
            assert balance_row["current_balance"] == 400_000

            # Valid child insert
            conn.execute(
                "INSERT INTO transactions (type, amount, account_id, category_id, "
                "parent_transaction_id, note, transaction_date) "
                "VALUES ('expense', 72000, ?, ?, ?, 'Beras 5kg', '2026-11-10')",
                (ewallet_id, makan_id, parent_tx_id),
            )
            child_tx_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]

            # Self-parent rejected on update
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(
                    "UPDATE transactions SET parent_transaction_id = ? WHERE id = ?",
                    (child_tx_id, child_tx_id),
                )

            # Depth 2 (child of child) rejected on insert
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO transactions (type, amount, account_id, category_id, "
                    "parent_transaction_id, note, transaction_date) "
                    "VALUES ('expense', 5000, ?, ?, ?, 'Sub item', '2026-11-10')",
                    (ewallet_id, makan_id, child_tx_id),
                )

            # Non-expense child rejected
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO transactions (type, amount, account_id, category_id, "
                    "parent_transaction_id, note, transaction_date) "
                    "VALUES ('income', 5000, ?, ?, ?, 'Cashback', '2026-11-10')",
                    (ewallet_id, gaji_id, parent_tx_id),
                )

            # Income parent rejected
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO transactions (type, amount, account_id, category_id, "
                    "parent_transaction_id, note, transaction_date) "
                    "VALUES ('expense', 5000, ?, ?, ?, 'Invalid parent', '2026-11-10')",
                    (ewallet_id, makan_id, income_tx_id),
                )

            # Child referencing recurring bill rejected
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(
                    "INSERT INTO transactions (type, amount, account_id, category_id, "
                    "recurring_bill_id, parent_transaction_id, note, transaction_date) "
                    "VALUES ('expense', 10000, ?, ?, ?, ?, 'Bill child', '2026-11-10')",
                    (ewallet_id, harian_id, bill_id, parent_tx_id),
                )

            # Parent with children cannot become non-expense or child
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(
                    "UPDATE transactions SET type = 'income', category_id = ? WHERE id = ?",
                    (gaji_id, parent_tx_id),
                )
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(
                    "UPDATE transactions SET parent_transaction_id = ? WHERE id = ?",
                    (income_tx_id, parent_tx_id),
                )

            # Zero double-counting after child insert
            balance_after = conn.execute(
                "SELECT current_balance FROM v_account_balances WHERE id = ?",
                (ewallet_id,),
            ).fetchone()
            assert balance_after["current_balance"] == 400_000

            # ON DELETE CASCADE removes child when parent is deleted
            conn.execute("DELETE FROM transactions WHERE id = ?", (parent_tx_id,))
            remaining = conn.execute(
                "SELECT COUNT(*) FROM transactions WHERE id = ?", (child_tx_id,)
            ).fetchone()[0]
            assert remaining == 0
    finally:
        upgraded.close()


def test_incremental_migration_v4_to_v5(tmp_path: Path) -> None:
    db_path = tmp_path / "upgrade.db"
    initial = SqliteRepository(db_path)
    initial.close()

    patched_migrations = {
        **schema.MIGRATIONS,
        5: "ALTER TABLE accounts ADD COLUMN color TEXT NOT NULL DEFAULT '';",
    }
    with (
        patch.object(config, "DB_SCHEMA_VERSION", 5),
        patch.object(schema, "MIGRATIONS", patched_migrations),
    ):
        upgraded = SqliteRepository(db_path)
        try:
            backups = list(tmp_path.glob("upgrade.v4_*.bak"))
            assert len(backups) == 1
            with upgraded.connection() as conn:
                version = conn.execute("PRAGMA user_version;").fetchone()[0]
                cols = {
                    row["name"] for row in conn.execute("PRAGMA table_info(accounts)").fetchall()
                }
                assert version == 5
                assert "color" in cols
        finally:
            upgraded.close()
