
"""
app.py

The main Textual application class for the Alarm Clock.

This is the orchestration layer — it owns the AlarmManager and
SoundPlayer, sets up the UI layout, handles user commands typed into
the input box, runs the scheduler loop (checking every second if any
alarms are due), and coordinates the ringing-alarm modal when needed.

All business logic lives in AlarmManager / models.py / time_utils.py,
so this file is purely concerned with "wiring" — reacting to UI events
and invoking the right business-logic methods in response.
"""

from datetime import datetime

from textual import on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Vertical
from textual.widgets import Footer, Header, Input, Static

try:
    from alarm_manager import AlarmManager
    from commands import HELP_TEXT, Command, CommandType, parse_command
    from exceptions import AlarmClockError, InvalidCommandError
    from models import Alarm
    from sound_player import SoundPlayer
    from time_utils import format_countdown_human, parse_time_string
    from widgets.alarm_table import AlarmTable
    from widgets.digital_clock import DigitalClock
    from widgets.ringing_modal import RingingModal
except ImportError:
    from .alarm_manager import AlarmManager
    from .commands import HELP_TEXT, Command, CommandType, parse_command
    from .exceptions import AlarmClockError, InvalidCommandError
    from .models import Alarm
    from .sound_player import SoundPlayer
    from .time_utils import format_countdown_human, parse_time_string
    from .widgets.alarm_table import AlarmTable
    from .widgets.digital_clock import DigitalClock
    from .widgets.ringing_modal import RingingModal


class AlarmClockApp(App):
    """The main alarm clock terminal UI application."""

    CSS_PATH = "styles.tcss"

    BINDINGS = [
        Binding("q", "quit", "Quit", priority=True),
        ("question_mark", "show_help", "Help"),
    ]

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.alarm_manager = AlarmManager()
        self.sound_player = SoundPlayer()

    def compose(self) -> ComposeResult:
        """Build the app's layout."""
        yield Header(show_clock=False)  # We have our own big clock
        yield DigitalClock()
        yield AlarmTable(self.alarm_manager, id="alarm-table")
        with Container(id="command-container"):
            yield Static("Command:", id="command-label")
            yield Input(placeholder="e.g. add 14:30 Team meeting", id="command-input")
        yield Static(id="status-message")
        yield Footer()

    def on_mount(self) -> None:
        """Set up the scheduler loop once the app is fully initialized."""
        self.set_interval(1.0, self.check_for_due_alarms)
        self.query_one("#command-input", Input).focus()
        self.show_status("Type 'help' for commands, or 'q' to quit.", level="info")

    # ------------------------------------------------------------------ #
    # Command input handling
    # ------------------------------------------------------------------ #

    @on(Input.Submitted, "#command-input")
    async def on_command_submitted(self, event: Input.Submitted) -> None:
        """
        Fired when the user presses Enter in the command input box.
        Parses and executes the typed command, then clears the input.
        """
        raw = event.value.strip()
        event.input.clear()

        if not raw:
            return

        try:
            command = parse_command(raw)
            await self.execute_command(command)
        except InvalidCommandError as e:
            self.show_status(str(e), level="error")
        except AlarmClockError as e:
            self.show_status(f"Error: {e}", level="error")

    async def execute_command(self, cmd: Command) -> None:
        """Dispatch a parsed command to the appropriate handler."""
        if cmd.type == CommandType.ADD:
            self.handle_add(cmd)
        elif cmd.type == CommandType.LIST:
            self.handle_list()
        elif cmd.type == CommandType.DELETE:
            self.handle_delete(cmd)
        elif cmd.type == CommandType.HELP:
            self.handle_help()
        elif cmd.type == CommandType.EXIT:
            self.action_quit()
        elif cmd.type == CommandType.SNOOZE:
            await self.handle_snooze(cmd)
        elif cmd.type == CommandType.DISMISS:
            await self.handle_dismiss(cmd)

    def handle_add(self, cmd: Command) -> None:
        """Create a new alarm."""
        now = datetime.now()
        parsed = parse_time_string(cmd.time_str, now=now)

        alarm = self.alarm_manager.add_alarm(
            trigger_at=parsed.trigger_at,
            label=cmd.label,
            snooze_minutes=cmd.snooze_minutes,
            sound_path=cmd.sound_path,
        )

        countdown = format_countdown_human(alarm.time_remaining(now))
        rollover_note = ""
        if parsed.rolled_over_to_tomorrow:
            rollover_note = " (scheduled for tomorrow — that time has already passed today)"

        self.show_status(
            f"✓ Alarm #{alarm.id} set for {alarm.trigger_at.strftime('%H:%M:%S')} "
            f"(in {countdown}){rollover_note}",
            level="success",
        )

    def handle_list(self) -> None:
        """Show a count of alarms (the table is always visible, so just confirm)."""
        count = len(self.alarm_manager.list_alarms(include_dismissed=False))
        if count == 0:
            self.show_status("No alarms set.", level="info")
        else:
            self.show_status(f"{count} alarm(s) currently set.", level="info")

    def handle_delete(self, cmd: Command) -> None:
        """Delete an alarm by ID."""
        alarm = self.alarm_manager.delete_alarm(cmd.alarm_id)
        self.show_status(
            f"✓ Deleted alarm #{alarm.id} ({alarm.label}).", level="success"
        )

    def handle_help(self) -> None:
        """Show the help text in a way that doesn't scroll off immediately."""
        self.show_status(
            "Help: see the commands below, or check README.md for full docs.",
            level="info",
        )
        # Optionally: push a modal Screen with scrollable help text for
        # a fancier experience — for now, directing to a README is fine.
        print(HELP_TEXT)  # Prints above the TUI in the terminal scrollback

    async def handle_snooze(self, cmd: Command) -> None:
        """Snooze the currently ringing alarm (or a specific one by ID)."""
        alarm = self._resolve_ringing_alarm(cmd.alarm_id)
        if alarm is None:
            return  # Error message already shown by _resolve_ringing_alarm

        self.alarm_manager.snooze_alarm(alarm.id)
        self.sound_player.stop()

        self.show_status(
            f"✓ Alarm #{alarm.id} snoozed for {alarm.snooze_minutes} minutes.",
            level="success",
        )

    async def handle_dismiss(self, cmd: Command) -> None:
        """Dismiss the currently ringing alarm (or a specific one by ID)."""
        alarm = self._resolve_ringing_alarm(cmd.alarm_id)
        if alarm is None:
            return

        self.alarm_manager.dismiss_alarm(alarm.id)
        self.sound_player.stop()

        self.show_status(f"✓ Alarm #{alarm.id} dismissed.", level="success")

    def _resolve_ringing_alarm(self, explicit_id: int | None) -> Alarm | None:
        """
        Helper: if an ID was given, use it; otherwise, use the single
        currently-ringing alarm. Returns None (and shows an error status)
        if the ID is invalid or no alarm is ringing.
        """
        if explicit_id is not None:
            alarm = self.alarm_manager.get(explicit_id)
            if alarm.status != "ringing":
                self.show_status(
                    f"Alarm #{explicit_id} is not currently ringing.", level="error"
                )
                return None
            return alarm

        alarm = self.alarm_manager.get_ringing_alarm()
        if alarm is None:
            self.show_status("No alarm is currently ringing.", level="error")
            return None
        return alarm

    # ------------------------------------------------------------------ #
    # Scheduler loop (checks every second if any alarms are due)
    # ------------------------------------------------------------------ #

    def check_for_due_alarms(self) -> None:
        """
        Called every second by a Textual interval. Checks if any alarms
        have become due, and if so, triggers them (sound + modal).

        Only one alarm can be ringing at a time — if multiple become due
        simultaneously, they queue up and ring one after another.
        """
        # If an alarm is already ringing, don't check for new ones —
        # user must respond to the current one first.
        if self.alarm_manager.has_ringing_alarm():
            return

        now = datetime.now()
        due_alarms = self.alarm_manager.get_due_alarms(now)

        if due_alarms:
            # Trigger the first due alarm (sorted by trigger time, so
            # earliest-scheduled rings first)
            alarm = due_alarms[0]
            self.trigger_alarm(alarm)

    def trigger_alarm(self, alarm: Alarm) -> None:
        """
        Mark the alarm as ringing, start the sound, and show the modal screen.
        Passes a callback to push_screen to handle the snooze/dismiss decision.
        """
        self.alarm_manager.mark_ringing(alarm.id)

        # Start the sound (falls back to beep if custom path invalid)
        sound_started = self.sound_player.start(alarm.sound_path)
        if not sound_started and alarm.sound_path:
            self.show_status(
                f"Warning: could not play '{alarm.sound_path}', using default beep.",
                level="warning",
            )

        def handle_modal_result(result: str | None) -> None:
            # Stop the sound immediately
            self.sound_player.stop()

            # Act on the user's choice
            if result == "snooze":
                self.alarm_manager.snooze_alarm(alarm.id)
                self.show_status(
                    f"✓ Alarm #{alarm.id} snoozed for {alarm.snooze_minutes} minutes.",
                    level="success",
                )
            elif result == "dismiss":
                self.alarm_manager.dismiss_alarm(alarm.id)
                self.show_status(f"✓ Alarm #{alarm.id} dismissed.", level="success")

        # Show the modal and register callback for when user dismisses it
        self.push_screen(RingingModal(alarm), callback=handle_modal_result)

    # ------------------------------------------------------------------ #
    # UI helpers
    # ------------------------------------------------------------------ #

    def show_status(self, message: str, level: str = "info") -> None:
        """
        Display a status message at the bottom of the screen.

        Args:
            message: The text to show.
            level: One of "info", "success", "warning", "error" — controls color.
        """
        status = self.query_one("#status-message", Static)

        if level == "success":
            styled = f"[green]✓[/green] {message}"
        elif level == "error":
            styled = f"[red]✗[/red] {message}"
        elif level == "warning":
            styled = f"[yellow]⚠[/yellow] {message}"
        else:
            styled = message

        status.update(styled)

    def action_show_help(self) -> None:
        """Bound to '?' key — show help."""
        self.handle_help()

    def action_quit(self) -> None:
        """Override the default quit action to cleanly stop sound first."""
        self.sound_player.stop()
        self.exit()