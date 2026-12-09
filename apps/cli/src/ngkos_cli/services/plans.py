"""Purchase plan groups, plans, and links service."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from ngkos_cli import config
from ngkos_cli.cli.parser import parse_amount, parse_date, parse_month
from ngkos_cli.config import PlanPriority, PlanStatus
from ngkos_cli.domain.models import (
    NewPlan,
    Plan,
    PlanFilter,
    PlanGroup,
    PlanGroupSummary,
    PlanLink,
)
from ngkos_cli.exceptions import InvalidInputError
from ngkos_cli.services.ledger import LedgerService
from ngkos_cli.services.resolvers import EntityResolver
from ngkos_cli.storage.base import TransactionRepository
from ngkos_cli.utils.dates import format_month_key

__all__ = ("PlanService",)


def _parse_plan_quantity(raw_qty: int | str | None) -> int:
    if raw_qty is None or str(raw_qty).strip() == "":
        return 1
    try:
        qty = int(raw_qty)
    except (TypeError, ValueError) as err:
        raise InvalidInputError("Jumlah barang (qty) harus angka >= 1.") from err
    if qty < 1:
        raise InvalidInputError("Jumlah barang (qty) minimal 1.")
    return qty


def _parse_budget_range(
    min_budget: int | str | None,
    max_budget: int | str | None,
) -> tuple[int, int | None]:
    parsed_min = (
        0
        if min_budget is None or str(min_budget).strip() == ""
        else parse_amount(min_budget, allow_zero=True)
    )
    parsed_max = (
        None
        if max_budget is None or str(max_budget).strip() == ""
        else parse_amount(max_budget, allow_zero=True)
    )
    if parsed_max is not None and parsed_max < parsed_min:
        raise InvalidInputError("Max budget tidak boleh lebih kecil dari min budget.")
    return parsed_min, parsed_max


def _reset_plan_payload(existing: Plan, *, status: PlanStatus, note: str | None = None) -> NewPlan:
    return NewPlan(
        group_id=existing.group_id,
        name=existing.name,
        quantity=existing.quantity,
        min_budget=existing.min_budget,
        max_budget=existing.max_budget,
        priority=existing.priority,
        category_id=existing.category_id,
        account_id=existing.account_id,
        target_date=existing.target_date,
        note=existing.note if note is None else note.strip(),
        status=status,
        actual_price=None,
        purchased_at=None,
        transaction_id=None,
    )


class PlanService:
    """Handles purchase plan groups, plans, and reference links."""

    def __init__(
        self,
        repo: TransactionRepository,
        resolver: EntityResolver,
        ledger: LedgerService,
        today_fn: Callable[[], date],
    ) -> None:
        self._repo = repo
        self._resolver = resolver
        self._ledger = ledger
        self._today = today_fn

    def list_plan_groups(self, *, include_archived: bool = False) -> list[PlanGroup]:
        """List plan groups."""
        return self._repo.list_plan_groups(include_archived=include_archived)

    def list_plan_group_summaries(
        self, *, include_archived: bool = False
    ) -> list[PlanGroupSummary]:
        """List plan groups with item counts and budget summary totals."""
        return self._repo.list_plan_group_summaries(include_archived=include_archived)

    def add_plan_group(
        self,
        name: str,
        *,
        description: str = "",
        target_month: date | str | None = None,
        sort_order: int | str = 0,
    ) -> PlanGroup:
        """Create a new purchase plan group."""
        cleaned_name = name.strip()
        if not cleaned_name:
            raise InvalidInputError("Nama grup plan tidak boleh kosong.")
        parsed_month = (
            None
            if target_month is None or not str(target_month).strip()
            else format_month_key(parse_month(target_month, self._today()))
        )
        try:
            parsed_order = int(str(sort_order).strip() or "0")
        except ValueError as err:
            raise InvalidInputError("Urutan grup harus berupa angka.") from err
        return self._repo.create_plan_group(
            cleaned_name,
            description=description,
            target_month=parsed_month,
            sort_order=parsed_order,
        )

    def update_plan_group(
        self,
        identifier: str | int,
        *,
        name: str | None = None,
        description: str | None = None,
        target_month: date | str | None = None,
        clear_target_month: bool = False,
        sort_order: int | str | None = None,
    ) -> PlanGroup:
        """Update an existing purchase plan group."""
        existing = self._resolver.resolve_plan_group(
            identifier, include_archived=True, allow_none_fallback=False
        )
        assert existing is not None
        new_name = existing.name if name is None else name.strip()
        if not new_name:
            raise InvalidInputError("Nama grup plan tidak boleh kosong.")
        new_desc = existing.description if description is None else description.strip()
        if clear_target_month or (target_month is not None and not str(target_month).strip()):
            new_month = None
        elif target_month is None:
            new_month = existing.target_month
        else:
            new_month = format_month_key(parse_month(target_month, self._today()))

        if sort_order is None:
            new_order = existing.sort_order
        else:
            try:
                new_order = int(str(sort_order).strip() or "0")
            except ValueError as err:
                raise InvalidInputError("Urutan grup harus berupa angka.") from err

        return self._repo.update_plan_group(
            existing.id,
            name=new_name,
            description=new_desc,
            target_month=new_month,
            sort_order=new_order,
        )

    def toggle_plan_group_archive(self, identifier: str | int) -> PlanGroup:
        """Archive or unarchive a plan group."""
        existing = self._resolver.resolve_plan_group(
            identifier, include_archived=True, allow_none_fallback=False
        )
        assert existing is not None
        return self._repo.toggle_plan_group_archive(existing.id)

    def delete_plan_group(self, identifier: str | int) -> PlanGroup:
        """Delete a plan group."""
        existing = self._resolver.resolve_plan_group(
            identifier, include_archived=True, allow_none_fallback=False
        )
        assert existing is not None
        return self._repo.delete_plan_group(existing.id)

    def add_plan(
        self,
        name: str,
        *,
        group: str | int | None = None,
        quantity: int | str = 1,
        min_budget: int | str = 0,
        max_budget: int | str | None = None,
        priority: PlanPriority = "medium",
        category: str | int | None = None,
        account: str | int | None = None,
        target_date: date | str | None = None,
        note: str = "",
        initial_url: str | None = None,
        link_title: str = "",
        listed_price: int | str | None = None,
    ) -> Plan:
        """Create a new future purchase plan and optional initial primary link."""
        cleaned_name = name.strip()
        if not cleaned_name:
            raise InvalidInputError("Nama plan pembelian tidak boleh kosong.")
        if priority not in config.PLAN_PRIORITIES:
            raise InvalidInputError(
                f"Prioritas '{priority}' tidak valid. Pilihan: {', '.join(config.PLAN_PRIORITIES)}"
            )

        parsed_qty = _parse_plan_quantity(quantity)
        parsed_min, parsed_max = _parse_budget_range(min_budget, max_budget)

        resolved_group = self._resolver.resolve_plan_group(
            group, include_archived=False, allow_none_fallback=True
        )
        category_id = (
            None
            if category is None or not str(category).strip()
            else self._resolver.resolve_category(category, "expense", active_only=True).id
        )
        account_id = (
            None
            if account is None or not str(account).strip()
            else self._resolver.resolve_account(account, active_only=True).id
        )
        parsed_target = (
            None
            if target_date is None or not str(target_date).strip()
            else parse_date(target_date, self._today())
        )

        created = self._repo.create_plan(
            NewPlan(
                group_id=None if resolved_group is None else resolved_group.id,
                name=cleaned_name,
                quantity=parsed_qty,
                min_budget=parsed_min,
                max_budget=parsed_max,
                priority=priority,
                category_id=category_id,
                account_id=account_id,
                target_date=parsed_target,
                note=note.strip(),
            )
        )

        if initial_url is not None and initial_url.strip():
            self._add_link_for_plan_id(
                created.id,
                initial_url,
                title=link_title,
                listed_price=listed_price,
                is_primary=True,
            )
            created = self._repo.get_plan(created.id)
        return created

    def update_plan(
        self,
        identifier: str | int,
        *,
        group: str | int | None = None,
        name: str | None = None,
        quantity: int | str | None = None,
        min_budget: int | str | None = None,
        max_budget: int | str | None = None,
        clear_max_budget: bool = False,
        priority: PlanPriority | None = None,
        category: str | int | None = None,
        clear_category: bool = False,
        account: str | int | None = None,
        clear_account: bool = False,
        target_date: date | str | None = None,
        clear_target_date: bool = False,
        note: str | None = None,
    ) -> Plan:
        """Partially update an existing purchase plan."""
        existing = self._resolver.resolve_plan(identifier)

        new_name = existing.name if name is None else name.strip()
        if not new_name:
            raise InvalidInputError("Nama plan pembelian tidak boleh kosong.")

        new_priority = existing.priority if priority is None else priority
        if new_priority not in config.PLAN_PRIORITIES:
            raise InvalidInputError(
                f"Prioritas '{new_priority}' tidak valid. "
                f"Pilihan: {', '.join(config.PLAN_PRIORITIES)}"
            )

        new_qty = existing.quantity if quantity is None else _parse_plan_quantity(quantity)

        raw_min: int | str = existing.min_budget if min_budget is None else min_budget
        if clear_max_budget or (max_budget is not None and str(max_budget).strip() == ""):
            raw_max: int | str | None = None
        elif max_budget is None:
            raw_max = existing.max_budget
        else:
            raw_max = max_budget
        new_min, new_max = _parse_budget_range(raw_min, raw_max)

        if group is None:
            new_group_id = existing.group_id
        elif str(group).strip() == "":
            new_group_id = None
        else:
            resolved_grp = self._resolver.resolve_plan_group(
                group, include_archived=True, allow_none_fallback=False
            )
            assert resolved_grp is not None
            new_group_id = resolved_grp.id

        if clear_category or (category is not None and not str(category).strip()):
            new_cat_id = None
        elif category is None:
            new_cat_id = existing.category_id
        else:
            new_cat_id = self._resolver.resolve_category(category, "expense", active_only=True).id

        if clear_account or (account is not None and not str(account).strip()):
            new_acc_id = None
        elif account is None:
            new_acc_id = existing.account_id
        else:
            new_acc_id = self._resolver.resolve_account(account, active_only=True).id

        if clear_target_date or (target_date is not None and not str(target_date).strip()):
            new_target_date = None
        elif target_date is None:
            new_target_date = existing.target_date
        else:
            new_target_date = parse_date(target_date, self._today())

        new_note = existing.note if note is None else note.strip()

        return self._repo.update_plan(
            existing.id,
            NewPlan(
                group_id=new_group_id,
                name=new_name,
                quantity=new_qty,
                min_budget=new_min,
                max_budget=new_max,
                priority=new_priority,
                category_id=new_cat_id,
                account_id=new_acc_id,
                target_date=new_target_date,
                note=new_note,
                status=existing.status,
                actual_price=existing.actual_price,
                purchased_at=existing.purchased_at,
                transaction_id=existing.transaction_id,
            ),
        )

    def list_plans(
        self,
        *,
        group: str | int | None = None,
        status: PlanStatus | None = None,
        priority: PlanPriority | None = None,
        search: str | None = None,
        include_archived_groups: bool = False,
    ) -> list[Plan]:
        """List purchase plans filtered by group, status, priority, or search text."""
        if status is not None and status not in config.PLAN_STATUSES:
            raise InvalidInputError(
                f"Status '{status}' tidak valid. Pilihan: {', '.join(config.PLAN_STATUSES)}"
            )
        if priority is not None and priority not in config.PLAN_PRIORITIES:
            raise InvalidInputError(
                f"Prioritas '{priority}' tidak valid. Pilihan: {', '.join(config.PLAN_PRIORITIES)}"
            )

        group_id: int | None = None
        if group is not None and str(group).strip():
            resolved = self._resolver.resolve_plan_group(
                group, include_archived=True, allow_none_fallback=False
            )
            assert resolved is not None
            group_id = resolved.id

        return self._repo.list_plans(
            PlanFilter(
                group_id=group_id,
                status=status,
                priority=priority,
                search=search.strip() if search else None,
                include_archived_groups=include_archived_groups,
            )
        )

    def get_plan(self, identifier: str | int) -> Plan:
        """Fetch a single purchase plan by ID or fuzzy name."""
        return self._resolver.resolve_plan(identifier)

    def mark_plan_bought(
        self,
        identifier: str | int,
        *,
        actual_price: int | str | None = None,
        purchased_at: date | str = "",
        record_expense: bool = False,
        account: str | int | None = None,
        category: str | int | None = None,
        note: str | None = None,
    ) -> Plan:
        """Mark a plan as bought, recording actual price and optional expense transaction."""
        existing = self._resolver.resolve_plan(identifier)

        parsed_price: int | None
        if actual_price is not None and str(actual_price).strip():
            parsed_price = parse_amount(actual_price)
        elif record_expense:
            fallback_price = (
                existing.max_budget
                if existing.max_budget and existing.max_budget > 0
                else (existing.min_budget if existing.min_budget > 0 else None)
            )
            if fallback_price is None:
                raise InvalidInputError(
                    "Harga waktu beli wajib diisi untuk mencatat transaksi pengeluaran."
                )
            parsed_price = fallback_price
        else:
            parsed_price = existing.actual_price

        parsed_date = parse_date(purchased_at, self._today())

        new_tx_id = existing.transaction_id
        new_acc_id = existing.account_id
        new_cat_id = existing.category_id

        if record_expense:
            if existing.transaction_id is not None:
                raise InvalidInputError("Plan ini sudah tercatat sebagai transaksi pengeluaran.")
            assert parsed_price is not None
            acc_query: str | int | None = (
                account if account is not None and str(account).strip() else existing.account_id
            )
            resolved_acc = self._resolver.resolve_account(acc_query, active_only=True)

            if category is not None and str(category).strip():
                resolved_cat = self._resolver.resolve_category(
                    category, "expense", active_only=True
                )
            elif existing.category_id is not None:
                resolved_cat = self._resolver.resolve_category(
                    existing.category_id, "expense", active_only=True
                )
            else:
                expense_cats = self._repo.list_categories(category_type="expense", active_only=True)
                if not expense_cats:
                    raise InvalidInputError("Belum ada kategori pengeluaran aktif.")
                resolved_cat = next(
                    (c for c in expense_cats if c.name.lower() == "lain-lain"),
                    expense_cats[0],
                )

            tx_note = note.strip() if note is not None and note.strip() else existing.name
            tx = self._ledger.record_transaction(
                "expense",
                parsed_price,
                tx_note,
                parsed_date,
                account=resolved_acc.id,
                category=resolved_cat.id,
            )
            new_tx_id = tx.id
            new_acc_id = resolved_acc.id
            new_cat_id = resolved_cat.id
        else:
            if account is not None and str(account).strip():
                new_acc_id = self._resolver.resolve_account(account, active_only=True).id
            if category is not None and str(category).strip():
                new_cat_id = self._resolver.resolve_category(
                    category, "expense", active_only=True
                ).id

        updated_note = existing.note if note is None else note.strip()
        return self._repo.update_plan(
            existing.id,
            NewPlan(
                group_id=existing.group_id,
                name=existing.name,
                quantity=existing.quantity,
                min_budget=existing.min_budget,
                max_budget=existing.max_budget,
                priority=existing.priority,
                category_id=new_cat_id,
                account_id=new_acc_id,
                target_date=existing.target_date,
                note=updated_note,
                status="bought",
                actual_price=parsed_price,
                purchased_at=parsed_date,
                transaction_id=new_tx_id,
            ),
        )

    def mark_plan_skipped(self, identifier: str | int, *, note: str | None = None) -> Plan:
        """Mark a purchase plan as skipped / not bought."""
        existing = self._resolver.resolve_plan(identifier)
        return self._repo.update_plan(
            existing.id,
            _reset_plan_payload(existing, status="skipped", note=note),
        )

    def reopen_plan(self, identifier: str | int) -> Plan:
        """Return a bought or skipped plan back to `planned` status."""
        existing = self._resolver.resolve_plan(identifier)
        return self._repo.update_plan(
            existing.id,
            _reset_plan_payload(existing, status="planned"),
        )

    def delete_plan(self, identifier: str | int) -> Plan:
        """Delete a purchase plan."""
        existing = self._resolver.resolve_plan(identifier)
        return self._repo.delete_plan(existing.id)

    def list_plan_links(self, plan_identifier: str | int) -> list[PlanLink]:
        """List all purchase links for a plan."""
        plan = self._resolver.resolve_plan(plan_identifier)
        return self._repo.list_plan_links(plan.id)

    def _add_link_for_plan_id(
        self,
        plan_id: int,
        url: str,
        *,
        title: str = "",
        listed_price: int | str | None = None,
        is_primary: bool = False,
    ) -> PlanLink:
        cleaned_url = url.strip()
        if not cleaned_url:
            raise InvalidInputError("URL pembelian tidak boleh kosong.")
        parsed_price = (
            None
            if listed_price is None or str(listed_price).strip() == ""
            else parse_amount(listed_price)
        )
        existing_links = self._repo.list_plan_links(plan_id)
        make_primary = is_primary or not existing_links
        return self._repo.add_plan_link(
            plan_id,
            cleaned_url,
            title=title,
            listed_price=parsed_price,
            is_primary=make_primary,
        )

    def add_plan_link(
        self,
        plan_identifier: str | int,
        url: str,
        *,
        title: str = "",
        listed_price: int | str | None = None,
        is_primary: bool = False,
    ) -> PlanLink:
        """Attach a purchase link to a plan."""
        plan = self._resolver.resolve_plan(plan_identifier)
        return self._add_link_for_plan_id(
            plan.id,
            url,
            title=title,
            listed_price=listed_price,
            is_primary=is_primary,
        )

    def set_primary_plan_link(self, link_id: int) -> PlanLink:
        """Promote a purchase link to be the primary link for its plan."""
        return self._repo.set_primary_plan_link(link_id)

    def delete_plan_link(self, link_id: int) -> PlanLink:
        """Delete a purchase link by ID."""
        return self._repo.delete_plan_link(link_id)
