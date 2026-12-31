"""Tests for the Garage config loader and renderer in scripts/update_readme.py."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import update_readme as ur  # noqa: E402
from tests.helpers import for_all  # noqa: E402

REQUIRED_REPOS = [
    "exhume",
    "f1-pit-stop-predictor",
    "neural-cast",
    "ai-agent-security-fix",
    "advanced-mini-complier",
]
CARD_OPEN = '<td width="50%" valign="top">\n\n###'
LETTERS = "abcdefghijklmnopqrstuvwxyz"


def _write_config(directory, content):
    path = os.path.join(directory, "garage.json")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content if isinstance(content, str) else json.dumps(content))
    return path


def _project(**over):
    p = {"repo": "r", "title": "T", "emoji": None, "description": "d",
         "tags": ["a"], "demo_url": None, "badge": None}
    p.update(over)
    return p


def _render(projects, repos):
    with contextlib.redirect_stdout(io.StringIO()) as buf:
        out = ur.format_garage_html(projects, repos)
    return out, buf.getvalue()


def _word(rng, n=8):
    return "".join(rng.choice(LETTERS) for _ in range(n))


def _gen_projects(rng):
    names = rng.sample(range(10000), rng.randint(1, 8))
    return [_project(repo=f"repo{n}x", title=f"Title{n}x", description=f"desc {_word(rng)}")
            for n in names]


class GarageConfigTests(unittest.TestCase):
    def test_shipped_config_order_and_schema(self):
        projects = ur.load_garage_config()
        self.assertEqual([p["repo"] for p in projects], REQUIRED_REPOS)
        for p in projects:
            for field in ("repo", "title", "emoji", "description", "tags", "demo_url", "badge"):
                self.assertIn(field, p)
            self.assertTrue(p["title"].strip())
            self.assertTrue(p["description"].strip())
            self.assertLessEqual(len(p["tags"]), ur.MAX_TAGS)

    def test_missing_config_raises(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ur.GarageConfigError):
                ur.load_garage_config(os.path.join(d, "nope.json"))

    def test_invalid_configs_raise(self):
        bad = [
            "{not json",
            {"projects": []},
            {"projects": "x"},
            {"projects": [_project(repo="")]},
            {"projects": [_project(description=None)]},
            {"projects": [_project(tags=["a"] * 5)]},
            {"projects": [_project(demo_url="http://x.io")]},
            {"projects": [_project(badge={"text": "x", "color": "zzz"})]},
        ]
        with tempfile.TemporaryDirectory() as d:
            for content in bad:
                with self.subTest(content=content):
                    path = _write_config(d, content)
                    with self.assertRaises(ur.GarageConfigError):
                        ur.load_garage_config(path)

    def test_error_names_project_index_and_field(self):
        with tempfile.TemporaryDirectory() as d:
            path = _write_config(d, {"projects": [_project(), _project(title="")]})
            with self.assertRaises(ur.GarageConfigError) as cm:
                ur.load_garage_config(path)
        self.assertIn("project 1", str(cm.exception))
        self.assertIn("title", str(cm.exception))


class GarageRenderTests(unittest.TestCase):
    def test_missing_repo_warns_and_renders_from_config(self):
        out, printed = _render([_project(repo="ghost", title="Ghost", description="boo")], {})
        self.assertIn("[warn]", printed)
        self.assertIn("ghost", printed)
        self.assertIn("Ghost", out)
        self.assertIn("boo", out)
        self.assertIn(f"https://github.com/{ur.USER}/ghost", out)

    def test_present_repo_uses_api_url_without_warning(self):
        repos = {"r": {"html_url": "https://github.com/u/r", "stargazers_count": 9}}
        out, printed = _render([_project()], repos)
        self.assertNotIn("[warn]", printed)
        self.assertIn("https://github.com/u/r", out)

    def test_shipped_config_renders_five_cards_in_order(self):
        out, _ = _render(ur.load_garage_config(), {})
        self.assertEqual(out.count(CARD_OPEN), 5)
        positions = [out.index(f"/{r})") for r in REQUIRED_REPOS]
        self.assertEqual(positions, sorted(positions))


class GarageProperties(unittest.TestCase):
    def test_property_5_garage_follows_config_exactly(self):
        # Feature: profile-improvements, Property 5
        def gen(rng):
            projects = _gen_projects(rng)
            repos = {}
            for p in projects:
                if rng.random() < 0.6:  # some configured repos are missing
                    repos[p["repo"]] = {"html_url": f"https://github.com/u/{p['repo']}",
                                        "stargazers_count": rng.randint(0, 999)}
            for _ in range(rng.randint(0, 5)):  # extra, unconfigured repos
                n = f"extra{rng.randint(0, 10**6)}z"
                repos[n] = {"html_url": f"https://github.com/u/{n}", "stargazers_count": 1}
            return projects, repos

        def prop(value):
            projects, repos = value
            out, _ = _render(projects, repos)
            self.assertEqual(out.count(CARD_OPEN), len(projects))
            positions = [out.index(f"[{p['title']}](") for p in projects]
            self.assertEqual(positions, sorted(positions))
            for name in repos:
                if name.startswith("extra"):
                    self.assertNotIn(name, out)

        for_all(gen, prop, n=200)

    def test_property_6_garage_cards_show_no_star_count(self):
        # Feature: profile-improvements, Property 6
        def gen(rng):
            projects = _gen_projects(rng)
            repos = {p["repo"]: {"html_url": f"https://github.com/u/{p['repo']}",
                                 "stargazers_count": rng.randint(7_000_000, 9_999_999)}
                     for p in projects}
            return projects, repos

        def prop(value):
            projects, repos = value
            out, _ = _render(projects, repos)
            self.assertNotIn("★", out)
            self.assertNotIn("⭐", out)
            for r in repos.values():
                self.assertNotIn(str(r["stargazers_count"]), out)

        for_all(gen, prop, n=200)


if __name__ == "__main__":
    unittest.main()
