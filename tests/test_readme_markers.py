"""Property tests for replace_block in scripts/update_readme.py."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import update_readme as ur  # noqa: E402
from tests.helpers import for_all  # noqa: E402

# No "<" so generated text can never form a marker by accident.
TEXT_CHARS = "abc XYZ\n\t0123456789.*+?()[]{}|^$\\-_#>!&;:'\"/\u00e9\u2192"
BODY_SNIPPETS = ["\\", "\\1", "\\g<0>", "\\\\", "$1", ".*", "(a|b)", "[x-z]", "\\n", "{2}"]
TAG_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _text(rng, max_len=40):
    return "".join(rng.choice(TEXT_CHARS) for _ in range(rng.randint(0, max_len)))


def _body(rng):
    parts = []
    for _ in range(rng.randint(0, 6)):
        if rng.random() < 0.5:
            parts.append(rng.choice(BODY_SNIPPETS))
        else:
            parts.append(_text(rng, 10))
    return "".join(parts)


def _tag(rng):
    return "".join(rng.choice(TAG_CHARS) for _ in range(rng.randint(1, 8)))


def _start(tag):
    return f"<!--{tag}:start-->"


def _end(tag):
    return f"<!--{tag}:end-->"


class ReplaceBlockProperties(unittest.TestCase):
    def test_marker_replacement_is_local_and_literal(self):
        # Feature: profile-improvements, Property 1
        # **Validates: Requirements 12.1, 12.2, 12.6**
        def gen(rng):
            return _tag(rng), _text(rng), _text(rng), _text(rng), _body(rng)

        def prop(case):
            tag, before, old, after, body = case
            text = before + _start(tag) + old + _end(tag) + after
            expected = before + _start(tag) + "\n" + body + "\n" + _end(tag) + after
            self.assertEqual(ur.replace_block(text, tag, body), expected)

        for_all(gen, prop, n=200)

    def test_marker_replacement_is_idempotent(self):
        # Feature: profile-improvements, Property 2
        # **Validates: Requirements 12.4**
        def gen(rng):
            tag = _tag(rng)
            text = _text(rng) + _start(tag) + _text(rng) + _end(tag) + _text(rng)
            if rng.random() < 0.2:  # sometimes the block is absent
                text = _text(rng)
            return tag, text, _body(rng)

        def prop(case):
            tag, text, body = case
            once = ur.replace_block(text, tag, body)
            self.assertEqual(ur.replace_block(once, tag, body), once)

        for_all(gen, prop, n=200)

    def test_absent_marker_leaves_text_unchanged(self):
        # Feature: profile-improvements, Property 3
        # **Validates: Requirements 12.3**
        def gen(rng):
            tag = _tag(rng)
            other = tag + "X"  # a different tag
            kind = rng.choice(["plain", "start_only", "end_only", "other_tag"])
            if kind == "plain":
                text = _text(rng)
            elif kind == "start_only":
                text = _text(rng) + _start(tag) + _text(rng)
            elif kind == "end_only":
                text = _text(rng) + _end(tag) + _text(rng)
            else:
                text = _text(rng) + _start(other) + _text(rng) + _end(other) + _text(rng)
            return tag, text, _body(rng)

        def prop(case):
            tag, text, body = case
            self.assertEqual(ur.replace_block(text, tag, body), text)

        for_all(gen, prop, n=200)

    def test_blocks_are_independent(self):
        # Feature: profile-improvements, Property 4
        # **Validates: Requirements 12.5**
        def gen(rng):
            tags = []
            while len(tags) < rng.randint(2, 5):
                t = _tag(rng)
                # distinct, and no tag is a prefix-confusable duplicate
                if t not in tags:
                    tags.append(t)
            gaps = [_text(rng) for _ in range(len(tags) + 1)]
            contents = [_text(rng) for _ in tags]
            return tags, gaps, contents, rng.randrange(len(tags)), _body(rng)

        def build(tags, gaps, contents):
            out = gaps[0]
            for i, t in enumerate(tags):
                out += _start(t) + contents[i] + _end(t) + gaps[i + 1]
            return out

        def prop(case):
            tags, gaps, contents, idx, body = case
            text = build(tags, gaps, contents)
            result = ur.replace_block(text, tags[idx], body)
            new_contents = list(contents)
            new_contents[idx] = "\n" + body + "\n"
            self.assertEqual(result, build(tags, gaps, new_contents))

        for_all(gen, prop, n=200)


FIXTURE_README = os.path.join(os.path.dirname(__file__), "fixtures", "readme_template.md")


class SyncReadmeIntegration(unittest.TestCase):
    """sync_readme on a temp copy of the fixture README."""

    def test_sync_readme_updates_blocks_and_preserves_other_text(self):
        # **Validates: Requirements 12.7**
        import re
        import shutil
        import tempfile

        data = {
            "updated_at": "2030-02-03 04:05 UTC",
            "repos": [{"name": "demo-repo", "html_url": "https://github.com/x/demo-repo"}],
            "f1": {
                "season": 2030,
                "next_race": {"name": "New Grand Prix", "circuit": "Circuit X",
                              "date": "2030-03-01", "days_until": 5},
            },
        }
        projects = [{"repo": "demo-repo", "title": "Demo Title",
                     "description": "Demo description.", "tags": ["Python"]}]
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "README.md")
            shutil.copyfile(FIXTURE_README, path)
            with open(path, encoding="utf-8") as f:
                before = f.read()
            ur.sync_readme(data, projects, True, path)
            with open(path, encoding="utf-8") as f:
                after = f.read()

        def block(text, tag):
            m = re.search(rf"<!--{tag}:start-->(.*?)<!--{tag}:end-->", text, flags=re.S)
            self.assertIsNotNone(m, tag)
            return m.group(1)

        # Each block has the new content.
        self.assertIn("Demo Title", block(after, "GARAGE"))
        self.assertIn("https://github.com/x/demo-repo", block(after, "GARAGE"))
        self.assertNotIn("old garage card", after)
        self.assertIn("New Grand Prix", block(after, "F1"))
        self.assertNotIn("Old Grand Prix", after)
        self.assertIn("PORTFOLIO-LIVE", block(after, "PORTFOLIO"))
        self.assertNotIn("old portfolio badge", after)
        self.assertIn("2030-02-03 04:05 UTC", block(after, "UPDATED"))
        self.assertNotIn("2025-01-01 00:00 UTC", after)

        # All text outside the blocks is unchanged.
        outside = r"<!--(GARAGE|F1|PORTFOLIO|UPDATED):start-->.*?<!--\1:end-->"
        self.assertEqual(re.split(outside, after, flags=re.S), re.split(outside, before, flags=re.S))
        self.assertNotEqual(after, before)


if __name__ == "__main__":
    unittest.main()
