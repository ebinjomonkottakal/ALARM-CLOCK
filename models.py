
"""
models.py

Domain models for the Alarm Clock application.

These are intentionally "dumb" data structures with the minimum
behaviour needed to manage their own state transitions. They have
ZERO dependency on UI, threading, sound, or the console. This is what
makes the domain layer trivially and reliably unit-testable, and keeps
business rules in one obvious place instead of scattered through UI code.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Optional

try:
    from constants import DEFAULT_SNOOZE_MINUTES
except ImportError:
    from .constants import DEFAULT_SNOOZE_MINUTES
# ...

class AlarmStatus(str, Enum):
    """Lifecycle states an Alarm can be in."""

    PENDING = "pending"        # waiting for its scheduled time to arrive
    RINGING = "ringing"        # currently firing, sound is (or should be) playing
    SNOOZED = "snoozed"        # acknowledged, rescheduled to fire again later
    DISMISSED = "dismissed"    # permanently stopped, will not fire again


class IdGenerator:
    """
    Produces simple, human-friendly, incrementing integer IDs (1, 2, 3, ...)
    scoped to a single running session.

    Implemented as a small class rather than a bare module-level counter
    so tests can create a fresh, isolated instance instead of relying on
    (and having to reset) global state.
    """

    def __init__(self, start: int = 1) -> None:
        self._counter = itertools.count(start)

    def next_id(self) -> int:
        return next(self._counter)


@dataclass
class Alarm:
    """
    Represents a single one-time alarm.

    Attributes:
        id: Unique, session-scoped integer identifier.
        trigger_at: The exact datetime this alarm should ring.
                    Mutated only when snoozed.
        label: Human-readable description shown to the user.
        snooze_minutes: How many minutes to postpone by when snoozed.
        sound_path: Optional path to a custom .wav file.
                    None means "use the default synthesized beep".
        status: Current lifecycle state (see AlarmStatus).
        created_at: Timestamp of when the alarm was created.
        original_trigger_at: The very first scheduled time, preserved
                    even after snoozing -- useful for display
                    ("originally set for 07:00, snoozed to 07:05").
    """

    id: int
    trigger_at: datetime
    label: str
    sound_path: Optional[str] = None
    status: AlarmStatus = AlarmStatus.PENDING
    created_at: datetime = field(default_factory=datetime.now)
    original_trigger_at: datetime = field(init=False)
    snooze_minutes: int = DEFAULT_SNOOZE_MINUTES
    def __post_init__(self) -> None:
        self.original_trigger_at = self.trigger_at

    def is_due(self, now: datetime) -> bool:
        """
        True if this alarm should start ringing at the given moment.

        Only PENDING or SNOOZED alarms can ever become due -- an alarm
        that is already RINGING or has been DISMISSED must not fire again.
        """
        return (
            self.status in (AlarmStatus.PENDING, AlarmStatus.SNOOZED)
            and now >= self.trigger_at
        )

    def mark_ringing(self) -> None:
        """Transition this alarm into the RINGING state."""
        self.status = AlarmStatus.RINGING

    def snooze(self, now: datetime) -> None:
        """
        Postpone this alarm by `snooze_minutes` from `now` and mark it
        SNOOZED. Can only meaningfully be called while RINGING; that
        precondition is enforced by AlarmManager, not here, to keep this
        class focused purely on state mutation.
        """
        self.trigger_at = now + timedelta(minutes=self.snooze_minutes)
        self.status = AlarmStatus.SNOOZED

    def dismiss(self) -> None:
        """Permanently stop this alarm."""
        self.status = AlarmStatus.DISMISSED

    def time_remaining(self, now: datetime) -> timedelta:
        """
        Time left until this alarm triggers. May be negative if the
        alarm is overdue (e.g. briefly, between becoming due and being
        picked up by the scheduler loop).
        """
        return self.trigger_at - now