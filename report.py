"""Summarize complete paired five-question sessions from the append-only raw data."""
import json
import os
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

os.environ.setdefault("MPLCONFIGDIR",str(Path(".cache/matplotlib").resolve()))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

LABELS = {"Af":"Question first · fresh","Ac":"Question first · cached",
          "Bf":"Repo first · fresh","Bc":"Repo first · cached"}
COLORS = {"Af":"#9baab2","Ac":"#476579","Bf":"#65aa9f","Bc":"#006b62"}


def summary(out):
    rows = [json.loads(line) for line in (out/"raw.jsonl").read_text().splitlines()]
    groups = defaultdict(list)
    for r in rows:
        groups[r["size"],r["rep"],r["condition"]].append(r)
    blocks = []
    for size, rep in sorted({(r["size"],r["rep"]) for r in rows}):
        sessions = {code:groups[size,rep,code] for code in LABELS}
        if any([r["q"] for r in s] != [1,2,3,4,5] for s in sessions.values()):
            continue
        for code,s in sessions.items():
            fresh = sessions[code[0]+"f"]
            cumul = lambda rs: [sum(r["request_total_s"] for r in rs[:n]) for n in range(1,6)]
            elapsed = cumul(s)
            delta = [a-b for a,b in zip(cumul(fresh),elapsed)]
            crossings = [n for n in range(5) if delta[n] >= 0]
            lasting = [n for n in crossings if min(delta[n:]) >= 0]
            blocks.append(dict(size=size,rep=rep,code=code,
                followup_s=median(r["request_ttft_s"] for r in s[1:]),
                first_s=s[0]["request_ttft_s"],total_s=elapsed[-1],
                setup_s=s[0]["create_s"]+s[0]["save_s"],load_s=median(r["load_s"] for r in s),
                peak_gib=max(r["peak_mlx_bytes"] for r in s)/2**30,
                shared=s[0]["shared_in_snapshot"],offset=s[1]["restored_kv_offset"],
                cumulative_s=elapsed,savings_s=delta,first_break_even=(1+crossings[0] if crossings and code.endswith('c') else None),
                lasting_break_even=(1+lasting[0] if lasting and code.endswith('c') else None),
                matches=sum(r["output_ids"]==f["output_ids"] for r,f in zip(s,fresh))))
    (out/"blocks.json").write_text(json.dumps(blocks,indent=2)+"\n")
    return blocks


def plot(out,blocks,sizes):
    fig,axes = plt.subplots(1,2,figsize=(11.7,4.6),layout="constrained")
    for ax,metric,title in zip(axes,["followup_s","total_s"],
                ["First token on unchanged follow-ups","All five answers, including cache setup"]):
        for i,(code,name) in enumerate(LABELS.items()):
            x = [j+(i-1.5)*.19 for j in range(len(sizes))]
            ys = [[b[metric] for b in blocks if b["size"]==size and b["code"]==code] for size in sizes]
            centers = [median(y) for y in ys]
            ax.bar(x,centers,.17,label=name,color=COLORS[code],zorder=2)
            for pos,vals in zip(x,ys):
                ax.plot([pos,pos],[min(vals),max(vals)],color="#242c30",lw=1.5,zorder=3)
                ax.scatter([pos]*len(vals),vals,s=8,color="#242c30",zorder=4)
        ax.set(xticks=range(len(sizes)),xticklabels=[f"{size//1024}K" for size in sizes],
               xlabel="Approximate input tokens",ylabel="Wall time (seconds)",title=title,ylim=(0,None))
        ax.title.set_fontsize(12)
        ax.yaxis.set_major_locator(MaxNLocator(nbins=6))
        ax.spines[["top","right"]].set_visible(False)
        ax.grid(axis="y",color="#d8dedd",lw=.7,zorder=0)
    handles,labels=axes[0].get_legend_handles_labels()
    fig.legend(handles,labels,loc="outside lower center",ncol=4,frameon=False,fontsize=9)
    fig.suptitle("Prompt order and cache reuse on an 8 GB Apple M1",fontsize=16,fontweight="bold")
    fig.savefig(out/"before-after.png",dpi=165)
    plt.close(fig)


def main(out):
    blocks = summary(out)
    sizes = sorted({b["size"] for b in blocks})
    if not sizes:
        raise SystemExit("No complete four-condition block to summarize yet.")
    plot(out,blocks,sizes)
    lines=["# Main benchmark","",
           "Each cell is the median across complete blocks. Within each block, follow-up latency is the median of questions 2–5. The chart dots show individual blocks.","",
           "| Tokens | Condition | Blocks | Q1 first token | Follow-up first token | Five answers | Create + save | Load per request | Peak MLX |",
           "|---:|---|---:|---:|---:|---:|---:|---:|---:|"]
    for size in sizes:
        for code in LABELS:
            group=[b for b in blocks if b["size"]==size and b["code"]==code]
            ms = lambda k: median(b[k] for b in group)
            lines.append(f"| {size} | {LABELS[code]} | {len(group)} | {ms('first_s'):.3f} s | {ms('followup_s'):.3f} s | {ms('total_s'):.2f} s | {ms('setup_s'):.3f} s | {ms('load_s')*1000:.1f} ms | {ms('peak_gib'):.2f} GiB |")
    lines += ["","Break-even compares cumulative time through complete answers against the fresh run of the same layout. Entries are question numbers, one per block. A dash means no crossing within five questions.","",
              "| Tokens | Layout | First crossing | Stayed ahead through Q5 | Exact answer-token matches |","|---:|---|---|---|---:|"]
    for size in sizes:
        for code in ("Ac","Bc"):
            g=[b for b in blocks if b["size"]==size and b["code"]==code]
            nums=lambda key: ", ".join(str(b[key] or "—") for b in g)
            lines.append(f"| {size} | {LABELS[code]} | {nums('first_break_even')} | {nums('lasting_break_even')} | {sum(b['matches'] for b in g)}/{5*len(g)} |")
    (out/"summary.md").write_text("\n".join(lines)+"\n")

if __name__=="__main__":
    main(Path(sys.argv[1]))
