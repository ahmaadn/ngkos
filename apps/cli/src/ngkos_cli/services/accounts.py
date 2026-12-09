"""Account and category management service."""

from __future__ import annotations

from ngkos_cli import config
from ngkos_cli.cli.parser import parse_amount, resolve_named_item
from ngkos_cli.config import AccountType, CategoryType
from ngkos_cli.domain.models import Account, AccountBalance, Category
from ngkos_cli.exceptions import InvalidInputError
from ngkos_cli.services.resolvers import EntityResolver
from ngkos_cli.storage.base import TransactionRepository

__all__ = ("AccountService",)


class AccountService:
    """Handles financial accounts, categories, and current balance queries."""

    def __init__(self, repo: TransactionRepository, resolver: EntityResolver) -> None:
        self._repo = repo
        self._resolver = resolver

    def get_account_balances(self, *, include_inactive: bool = False) -> list[AccountBalance]:
        """Return account balances (active accounts by default)."""
        return self._repo.list_account_balances(active_only=not include_inactive)

    def get_total_balance(self) -> int:
        """Sum current balances across all active accounts."""
        return sum(
            acc.current_balance for acc in self._repo.list_account_balances(active_only=True)
        )

    def add_account(
        self,
        name: str,
        account_type: AccountType,
        initial_balance: int | str = 0,
    ) -> Account:
        """Create a new account."""
        cleaned_name = name.strip()
        if not cleaned_name:
            raise InvalidInputError("Nama akun tidak boleh kosong.")
        if account_type not in config.ACCOUNT_TYPES:
            raise InvalidInputError(
                f"Tipe akun '{account_type}' tidak valid. "
                f"Pilihan: {', '.join(config.ACCOUNT_TYPES)}"
            )
        parsed_balance = parse_amount(initial_balance, allow_zero=True, allow_negative=True)
        return self._repo.create_account(cleaned_name, account_type, parsed_balance)

    def list_accounts(self, *, include_inactive: bool = False) -> list[AccountBalance]:
        """List accounts with current balances."""
        return self._repo.list_account_balances(active_only=not include_inactive)

    def toggle_account(self, identifier: str | int) -> Account:
        """Toggle active status of an account."""
        acc = self._resolver.resolve_account(identifier, active_only=False)
        return self._repo.toggle_account(acc.id)

    def add_category(self, name: str, category_type: CategoryType) -> Category:
        """Create a new income or expense category."""
        cleaned_name = name.strip()
        if not cleaned_name:
            raise InvalidInputError("Nama kategori tidak boleh kosong.")
        if category_type not in config.CATEGORY_TYPES:
            raise InvalidInputError(
                f"Tipe kategori '{category_type}' tidak valid. "
                f"Pilihan: {', '.join(config.CATEGORY_TYPES)}"
            )
        return self._repo.create_category(cleaned_name, category_type)

    def list_categories(
        self,
        category_type: CategoryType | None = None,
        *,
        include_inactive: bool = False,
    ) -> list[Category]:
        """List categories optionally filtered by type and active flag."""
        if category_type is not None and category_type not in config.CATEGORY_TYPES:
            raise InvalidInputError(
                f"Tipe kategori '{category_type}' tidak valid. "
                f"Pilihan: {', '.join(config.CATEGORY_TYPES)}"
            )
        return self._repo.list_categories(
            category_type=category_type, active_only=not include_inactive
        )

    def toggle_category(
        self,
        identifier: str | int,
        category_type: CategoryType | None = None,
    ) -> Category:
        """Toggle active status of a category."""
        categories = self._repo.list_categories(category_type=category_type, active_only=False)
        if not categories:
            raise InvalidInputError("Belum ada kategori yang terdaftar.")
        cat = resolve_named_item(
            identifier,
            categories,
            get_id=lambda item: item.id,
            get_name=lambda item: item.name,
            entity_label="Kategori",
            allow_id=True,
        )
        return self._repo.toggle_category(cat.id)
