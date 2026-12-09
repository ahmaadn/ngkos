"""Shared pytest fixtures for ngkos tests."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest
from click.testing import CliRunner

from ngkos_cli.services.transactions import ServiceNgkos
from ngkos_cli.storage.sqlite.repository import SqliteRepository


@pytest.fixture
def fixed_today() -> date:
    """Return a deterministic reference date for tests."""
    return date(2026, 11, 26)


@pytest.fixture
def memory_repo() -> Iterator[SqliteRepository]:
    """Provide an initialized in-memory SQLite repository."""
    repo = SqliteRepository(":memory:")
    try:
        yield repo
    finally:
        repo.close()


@pytest.fixture
def service(memory_repo: SqliteRepository, fixed_today: date) -> Iterator[ServiceNgkos]:
    """Provide a `ServiceNgkos` backed by an in-memory SQLite repository."""
    svc = ServiceNgkos(memory_repo, time=lambda: fixed_today)
    try:
        yield svc
    finally:
        svc.close()


@pytest.fixture
def cli_runner() -> CliRunner:
    """Provide a Click `CliRunner` instance."""
    return CliRunner()


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    """Return an isolated SQLite database path inside `tmp_path`."""
    return tmp_path / "test.db"
