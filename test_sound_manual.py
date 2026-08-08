"""
Manual test for sound_player.py.

Run this directly to hear the default beep pattern, then test stopping
it, then test a custom .wav file (if you have one).

Usage:
    python test_sound_manual.py
"""

import time
try:
    from sound_player import SoundPlayer
except ImportError:
    from alarm_clock.sound_player import SoundPlayer


def manual_test_beep_pattern():
    print("Testing default beep pattern for 5 seconds...")
    player = SoundPlayer()
    player.start()
    assert player.is_playing()
    time.sleep(5)
    print("Stopping...")
    player.stop()
    assert not player.is_playing()
    print("✓ Beep pattern stopped cleanly.\n")


def manual_test_immediate_stop():
    print("Testing immediate stop (play for 0.5s only)...")
    player = SoundPlayer()
    player.start()
    time.sleep(0.5)
    player.stop()
    assert not player.is_playing()
    print("✓ Immediate stop worked.\n")


def manual_test_custom_wav():
    print("Testing custom .wav file...")
    print("(If you have a .wav file, edit this function to point to it.)")
    print("(Otherwise this will fall back to beeps, which is correct behavior.)\n")
    
    # Example: player.start(r"C:\Windows\Media\Alarm01.wav")
    # For now, we'll deliberately pass a nonexistent path to test fallback
    player = SoundPlayer()
    player.start("nonexistent.wav")
    
    assert player.is_playing()
    print("Playing fallback beep (because nonexistent.wav doesn't exist)...")
    time.sleep(3)
    player.stop()
    print("✓ Fallback to beep pattern worked.\n")


def manual_test_restart_while_playing():
    print("Testing restart (stop old sound, start new sound)...")
    player = SoundPlayer()
    player.start()
    time.sleep(1)
    print("Starting again (should stop old and start fresh)...")
    player.start()
    assert player.is_playing()
    time.sleep(2)
    player.stop()
    print("✓ Restart worked.\n")


if __name__ == "__main__":
    manual_test_beep_pattern()
    manual_test_immediate_stop()
    manual_test_custom_wav()
    manual_test_restart_while_playing()
    print("All manual tests passed. Sound player is working correctly.")