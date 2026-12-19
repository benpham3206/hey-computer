"""Local macOS listener for one phrase and one fixed action."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

MODEL = Path(__file__).resolve().parents[1] / 'models/vosk-model-small-en-us-0.15'
VOICE = '''
tell application "System Events"
    repeat 40 times
        if exists process "Skydive" then
            tell process "Skydive"
                if bundle identifier is not "com.openai.sky.dive" then error "Unexpected Skydive identifier"
                if exists menu bar item "Session" of menu bar 1 then
                    tell menu 1 of menu bar item "Session" of menu bar 1
                        if exists menu item "Start Voice" then
                            if enabled of menu item "Start Voice" then
                                click menu item "Start Voice"
                                return
                            end if
                        end if
                    end tell
                end if
            end tell
        end if
        delay 0.1
    end repeat
    error "Skydive Start Voice unavailable. Check setup and Accessibility."
end tell
'''


def start_voice():
    app = Path.home() / '.codex/skydive/Skydive.app'
    target = [str(app)] if app.is_dir() else ['-b', 'com.openai.sky.dive']
    subprocess.run(['/usr/bin/open', *target], check=True, timeout=10)
    subprocess.run(['/usr/bin/osascript', '-e', VOICE], check=True, timeout=10)


class Wake:
    def __init__(self, cooldown):
        self.cooldown = cooldown
        self.ready = 0

    def accept(self, text, now):
        if now < self.ready or text not in ('hey skydive', 'hey sky dive'):
            return
        self.ready = now + self.cooldown
        try:
            start_voice()
        except (OSError, subprocess.SubprocessError) as error:
            print(f'Could not start Skydive voice: {error}', file=sys.stderr)


def make_recognizer(vosk):
    # Include competing phrases so unrelated speech can be rejected.
    grammar = ['hey skydive', 'hey sky dive', 'hey computer', 'hey aside', 'please', '[unk]']
    return vosk.KaldiRecognizer(vosk.Model(str(MODEL)), 16000, json.dumps(grammar))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--device')
    parser.add_argument('--cooldown', type=float, default=4)
    parser.add_argument('--quiet', action='store_true')
    args = parser.parse_args()
    if not MODEL.is_dir():
        parser.error('Install the Skydive speech model first (see README).')
    import sounddevice as sd
    import vosk

    vosk.SetLogLevel(-1)
    recognizer = make_recognizer(vosk)
    wake = Wake(args.cooldown)
    with sd.RawInputStream(device=args.device, samplerate=16000, channels=1,
                           dtype='int16') as stream:
        if not args.quiet:
            print('Listening for Hey Skydive. Ctrl+C stops listening.')
        while True:
            data, overflow = stream.read(1600)
            if overflow:
                recognizer.Reset()
                continue
            if recognizer.AcceptWaveform(bytes(data)):
                wake.accept(json.loads(recognizer.Result())['text'], time.monotonic())


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
