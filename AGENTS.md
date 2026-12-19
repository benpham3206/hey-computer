Keep wake detection local and audio transient. Preserve the default Grok flow.
scripts/start-wake.sh selects the macOS listener. scripts/skydive.py opens only
indexed app paths or validated HTTPS domains on complete wake phrases. Reserve Finder and Skydive voice.
tests/test_apps.py covers discovery, ambiguity and dispatch. Check the Session menu by process name and
verify the bundle ID before clicking. tests/test_skydive.py covers the gate.
Run .venv/bin/python -m unittest discover -s tests -v before publishing.
scripts/skydive_service.py manages the optional per-user login listener. Never run two listeners for Skydive.
scripts/window_action.js controls running apps only. Never force quit or answer save prompts. Require Hey computer for close, minimize and hide.
Run node --test tests/window_action.test.js to check process selection and quit behavior.
scripts/wake_confirmation.swift displays the non-activating wake banner. Partial speech can show the banner. Only final speech can dispatch actions.
