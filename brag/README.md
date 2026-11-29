# Brag videos

Three 20-second launch videos, one per way to use this repo. Every number on screen comes from
`work/prep.py`, which runs the repo's own scripts against the cached archive in `~/scratch-data`.

| Video | What it shows |
|---|---|
| [archive/brag.mp4](archive/brag.mp4) | `hn_who_is_hiring.py` + `preprocess-who-is-hiring.py`: 89 threads, 46,717 posts, one job per line |
| [rust-trend/brag.mp4](rust-trend/brag.mp4) | `extract-rust-postings.py`: Rust share of posts, 2.7% (Jan 2019) to a peak of 11.1% (May 2025) |
| [rust-timeline/brag.mp4](rust-timeline/brag.mp4) | `extract-rust-postings.py \| analyze-data.py`: which companies keep hiring for Rust, month by month |

Rebuild (needs ffmpeg and macOS system fonts):

```sh
python3 brag/work/prep.py
for v in archive rust-trend rust-timeline; do uv run --with pillow --with numpy brag/work/render.py $v; done
```
