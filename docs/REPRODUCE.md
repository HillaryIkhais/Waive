# Reproduce from a clean clone

```bash
git clone <repository-url> waive-agent
cd waive-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m waive demo
python -m waive verify
python -m waive attacks
pytest -q
```

No environment variables are needed. All scenarios are generated with fresh run tokens, so repeated runs do not collide with earlier sandbox records.

If Chrome is unavailable:

```bash
python -m playwright install chromium
```

The browser adapter falls back to bundled Chromium automatically.

Expected artifacts after a run:

```text
traces/waive.sqlite3
traces/demo_trace.json
traces/demo_summary.md
traces/cases/*.json
traces/screenshots/*.png
evidence/claims.json
```

`python -m waive verify` must print `TRACE VERIFIED OK`. `python -m waive attacks` must print `ATTACKS 8/8 PASS`.
