import uuid
from datetime import UTC, date, datetime
from unittest.mock import AsyncMock, MagicMock, patch

from app.telegram.handlers.stats import _month_range, _week_range
from scheduler.digest_builder.builder import _query_entries
from scheduler.dispatcher.dispatch import _has_entry_today
from shared.timezone import (
    local_date_range_bounds_utc,
    parse_user_timezone,
    parse_utc_offset_minutes,
)


class TestSharedTimezone:
    def test_parse_utc_offset_minutes(self):
        assert parse_utc_offset_minutes("UTC") == 0
        assert parse_utc_offset_minutes("") == 0
        assert parse_utc_offset_minutes("UTC+8") == 480
        assert parse_utc_offset_minutes("UTC-5") == -300
        assert parse_utc_offset_minutes("UTC+5:30") == 330
        assert parse_utc_offset_minutes("UTC-3:30") == -210

    def test_local_date_range_bounds_utc_positive_offset(self):
        start_utc, end_utc = local_date_range_bounds_utc(
            date(2025, 7, 21),
            date(2025, 7, 27),
            "UTC+8",
        )
        assert start_utc == datetime(2025, 7, 20, 16, 0, 0, tzinfo=UTC)
        assert end_utc == datetime(2025, 7, 27, 16, 0, 0, tzinfo=UTC)

    def test_local_date_range_bounds_utc_negative_offset(self):
        start_utc, end_utc = local_date_range_bounds_utc(
            date(2025, 7, 21),
            date(2025, 7, 21),
            "UTC-5",
        )
        assert start_utc == datetime(2025, 7, 21, 5, 0, 0, tzinfo=UTC)
        assert end_utc == datetime(2025, 7, 22, 5, 0, 0, tzinfo=UTC)

    def test_parse_user_timezone_returns_utc_offset_tz(self):
        tz = parse_user_timezone("UTC+8")
        assert datetime(2025, 7, 21, 0, 0, tzinfo=tz).astimezone(UTC) == datetime(
            2025, 7, 20, 16, 0, tzinfo=UTC
        )


class TestDispatchHasEntryToday:
    async def test_queries_utc_bounds_for_positive_offset(self):
        # 2025-07-22 20:00 UTC is 2025-07-23 04:00 in UTC+8
        fake_utc_now = datetime(2025, 7, 22, 20, 0, 0, tzinfo=UTC)
        mock_result = MagicMock()
        mock_result.scalar.return_value = 1
        mock_session = AsyncMock()
        mock_session.execute.return_value = mock_result

        with patch("scheduler.dispatcher.dispatch.datetime") as mock_dt:
            mock_dt.now.return_value = fake_utc_now
            mock_dt.UTC = UTC
            has_entry = await _has_entry_today(mock_session, uuid.uuid4(), "UTC+8")

        assert has_entry is True
        stmt = mock_session.execute.call_args.args[0]
        compiled = stmt.compile()
        params = list(compiled.params.values())
        assert datetime(2025, 7, 22, 16, 0, 0, tzinfo=UTC) in params
        assert datetime(2025, 7, 23, 16, 0, 0, tzinfo=UTC) in params

    async def test_queries_utc_bounds_for_negative_offset(self):
        # 2025-07-22 02:00 UTC is 2025-07-21 21:00 in UTC-5
        fake_utc_now = datetime(2025, 7, 22, 2, 0, 0, tzinfo=UTC)
        mock_result = MagicMock()
        mock_result.scalar.return_value = 0
        mock_session = AsyncMock()
        mock_session.execute.return_value = mock_result

        with patch("scheduler.dispatcher.dispatch.datetime") as mock_dt:
            mock_dt.now.return_value = fake_utc_now
            mock_dt.UTC = UTC
            has_entry = await _has_entry_today(mock_session, uuid.uuid4(), "UTC-5")

        assert has_entry is False
        stmt = mock_session.execute.call_args.args[0]
        params = list(stmt.compile().params.values())
        assert datetime(2025, 7, 21, 5, 0, 0, tzinfo=UTC) in params
        assert datetime(2025, 7, 22, 5, 0, 0, tzinfo=UTC) in params


class TestBuilderQueryEntries:
    async def test_queries_local_period_converted_to_utc(self):
        mock_scalars = MagicMock()
        mock_scalars.all.return_value = []
        mock_result = MagicMock()
        mock_result.scalars.return_value = mock_scalars
        mock_session = AsyncMock()
        mock_session.execute.return_value = mock_result

        entries = await _query_entries(
            mock_session,
            uuid.uuid4(),
            date(2025, 7, 21),
            date(2025, 7, 27),
            "UTC+8",
        )

        assert entries == []
        stmt = mock_session.execute.call_args.args[0]
        params = list(stmt.compile().params.values())
        assert datetime(2025, 7, 20, 16, 0, 0, tzinfo=UTC) in params
        assert datetime(2025, 7, 27, 16, 0, 0, tzinfo=UTC) in params


class TestStatsRanges:
    def test_week_range_respects_user_timezone_across_utc_midnight(self):
        # 2025-07-20 16:30 UTC is Monday 2025-07-21 00:30 in UTC+8
        fake_utc_now = datetime(2025, 7, 20, 16, 30, 0, tzinfo=UTC)
        with patch("app.telegram.handlers.stats.datetime") as mock_dt:
            mock_dt.now.return_value = fake_utc_now
            result = _week_range("UTC+8")

        assert result == datetime(2025, 7, 20, 16, 0, 0, tzinfo=UTC)

    def test_month_range_respects_user_timezone_across_utc_midnight(self):
        # 2025-07-31 16:30 UTC is 2025-08-01 00:30 in UTC+8
        fake_utc_now = datetime(2025, 7, 31, 16, 30, 0, tzinfo=UTC)
        with patch("app.telegram.handlers.stats.datetime") as mock_dt:
            mock_dt.now.return_value = fake_utc_now
            result = _month_range("UTC+8")

        assert result == datetime(2025, 7, 31, 16, 0, 0, tzinfo=UTC)
