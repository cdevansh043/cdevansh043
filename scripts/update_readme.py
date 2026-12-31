"""Orchestrates live telemetry fetch, animated SVG generation, and README sync.

Populates The Garage (`<!--GARAGE:start-->`) from `config/garage.json`, the
Race Control summary (`<!--F1:start-->`), the portfolio badge
(`<!--PORTFOLIO:start-->`), and the sync timestamp (`<!--UPDATED:start-->`).

Standard library only — zero external dependencies required in CI.
"""
from __future__ import annotations

import html
import json
import re
import sys
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, TypedDict
from urllib.parse import quote

# Ensure sibling imports work when invoked as `python3 scripts/update_readme.py`
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from fetch_data import USER, collect_telemetry  # noqa: E402
from generate_svgs import generate_all  # noqa: E402

README_PATH = Path("README.md")
GARAGE_CONFIG_PATH = SCRIPTS_DIR.parent / "config" / "garage.json"
MAX_TAGS = 4
PORTFOLIO_URL = "https://cdevansh043.github.io"


class GarageConfigError(Exception):
    """Raised when config/garage.json is missing or invalid."""


class GarageProject(TypedDict):
    repo: str
    title: str
    emoji: str | None
    description: str
    tags: list[str]
    demo_url: str | None
    badge: dict | None


def _is_str(v: Any) -> bool:
    return isinstance(v, str) and bool(v.strip())


def load_garage_config(path: str | Path = GARAGE_CONFIG_PATH) -> list[GarageProject]:
    path = Path(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise GarageConfigError(f"Garage config not found: {path}") from None
    except (OSError, UnicodeDecodeError) as exc:
        raise GarageConfigError(f"Garage config unreadable ({path}): {exc}") from None
    except json.JSONDecodeError as exc:
        raise GarageConfigError(f"Garage config is not valid JSON ({path}): {exc}") from None

    projects = raw.get("projects") if isinstance(raw, dict) else None
    if not isinstance(projects, list) or not projects:
        raise GarageConfigError("Garage config: 'projects' must be a non-empty list")

    result: list[GarageProject] = []
    for i, p in enumerate(projects):
        if not isinstance(p, dict):
            raise GarageConfigError(f"Garage config: project {i} must be an object")
        for field in ("repo", "title", "description"):
            if not _is_str(p.get(field)):
                raise GarageConfigError(
                    f"Garage config: project {i} field '{field}' must be a non-empty string"
                )
        tags = p.get("tags")
        if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
            raise GarageConfigError(f"Garage config: project {i} field 'tags' must be a list of strings")
        if len(tags) > MAX_TAGS:
            raise GarageConfigError(
                f"Garage config: project {i} field 'tags' has {len(tags)} items (max {MAX_TAGS})"
            )
        emoji = p.get("emoji")
        if emoji is not None and not isinstance(emoji, str):
            raise GarageConfigError(f"Garage config: project {i} field 'emoji' must be a string or null")
        demo = p.get("demo_url")
        if demo is not None and not (isinstance(demo, str) and demo.startswith("https://")):
            raise GarageConfigError(f"Garage config: project {i} field 'demo_url' must start with https://")
        badge = p.get("badge")
        if badge is not None:
            if not (
                isinstance(badge, dict)
                and _is_str(badge.get("text"))
                and isinstance(badge.get("color"), str)
                and re.fullmatch(r"[0-9a-fA-F]{6}", badge["color"])
            ):
                raise GarageConfigError(
                    f"Garage config: project {i} field 'badge' must be "
                    '{"text": str, "color": 6-hex}'
                )
        result.append(
            GarageProject(
                repo=p["repo"], title=p["title"], emoji=emoji, description=p["description"],
                tags=list(tags), demo_url=demo, badge=badge,
            )
        )
    return result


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


def _badge_url(badge: dict) -> str:
    text = quote(badge["text"].replace("-", "--").replace(" ", "_"), safe="_")
    return f"https://img.shields.io/badge/{text}-{badge['color']}?style=flat-square&labelColor=0e131b"


def format_garage_html(projects: list[GarageProject], repos_by_name: dict[str, dict[str, Any]]) -> str:
    """Render one card per configured project, in config order. Repo data only supplies the URL."""
    lookup = {k.lower(): v for k, v in repos_by_name.items()}
    cards: list[str] = []

    for proj in projects:
        repo = proj["repo"]
        found = lookup.get(repo.lower())
        if found and found.get("html_url"):
            url = found["html_url"]
        else:
            url = f"https://github.com/{USER}/{repo}"
            if not found:
                print(f"[warn] Garage repo '{repo}' not found in fetched data; using config text only")

        title = html.escape(proj["title"], quote=False)
        emoji = proj.get("emoji")
        badge = proj.get("badge")
        badge_md = f" &nbsp; ![{html.escape(badge['text'], quote=True)}]({_badge_url(badge)})" if badge else ""
        prefix = f"{emoji} " if emoji else ""
        heading = f"### {prefix}[{title}]({url}){badge_md}"

        desc = html.escape(proj["description"], quote=False)
        tags_md = " ".join(f"`{t}`" for t in proj["tags"])
        footer = tags_md
        if proj.get("demo_url"):
            demo = html.escape(proj["demo_url"], quote=True)
            footer = f'{tags_md} &nbsp;·&nbsp; <a href="{demo}">Live demo →</a>' if tags_md else f'<a href="{demo}">Live demo →</a>'

        cards.append(f'<td width="50%" valign="top">\n\n{heading}\n\n{desc}\n\n{footer}\n\n</td>')

    rows: list[str] = ["<table>"]
    for i in range(0, len(cards), 2):
        rows.append("<tr>")
        rows.append(cards[i])
        rows.append(cards[i + 1] if i + 1 < len(cards) else '<td width="50%" valign="top"></td>')
        rows.append("</tr>")
    rows.append("</table>")
    return "\n".join(rows)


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


def check_portfolio(url: str, opener=urllib.request.urlopen, timeout: float = 10) -> bool:
    """Return True only if the URL answers HTTP 200. Never raises."""
    try:
        resp = opener(url, timeout=timeout)
        try:
            status = getattr(resp, "status", None)
            if status is None:
                status = resp.getcode()
            return status == 200
        finally:
            close = getattr(resp, "close", None)
            if callable(close):
                close()
    except BaseException as exc:  # noqa: BLE001 - a failed check must never fail the run
        if isinstance(exc, (KeyboardInterrupt, SystemExit)):
            raise
        return False


def format_portfolio_badge(live: bool) -> str:
    if not live:
        return ""
    return (
        f'<a href="{PORTFOLIO_URL}"><img src="https://img.shields.io/badge/PORTFOLIO-LIVE-00E5FF'
        '?style=for-the-badge&logo=githubpages&logoColor=white" alt="Devansh portfolio site"/></a>'
    )


def sync_readme(
    data: dict[str, Any],
    projects: list[GarageProject],
    portfolio_live: bool = False,
    path: str | Path = README_PATH,
) -> None:
    path = Path(path)
    if not path.exists():
        return
    repos_by_name = {r["name"]: r for r in data.get("repos", []) if r.get("name")}
    text = path.read_text(encoding="utf-8")
    text = replace_block(text, "GARAGE", format_garage_html(projects, repos_by_name))
    text = replace_block(text, "F1", format_f1_summary(data))
    text = replace_block(text, "PORTFOLIO", format_portfolio_badge(portfolio_live))
    text = replace_block(
        text,
        "UPDATED",
        f"<sub>Telemetry last synced: **{data.get('updated_at', 'N/A')}**</sub>",
    )
    path.write_text(text, encoding="utf-8")


def main() -> None:
    try:
        projects = load_garage_config()
    except GarageConfigError as exc:
        print(f"[error] {exc}", file=sys.stderr)
        sys.exit(1)
    data = collect_telemetry()
    generated = generate_all(data)
    print(f"Generated {len(generated)} SVGs")
    portfolio_live = check_portfolio(PORTFOLIO_URL)
    print(f"Portfolio {'live' if portfolio_live else 'unreachable; badge omitted'}")
    sync_readme(data, projects, portfolio_live, README_PATH)
    print(f"Updated {README_PATH}")


if __name__ == "__main__":
    main()
