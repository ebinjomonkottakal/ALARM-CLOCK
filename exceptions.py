"""
exceptions.py

Custom exception hierarchy for the Alarm Clock application.

Using dedicated exception types (instead of raising bare ValueError /
KeyError everywhere) means calling code -- especially the UI layer --
can catch precisely what it expects and show a friendly message,
without accidentally swallowing unrelated bugs.
"""


class AlarmClockError(Exception):
    """Base class for all application-specific errors."""


class InvalidTimeFormatError(AlarmClockError):
    """Raised when a user-supplied time string cannot be parsed."""


class AlarmNotFoundError(AlarmClockError):
    """Raised when an operation references an alarm id that does not exist."""


class InvalidAlarmStateError(AlarmClockError):
    """Raised when an operation is not valid given an alarm's current status.

    Example: trying to snooze an alarm that isn't currently ringing.
    """


class InvalidCommandError(AlarmClockError):
    """Raised when a typed command string cannot be parsed or is malformed."""