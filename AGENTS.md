Keep wake detection local and audio transient. Preserve the default Grok flow.
scripts/start-wake.sh selects the macOS listener. scripts/skydive.py only starts
voice on a complete wake phrase. Check the Session menu by process name and
verify the bundle ID before clicking. tests/test_skydive.py covers the gate.
Run .venv/bin/python -m unittest discover -s tests -v before publishing.
scripts/skydive_service.py manages the optional per-user login listener. Never run two listeners for Skydive.
