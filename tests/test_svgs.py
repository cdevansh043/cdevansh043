"""Tests for generated SVGs (Property 10 plus example checks)."""
import copy
import json
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import generate_svgs as gs  # noqa: E402
from tests.helpers import for_all  # noqa: E402

SVG_NS = "{http://www.w3.org/2000/svg}"
SMIL = {"animate", "animateTransform", "animateMotion", "set"}
ROOT = Path(__file__).resolve().parent.parent

# Each generate_all run writes 11 files; 200 full runs stay fast, so n=200.
RUNS = 200


def _load_real():
    return json.loads((ROOT / "data" / "telemetry.json").read_text(encoding="utf-8"))


def _word(rng, lo=1, hi=12):
    chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 -_&<>\"'é"
    return "".join(rng.choice(chars) for _ in range(rng.randint(lo, hi)))


def gen_data(rng):
    """Full, empty, partial, or long-name telemetry data."""
    kind = rng.choice(["full", "empty", "partial", "long"])
    if kind == "empty":
        return {}
    data = copy.deepcopy(_load_real())
    if kind == "long":
        long = lambda: _word(rng, 80, 200)  # noqa: E731
        data["profile"]["name"] = long()
        for r in data["repos"]:
            r["name"], r["language"] = long(), long()
        data["languages"] = {long(): rng.randint(1, 10**6) for _ in range(8)}
        f1 = data.get("f1", {})
        for key in ("driver_standings", "constructor_standings"):
            for row in f1.get(key, []):
                row["name"], row["team"] = long(), long()
        for race in (f1.get("next_race"), f1.get("last_race")):
            if race:
                race["name"], race["circuit"] = long(), long()
                for p in race.get("podium", []):
                    p["name"], p["team"] = long(), long()
    elif kind == "full":
        data["profile"]["name"] = _word(rng)
        data["contributions"]["total"] = rng.randint(0, 10**5)
        if rng.random() < 0.5 and data["f1"].get("last_race"):
            data["f1"]["next_race"] = {
                "round": rng.randint(1, 24), "name": _word(rng), "circuit": _word(rng),
                "date": "2027-03-01", "days_until": rng.randint(0, 200),
            }
    else:
        for key in list(data):
            if rng.random() < 0.5:
                del data[key]
        for sub in ("profile", "contributions", "f1"):
            if isinstance(data.get(sub), dict):
                for k in list(data[sub]):
                    if rng.random() < 0.4:
                        del data[sub][k]
    return data


def generate_to_tmp(data):
    """Run generate_all with ASSETS_DIR patched to a temp dir; return {name: text}."""
    with tempfile.TemporaryDirectory() as tmp:
        with mock.patch.object(gs, "ASSETS_DIR", Path(tmp)):
            paths = gs.generate_all(data)
        return {p.name: p.read_text(encoding="utf-8") for p in paths}


def check_svg(name, text):
    root = ET.fromstring(text)  # raises on malformed XML
    assert root.tag == SVG_NS + "svg", name
    assert root.get("role") == "img", f"{name}: role"
    labelled = (root.get("aria-labelledby") or "").split()
    assert len(labelled) >= 2, f"{name}: aria-labelledby"
    ids = {}
    for el in root.iter():
        if el.get("id"):
            ids[el.get("id")] = el
    for ref in labelled:
        assert ref in ids, f"{name}: dangling {ref}"
    tags = {ids[r].tag for r in labelled}
    assert tags == {SVG_NS + "title", SVG_NS + "desc"}, f"{name}: refs {tags}"
    assert "prefers-reduced-motion" in text, f"{name}: reduced motion"
    bad = {el.tag.replace(SVG_NS, "") for el in root.iter()} & SMIL
    assert not bad, f"{name}: SMIL {bad}"


class TestProperty10(unittest.TestCase):
    def test_every_svg_accessible_wellformed_css_only(self):
        # Feature: profile-improvements, Property 10
        # Validates: Requirements 10.3, 10.4, 10.5, 10.6, 11.8
        def prop(data):
            files = generate_to_tmp(data)
            assert len(files) == 11
            for name, text in files.items():
                check_svg(name, text)

        for_all(gen_data, prop, n=RUNS)


class TestExamples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = _load_real()
        cls.files = generate_to_tmp(cls.data)

    def test_removed_elements_absent(self):
        # Requirements 1.3, 1.4, 2.1, 2.2, 2.3
        for name, text in self.files.items():
            for needle in ("TIMING TOWER", "LATEST PUSHES", "UP NEXT",
                           "CUR STREAK", "FOLLOWERS", "FOL", "★", "STARS"):
                self.assertNotIn(needle, text.upper() if needle.isascii() else text,
                                 f"{name} contains {needle}")

    def test_telemetry_has_three_gauges(self):
        text = self.files["telemetry.svg"]
        self.assertIn("REPOS", text)
        self.assertEqual(text.upper().count("FOLLOW"), 0)

    def test_header_text(self):
        # Requirement 5.1, 5.2
        header = self.files["header.svg"]
        self.assertIn("CSE (AI/ML) student · systems &amp; ML", header)
        text = ET.fromstring(header)
        joined = " ".join("".join(e.itertext()) for e in text.iter())
        self.assertNotIn("Second-Year", joined)
        sub = self.files["sec_grid.svg"]
        self.assertIn("CHRONOS · MNEMOSYNE · PYTHIA", sub)
        radio = re.findall(r"CHRONOS|MNEMOSYNE|PYTHIA", header.upper())
        self.assertEqual(radio[:3], ["CHRONOS", "MNEMOSYNE", "PYTHIA"])

    def test_race_control_subtitle(self):
        self.assertIn("JOLPICA F1 · RACE RESULTS", self.files["sec_racecontrol.svg"])

    def test_chronos_is_next(self):
        # Requirements 6.1, 6.2
        self.assertEqual(gs.STARTING_GRID[0]["name"], "CHRONOS")
        self.assertEqual(gs.STARTING_GRID[0]["status"], "NEXT")
        grid = self.files["next_grid.svg"]
        self.assertIn(">NEXT<", grid)
        self.assertLess(grid.index("CHRONOS"), grid.index("MNEMOSYNE"))
        self.assertLess(grid.index("MNEMOSYNE"), grid.index("PYTHIA"))
        self.assertEqual(grid.count(">IN DESIGN<"), 2)

    def test_grid_text_fits_card(self):
        # Requirements 6.4, 6.5: estimated text width must fit inside each card.
        root = ET.fromstring(self.files["next_grid.svg"])
        cards = [g for g in root.iter(SVG_NS + "g")
                 if (g.get("transform") or "").startswith("translate(")
                 and g.find(SVG_NS + "rect") is not None
                 and g.find(SVG_NS + "rect").get("rx") == "12"]
        self.assertEqual(len(cards), 3)
        for card in cards:
            cw = float(card.find(SVG_NS + "rect").get("width"))
            for t in card.iter(SVG_NS + "text"):
                content = "".join(t.itertext())
                fs = float(t.get("font-size"))
                x = float(t.get("x"))
                mono = "Mono" in (t.get("font-family") or "")
                width = len(content) * fs * (0.62 if mono else 0.58)
                width += len(content) * float(t.get("letter-spacing", 0))
                if t.get("text-anchor") == "middle":
                    continue
                self.assertLessEqual(x + width, cw - 10, f"{content!r} overflows {cw}")

    def test_status_badges_have_text_labels(self):
        # Requirement 10.8
        rc = self.files["race_control.svg"]
        root = ET.fromstring(rc)
        texts = ["".join(t.itertext()) for t in root.iter(SVG_NS + "text")]
        self.assertTrue(any(re.fullmatch(r"RD \d+ DONE|IN \d+D|RACE DAY|STANDBY", s) for s in texts), texts)
        grid_texts = ["".join(t.itertext()) for t in ET.fromstring(self.files["next_grid.svg"]).iter(SVG_NS + "text")]
        self.assertIn("NEXT", grid_texts)
        self.assertIn("IN DESIGN", grid_texts)


if __name__ == "__main__":
    unittest.main()
