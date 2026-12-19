import plistlib
import unittest
from unittest.mock import patch
from scripts import skydive_service as service


class ServiceTests(unittest.TestCase):
    def test_login_and_restart(self):
        job = plistlib.loads(plistlib.dumps(service.job()))
        self.assertTrue(job['RunAtLoad'])
        self.assertTrue(job['KeepAlive'])
        self.assertGreaterEqual(job['ThrottleInterval'], 10)
        self.assertEqual(job['ProgramArguments'], [
            str(service.ROOT / '.venv/bin/python'), '-u',
            str(service.ROOT / 'scripts/skydive.py'), '--background'])

    @patch.object(service, 'ctl')
    def test_stop_disables_login_and_removes_job(self, ctl):
        ctl.return_value.returncode = 0
        with patch.object(service, 'PLIST') as plist:
            plist.read_bytes.return_value = b'unrelated'
            with self.assertRaises(SystemExit):
                service.stop()
            ctl.assert_not_called()
            plist.read_bytes.return_value = plistlib.dumps(service.job())
            service.stop()
        self.assertEqual([c.args for c in ctl.call_args_list],
                         [('disable', service.TARGET), ('print', service.TARGET),
                          ('bootout', service.TARGET)])

    @patch.object(service, 'loaded', return_value=False)
    @patch.object(service.subprocess, 'check_output')
    def test_duplicate_listener(self, output, loaded):
        output.return_value = f'python -u {service.ROOT}/scripts/skydive.py --cooldown 4'
        with self.assertRaisesRegex(SystemExit, 'foreground'):
            service.start()

    @patch.object(service, 'status', return_value=0)
    @patch.object(service.time, 'sleep')
    @patch.object(service, 'ctl')
    @patch.object(service.subprocess, 'check_output', return_value='')
    def test_install(self, processes, ctl, sleep, status):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'models/vosk-model-small-en-us-0.15').mkdir(parents=True)
            plist = root / 'agents/listener.plist'
            ctl.return_value.returncode = 1
            with patch.object(service, 'PLIST', plist), patch.object(service, 'ROOT', root), \
                    patch.object(service, 'LOG', root / 'logs/output'), patch.object(service.subprocess, 'run'):
                self.assertEqual(service.start(), 0)
                self.assertEqual(plistlib.loads(plist.read_bytes()), service.job())
                self.assertEqual([c.args for c in ctl.call_args_list], [
                    ('print', service.TARGET), ('enable', service.TARGET),
                    ('bootstrap', service.DOMAIN, str(plist))])

    def test_lock_released_on_exit(self):
        import sys
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from scripts import skydive
        if sys.platform != 'darwin':
            self.skipTest('macOS listener')
        with TemporaryDirectory() as folder, patch.object(skydive, 'MODEL', Path(folder) / 'model'):
            with skydive.listener_lock():
                with self.assertRaises(SystemExit):
                    skydive.listener_lock()
            with skydive.listener_lock():
                pass
