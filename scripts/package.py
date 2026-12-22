"""Build the deliverable ``dist/MA_HW4_Peyman_Naseri_405922512.zip`` and check it before it is written.

    uv run python scripts/package.py

The archive holds exactly the files that git tracks plus the course starter kit, so nothing local can slip in.
The script stops when a required part is missing or when a secret from ``.env`` occurs in any file.
"""

from __future__ import annotations

import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "MA_HW4_Peyman_Naseri_405922512"
LEFT_OUT = (".claude/", "CLAUDE.md", ".gitignore", ".gitattributes")  # only useful in the repository
REQUIRED = (
    "README.md",
    "requirements.txt",
    "logs/offline_gate.txt",
    "metrics_summary.json",
    "ai_chats.md",
    "report.pdf",
    *(f"runs/s1_{a}_t{t}/mini_exchange/exchange.py" for a in "ABC" for t in (1, 2)),
    *(f"runs/s2_{a}_t{t}/mini_exchange/exchange.py" for a in "BC" for t in (1, 2)),
    *(f"logs/s1_{a}_t{t}.jsonl" for a in "ABC" for t in (1, 2)),
    *(f"logs/s2_{a}_t{t}.jsonl" for a in "BC" for t in (1, 2)),
)
KEY_SHAPES = re.compile(
    rb"(?<![\w-])(?:AIza[\w-]{30,}|AQ\.[\w-]{30,}|sk-(?:or-)?[\w-]{20,}|gsk_\w{20,}|aa-\w{20,})"
)


def tracked_files() -> list[str]:
    listing = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True)
    names = listing.stdout.decode("utf-8").split("\0")
    return sorted(n for n in names if n and not n.startswith(LEFT_OUT) and (ROOT / n).is_file())


def secrets() -> list[bytes]:
    env = ROOT / ".env"
    if not env.is_file():
        return []
    values = [line.partition("=")[2].strip().strip("\"'") for line in env.read_text("utf-8").splitlines()]
    return [value.encode() for value in values if len(value) > 12]


def problems(files: list[str]) -> list[str]:
    found = [f"missing: {name}" for name in REQUIRED if name not in files]
    known = secrets()
    for name in files:
        content = (ROOT / name).read_bytes()
        if any(secret in content for secret in known) or KEY_SHAPES.search(content):
            found.append(f"contains a key: {name}")
        if Path(name).name.startswith(".env") and name != ".env.example":
            found.append(f"environment file: {name}")
    return found


def main() -> None:
    files = tracked_files()
    if errors := problems(files):
        sys.exit("\n".join(errors))
    target = ROOT / "dist" / f"{NAME}.zip"
    target.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in files:
            archive.write(ROOT / name, name)
    with zipfile.ZipFile(target) as archive:
        broken = archive.testzip()
    if broken:
        sys.exit(f"damaged entry: {broken}")
    print(
        f"{target.relative_to(ROOT)}: {len(files)} files, {target.stat().st_size / 1e6:.1f} MB, no keys found"
    )


if __name__ == "__main__":
    main()
