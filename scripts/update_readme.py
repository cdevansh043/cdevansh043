"""Orchestrates live telemetry fetch, animated SVG generation, and README sync.

Standard library only — zero external dependencies required in CI.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

# Ensure sibling imports work when invoked as `python3 scripts/update_readme.py`
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from fetch_data import USER, collect_telemetry  # noqa: E402
from generate_svgs import generate_all  # noqa: E402

README_PATH = Path("README.md")


def replace_block(text: str, tag: str, body: str) -> str:
    pattern = rf"(<!--{tag}:start-->).*?(<!--{tag}:end-->)"
    if not re.search(pattern, text, flags=re.S):
        return text
    return re.sub(pattern, lambda m: f"{m[1]}\n{body}\n{m[2]}", text, flags=re.S)


def format_f1_summary(data: dict) -> str:
    f1 = data.get("f1", {})
    next_race = f1.get("next_race")
    last_race = f1.get("last_race")
    season = f1.get("season", "")

    if next_race:
        days = int(next_race.get("days_until", 0))
        when = "**RACE DAY!**" if days == 0 else f"in **{days} day{'s' if days != 1 else ''}**"
        return (
            f"🚥 **Next Grand Prix:** **{next_race['name']}** ({next_race.get('circuit', '')}) "
            f"{when} · `{next_race['date']}`"
        )
    if last_race and last_race.get("podium"):
        p1 = last_race["podium"][0]
        return (
            f"🏁 **{season} Season Finale:** **{last_race['name']}** (`{last_race['date']}`) · "
            f"Winner: **{p1['code']} ({p1['team']})** — Waiting for next calendar."
        )
    return "🏁 Off season. Waiting for the new FIA calendar."


def format_repos_table(data: dict) -> str:
    repos = [r for r in data.get("repos", []) if r.get("name", "").lower() != USER.lower()][:5]
    if not repos:
        return "_No public repositories found._"
    lines = [
        "| Pos | Repository | Primary Stack | Last Pushed |",
        "| :---: | :--- | :---: | :---: |",
    ]
    for i, r in enumerate(repos, start=1):
        lang = r.get("language") or "Code"
        pushed = (r.get("pushed_at") or "")[:10]
        lines.append(f"| **P{i}** | [{r['name']}]({r['html_url']}) | `{lang}` | `{pushed}` |")
    return "\n".join(lines)


def main() -> None:
    data = collect_telemetry()
    generated = generate_all(data)
    print(f"Generated {len(generated)} SVGs")

    if README_PATH.exists():
        text = README_PATH.read_text(encoding="utf-8")
        text = replace_block(text, "F1", format_f1_summary(data))
        text = replace_block(text, "REPOS", format_repos_table(data))
        text = replace_block(
            text,
            "UPDATED",
            f"<sub>Telemetry last synced: **{data.get('updated_at', 'N/A')}**</sub>",
        )
        README_PATH.write_text(text, encoding="utf-8")
        print(f"Updated {README_PATH}")


if __name__ == "__main__":
    main()
