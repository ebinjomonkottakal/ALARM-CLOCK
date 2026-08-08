
"""
sound_player.py

Windows-specific sound playback for alarm notifications.

Uses the stdlib `winsound` module (Windows-only, no extra dependencies)
to play either:
  1. A synthesized beep pattern (default, always works, no files needed).
  2. A custom .wav file supplied by the user.

The sound loops continuously until explicitly stopped. Playback happens
in a background thread so it never blocks the UI or the scheduler loop,
and can be stopped instantly and cleanly (no orphaned beeping after
snooze/dismiss/app exit).

Threading design notes:
    - For .wav files, we use winsound.PlaySound with SND_ASYNC | SND_LOOP
      to start asynchronous looping playback, and SND_PURGE to stop it
      immediately. The background thread just waits on a stop event.
    - For the beep pattern, winsound.Beep is synchronous (blocking), so
      we use short beep durations and check the stop event frequently
      between beeps to remain responsive.
    - A threading.Event (_stop_event) is the single, shared signal for
      "stop playing now". Both the main thread (via stop()) and the
      playback thread read/write it — this is safe because Event is
      designed exactly for cross-thread signaling and is thread-safe
      by design. No other shared mutable state exists, so no locks needed.
"""

import threading
import time
import winsound
from pathlib import Path
from typing import Optional


class SoundPlayer:
    """Manages looping alarm sound playback in a background thread."""

    def __init__(self) -> None:
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._is_wav_mode = False

    def start(self, sound_path: Optional[str] = None) -> bool:
        """
        Begin playing an alarm sound in a loop.

        If already playing, stops the current sound first before starting
        the new one.

        Args:
            sound_path: Path to a .wav file, or None to use the default
                        synthesized beep pattern.

        Returns:
            True if playback started successfully, False if the custom
            sound file was invalid/missing (in which case we fall back
            to the beep pattern, so playback still happens, just not
            with the requested file).
        """
        self.stop()  # Ensure any existing playback is fully stopped first

        self._stop_event.clear()
        self._is_wav_mode = sound_path is not None

        self._thread = threading.Thread(
            target=self._play_loop,
            args=(sound_path,),
            daemon=True,  # Dies automatically if main thread exits
            name="SoundPlayerThread",
        )
        self._thread.start()

        # Give the thread a moment to detect a bad file path, if applicable
        time.sleep(0.05)
        return not self._stop_event.is_set()

    def stop(self) -> None:
        """
        Stop any currently playing sound immediately and wait for the
        playback thread to fully shut down (up to 2 seconds).

        Safe to call even if nothing is playing, or multiple times.
        """
        self._stop_event.set()

        # If we were playing a .wav with async mode, purge it immediately
        # from the Windows sound system so it stops *right now*, not after
        # the current loop iteration finishes.
        if self._is_wav_mode:
            try:
                winsound.PlaySound(None, winsound.SND_PURGE)
            except RuntimeError:
                pass  # Already stopped or never started, harmless

        # Wait for the thread to notice the stop signal and exit cleanly
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)

    def is_playing(self) -> bool:
        """True if sound is currently playing (thread is alive)."""
        return self._thread is not None and self._thread.is_alive()

    # ------------------------------------------------------------------ #
    # Private: background thread implementation
    # ------------------------------------------------------------------ #

    def _play_loop(self, sound_path: Optional[str]) -> None:
        """
        Entry point for the background thread. Dispatches to either
        .wav playback or beep-pattern playback based on `sound_path`.
        """
        if sound_path:
            self._play_wav_loop(sound_path)
        else:
            self._play_beep_loop()

    def _play_wav_loop(self, path: str) -> None:
        """
        Play a .wav file in a continuous loop using async playback.
        Falls back to beep pattern if the file is missing or invalid.
        """
        resolved_path = Path(path)
        if not resolved_path.is_file():
            # File doesn't exist or isn't accessible -- fall back
            self._play_beep_loop()
            return

        try:
            # SND_ASYNC: returns immediately, sound plays in background
            # SND_LOOP: repeats forever (until we call SND_PURGE)
            # SND_FILENAME: interpret the first arg as a file path
            winsound.PlaySound(
                str(resolved_path),
                winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP,
            )
            # Now just wait until we're told to stop
            self._stop_event.wait()

        except RuntimeError:
            # PlaySound failed (corrupt file, unsupported format, etc.)
            # Fall back to the beep pattern instead
            self._play_beep_loop()

    def _play_beep_loop(self) -> None:
        """
        Play a classic two-tone alarm beep pattern in a loop.

        Pattern: beep-beep-pause-beep-beep-pause...
        Each beep is 150ms at 1000 Hz. Short durations mean we check
        the stop event frequently, so stopping is responsive even though
        winsound.Beep is a blocking call.
        """
        while not self._stop_event.is_set():
            # Two beeps in quick succession
            for _ in range(2):
                if self._stop_event.is_set():
                    return
                try:
                    winsound.Beep(1000, 150)  # 1000 Hz, 150 milliseconds
                except RuntimeError:
                    # winsound.Beep can fail on some systems (e.g., no
                    # sound hardware, or running in certain VMs). If it
                    # fails, we silently skip the beep rather than
                    # crashing — the visual alert will still show.
                    pass

                # Small gap between the two beeps within one "beep-beep"
                if self._stop_event.wait(timeout=0.1):
                    return

            # Longer pause before repeating the whole pattern
            if self._stop_event.wait(timeout=0.4):
                return