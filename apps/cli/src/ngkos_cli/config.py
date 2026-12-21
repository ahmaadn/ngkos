"""Application configuration, constants, command aliases, and regex patterns."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Final, Literal

from ngkos_cli import __version__
from ngkos_cli.domain.models import (
    AccountType,
    CategoryType,
    PlanPriority,
    PlanStatus,
    TrackPeriod,
    TransactionType,
)

APP_NAME: Final = "ngkos"
APP_VERSION: Final = __version__
APP_DESCRIPTION: Final = "Daily cashbook for boarding house students in your terminal."

# Domain type aliases
type ExportFormat = Literal["csv", "xlsx", "json"]

TRANSACTION_TYPES: Final[tuple[TransactionType, ...]] = ("income", "expense", "transfer")
CATEGORY_TYPES: Final[tuple[CategoryType, ...]] = ("income", "expense")
ACCOUNT_TYPES: Final[tuple[AccountType, ...]] = ("cash", "bank", "ewallet")
EXPORT_FORMATS: Final[tuple[ExportFormat, ...]] = ("csv", "xlsx", "json")
PLAN_STATUSES: Final[tuple[PlanStatus, ...]] = ("planned", "bought", "skipped")
PLAN_PRIORITIES: Final[tuple[PlanPriority, ...]] = ("low", "medium", "high")
TRACK_PERIODS: Final[tuple[TrackPeriod, ...]] = (
    "12h",
    "24h",
    "7d",
    "30d",
    "month",
    "3m",
    "year",
    "all",
)
TRACK_MAX_CARD_CATEGORIES: Final = 6

# Database & storage
ENV_DB_PATH: Final = "NGKOS_DB"
DEFAULT_DB_NAME: Final = "ngkos.db"
DB_SCHEMA_VERSION: Final = 4
DB_LOCAL: Final = False
ENV_BACKUP_DIR: Final = "NGKOS_BACKUP_DIR"
ENV_AUTO_BACKUP: Final = "NGKOS_AUTO_BACKUP"
DEFAULT_BACKUP_DIR_NAME: Final = "backups"
DEFAULT_AUTO_BACKUP_INTERVAL_HOURS: Final = 24
DEFAULT_AUTO_BACKUP_KEEP_COUNT: Final = 10

_IS_COMPILED: Final[bool] = "__compiled__" in globals()
_PACKAGE_DIR: Final[Path] = Path(__file__).resolve().parent


def _user_data_dir() -> Path:
    """Return the OS-appropriate user data directory for ngkos."""
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local"))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local" / "share"))
    return base / APP_NAME


def get_default_db_path() -> Path:
    """Return the default SQLite database path based on storage configuration."""
    use_local = DB_LOCAL and not _IS_COMPILED
    if use_local:
        if _IS_COMPILED:
            db_dir = Path(globals()["__compiled__"].containing_dir).resolve()
        elif (_PACKAGE_DIR.parent.parent / "pyproject.toml").is_file():
            db_dir = _PACKAGE_DIR.parent.parent
        else:
            db_dir = _user_data_dir()
    else:
        db_dir = _user_data_dir()
    return db_dir / DEFAULT_DB_NAME


# Backward-compatible alias
get_path_db = get_default_db_path

# Defaults & thresholds
DEFAULT_ACCOUNT_NAME: Final = "Tunai"
DEFAULT_PLAN_GROUP_NAME: Final = "Umum"
DEFAULT_LOG_LIMIT: Final = 50
DEFAULT_EXPORT_FORMAT: Final[ExportFormat] = "csv"
CURRENCY_PREFIX: Final = "Rp "
CHART_BAR_WIDTH: Final = 20
BUDGET_WARNING_PERCENT: Final = 80.0

# TUI configuration
DEFAULT_THEME_NAME: Final = "ngkos-minimal"
TUI_TITLE: Final = "ngkos"

# CLI primary commands & aliases
CMD_OUT: Final = "out"
CMD_IN: Final = "in"
CMD_TF: Final = "tf"
CMD_LOG: Final = "log"
CMD_DETAIL: Final = "detail"
CMD_EDIT: Final = "edit"
CMD_RM: Final = "rm"
CMD_BALANCE: Final = "saldo"
CMD_SUMMARY: Final = "rekap"
CMD_BUDGET: Final = "budget"
CMD_BILL: Final = "tagihan"
CMD_PLAN: Final = "plan"
CMD_TRACK: Final = "track"
CMD_ACCOUNT: Final = "akun"
CMD_CATEGORY: Final = "kategori"
CMD_EXPORT: Final = "export"
CMD_RESET: Final = "reset"
CMD_BACKUP: Final = "backup"
CMD_TUI: Final = "tui"
CMD_LOCATION: Final = "lokasi"

# Legacy aliases mapped to canonical CLI commands
DEFAULT_COMMAND_ALIASES: Final[dict[str, tuple[str, ...]]] = {
    CMD_IN: ("income", "masuk", "m"),
    CMD_OUT: ("expense", "keluar", "k"),
    CMD_TF: ("transfer", "pindah"),
    CMD_BALANCE: ("balance",),
    CMD_SUMMARY: ("summary", "ringkas"),
    CMD_BILL: ("bill",),
    CMD_PLAN: ("plans", "rencana", "wishlist"),
    CMD_TRACK: ("tracks", "grup"),
    CMD_ACCOUNT: ("account",),
    CMD_CATEGORY: ("category",),
    CMD_EXPORT: ("ekspor",),
    CMD_BACKUP: ("cadangan",),
    CMD_LOCATION: ("location",),
}

# Localization (Indonesia)
MONTH_NAMES: Final = (
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
)
DAY_NAMES: Final = ("Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min")

SUFFIX_AMOUNT: Final[dict[str, int]] = {
    "rb": 1_000,
    "ribu": 1_000,
    "k": 1_000,
    "jt": 1_000_000,
    "juta": 1_000_000,
}

# Input parsing patterns
PATTERN_AMOUNT: Final = re.compile(
    rf"^(?P<number>\d+(?:[.,]\d+)*)\s*(?P<suffix>{'|'.join(SUFFIX_AMOUNT.keys())})?$",
    re.IGNORECASE,
)
PATTERN_MONTH: Final = re.compile(r"^(\d{4})-(\d{1,2})$")
PATTERN_SHORT_DATE: Final = re.compile(r"^(\d{1,2})[/-](\d{1,2})$")
PATTERN_LONG_DATE: Final = re.compile(r"^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$")
