#!/usr/bin/env python3
"""Open Grok Bot on macOS and start a voice chat (the macOS activation path).

Grok Bot has no deep link or hotkey for voice, so cua-driver presses the
composer's "Start voice chat" button by accessibility name. cua-driver holds the
Accessibility permission, so the listener's terminal does not need it.

Exit 0 only when a chat is live ("Hang up" is visible).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time

BUNDLE_ID = "com.anysphere.sand"
# ponytail: English labels; a Grok Bot rename or another UI language needs these changed.
START = {"app": BUNDLE_ID, "role": "button", "name": "Start voice chat"}
LIVE = {"app": BUNDLE_ID, "role": "button", "name": "Hang up"}
COLD_START_SECONDS = 30.0


def run_step(step: dict) -> bool:
    """Run one cua-driver UI step. True only if its action or check held."""
    # launchd and GUI shells often lack ~/.local/bin on PATH.
    driver = shutil.which("cua-driver") or os.path.expanduser("~/.local/bin/cua-driver")
    result = subprocess.run(
        [driver, "call", "run_steps", json.dumps({"steps": [step]})],
        capture_output=True,
        text=True,
        timeout=30,
    )
    return result.returncode == 0


def is_live(timeout_ms: int) -> bool:
    return run_step({"expect": {**LIVE, "timeout_ms": timeout_ms}})


def start_voice_chat() -> bool:
    """Bring Grok Bot forward and start a voice chat, or keep the one already live."""
    # Foreground is required: Grok Bot exposes its controls only once its window has been active.
    subprocess.run(["open", "-b", BUNDLE_ID], check=True, capture_output=True, timeout=15)
    deadline = time.monotonic() + COLD_START_SECONDS
    while time.monotonic() < deadline:
        if run_step({"click": START, "timeout_ms": 1000}):
            return is_live(10_000)  # never click twice: that could start a second chat
        if is_live(0):
            return True
        time.sleep(0.3)
    return False


if __name__ == "__main__":
    started = start_voice_chat()
    print("Voice chat is live." if started else "Could not start a Grok Bot voice chat.")
    sys.exit(0 if started else 1)
