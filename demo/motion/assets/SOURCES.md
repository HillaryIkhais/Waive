# Audio asset sources

| Asset | Source | Licence |
|---|---|---|
| `classical-vibes-4.mp3` | Mixkit, [track 684](https://mixkit.co/free-stock-music/), direct: `https://assets.mixkit.co/music/684/684.mp3` | [Mixkit Stock Music Free License](https://mixkit.co/license/) |
| `click.mp3` | Mixkit SFX 1125, direct: `https://assets.mixkit.co/active_storage/sfx/1125/1125-preview.mp3` | [Mixkit Sound Effects Free License](https://mixkit.co/license/) |
| `soft-tick.mp3` | Mixkit SFX 1117, direct: `https://assets.mixkit.co/active_storage/sfx/1117/1117-preview.mp3` | [Mixkit Sound Effects Free License](https://mixkit.co/license/) |
| `success.mp3` | Mixkit SFX 2865, direct: `https://assets.mixkit.co/active_storage/sfx/2865/2865-preview.mp3` | [Mixkit Sound Effects Free License](https://mixkit.co/license/) |
| Narration voice | Piper `en_US-ljspeech-high`, trained on the public-domain [LJ Speech dataset](https://keithito.com/LJ-Speech-Dataset/) | Public-domain training data; Piper model repo MIT |

The rendered narration and music are committed as `audio/mix.m4a`, and the finished film uses those assets under the Mixkit free licences. The raw Mixkit MP3s are deliberately **not committed**: the free licences permit use in a finished video but not redistribution of the source files. To rebuild the audio, run `bash demo/motion/assets/fetch.sh`. No API key or cloud service is needed to watch or re-encode the film.

Re-synthesising the voice requires a local Piper install plus `WICK_PIPER_MODEL` and `WICK_PIPER_CONFIG`. The defaults in `audio.py` point to the build machine's temp path, so set both variables explicitly on another machine.
