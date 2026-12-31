"""Tests for scripts/fetch_data.py using fixtures only (no network)."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import fetch_data  # noqa: E402
from tests.helpers import NoNetwork  # noqa: E402

FIX = Path(__file__).resolve().parent / "fixtures"
REMOVED = ("followers", "following", "stargazers_count", "forks_count", "current_streak")
FIXED_NOW = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)


class _FixedDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        return FIXED_NOW if tz else FIXED_NOW.replace(tzinfo=None)


def _read(name):
    return (FIX / name).read_text(encoding="utf-8")


def fake_http_get_text(url, token=None, timeout=20):
    if url.endswith("/contributions"):
        return _read("contributions.html")
    if url.startswith("https://api.github.com/users/") and url.endswith("/repos?sort=pushed&per_page=100"):
        return _read("github_repos.json")
    if url.startswith("https://api.github.com/repos/") and url.endswith("/languages"):
        repo = url.split("/")[-2]
        path = FIX / f"github_languages_{repo}.json"
        return path.read_text(encoding="utf-8") if path.exists() else "{}"
    if url.startswith("https://api.github.com/users/"):
        return _read("github_user.json")
    if "last/results" in url:
        return _read("jolpica_last_results.json")
    if "driverStandings" in url:
        return _read("jolpica_driver_standings.json")
    if "constructorStandings" in url:
        return _read("jolpica_constructor_standings.json")
    if url.startswith("https://api.jolpi.ca/ergast/f1/") and url.endswith(".json"):
        return _read("jolpica_calendar.json")
    raise AssertionError(f"unexpected URL {url}")


def failing_http_get_text(url, token=None, timeout=20):
    raise OSError("simulated outage")


class FetchDataTests(NoNetwork):
    def setUp(self):
        super().setUp()
        p = mock.patch.object(fetch_data, "_http_get_text", fake_http_get_text)
        p.start()
        self.addCleanup(p.stop)

    def test_profile_parsed_without_removed_keys(self):
        profile = fetch_data.fetch_github_profile(None)
        self.assertEqual(profile["login"], "cdevansh043")
        self.assertEqual(profile["name"], "Devansh Chauhan")
        self.assertEqual(profile["public_repos"], 11)
        for key in REMOVED:
            self.assertNotIn(key, profile)

    def test_repos_skip_forks_and_drop_counters(self):
        repos, langs = fetch_data.fetch_repos_and_languages(None)
        names = [r["name"] for r in repos]
        self.assertNotIn("ai-engineering-from-scratch", names)
        self.assertIn("exhume", names)
        for repo in repos:
            for key in REMOVED:
                self.assertNotIn(key, repo)

    def test_languages_aggregated_and_profile_repo_skipped(self):
        _, langs = fetch_data.fetch_repos_and_languages(None)
        self.assertIsInstance(langs, dict)
        expected = {}
        for repo in ("f1-pit-stop-predictor", "exhume", "100DaysOfDSA"):
            data = json.loads(_read(f"github_languages_{repo}.json"))
            for k, v in data.items():
                expected[k] = expected.get(k, 0) + v
        self.assertEqual(langs, expected)

    def test_contributions_parsed(self):
        c = fetch_data.fetch_contributions()
        self.assertGreater(c["days_tracked"], 0)
        self.assertGreaterEqual(c["total"], 0)
        self.assertIn("longest_streak", c)
        self.assertLessEqual(c["longest_streak"], c["days_tracked"])
        self.assertLessEqual(len(c["weekly"]), 52)
        self.assertNotIn("current_streak", c)

    def test_f1_parsed(self):
        with mock.patch.object(fetch_data, "datetime", _FixedDatetime):
            f1 = fetch_data.fetch_f1_data()
        self.assertEqual(f1["season"], 2026)
        self.assertIsNotNone(f1["next_race"])
        self.assertGreaterEqual(f1["next_race"]["days_until"], 0)
        self.assertIsNotNone(f1["last_race"])
        self.assertLessEqual(len(f1["last_race"]["podium"]), 3)
        self.assertEqual(len(f1["driver_standings"]), 3)
        self.assertEqual(len(f1["constructor_standings"]), 3)

    def test_collect_telemetry_strips_removed_keys_from_cache_and_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "telemetry.json"
            cache.write_text(json.dumps({
                "profile": {"login": "x", "followers": 5, "following": 2},
                "repos": [{"name": "a", "stargazers_count": 3, "forks_count": 1}],
                "contributions": {"total": 1, "current_streak": 4, "longest_streak": 9},
            }), encoding="utf-8")
            with mock.patch.object(fetch_data, "CACHE_PATH", cache):
                data = fetch_data.collect_telemetry()
                saved = json.loads(cache.read_text(encoding="utf-8"))
        for snapshot in (data, saved):
            text = json.dumps(snapshot)
            for key in REMOVED:
                self.assertNotIn(f'"{key}"', text)
            self.assertIn("longest_streak", snapshot["contributions"])

    def test_failed_fetch_falls_back_to_cache(self):
        cached = {
            "profile": {"login": "cached-user", "public_repos": 3},
            "repos": [{"name": "cached-repo"}],
            "languages": {"Python": 10},
            "contributions": {"total": 7, "longest_streak": 2, "days_tracked": 5},
            "f1": {"season": 2025, "next_race": None, "last_race": {"name": "Old GP"}},
        }
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp) / "telemetry.json"
            cache.write_text(json.dumps(cached), encoding="utf-8")
            with mock.patch.object(fetch_data, "CACHE_PATH", cache), \
                    mock.patch.object(fetch_data, "_http_get_text", failing_http_get_text):
                data = fetch_data.collect_telemetry()
        self.assertEqual(data["profile"], cached["profile"])
        self.assertEqual(data["repos"], cached["repos"])
        self.assertEqual(data["languages"], cached["languages"])
        self.assertEqual(data["contributions"], cached["contributions"])
        self.assertEqual(data["f1"]["last_race"], {"name": "Old GP"})
        self.assertIn("updated_at", data)


if __name__ == "__main__":
    unittest.main()
