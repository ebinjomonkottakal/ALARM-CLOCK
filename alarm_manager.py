
"""
alarm_manager.py

Pure, framework-agnostic business logic for managing the collection of
alarms during a single application session.

This class is the single source of truth for alarm state. By convention,
ALL mutation of Alarm objects should go through this class's methods
rather than callers reaching into Alarm instances directly (e.g. the UI
should call manager.snooze_alarm(id), not alarm.snooze()). This keeps
state changes centralized, auditable, and easy to test -- there is
exactly one place in the whole codebase where alarm state actually changes.

No threading, no I/O, no console/UI code lives here -- which is precisely
why it can be tested with plain, fast, deterministic pytest functions.
"""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Optional

try:
    from exceptions import AlarmNotFoundError, InvalidAlarmStateError
    from models import Alarm, AlarmStatus, IdGenerator
except ImportError:
    from .exceptions import AlarmNotFoundError, InvalidAlarmStateError
    from .models import Alarm, AlarmStatus, IdGenerator


class AlarmManager:
    """In-memory repository + business rules for Alarms."""

    def __init__(self) -> None:
        self._alarms: Dict[int, Alarm] = {}
        self._id_gen = IdGenerator(start=1)

    # ------------------------------------------------------------------ #
    # Creation / retrieval / deletion
    # ------------------------------------------------------------------ #

    def add_alarm(
        self,
        trigger_at: datetime,
        label: str,
        snooze_minutes: int = 5,
        sound_path: Optional[str] = None,
    ) -> Alarm:
        """Create, store, and return a new alarm."""
        clean_label = label.strip() or "Alarm"
        alarm = Alarm(
            id=self._id_gen.next_id(),
            trigger_at=trigger_at,
            label=clean_label,
            snooze_minutes=snooze_minutes,
            sound_path=sound_path,
        )
        self._alarms[alarm.id] = alarm
        return alarm

    def get(self, alarm_id: int) -> Alarm:
        """Fetch a single alarm by id, or raise AlarmNotFoundError."""
        try:
            return self._alarms[alarm_id]
        except KeyError as exc:
            raise AlarmNotFoundError(f"No alarm found with id {alarm_id}.") from exc

    def list_alarms(self, include_dismissed: bool = True) -> List[Alarm]:
        """Return all alarms, sorted soonest-first by trigger time."""
        alarms = list(self._alarms.values())
        if not include_dismissed:
            alarms = [a for a in alarms if a.status != AlarmStatus.DISMISSED]
        return sorted(alarms, key=lambda a: a.trigger_at)

    def delete_alarm(self, alarm_id: int) -> Alarm:
        """Remove an alarm entirely and return it, or raise AlarmNotFoundError."""
        alarm = self.get(alarm_id)
        del self._alarms[alarm_id]
        return alarm

    # ------------------------------------------------------------------ #
    # Scheduling / triggering
    # ------------------------------------------------------------------ #

    def get_due_alarms(self, now: Optional[datetime] = None) -> List[Alarm]:
        """
        Return every alarm whose scheduled time has arrived and which is
        not already ringing or dismissed.

        This method deliberately does NOT mutate alarm status -- the
        caller (the scheduler loop in app.py) decides when to actually
        call mark_ringing(), e.g. only once it has successfully started
        playing the sound. This separation keeps "what is due" and
        "what do we do about it" as two independent, testable concerns.
        """
        now = now or datetime.now()
        return [alarm for alarm in self._alarms.values() if alarm.is_due(now)]

    def mark_ringing(self, alarm_id: int) -> Alarm:
        alarm = self.get(alarm_id)
        alarm.mark_ringing()
        return alarm

    def snooze_alarm(self, alarm_id: int, now: Optional[datetime] = None) -> Alarm:
        """Snooze a currently-ringing alarm. Raises if it isn't ringing."""
        alarm = self.get(alarm_id)
        if alarm.status != AlarmStatus.RINGING:
            raise InvalidAlarmStateError(
                f"Alarm {alarm_id} cannot be snoozed because it is not "
                f"currently ringing (status={alarm.status.value})."
            )
        alarm.snooze(now or datetime.now())
        return alarm

    def dismiss_alarm(self, alarm_id: int) -> Alarm:
        """Dismiss a currently-ringing alarm. Raises if it isn't ringing."""
        alarm = self.get(alarm_id)
        if alarm.status != AlarmStatus.RINGING:
            raise InvalidAlarmStateError(
                f"Alarm {alarm_id} cannot be dismissed because it is not "
                f"currently ringing (status={alarm.status.value})."
            )
        alarm.dismiss()
        return alarm

    # ------------------------------------------------------------------ #
    # Convenience queries
    # ------------------------------------------------------------------ #

    def has_ringing_alarm(self) -> bool:
        return any(a.status == AlarmStatus.RINGING for a in self._alarms.values())

    def get_ringing_alarm(self) -> Optional[Alarm]:
        """Return the currently ringing alarm, if any (there should be at most one)."""
        for alarm in self._alarms.values():
            if alarm.status == AlarmStatus.RINGING:
                return alarm
        return None

    def clear_all(self) -> None:
        """Remove every alarm. Primarily useful for tests."""
        self._alarms.clear()