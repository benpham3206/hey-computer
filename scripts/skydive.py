"""Local macOS listener for installed apps and Skydive voice."""
import argparse
from collections import deque
import json
import os
import plistlib
import re
import unicodedata
from pathlib import Path
import subprocess
import sys
import time
from xml.parsers.expat import ExpatError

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


ROOTS = (Path('/Applications'), Path.home() / 'Applications', Path('/System/Applications'),
         Path('/System/Library/CoreServices/Applications'), Path('/Network/Applications'))
FINDER = Path('/System/Library/CoreServices/Finder.app')
VOICE_PHRASES = ('hey skydive', 'hey sky dive')
DIGITS = 'zero one two three four five six seven eight nine'.split()


def bundles(roots):
    for root in roots:
        for parent, folders, _ in os.walk(root):
            for name in folders.copy():
                if name.lower().endswith('.app'):
                    folders.remove(name)  # Never index nested helpers.
                    path = Path(parent) / name
                    if (path / 'Contents').is_dir():
                        yield path


def spoken(name):
    name = unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode()
    name = name.replace('&', ' and ').replace('+', ' plus ')
    for word in re.findall('[a-zA-Z]+|[0-9]', name):
        if word.isdigit():
            yield DIGITS[int(word)]
        elif word.isupper():
            yield from word.lower()
        else:
            yield word.lower()


# Pronunciations for product names missing from Vosk's English vocabulary.
PRONUNCIATIONS = {
    'grok': 'grog', 'xcode': 'x code', 'raycast': 'ray cast', 'tailscale': 'tail scale',
    'hammerspoon': 'hammer spoon', 'antigravity': 'anti gravity', 'automator': 'auto mater',
    'uninstaller': 'un installer', 'clapwake': 'clap wake', 'menubar': 'menu bar',
    'roblox': 'rob locks', 'stickies': 'stick ease', 'grapher': 'graph her',
    'whatsapp': 'whats app', 'kerbal': 'curb all', 'mindustry': 'mine industry',
    'notability': 'note ability', 'itsycal': 'it see cal', 'focusrite': 'focus right',
    'logioptionsplus': 'lodge e options plus', 'logi': 'lodge e', 'cua': 'q a',
    'factorio': 'factor e o', 'epson': 'eps on', 'vorssaint': 'for saint',
}


def app_names(paths, known=None):
    choices = {}
    for path in paths:
        target = path.resolve()
        name = path.stem
        split = re.sub(r'(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])', ' ', name)
        variants = (name, split, name.lower())
        if name.casefold() == 'google chrome':
            variants += ('chrome',)
        elif name.casefold() == 'chatgpt':
            variants += ('chat u p t', 'chat gee pee tee')
        for variant in variants:
            words = list(spoken(variant))
            if not words:
                continue
            phrases = {' '.join(words), ' '.join(PRONUNCIATIONS.get(w, w) for w in words)}
            if known and not all(map(known, words)):
                phrases.add(' '.join(w if known(w) else ' '.join(w) for w in words))
            for phrase in phrases:
                key = without_hesitations('hey ' + phrase)
                if key != 'hey':
                    choices.setdefault(key, {})[target] = path
    # Prefer an exact stable app name over the optional beta alias.
    for key, candidates in list(choices.items()):
        if key.endswith(' beta') and all(p.stem.lower().endswith(' (beta)') for p in candidates.values()):
            choices.setdefault(key.removesuffix(' beta'), candidates)
    return {key: next(iter(paths.values())) for key, paths in choices.items()
            if len(paths) == 1 and key not in VOICE_PHRASES}


def installed_apps(model):
    apps = app_names(bundles(ROOTS), lambda w: model.vosk_model_find_word(w) >= 0)
    apps['hey finder'] = FINDER
    return apps


BROWSER_IDS = {
    'com.apple.Safari', 'com.apple.SafariTechnologyPreview',
    'com.google.Chrome', 'com.google.Chrome.beta', 'com.google.Chrome.canary',
    'org.mozilla.firefox', 'org.mozilla.firefoxdeveloperedition', 'org.mozilla.nightly',
    'com.microsoft.edgemac', 'com.brave.Browser', 'com.brave.Browser.beta',
    'company.thebrowser.Browser', 'company.thebrowser.dia', 'com.vivaldi.Vivaldi',
    'com.operasoftware.Opera', 'com.kagi.kagimacOS', 'org.mozilla.firefox.zen',
}


def browser_apps(apps):
    paths = set()
    for path in set(apps.values()):
        try:
            with (path / 'Contents/Info.plist').open('rb') as file:
                identifier = plistlib.load(file).get('CFBundleIdentifier')
        except (OSError, ValueError, TypeError, AttributeError, plistlib.InvalidFileException, ExpatError):
            continue
        if isinstance(identifier, str) and identifier in BROWSER_IDS:
            paths.add(path)
    return {name: path for name, path in apps.items() if path in paths}


MISSION_CONTROL_PHRASE = 'hey computer show all tabs'
MISSION_CONTROL = Path('/System/Applications/Mission Control.app')
WEBSITE_PREFIX = 'hey computer go to '
BROWSER_CHAIN = re.compile(r'hey computer open (.+?) then go to(?: (.*))?')
WEBSITE_TAIL_BLOCKS = 9
ACTIONS = ('open', 'close', 'minimize', 'hide')
FILLERS = ('um', 'uh', 'ah', 'uhm', 'uhh', 'ahh', 'umm')
HESITATION = re.compile(r'(?:u+h*m+|u+h+|a+h+)')


def without_hesitations(text):
    return ' '.join(word for word in text.split() if not HESITATION.fullmatch(word))


def website_phrase(text):
    words = iter(text.split())
    prefix = []
    for word in words:
        if not HESITATION.fullmatch(word):
            prefix.append(word)
            if prefix[-2:] == ['go', 'to']:
                break
    return ' '.join((*prefix, *words))


def website_request(phrase):
    if phrase.startswith(WEBSITE_PREFIX):
        return '', phrase.removeprefix(WEBSITE_PREFIX)
    match = BROWSER_CHAIN.fullmatch(phrase)
    if match:
        return 'hey ' + match[1], match[2] or ''
    return None


def website_url(words):
    if words.removesuffix(' dot com') in ('youtube', 'you tube', 'u tube', 'y o u t u b e'):
        return 'https://youtube.com'
    labels = [[]]
    for word in words.replace('.', ' dot ').split():
        if word == 'dot':
            labels.append([])
        elif word in ('dash', 'hyphen'):
            labels[-1].append('-')
        elif word in DIGITS:
            labels[-1].append(str(DIGITS.index(word)))
        elif re.fullmatch(r'[a-z0-9]+', word):
            labels[-1].append(word)
        else:
            return None
    parts = [''.join(label) for label in labels]
    host = '.'.join(parts)
    if (len(parts) < 2 or len(host) > 253 or not re.fullmatch(r'[a-z]{2,63}', parts[-1])
            or any(not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', part) for part in parts)
            or any(sum(len(word) > 1 for word in segment.split()) > 1
                   for label in labels for segment in ' '.join(label).split('-'))):
        return None
    return 'https://' + host


class Wake:
    def __init__(self, cooldown, apps=None, browsers=None):
        self.apps = apps or {}
        self.browsers = browsers or {}
        self.cooldown = cooldown
        self.ready = 0

    def accept(self, text, now):
        # Keep unknown tokens and negations. Only remove whole hesitation sounds.
        site = website_phrase(text)
        request = website_request(site)
        if request is not None:
            name, domain = request
            app = self.browsers.get(name)
            url = website_url(domain)
            if url and (not name or app) and now >= self.ready and site not in self.apps:
                self.ready = now + self.cooldown
                command = ['/usr/bin/open']
                if app:
                    command.extend(['-a', str(app)])
                try:
                    subprocess.run([*command, url], check=True, timeout=10)
                except (OSError, subprocess.SubprocessError) as error:
                    print(f'Could not open website: {error}', file=sys.stderr)
            return
        text = without_hesitations(text)
        verb = 'open'
        mission_control = text == MISSION_CONTROL_PHRASE
        if text.startswith('hey computer ') and text in self.apps:
            return  # An installed app has the same name as this command.
        if text.startswith('hey computer ') and not mission_control:
            verb, _, name = text.removeprefix('hey computer ').partition(' ')
            if verb not in ACTIONS or not name:
                return
            text = 'hey ' + name
        app = MISSION_CONTROL if mission_control else self.apps.get(text)
        if now < self.ready or (text not in VOICE_PHRASES and app is None):
            return
        self.ready = now + self.cooldown
        try:
            if verb != 'open':
                target = ('com.openai.sky.dive' if text in VOICE_PHRASES
                          else str(app.resolve()))
                script = Path(__file__).with_name('window_action.js')
                subprocess.run(['/usr/bin/osascript', '-l', 'JavaScript', str(script),
                                verb, target], check=True, timeout=10)
            elif text in VOICE_PHRASES:
                start_voice()
            else:
                subprocess.run(['/usr/bin/open', str(app)], check=True, timeout=10)
        except (OSError, subprocess.SubprocessError) as error:
            print(f'Wake action failed: {error}', file=sys.stderr)


def build_confirmation():
    source = Path(__file__).with_name('wake_confirmation.swift')
    binary = MODEL.parent / 'wake-confirmation'
    if not binary.exists() or binary.stat().st_mtime < source.stat().st_mtime:
        try:
            subprocess.run(['/usr/bin/swiftc', str(source), '-o', str(binary)],
                           check=True, timeout=60)
        except (OSError, subprocess.SubprocessError) as error:
            print(f'Wake banner build failed: {error}', file=sys.stderr)
            return None
    return binary


class WakeConfirmation:
    def __init__(self, executable):
        self.executable = executable
        self.shown = False
        self.banner = None
        self.last_message = None

    def observe(self, text, *, final=False):
        words = without_hesitations(text).split()
        if words[:2] == ['hey', 'computer']:
            self.shown = True
            request = ' '.join(words[2:])
            if request in ('open chat u p t', 'open chat g p t', 'open chat gee pee tee'):
                request = 'open ChatGPT'
            site = website_request(website_phrase(text))
            if site:
                name, domain = site
                url = website_url(domain)
                if url:
                    request = 'go to ' + url.removeprefix('https://')
                    if name:
                        request = f"open {name.removeprefix('hey ')} then {request}"
            self.send(request.replace('[unk]', '…'), final)
        elif self.shown:
            self.send(None, True)
            self.shown = False
        if final:
            self.shown = False

    def send(self, request, final):
        if not self.executable:
            return
        message = (json.dumps({'request': request[:100] if request is not None else None,
                               'final': final}, ensure_ascii=False) + '\n').encode()
        try:
            if self.banner is None or self.banner.poll() is not None:
                if request is None:
                    return
                self.last_message = None
                self.banner = subprocess.Popen([str(self.executable)], stdin=subprocess.PIPE,
                                               bufsize=0)
                os.set_blocking(self.banner.stdin.fileno(), False)
            if message != self.last_message or final:
                if self.banner.stdin.write(message) == len(message):
                    self.last_message = None if final else message
        except BlockingIOError:
            pass
        except OSError as error:
            print(f'Wake confirmation failed: {error}', file=sys.stderr)


def make_recognizer(vosk, model, apps, browsers=None):
    # Vosk silently drops unknown words. Never turn a long name into a shorter command.
    # Common greetings and near misses must have somewhere to go besides an app.
    grammar = [*FILLERS, 'hey computer', 'please', '[unk]', 'hey rock bot',
               'hey there', 'hey you', 'hey guys', 'hey how are you', 'hey everyone',
               'hey man', 'hey what is up', 'hey can you', 'hey google', 'hey alexa',
               'hey computer clothes shopping', 'hey computer do not close',
               "hey computer don't close", 'hey computer never close']
    grammar.extend((MISSION_CONTROL_PHRASE, 'hey computer show tabs',
                    'hey computer do not show all tabs', "hey computer don't show all tabs"))
    for filler in ('um', 'uh', 'ah'):
        grammar.append(f'hey computer {filler} show all tabs')
    domains = ('example dot com', 'website dot com', 'google dot com', 'apple dot com',
               'wikipedia dot org', 'github dot com', 'youtube', 'youtube dot com',
               'you tube', 'you tube dot com', 'u tube', 'u tube dot com', 'y o u t u b e dot com')
    grammar.extend(WEBSITE_PREFIX + domain for domain in domains)
    for phrase in sorted(browsers or {}):
        name = phrase.removeprefix('hey ')
        if all(model.vosk_model_find_word(w) >= 0 for w in name.split()):
            chain = f'hey computer open {name} then go to '
            grammar.extend(chain + domain for domain in (*domains, '[unk]'))
            grammar.append(chain.strip())
            grammar.append(f"hey computer don't open {name} then go to [unk]")
            grammar.append(f"hey computer open {name} don't go to [unk]")
    grammar.extend(('hey computer go to [unk]', 'hey computer do not go to [unk]',
                    "hey computer don't go to [unk]"))
    for filler in FILLERS:
        grammar.extend((f'{filler} hey computer', f'hey {filler} computer'))
    for phrase in (*VOICE_PHRASES, *sorted(apps)):
        if all(model.vosk_model_find_word(w) >= 0 for w in phrase.split()):
            grammar.append(phrase)
            name = phrase.removeprefix('hey ')
            grammar.extend(f'hey computer {verb} {name}' for verb in ACTIONS)
            for filler in ('um', 'uh', 'ah'):
                grammar.extend((f'hey {filler} {name}', f'{filler} {phrase}'))
                for verb in ACTIONS:
                    grammar.extend((f'hey computer {filler} {verb} {name}',
                                    f'hey computer {verb} {filler} {name}'))
    return vosk.KaldiRecognizer(model, 16000, json.dumps(grammar))


def recognize_website(vosk, model, chunks, gated_phrase, browsers=None):
    # Decode the same audio with the full vocabulary only after the wake grammar
    # detects the website command. Require the complete request in both passes.
    recognizer = vosk.KaldiRecognizer(model, 16000)
    phrases = []
    for chunk in chunks:
        if recognizer.AcceptWaveform(chunk):
            phrases.append(json.loads(recognizer.Result())['text'])
    phrases.append(json.loads(recognizer.FinalResult())['text'])
    phrase = website_phrase(' '.join(phrases))
    if phrase.startswith('the computer '):
        phrase = 'hey ' + phrase.removeprefix('the ')
    gated = website_request(gated_phrase)
    decoded = website_request(phrase)
    if not gated or not decoded:
        return ''
    gated_name, gated_domain = gated
    decoded_name, decoded_domain = decoded
    if gated_name or decoded_name:
        browsers = browsers or {}
        if gated_name not in browsers or browsers[gated_name] != browsers.get(decoded_name):
            return ''
    # The general English model sometimes hears GitHub as "get half".
    if gated_domain == 'github dot com' and decoded_domain == 'get half dot com':
        return gated_phrase
    gated_url = website_url(gated_domain)
    if gated_url:
        if gated_url != website_url(decoded_domain):
            return ''
    elif ('[unk]' not in gated_domain.split()
          or set(gated_domain.split()) & {'then', "don't", 'not', 'never', 'please', 'slash'}):
        return ''
    return phrase


def listener_lock():
    import fcntl
    path = MODEL.parent / 'skydive.lock'
    handle = path.open('a')
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        raise SystemExit('Another Hey Skydive listener is running.')
    return handle


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--background', action='store_true')
    parser.add_argument('--device')
    parser.add_argument('--cooldown', type=float, default=4)
    parser.add_argument('--quiet', action='store_true')
    args = parser.parse_args()
    if not MODEL.is_dir():
        parser.error('Install the Skydive speech model first (see README).')
    with listener_lock():
        listen(args)


def listen(args):
    import sounddevice as sd
    import vosk

    vosk.SetLogLevel(-1)
    model = vosk.Model(str(MODEL))
    apps = installed_apps(model)
    browsers = browser_apps(apps)
    recognizer = make_recognizer(vosk, model, apps, browsers)
    wake = Wake(args.cooldown, apps, browsers)
    confirmation = WakeConfirmation(build_confirmation())
    with sd.RawInputStream(device=args.device, samplerate=16000, channels=1,
                           dtype='int16') as stream:
        if args.background:
            print(f'Listener PID {os.getpid()} opened the microphone.')
            print(f'Indexed {len(set(apps.values()))} apps. Skydive voice enabled.')
        elif not args.quiet:
            print('Listening for Hey + app name or Hey computer + action + app name. Ctrl+C stops listening.')
        blocks = 0
        # At most twelve seconds of audio, held only in memory.
        utterance = deque(maxlen=120)
        website = None
        while True:
            data, overflow = stream.read(1600)
            if overflow:
                recognizer.Reset()
                utterance.clear()
                website = None
                confirmation.observe('', final=True)
                continue
            if args.background and blocks >= 0:
                blocks += 1
                if any(bytes(data)):
                    print('Microphone signal detected.')
                    blocks = -1
                elif blocks == 30:
                    print('Silent input. Check Microphone access for Python and the input device.')
            chunk = bytes(data)
            utterance.append(chunk)
            if website is not None:
                gated, blocks_left = website
                if blocks_left > 1:
                    website = gated, blocks_left - 1
                else:
                    phrase = recognize_website(vosk, model, utterance, gated, browsers)
                    confirmation.observe(phrase, final=True)
                    wake.accept(phrase, time.monotonic())
                    website = None
                    utterance.clear()
                    recognizer.Reset()
                continue
            if recognizer.AcceptWaveform(chunk):
                phrase = json.loads(recognizer.Result())['text']
                normalized = website_phrase(phrase)
                if website_request(normalized) is not None:
                    confirmation.observe(phrase)
                    website = normalized, WEBSITE_TAIL_BLOCKS
                    continue
                confirmation.observe(phrase, final=True)
                utterance.clear()
                wake.accept(phrase, time.monotonic())
            else:
                confirmation.observe(json.loads(recognizer.PartialResult())['partial'])


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
