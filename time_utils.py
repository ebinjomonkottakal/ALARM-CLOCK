
"""
time_utils.py

Helpers for parsing user-typed time strings into concrete datetimes,
and for formatting durations/times for display.

Kept free of any UI or business-logic concerns so it can be tested
in complete isolation with fixed, explicit `now` values -- no reliance
on the real wall clock, no flakiness, no waiting for real time to pass.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

try:
    from exceptions import InvalidTimeFormatError
except ImportError:
    from .exceptions import InvalidTimeFormatError

# Time formats we accept, tried in order until one matches.
# Covering both 24-hour and common 12-hour variations (with/without a
# space before AM/PM, with/without seconds, hour-only) means the user
# doesn't need to remember one "correct" way to type a time.
_ACCEPTED_TIME_FORMATS = (
    "%H:%M:%S",
    "%H:%M",
    "%I:%M:%S %p",
    "%I:%M:%S%p",
    "%I:%M %p",
    "%I:%M%p",
    "%I %p",
    "%I%p",
)


@dataclass(frozen=True)
class ParsedTime:
    """Result of successfully parsing a time string."""

    trigger_at: datetime
    rolled_over_to_tomorrow: bool


def parse_time_string(time_str: str, now: Optional[datetime] = None) -> ParsedTime:
    """
    Parse a user-supplied time string (e.g. "14:30", "2:30 PM", "2:30pm")
    into a concrete datetime relative to `now`.

    If the resulting time-of-day has already passed (or is exactly equal
    to) `now`, the date is rolled forward to tomorrow, and
    `rolled_over_to_tomorrow` is set to True so the caller can clearly
    inform the user instead of silently doing something surprising.

    Args:
        time_str: The raw text the user typed, e.g. "14:30".
        now: The reference "current" moment. Defaults to datetime.now(),
             but tests should always pass an explicit value for
             determinism.

    Raises:
        InvalidTimeFormatError: if `time_str` doesn't match any
            supported format.
    """
    now = now or datetime.now()
    cleaned = time_str.strip()
    if not cleaned:
        raise InvalidTimeFormatError("Time cannot be empty.")

    parsed_time_of_day = None
    for fmt in _ACCEPTED_TIME_FORMATS:
        try:
            parsed_time_of_day = datetime.strptime(cleaned, fmt).time()
            break
        except ValueError:
            continue  # try the next format

    if parsed_time_of_day is None:
        raise InvalidTimeFormatError(
            f"Could not understand the time '{time_str}'. "
            "Try formats like '14:30', '07:05:00', or '2:30 PM'."
        )

    candidate = datetime.combine(now.date(), parsed_time_of_day)

    rolled_over = False
    if candidate <= now:
        # Either genuinely in the past, or exactly "now" -- in both
        # cases scheduling it for today again would be meaningless or
        # would fire immediately, which is almost never what the user
        # intends. Rolling to tomorrow is the safe, unsurprising choice.
        candidate += timedelta(days=1)
        rolled_over = True

    return ParsedTime(trigger_at=candidate, rolled_over_to_tomorrow=rolled_over)


def format_countdown(remaining: timedelta) -> str:
    """
    Format a timedelta as a zero-padded HH:MM:SS countdown string,
    e.g. "02:14:03". Negative durations (an alarm briefly overdue
    before the scheduler picks it up) are clamped to "00:00:00" rather
    than displaying a confusing negative countdown.
    """
    total_seconds = max(0, int(remaining.total_seconds()))
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def format_countdown_human(remaining: timedelta) -> str:
    """
    Format a timedelta in a short, human-friendly form for confirmation
    messages, e.g. "2h 14m", "45m", "less than a minute".
    """
    total_seconds = max(0, int(remaining.total_seconds()))
    if total_seconds < 60:
        return "less than a minute"

    hours, remainder = divmod(total_seconds, 3600)
    minutes = remainder // 60

    parts = []
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    return " ".join(parts)


def format_clock_time(dt: datetime) -> str:
    """Format a datetime's time-of-day as HH:MM:SS, e.g. '14:30:00'."""
    return dt.strftime("%H:%M:%S")


def format_date_long(dt: datetime) -> str:
    """Format a datetime's date as a long human string, e.g. 'Tuesday, 04 June 2025'."""
    return dt.strftime("%A, %d %B %Y")