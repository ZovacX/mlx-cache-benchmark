# Main benchmark

Each cell is the median across complete blocks. Within each block, follow-up latency is the median of questions 2–5. The chart dots show individual blocks.

| Tokens | Condition | Blocks | Q1 first token | Follow-up first token | Five answers | Create + save | Load per request | Peak MLX |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 2048 | Question first · fresh | 3 | 6.170 s | 6.102 s | 31.28 s | 0.000 s | 0.0 ms | 1.42 GiB |
| 2048 | Question first · cached | 3 | 5.997 s | 5.807 s | 30.45 s | 0.147 s | 13.4 ms | 1.42 GiB |
| 2048 | Repo first · fresh | 3 | 5.790 s | 6.318 s | 31.60 s | 0.000 s | 0.0 ms | 1.42 GiB |
| 2048 | Repo first · cached | 3 | 6.992 s | 0.174 s | 8.44 s | 6.787 s | 8.1 ms | 1.42 GiB |

Break-even compares cumulative time through complete answers against the fresh run of the same layout. Entries are question numbers, one per block. A dash means no crossing within five questions.

| Tokens | Layout | First crossing | Stayed ahead through Q5 | Exact answer-token matches |
|---:|---|---|---|---:|
| 2048 | Question first · cached | —, 1, 1 | —, 1, 5 | 15/15 |
| 2048 | Repo first · cached | 2, 2, 2 | 2, 2, 2 | 15/15 |
