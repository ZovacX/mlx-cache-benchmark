"""Record the completed comparison and a stand-alone resumption command."""
import json
import shlex
import sys
from pathlib import Path

main, demo = map(Path,sys.argv[1:3])
blocks = json.loads((main/"blocks.json").read_text())
q = shlex.quote
n = sum(5 for b in blocks)
rows = len((main/"raw.jsonl").read_text().splitlines())
pairs = [b for b in blocks if b["code"].endswith("c")]
matches = sum(b["matches"] for b in pairs)
root = Path(__file__).resolve().parents[1]
lines = ["# Main benchmark checkpoint","",
         f"Saved {rows} raw question records, including {n} in complete comparison blocks. "
         f"Exact cached/fresh output-ID agreement in those blocks was {matches}/{5*len(pairs)}.","",
         "The local virtual environment, model, pinned source archive and final token IDs are present. "
         "The main results can be inspected while the edit replay runs.","",
         "| Target tokens | Complete blocks | Repo-first cached five-question times |",
         "|---:|---:|---|"]
for size in sorted({b["size"] for b in blocks}):
    group=[b for b in blocks if b["size"]==size and b["code"]=="Bc"]
    lines.append(f"| {size} | {len(group)} | "+", ".join(f"{b['total_s']:.2f} s" for b in group)+" |")
lines += ["","## Exact commands","", "```bash",f"cd {q(str(root))}",
          "# Rebuild the report from the saved measurements",f"./run.sh report {q(str(main))}",
          "# Resume with the edit replay in a new output directory",f"./run.sh demo {q(str(demo))}",
          "# Repeat the main session in a new timestamped directory","./run.sh main","```","",
          "Each output directory is single-use. To repeat the demo after it has produced data, run "
          "`./run.sh demo` and it will choose a timestamped directory.","",
          "Raw question records, session boundaries, per-block cumulative comparisons, a chart and "
          "a Markdown table are in this directory as `raw.jsonl`, `conditions.jsonl`, `blocks.json`, "
          "`before-after.png` and `summary.md`. Hardware and model-load timing are in `machine.json`."]
(main/"CHECKPOINT.md").write_text("\n".join(lines)+"\n")
