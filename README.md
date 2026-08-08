
# ⏰ Alarm Clock — Terminal UI Application

A session-based, foreground alarm clock built as a polished terminal UI using Python and [Textual](https://textual.textualize.io/).

---

## Features

- **Live digital clock display** — big, LED-style time and date, updating every second
- **Multiple one-time alarms** — set as many as you need during a session
- **Real sound playback** — uses Windows `winsound` for a synthesized beep pattern (default) or custom `.wav` files
- **Snooze & dismiss** — interactive modal popup when alarms ring
- **Flexible time input** — accepts `14:30`, `2:30 PM`, `7:00am`, etc.
- **Smart scheduling** — automatically schedules for tomorrow if the time has already passed today
- **Live countdown display** — see exactly how much time remains until each alarm fires
- **Clean architecture** — fully unit-tested business logic, separated from UI
- **Session-only** — no database, no persistence, no configuration files (runs entirely in memory for the duration of the session)

---

## Requirements

- **Python 3.10+**
- **Windows** (uses `winsound` for audio playback)
- **Modern terminal** — Windows Terminal or VS Code integrated terminal recommended (not legacy `cmd.exe`)

---

## Installation

1. **Clone or download this project**:
   ```bash
   cd alarm_clock_project