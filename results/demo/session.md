# Five questions and a source edit

The first three questions use the pinned python-dotenv source. Before Q4, each replay edits `src/dotenv/variables.py` in its own working copy. A variable with neither an environment value nor a specified default now falls back to the string `UNSET`. Q4 asks for that fallback. Q5 uses the same edited file. Prior answers are omitted from the prompts.

First-token wall times include tokenization, creating or rebuilding the snapshot, saving it, reloading it and computing the remaining prompt.

| Layout and cache | Q1 · first | Q2 · unchanged | Q4 · after edit | Q5 · unchanged edit | All five answers |
|---|---:|---:|---:|---:|---:|
| Question first, fresh | 5.329 s | 5.314 s | 5.332 s | 5.329 s | 27.29 s |
| Question first, cached | 5.353 s | 5.259 s | 5.423 s | 5.480 s | 27.57 s |
| Repo first, fresh | 5.310 s | 5.335 s | 5.330 s | 5.338 s | 27.12 s |
| Repo first, cached | 5.378 s | 0.143 s | 5.673 s | 0.143 s | 11.99 s |

## Where reuse stopped

| Layout | First edited token index in Q4 | Old snapshot tokens matching Q4 | Q4 tokens carried from earlier requests | Q4 restored offset after any rebuild | Q4 fresh/cached answer IDs |
|---|---:|---:|---:|---:|---|
| Question first | 511 | 19 | 19 | 19 | identical |
| Repo first | 496 | 496 | 0 | 2033 | identical |

Repo-first caching delivered a 37.2× speedup at Q2, 0.94× at Q4 and 37.2× at Q5 against the corresponding fresh requests. A ratio below 1 means the fresh request finished first. The first edited question triggered 5.52 s of cache creation and saving. The cached Q4 answer was **UNSET**.

The changed token index is zero-based and compares exactly the same Q4 with old and updated code. The previous saved state is a single snapshot containing attention and recurrent layers. The replay accepts it only if its entire token prefix still matches. When the edit falls inside it, the replay discards it and prefills the updated prefix. Q4's restored offset then includes work just done on Q4. Question-first can keep its small prefix because that snapshot ends before the question and code.

Run `./run.sh demo` for a new local replay. Each condition's edited file is under `replay/`. The exact prompts, answers, counts and timings are in `prompts-2048.json` and `raw.jsonl`.
