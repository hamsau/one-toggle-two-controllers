# One toggle, two controllers: code and data

Code for the blogpost *One Toggle, Two Controllers: What Can Happen in a Dual-Control Benchmark, and How Often It Does*. Every number and the figure in the post can be reproduced from public data with zero model calls.

## What it reproduces

| Claim in the post | Script | Expected |
| --- | --- | --- |
| One telecom task, identical agent actions, three legal user actions give scores 1.0, 0.0, 1.0 | `scripts/replay.py` | `expected/replay_main.json`, `expected/replay_v0.1.0.json` |
| First differing state is phone roaming at step 4 | `scripts/replay.py` | same |
| 1,785 eligible runs; 328 turned roaming OFF; 13 left it OFF; in 5 the toggle alone decided the score | `scripts/count_public_runs.py` | `expected/counts.json` |
| 9 of the 13 runs left OFF have the simulated user report roaming as ON | `data/hand_labels.csv` | single annotator, read from `user_text_after_first_off` in `counts.json` |
| The figure | `scripts/make_figure.py` | regenerated from `counts.json` |

## Requirements

- A checkout of [tau2-bench](https://github.com/sierra-research/tau2-bench) with its environment installed (`uv sync`). Tested at tag `v0.1.0` (`37199f3`, June 2025) and at `768f3d8` (November 2026).
- Python 3.10 or later for the helper scripts (standard library only).
- About 0.5 GB of disk for the public runs. No API keys.

## Run

```bash
git clone https://github.com/sierra-research/tau2-bench.git
(cd tau2-bench && git checkout 768f3d8 && uv sync)
bash run_all.sh tau2-bench out
```

`run_all.sh` does five things:

1. Downloads the 12 public leaderboard telecom result files listed in `data/public_runs.tsv` and checks each against its SHA-256.
2. Runs the replay.
3. Counts toggle events over the benchmark authors' released runs (`data/tau2/results/final/` in the tau2-bench repo) plus the 12 downloaded files.
4. Rebuilds the figure.
5. Compares everything with `expected/` and prints the headline numbers.

To run the replay on the original release, check out `v0.1.0` instead. Its rewards and first differing state match `expected/replay_v0.1.0.json`.

## Definitions

- **Eligible run.** A run with a simulated user (default or oracle-plan mode) on a task whose id contains `user_abroad_roaming_disabled_on`. Those tasks start with phone roaming ON and line roaming OFF: 21 of the 114 tasks in the original task set.
- **Turned roaming OFF.** A `toggle_roaming` call whose output is "Data Roaming is now OFF".
- **Left roaming OFF.** Phone roaming is OFF after the last toggle in the run.
- **Toggle alone decided the score.** The run was left OFF and scored 0. Deleting every `toggle_roaming` call, and keeping every other recorded action, makes the stock evaluator score it 1. This holds the recorded actions fixed; it does not re-simulate the conversation.
- **Fidelity check.** `count_public_runs.py` also re-scores each untouched run and records whether it reproduces the recorded reward (`rescore_match`, `rescore_mismatch`, `rescore_error` per file).

## Data sources

- The benchmark authors' released runs: `data/tau2/results/final/` in the tau2-bench repository.
- Public leaderboard trajectories, read from the public bucket `sierra-tau-bench-public` under `submissions/<submission>/trajectories/`. Only the 12 text-mode telecom files not already in the release are used. Keys, sizes and hashes are in `data/public_runs.tsv`.

## Files

```
run_all.sh                       end-to-end reproduction
scripts/replay.py                deterministic replay (run inside a tau2-bench checkout)
scripts/count_public_runs.py     toggle and score-flip counts over result files
scripts/download_public_runs.py  fetch and verify the 12 public files
scripts/make_figure.py           figure from counts.json
scripts/verify.py                compare outputs with expected/
data/public_runs.tsv             public file keys, sizes, SHA-256
data/hand_labels.csv             labels for the 13 runs left OFF
expected/                        outputs the post reports
```
