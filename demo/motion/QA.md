# Film QA

| Check | Result |
| --- | --- |
| Duration | 52.000 s |
| Resolution | 1280 × 720 |
| Frame rate | 24 fps, 1248 frames |
| Narration overrun | 0 ms across 9 lines (`audio/fit.json`) |
| Integrated loudness | −16.3 LUFS |
| True peak | −1.5 dBFS |
| Loudness range | 4.3 LU |
| Black frames > 1.5 s | none (`blackdetect`) |
| Scene-change scan | no unintended hard cuts |
| OCR at full size | hook, captions and end card readable at sampled times |
| Source | one unbroken 15.28 s Playwright recording, startup frame skipped |
| Audio build | local Piper LJSpeech + Mixkit bed/SFX, ducked under narration, one loudness pass |
| Real footage only | portal frames are the agent's actual pages; overlays are designed graphics |

The voice model and Mixkit source files are not required to re-encode the committed film; `audio/mix.m4a` is committed.
