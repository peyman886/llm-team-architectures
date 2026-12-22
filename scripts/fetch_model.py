"""Download the local model over many parallel HTTPS range requests, with resume.

    uv run python scripts/fetch_model.py

A single connection to Hugging Face can be slow from some networks; many ranges at once are not. Finished
parts are recorded next to the file, so an interrupted download continues where it stopped. The SHA-256 of
every file is compared with the one Hugging Face publishes.
"""

from __future__ import annotations

import hashlib
import json
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from http.client import HTTPException
from pathlib import Path

REPO = "unsloth/Qwen4-35B-A3B-GGUF"
QUANT = "UD-IQ3_S"
TARGET = Path(__file__).resolve().parents[1] / ".local" / "models" / QUANT
PART = 32 * 1024 * 1024
WORKERS = 24


def open_url(url: str, headers: dict[str, str] | None = None, timeout: int = 30):  # type: ignore[no-untyped-def]
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=timeout)


def list_files() -> list[dict]:  # type: ignore[type-arg]
    with open_url(f"https://huggingface.co/api/models/{REPO}/tree/main/{QUANT}") as response:
        return [f for f in json.load(response) if f["path"].endswith(".gguf")]


def fetch_part(url: str, path: Path, start: int, end: int) -> None:
    for attempt in range(20):
        try:
            with open_url(url, {"Range": f"bytes={start}-{end}"}) as response:
                data = response.read()
            if len(data) != end - start + 1:
                raise OSError("short read")
            with path.open("r+b") as fh:
                fh.seek(start)
                fh.write(data)
            return
        except (OSError, HTTPException):  # refused, reset, timed out, or cut off in the middle
            time.sleep(min(30, 1 + attempt))
    raise RuntimeError(f"part {start}-{end} of {path.name} failed")


def save_state(state: Path, done: set[int]) -> None:
    """Record the finished parts. If the file is locked for a moment, the next part saves again."""
    try:
        state.write_text(json.dumps(sorted(done)))
    except OSError:
        time.sleep(0.2)


def fetch(entry: dict) -> None:  # type: ignore[type-arg]
    size, sha = entry["size"], entry["lfs"]["oid"]
    path = TARGET / Path(entry["path"]).name
    url = f"https://huggingface.co/{REPO}/resolve/main/{entry['path']}"
    state = path.with_suffix(".parts.json")
    done = set(json.loads(state.read_text())) if state.exists() else set()
    if not path.exists() or path.stat().st_size != size:
        done = set()
        with path.open("wb") as fh:
            fh.truncate(size)
    todo = [s for s in range(0, size, PART) if s not in done]
    lock, began, fetched = threading.Lock(), time.time(), 0
    with ThreadPoolExecutor(WORKERS) as pool:
        jobs = {pool.submit(fetch_part, url, path, s, min(s + PART, size) - 1): s for s in todo}
        for job in as_completed(jobs):
            job.result()
            with lock:
                done.add(jobs[job])
                fetched += PART
                save_state(state, done)
            if len(done) % 20 == 0:
                rate = fetched / (time.time() - began) / 1e6
                print(f"{path.name}: {len(done) * PART / size:.0%} at {rate:.1f} MB/s", flush=True)
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(1 << 24):
            digest.update(chunk)
    if digest.hexdigest() != sha:
        state.unlink()
        sys.exit(f"{path.name}: SHA-256 mismatch, run the script again")
    print(f"{path.name}: complete, SHA-256 verified", flush=True)


if __name__ == "__main__":
    TARGET.mkdir(parents=True, exist_ok=True)
    for file_entry in list_files():
        fetch(file_entry)
