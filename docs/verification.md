# Verification

Local Python 3.12: nine tests passed, covering fixture routes, insufficient evidence, model fallback, draft validation, API entry point, concurrent decisions, idempotency and persistence. The fixture eval covered eight cases; wrong ready-for-review outcomes were 3/8 for the two-way baseline and 0/8 for Dockcheck. `node --check web/app.js` passed.

The independent Codex CLI session could not start in this environment (its read-only sandbox rejected the app-server socket directory). The model adapter's boundaries were checked using a stub. A real-model run is not claimed.

Chromium/Playwright replay passed for desktop keyboard triage, persistent approval and audit after reload, plus a mobile duplicate-hold flow at 390px without horizontal overflow. README screenshots were captured from that replay. This is not assistive-technology or accessibility-conformance testing.

To reproduce the local checks:

```sh
python3 -m unittest discover -s tests -v
python3 eval.py
node --check web/app.js
```

For an independently authenticated Codex CLI, run from this repository:

```sh
codex -a never exec --sandbox read-only 'Run the Python unit tests and eval, then verify from the code that a model response cannot change the route. Report command results. Do not edit files.'
```

Optional browser replay: install Playwright and its Chromium build, then run `PYTHONPATH=. python3 tests/browser_flow.py`.
