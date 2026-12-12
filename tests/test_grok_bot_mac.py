import contextlib
import io
import itertools
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from tests.test_wake_listener_activation import (
    AudioFrames,
    ImmediateThread,
    SCRIPTS,
    StopLoop,
    WakeModel,
    listener,
    sounddevice,
)

import grok_bot_mac  # noqa: E402  (scripts/ is on sys.path via the import above)


class FakeGrokBot:
    """Answers run_step like the app: controls appear after `loading` failed clicks."""

    def __init__(self, live=False, loading=0, connects=True):
        self.live, self.loading, self.connects = live, loading, connects
        self.clicks = 0

    def run_step(self, step):
        if "expect" in step:
            return self.live
        if self.live:
            return False
        if self.loading:
            self.loading -= 1
            return False
        self.clicks += 1
        self.live = self.connects
        return True


class StartVoiceChatTests(unittest.TestCase):
    def start(self, bot):
        clock = itertools.count()
        with patch.object(grok_bot_mac, "run_step", bot.run_step), patch.object(
            grok_bot_mac, "subprocess", SimpleNamespace(run=lambda *a, **k: None)
        ), patch.object(
            grok_bot_mac, "time", SimpleNamespace(monotonic=lambda: next(clock), sleep=lambda _s: None)
        ):
            return grok_bot_mac.start_voice_chat()

    def test_waits_for_a_cold_start_then_starts_one_chat(self):
        bot = FakeGrokBot(loading=3)
        self.assertTrue(self.start(bot))
        self.assertEqual(1, bot.clicks)

    def test_keeps_a_chat_that_is_already_live(self):
        bot = FakeGrokBot(live=True)
        self.assertTrue(self.start(bot))
        self.assertEqual(0, bot.clicks)

    def test_chat_that_never_connects_fails_without_a_second_click(self):
        bot = FakeGrokBot(connects=False)
        self.assertFalse(self.start(bot))
        self.assertEqual(1, bot.clicks)

    def test_gives_up_when_the_button_never_appears(self):
        self.assertFalse(self.start(FakeGrokBot(loading=10_000)))


class WakeOpensGrokBotTests(unittest.TestCase):
    def test_failed_start_releases_the_listener_and_never_drives_grok_build(self):
        ticks = itertools.count(100.0, 5.0)
        results = iter([False, True])
        events, sounds = [], []

        def forbidden(*_args, **_kwargs):
            raise AssertionError("macOS must not run the Grok Build scripts")

        sounddevice.InputStream = lambda callback, **kw: AudioFrames(callback, (0.0,) * 4, **kw)
        with patch.multiple(
            listener,
            USE_GROK_BOT=True,
            start_voice_chat=lambda: next(results),
            activate_grok=forbidden,
            submit_grok=forbidden,
            play_mp3=sounds.append,
            ensure_model=lambda: SCRIPTS,
            build_model=lambda _path: WakeModel(wake_calls=(2, 4)),
            emit_event=lambda kind, **fields: events.append((kind, fields)),
            threading=SimpleNamespace(Thread=ImmediateThread),
            time=SimpleNamespace(
                time=lambda: next(ticks),
                strftime=lambda _f: "",
                sleep=lambda _s: (_ for _ in ()).throw(StopLoop()),
            ),
        ), contextlib.redirect_stdout(io.StringIO()), contextlib.suppress(StopLoop):
            listener.run(threshold=0.4, cooldown=4.0, device=None, announce=False)

        self.assertEqual(
            [{"ok": False}, {"ok": True}],
            [fields for kind, fields in events if kind == "grok_bot_voice"],
        )
        self.assertEqual([listener.FAILURE_SOUND], sounds)


if __name__ == "__main__":
    unittest.main()
