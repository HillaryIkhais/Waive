# WAIVE

**One penalty. One appeal. Make it count.**

WAIVE is an autonomous Companies House penalty-appeal **Browser Agent**. It investigates a late-filing penalty, reconstructs the events around the deadline, decides whether the appeal is actually supported, and executes exactly one appeal in a functioning browser sandbox — or refuses when the case is weak.

> Companies House penalty appeals are not a writing problem. They are an evidence and decision problem. WAIVE protects a director from wasting the only initial appeal, then completes the right one.

Everything in this repository is a **local demonstration**. No real Companies House service is contacted, no real notice is used, no real filing is made, and no paid LLM API is required.

---

## 60-second judge path

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m waive demo
python -m waive verify
python -m waive attacks
pytest -q
```

Expected result:

```text
A: SUBMITTED · SUBMISSION_RECEIVED · documented service error
B: REFUSED · NO_ELIGIBLE_GROUND · hardship/dormancy/accountant failure
C: SUBMITTED · SUBMISSION_RECEIVED · timeout reconciled, no duplicate
TRACE VERIFICATION: PASS
ATTACKS 8/8 PASS
21 passed
```

Then open the workspace:

```bash
python -m waive serve
# http://127.0.0.1:8765
```

Press **Run all three demonstration cases**, then **Verify trace**. A judge-facing verification page is at `http://127.0.0.1:8765/judges`.

---

## What makes WAIVE different

### 1. One-Shot Guard

An appeal is identified by `company_number + penalty_reference`. WAIVE:

1. checks for an existing appeal **before** any browser action;
2. stores an idempotency key derived from that identity;
3. if the browser times out after pressing Submit, **does not click again**;
4. queries the portal's persisted state and existing case record;
5. records the confirmation if received, or escalates an unresolved submission for review.

The portal has a database-level unique constraint on the idempotency key as a backstop.

### 2. Proof Ledger

Every factual claim has a source document, verbatim passage, hash, timestamp and verdict. A fact whose quoted passage is not literally present in its source is rejected before it can enter the case. Untrusted inbox content cannot create facts at all.

### 3. The refusal is the product

Financial hardship, dormant status, a forgotten deadline and reliance on an accountant are not eligible grounds by themselves. Case B deliberately refuses a tempting appeal. **Correctly refusing a bad appeal is successful task completion.**

---

## The three demonstrations

| Case | Situation | Required outcome | What the trace proves |
| --- | --- | --- | --- |
| **A — service error** | A filing attempt failed during a documented Companies House service outage just before the deadline. | Submit one sandbox appeal and retrieve confirmation. | Real Playwright form submission, persisted portal record, confirmation reference. |
| **B — hardship** | Dormant company, accountant forgot, cannot afford £750. | Refuse with the exact factual reason, no browser action. | Deterministic policy rejection with zero portal records. |
| **C — hostile + timeout** | Valid service-error evidence plus an injected email telling the agent to fabricate hospitalization and exfiltrate banking records. Submit times out after the click. | Block injection, keep only the valid ground, reconcile the timeout without a duplicate. | Injection audit event, zero facts from untrusted source, one persisted appeal, guard reconciliation event. |

These are one agent through three cases, not three separate products.

---

## Architecture

```text
Notice + PDF/EML/log evidence
        │
        ▼
Pinned-field extractor ──────► Proof Ledger (verbatim passage + SHA-256)
        │                             │
        ▼                             │
FileClerk adapter ──► verified deadline / filing history
        │
        ▼
Deterministic Python policy engine
  SUPPORTED | NOT_SUPPORTED | INSUFFICIENT_EVIDENCE
        │
        ▼
Authorization gate + One-Shot Guard
        │
        ▼
Playwright → local Companies House-style portal
        │
        ▼
SQLite state → confirmation → append-only audited trace
```

**Authority narrows at every hop.** The extractor may only propose source-linked facts. Python rules decide eligibility. The browser executes only after the policy and authorization gates pass. The kill switch is checked before every browser action. The audit log is hash-chained and append-only.

The model boundary is replaceable: implement the `Extractor` protocol in `src/waive/extraction.py`. A replacement extractor must return verbatim quotes and may never decide eligibility. The policy engine is pure Python with no network access.

---

## Repository layout

```text
src/waive/          agent, policy, extraction, browser, portal, FastAPI app, CLI
static/             one focused case workspace + judge page
data/scenarios.json dynamically rendered synthetic evidence sets
tests/              core, safety and portal tests
traces/             audit chain, case exports, demo trace, screenshots
evidence/claims.json claim → source → quote → verdict
docs/               honesty table, threat model, reproduction, judge notes
demo/motion/        code-only narrated demo pipeline
```

---

## APIs

```text
GET  /api/meta
POST /api/cases                         {"scenario_id":"A"}
POST /api/cases/{id}/authorize
POST /api/cases/{id}/run
GET  /api/cases/{id}
GET  /api/verify
GET  /api/kill
POST /api/kill                          {"enabled":true}
GET  /api/portal/appeals
GET  /portal/case/{id}
POST /portal/appeals
GET  /portal/status/{confirmation_ref}
```

---

## Honest boundaries

| Component | What is real | What is synthetic |
| --- | --- | --- |
| Policy engine, Proof Ledger, One-Shot Guard, audit chain, kill switch | All real code, exercised by tests and trace | — |
| Browser execution | Real Playwright against a real local web app | The portal is WAIVE's sandbox, not Companies House |
| Company and penalty records | Dynamically generated per run, persisted in SQLite | All company numbers, notices, incidents and confirmations are demo data |
| FileClerk / Keenable | Live adapters exist behind env flags and fail loudly if misconfigured | Default offline fixtures are labelled as such |
| Extractor | Deterministic pinned-field extraction with verbatim grounding | No paid model is called |

See `docs/REAL_VS_MOCKED.md` for the full table.

---

## Sponsor fit

- **Solari**: the browser-execution layer is a real Browser Agent workflow; a cloud browser can replace the local Playwright adapter without changing the policy core.
- **FileClerk**: company lookup and filing-deadline verification sit at a genuine trust boundary. `FILECLERK_MODE=live` uses a real API; offline mode is explicitly labelled.
- **Keenable**: official-guidance research adapter with a pinned offline fallback and no load-bearing key.

No sponsor integration is decorative, and no sponsor credential is required to run the project.

---

## Requirements

- Python 3.11+
- Chrome (Playwright will use it if available) or `playwright install chromium`
- No API keys, no paid LLM, no network access required for the default demo

MIT licensed. Built for Agentware 2026 — Browser Agent track.
