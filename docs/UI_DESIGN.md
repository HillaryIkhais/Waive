# WAIVE UI direction

The workspace takes its **design vocabulary** from the Agentware 2026 site, then pushes it
further in one direction: an agent's mind should be readable while it works.

## What was borrowed

Agentware's official UI establishes a credible system rather than a generic dashboard:

- deep navy `#070a16` with electric blue `#3354ff`, square 1 px borders and no soft cards;
- mono system labels, chunky technical headings, large condensed numerals;
- phase-tinted ambient background, status readouts, marquee and subtle motion;
- the explicit design brief: *live monitoring is a product, not a log file*.

## What WAIVE adds

WAIVE's job is narrower and higher stakes than a marketing page, so the UI is built around
**evidence and irreversible action**, not around looking futuristic.

| Element | WAIVE-specific behaviour |
|---|---|
| Evidence rail | Animated `SOURCE → QUOTE → HASH → POLICY → ACTION` diagram. Nodes light up in sequence with the case state; the action node turns red on refusal and green on filing. This is the product thesis in one graphic. |
| Live execution monitor | While `/api/cases/{id}/run` is in flight, the browser polls case state every 180 ms. Pipeline stages, elapsed clock, progress tracer, audit count, browser-action count and the last seven hash-chained events update during the run. |
| Case glyphs | Case A uses concentric target squares, Case B a barred circle, Case C a shield with a check. Each case is recognisable without reading its paragraph. |
| Verdict stamps | `SUBMISSION_RECEIVED`, `NO_ELIGIBLE_GROUND` and other reason codes appear as stamped overlays on the decision panel, using the exact code from the run. |
| Chain-head ribbon | The proof panel shows the live SHA-256 head of the audit chain, so the ledger is visibly connected to the trace. |
| Kill switch | A circuit-breaker LED changes with state; the ambient background shifts to hazard red when the run halts. |
| Scanner | Only during a live run does a faint scan sweep the monitor. Idle screens stay calm. |

## Motion rules

- Motion communicates state or evidence flow. No decorative animation competes with a verdict.
- The marquee and evidence rail are slow and low-contrast; the pipeline tracer and event
  stream are fast and high-contrast because they represent current execution.
- Scanned panels use a faint repeating gradient, never enough to obscure text.
- `prefers-reduced-motion` disables all animation.

## Local-only constraint

Fonts are vendored under `static/fonts/` and all graphics are inline SVG or CSS. The UI
makes no CDN request and sends no telemetry. Sandbox disclosure is always visible in the
top bar and ticker.

## Copy accuracy

- "One initial appeal" replaces "no second chance": a rejected initial appeal may still be
  reviewed by the Senior Casework Unit and independent adjudicators.
- The 14-day proximity window in `policy.py` is labelled a heuristic, not a statutory cutoff.
- Synthetic fixtures use public-company (`PLC`) names so £750 matches the GOV.UK schedule
  for a public company filing not more than one month late.
