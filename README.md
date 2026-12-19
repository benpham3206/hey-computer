# Hey Computer

Hands-free Windows control for Grok Build and Codex, and hands-free [Grok Bot voice chat on macOS](#macos-grok-bot-voice-chat). On Windows:

> “Hey computer” → spoken “Listening” acknowledgement → Grok dictation → submit after silence → computer-use action → one-sentence spoken result.

The wake word runs locally with openWakeWord. Speech-to-text is provided by Grok Build, desktop actions use CUA Driver, and spoken responses use xAI's `carina` voice with an existing Grok OAuth login.

## Features

- Always-on local wake detection for **“hey computer”**
- Cached “Listening” acknowledgement that finishes before dictation begins
- Automatic prompt submission after speech followed by two seconds of silence
- Exact-window foreground check before automatic submission
- xAI `carina` TTS using the existing `~/.grok/auth.json` login
- CUA Driver workflow for verified Windows GUI actions
- Live microphone and wake-score diagnostics
- Seven-day retention task for explicitly saved CUA screenshots
- Shared skill installation for Grok, Codex, and `~/.agents`

## Requirements

- Windows 11 (for macOS, see [below](#macos-grok-bot-voice-chat))
- Python 3.10+
- Grok Build logged in with `grok login`
- [CUA Driver](https://cua.ai/docs/cua-driver) for desktop actions
- A working microphone

Install Python dependencies:

```powershell
python -m pip install -r requirements.txt
```

## Install

Clone this repository as the canonical Grok skill:

```powershell
git clone https://github.com/benpham3206/hey-computer.git "$env:USERPROFILE\.grok\skills\voice-computer"
```

Create shared junctions so Codex and other agents use the same skill:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\.grok\skills\voice-computer\scripts\install-for-agents.ps1"
```

The junctions are:

- `~/.codex/skills/voice-computer`
- `~/.agents/skills/voice-computer`
- `~/.claude/skills/voice-computer`

## Start

Start the listener for the current login session:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\.grok\skills\voice-computer\scripts\start-wake.ps1"
```

Install it as a per-user logon task and start it now:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "$env:USERPROFILE\.grok\skills\voice-computer\scripts\start-wake.ps1" -InstallStartup
```

The first start downloads the `hey_computer.onnx` wake model if it is missing and caches a local “Listening” MP3. OAuth tokens and microphone audio are never stored in this repository.

## Use

1. Say **“hey computer.”**
2. A fresh visible PowerShell window opens running Grok Build. Dictation starts only after activation returns a nonzero window handle. If activation fails, the listener waits for another wake word.
3. Wait for the spoken **“Listening”** acknowledgement.
4. Speak your request.
5. Stay silent for two seconds.
6. Grok submits the prompt only if the same Grok window is still foreground.
7. The agent performs the action and speaks a one-sentence result.

Manual `Esc`, `Ctrl+Space`, and `Enter` controls remain available.

## macOS app launcher and Skydive voice

Run from the project root with the existing virtual environment. One-time setup:

```sh
uv pip install -p .venv vosk==0.3.44 sounddevice
mkdir -p models
curl -fL https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip -o models/speech.zip
unzip -n models/speech.zip -d models
```

Run `scripts/start-wake.sh --apps`, say **Hey** followed by the app name,
then pause. You can also say **Hey computer, open** followed by the app name
in one utterance. The “Hey Computer” box shows your request as it is recognized and stays visible
briefly after you finish speaking. The banner builds locally with the Xcode Command Line Tools.
Short hesitations like “Hey, um, Finder” and “Hey computer,
uh, open T3 Code” are supported. Long pauses can end the command. If that
happens, repeat the whole phrase. The existing `--skydive` flag and login service use this same listener.

| Say | Result |
| --- | --- |
| Hey Finder | Open or focus Finder |
| Hey computer, close T3 Code | Ask T3 Code to quit |
| Hey computer, minimize T3 Code | Minimize its front unminimized window |
| Hey computer, hide T3 Code | Hide all its windows |
| Hey computer, go to YouTube | Open YouTube in your default browser |
| Hey computer, open Chrome then go to YouTube | Open YouTube in Google Chrome |
| Hey computer, go to example dot com | Open https://example.com in your default browser |
| Hey computer, show all tabs | Show open windows and Spaces in Mission Control |
| Hey Aside | Open Aside |
| Hey T3 Code | Open T3 Code (Beta) |
| Hey computer, open T3 Code | Open the same app |
| Hey computer, open Finder | Open or focus Finder |
| Hey Grok Bot | Open Grok Bot |
| Hey Skydive | Open Skydive and choose Session → Start Voice |

The listener scans /Applications, ~/Applications, /System/Applications,
the CoreServices Applications folder and /Network/Applications at startup.
Restart after adding or removing apps. Use the bundle filename without .app.
A trailing (Beta) is optional. If both builds are installed, the shorter name
opens the stable build. Ambiguous phrases are skipped. Finder and Skydive have reserved routes.
Recognition runs locally in English. Some brand names may need spelling
one letter at a time. Speech can be misheard and anyone nearby can trigger a launch.
The listener opens a matched bundle by path. It never runs dictated shell text.

Say each dot in a website address. You can spell an unfamiliar name letter by
letter and say “dash” for a hyphen. The command opens HTTPS domains and
subdomains. Say “open [browser] then go to [domain]” in one utterance to send
the site to an installed browser such as Chrome, Safari, Firefox, Edge, Brave, or Arc. “Chrome” and “Google Chrome” both
work. “YouTube” can be spoken with or without “dot com.”

Close, minimize and hide require the full **Hey computer** prefix. They only
target a single running instance. Close requests a normal quit and leaves any
save prompts to you. Close Finder closes Finder windows and keeps Finder running.
Minimize and hide need Accessibility and System Events control for the listener.
Finder may ask for Automation permission. Commands can be misheard. Any nearby
voice can request a quit, so keep work saved.

Allow microphone access. For Skydive, complete setup and allow Accessibility
and control of System Events. Skydive handles the conversation. Ctrl+C stops
the foreground listener. Use `--device` for a specific input or `--cooldown`
to change the four-second repeat guard. Run `scripts/start-wake.sh` without
either mode flag for the original Hey Computer flow.

### Listen after closing Terminal

Stop any foreground listener with Ctrl+C. From the repository root run
`scripts/skydive_service.py start`. This installs a per-user LaunchAgent,
starts it now and at login, and restarts it after exit. Keep the repository,
virtual environment and model in place. Listening requires an awake Mac and
a logged-in user.

Use `scripts/skydive_service.py status` to check the PID and recent log.
Look for a microphone signal after the current PID. A running process alone
does not establish microphone access. macOS may require separate Microphone,
Automation and Accessibility permissions for the background process. If input
is silent or the action fails, check Privacy & Security and the input device.
Use `scripts/skydive_service.py stop` to stop and disable login launch.
Run `start` again to re-enable it. Logs are in `logs/skydive-service.log`.

## macOS: Grok Bot voice chat

On macOS, **“hey computer”** opens [Grok Bot](https://cursor.com/download/bot) and starts a voice chat with the bot that is selected in the app. Grok Bot hears you, replies, and ends turns, so dictation, auto-submit, and the “Listening” acknowledgement are not used. A wake during a live chat keeps that chat. If the chat does not start, you hear the system *Basso* sound.

You need Grok Bot (signed in, English UI) and CUA Driver with Accessibility permission (`cua-driver permissions grant`).

```sh
uv venv .venv && uv pip install -p .venv -r requirements.txt
# One-time: openWakeWord feature models (melspectrogram, embedding)
.venv/bin/python -c "import openwakeword.utils as u; u.download_models(['__none__'])"
scripts/start-wake.sh --threshold 0.4 --cooldown 4   # foreground; Ctrl+C stops it
scripts/start-wake.sh --device "MacBook Pro Microphone"   # if the default input is silent
.venv/bin/python scripts/grok_bot_mac.py              # start a voice chat without the wake word
```

The `sounddevice` macOS wheel includes PortAudio. If you install from source, run `brew install portaudio` first. Playback uses `afplay`. There is no `say` fallback: if xAI TTS fails, the command fails. The first mic open asks for Microphone permission for your terminal app. The built-in microphone is off while the lid is closed; run `scripts/pipeline_status.py` to check the input level.

Unattended checks (no room mic). Evidence goes to `logs/e2e/<timestamp>/report.json`. Exit codes: 0 pass, 1 fail, 2 setup problem.

```sh
.venv/bin/python -u scripts/e2e_unattended.py --mode dry-run
.venv/bin/python -u scripts/e2e_unattended.py --mode hey-alone   # replays tests/e2e_fixtures placeholder; must not wake
```

`hey-alone` uses the listener test hook `--input-wav` (or `HEY_COMPUTER_INPUT_WAV`). It is off by default. See `tests/e2e_fixtures/README.md`.

## Tune wake detection

The default threshold is `0.4`, calibrated for **“hey computer.”** The standalone word **“computer”** needs a separate wake model; lowering this threshold to catch it would increase false wakes.

```powershell
# Fewer false wakes
powershell -File .\scripts\start-wake.ps1 -Threshold 0.5

# More sensitivity
powershell -File .\scripts\start-wake.ps1 -Threshold 0.35
```

Run the live score display before tuning. Say each candidate phrase once and pause two seconds; the final summary reports one peak per attempt and a conservative recommendation:

```powershell
$env:PYTHONIOENCODING = 'utf-8'
python -u .\scripts\wake_debug.py --seconds 45 --threshold 0.4
```

## Diagnostics

```powershell
python -u .\scripts\pipeline_status.py
python -u .\scripts\speak_xai.py --auth-status
cua-driver doctor
Get-Content .\logs\events.jsonl -Tail 30
```

Useful event names include `wake`, `tts_listening`, `activate_grok`, `speech_started`, `silence_complete`, `auto_submit`, and `auto_submit_refused`.

## Screenshot retention

Ordinary CUA window-state screenshots are inline and transient. Persisted screenshots should be written only under:

```text
~/.cua-driver/screenshots
```

Install the daily limited-user cleanup task:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\cleanup_cua_screenshots.ps1 -InstallTask -Apply
```

It removes only `.png`, `.jpg`, `.jpeg`, and `.webp` files older than seven days inside that exact directory. It does not touch recordings or user deliverables.

## Tests

```powershell
python -m unittest discover -s tests -v
python -m py_compile scripts\wake_listener.py scripts\silence_submit.py scripts\ack_cache.py
```

On macOS, use `.venv/bin/python`. Tests that need Windows PowerShell are skipped.

## Privacy and safety

- Wake-word inference runs locally.
- Raw microphone audio is not saved.
- Event logs contain state transitions and scores, not prompt text.
- Automatic submission is disabled after 60 seconds, before speech begins, or whenever the expected Grok window loses foreground focus.
- Destructive, messaging, payment, installation, and security-changing requests still require confirmation through the agent skill.

## Project layout

```text
SKILL.md             Agent instructions and voice-computer loop
scripts/             Wake, dictation, TTS, CUA, retention, and diagnostics
tests/               State-machine and safety-contract tests
references/          Architecture and debugging notes
```

## Contributing

Run the full test suite before opening a pull request. Keep machine-specific logs, cached audio, wake models, OAuth files, screenshots, and PID files out of commits.
