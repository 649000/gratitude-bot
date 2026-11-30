from datetime import UTC, date, datetime, timedelta, timezone


def parse_utc_offset_minutes(tz_str: str) -> int:
    """Parse a fixed-offset timezone string (e.g. 'UTC', 'UTC+8', 'UTC-5:30') into minutes."""
    if not tz_str or tz_str == "UTC":
        return 0
    offset = tz_str[3:]
    if not offset:
        return 0
    if ":" in offset:
        hours_str, minutes_str = offset.split(":")
        hours = int(hours_str)
        minutes = int(minutes_str)
        return hours * 60 + (minutes if hours >= 0 else -minutes)
    return int(offset) * 60


def parse_user_timezone(tz_str: str) -> timezone:
    """Return a fixed-offset datetime.timezone for a stored user timezone string."""
    return timezone(timedelta(minutes=parse_utc_offset_minutes(tz_str)))


def local_date_range_bounds_utc(start: date, end: date, tz_str: str) -> tuple[datetime, datetime]:
    """Convert inclusive local start/end dates into half-open [start_utc, end_utc) bounds."""
    tz = parse_user_timezone(tz_str)
    start_local = datetime(start.year, start.month, start.day, tzinfo=tz)
    end_local = datetime(end.year, end.month, end.day, tzinfo=tz) + timedelta(days=1)
    return start_local.astimezone(UTC), end_local.astimezone(UTC)
