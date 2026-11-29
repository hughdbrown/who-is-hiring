"""Collect the real numbers the brag videos show, by running the repo's own scripts."""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = Path.home() / "scratch-data"

rust = subprocess.run(["./extract-rust-postings.py"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
heat = subprocess.run(["./analyze-data.py"], cwd=ROOT, input=rust, capture_output=True, text=True, check=True).stdout

series = []
for m in re.finditer(r"^-+ (\S+) (\S+): (\d+) (\d+) ([\d.]+)$", rust, re.M):
    series.append({"date": m[1], "file": m[2], "total": int(m[3]), "rust": int(m[4]), "share": float(m[5])})

listings = []
for p in sorted(CACHE.glob("hacker-news-*.json")):
    listings.append({"date": p.stem[-10:], "n": len(json.loads(p.read_text())["children"])})

rows = []
for line in heat.splitlines():
    grid, _, name = line.partition(" ")
    rows.append({"grid": grid, "name": name, "months": grid.count("X")})
rows.sort(key=lambda r: -r["months"])

# one real posting, raw HTML -> flattened line (what preprocess does)
sample = None
for child in json.loads((CACHE / "hacker-news-2019-01-01.json").read_text())["children"]:
    if child.get("text") and child["text"].startswith("Prima Assicurazioni"):
        sample = child["text"]
        break
flat = next(line for line in (CACHE / "hacker-news-2019-01-01.txt").read_text().splitlines() if line.startswith("Prima Assicurazioni"))

blocks, cur = [], None
for line in rust.splitlines():
    if line.startswith("--"):
        cur = {"header": line, "lines": []}
        blocks.append(cur)
    elif cur and len(cur["lines"]) < 2 and "@" not in line:
        cur["lines"].append(line)

out = {
    "series": series,
    "listings": listings,
    "rows": rows[:12],
    "n_companies": len(rows),
    "jobs_total": sum(s["total"] for s in series),
    # header line + first posting line per month; skip lines with emails (no personal data in the video)
    "blocks": blocks,
    "sample_html": sample[:700],
    "sample_flat": flat[:700],
}
Path(__file__).with_name("data.json").write_text(json.dumps(out, indent=1))
print(len(series), len(listings), out["jobs_total"], out["n_companies"])
