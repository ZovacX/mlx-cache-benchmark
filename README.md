# Does putting the repository first make a local coding assistant faster?

A local MLX LM benchmark on an 8 GB Apple M1. It compares two prompt orders on five questions about the same pinned copy of python-dotenv. Both layouts use the same Qwen3.5 2B 4-bit model, chat template and eight-token answer limit.

**At about 2,048 input tokens, putting the repository first brought a cached follow-up's first token forward by 5.63 seconds.** It arrived in 0.17 s with the repository first and 5.81 s with the question first. With fresh caches, moving the repository first gave no consistent benefit. Repo-first caching paid back its setup by the second completed answer in all three blocks.

| Median across three blocks | Q1 first token, setup included | Unchanged follow-up first token | All five answers, setup included |
|---|---:|---:|---:|
| Question first, fresh | 6.17 s | 6.10 s | 31.28 s |
| Question first, cached | 6.00 s | 5.81 s | 30.45 s |
| Repo first, fresh | 5.79 s | 6.32 s | 31.60 s |
| **Repo first, cached** | **6.99 s** | **0.17 s** | **8.44 s** |

Building and saving the repo-first prefix took 6.79 s, with an 8 ms median restore per request. The five answers took 23.16 s less than the same layout with fresh caches. Even timing the whole harness session, including diagnostic bookkeeping, gives 8.79 s versus 31.83 s. Question-first caching had no repeatable break-even within five questions. All 30 cached/fresh output pairs matched token for token.

![Median first-token and complete-session times with individual blocks shown](results/main/before-after.png)

## One result to explain in an interview

Run `./run.sh walk` to repeat one 2K block. In the saved first block, question two asked how `parse_variables` represents text between matches. The repo-first prompt contained 2,048 tokens. All six full-attention cache layers restored an offset of 2,030. MLX reported processing the remaining 18 tokens in the suffix. That moved the first token from **5.50 s to 0.144 s**, with identical output IDs. Counting both complete answers through Q2, the cached run had used 6.92 s and the fresh run 11.34 s. With the question first, the questions diverged after 19 tokens, so almost all the code had to be read again.

## What happened after a file edit?

After Q3 the demo changes the missing-variable fallback from an empty string to `"UNSET"`. In repo-first Q4 the first changed token was at index 496, inside the saved 2,030-token prefix. The replay discarded the snapshot, carried zero old tokens into Q4 and built a new one. Q4 took **5.67 s** to its first token versus **5.33 s** fresh. Q5 then took **0.143 s** versus **5.34 s** fresh. Both layouts answered `UNSET` on Q4, and all ten cached/fresh pairs agreed exactly. [Side-by-side demo timings and offsets](results/demo/session.md) · [Raw replay](results/demo/raw.jsonl)

## Scope of the result

Inputs spanned 2,047–2,051 tokens. Peak active MLX allocator memory reached 1.42 GiB, including the model's live arrays. The Mac already had 3.77 GiB in swap and recorded 926.5 MiB of new system-wide swapouts during the three blocks. The preset guard stopped scaling before 4K and 8K. Other activity, including first-time chart font discovery during part of the run, could contribute to that system-wide count and to timing variation. Model-file transfers took 44.03 s, initial main-run loading 1.54 s and warm-up 0.38 s, all outside the request times.

The result applies to this M1, this model, and this explicit MLX LM saved-prefix policy with short independent questions. A chat tool that sends history, changes its repo excerpt, batches requests or uses a different cache policy can have a different break-even point. The first smoke test found one greedy-output mismatch with different prefill boundaries. Matching those boundaries preserved the outputs in the measured comparison.

## Run it here

```bash
./run.sh
```

The command uses the existing virtual environment and local model. It creates a timestamped directory under `results/`, runs a smoke test, measures the main benchmark, generates the chart and checkpoint, then replays the file edit. The terminal needs access to Metal. For a shorter replay of one 2K block, run `./run.sh walk`. To run only the coding-session demo, use `./run.sh demo`.

To rebuild the environment and fetch missing inputs on an arm64 Mac, run `./setup.sh` first. Set `BENCH_PYTHON` to the path to a native Python 3.12 interpreter if it differs from the one recorded in `inputs/preflight.json`. Setup installs the exact PyPI versions in `requirements.lock`, downloads the pinned public archive and model, and verifies their hashes. The benchmark itself runs offline. Allow about 3 GiB of disk for the environment, downloads and working caches.

[Timing definitions and experiment design](METHOD.md) · [Raw per-question measurements](results/main/raw.jsonl) · [Per-block results](results/main/blocks.json) · [Hardware and startup measurements](results/main/machine.json) · [Download times and hashes](logs/downloads.jsonl)
