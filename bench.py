"""Single-stream MLX benchmark. Run via run.sh from any directory."""
import argparse
import json
import os
import platform
import re
import subprocess
import time
from pathlib import Path

import mlx.core as mx
from mlx_lm import load
from mlx_lm.generate import generate_step
from mlx_lm.models.cache import KVCache, load_prompt_cache, make_prompt_cache, save_prompt_cache

now = time.perf_counter
SOURCE = Path("inputs/source")
FILES = ["src/dotenv/variables.py", "src/dotenv/parser.py", "src/dotenv/main.py",
         "src/dotenv/cli.py", "tests/test_parser.py", "tests/test_main.py"]
QUESTIONS = ["Which method returns a Literal's stored value?",
             "How does parse_variables represent text between matches?",
             "Can a Variable use a supplied default?",
             "What fallback string does a missing variable without a default use?",
             "Where is the variable name extracted from a regex match?"]
OLD = 'default = self.default if self.default is not None else ""'
NEW = 'default = self.default if self.default is not None else "UNSET"'
STEP = 256
LIMIT = 8
# Consecutive blocks alternate which layout/mode leads. Each is an entire session.
ORDERS = [["Af","Bc","Bf","Ac"], ["Ac","Bf","Bc","Af"], ["Bf","Ac","Af","Bc"]]


def dump(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n")


def append(path, data):
    with path.open("a") as f:
        print(json.dumps(data), file=f)
        f.flush()
        os.fsync(f.fileno())


def lcp(a, b):
    return next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a),len(b)))


def encode(tok, layout, context, question):
    repo = "Repository excerpt\n" + context
    ask = "Question\n" + question
    body = "\n\n".join([ask, repo] if layout == "A" else [repo, ask])
    msgs = [{"role":"system","content":"Answer the code question in one short phrase."},
            {"role":"user","content":body}]
    return tok.apply_chat_template(msgs, tokenize=True, add_generation_prompt=True, enable_thinking=False)


def context_for(tok, size):
    corpus = "\n".join(f"--- {p} ---\n" + (SOURCE / p).read_text() for p in FILES)
    lines = corpus.splitlines(keepends=True)
    lo, hi = 0, len(lines)
    while lo < hi:
        mid = (lo+hi+1)//2
        if len(encode(tok,"B","".join(lines[:mid]),QUESTIONS[0])) <= size:
            lo = mid
        else:
            hi = mid-1
    return "".join(lines[:lo])


def vm():
    s = subprocess.check_output(["vm_stat"],text=True)
    pages = int(re.search(r"page size of (\d+)",s)[1])
    return {k: int(re.search(k+r":\s+(\d+)",s)[1])*pages for k in ("Swapins","Swapouts")}


def manifest(tok, size, out, demo):
    context = context_for(tok, size)
    path = out / f"context-{size}.txt"
    path.write_text(context)
    contexts = [context]*5
    if demo:
        assert context.count(OLD) == 1
        edited = context.replace(OLD,NEW)
        updated = out / "edited/src/dotenv/variables.py"
        updated.parent.mkdir(parents=True, exist_ok=True)
        updated.write_text((SOURCE/FILES[0]).read_text().replace(OLD,NEW))
        assert updated.read_text() in edited
        (out / "context-after-edit.txt").write_text(edited)
        contexts[3:] = [edited]*2
    plan = {}
    for layout in "AB":
        prompts = [encode(tok,layout,c,q) for c,q in zip(contexts,QUESTIONS)]
        plan[layout] = prompts
    dump(out / f"prompts-{size}.json", {"questions":QUESTIONS, "token_ids":plan})
    return contexts, plan


def sync_state(cache):
    mx.eval([c.state for c in cache])
    mx.synchronize()


def prefill(model, prefix):
    cache = make_prompt_cache(model)
    for _ in generate_step(mx.array(prefix), model, max_tokens=0, prompt_cache=cache, prefill_step_size=STEP):
        pass
    sync_state(cache)
    return cache


def answer(model, tok, ids, cache):
    seq = []
    progress = []
    stream = generate_step(mx.array(ids), model, max_tokens=LIMIT, prompt_cache=cache,
                           prefill_step_size=STEP, prompt_progress_callback=lambda n,total: progress.append(n))
    for token, _ in stream:
        if not seq:
            first = now()
        seq.append(token)
        if token in tok.eos_token_ids:
            break
    stream.close()
    mx.synchronize()
    assert progress[-1] == len(ids)
    return seq, first, progress[-1]


def condition(model, tok, size, mode, rep, code, contexts, plan, out):
    layout, cached = code[0], code[1] == "c"
    prompts = plan[layout]
    snap = Path(".cache/prefix") / f"{os.getpid()}.safetensors"
    saved = []
    if mode == "demo":
        work_file = out / "replay" / code / FILES[0]
        work_file.parent.mkdir(parents=True,exist_ok=True)
        original = (SOURCE / FILES[0]).read_text()
        work_file.write_text(original)
    for i, question in enumerate(QUESTIONS):
        current_context = contexts[i]
        changed_at = None
        if mode == "demo":
            if i == 3:
                assert work_file.read_text().count(OLD) == 1
                work_file.write_text(work_file.read_text().replace(OLD,NEW))
                old_ids = encode(tok,layout,contexts[0],question)
                changed_at = lcp(old_ids,prompts[i])
            current_context = contexts[0].replace(original,work_file.read_text(),1)
            assert current_context == contexts[i]
        ids = prompts[i]
        common = min(lcp(ids, p) for p,c in zip(prompts,contexts) if c == contexts[i])
        old_common = lcp(saved,ids) if saved else 0
        # Freeze the arithmetic partition across fresh and restored runs.
        # Reference boundaries are calculated outside the measured request.
        boundary = min(lcp(encode(tok,layout,contexts[i],probe), ids)
                       for probe in ("Zebra","0"))
        assert 0 < boundary <= common
        mx.synchronize()
        mx.reset_peak_memory()
        start = now()
        actual = encode(tok,layout,current_context,question)
        assert actual == ids
        encoded = now()
        create = write = read = 0.
        carried = reused = 0
        cache = None
        old_valid = bool(saved and ids[:len(saved)] == saved)
        if cached:
            if old_valid:
                carried = len(saved)
            else:
                # Probe the static boundary with two disjoint question starts.
                # This policy does not need a future question or knowledge of the edit.
                a,b = (encode(tok,layout,contexts[i],s) for s in ("Zebra", "0"))
                n = min(lcp(a,b),lcp(a,ids))
                saved = ids[:n]
                assert 0 < n <= common
                tick = now()
                built = prefill(model,saved)
                create = now()-tick
                tick = now()
                save_prompt_cache(str(snap),built)
                del built
                write = now()-tick
            read_start = now()
            cache = load_prompt_cache(str(snap))
            sync_state(cache)
            offsets = [int(c.offset) for c in cache if isinstance(c,KVCache)]
            assert offsets and set(offsets) == {len(saved)}
            reused = offsets[0]
            read = now()-read_start
        if changed_at is not None:
            assert carried <= changed_at
            assert carried <= old_common
        ready = now()
        if cached:
            assert boundary == reused
        else:
            cache = prefill(model,ids[:boundary])
        seq, first, processed = answer(model,tok,ids[boundary:],cache)
        end = now()
        assert processed + boundary == len(ids)
        row = dict(size=size,mode=mode,rep=rep,condition=code,q=i+1,input_tokens=len(ids),
                   shared_in_snapshot=common,previous_prompt_lcp=lcp(prompts[i-1],ids) if i else 0,
                   edit_first_changed_index=changed_at,old_snapshot_lcp=old_common,carried_tokens=carried,restored_kv_offset=reused,
                   runtime_suffix_tokens=processed,fresh_prefill_tokens=0 if cached else boundary,tokenize_s=encoded-start,create_s=create,save_s=write,
                   load_s=read,prepare_s=ready-start,model_ttft_s=first-ready,request_ttft_s=first-start,
                   ready_cache_ttft_s=first-start-(ready-encoded-read if create else 0),
                   request_total_s=end-start,peak_mlx_bytes=mx.get_peak_memory(),output_ids=seq,
                   text=tok.decode(seq),snapshot_bytes=snap.stat().st_size if cached else 0)
        append(out/"raw.jsonl",row)
        del cache
    if snap.exists():
        snap.unlink()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode",choices=("smoke","main","demo","walk"))
    p.add_argument("out",type=Path)
    args = p.parse_args()
    out,mode = args.out,args.mode
    if (out/"raw.jsonl").exists():
        raise SystemExit("This directory already has raw data. Choose a new output directory.")
    out.mkdir(parents=True,exist_ok=True)
    base = vm()
    mx.random.seed(42)
    t = now()
    model,tok = load(".cache/model")
    mx.eval(model.parameters())
    mx.synchronize()
    load_s = now()-t
    warm = encode(tok,"B","def add(a,b): return a+b","What is returned?")
    t = now()
    answer(model,tok,warm,None)
    warm_s = now()-t
    dump(out/"machine.json",dict(python=platform.python_version(),arch=platform.machine(),
         macOS=platform.mac_ver()[0],metal=mx.device_info(),model_load_s=load_s,warm_s=warm_s,
         step=STEP,limit=LIMIT,initial_vm=base,after_warm_vm=vm(),mode=mode))
    print(f"Loaded in {load_s:.2f}s, warmed in {warm_s:.2f}s")
    sizes = [2048,4096,8192] if mode=="main" else [256 if mode=="smoke" else 2048]
    for size in sizes:
        contexts,plan = manifest(tok,size,out,mode=="demo")
        orders = ORDERS if mode=="main" else ORDERS[:1]
        size_vm = vm()
        for rep,order in enumerate(orders,1):
            for code in order:
                t = now()
                before = vm()
                condition(model,tok,size,mode,rep,code,contexts,plan,out)
                after = vm()
                append(out/"conditions.jsonl",dict(size=size,rep=rep,condition=code,
                       elapsed_s=now()-t,vm_before=before,vm_after=after))
                print(f"{size} block {rep} {code}: {now()-t:.2f}s, new swapouts {(after['Swapouts']-before['Swapouts'])/2**20:.1f} MiB")
                if after["Swapouts"]-before["Swapouts"] > 384*2**20:
                    (out/"pressure-stop.txt").write_text("Stopped after >384 MiB system swapouts during a condition.\n")
                    return
        if vm()["Swapouts"]-size_vm["Swapouts"] > 768*2**20:
            (out/"pressure-stop.txt").write_text("Stopped after >768 MiB system swapouts during a size.\n")
            break
    rows = [json.loads(s) for s in (out/"raw.jsonl").read_text().splitlines()]
    baseline = {(r['size'],r['rep'],r['condition'][0],r['q']):r['output_ids'] for r in rows if r['condition'][1]=='f'}
    diffs = [{k:r[k] for k in ('size','rep','condition','q','output_ids')} for r in rows
             if r['condition'][1]=='c' and r['output_ids']!=baseline[r['size'],r['rep'],r['condition'][0],r['q']]]
    dump(out/"agreement.json",dict(compared=len(rows)//2,differences=diffs))
    if mode=="smoke" and diffs:
        raise SystemExit("Smoke test found a deterministic output discrepancy. See agreement.json.")
    print(f"{len(rows)//2} paired outputs checked, {len(diffs)} differences")

if __name__ == "__main__":
    main()
