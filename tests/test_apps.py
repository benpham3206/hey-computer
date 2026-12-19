import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts import skydive as s


class AppTests(unittest.TestCase):
    def test_discovery(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            app = root / 'Utilities/ExampleTool.app'
            (app / 'Contents/Helpers/Secret.app/Contents').mkdir(parents=True)
            (root / 'Bogus.app').mkdir()
            self.assertEqual(list(s.bundles([root])), [app])

    @patch.object(s, 'start_voice')
    @patch.object(s.subprocess, 'run')
    def test_route(self, run, voice):
        finder = Path('/System/Library/CoreServices/Finder.app')
        apps = s.app_names([finder, Path('/Applications/Grok Bot.app'),
                            Path('/Applications/Skydive.app'), Path('/Applications/Aside.app'),
                            Path('/Applications/ExampleTool.app')])
        wake = s.Wake(4, apps)
        for text in ['finder', 'hey', 'hey grok', 'hey finder please', 'hey [unk]',
                     'hey finder; say hi', 'hey unknown', 'hey sky']:
            wake.accept(text, 10)
        run.assert_not_called()
        for i, (text, path) in enumerate([('finder', finder), ('grok bot', '/Applications/Grok Bot.app'),
                                          ('aside', '/Applications/Aside.app'),
                                          ('example tool', '/Applications/ExampleTool.app')]):
            wake.accept('hey ' + text, 10 + i * 5)
            run.assert_called_with(['/usr/bin/open', str(path)], check=True, timeout=10)
        wake.accept('hey skydive', 26)
        voice.assert_not_called()
        wake.accept('hey skydive', 30)
        voice.assert_called_once_with()
        self.assertEqual(run.call_count, 4)

    def test_ambiguity(self):
        apps = s.app_names([Path('/Applications/Note.app'), Path('/Users/u/Applications/Note.app')])
        self.assertNotIn('hey note', apps)

    def test_spelling_and_compound_names(self):
        app = Path('/Applications/Zyzz Tool.app')
        names = s.app_names([app], lambda word: word == 'tool')
        self.assertEqual(names['hey z y z z tool'], app)
        self.assertNotIn('hey tool', names)

    def test_reserved_names(self):
        with patch.object(s, 'bundles', return_value=[Path('/Applications/Finder.app'),
                                                      Path('/Applications/Sky Dive.app')]):
            from unittest.mock import Mock
            model = Mock()
            model.vosk_model_find_word.return_value = 1
            apps = s.installed_apps(model)
            self.assertEqual(apps['hey finder'], s.FINDER)
            self.assertNotIn('hey sky dive', apps)

    def test_duplicate_symlink_is_one_app(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            app = root / 'System/Feedback Assistant.app'
            app.mkdir(parents=True)
            alias = root / app.name
            alias.symlink_to(app)
            names = s.app_names([app, alias])
            self.assertEqual(names['hey feedback assistant'].resolve(), app.resolve())

    @patch.object(s, 'start_voice')
    @patch.object(s.subprocess, 'run')
    def test_computer_open_and_beta_alias(self, run, voice):
        beta = Path('/Applications/T3 Code (Beta).app')
        apps = s.app_names([beta, s.FINDER])
        wake = s.Wake(4, apps)
        for text in ('hey computer', 'hey computer open', 'open finder',
                     'hey computer finder', 'hey computer open finder please'):
            wake.accept(text, 0)
        run.assert_not_called()
        for i, text in enumerate(('hey t three code', 'hey computer open t three code',
                                  'hey t three code beta', 'hey computer open finder')):
            wake.accept(text, i * 5)
            target = s.FINDER if i == 3 else beta
            run.assert_called_with(['/usr/bin/open', str(target)], check=True, timeout=10)
        self.assertEqual(run.call_count, 4)
        wake.accept('hey computer open skydive', 20)
        voice.assert_called_once_with()

    def test_stable_app_owns_short_name(self):
        stable = Path('/Applications/T3 Code.app')
        beta = Path('/Applications/T3 Code (Beta).app')
        apps = s.app_names([stable, beta])
        self.assertEqual(apps['hey t three code'], stable)
        self.assertEqual(apps['hey t three code beta'], beta)

    @patch.object(s, 'start_voice')
    @patch.object(s.subprocess, 'run')
    def test_running_app_actions(self, run, voice):
        beta = Path('/Applications/T3 Code (Beta).app')
        wake = s.Wake(4, s.app_names([beta, s.FINDER]))
        for phrase in ('close finder', 'hey close finder', 'hey computer close',
                       'hey computer hide finder please', 'hey computer minimize unknown'):
            wake.accept(phrase, 0)
        run.assert_not_called()
        for i, verb in enumerate(('close', 'hide', 'minimize')):
            wake.accept(f'hey computer {verb} t three code', 5*i)
            self.assertEqual(run.call_args.args[0][-2:], [verb, str(beta.resolve())])
        wake.accept('hey computer close skydive', 15)
        voice.assert_not_called()
        self.assertEqual(run.call_args.args[0][-2:], ['close', 'com.openai.sky.dive'])
        self.assertEqual(run.call_count, 4)

    @patch.object(s.subprocess, 'run')
    def test_command_name_collision(self, run):
        apps = s.app_names([s.FINDER, Path('/Applications/Computer Close Finder.app')])
        s.Wake(4, apps).accept('hey computer close finder', 0)
        run.assert_not_called()

    @patch.object(s, 'start_voice')
    @patch.object(s.subprocess, 'run')
    def test_hesitations_only(self, run, voice):
        beta = Path('/Applications/T3 Code (Beta).app')
        wake = s.Wake(4, s.app_names([beta, s.FINDER]))
        for phrase in ('um hey uh', 'hey computer um close ah', 'hey uh computer do not close finder',
                       'hey computer uh close [unk] finder', 'hey ah close finder',
                       'hey umm computer never hide finder', 'hey computer uh close finder please'):
            wake.accept(phrase, 0)
        run.assert_not_called()
        wake.accept('um hey uhh computer ah open umm t three uh code ahh', 1)
        run.assert_called_once_with(['/usr/bin/open', str(beta)], check=True, timeout=10)
        wake.accept('hey uh finder', 2)
        self.assertEqual(run.call_count, 1)
        wake.accept('hey uh uh sky ah dive', 5)
        voice.assert_called_once_with()
        for i, verb in enumerate(('close', 'hide', 'minimize')):
            wake.accept(f'hey computer uhmm {verb} uhhh finder', 10 + i * 5)
            self.assertEqual(run.call_args.args[0][-2:], [verb, str(s.FINDER)])

    @patch.object(s.subprocess, 'run')
    def test_hesitation_cannot_bypass_collision(self, run):
        apps = s.app_names([s.FINDER, Path('/Applications/Computer Uh Close Finder.app')])
        s.Wake(4, apps).accept('hey computer uh close finder', 0)
        run.assert_not_called()

    @patch.object(s.os, 'set_blocking')
    @patch.object(s.subprocess, 'Popen')
    def test_confirmation_streams_request(self, show, set_blocking):
        import json
        confirmation = s.WakeConfirmation('/example/banner')
        show.return_value.poll.return_value = None
        show.return_value.stdin.write.side_effect = len
        for phrase in ('hey', 'say hey computer', 'hey finder', ''):
            confirmation.observe(phrase, final=True)
        show.assert_not_called()
        confirmation.observe('hey uh computer')
        confirmation.observe('hey computer open')
        confirmation.observe('hey computer open')
        confirmation.observe('hey computer open finder', final=True)
        confirmation.observe('hey computer go to example dot com', final=True)
        confirmation.observe('hey computer close finder')
        confirmation.observe('', final=True)
        show.assert_called_once()
        output = show.return_value.stdin.write.call_args_list
        self.assertEqual([json.loads(call.args[0]) for call in output], [
            {'request': '', 'final': False},
            {'request': 'open', 'final': False},
            {'request': 'open finder', 'final': True},
            {'request': 'go to example.com', 'final': True},
            {'request': 'close finder', 'final': False},
            {'request': None, 'final': True},
        ])

    @patch.object(s.subprocess, 'run')
    def test_go_to_website(self, run):
        wake = s.Wake(4)
        for phrase in ('go to example dot com', 'hey computer go to',
                       'hey computer go to localhost', 'hey computer go to example dot com slash login',
                       'hey computer go to example dot c0m', 'hey computer go to file:///tmp',
                       'hey computer do not go to example dot com', 'hey computer go to [unk] dot com',
                       'hey computer go to one two seven dot zero dot zero dot one'):
            wake.accept(phrase, 0)
        run.assert_not_called()
        for now, phrase, domain in (
            (0, 'hey computer uh go to example dot com', 'example.com'),
            (5, 'hey computer go to docs dot python dot org', 'docs.python.org'),
            (10, 'hey computer go to a b c dash one dot net', 'abc-1.net'),
            (15, 'hey computer go to my dash site dot com', 'my-site.com'),
            (20, 'hey computer go to example dot ah dot com', 'example.ah.com'),
        ):
            wake.accept(phrase, now)
            run.assert_called_with(['/usr/bin/open', 'https://' + domain], check=True, timeout=10)
        self.assertEqual(run.call_count, 5)

    def test_website_disagreement(self):
        from unittest.mock import Mock
        vosk = Mock()
        decoder = vosk.KaldiRecognizer.return_value
        decoder.AcceptWaveform.return_value = False
        decoder.FinalResult.return_value = '{"text": "the computer go to apple dot com"}'
        phrase = s.recognize_website(vosk, None, [b'audio'], 'hey computer go to google dot com')
        self.assertEqual(phrase, '')

    @patch.object(s.subprocess, 'run')
    def test_show_all_tabs(self, run):
        wake = s.Wake(4)
        for phrase in ('show all tabs', 'hey show all tabs', 'hey computer show tabs',
                       'hey computer do not show all tabs', 'hey computer show all tabs please'):
            wake.accept(phrase, 0)
        run.assert_not_called()
        wake.accept('hey computer uh show all tabs', 0)
        wake.accept('hey computer show all tabs', 1)
        run.assert_called_once_with(
            ['/usr/bin/open', '/System/Applications/Mission Control.app'], check=True, timeout=10)

    @patch.object(s.subprocess, 'run')
    def test_open_browser_then_go_to(self, run):
        chrome = Path('/Applications/Google Chrome.app')
        apps = s.app_names([chrome, s.FINDER])
        browsers = {name: path for name, path in apps.items() if path == chrome}
        wake = s.Wake(4, apps, browsers)
        for phrase in ('hey computer open chrome then go to', 'hey computer open finder then go to youtube dot com',
                       'hey computer do not open chrome then go to youtube dot com',
                       'hey computer open chrome then go to youtube dot com then close chrome'):
            wake.accept(phrase, 0)
        run.assert_not_called()
        wake.accept('hey computer open chrome then go to youtube dot com', 0)
        wake.accept('hey computer open google chrome then go to youtube dot com', 5)
        self.assertEqual(run.call_count, 2)
        for call in run.call_args_list:
            self.assertEqual(call.args[0], ['/usr/bin/open', '-a', str(chrome), 'https://youtube.com'])

    def test_browser_discovery_ignores_invalid_plists(self):
        import plistlib
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            broken = root / 'Broken.app'
            chrome = root / 'Google Chrome.app'
            other = root / 'T3 Code.app'
            for app in (broken, chrome, other):
                (app / 'Contents').mkdir(parents=True)
            (broken / 'Contents/Info.plist').write_bytes(b'<?xml version="1.0"?><')
            (chrome / 'Contents/Info.plist').write_bytes(plistlib.dumps({
                'CFBundleIdentifier': 'com.google.Chrome',
            }))
            (other / 'Contents/Info.plist').write_bytes(plistlib.dumps({
                'CFBundleIdentifier': 'com.t3tools.t3code',
                'CFBundleURLTypes': [{'CFBundleURLSchemes': ['http', 'https']}],
            }))
            self.assertEqual(s.browser_apps(s.app_names([broken, chrome, other])),
                             {'hey chrome': chrome, 'hey google chrome': chrome})

    def test_website_fallback_rejects_extra_words(self):
        from unittest.mock import Mock
        vosk = Mock()
        decoder = vosk.KaldiRecognizer.return_value
        decoder.AcceptWaveform.return_value = False
        decoder.FinalResult.return_value = '{"text": "hey computer go to youtube"}'
        for text in ('hey computer go to youtube please', 'hey computer go to [unk] then close'):
            self.assertEqual(s.recognize_website(vosk, None, [b'audio'], text), '')

    @patch.object(s.subprocess, 'run')
    def test_chatgpt_pronunciation_alias(self, run):
        app = Path('/Applications/ChatGPT.app')
        wake = s.Wake(4, s.app_names([app]))
        wake.accept('hey computer open chat u p t', 0)
        wake.accept('hey computer open chat g p t', 5)
        self.assertEqual(run.call_count, 2)
        run.assert_called_with(['/usr/bin/open', str(app)], check=True, timeout=10)

    def test_youtube_needs_more_than_one_sound(self):
        for phrase in ('youtube', 'you tube', 'u tube', 'y o u t u b e dot com'):
            self.assertEqual(s.website_url(phrase), 'https://youtube.com')
        for phrase in ('you', 'u', '[unk]', 'you too'):
            self.assertIsNone(s.website_url(phrase))
