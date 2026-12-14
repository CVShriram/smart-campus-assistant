"""Static audits that need no database and no network.

Checks (each prints PASS/FAIL with the evidence it looked at):
  1. No provider keys or private-key blocks in source or in the built frontend.
  2. `.env` files are git-ignored and no `.env` is tracked.
  3. Recommendation logic contains no seeded titles (no hardcoded recommendations).
  4. Sample/demo content is labelled in the UI and in API meta.
  5. No TODO/FIXME left in demo-critical paths.

Usage: python tests/scripts/static_audit.py
Exit codes: 0 all pass, 1 at least one failure.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCAN_DIRS = [ROOT / "backend" / "app", ROOT / "ai", ROOT / "frontend" / "src"]
BUILT = ROOT / "frontend" / "dist"
SKIP_PARTS = {"node_modules", "__pycache__", ".git", "dist"}

SECRET_PATTERNS = [
    ("groq key", re.compile(r"gsk_[A-Za-z0-9]{20,}")),
    ("google key", re.compile(r"AIza[0-9A-Za-z_-]{30,}")),
    ("openai key", re.compile(r"sk-[A-Za-z0-9]{32,}")),
    ("private key block", re.compile(r"BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY")),
]

# Documented fake credentials used to prove secret redaction. They are not secrets; the
# README section that lists them also says no real key is committed.
FAKE_TOKEN_PREFIXES = ("gsk_test", "gsk_dummy", "gsk_example", "sk-test", "sk-dummy")

# Seeded rows must be data, never branches inside the scoring code.
SEEDED_TITLES = ["Flutter Buildathon", "AI/ML Workshop", "Data Careers Seminar", "Summer Internship"]

failures: list[str] = []


def report(ok: bool, label: str, detail: str) -> None:
    print(f"{'PASS' if ok else 'FAIL'}  {label}: {detail}")
    if not ok:
        failures.append(label)


def iter_files(base: Path):
    if not base.exists():
        return
    for path in base.rglob("*"):
        if path.is_file() and not (set(path.parts) & SKIP_PARTS):
            yield path


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def main() -> int:
    # 1. secrets in source and in the built bundle
    hits: list[str] = []
    for base in SCAN_DIRS + [BUILT]:
        for path in iter_files(base):
            text = read(path)
            for name, pattern in SECRET_PATTERNS:
                for match in pattern.finditer(text):
                    if match.group(0).lower().startswith(FAKE_TOKEN_PREFIXES):
                        continue
                    hits.append(f"{name} in {path.relative_to(ROOT)}")
                    break
    report(not hits, "no secrets in source/build", "clean" if not hits else "; ".join(hits[:5]))

    # 2. .env ignored and untracked
    gitignore = read(ROOT / ".gitignore")
    ignores_env = ".env" in gitignore
    tracked_env: list[str] = []
    try:
        out = subprocess.run(
            ["git", "ls-files", "*.env", ".env", ".env.*"],
            cwd=ROOT, capture_output=True, text=True, timeout=20,
        ).stdout.strip()
        tracked_env = [line for line in out.splitlines() if line and not line.endswith(".env.example")]
    except (OSError, subprocess.SubprocessError):
        tracked_env = ["<git unavailable>"]
    report(ignores_env and not tracked_env, ".env ignored", f"ignored={ignores_env}, tracked={tracked_env or 'none'}")

    # 3. no seeded titles in scoring code
    scoring = read(ROOT / "backend" / "app" / "scoring" / "engine.py")
    found = [title for title in SEEDED_TITLES if title in scoring]
    report(not found, "scoring has no seeded titles", "clean" if not found else f"found {found}")

    # 4. sample content is labelled
    labels = []
    for base in [ROOT / "backend" / "app", ROOT / "frontend" / "src"]:
        for path in iter_files(base):
            text = read(path)
            if "sample_content" in text or "Sample content" in text or "demo data" in text.lower():
                labels.append(str(path.relative_to(ROOT)))
    report(bool(labels), "sample content labelled", f"{len(labels)} files, e.g. {labels[:3]}")

    # 5. no TODO/FIXME markers in demo-critical code
    todos: list[str] = []
    for base in SCAN_DIRS:
        for path in iter_files(base):
            for i, line in enumerate(read(path).splitlines(), 1):
                if re.search(r"\b(TODO|FIXME|XXX)\b", line):
                    todos.append(f"{path.relative_to(ROOT)}:{i}")
    report(not todos, "no TODO/FIXME in product code", "clean" if not todos else f"{len(todos)} markers, e.g. {todos[:5]}")

    print()
    if failures:
        print(f"RESULT: FAIL ({len(failures)} check(s))")
        return 1
    print("RESULT: PASS (5/5 static checks)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
