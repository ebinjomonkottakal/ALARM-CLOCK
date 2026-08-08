
#!/usr/bin/env python
"""
main.py

Entry point for the Alarm Clock application.

Usage:
    python main.py
"""

import os
import sys

# Ensure current directory is in sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import AlarmClockApp


def main() -> None:
    """Launch the Textual alarm clock app."""
    app = AlarmClockApp()
    app.run()


if __name__ == "__main__":
    main()