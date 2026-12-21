"""Unit tests for BackupService and SQLite backup/restore operations."""

from __future__ import annotations

import logging
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from ngkos_cli import config
from ngkos_cli.exceptions import DatabaseError
from ngkos_cli.services.backup import BackupService
from ngkos_cli.services.transactions import ServiceNgkos
from ngkos_cli.storage.sqlite.repository import SqliteRepository


def _seed_expense(service: ServiceNgkos, note: str = "Nasi padang", amount: int = 15_000) -> None:
    service.record_transaction(
        "expense",
        amount,
        note,
        date(2026, 12, 20),
        category="Makan & Minum",
    )


def test_run_auto_backup_skips_memory_db(service: ServiceNgkos) -> None:
    _seed_expense(service)
    assert service.backups.run_auto_backup_if_due() is None


def test_run_auto_backup_skips_empty_db(db_path: Path) -> None:
    service = ServiceNgkos.new(db_path, auto_backup=False)
    try:
        assert service.backups.run_auto_backup_if_due() is None
        backup_dir = service.backups.resolve_backup_dir()
        assert not backup_dir.exists()
    finally:
        service.close()


def test_run_auto_backup_skips_when_disabled_by_env(
    db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(config.ENV_AUTO_BACKUP, "0")
    service = ServiceNgkos.new(db_path, auto_backup=False)
    try:
        _seed_expense(service)
        assert service.backups.run_auto_backup_if_due() is None
        assert not service.backups.resolve_backup_dir().exists()
    finally:
        service.close()


def test_run_auto_backup_creates_backup_and_throttles_within_24h(db_path: Path) -> None:
    now = datetime(2026, 12, 21, 10, 0, 0)
    repo = SqliteRepository(db_path)
    service = ServiceNgkos(repo)
    backups = BackupService(repo, clock=lambda: now)
    try:
        _seed_expense(service)

        first = backups.run_auto_backup_if_due(interval_hours=24)
        assert first is not None
        assert first.kind == "auto"
        assert first.path.is_file()

        now = now + timedelta(hours=23, minutes=59)
        assert backups.run_auto_backup_if_due(interval_hours=24) is None
    finally:
        service.close()


def test_run_auto_backup_runs_again_after_interval(db_path: Path) -> None:
    now = datetime(2026, 12, 21, 10, 0, 0)
    repo = SqliteRepository(db_path)
    service = ServiceNgkos(repo)
    backups = BackupService(repo, clock=lambda: now)
    try:
        _seed_expense(service)

        first = backups.run_auto_backup_if_due(interval_hours=24)
        assert first is not None

        now = now + timedelta(hours=24, minutes=1)
        second = backups.run_auto_backup_if_due(interval_hours=24)
        assert second is not None
        assert second.path != first.path
        assert len(backups.list_backups(include_migration=False)) == 2
    finally:
        service.close()


def test_prune_auto_backups_keeps_newest_and_preserves_manual_and_migration(db_path: Path) -> None:
    base_time = datetime(2026, 12, 1, 9, 0, 0)
    current = base_time
    repo = SqliteRepository(db_path)
    service = ServiceNgkos(repo)
    backups = BackupService(repo, clock=lambda: current)
    try:
        _seed_expense(service)
        manual = backups.create_backup(kind="manual")
        migration_file = db_path.with_name(f"{db_path.stem}.v3_20261201_080000.bak")
        migration_file.write_bytes(b"migration-placeholder")

        for idx in range(12):
            current = base_time + timedelta(days=idx + 1)
            backups.create_backup(kind="auto", keep_count=10)

        all_records = backups.list_backups(include_migration=True)
        auto_records = [item for item in all_records if item.kind == "auto"]
        manual_records = [item for item in all_records if item.kind == "manual"]
        migration_records = [item for item in all_records if item.kind == "migration"]

        assert len(auto_records) == 10
        assert len(manual_records) == 1
        assert manual_records[0].path == manual.path
        assert len(migration_records) == 1
        assert migration_records[0].path == migration_file
    finally:
        service.close()


def test_backup_dir_env_override(
    db_path: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    custom_dir = tmp_path / "custom_backups"
    monkeypatch.setenv(config.ENV_BACKUP_DIR, str(custom_dir))
    service = ServiceNgkos.new(db_path, auto_backup=False)
    try:
        _seed_expense(service)
        record = service.backups.create_backup(kind="manual")
        assert record.path.parent == custom_dir.resolve()
        assert record.path.is_file()
    finally:
        service.close()


def test_run_auto_backup_logs_and_continues_on_write_failure(
    db_path: Path, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    bad_dir_file = tmp_path / "not_a_dir"
    bad_dir_file.write_text("blocker", encoding="utf-8")

    service = ServiceNgkos.new(db_path, auto_backup=False)
    try:
        _seed_expense(service)
        with caplog.at_level(logging.WARNING):
            result = service.backups.run_auto_backup_if_due(backup_dir=bad_dir_file)
        assert result is None
        assert "Automatic backup skipped due to error" in caplog.text
    finally:
        service.close()


def test_restore_backup_replaces_data_and_validates_corrupt_file(
    db_path: Path, tmp_path: Path
) -> None:
    service = ServiceNgkos.new(db_path, auto_backup=False)
    try:
        _seed_expense(service, note="Sebelum cadangan", amount=10_000)
        snapshot = service.backups.create_backup(kind="manual")

        _seed_expense(service, note="Setelah cadangan", amount=25_000)
        assert len(service.list_transactions()) == 2

        service.backups.restore_backup(snapshot.path)
        txs = service.list_transactions()
        assert len(txs) == 1
        assert txs[0].note == "Sebelum cadangan"

        # A safety manual backup should have been created before restoring.
        manual_backups = [
            item
            for item in service.backups.list_backups(include_migration=False)
            if item.kind == "manual"
        ]
        assert len(manual_backups) >= 2

        corrupt_file = tmp_path / "corrupt.db"
        corrupt_file.write_text("not a sqlite database", encoding="utf-8")
        with pytest.raises(DatabaseError):
            service.backups.restore_backup(corrupt_file)
    finally:
        service.close()
