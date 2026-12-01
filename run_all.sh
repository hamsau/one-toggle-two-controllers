#!/usr/bin/env bash
# Reproduce every number and the figure. Zero model calls.
# Usage: bash run_all.sh /path/to/tau2-bench [out_dir]
# Needs: a tau2-bench checkout with its environment installed (uv sync), python3.
set -euo pipefail
TAU2="$(cd "$1" && pwd)"
PKG="$(cd "$(dirname "$0")" && pwd)"
OUT="$(mkdir -p "${2:-$PKG/out}" && cd "${2:-$PKG/out}" && pwd)"

echo "== 1. download public leaderboard runs (about 0.5 GB, verified by SHA-256)"
python3 "$PKG/scripts/download_public_runs.py" "$PKG/data/public_runs.tsv" "$PKG/public_runs"

echo "== 2. replay one task, three user actions"
(cd "$TAU2" && uv run python "$PKG/scripts/replay.py" --json "$OUT/replay.json" > "$OUT/replay.log" 2>&1)

echo "== 3. count released runs (several minutes)"
(cd "$TAU2" && uv run python "$PKG/scripts/count_public_runs.py" data/tau2/results/final "$PKG/public_runs" \
    --json "$OUT/counts.json" > "$OUT/counts.log" 2>&1)

echo "== 4. figure"
python3 "$PKG/scripts/make_figure.py" "$OUT/counts.json" "$OUT/figure.html"

echo "== 5. compare with expected/"
python3 "$PKG/scripts/verify.py" "$OUT" "$PKG/expected"
