"""Fail when tracked files use a term that GLOSSARY.md says to avoid.

Only terms that never occur in legitimate code are checked. "run", "route" and
"connection" also appear as ordinary verbs and framework names, so they stay a
review judgement call.
"""
import re
import subprocess
import sys

# Each entry mirrors an "_Avoid_" line in GLOSSARY.md.
BANNED = [
    (re.compile(r"\bsegments?\b", re.IGNORECASE), "Leg or Shared stretch"),
    (re.compile(r"\b(shared|maximal) runs?\b", re.IGNORECASE), "Shared stretch"),
]
SKIPPED = ("GLOSSARY.md", "package-lock.json", "uv.lock", ".claude/")


def tracked_files() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files"], check=True, capture_output=True, text=True, encoding="utf-8"
    )
    return [name for name in out.stdout.splitlines() if not name.startswith(SKIPPED)
            and not name.endswith(SKIPPED)]


def main() -> int:
    hits = 0
    for name in tracked_files():
        try:
            with open(name, encoding="utf-8") as handle:
                lines = handle.readlines()
        except (UnicodeDecodeError, FileNotFoundError, IsADirectoryError):
            continue
        for number, line in enumerate(lines, start=1):
            for pattern, preferred in BANNED:
                match = pattern.search(line)
                if match:
                    hits += 1
                    print(f"{name}:{number}: avoid '{match.group(0)}', use {preferred} (GLOSSARY.md)")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
