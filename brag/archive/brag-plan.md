# Brag plan: archive

**Angle:** Eight years of HN hiring threads, downloaded and flattened to grep-able text.
**Hook (0–4s):** "Ask HN: Who is hiring?" / Every thread since 2019. **On your disk.**
**Tone:** default, punchy and clean. **Format:** 1920×1080, 30 fps, 20 s.
**Visual identity:** HN beige `#f6f6ef` page, HN orange `#ff6600` top bar and accents, Helvetica Neue headlines, Menlo terminal. The "product" is a CLI, so the real thing shown is its real terminal output from the cached archive. No HN logo (no implied affiliation); posting lines containing `@` are filtered out so no emails appear.
**Music:** synthesized, 120 BPM, Am–F–C–G, 2 s bars. Every cut lands on a beat; each cut gets a soft swell plus a bell on the chord root; typing ticks sit on the 16th grid under the mix.

## Storyboard
| t | Scene |
|---|---|
| 0–4 | Hook |
| 4–9 | ① Download: `./hn_who_is_hiring.py` streams `2019-01-01: 768 listings`…; counter climbs to 46,717 posts / 89 months |
| 9–14 | ② Flatten: raw HTML from `children[12].text` → `./preprocess-who-is-hiring.py` → one line in `hacker-news-2019-01-01.txt` |
| 14–18 | 89 threads · 46,717 posts · 1 line per job. "Plain text. Bring grep, awk and sort." |
| 18–20 | Outro: who-is-hiring · `./run_all.sh` · Download. Flatten. Search. |

**Poster:** t=16.8 s (settled), baked as frame 0.
