"""Dependency-free strict format checks used by repository JSON Schemas."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime, timedelta, timezone
from urllib.parse import urlsplit

from jsonschema import FormatChecker

RFC3339_DATE_TIME = re.compile(
    r"^(?P<year>[0-9]{4})-(?P<month>[0-9]{2})-(?P<day>[0-9]{2})"
    r"[Tt](?P<hour>[0-9]{2}):(?P<minute>[0-9]{2}):(?P<second>[0-9]{2})"
    r"(?P<fraction>\.[0-9]+)?(?P<zone>[Zz]|[+-][0-9]{2}:[0-9]{2})$"
)
RFC3339_DATE = re.compile(
    r"^(?P<year>[0-9]{4})-(?P<month>[0-9]{2})-(?P<day>[0-9]{2})$"
)
RFC9562_UUID = re.compile(
    r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
)
URI_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*$")
BAD_PERCENT = re.compile(r"%(?![0-9A-Fa-f]{2})")


def parse_rfc3339_date_time(value: str) -> datetime | None:
    """Parse a valid RFC 3339 date-time into an aware UTC datetime."""
    match = RFC3339_DATE_TIME.fullmatch(value)
    if match is None:
        return None
    parts = {
        name: int(match[name])
        for name in ("year", "month", "day", "hour", "minute", "second")
    }
    # Leap-second acceptance needs an externally maintained insertion table.
    # Reject second 60 so validation remains deterministic and fails closed.
    if parts["second"] > 59:
        return None
    zone_text = match["zone"]
    if zone_text in {"Z", "z"}:
        tz = UTC
    else:
        hours = int(zone_text[1:3])
        minutes = int(zone_text[4:6])
        if hours > 23 or minutes > 59:
            return None
        delta = timedelta(hours=hours, minutes=minutes)
        tz = timezone(delta if zone_text[0] == "+" else -delta)
    fraction = match["fraction"]
    microsecond = int((fraction[1:7]).ljust(6, "0")) if fraction else 0
    try:
        parsed = datetime(
            parts["year"],
            parts["month"],
            parts["day"],
            parts["hour"],
            parts["minute"],
            parts["second"],
            microsecond,
            tzinfo=tz,
        )
    except ValueError:
        return None
    return parsed.astimezone(UTC)


def is_rfc3339_date_time(value: object) -> bool:
    """Return whether a string is a semantically valid RFC 3339 date-time."""
    if not isinstance(value, str):
        return True
    return parse_rfc3339_date_time(value) is not None


def is_rfc3339_date(value: object) -> bool:
    """Return whether a string is a strict YYYY-MM-DD RFC 3339 full-date."""
    if not isinstance(value, str):
        return True
    match = RFC3339_DATE.fullmatch(value)
    if match is None:
        return False
    try:
        date(int(match["year"]), int(match["month"]), int(match["day"]))
    except ValueError:
        return False
    return True


def is_rfc9562_uuid(value: object) -> bool:
    """Return whether a string is a canonical 36-character hyphenated UUID."""
    if not isinstance(value, str):
        return True
    return RFC9562_UUID.fullmatch(value) is not None


def is_rfc3986_uri(value: object) -> bool:
    """Return whether a string is a bounded, non-whitespace RFC 3986 URI."""
    if not isinstance(value, str):
        return True
    if not value or any(ch.isspace() or ord(ch) < 0x20 or ord(ch) == 0x7F for ch in value):
        return False
    if BAD_PERCENT.search(value):
        return False
    try:
        parts = urlsplit(value)
    except ValueError:
        return False
    if not parts.scheme or URI_SCHEME.fullmatch(parts.scheme) is None:
        return False
    return bool(parts.netloc or parts.path)


def strict_format_checker() -> FormatChecker:
    """Return a checker that enforces RFC 3339, UUID, and URI formats offline."""
    checker = FormatChecker()
    checker.checks("date-time")(is_rfc3339_date_time)
    checker.checks("date")(is_rfc3339_date)
    checker.checks("uuid")(is_rfc9562_uuid)
    checker.checks("uri")(is_rfc3986_uri)
    return checker
