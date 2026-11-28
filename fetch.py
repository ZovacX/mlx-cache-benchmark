"""Fetch pinned public inputs, without a login. Run from the project root."""
import hashlib
import json
import subprocess
import tarfile
import time
from pathlib import Path

MODEL = "mlx-community/Qwen3.5-2B-MLX-4bit"
REV = "93760be4f1f69842a46bc13dbdc0f19e291392a3"
COMMIT = "16e660d384b942b11879b44500afbbe021650448"
MODEL_FILES = ["config.json", "chat_template.jinja", "model.safetensors.index.json",
               "tokenizer.json", "tokenizer_config.json", "vocab.json", "model.safetensors"]
ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "logs/downloads.jsonl"

def fetch(url, dest):
    if dest.is_file():
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    start = time.perf_counter()
    subprocess.run(["curl", "-q", "--fail", "--silent", "--show-error", "--location",
                    "--retry", "3", "--output", str(part), url], check=True)
    elapsed = time.perf_counter() - start
    with part.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    part.replace(dest)
    with LOG.open("a") as f:
        print(json.dumps(dict(url=url, path=str(dest.relative_to(ROOT)), sha256=digest,
                              bytes=dest.stat().st_size, download_s=elapsed)), file=f)

if __name__ == "__main__":
    LOG.parent.mkdir(exist_ok=True)
    archive = ROOT / "inputs/python-dotenv.tar.gz"
    fetch(f"https://codeload.github.com/theskumar/python-dotenv/tar.gz/{COMMIT}", archive)
    with tarfile.open(archive) as tar:
        for item in tar.getmembers():
            rel = Path(item.name).relative_to(f"python-dotenv-{COMMIT}")
            if ".." in rel.parts or not item.isfile():
                continue
            if str(rel).startswith(("src/dotenv/", "tests/")) or rel.name == "LICENSE":
                dest = ROOT / "inputs/source" / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(tar.extractfile(item).read())
    for name in MODEL_FILES:
        fetch(f"https://huggingface.co/{MODEL}/resolve/{REV}/{name}", ROOT / ".cache/model" / name)
