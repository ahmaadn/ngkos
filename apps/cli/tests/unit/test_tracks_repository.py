"""Unit tests for SQLite track storage and v2 -> v3 migration safety."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

import pytest

from ngkos_cli import config
from ngkos_cli.domain.models import NewTransaction
from ngkos_cli.exceptions import DuplicateRecordError, TrackNotFoundError
from ngkos_cli.storage.sqlite import schema
from ngkos_cli.storage.sqlite.repository import SqliteRepository


def test_track_crud_and_many_to_many_categories(memory_repo: SqliteRepository) -> None:
    expense_cats = memory_repo.list_categories(category_type="expense")
    income_cats = memory_repo.list_categories(category_type="income")
    food = expense_cats[0]
    rent = expense_cats[1]
    salary = income_cats[0]

    track_a = memory_repo.create_track(
        "Biaya Hidup",
        description="Makan & kos",
        sort_order=1,
        category_ids=[food.id, rent.id, food.id],
    )
    track_b = memory_repo.create_track(
        "Cashflow Utama",
        sort_order=0,
        category_ids=[food.id, salary.id],
    )

    assert set(track_a.category_ids) == {food.id, rent.id}
    assert set(track_b.category_ids) == {food.id, salary.id}
    assert [t.name for t in memory_repo.list_tracks()] == ["Cashflow Utama", "Biaya Hidup"]

    updated = memory_repo.update_track(
        track_a.id,
        name="Biaya Harian",
        description="Updated",
        sort_order=5,
        category_ids=[rent.id],
    )
    assert updated.name == "Biaya Harian"
    assert updated.category_ids == (rent.id,)

    # Shared category remains linked to track_b
    assert food.id in memory_repo.get_track(track_b.id).category_ids


def test_duplicate_track_name_raises_error_case_insensitive(memory_repo: SqliteRepository) -> None:
    memory_repo.create_track("Kos & Makan")
    with pytest.raises(DuplicateRecordError):
        memory_repo.create_track("kos & makan")


def test_delete_track_preserves_transactions_and_categories(memory_repo: SqliteRepository) -> None:
    acc = memory_repo.list_accounts()[0]
    cat = memory_repo.list_categories(category_type="expense")[0]
    tx = memory_repo.create_transaction(
        NewTransaction(
            type="expense",
            amount=50_000,
            account_id=acc.id,
            category_id=cat.id,
            note="Makan siang",
            transaction_date=date(2026, 11, 20),
        )
    )
    track = memory_repo.create_track("Pantau Makan", category_ids=[cat.id])

    deleted = memory_repo.delete_track(track.id)
    assert deleted.id == track.id
    with pytest.raises(TrackNotFoundError):
        memory_repo.get_track(track.id)

    assert memory_repo.get_transaction(tx.id).amount == 50_000
    assert memory_repo.get_category(cat.id).is_active is True
    assert memory_repo.list_account_balances()[0].current_balance == -50_000


def test_inactive_category_remains_linked_to_track(memory_repo: SqliteRepository) -> None:
    cat = memory_repo.list_categories(category_type="expense")[0]
    track = memory_repo.create_track("Arsip", category_ids=[cat.id])
    memory_repo.toggle_category(cat.id)

    linked = memory_repo.list_track_categories(track.id)[track.id]
    assert len(linked) == 1
    assert linked[0].id == cat.id
    assert linked[0].is_active is False


def test_reset_all_data_clears_tracks(memory_repo: SqliteRepository) -> None:
    cat = memory_repo.list_categories(category_type="expense")[0]
    memory_repo.create_track("Temp", category_ids=[cat.id])
    memory_repo.reset_all_data()
    assert memory_repo.list_tracks() == []


def test_v2_to_v3_migration_preserves_existing_data_and_creates_backup(tmp_path: Path) -> None:
    db_path = tmp_path / "prod_sim_v2.db"
    with closing(sqlite3.connect(db_path)) as conn:
        conn.executescript(str(schema.MIGRATIONS[1]))
        conn.executescript(str(schema.MIGRATIONS[2]))
        conn.executescript(schema.SEED_SQL)
        conn.execute(
            "INSERT INTO transactions "
            "(type, amount, account_id, category_id, note, transaction_date) "
            "VALUES ('income', 1000000, 1, "
            "(SELECT id FROM categories WHERE type='income' LIMIT 1), 'Gaji', '2026-11-01')"
        )
        conn.execute(
            "INSERT INTO transactions "
            "(type, amount, account_id, category_id, note, transaction_date) "
            "VALUES ('expense', 250000, 1, "
            "(SELECT id FROM categories WHERE type='expense' LIMIT 1), 'Bayar kos', '2026-11-05')"
        )
        conn.execute("PRAGMA user_version = 2;")
        conn.commit()

    repo = SqliteRepository(db_path)
    try:
        backups = list(tmp_path.glob("prod_sim_v2.v2_*.bak"))
        assert len(backups) == 1

        with repo.connection() as conn:
            assert conn.execute("PRAGMA user_version;").fetchone()[0] == config.DB_SCHEMA_VERSION
            assert conn.execute("PRAGMA integrity_check;").fetchone()[0] == "ok"
            assert conn.execute("PRAGMA foreign_key_check;").fetchall() == []
            assert conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 2
            bal = conn.execute("SELECT SUM(current_balance) FROM v_account_balances").fetchone()[0]
            assert bal == 750_000
    finally:
        repo.close()
