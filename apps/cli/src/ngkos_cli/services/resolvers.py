"""Entity resolution helpers for accounts, categories, bills, and plans."""

from __future__ import annotations

from ngkos_cli import config
from ngkos_cli.cli.parser import resolve_named_item
from ngkos_cli.config import CategoryType
from ngkos_cli.domain.models import (
    Account,
    Category,
    Plan,
    PlanFilter,
    PlanGroup,
    RecurringBill,
    Track,
)
from ngkos_cli.exceptions import InvalidInputError, PlanNotFoundError, TrackNotFoundError
from ngkos_cli.storage.base import TransactionRepository

__all__ = ("EntityResolver",)


class EntityResolver:
    """Resolves user-supplied IDs or fuzzy names to domain entities."""

    def __init__(self, repo: TransactionRepository) -> None:
        self._repo = repo

    def resolve_account(
        self,
        query: str | int | None,
        *,
        active_only: bool = True,
        allow_id: bool = True,
    ) -> Account:
        """Resolve an account by ID or fuzzy name, defaulting to `Tunai` when None."""
        all_accounts = self._repo.list_accounts(active_only=False)
        accounts = [acc for acc in all_accounts if acc.is_active] if active_only else all_accounts
        if not accounts:
            raise InvalidInputError("Belum ada akun yang aktif.")

        if query is None or not str(query).strip():
            for acc in accounts:
                if acc.name.lower() == config.DEFAULT_ACCOUNT_NAME.lower():
                    return acc
            return accounts[0]

        try:
            return resolve_named_item(
                query,
                accounts,
                get_id=lambda item: item.id,
                get_name=lambda item: item.name,
                entity_label="Akun",
                allow_id=allow_id,
            )
        except InvalidInputError:
            if active_only:
                inactive = [acc for acc in all_accounts if not acc.is_active]
                if inactive:
                    try:
                        matched = resolve_named_item(
                            query,
                            inactive,
                            get_id=lambda item: item.id,
                            get_name=lambda item: item.name,
                            entity_label="Akun",
                            allow_id=allow_id,
                        )
                    except InvalidInputError:
                        pass
                    else:
                        raise InvalidInputError(
                            f"Akun '{matched.name}' sedang nonaktif. "
                            f"Aktifkan dulu dengan 'ngkos akun toggle {matched.name}'."
                        )
            raise

    def resolve_category(
        self,
        query: str | int,
        category_type: CategoryType,
        *,
        active_only: bool = True,
        allow_id: bool = True,
    ) -> Category:
        """Resolve a category within `category_type` by ID or fuzzy name."""
        all_categories = self._repo.list_categories(category_type=category_type, active_only=False)
        categories = (
            [cat for cat in all_categories if cat.is_active] if active_only else all_categories
        )
        if not categories:
            raise InvalidInputError(f"Belum ada kategori aktif untuk tipe '{category_type}'.")

        try:
            return resolve_named_item(
                query,
                categories,
                get_id=lambda item: item.id,
                get_name=lambda item: item.name,
                entity_label=f"Kategori ({category_type})",
                allow_id=allow_id,
            )
        except InvalidInputError:
            if active_only:
                inactive = [cat for cat in all_categories if not cat.is_active]
                if inactive:
                    try:
                        matched = resolve_named_item(
                            query,
                            inactive,
                            get_id=lambda item: item.id,
                            get_name=lambda item: item.name,
                            entity_label=f"Kategori ({category_type})",
                            allow_id=allow_id,
                        )
                    except InvalidInputError:
                        pass
                    else:
                        raise InvalidInputError(f"Kategori '{matched.name}' sedang nonaktif.")
            raise

    def resolve_category_ids_for_filter(
        self,
        query: str,
        category_type: CategoryType | None = None,
    ) -> tuple[int, ...]:
        """Resolve matching category IDs across active and inactive categories for filters."""
        all_categories = self._repo.list_categories(category_type=category_type, active_only=False)
        if not all_categories:
            raise InvalidInputError("Belum ada kategori yang terdaftar.")

        key = query.strip().lower()
        if not key:
            raise InvalidInputError("Filter kategori tidak boleh kosong.")

        id_token = key[1:] if key.startswith("#") else key
        if id_token.isdigit():
            target_id = int(id_token)
            for cat in all_categories:
                if cat.id == target_id:
                    return (cat.id,)

        for matcher in (
            lambda name: name.lower() == key,
            lambda name: name.lower().startswith(key),
            lambda name: key in name.lower(),
        ):
            matches = [cat for cat in all_categories if matcher(cat.name)]
            if matches:
                unique_names = {cat.name.lower() for cat in matches}
                if len(unique_names) > 1:
                    names = ", ".join(f"{c.name} ({c.type})" for c in matches)
                    raise InvalidInputError(f"Kategori '{query}' ambigu ({names}).")
                return tuple(cat.id for cat in matches)

        available = ", ".join(sorted({c.name for c in all_categories}))
        raise InvalidInputError(f"Kategori '{query}' tidak ditemukan. Pilihan: {available}")

    def resolve_bill(self, query: str | int, *, active_only: bool = False) -> RecurringBill:
        """Resolve a recurring bill by ID or fuzzy name."""
        bills = self._repo.list_recurring_bills(active_only=active_only)
        if not bills:
            raise InvalidInputError("Belum ada tagihan rutin yang terdaftar.")
        return resolve_named_item(
            query,
            bills,
            get_id=lambda item: item.id,
            get_name=lambda item: item.name,
            entity_label="Tagihan",
            allow_id=True,
        )

    def resolve_plan_group(
        self,
        query: str | int | None,
        *,
        include_archived: bool = False,
        allow_none_fallback: bool = True,
    ) -> PlanGroup | None:
        """Resolve a plan group by ID or fuzzy name, defaulting to `Umum` when None."""
        groups = self._repo.list_plan_groups(include_archived=include_archived)
        if not groups:
            if allow_none_fallback and (query is None or not str(query).strip()):
                return None
            raise InvalidInputError("Belum ada grup plan yang tersedia.")

        if query is None or not str(query).strip():
            for grp in groups:
                if grp.name.lower() == config.DEFAULT_PLAN_GROUP_NAME.lower():
                    return grp
            return groups[0]

        return resolve_named_item(
            query,
            groups,
            get_id=lambda item: item.id,
            get_name=lambda item: item.name,
            entity_label="Grup plan",
            allow_id=True,
        )

    def resolve_plan(self, query: str | int) -> Plan:
        """Resolve a purchase plan by ID or fuzzy name."""
        if isinstance(query, int):
            try:
                return self._repo.get_plan(query)
            except PlanNotFoundError:
                pass
        else:
            raw = query.strip()
            id_token = raw[1:] if raw.startswith("#") else raw
            if id_token.isdigit():
                try:
                    return self._repo.get_plan(int(id_token))
                except PlanNotFoundError:
                    pass

        plans = self._repo.list_plans(PlanFilter(include_archived_groups=True))
        if not plans:
            raise InvalidInputError("Belum ada plan pembelian yang terdaftar.")
        return resolve_named_item(
            query,
            plans,
            get_id=lambda item: item.id,
            get_name=lambda item: item.name,
            entity_label="Plan",
            allow_id=True,
        )

    def resolve_track(self, query: str | int) -> Track:
        """Resolve a transaction track by ID or fuzzy name."""
        if isinstance(query, int):
            return self._repo.get_track(query)

        raw = query.strip()
        id_token = raw[1:] if raw.startswith("#") else raw
        if id_token.isdigit():
            try:
                return self._repo.get_track(int(id_token))
            except TrackNotFoundError:
                pass

        tracks = self._repo.list_tracks()
        if not tracks:
            raise InvalidInputError("Belum ada track transaksi yang terdaftar.")
        return resolve_named_item(
            query,
            tracks,
            get_id=lambda item: item.id,
            get_name=lambda item: item.name,
            entity_label="Track",
            allow_id=True,
        )
