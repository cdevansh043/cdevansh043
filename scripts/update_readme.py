"""Orchestrates live telemetry fetch, animated SVG generation, and README sync.

Automatically populates The Garage (`<!--GARAGE:start-->`), the full repository
table (`<!--ALLREPOS:start-->`), Race Control links (`<!--F1:start-->` /
`<!--REPOS:start-->`), and the sync timestamp (`<!--UPDATED:start-->`).

Standard library only — zero external dependencies required in CI.
"""
from __future__ import annotations

import html
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

# Ensure sibling imports work when invoked as `python3 scripts/update_readme.py`
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from fetch_data import USER, collect_telemetry  # noqa: E402
from generate_svgs import generate_all  # noqa: E402

README_PATH = Path("README.md")
GARAGE_MAX = 6

# Optional display enhancements for specific repos.
# New repos do NOT need to be added here — they appear automatically using
# their GitHub description, primary language, topics, stars, and homepage URL.
GARAGE_OVERRIDES: dict[str, dict[str, Any]] = {
    "exhume": {
        "title": "⛏️ Exhume",
        "description": (
            "Legacy **C** codebase archaeology engine extracting **AST call graphs** "
            "via `tree-sitter`, with browser visualization, git history, and AI explanations "
            "in development."
        ),
        "tags": ["Python", "tree-sitter", "C", "Static Analysis"],
    },
    "f1-pit-stop-predictor": {
        "title": "🏎️ F1 Pit Stop Predictor",
        "description": (
            "Supervised **XGBoost** classifier predicting optimal pit laps across "
            "**51,472 laps** and **46 Grand Prix** weekends (2023–24 telemetry). "
            "Pit-class F1 `~0.82`, top driver: `lap_time_delta` (`0.521`)."
        ),
        "badge": ("ROC--AUC-0.994", "A855F7"),
        "tags": ["Python", "XGBoost", "Telemetry", "Scikit-Learn"],
    },
    "neural-cast": {
        "title": "📡 Neural-Cast",
        "description": (
            "Generative bandwidth protocol (**ET Gen AI Hackathon 2025**) transmitting "
            "**478 3D facial landmarks** over WebSockets (`~1,500 → <20 Kbps`, "
            "**98% reduction**)."
        ),
        "badge": ("DEMO-LIVE", "E10600"),
        "tags": ["React", "Three.js", "FastAPI", "MediaPipe"],
    },
    "advanced-mini-complier": {
        "title": "⚙️ Advanced Mini Compiler",
        "description": (
            "Custom language interpreter & compiler in **C** (`45 KB+`): "
            "ints/floats/strings, arrays, logical & compound operators, loops, "
            "interactive **REPL**, and **symbol table views**."
        ),
        "badge": ("LANG-PURE_C", "9FB4CC"),
        "tags": ["C", "Compilers", "AST", "REPL"],
    },
    "city-traffic-sim-dsa": {
        "title": "🚦 City Traffic Simulator",
        "description": (
            "Terminal-based urban traffic & emergency dispatch engine combining "
            "**Queue**, **Priority Queue**, and **Stack** (event log & undo) in real time."
        ),
        "badge": ("DSA-C++", "FF2D75"),
        "tags": ["C++", "Queues", "Priority Queue", "Stack"],
    },
}

LANG_BADGE_COLORS = {
    "C": "9FB4CC",
    "C++": "FF2D75",
    "Python": "00E5FF",
    "JavaScript": "FFD600",
    "TypeScript": "3B82F6",
    "CSS": "A855F7",
    "HTML": "FF6B35",
    "CMake": "00E676",
    "Shell": "00E676",
    "Other": "64748B",
}


def replace_block(text: str, tag: str, body: str) -> str:
    pattern = rf"(<!--{tag}:start-->).*?(<!--{tag}:end-->)"
    if not re.search(pattern, text, flags=re.S):
        return text
    return re.sub(pattern, lambda m: f"{m[1]}\n{body}\n{m[2]}", text, flags=re.S)


def _parse_iso(ts: str) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def _pretty_name(repo_name: str) -> str:
    tokens = [t for t in re.split(r"[-_]+", repo_name.strip()) if t]
    if not tokens:
        return repo_name
    return " ".join(t.title() if t.islower() else t for t in tokens)


def _auto_badge(repo: dict[str, Any], now: datetime) -> tuple[str, str]:
    pushed = _parse_iso(repo.get("pushed_at", ""))
    created = _parse_iso(repo.get("created_at", ""))
    if created and (now - created).days <= 14:
        return ("STATUS-NEW", "00E5FF")
    if pushed and (now - pushed).days <= 30:
        return ("STATUS-ACTIVE", "00E676")
    lang = repo.get("language") or "CODE"
    col = LANG_BADGE_COLORS.get(lang, "64748B")
    safe_lang = quote(lang.upper().replace("-", "--").replace(" ", "_"), safe="+_")
    return (f"STACK-{safe_lang}", col)


def _eligible_repos(data: dict[str, Any]) -> list[dict[str, Any]]:
    owner = (data.get("profile", {}).get("login") or USER).lower()
    repos = [
        r for r in data.get("repos", [])
        if r.get("name", "").lower() != owner and not r.get("archived", False)
    ]
    repos.sort(key=lambda r: r.get("pushed_at") or "", reverse=True)
    return repos


def format_garage_html(data: dict[str, Any], max_cards: int = GARAGE_MAX) -> str:
    repos = _eligible_repos(data)[:max_cards]
    if not repos:
        return "_No public repositories found yet._"

    now = datetime.now(timezone.utc)
    cards: list[str] = []

    for r in repos:
        name = r.get("name", "")
        key = name.lower()
        ov = GARAGE_OVERRIDES.get(key, {})

        url = r.get("html_url", f"https://github.com/{USER}/{name}")
        title = ov.get("title") or f"📦 {_pretty_name(name)}"
        badge_txt, badge_col = ov.get("badge") or _auto_badge(r, now)
        badge_url = f"https://img.shields.io/badge/{badge_txt}-{badge_col}?style=flat-square&labelColor=0e131b"

        desc = (
            ov.get("description")
            or (html.escape(r.get("description", "").strip(), quote=False))
            or f"Public `{r.get('language') or 'code'}` repository — updated `{(r.get('pushed_at') or '')[:10]}`."
        )

        # Tags: override list, else primary language + GitHub topics
        tags = ov.get("tags")
        if not tags:
            tags = []
            if r.get("language") and r["language"] != "Other":
                tags.append(r["language"])
            for t in r.get("topics") or []:
                if t.lower() not in {x.lower() for x in tags}:
                    tags.append(t)
                if len(tags) >= 4:
                    break
            if not tags:
                tags = ["Code"]
        tags_md = " ".join(f"`{t}`" for t in tags[:4])

        extras: list[str] = []
        homepage = (r.get("homepage") or "").strip()
        if homepage:
            if not homepage.startswith(("http://", "https://")):
                homepage = f"https://{homepage}"
            extras.append(f'<a href="{html.escape(homepage, quote=True)}">Live demo →</a>')
        stars = int(r.get("stargazers_count", 0))
        if stars > 0:
            extras.append(f"★ {stars}")
        pushed = (r.get("pushed_at") or "")[:10]
        if pushed:
            extras.append(f"`{pushed}`")

        footer_line = f"{tags_md} &nbsp;·&nbsp; {' · '.join(extras)}" if extras else tags_md

        # Split emoji prefix if present so the repo name stays clean inside the link
        parts = title.split(" ", 1)
        if len(parts) == 2 and not parts[0].isascii():
            heading = f"### {parts[0]} [{parts[1]}]({url}) &nbsp; ![badge]({badge_url})"
        else:
            heading = f"### [{title}]({url}) &nbsp; ![badge]({badge_url})"

        cards.append(f'<td width="50%" valign="top">\n\n{heading}\n\n{desc}\n\n{footer_line}\n\n</td>')

    rows: list[str] = ["<table>"]
    for i in range(0, len(cards), 2):
        rows.append("<tr>")
        rows.append(cards[i])
        if i + 1 < len(cards):
            rows.append(cards[i + 1])
        else:
            rows.append('<td width="50%" valign="top"></td>')
        rows.append("</tr>")
    rows.append("</table>")
    return "\n".join(rows)


def format_all_repos_table(data: dict[str, Any]) -> str:
    repos = _eligible_repos(data)
    if not repos:
        return "_No public repositories found._"
    lines = [
        "| Repository | Stack | Description | Updated |",
        "| :--- | :---: | :--- | :---: |",
    ]
    for r in repos:
        lang = r.get("language") or "Code"
        pushed = (r.get("pushed_at") or "")[:10]
        desc = (r.get("description") or "—").replace("|", "\\|").replace("\n", " ").strip()
        if len(desc) > 90:
            desc = desc[:89].rstrip() + "…"
        homepage = (r.get("homepage") or "").strip()
        if homepage and not homepage.startswith(("http://", "https://")):
            homepage = f"https://{homepage}"
        link = f"[{r['name']}]({r['html_url']})" + (f" · [demo]({homepage})" if homepage else "")
        lines.append(f"| {link} | `{lang}` | {desc} | `{pushed}` |")
    return "\n".join(lines)


def format_f1_summary(data: dict) -> str:
    f1 = data.get("f1", {})
    next_race = f1.get("next_race")
    last_race = f1.get("last_race")
    season = f1.get("season", "")

    if next_race:
        days = int(next_race.get("days_until", 0))
        when = "**race day**" if days == 0 else f"in **{days} day{'s' if days != 1 else ''}**"
        return (
            f"**Next Grand Prix:** {next_race['name']} ({next_race.get('circuit', '')}) "
            f"{when} · `{next_race['date']}`"
        )
    if last_race and last_race.get("podium"):
        p1 = last_race["podium"][0]
        return (
            f"**{season} Season Finale:** {last_race['name']} (`{last_race['date']}`) · "
            f"Winner: **{p1['code']}** ({p1['team']})"
        )
    return "Off season — awaiting the next FIA calendar."


def format_repos_table(data: dict) -> str:
    repos = _eligible_repos(data)[:5]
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


def sync_readme(data: dict[str, Any]) -> None:
    if not README_PATH.exists():
        return
    text = README_PATH.read_text(encoding="utf-8")
    text = replace_block(text, "GARAGE", format_garage_html(data))
    text = replace_block(text, "ALLREPOS", format_all_repos_table(data))
    text = replace_block(text, "F1", format_f1_summary(data))
    text = replace_block(text, "REPOS", format_repos_table(data))
    text = replace_block(
        text,
        "UPDATED",
        f"<sub>Telemetry last synced: **{data.get('updated_at', 'N/A')}**</sub>",
    )
    README_PATH.write_text(text, encoding="utf-8")


def main() -> None:
    data = collect_telemetry()
    generated = generate_all(data)
    print(f"Generated {len(generated)} SVGs")
    sync_readme(data)
    print(f"Updated {README_PATH}")


if __name__ == "__main__":
    main()
