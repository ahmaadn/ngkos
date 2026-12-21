"""Transaction track management and analytics aggregation service."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Sequence
from datetime import date, datetime, time, timedelta

from ngkos_cli import config
from ngkos_cli.cli.parser import parse_month
from ngkos_cli.domain.models import (
    Category,
    Track,
    TrackCardSummary,
    TrackCategoryMetric,
    TrackCategoryMode,
    TrackDetail,
    TrackPeriod,
    TrackTimePoint,
    Transaction,
    TransactionFilter,
)
from ngkos_cli.exceptions import InvalidInputError
from ngkos_cli.services.resolvers import EntityResolver
from ngkos_cli.storage.base import TransactionRepository
from ngkos_cli.utils.dates import (
    days_elapsed_in_month,
    end_of_month,
    shift_month,
    start_of_month,
    track_hour_window,
    track_period_range,
)

__all__ = ("TrackService",)


def _parse_created_at(raw: str) -> datetime | None:
    """Parse SQLite local timestamp (`YYYY-MM-DD HH:MM:SS`) into a `datetime`."""
    cleaned = raw.strip()
    if not cleaned:
        return None
    try:
        return datetime.fromisoformat(cleaned)
    except ValueError:
        return None


def _parse_sort_order(value: int | str) -> int:
    """Validate and parse an integer display sort order."""
    if isinstance(value, bool):
        raise InvalidInputError("Urutan tampilan harus berupa angka.")
    if isinstance(value, int):
        return value
    raw = str(value).strip()
    if not raw:
        return 0
    try:
        return int(raw)
    except ValueError as err:
        raise InvalidInputError("Urutan tampilan harus berupa angka.") from err


def _validate_period(period: TrackPeriod) -> TrackPeriod:
    """Ensure ``period`` is one of the configured track periods."""
    if period not in config.TRACK_PERIODS:
        allowed = ", ".join(config.TRACK_PERIODS)
        raise InvalidInputError(f"Periode '{period}' tidak valid. Pilihan: {allowed}.")
    return period


def _resolve_category_mode(categories: Sequence[Category]) -> TrackCategoryMode:
    """Determine whether a track contains income, expense, mixed, or no categories."""
    if not categories:
        return "empty"
    types = {cat.type for cat in categories}
    if types == {"expense"}:
        return "expense"
    if types == {"income"}:
        return "income"
    return "mixed"


def _compute_headline(mode: TrackCategoryMode, total_income: int, total_expense: int) -> int:
    """Compute the primary headline metric matching a track's category mode."""
    if mode == "income":
        return total_income
    if mode == "expense":
        return total_expense
    if mode == "mixed":
        return total_income - total_expense
    return 0


def _compute_trend_percent(
    period: TrackPeriod, headline: int, previous_headline: int | None
) -> float | None:
    """Compute percentage delta relative to the previous equivalent period."""
    if period == "all" or previous_headline is None or previous_headline == 0:
        return None
    return round(((headline - previous_headline) / abs(previous_headline)) * 100.0, 1)


def _sum_by_mode(transactions: Sequence[Transaction], mode: TrackCategoryMode) -> int:
    """Sum transactions into a headline integer based on track mode."""
    total_income = sum(tx.amount for tx in transactions if tx.type == "income")
    total_expense = sum(tx.amount for tx in transactions if tx.type == "expense")
    return _compute_headline(mode, total_income, total_expense)


def _build_category_metrics(
    categories: Sequence[Category],
    transactions: Sequence[Transaction],
) -> tuple[TrackCategoryMetric, ...]:
    """Compute per-category totals, counts, share percentages, and stable color slots."""
    totals: defaultdict[int, int] = defaultdict(int)
    counts: defaultdict[int, int] = defaultdict(int)
    for tx in transactions:
        if tx.category_id is not None:
            totals[tx.category_id] += tx.amount
            counts[tx.category_id] += 1

    ordered_for_slots = sorted(categories, key=lambda cat: (cat.type, cat.name.lower(), cat.id))
    color_slots = {cat.id: idx for idx, cat in enumerate(ordered_for_slots)}
    magnitude_sum = sum(totals.get(cat.id, 0) for cat in categories)

    metrics = [
        TrackCategoryMetric(
            category_id=cat.id,
            category_name=cat.name,
            category_type=cat.type,
            is_active=cat.is_active,
            total_amount=totals.get(cat.id, 0),
            transaction_count=counts.get(cat.id, 0),
            share_percent=(
                round((totals.get(cat.id, 0) / magnitude_sum) * 100.0, 1)
                if magnitude_sum > 0
                else 0.0
            ),
            color_slot=color_slots[cat.id],
        )
        for cat in categories
    ]
    metrics.sort(key=lambda item: (-item.total_amount, item.category_name.lower()))
    return tuple(metrics)


def _build_time_series(
    period: TrackPeriod,
    date_from: date | None,
    date_to: date | None,
    mode: TrackCategoryMode,
    transactions: Sequence[Transaction],
    today: date,
    now: datetime,
) -> tuple[tuple[TrackTimePoint, ...], int, str]:
    """Build hourly, daily, or monthly trend buckets and an appropriate average."""
    if period in ("12h", "24h"):
        hours_count = 12 if period == "12h" else 24
        end_hour = now.replace(minute=0, second=0, microsecond=0)
        start_hour = end_hour - timedelta(hours=hours_count - 1)
        hourly_income = [0] * hours_count
        hourly_expense = [0] * hours_count
        for tx in transactions:
            created = _parse_created_at(tx.created_at)
            if created is None:
                continue
            bucket_hour = created.replace(minute=0, second=0, microsecond=0)
            idx = int((bucket_hour - start_hour).total_seconds() // 3600)
            if 0 <= idx < hours_count:
                if tx.type == "income":
                    hourly_income[idx] += tx.amount
                elif tx.type == "expense":
                    hourly_expense[idx] += tx.amount

        points = tuple(
            TrackTimePoint(
                label=f"{(start_hour + timedelta(hours=i)):%H:00}",
                income_amount=hourly_income[i],
                expense_amount=hourly_expense[i],
                total_amount=_compute_headline(mode, hourly_income[i], hourly_expense[i]),
            )
            for i in range(hours_count)
        )
        headline = _compute_headline(mode, sum(hourly_income), sum(hourly_expense))
        return (points, headline // hours_count, "Rata-rata/jam")

    if period in ("7d", "30d") and date_from is not None and date_to is not None:
        days_count = (date_to - date_from).days + 1
        daily_income = [0] * days_count
        daily_expense = [0] * days_count
        for tx in transactions:
            day_idx = (tx.transaction_date - date_from).days
            if 0 <= day_idx < days_count:
                if tx.type == "income":
                    daily_income[day_idx] += tx.amount
                elif tx.type == "expense":
                    daily_expense[day_idx] += tx.amount

        points = tuple(
            TrackTimePoint(
                label=(
                    f"{(day_date := date_from + timedelta(days=i)).day:02d} "
                    f"{config.MONTH_NAMES[day_date.month - 1][:3]}"
                ),
                income_amount=daily_income[i],
                expense_amount=daily_expense[i],
                total_amount=_compute_headline(mode, daily_income[i], daily_expense[i]),
            )
            for i in range(days_count)
        )
        headline = _compute_headline(mode, sum(daily_income), sum(daily_expense))
        return (points, headline // max(1, days_count), "Rata-rata/hari")

    if period == "month" and date_from is not None and date_to is not None:
        days_count = date_to.day
        daily_income = [0] * days_count
        daily_expense = [0] * days_count
        for tx in transactions:
            day_idx = tx.transaction_date.day - 1
            if 0 <= day_idx < days_count:
                if tx.type == "income":
                    daily_income[day_idx] += tx.amount
                elif tx.type == "expense":
                    daily_expense[day_idx] += tx.amount

        points = tuple(
            TrackTimePoint(
                label=f"{day:02d}",
                income_amount=daily_income[day - 1],
                expense_amount=daily_expense[day - 1],
                total_amount=_compute_headline(mode, daily_income[day - 1], daily_expense[day - 1]),
            )
            for day in range(1, days_count + 1)
        )
        elapsed = days_elapsed_in_month(date_from, today)
        headline = _compute_headline(mode, sum(daily_income), sum(daily_expense))
        return (points, headline // elapsed, "Rata-rata/hari")

    # Monthly buckets for 3m, year, and all
    if date_from is not None and date_to is not None:
        first_month = start_of_month(date_from)
        last_month = start_of_month(date_to)
    elif transactions:
        tx_dates = [tx.transaction_date for tx in transactions]
        first_month = start_of_month(min(tx_dates))
        last_month = start_of_month(max(tx_dates))
    else:
        first_month = start_of_month(today)
        last_month = first_month

    monthly_income: defaultdict[tuple[int, int], int] = defaultdict(int)
    monthly_expense: defaultdict[tuple[int, int], int] = defaultdict(int)
    for tx in transactions:
        key = (tx.transaction_date.year, tx.transaction_date.month)
        if tx.type == "income":
            monthly_income[key] += tx.amount
        elif tx.type == "expense":
            monthly_expense[key] += tx.amount

    months: list[date] = []
    cursor = first_month
    while cursor <= last_month:
        months.append(cursor)
        cursor = shift_month(cursor, 1)

    points_list: list[TrackTimePoint] = []
    for month in months:
        key = (month.year, month.month)
        inc = monthly_income[key]
        exp = monthly_expense[key]
        short_label = f"{config.MONTH_NAMES[month.month - 1][:3]} {month.year % 100:02d}"
        points_list.append(
            TrackTimePoint(
                label=short_label,
                income_amount=inc,
                expense_amount=exp,
                total_amount=_compute_headline(mode, inc, exp),
            )
        )

    total_headline = _compute_headline(
        mode, sum(monthly_income.values()), sum(monthly_expense.values())
    )
    divisor = max(1, len(months))
    if period == "year" and date_from is not None and date_from.year == today.year:
        divisor = max(1, today.month)
    elif period == "3m" and date_to is not None and end_of_month(today) == date_to:
        divisor = max(1, len(months))
    return (tuple(points_list), total_headline // divisor, "Rata-rata/bulan")


class TrackService:
    """Manages virtual transaction tracks and computes card/detail analytics."""

    def __init__(
        self,
        repo: TransactionRepository,
        resolver: EntityResolver,
        today_fn: Callable[[], date],
        now_fn: Callable[[], datetime] | None = None,
    ) -> None:
        self._repo = repo
        self._resolver = resolver
        self._today = today_fn
        self._now_fn = now_fn

    def _current_datetime(self) -> datetime:
        """Return current local datetime, honoring injected test clocks."""
        if self._now_fn is not None:
            return self._now_fn()
        today = self._today()
        real_now = datetime.now().replace(microsecond=0)
        if today == real_now.date():
            return real_now
        return datetime.combine(today, time(23, 59, 59))

    def _resolve_category_ids(self, categories: Sequence[str | int]) -> tuple[int, ...]:
        """Resolve a sequence of category IDs or names into unique category IDs."""
        all_categories = self._repo.list_categories(active_only=False)
        by_id = {cat.id: cat for cat in all_categories}
        resolved: list[int] = []
        for item in categories:
            if isinstance(item, int) and not isinstance(item, bool):
                if item not in by_id:
                    raise InvalidInputError(f"Kategori #{item} tidak ditemukan.")
                resolved.append(item)
                continue
            raw = str(item).strip()
            if not raw:
                continue
            matched_ids = self._resolver.resolve_category_ids_for_filter(raw)
            resolved.extend(matched_ids)
        return tuple(dict.fromkeys(resolved))

    def list_tracks(self) -> list[Track]:
        """Return all configured tracks ordered by sort order and name."""
        return self._repo.list_tracks()

    def get_track(self, identifier: str | int) -> Track:
        """Resolve and return a single track by ID or fuzzy name."""
        return self._resolver.resolve_track(identifier)

    def create_track(
        self,
        name: str,
        *,
        description: str = "",
        sort_order: int | str = 0,
        categories: Sequence[str | int] = (),
    ) -> Track:
        """Validate and create a new transaction track."""
        cleaned_name = name.strip()
        if not cleaned_name:
            raise InvalidInputError("Nama track wajib diisi.")
        order = _parse_sort_order(sort_order)
        category_ids = self._resolve_category_ids(categories)
        return self._repo.create_track(
            cleaned_name,
            description=description.strip(),
            sort_order=order,
            category_ids=category_ids,
        )

    def update_track(
        self,
        identifier: str | int,
        *,
        name: str | None = None,
        description: str | None = None,
        sort_order: int | str | None = None,
        categories: Sequence[str | int] | None = None,
    ) -> Track:
        """Partially update an existing track and optionally replace its categories."""
        existing = self._resolver.resolve_track(identifier)
        new_name = existing.name if name is None else name.strip()
        if not new_name:
            raise InvalidInputError("Nama track tidak boleh kosong.")
        new_description = existing.description if description is None else description.strip()
        new_order = existing.sort_order if sort_order is None else _parse_sort_order(sort_order)
        new_category_ids = (
            existing.category_ids if categories is None else self._resolve_category_ids(categories)
        )
        return self._repo.update_track(
            existing.id,
            name=new_name,
            description=new_description,
            sort_order=new_order,
            category_ids=new_category_ids,
        )

    def delete_track(self, identifier: str | int) -> Track:
        """Delete a track without modifying any transactions or categories."""
        existing = self._resolver.resolve_track(identifier)
        return self._repo.delete_track(existing.id)

    def _compute_card_summary(
        self,
        track: Track,
        categories: Sequence[Category],
        period: TrackPeriod,
        reference_month: date,
    ) -> tuple[TrackCardSummary, list[Transaction]]:
        """Aggregate totals, trend delta, and category metrics for a single track."""
        today = self._today()
        date_from, date_to, prev_from, prev_to = track_period_range(
            period, reference_month, today=today
        )
        mode = _resolve_category_mode(categories)
        category_ids = tuple(cat.id for cat in categories)

        if not category_ids:
            empty_summary = TrackCardSummary(
                track=track,
                period=period,
                date_from=date_from,
                date_to=date_to,
                prev_date_from=prev_from,
                prev_date_to=prev_to,
                category_mode="empty",
                total_income=0,
                total_expense=0,
                net_amount=0,
                headline_amount=0,
                previous_headline_amount=None if period == "all" else 0,
                trend_percent=None,
                transaction_count=0,
                category_metrics=(),
            )
            return (empty_summary, [])

        previous_headline: int | None = None
        if period in ("12h", "24h"):
            now = self._current_datetime()
            win_start, win_end, prev_start, prev_end = track_hour_window(period, now)
            all_cat_txs = self._repo.list_effective_transactions(
                TransactionFilter(category_ids=category_ids)
            )
            current_txs: list[Transaction] = []
            previous_txs: list[Transaction] = []
            for tx in all_cat_txs:
                created = _parse_created_at(tx.created_at)
                if created is None:
                    continue
                if win_start <= created <= win_end:
                    current_txs.append(tx)
                elif prev_start <= created < prev_end:
                    previous_txs.append(tx)
            previous_headline = _sum_by_mode(previous_txs, mode)
        else:
            current_txs = self._repo.list_effective_transactions(
                TransactionFilter(
                    date_from=date_from,
                    date_to=date_to,
                    category_ids=category_ids,
                )
            )
            if prev_from is not None and prev_to is not None:
                previous_txs = self._repo.list_effective_transactions(
                    TransactionFilter(
                        date_from=prev_from,
                        date_to=prev_to,
                        category_ids=category_ids,
                    )
                )
                previous_headline = _sum_by_mode(previous_txs, mode)

        total_income = sum(tx.amount for tx in current_txs if tx.type == "income")
        total_expense = sum(tx.amount for tx in current_txs if tx.type == "expense")
        net_amount = total_income - total_expense
        headline = _compute_headline(mode, total_income, total_expense)

        trend_percent = _compute_trend_percent(period, headline, previous_headline)
        metrics = _build_category_metrics(categories, current_txs)

        summary = TrackCardSummary(
            track=track,
            period=period,
            date_from=date_from,
            date_to=date_to,
            prev_date_from=prev_from,
            prev_date_to=prev_to,
            category_mode=mode,
            total_income=total_income,
            total_expense=total_expense,
            net_amount=net_amount,
            headline_amount=headline,
            previous_headline_amount=previous_headline,
            trend_percent=trend_percent,
            transaction_count=len(current_txs),
            category_metrics=metrics,
        )
        return (summary, current_txs)

    def list_track_summaries(
        self,
        *,
        period: TrackPeriod = "month",
        reference_month: date | str | None = None,
    ) -> list[TrackCardSummary]:
        """Compute card summaries for all tracks in the chosen period."""
        validated_period = _validate_period(period)
        anchor = parse_month(reference_month, self._today())
        tracks = self._repo.list_tracks()
        categories_by_track = self._repo.list_track_categories()
        return [
            self._compute_card_summary(
                track, categories_by_track.get(track.id, ()), validated_period, anchor
            )[0]
            for track in tracks
        ]

    def get_track_detail(
        self,
        identifier: str | int,
        *,
        period: TrackPeriod = "month",
        reference_month: date | str | None = None,
        category_id: int | None = None,
        search: str | None = None,
    ) -> TrackDetail:
        """Return full analytics, time-series buckets, and filtered transactions for a track."""
        validated_period = _validate_period(period)
        anchor = parse_month(reference_month, self._today())
        track = self._resolver.resolve_track(identifier)
        categories = self._repo.list_track_categories(track.id).get(track.id, ())

        summary, period_txs = self._compute_card_summary(
            track, categories, validated_period, anchor
        )
        time_series, average_amount, average_label = _build_time_series(
            validated_period,
            summary.date_from,
            summary.date_to,
            summary.category_mode,
            period_txs,
            self._today(),
            self._current_datetime(),
        )

        filtered = period_txs
        if category_id is not None:
            filtered = [tx for tx in filtered if tx.category_id == category_id]
        query = search.strip().lower() if search else ""
        if query:
            filtered = [
                tx
                for tx in filtered
                if query in tx.note.lower()
                or query in (tx.category_name or "").lower()
                or query in tx.account_name.lower()
                or query in (tx.to_account_name or "").lower()
            ]

        return TrackDetail(
            summary=summary,
            time_series=time_series,
            average_amount=average_amount,
            average_label=average_label,
            transactions=tuple(filtered),
        )
