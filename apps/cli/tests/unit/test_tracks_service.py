"""Unit tests for track analytics service and date period helpers."""

from __future__ import annotations

from datetime import date, datetime

import pytest

from ngkos_cli.exceptions import InvalidInputError
from ngkos_cli.services.resolvers import EntityResolver
from ngkos_cli.services.tracks import TrackService
from ngkos_cli.services.transactions import ServiceNgkos
from ngkos_cli.storage.sqlite.repository import SqliteRepository
from ngkos_cli.utils.dates import track_hour_window, track_period_range


@pytest.mark.parametrize(
    ("period", "ref", "expected"),
    [
        (
            "7d",
            date(2026, 11, 26),
            (date(2026, 11, 20), date(2026, 11, 26), date(2026, 11, 13), date(2026, 11, 19)),
        ),
        (
            "30d",
            date(2026, 11, 26),
            (date(2026, 10, 28), date(2026, 11, 26), date(2026, 9, 28), date(2026, 10, 27)),
        ),
        (
            "month",
            date(2026, 1, 15),
            (date(2026, 1, 1), date(2026, 1, 31), date(2025, 12, 1), date(2025, 12, 31)),
        ),
        (
            "3m",
            date(2026, 1, 20),
            (date(2025, 11, 1), date(2026, 1, 31), date(2025, 8, 1), date(2025, 10, 31)),
        ),
        (
            "year",
            date(2026, 11, 26),
            (date(2026, 1, 1), date(2026, 12, 31), date(2025, 1, 1), date(2025, 12, 31)),
        ),
        ("all", date(2026, 11, 26), (None, None, None, None)),
    ],
)
def test_track_period_range_calculates_expected_bounds(
    period: str,
    ref: date,
    expected: tuple[date | None, date | None, date | None, date | None],
) -> None:
    assert track_period_range(period, ref) == expected  # type: ignore[arg-type]


def test_expense_track_summary_and_trend_percent(service: ServiceNgkos) -> None:
    service.record_transaction(
        "expense", 100_000, "Makan Okt", "2026-10-10", category="Makan & Minum"
    )
    service.record_transaction(
        "expense", 125_000, "Makan Nov", "2026-11-05", category="Makan & Minum"
    )
    service.record_transaction(
        "expense", 25_000, "Kopi Nov", "2026-11-12", category="Jajan & Nongkrong"
    )
    service.create_track("Konsumsi", categories=["Makan & Minum", "Jajan & Nongkrong"])

    month_summary = service.list_track_summaries(period="month", reference_month="2026-11")[0]
    assert month_summary.category_mode == "expense"
    assert month_summary.headline_amount == 150_000
    assert month_summary.previous_headline_amount == 100_000
    assert month_summary.trend_percent == 50.0
    assert month_summary.transaction_count == 2
    assert [m.category_name for m in month_summary.category_metrics] == [
        "Makan & Minum",
        "Jajan & Nongkrong",
    ]
    assert month_summary.category_metrics[0].share_percent == pytest.approx(83.3, abs=0.1)

    all_summary = service.list_track_summaries(period="all", reference_month="2026-11")[0]
    assert all_summary.headline_amount == 250_000
    assert all_summary.trend_percent is None


def test_mixed_track_computes_net_income_and_expense(service: ServiceNgkos) -> None:
    service.record_transaction(
        "income", 500_000, "Freelance", "2026-11-03", category="Gaji / Freelance"
    )
    service.record_transaction(
        "expense", 200_000, "Listrik", "2026-11-10", category="Listrik & Air"
    )
    track = service.create_track("Proyek", categories=["Gaji / Freelance", "Listrik & Air"])

    detail = service.get_track_detail(track.id, period="month", reference_month="2026-11")
    assert detail.summary.category_mode == "mixed"
    assert detail.summary.total_income == 500_000
    assert detail.summary.total_expense == 200_000
    assert detail.summary.net_amount == 300_000
    assert detail.summary.headline_amount == 300_000
    assert len(detail.time_series) == 30  # November has 30 days
    assert detail.average_label == "Rata-rata/hari"


def test_empty_track_and_zero_previous_trend(service: ServiceNgkos) -> None:
    empty_track = service.create_track("Kosong")
    summary = service.get_track_detail(empty_track.id, period="month").summary
    assert summary.category_mode == "empty"
    assert summary.headline_amount == 0
    assert summary.trend_percent is None

    service.record_transaction("expense", 40_000, "Laundry Nov", "2026-11-10", category="Laundry")
    laundry_track = service.create_track("Laundry Track", categories=["Laundry"])
    laundry_summary = service.get_track_detail(
        laundry_track.id, period="month", reference_month="2026-11"
    ).summary
    assert laundry_summary.previous_headline_amount == 0
    assert laundry_summary.trend_percent is None


def test_track_detail_filters_by_category_and_search(service: ServiceNgkos) -> None:
    service.record_transaction(
        "expense", 30_000, "Nasi Padang", "2026-11-05", category="Makan & Minum"
    )
    service.record_transaction("expense", 20_000, "Bakso", "2026-11-06", category="Makan & Minum")
    service.record_transaction(
        "expense", 15_000, "Es Kopi", "2026-11-07", category="Jajan & Nongkrong"
    )
    track = service.create_track("Makan", categories=["Makan & Minum", "Jajan & Nongkrong"])
    food_cat = service.resolve_category("Makan & Minum", "expense")

    filtered_cat = service.get_track_detail(
        track.id, period="month", reference_month="2026-11", category_id=food_cat.id
    )
    assert len(filtered_cat.transactions) == 2

    filtered_search = service.get_track_detail(
        track.id, period="month", reference_month="2026-11", search="bakso"
    )
    assert [tx.note for tx in filtered_search.transactions] == ["Bakso"]


def test_track_validation_errors(service: ServiceNgkos) -> None:
    with pytest.raises(InvalidInputError):
        service.create_track("   ")
    with pytest.raises(InvalidInputError):
        service.create_track("Bad Order", sort_order="abc")


def test_deleting_track_does_not_change_balance_or_transactions(service: ServiceNgkos) -> None:
    tx = service.record_transaction(
        "expense", 75_000, "Beli galon", "2026-11-10", category="Kebutuhan Harian"
    )
    track = service.create_track("Harian", categories=["Kebutuhan Harian"])
    balance_before = service.get_total_balance()

    service.delete_track(track.id)

    assert service.get_total_balance() == balance_before
    assert service.get_transaction(tx.id).note == "Beli galon"


def test_track_hour_window_calculates_rolling_bounds() -> None:
    now = datetime(2026, 11, 26, 15, 30, 0)
    assert track_hour_window("12h", now) == (
        datetime(2026, 11, 26, 3, 30, 0),
        now,
        datetime(2026, 11, 25, 15, 30, 0),
        datetime(2026, 11, 26, 3, 30, 0),
    )
    assert track_hour_window("24h", now) == (
        datetime(2026, 11, 25, 15, 30, 0),
        now,
        datetime(2026, 11, 24, 15, 30, 0),
        datetime(2026, 11, 25, 15, 30, 0),
    )


def test_hourly_track_filters_by_created_at_and_buckets_hours(
    memory_repo: SqliteRepository,
) -> None:
    acc = memory_repo.list_accounts()[0]
    cat = memory_repo.list_categories(category_type="expense")[0]

    with memory_repo.connection() as conn:
        # 2 hours ago (inside 12h & 24h)
        conn.execute(
            "INSERT INTO transactions "
            "(type, amount, account_id, category_id, note, transaction_date, created_at) "
            "VALUES ('expense', 30000, ?, ?, 'Kopi sore', '2026-11-26', '2026-11-26 13:10:00')",
            (acc.id, cat.id),
        )
        # 14 hours ago (inside prev 12h window, inside current 24h window)
        conn.execute(
            "INSERT INTO transactions "
            "(type, amount, account_id, category_id, note, transaction_date, created_at) "
            "VALUES ('expense', 20000, ?, ?, 'Makan malam', '2026-11-26', '2026-11-26 01:00:00')",
            (acc.id, cat.id),
        )
        # 30 hours ago (inside prev 24h window only)
        conn.execute(
            "INSERT INTO transactions "
            "(type, amount, account_id, category_id, note, transaction_date, created_at) "
            "VALUES ('expense', 25000, ?, ?, 'Makan kemarin', '2026-11-25', '2026-11-25 09:00:00')",
            (acc.id, cat.id),
        )

    resolver = EntityResolver(memory_repo)
    track_svc = TrackService(
        memory_repo,
        resolver,
        today_fn=lambda: date(2026, 11, 26),
        now_fn=lambda: datetime(2026, 11, 26, 15, 0, 0),
    )
    track = track_svc.create_track("Cepat", categories=[cat.id])

    detail_12h = track_svc.get_track_detail(track.id, period="12h")
    assert detail_12h.summary.headline_amount == 30_000
    assert detail_12h.summary.previous_headline_amount == 20_000
    assert detail_12h.summary.trend_percent == 50.0
    assert len(detail_12h.time_series) == 12
    assert detail_12h.average_label == "Rata-rata/jam"

    detail_24h = track_svc.get_track_detail(track.id, period="24h")
    assert detail_24h.summary.headline_amount == 50_000
    assert detail_24h.summary.previous_headline_amount == 25_000
    assert detail_24h.summary.trend_percent == 100.0
    assert len(detail_24h.time_series) == 24


def test_rolling_7d_and_30d_periods_compute_daily_buckets(service: ServiceNgkos) -> None:
    service.record_transaction(
        "expense", 40_000, "Hari ini", "2026-11-26", category="Makan & Minum"
    )
    service.record_transaction(
        "expense", 20_000, "Minggu lalu", "2026-11-18", category="Makan & Minum"
    )
    track = service.create_track("Makan", categories=["Makan & Minum"])

    detail_7d = service.get_track_detail(track.id, period="7d")
    assert detail_7d.summary.headline_amount == 40_000
    assert detail_7d.summary.previous_headline_amount == 20_000
    assert detail_7d.summary.trend_percent == 100.0
    assert len(detail_7d.time_series) == 7
    assert detail_7d.average_label == "Rata-rata/hari"

    detail_30d = service.get_track_detail(track.id, period="30d")
    assert detail_30d.summary.headline_amount == 60_000
    assert len(detail_30d.time_series) == 30


def test_track_uses_effective_transactions_for_parent_child(service: ServiceNgkos) -> None:
    parent = service.record_transaction(
        "expense", 100_000, "Superindo", "2026-11-10", category="Kebutuhan Harian"
    )
    service.record_transaction(
        "expense", 72_000, "Beras 5kg", parent_transaction_id=parent.id, category="Makan & Minum"
    )
    service.record_transaction(
        "expense",
        15_000,
        "Sabun",
        parent_transaction_id=parent.id,
        category="Kebutuhan Harian",
    )

    makan_track = service.create_track("Track Makan", categories=["Makan & Minum"])
    harian_track = service.create_track("Track Harian", categories=["Kebutuhan Harian"])
    all_track = service.create_track(
        "Track Gabungan", categories=["Makan & Minum", "Kebutuhan Harian"]
    )

    makan_detail = service.get_track_detail(
        makan_track.id, period="month", reference_month="2026-11"
    )
    assert makan_detail.summary.headline_amount == 72_000
    assert len(makan_detail.transactions) == 1
    assert makan_detail.transactions[0].note == "Beras 5kg"

    harian_detail = service.get_track_detail(
        harian_track.id, period="month", reference_month="2026-11"
    )
    assert harian_detail.summary.headline_amount == 28_000
    assert len(harian_detail.transactions) == 2
    assert any(tx.is_remainder and tx.amount == 13_000 for tx in harian_detail.transactions)

    all_detail = service.get_track_detail(all_track.id, period="month", reference_month="2026-11")
    assert all_detail.summary.headline_amount == 100_000
