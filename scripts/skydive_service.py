#!/usr/bin/env python3
"""Manage the current user's Hey Skydive login listener."""
import argparse
import os
from pathlib import Path
import plistlib
import subprocess
import time

ROOT = Path(__file__).resolve().parents[1]
LABEL = 'local.heycomputer.skydive'
DOMAIN = f'gui/{os.getuid()}'
TARGET = f'{DOMAIN}/{LABEL}'
PLIST = Path.home() / 'Library/LaunchAgents' / (LABEL + '.plist')
LOG = ROOT / 'logs/skydive-service.log'


def job():
    return dict(Label=LABEL, RunAtLoad=True, KeepAlive=True, ThrottleInterval=15,
                ProgramArguments=[str(ROOT / '.venv/bin/python'), '-u',
                                  str(ROOT / 'scripts/skydive.py'), '--background'],
                StandardOutPath=str(LOG), StandardErrorPath=str(LOG))


def ctl(*args, check=True):
    return subprocess.run(['/bin/launchctl', *args], check=check, timeout=15,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def loaded():
    return ctl('print', TARGET, check=False).returncode == 0


def stop():
    if not PLIST.exists():
        raise SystemExit('No Hey Skydive login job installed.')
    if PLIST.read_bytes() != plistlib.dumps(job()):
        raise SystemExit(f'Refusing to stop a different job at {PLIST}')
    ctl('disable', TARGET)
    if loaded():
        ctl('bootout', TARGET)
    print('Stopped. Login launch disabled.')


def start():
    data = plistlib.dumps(job())
    if PLIST.exists() and PLIST.read_bytes() != data:
        raise SystemExit(f'Refusing to overwrite a different job at {PLIST}')
    if loaded():
        print('Already loaded.')
        return status()
    processes = subprocess.check_output(['/bin/ps', '-axo', 'command='], text=True, timeout=5)
    if any(str(ROOT / 'scripts/skydive.py') in line and 'python' in line
           for line in processes.splitlines()):
        raise SystemExit('Stop the foreground Skydive listener with Ctrl+C first.')
    if not (ROOT / 'models/vosk-model-small-en-us-0.15').is_dir():
        raise SystemExit('Install the Skydive model first. See README.')
    subprocess.run([job()['ProgramArguments'][0], '-c', 'import sounddevice, vosk'],
                   check=True, timeout=15)
    PLIST.parent.mkdir(parents=True, exist_ok=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    if not PLIST.exists():
        with PLIST.open('xb') as file:
            file.write(data)
    ctl('enable', TARGET)
    ctl('bootstrap', DOMAIN, str(PLIST))
    time.sleep(4)
    return status()


def status():
    result = ctl('print', TARGET, check=False)
    if result.returncode:
        print('Service is not loaded.')
        return 1
    for line in result.stdout.splitlines():
        if line.strip().startswith(('state =', 'pid =', 'last exit code =')):
            print(line.strip())
    if LOG.exists():
        subprocess.run(['/usr/bin/tail', '-8', str(LOG)], timeout=5)
    return 0 if 'state = running' in result.stdout else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['start', 'stop', 'status'])
    try:
        raise SystemExit(dict(start=start, stop=stop, status=status)[parser.parse_args().action]())
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.stderr or str(error))
