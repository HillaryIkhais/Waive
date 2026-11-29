# Judge verification path

Run the three cases yourself; do not rely on the video.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m waive demo
python -m waive verify
python -m waive attacks
python -m waive serve
```

Open `http://127.0.0.1:8765` and press **Run all three demonstration cases**. Then inspect:

- **Case A**: portal confirmation reference and `SUBMITTED` state.
- **Case B**: `NOT_SUPPORTED · NO_ELIGIBLE_GROUND`, zero portal records.
- **Case C**: `INJECTION_BLOCKED` audit event, `pre_submit_existence_check`, `submit_action_returned` with timeout, `reconcile_submission_state`, and exactly one portal appeal.
- **Verify trace**: audit chain and uniqueness invariants recomputed from disk.

Useful endpoints:

```text
GET /api/cases/{id}
GET /api/verify
GET /api/portal/appeals
GET /portal/status/{reference}
```

Full claim-to-source mapping: `evidence/claims.json`.
Frozen run: `traces/demo_trace.json`, `traces/demo_summary.md`.
Honesty table: `docs/REAL_VS_MOCKED.md`.
