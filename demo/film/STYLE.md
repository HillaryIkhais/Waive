# Style bible — WAIVE proof film

## Palette

| Token | Hex | Use |
|---|---|---|
| Ink | `#0A0C10` | Base, letterbox, terminal ground |
| Paper | `#F4F1E8` | Type, rules, window chrome |
| Signal | `#FFB800` | Action, evidence links, progress, focus |
| Alert | `#FF4D3D` | Refusal, injection, blocked, kill |
| Verified | `#39D9A0` | Confirmation, supported, reconciled |
| Muted | `#8A9099` | Metadata, captions' secondary line |

No gradients except a single vertical scrim (`rgba(10,12,16,0)` → `rgba(10,12,16,.78)`) behind captions. No glow, no particles, no stock "AI" imagery.

## Type

- Display: `Helvetica Neue`, `Arial`, 700/800, tight tracking (−0.04em), masked line entrances.
- Data/mono: `SFMono-Regular`, `Menlo`, `Consolas`, 400/700, tabular numerals, 1.02 line-height.
- Captions: Paper 600, 34 px, left amber rule 6 px, 1200 px max width, 64 px from bottom.
- Metadata/HUD: 16 px mono, uppercase, 0.18em tracking, Muted.

## Grid and composition

1920×1080, 12 columns, 72 px outer margin. Product footage occupies columns 2–11 with a 1 px `rgba(244,241,232,.16)` border and 0 28 90 px shadow. Camera pushes are 1.02–1.12 only; critical text never scales below 26 px. One primary motion at a time. Rule of thirds for the horizon of a window; evidence callouts land on the left third, confirmation on the right third.

## Materials and light

Product footage is never recoloured; it is presented at natural brightness against a dark blurred echo of itself. The blurred echo is the same source frame, scaled 1.18 and dimmed to .18 — depth without decoration.

## Motion language

- Reveal: masked upward slide, 0.35 s, `cubic-bezier(.16,1,.3,1)` equivalent (`out` cubic).
- Emphasis: 0.35 s scale 0.97→1, modal only on refusal/attack stamps.
- Boundary: 1 px amber rule draws left→right over 0.6 s; on alert scenes the rule is Alert.
- Camera: slow push (1.02→1.08) over an act; one 0.18 s beat pulse on the beat grid where a fact lands.
- Transitions: match cut on footage continuity; 0.4 s crossfade at act joins; hard cut only into the red stamp and the kill card.
- Nothing bounces, shakes or rotates without a semantic reason.

## Caption system

Every narration line has one caption line from `script.json`. Same text in `captions.srt`. Captions fade in/out over 0.25 s; they never cover the confirmation reference or an audit code. If a code appears on screen, it is held at least 2.2 s.

## Sound palette

Low filtered bed, one soft tick at every evidence landing, one mechanical click at the submit button, one short confirmation tone at the reference, one low impact at the kill stamp. No whoosh on every move. Dialogue always wins the mix.

## Brand treatment

Wordmark `WAIVE` in the HUD only; no animated logo at the opening. The end card is the only full-screen brand moment, and it leads with the tagline, not the logo.
