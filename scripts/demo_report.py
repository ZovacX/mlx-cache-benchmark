"""Compare the first request, unchanged Q2, and first edited request."""
import json
import sys
from pathlib import Path

def main(out):
    rows=[json.loads(l) for l in (out/"raw.jsonl").read_text().splitlines()]
    by={(r["condition"],r["q"]):r for r in rows}
    if len(by)!=20:
        raise SystemExit("Incomplete demo. The raw records and pressure log are available.")
    lines=["# Five questions and a source edit","",
           "The first three questions use the pinned python-dotenv source. Before Q4, each replay edits "
           "`src/dotenv/variables.py` in its own working copy. A variable with neither an environment value "
           "nor a specified default now falls back to the string `UNSET`. Q4 asks for that fallback. "
           "Q5 uses the same edited file. Prior answers are omitted from the prompts.","",
           "First-token wall times include tokenization, creating or rebuilding the snapshot, saving it, "
           "reloading it and computing the remaining prompt.","",
           "| Layout and cache | Q1 · first | Q2 · unchanged | Q4 · after edit | Q5 · unchanged edit | All five answers |",
           "|---|---:|---:|---:|---:|---:|"]
    for code,name in [("Af","Question first, fresh"),("Ac","Question first, cached"),
                      ("Bf","Repo first, fresh"),("Bc","Repo first, cached")]:
        cells=[f"{by[code,q]['request_ttft_s']:.3f} s" for q in (1,2,4,5)]
        total=sum(by[code,q]["request_total_s"] for q in range(1,6))
        lines.append("| "+" | ".join([name]+cells+[f"{total:.2f} s"])+" |")
    lines+=["","## Where reuse stopped","",
            "| Layout | First edited token index in Q4 | Old snapshot tokens matching Q4 | Q4 tokens carried from earlier requests | Q4 restored offset after any rebuild | Q4 fresh/cached answer IDs |",
            "|---|---:|---:|---:|---:|---|"]
    for layout,name in [("A","Question first"),("B","Repo first")]:
        r=by[layout+"c",4]
        fresh=by[layout+"f",4]
        assert r["carried_tokens"]<=r["old_snapshot_lcp"] and r["carried_tokens"]<=r["edit_first_changed_index"]
        match="identical" if r["output_ids"]==fresh["output_ids"] else "different"
        lines.append(f"| {name} | {r['edit_first_changed_index']} | {r['old_snapshot_lcp']} | {r['carried_tokens']} | {r['restored_kv_offset']} | {match} |")
    r=by["Bc",4]
    ratio=lambda q:by["Bf",q]["request_ttft_s"]/by["Bc",q]["request_ttft_s"]
    text=r["text"].replace("<|im_end|>","").strip()
    lines+=["",f"Repo-first caching delivered a {ratio(2):.1f}× speedup at Q2, {ratio(4):.2f}× at Q4 and {ratio(5):.1f}× at Q5 "
            "against the corresponding fresh requests. A ratio below 1 means the fresh request finished first. "
            f"The first edited question triggered {r['create_s']+r['save_s']:.2f} s of cache creation and saving. "
            f"The cached Q4 answer was **{text}**.","",
            "The changed token index is zero-based and compares exactly the same Q4 with old and updated code. "
            "The previous saved state is a single snapshot containing attention and recurrent layers. The replay "
            "accepts it only if its entire token prefix still matches. When the edit falls inside it, the replay "
            "discards it and prefills the updated prefix. Q4's restored offset then includes work just done on Q4. "
            "Question-first can keep its small prefix because that snapshot ends before the question and code.","",
            "Run `./run.sh demo` for a new local replay. Each condition's edited file is under `replay/`. "
            "The exact prompts, answers, counts and timings are in `prompts-2048.json` and `raw.jsonl`."]
    (out/"session.md").write_text("\n".join(lines)+"\n")

if __name__=="__main__":
    main(Path(sys.argv[1]))
