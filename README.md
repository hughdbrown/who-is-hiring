# Purpose
Download the monthly "Who Is Hiring?" posts from Hacker News. Use the JSON feed instead of extracting HTML.

# Brag videos
Twenty-second tours of what this repo does, built from its real output ([details](brag/README.md)):

- [The archive](brag/archive/brag.mp4): download every "Who Is Hiring?" thread since 2019 and flatten it to one job per line
- [The Rust trend](brag/rust-trend/brag.mp4): the share of postings that mention Rust, month by month
- [Who hires Rust](brag/rust-timeline/brag.mp4): which companies keep posting Rust jobs, as a company-by-month grid

# Installation
This project uses [uv](https://docs.astral.sh/uv/) for Python environment management.

```sh
# Install project dependencies (including dev dependencies)
uv sync --dev
```

# Running scripts
Each executable Python script declares its own dependencies inline, so they can be run directly:

```sh
./hn_who_is_hiring.py
./preprocess-who-is-hiring.py
./extract-rust-postings.py
```

Or explicitly with `uv run`:

```sh
uv run ./hn_who_is_hiring.py
uv run ./preprocess-who-is-hiring.py
uv run ./extract-rust-postings.py
```

# Just recipes
A [`justfile`](justfile) wraps the common tasks (`just` with no arguments lists them):

```sh
just test               # ruff check + byte-compile every tracked .py file
just edit [files...]    # open files in $EDITOR (default: the pipeline scripts)
just deploy             # test, then symlink the scripts into ~/.local/bin (override with BIN=...)
just run                # download, flatten, and scan the threads
just refresh 2026 11    # delete one month's cached data, then run (zero-padded month)
just brag               # rebuild the brag videos
just sync               # uv sync --dev
```

# Linting
```sh
uv run --dev ruff check .
```

## hn_who_is_hiring.py
Pull down data from the JSON feed, store to disk.

## preprocess-who-is-hiring.py
Open each cached JSON file, convert to one job per line with newlines in the `.["children"]["text"]` converted to tabs.

## extract-rust-postings.py
Open each text file and scan for terms of interest. In this case, I was interested in finding companies that had ever advertised positions that use the Rust programming language. This code is representative of what needs to be done for any search.
