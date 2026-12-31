"""Decide whether generated files contain a substantive change.

Timestamps are stripped before comparing. If nothing substantive changed, the
checked-out versions of the generated files are restored and ``changed=false``
is printed; otherwise ``changed=true`` is printed.
"""
import os
import re
import subprocess
import sys

DEFAULT_PATHS = ["assets", "data", "README.md"]

TIMESTAMP_PATTERNS = [
    # README sync block body
    re.compile(r"<!--UPDATED:start-->.*?<!--UPDATED:end-->", re.DOTALL),
    # telemetry.json
    re.compile(r'"updated_at"\s*:\s*"[^"]*"'),
    re.compile(r'"updated_date"\s*:\s*"[^"]*"'),
    # footer.svg
    re.compile(r"LAST SYNC:[^<\n]*"),
    # header status line: trailing "· YYYY-MM-DD"
    re.compile(r"·\s*\d{4}-\d{2}-\d{2}(?=\s*(?:<|\n|$))"),
]


def normalize(text: str) -> str:
    """Remove timestamp fragments so only substantive content remains."""
    for pattern in TIMESTAMP_PATTERNS:
        text = pattern.sub("", text)
    return text


def has_substantive_change(old: str, new: str) -> bool:
    return normalize(old) != normalize(new)


def _expand(paths):
    files = []
    for p in paths:
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                files.extend(os.path.join(root, n) for n in sorted(names)
                             if n != ".DS_Store")
        elif os.path.exists(p):
            files.append(p)
    return sorted(files)


def _head_version(path):
    """Return the HEAD content of path, or None if it has no HEAD version."""
    result = subprocess.run(
        ["git", "show", f"HEAD:{path}"], capture_output=True,
        text=True, encoding="utf-8",
    )
    return result.stdout if result.returncode == 0 else None


def main(paths=None) -> int:
    paths = list(paths) if paths else list(DEFAULT_PATHS)
    changed = False
    for f in _expand(paths):
        old = _head_version(f)
        if old is None:
            changed = True
            break
        with open(f, encoding="utf-8") as fh:
            new = fh.read()
        if has_substantive_change(old, new):
            changed = True
            break
    if not changed:
        subprocess.run(["git", "checkout", "--", *paths], check=True)
    print("changed=true" if changed else "changed=false")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
