# Brag plan: rust-timeline

**Angle:** A company-by-month grid that shows who hires Rust engineers consistently, not just once.
**Hook (0–4s):** Who keeps hiring **Rust engineers?**
**Tone:** default, punchy and clean. **Format:** 1920×1080, 30 fps, 20 s.
**Visual identity:** HN beige `#f6f6ef` page, HN orange `#ff6600` top bar and accents, Helvetica Neue headlines, Menlo terminal. The "product" is a CLI, so the real thing shown is its real terminal output from the cached archive. No HN logo (no implied affiliation); posting lines containing `@` are filtered out so no emails appear.
**Music:** synthesized, 120 BPM, Am–F–C–G, 2 s bars. Every cut lands on a beat; each cut gets a soft swell plus a bell on the chord root; typing ticks sit on the 16th grid under the mix.

## Storyboard
| t | Scene |
|---|---|
| 0–4 | Hook |
| 4–8 | ① `./extract-rust-postings.py \| ./analyze-data.py` prints real X/. rows |
| 8–14 | Same rows drawn as a heatmap, swept left to right: 10x Genomics 44, OneSignal 42, AllSpice 33, FlightAware 32, Kraken 29, MixRank 27, Symmetry 27, Immunant 26 |
| 14–17 | 44 of 89. 10x Genomics asked for Rust in nearly half of all threads. |
| 17–20 | Outro: `./extract-rust-postings.py -c "10x Genomics"` · Pick a company. Read its whole history. |

**Poster:** t=13.2 s (settled), baked as frame 0.
