# List recipes
default:
    @just --list

# Install dependencies (including dev)
sync:
    uv sync --dev

# Lint and byte-compile every tracked Python file (the repo has no unit tests)
test:
    uv run --dev ruff check .
    git ls-files '*.py' | xargs uv run python -m py_compile

# Open files in $EDITOR (default: the main pipeline scripts)
edit *files="hn_who_is_hiring.py preprocess-who-is-hiring.py extract-rust-postings.py":
    ${EDITOR:-vi} {{files}}

# Download, flatten, and scan the "Who Is Hiring?" threads
run:
    ./hn_who_is_hiring.py
    ./preprocess-who-is-hiring.py
    ./extract-rust-postings.py

# Delete cached data for one month so `run` re-downloads it, then run
refresh year month: && run
    ./refresh_hn_data.py --year {{year}} --month {{month}}

# Rebuild the brag videos (needs ffmpeg and the cached archive)
brag:
    python3 brag/work/prep.py
    for v in archive rust-trend rust-timeline; do uv run --with pillow --with numpy brag/work/render.py $v; done

bin := env("BIN", home_directory() / ".local/bin")
scripts := "analyze-data.py extract-rust-postings.py get_company.py hn_who_is_hiring.py preprocess-who-is-hiring.py refresh_hn_data.py"

# Test, then symlink the scripts into {{bin}} (on PATH); symlinks keep sibling imports like get_config working
deploy: test
    mkdir -p {{bin}}
    for f in {{scripts}}; do ln -sf "$PWD/$f" "{{bin}}/$f"; done
