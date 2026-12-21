"""Automatic and manual SQLite backup management service."""

from __future__ import annotations

import logging
import os
import re
import sqlite3
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

from ngkos_cli import config
from ngkos_cli.domain.models import BackupKind, BackupRecord
from ngkos_cli.exceptions import InvalidInputError, NgkosError
from ngkos_cli.storage.base import TransactionRepository

__all__ = ("BackupService", "is_auto_backup_enabled")

_LOGGER = logging.getLogger(__name__)
_DISABLED_ENV_VALUES = frozenset({"0", "false", "no", "off"})
_TIMESTAMP_FORMAT = "%Y%m%d_%H%M%S"
_BACKUP_NAME_PATTERN = re.compile(
    r"^(?P<stem>.+)\.(?P<kind>auto|manual)_(?P<timestamp>\d{8}_\d{6})(?:_\d+)?\.db$"
)
_MIGRATION_NAME_PATTERN = re.compile(r"^(?P<stem>.+)\.v\d+_(?P<timestamp>\d{8}_\d{6})\.bak$")


def is_auto_backup_enabled() -> bool:
    """Return whether automatic startup backups are enabled via environment config."""
    raw = os.getenv(config.ENV_AUTO_BACKUP)
    if raw is None:
        return True
    return raw.strip().lower() not in _DISABLED_ENV_VALUES


def _parse_timestamp(value: str, fallback_path: Path) -> datetime:
    """Parse backup filename timestamp, falling back to file modification time."""
    try:
        return datetime.strptime(value, _TIMESTAMP_FORMAT)
    except ValueError:
        return datetime.fromtimestamp(fallback_path.stat().st_mtime)


class BackupService:
    """Creates, lists, prunes, and restores SQLite database backups."""

    def __init__(
        self,
        repo: TransactionRepository,
        clock: Callable[[], datetime] = datetime.now,
    ) -> None:
        self._repo = repo
        self._clock = clock

    def resolve_backup_dir(self, backup_dir: Path | None = None) -> Path:
        """Resolve the directory used to store automatic and manual backups.

        Priority: explicit ``backup_dir`` argument -> ``NGKOS_BACKUP_DIR`` env var ->
        ``<db_dir>/backups``.

        Args:
            backup_dir: Optional directory override.

        Returns:
            Resolved directory path (not necessarily created yet).
        """
        if backup_dir is not None:
            return backup_dir.expanduser().resolve()
        if env_dir := os.getenv(config.ENV_BACKUP_DIR):
            cleaned = env_dir.strip()
            if cleaned:
                return Path(cleaned).expanduser().resolve()
        return (self._repo.db_path.parent / config.DEFAULT_BACKUP_DIR_NAME).resolve()

    def _is_memory_db(self) -> bool:
        return str(self._repo.db_path) == ":memory:"

    def _build_backup_path(self, kind: BackupKind, target_dir: Path) -> Path:
        stem = self._repo.db_path.stem or config.APP_NAME
        timestamp = self._clock().strftime(_TIMESTAMP_FORMAT)
        candidate = target_dir / f"{stem}.{kind}_{timestamp}.db"
        if not candidate.exists():
            return candidate
        counter = 1
        while True:
            numbered = target_dir / f"{stem}.{kind}_{timestamp}_{counter}.db"
            if not numbered.exists():
                return numbered
            counter += 1

    def create_backup(
        self,
        kind: BackupKind = "manual",
        *,
        backup_dir: Path | None = None,
        output_path: Path | None = None,
        keep_count: int = config.DEFAULT_AUTO_BACKUP_KEEP_COUNT,
    ) -> BackupRecord:
        """Create a consistent SQLite backup file.

        Args:
            kind: Backup classification (``"auto"`` or ``"manual"``).
            backup_dir: Optional directory override when ``output_path`` is omitted.
            output_path: Explicit destination file path for manual exports.
            keep_count: Maximum number of automatic backups to retain when ``kind == "auto"``.

        Returns:
            Metadata for the newly written backup file.

        Raises:
            InvalidInputError: If ``kind`` is ``"migration"`` or ``output_path`` is used with
                an unsupported mode.
        """
        if kind == "migration":
            raise InvalidInputError("Jenis cadangan 'migration' hanya dikelola sistem.")

        if output_path is not None:
            destination = output_path.expanduser().resolve()
        else:
            target_dir = self.resolve_backup_dir(backup_dir)
            destination = self._build_backup_path(kind, target_dir)

        written_path = self._repo.backup_to(destination)
        stat = written_path.stat()
        record = BackupRecord(
            path=written_path,
            filename=written_path.name,
            kind=kind,
            created_at=self._clock(),
            size_bytes=stat.st_size,
        )

        if kind == "auto" and output_path is None:
            self.prune_auto_backups(keep_count=keep_count, backup_dir=backup_dir)

        return record

    def list_backups(
        self,
        *,
        backup_dir: Path | None = None,
        include_migration: bool = True,
    ) -> list[BackupRecord]:
        """List backup files ordered from newest to oldest.

        Args:
            backup_dir: Optional directory override for auto and manual backups.
            include_migration: When True, also include migration ``.bak`` files beside the DB.

        Returns:
            Backup metadata records ordered newest first.
        """
        records: list[BackupRecord] = []
        target_dir = self.resolve_backup_dir(backup_dir)
        db_stem = self._repo.db_path.stem

        if target_dir.is_dir():
            for entry in target_dir.iterdir():
                if not entry.is_file():
                    continue
                match = _BACKUP_NAME_PATTERN.match(entry.name)
                if match is None or match.group("stem") != db_stem:
                    continue
                kind: BackupKind = "auto" if match.group("kind") == "auto" else "manual"
                created_at = _parse_timestamp(match.group("timestamp"), entry)
                records.append(
                    BackupRecord(
                        path=entry.resolve(),
                        filename=entry.name,
                        kind=kind,
                        created_at=created_at,
                        size_bytes=entry.stat().st_size,
                    )
                )

        if include_migration and not self._is_memory_db():
            db_dir = self._repo.db_path.parent
            if db_dir.is_dir():
                for entry in db_dir.iterdir():
                    if not entry.is_file():
                        continue
                    match = _MIGRATION_NAME_PATTERN.match(entry.name)
                    if match is None or match.group("stem") != db_stem:
                        continue
                    created_at = _parse_timestamp(match.group("timestamp"), entry)
                    records.append(
                        BackupRecord(
                            path=entry.resolve(),
                            filename=entry.name,
                            kind="migration",
                            created_at=created_at,
                            size_bytes=entry.stat().st_size,
                        )
                    )

        records.sort(key=lambda item: (item.created_at, item.filename), reverse=True)
        return records

    def prune_auto_backups(
        self,
        keep_count: int = config.DEFAULT_AUTO_BACKUP_KEEP_COUNT,
        *,
        backup_dir: Path | None = None,
    ) -> list[Path]:
        """Delete oldest automatic backups beyond ``keep_count``.

        Manual and migration backups are never removed by this method.

        Args:
            keep_count: Number of newest automatic backups to keep.
            backup_dir: Optional directory override.

        Returns:
            Paths of deleted backup files.
        """
        if keep_count < 0:
            raise InvalidInputError("Jumlah retensi cadangan tidak boleh negatif.")

        auto_backups = [
            record
            for record in self.list_backups(backup_dir=backup_dir, include_migration=False)
            if record.kind == "auto"
        ]
        deleted: list[Path] = []
        for stale in auto_backups[keep_count:]:
            stale.path.unlink(missing_ok=True)
            deleted.append(stale.path)
        return deleted

    def run_auto_backup_if_due(
        self,
        *,
        backup_dir: Path | None = None,
        interval_hours: int = config.DEFAULT_AUTO_BACKUP_INTERVAL_HOURS,
        keep_count: int = config.DEFAULT_AUTO_BACKUP_KEEP_COUNT,
    ) -> BackupRecord | None:
        """Create a throttled automatic backup when startup conditions are met.

        Skips silently when using an in-memory DB, when disabled via
        ``NGKOS_AUTO_BACKUP``, when the DB has no user data yet, or when the most
        recent automatic backup is newer than ``interval_hours``. Failures are
        logged as warnings and never block application startup.

        Args:
            backup_dir: Optional directory override.
            interval_hours: Minimum hours between automatic backups.
            keep_count: Number of newest automatic backups to retain.

        Returns:
            The newly created ``BackupRecord``, or ``None`` if skipped or failed.
        """
        if self._is_memory_db() or not is_auto_backup_enabled():
            return None

        try:
            if not self._repo.has_user_data():
                return None

            existing_auto = [
                record
                for record in self.list_backups(backup_dir=backup_dir, include_migration=False)
                if record.kind == "auto"
            ]
            if existing_auto:
                latest = existing_auto[0]
                if self._clock() - latest.created_at < timedelta(hours=interval_hours):
                    return None

            return self.create_backup(
                kind="auto",
                backup_dir=backup_dir,
                keep_count=keep_count,
            )
        except (OSError, sqlite3.Error, NgkosError) as err:
            _LOGGER.warning("Automatic backup skipped due to error: %s", err)
            return None

    def restore_backup(
        self,
        target: Path | str,
        *,
        backup_dir: Path | None = None,
    ) -> BackupRecord:
        """Validate and restore the active database from a backup file.

        Creates a safety manual backup before overwriting when the active database
        already contains user data.

        Args:
            target: Full file path or backup filename inside the backup directory.
            backup_dir: Optional directory override used when resolving bare filenames.

        Returns:
            Metadata for the backup file that was restored.

        Raises:
            InvalidInputError: If ``target`` cannot be found.
        """
        candidate = Path(target).expanduser()
        if candidate.is_file():
            resolved = candidate.resolve()
        else:
            in_backup_dir = self.resolve_backup_dir(backup_dir) / candidate.name
            if not in_backup_dir.is_file():
                raise InvalidInputError(f"File cadangan tidak ditemukan: {target}")
            resolved = in_backup_dir.resolve()

        if not self._is_memory_db() and self._repo.has_user_data():
            self.create_backup(kind="manual", backup_dir=backup_dir)

        self._repo.restore_from(resolved)

        match = _BACKUP_NAME_PATTERN.match(resolved.name)
        kind: BackupKind = (
            "auto"
            if match and match.group("kind") == "auto"
            else "migration"
            if _MIGRATION_NAME_PATTERN.match(resolved.name)
            else "manual"
        )
        stat = resolved.stat()
        return BackupRecord(
            path=resolved,
            filename=resolved.name,
            kind=kind,
            created_at=datetime.fromtimestamp(stat.st_mtime),
            size_bytes=stat.st_size,
        )
