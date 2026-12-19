import unittest
from unittest.mock import patch
from scripts.skydive import Wake


class WakeTests(unittest.TestCase):
    @patch('scripts.skydive.start_voice')
    def test_only_complete_skydive_wakes(self, start):
        wake = Wake(4)
        for text in ('hey computer', 'hey aside', 'hey grok bot', 'skydive',
                     'hey', 'hey skydive please', '[unk] hey skydive'):
            wake.accept(text, 10)
        start.assert_not_called()
        wake.accept('hey skydive', 11)
        wake.accept('hey sky dive', 12)
        start.assert_called_once_with()
        wake.accept('hey sky dive', 15)
        self.assertEqual(start.call_count, 2)

    @patch('scripts.skydive.start_voice', side_effect=[OSError('unavailable'), None])
    def test_can_retry_after_error(self, start):
        wake = Wake(4)
        wake.accept('hey skydive', 0)
        wake.accept('hey skydive', 5)
        self.assertEqual(start.call_count, 2)

    @patch('scripts.skydive.subprocess.run')
    def test_action(self, run):
        from scripts import skydive
        skydive.start_voice()
        launch, action = run.call_args_list
        self.assertEqual(launch.args[0][0], '/usr/bin/open')
        self.assertTrue(launch.args[0][-1].endswith(('Skydive.app', 'com.openai.sky.dive')))
        self.assertIn('click menu item "Start Voice"', action.args[0][-1])

    def test_local_speech(self):
        import json
        import subprocess
        import sys
        import tempfile
        import wave
        from scripts import skydive
        if sys.platform != 'darwin' or not skydive.MODEL.is_dir():
            self.skipTest('Needs macOS and the local Skydive model')
        import vosk
        vosk.SetLogLevel(-1)
        model = vosk.Model(str(skydive.MODEL))
        expected = {
            'Hey Finder': skydive.FINDER,
            'Hey computer open Chat G P T': skydive.Path('/Applications/ChatGPT.app'),
            'Hey computer, show all tabs': skydive.MISSION_CONTROL,
            'Hey um Finder': skydive.FINDER,
            'Hey computer, um, open T3 Code': skydive.Path('/Applications/T3 Code (Beta).app'),
            'Hey computer, open Finder': skydive.FINDER,
            'Hey Aside': skydive.Path('/Applications/Aside.app'),
            'Hey Grok Bot': skydive.Path('/Applications/Grok Bot.app'),
            'Hey T3 Code': skydive.Path('/Applications/T3 Code (Beta).app'),
            'Hey computer, open T3 Code': skydive.Path('/Applications/T3 Code (Beta).app'),
        }
        controls = {f'Hey computer, {verb} T3 Code': verb for verb in ('close', 'hide', 'minimize')}
        controls['Hey computer ah hide T3 Code'] = 'hide'
        controls['Hey computer uh minimize T3 Code'] = 'minimize'
        apps = skydive.app_names(set(expected.values()) | {skydive.Path('/Applications/Sharing.app')})
        recognizer = skydive.make_recognizer(vosk, model, apps)
        with tempfile.TemporaryDirectory() as folder:
            path = folder + '/speech.wav'
            for phrase in ('Hey Skydive', *expected, *controls, 'Hey computer', 'Hey Skydive please',
                           'Hey computer clothes shopping', "Hey computer don't close Finder",
                           'Hey computer um close', 'Hey computer uh do not close Finder',
                           'Hey computer do not show all tabs',
                           'Skydive', 'Hey there'):
                subprocess.run(['say', '-v', 'Samantha', '-o', path, '--data-format=LEI16@16000',
                                phrase], check=True, timeout=10)
                with wave.open(path) as audio:
                    data = audio.readframes(audio.getnframes()) + bytes(64000)
                with patch.object(skydive, 'start_voice') as start, patch.object(subprocess, 'run') as run:
                    wake = Wake(4, apps)
                    for i in range(0, len(data), 3200):
                        if recognizer.AcceptWaveform(data[i:i+3200]):
                            wake.accept(json.loads(recognizer.Result())['text'], i / 32000)
                    self.assertEqual(start.call_count, int(phrase == 'Hey Skydive'), phrase)

                    if phrase in controls:
                        run.assert_called_once()
                        self.assertEqual(run.call_args.args[0][-2:],
                                         [controls[phrase], str(expected['Hey T3 Code'].resolve())])
                    elif phrase in expected:
                        expected_app = expected[phrase]
                        run.assert_called_once_with(['/usr/bin/open', str(expected_app)], check=True, timeout=10)
                    else:
                        run.assert_not_called()

    def test_website_speech(self):
        import json
        import subprocess
        import sys
        import tempfile
        import wave
        from scripts import skydive as s
        if sys.platform != 'darwin' or not s.MODEL.is_dir():
            self.skipTest('Needs macOS and the local speech model')
        import vosk
        vosk.SetLogLevel(-1)
        model = vosk.Model(str(s.MODEL))
        apps = s.installed_apps(model)
        chrome = s.Path('/Applications/Google Chrome.app')
        apps.update({'hey chrome': chrome, 'hey google chrome': chrome})
        browsers = s.browser_apps(apps)
        browsers.update({'hey chrome': chrome, 'hey google chrome': chrome})
        with tempfile.TemporaryDirectory() as folder:
            path = folder + '/website.wav'
            for phrase, expected in (
                ('Hey computer, go to example dot com', 'https://example.com'),
                ('Hey computer go to x y z dot net', 'https://xyz.net'),
                ('Hey computer go to news dot y combinator dot com', 'https://news.ycombinator.com'),
                ('Hey computer do not go to example dot com', None),
                ('Hey computer go to YouTube', 'https://youtube.com'),
                ('Hey computer open Chrome then go to YouTube', 'chrome'),
                ('Hey computer open Google Chrome then go to YouTube dot com', 'chrome'),
                ('Hey computer open Chrome then go to you too', None),
                ('Hey computer open Chrome then go to', None),
            ):
                subprocess.run(['say', '-v', 'Samantha', '-o', path,
                                '--data-format=LEI16@16000', phrase], check=True, timeout=10)
                with wave.open(path) as audio:
                    data = audio.readframes(audio.getnframes()) + bytes(48000)
                recognizer = s.make_recognizer(vosk, model, apps, browsers)
                chunks = []
                with patch.object(subprocess, 'run') as run:
                    wake = Wake(4, apps, browsers)
                    for offset in range(0, len(data), 3200):
                        chunk = data[offset:offset + 3200]
                        chunks.append(chunk)
                        if recognizer.AcceptWaveform(chunk):
                            text = json.loads(recognizer.Result())['text']
                            if s.website_request(s.website_phrase(text)) is not None:
                                end = offset + 3200 * (1 + s.WEBSITE_TAIL_BLOCKS)
                                chunks.extend(data[i:i + 3200] for i in range(offset + 3200, end, 3200))
                                wake.accept(s.recognize_website(vosk, model, chunks, text, browsers), 0)
                                break
                            chunks.clear()
                    if expected == 'chrome':
                        run.assert_called_once_with(['/usr/bin/open', '-a', str(chrome), 'https://youtube.com'],
                                                    check=True, timeout=10)
                    elif expected:
                        run.assert_called_once_with(['/usr/bin/open', expected], check=True, timeout=10)
                    else:
                        run.assert_not_called()
