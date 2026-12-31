"""Fetches live GitHub and Formula 1 telemetry data with graceful caching.

Uses Python standard library only so GitHub Actions requires zero pip installs.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

USER = os.getenv("PROFILE_USER", "cdevansh043")
CACHE_PATH = Path("data/telemetry.json")


def _http_get_text(url: str, token: str | None = None, timeout: int = 20) -> str:
    headers = {
        "User-Agent": f"{USER}-pitwall-profile",
        "Accept": "application/vnd.github+json, application/json, text/html",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _http_get_json(url: str, token: str | None = None, timeout: int = 20) -> Any:
    return json.loads(_http_get_text(url, token=token, timeout=timeout))


_REMOVED_PROFILE_KEYS = ("followers", "following")
_REMOVED_REPO_KEYS = ("stargazers_count", "forks_count")
_REMOVED_CONTRIB_KEYS = ("current_streak",)


def strip_removed_keys(data: dict[str, Any]) -> dict[str, Any]:
    """Drop retired counters (followers, stars, forks, current streak) from a snapshot."""
    profile = data.get("profile")
    if isinstance(profile, dict):
        for key in _REMOVED_PROFILE_KEYS:
            profile.pop(key, None)
    repos = data.get("repos")
    if isinstance(repos, list):
        for repo in repos:
            if isinstance(repo, dict):
                for key in _REMOVED_REPO_KEYS:
                    repo.pop(key, None)
    contrib = data.get("contributions")
    if isinstance(contrib, dict):
        for key in _REMOVED_CONTRIB_KEYS:
            contrib.pop(key, None)
    return data


def load_cache() -> dict[str, Any]:
    if CACHE_PATH.exists():
        try:
            loaded = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                return strip_removed_keys(loaded)
        except Exception:
            pass
    return {}


def save_cache(data: dict[str, Any]) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def fetch_github_profile(token: str | None) -> dict[str, Any]:
    u = _http_get_json(f"https://api.github.com/users/{USER}", token=token)
    return {
        "login": u.get("login", USER),
        "name": u.get("name") or "Devansh Chauhan",
        "bio": u.get("bio") or "",
        "location": u.get("location") or "India",
        "public_repos": int(u.get("public_repos", 0)),
        "created_at": u.get("created_at", ""),
    }


def fetch_repos_and_languages(token: str | None) -> tuple[list[dict[str, Any]], dict[str, int] | None]:
    raw = _http_get_json(
        f"https://api.github.com/users/{USER}/repos?sort=pushed&per_page=100",
        token=token,
    )
    repos: list[dict[str, Any]] = []
    lang_bytes: dict[str, int] = {}
    lang_failed = False

    for r in raw:
        if r.get("fork"):
            continue
        name = r.get("name", "")
        repos.append(
            {
                "name": name,
                "html_url": r.get("html_url", f"https://github.com/{USER}/{name}"),
                "description": r.get("description") or "",
                "language": r.get("language") or "Other",
                "size": int(r.get("size", 0)),
                "pushed_at": r.get("pushed_at", ""),
                "created_at": r.get("created_at", ""),
                "homepage": r.get("homepage") or "",
                "archived": bool(r.get("archived", False)),
                "topics": list(r.get("topics") or []),
            }
        )
        # Skip the profile README repo itself from language telemetry so code projects shine
        if name.lower() == USER.lower():
            continue
        langs_url = r.get("languages_url")
        if langs_url:
            try:
                per_repo = _http_get_json(langs_url, token=token)
                for lang, b in per_repo.items():
                    lang_bytes[lang] = lang_bytes.get(lang, 0) + int(b)
            except Exception as exc:
                lang_failed = True
                print(f"[warn] languages fetch failed for {name}: {exc}")

    return repos, (None if lang_failed else lang_bytes)


def fetch_contributions() -> dict[str, Any]:
    html = _http_get_text(f"https://github.com/users/{USER}/contributions")

    # Parse exact per-day counts from tooltip text paired with component IDs
    day_entries = re.findall(
        r'data-date="(\d{4}-\d{2}-\d{2})"\s+id="(contribution-day-component-\d+-\d+)"[^>]*data-level="(\d)"',
        html,
    )
    if not day_entries:
        # Fallback if attribute ordering changes
        cells = re.findall(r"<td\b[^>]*contribution-day-component[^>]*>", html)
        day_entries = []
        for cell in cells:
            dm = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', cell)
            im = re.search(r'id="(contribution-day-component-\d+-\d+)"', cell)
            lm = re.search(r'data-level="(\d)"', cell)
            if dm and im and lm:
                day_entries.append((dm.group(1), im.group(1), lm.group(1)))

    tooltip_map: dict[str, int] = {}
    for cid, text in re.findall(r'for="(contribution-day-component-\d+-\d+)"[^>]*>([^<]+)</tool-tip>', html):
        clean = text.strip()
        if clean.lower().startswith("no contribution"):
            tooltip_map[cid] = 0
        else:
            num = re.search(r"(\d+)", clean)
            tooltip_map[cid] = int(num.group(1)) if num else 0

    daily: list[dict[str, Any]] = []
    for date_str, cid, level_str in day_entries:
        count = tooltip_map.get(cid, int(level_str))
        daily.append({"date": date_str, "level": int(level_str), "count": count})

    daily.sort(key=lambda x: x["date"])

    # Compute total, active days, streaks, weekly buckets
    total = sum(d["count"] for d in daily)
    h2_match = re.search(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", html, re.I)
    if h2_match:
        parsed_total = int(h2_match.group(1).replace(",", ""))
        if parsed_total > 0:
            total = parsed_total

    active_days = sum(1 for d in daily if d["count"] > 0 or d["level"] > 0)

    longest_streak = 0
    cur = 0
    peak_day_count = 0
    peak_day_date = ""
    for d in daily:
        c = d["count"]
        if c > peak_day_count:
            peak_day_count = c
            peak_day_date = d["date"]
        if c > 0 or d["level"] > 0:
            cur += 1
            if cur > longest_streak:
                longest_streak = cur
        else:
            cur = 0

    # Bucket into ~52 weekly totals anchored by ISO week start
    weekly_map: dict[str, int] = {}
    for d in daily:
        dt = datetime.strptime(d["date"], "%Y-%m-%d").date()
        week_start = (dt - timedelta(days=dt.weekday())).isoformat()
        weekly_map[week_start] = weekly_map.get(week_start, 0) + d["count"]
    weekly = [{"week": w, "count": weekly_map[w]} for w in sorted(weekly_map.keys())][-52:]

    return {
        "total": total,
        "active_days": active_days,
        "longest_streak": longest_streak,
        "peak_day_count": peak_day_count,
        "peak_day_date": peak_day_date,
        "weekly": weekly,
        "days_tracked": len(daily),
    }


def fetch_f1_data() -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    result: dict[str, Any] = {
        "season": now.year,
        "next_race": None,
        "last_race": None,
        "driver_standings": [],
        "constructor_standings": [],
        "total_rounds": 0,
        "completed_rounds": 0,
    }

    # Check next race across current year then next year
    for year in (now.year, now.year + 1):
        try:
            payload = _http_get_json(f"https://api.jolpi.ca/ergast/f1/{year}.json")
            races = payload["MRData"]["RaceTable"]["Races"]
            if year == now.year:
                result["total_rounds"] = len(races)
            for race in races:
                time_part = race.get("time") or "00:00:00Z"
                start = datetime.fromisoformat(f"{race['date']}T{time_part}".replace("Z", "+00:00"))
                if start > now and result["next_race"] is None:
                    days = (start.date() - now.date()).days
                    result["next_race"] = {
                        "season": year,
                        "round": int(race.get("round", 0)),
                        "name": race.get("raceName", "Grand Prix"),
                        "circuit": race.get("Circuit", {}).get("circuitName", ""),
                        "locality": race.get("Circuit", {}).get("Location", {}).get("locality", ""),
                        "country": race.get("Circuit", {}).get("Location", {}).get("country", ""),
                        "date": race.get("date", ""),
                        "days_until": max(0, days),
                    }
                    break
            if result["next_race"] is not None:
                break
        except Exception as exc:
            print(f"[warn] F1 calendar {year} failed: {exc}")

    # Last completed race results (try current year, fall back to previous year)
    for year in (now.year, now.year - 1):
        try:
            last_payload = _http_get_json(f"https://api.jolpi.ca/ergast/f1/{year}/last/results.json")
            races = last_payload["MRData"]["RaceTable"]["Races"]
            if races:
                r = races[0]
                podium = []
                for res in r.get("Results", [])[:3]:
                    podium.append(
                        {
                            "pos": int(res.get("position", 0)),
                            "code": res.get("Driver", {}).get("code") or res.get("Driver", {}).get("familyName", "")[:3].upper(),
                            "name": f"{res.get('Driver', {}).get('givenName', '')} {res.get('Driver', {}).get('familyName', '')}".strip(),
                            "team": res.get("Constructor", {}).get("name", ""),
                            "time": (res.get("Time") or {}).get("time") or res.get("status", ""),
                        }
                    )
                result["season"] = int(r.get("season", year))
                result["completed_rounds"] = int(r.get("round", 0))
                result["last_race"] = {
                    "season": int(r.get("season", year)),
                    "round": int(r.get("round", 0)),
                    "name": r.get("raceName", "Grand Prix"),
                    "circuit": r.get("Circuit", {}).get("circuitName", ""),
                    "country": r.get("Circuit", {}).get("Location", {}).get("country", ""),
                    "date": r.get("date", ""),
                    "podium": podium,
                }
                break
        except Exception as exc:
            print(f"[warn] F1 last race {year} failed: {exc}")

    # Standings for that season
    season = result["season"]
    try:
        ds_payload = _http_get_json(f"https://api.jolpi.ca/ergast/f1/{season}/driverStandings.json?limit=3")
        lists = ds_payload["MRData"]["StandingsTable"]["StandingsLists"]
        if lists:
            for item in lists[0].get("DriverStandings", [])[:3]:
                result["driver_standings"].append(
                    {
                        "pos": int(item.get("position", 0)),
                        "code": item.get("Driver", {}).get("code") or item.get("Driver", {}).get("familyName", "")[:3].upper(),
                        "name": f"{item.get('Driver', {}).get('givenName', '')} {item.get('Driver', {}).get('familyName', '')}".strip(),
                        "team": item.get("Constructors", [{}])[0].get("name", ""),
                        "points": float(item.get("points", 0)),
                        "wins": int(item.get("wins", 0)),
                    }
                )
    except Exception as exc:
        print(f"[warn] F1 driver standings failed: {exc}")

    try:
        cs_payload = _http_get_json(f"https://api.jolpi.ca/ergast/f1/{season}/constructorStandings.json?limit=3")
        lists = cs_payload["MRData"]["StandingsTable"]["StandingsLists"]
        if lists:
            for item in lists[0].get("ConstructorStandings", [])[:3]:
                result["constructor_standings"].append(
                    {
                        "pos": int(item.get("position", 0)),
                        "name": item.get("Constructor", {}).get("name", ""),
                        "points": float(item.get("points", 0)),
                        "wins": int(item.get("wins", 0)),
                    }
                )
    except Exception as exc:
        print(f"[warn] F1 constructor standings failed: {exc}")

    return result


def collect_telemetry() -> dict[str, Any]:
    token = os.getenv("GITHUB_TOKEN") or None
    cache = load_cache()
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    data: dict[str, Any] = dict(cache)
    data["updated_at"] = now_iso
    data["updated_date"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    try:
        data["profile"] = fetch_github_profile(token)
    except Exception as exc:
        print(f"[warn] profile fetch failed: {exc}")

    try:
        repos, langs = fetch_repos_and_languages(token)
        if repos:
            data["repos"] = repos
        if langs:
            data["languages"] = langs
    except Exception as exc:
        print(f"[warn] repos fetch failed: {exc}")

    try:
        contrib = fetch_contributions()
        if contrib.get("days_tracked", 0) > 0:
            data["contributions"] = contrib
    except Exception as exc:
        print(f"[warn] contributions fetch failed: {exc}")

    try:
        f1 = fetch_f1_data()
        if f1.get("next_race") or f1.get("last_race"):
            data["f1"] = f1
    except Exception as exc:
        print(f"[warn] F1 fetch failed: {exc}")

    save_cache(data)
    return data


if __name__ == "__main__":
    snapshot = collect_telemetry()
    print(f"Saved telemetry snapshot -> {CACHE_PATH} ({snapshot.get('updated_at')})")
