# Main benchmark checkpoint

Saved 60 raw question records, including 60 in complete comparison blocks. Exact cached/fresh output-ID agreement in those blocks was 30/30.

The local virtual environment, model, pinned source archive and final token IDs are present. The main results can be inspected while the edit replay runs.

| Target tokens | Complete blocks | Repo-first cached five-question times |
|---:|---:|---|
| 2048 | 3 | 7.61 s, 8.44 s, 8.65 s |

## Exact commands

```bash
cd /Users/26tcorin/Documents/ChatGPT/mlx-cache-benchmark
# Rebuild the report from the saved measurements
./run.sh report results/main
# Resume with the edit replay in a new output directory
./run.sh demo results/demo
# Repeat the main session in a new timestamped directory
./run.sh main
```

Each output directory is single-use. To repeat the demo after it has produced data, run `./run.sh demo` and it will choose a timestamped directory.

Raw question records, session boundaries, per-block cumulative comparisons, a chart and a Markdown table are in this directory as `raw.jsonl`, `conditions.jsonl`, `blocks.json`, `before-after.png` and `summary.md`. Hardware and model-load timing are in `machine.json`.

The measured commands were `./run.sh smoke results/smoke`, `./run.sh smoke results/smoke-matched` and `caffeinate -i ./run.sh main results/main`. The first smoke test exposed a prefill-boundary discrepancy. The matched smoke passed. All 12 main conditions and all 30 comparisons finished before the shell wrapper reported a trailing parse error after it was edited during execution. The saved data have been checked and the current wrapper passes `bash -n`.

The 2K run recorded 926.5 MiB of new system-wide swapouts. The 768 MiB size guard stopped escalation to 4K and 8K. The complete three-block 2K results and chart are saved.
