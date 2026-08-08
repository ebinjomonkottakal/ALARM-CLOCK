
"""
commands.py

Parses raw strings typed by the user into structured, validated
Command objects that the application layer (app.py) can act on.

Design notes:
    - This module does NOT know about AlarmManager, sound, or the UI.
      It only turns text into structured, validated data (or raises
      InvalidCommandError with a helpful message). This keeps it
      trivially unit-testable and reusable.
    - Tokenization is done with a small custom function (_tokenize)
      rather than the stdlib `shlex` module. shlex's default POSIX
      mode treats backslashes as escape characters, which would corrupt
      Windows file paths (e.g. "C:\\sounds\\alarm.wav") passed to
      --sound. Our tokenizer only special-cases double quotes (so
      multi-word labels can optionally be quoted) and leaves every
      other character, including backslashes, completely untouched.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import List, Optional

try:
    from constants import DEFAULT_SNOOZE_MINUTES
    from exceptions import InvalidCommandError
except ImportError:
    from .constants import DEFAULT_SNOOZE_MINUTES
    from .exceptions import InvalidCommandError


class CommandType(str, Enum):
    ADD = "add"
    LIST = "list"
    DELETE = "delete"
    HELP = "help"
    EXIT = "exit"
    SNOOZE = "snooze"
    DISMISS = "dismiss"


@dataclass
class Command:
    """A parsed, validated representation of one line of user input."""

    type: CommandType
    # Populated only for ADD:
    time_str: Optional[str] = None
    label: Optional[str] = None
    snooze_minutes: Optional[int] = None
    sound_path: Optional[str] = None
    # Populated only for DELETE (required) and SNOOZE/DISMISS (optional):
    alarm_id: Optional[int] = None


# Multiple ways to type the same intent -- small UX touch, costs nothing.
_ADD_ALIASES = {"add"}
_LIST_ALIASES = {"list", "ls"}
_DELETE_ALIASES = {"delete", "del", "remove", "rm"}
_HELP_ALIASES = {"help", "?"}
_EXIT_ALIASES = {"exit", "quit", "q"}
_SNOOZE_ALIASES = {"snooze", "s"}
_DISMISS_ALIASES = {"dismiss", "d"}


HELP_TEXT = """\
Available commands:

  add <time> <label> [--snooze MINUTES] [--sound PATH]
      Create a one-time alarm.
      Examples:
        add 14:30 Team meeting
        add 7:00 AM "Morning run" --snooze 10
        add 06:45 Wake up --sound C:\\sounds\\alarm.wav

  list                     Show all alarms.
  delete <id>              Remove an alarm (aliases: del, remove, rm).
  snooze [id]              Snooze the currently ringing alarm.
  dismiss [id]             Dismiss the currently ringing alarm.
  help                     Show this help text.
  exit                     Quit the application (aliases: quit, q).
"""


def _tokenize(raw: str) -> List[str]:
    """
    Split `raw` into whitespace-separated tokens, treating text inside
    double quotes as a single token (so multi-word labels can be quoted
    if desired). Backslashes are never treated as escape characters --
    this is deliberate, see module docstring.
    """
    tokens: List[str] = []
    current: List[str] = []
    in_quotes = False

    for ch in raw:
        if ch == '"':
            in_quotes = not in_quotes
            continue
        if ch.isspace() and not in_quotes:
            if current:
                tokens.append("".join(current))
                current = []
            continue
        current.append(ch)

    if in_quotes:
        raise InvalidCommandError("Unmatched quotes in command.")
    if current:
        tokens.append("".join(current))

    return tokens


def parse_command(raw: str) -> Command:
    """
    Parse one line of raw user input into a Command.

    Raises:
        InvalidCommandError: for empty input, unknown commands, or
            malformed arguments -- always with a message clear enough
            to show directly to the user.
    """
    if not raw or not raw.strip():
        raise InvalidCommandError(
            "Please enter a command. Type 'help' to see available commands."
        )

    tokens = _tokenize(raw.strip())
    if not tokens:
        raise InvalidCommandError(
            "Please enter a command. Type 'help' to see available commands."
        )

    keyword = tokens[0].lower()
    args = tokens[1:]

    if keyword in _ADD_ALIASES:
        return _parse_add(args)
    if keyword in _LIST_ALIASES:
        return Command(type=CommandType.LIST)
    if keyword in _DELETE_ALIASES:
        return _parse_delete(args)
    if keyword in _HELP_ALIASES:
        return Command(type=CommandType.HELP)
    if keyword in _EXIT_ALIASES:
        return Command(type=CommandType.EXIT)
    if keyword in _SNOOZE_ALIASES:
        return _parse_optional_id(args, CommandType.SNOOZE)
    if keyword in _DISMISS_ALIASES:
        return _parse_optional_id(args, CommandType.DISMISS)

    raise InvalidCommandError(
        f"Unknown command: '{tokens[0]}'. Type 'help' to see available commands."
    )


def _parse_add(args: List[str]) -> Command:
    if len(args) < 2:
        raise InvalidCommandError(
            "Usage: add <time> <label> [--snooze MINUTES] [--sound PATH]\n"
            "Example: add 14:30 Team meeting"
        )

    if len(args) >= 2 and args[1].upper() in ("AM", "PM"):
        time_str = f"{args[0]} {args[1]}"
        rest = args[2:]
    else:
        time_str = args[0]
        rest = args[1:]

    label_words: List[str] = []
    snooze_minutes: Optional[int] = None
    sound_path: Optional[str] = None

    i = 0
    while i < len(rest):
        token = rest[i]
        if token.startswith("--"):
            flag_name = token[2:].lower()
            if not flag_name:
                raise InvalidCommandError(f"Invalid flag: '{token}'")
            if i + 1 >= len(rest):
                raise InvalidCommandError(f"Missing value for --{flag_name}")
            flag_value = rest[i + 1]

            if flag_name == "snooze":
                if not flag_value.isdigit() or int(flag_value) <= 0:
                    raise InvalidCommandError(
                        "--snooze must be a positive whole number of minutes."
                    )
                snooze_minutes = int(flag_value)
            elif flag_name == "sound":
                sound_path = flag_value
            else:
                raise InvalidCommandError(f"Unknown flag: --{flag_name}")

            i += 2
        else:
            label_words.append(token)
            i += 1

    if not label_words:
        raise InvalidCommandError(
            "Please provide a label for the alarm, e.g. add 14:30 Wake up"
        )

    return Command(
        type=CommandType.ADD,
        time_str=time_str,
        label=" ".join(label_words),
        snooze_minutes=snooze_minutes or DEFAULT_SNOOZE_MINUTES,
        sound_path=sound_path,
    )


def _parse_delete(args: List[str]) -> Command:
    if len(args) != 1:
        raise InvalidCommandError("Usage: delete <id>  (e.g. delete 1)")
    if not args[0].isdigit():
        raise InvalidCommandError(
            f"'{args[0]}' is not a valid alarm id. It must be a number."
        )
    return Command(type=CommandType.DELETE, alarm_id=int(args[0]))


def _parse_optional_id(args: List[str], command_type: CommandType) -> Command:
    if len(args) == 0:
        return Command(type=command_type, alarm_id=None)
    if len(args) == 1 and args[0].isdigit():
        return Command(type=command_type, alarm_id=int(args[0]))
    raise InvalidCommandError(
        f"Usage: {command_type.value} [id]  "
        "(id is optional if only one alarm is ringing)"
    )