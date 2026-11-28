# How to read the measurements

Each request is a single coding question with the current source excerpt. A single system instruction and the model's shipped chat template wrap the two sections. A places the question first and B places the repository first. The five questions start with different words and require information in the first file, `variables.py`. The context grows by adding real source and test lines in a fixed order. Each target ends at a whole line. Read the exact context, questions and final token IDs in each results directory. Earlier answers are omitted to keep the input comparison paired.

## What is reused

Both cached layouts use MLX LM's `generate_step(max_tokens=0)`, `save_prompt_cache` and `load_prompt_cache`. Two distinct placeholder questions locate a reusable boundary in the **fully templated token sequences**. The harness checks that prefix against every applicable measured prompt. Tokenizing the two source sections independently could move the boundary.

On a cache miss the benchmark prefills once and saves a safetensors snapshot. Each request restores an independent copy, evaluates the restored state and passes just the remaining IDs to the generator. MLX mutates that copy during generation. Disk reads benefit from the Mac's normal filesystem cache. Both layouts follow the same policy, including A's short system-and-heading prefix. This measures explicit prompt snapshots for a single model process. A coding assistant could implement a different policy.

The fresh control starts with an empty model cache on **every** request and computes every input token. It processes the same prefix and suffix in the same sequence of MLX operations as the cached path. This controls for numerical differences caused by changing prefill batches. The original smoke test with MLX's uninterrupted fresh path had 1 mismatch in 10 paired greedy outputs. Its raw data are retained under `results/smoke`. The matched-boundary smoke test is under `results/smoke-matched`.

## Timers and counters

| Raw field | Meaning |
|---|---|
| `input_tokens`, `shared_in_snapshot` | Final prompt length and longest token prefix shared by all questions using that version of the code in this layout. |
| `restored_kv_offset` | Actual offset read from every restored full-attention KV layer. The hybrid model also restores recurrent arrays without their own token counter. |
| `carried_tokens` | Number of restored prefix tokens originating in an **earlier request**. Q1 may restore a large newly created snapshot while carrying zero prior work. |
| `runtime_suffix_tokens`, `fresh_prefill_tokens` | Prompt tokens counted by the suffix generator's progress callback and tokens computed in the fresh control's initial prefill. Their sum plus the restored KV offset equals the full input length. |
| `previous_prompt_lcp`, `old_snapshot_lcp` | Common token count with the preceding request and with the previously saved snapshot. They can differ because the snapshot ends before the entire request. |
| `request_ttft_s` | Monotonic wall time from starting tokenization to the first generated token ID yielded to Python. Includes matching, cache creation, save and synchronous reload when incurred. This is local engine latency before UI rendering. |
| `model_ttft_s` | Wall time from entering the prepared generation path to first token. A fresh request includes its prefix prefill here. A cached request has already restored its prefix. |
| `create_s`, `save_s`, `load_s` | Synchronized prefill, snapshot write and evaluated restore per request. Prefix matching and two tokenization probes on a miss are included in request latency. |
| `request_total_s` | From tokenization through the final token or EOS and GPU synchronization. Five-question totals sum these consecutive service times. They cover all cache work and generation. Diagnostic file writes, offline validation, preparing the corpus, human think time, model download and model startup are outside these timers. |
| `peak_mlx_bytes` | MLX allocator high-water mark in bytes from `mx.get_peak_memory()`, reset before each timed request. It includes resident model arrays, active prompt state and temporary MLX buffers. Python process overhead, idle allocator buffers, other apps and system swap are outside this metric. |
| `output_ids`, `text` | The exact generated IDs and decoded text through EOS or eight IDs. Greedy decoding, thinking disabled, no sampling or draft model, seed 42, prefill step 256. Short answers may be truncated. |

The benchmark warms the loaded model before timing. All four conditions use the same GPU and generation settings. Session order changes across three blocks, including a reversed order. Each condition holds question order fixed so cumulative cost answers the break-even question directly. The summary gives the first crossing and the first crossing that lasts through Q5. The chart displays every block as a dot. Three blocks measure repeatability on this machine and workload.

`conditions.jsonl` records per-condition wall time including bookkeeping and snapshots of the system-wide `vm_stat` counters. The guard stops scaling after 384 MiB of new swapouts in a condition or 768 MiB over a size. Existing swap occupancy and fresh page movement answer different questions. Other apps can contribute to the counters.

## Pinned implementation and inputs

The installed `mlx_lm/models/cache.py`, `mlx_lm/cache_prompt.py`, `mlx_lm/generate.py` and `mlx_lm/models/qwen3_5.py` under `.venv/lib/python3.12/site-packages` implement the snapshot format, prefix-prefill pattern, token generator and hybrid layer cache. Package versions are in `requirements.lock`. The project uses the text model from the pinned checkpoint. [MLX LM on PyPI](https://pypi.org/project/mlx-lm/0.32.2/) · [Model files and template](https://huggingface.co/mlx-community/Qwen3.5-2B-MLX-4bit/tree/93760be4f1f69842a46bc13dbdc0f19e291392a3) · [python-dotenv source](https://github.com/theskumar/python-dotenv/tree/16e660d384b942b11879b44500afbbe021650448)
