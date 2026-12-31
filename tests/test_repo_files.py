"""Smoke checks on the workflow, .gitignore and README (stdlib only)."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = (ROOT / ".github" / "workflows" / "profile.yml").read_text(encoding="utf-8")
GITIGNORE = (ROOT / ".gitignore").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")


def job_blocks(text):
    """Return {job_name: block_text} for the top-level `jobs:` mapping."""
    lines = text.splitlines()
    start = lines.index("jobs:") + 1
    blocks, name = {}, None
    for line in lines[start:]:
        m = re.match(r"^  ([A-Za-z0-9_-]+):\s*$", line)
        if m:
            name = m.group(1)
            blocks[name] = []
        elif name and (line.startswith("    ") or not line.strip()):
            blocks[name].append(line)
        elif line.strip() and not line.startswith(" "):
            break
    return {k: "\n".join(v) for k, v in blocks.items()}


class WorkflowTests(unittest.TestCase):
    def test_third_party_actions_pinned_to_sha(self):
        uses = re.findall(r"^\s*-?\s*uses:\s*(\S+)", WORKFLOW, re.M)
        self.assertTrue(uses)
        for ref in uses:
            if ref.startswith("./"):
                continue
            self.assertRegex(ref, r"@[0-9a-f]{40}$", ref)

    def test_every_job_has_timeout(self):
        jobs = job_blocks(WORKFLOW)
        self.assertIn("test", jobs)
        for name, block in jobs.items():
            self.assertRegex(block, r"(?m)^    timeout-minutes:\s*\d+", name)

    def test_dependent_jobs_need_test(self):
        jobs = job_blocks(WORKFLOW)
        for name in ("telemetry", "snake"):
            self.assertRegex(jobs[name], r"(?m)^    needs:\s*test\s*$", name)

    def test_no_package_install_step(self):
        self.assertNotRegex(WORKFLOW, r"pip3?\s+install")
        self.assertNotRegex(WORKFLOW, r"-m\s+pip\b")

    def test_cron_is_daily(self):
        crons = re.findall(r'cron:\s*"([^"]+)"', WORKFLOW)
        self.assertEqual(len(crons), 1)
        minute, hour, dom, month, dow = crons[0].split()
        self.assertTrue(minute.isdigit() and hour.isdigit())
        self.assertEqual((dom, month, dow), ("*", "*", "*"))


class GitignoreTests(unittest.TestCase):
    def test_single_ds_store_line(self):
        lines = [l.strip() for l in GITIGNORE.splitlines()]
        self.assertEqual(lines.count(".DS_Store"), 1)

    def test_existing_entries_kept(self):
        lines = [l.strip() for l in GITIGNORE.splitlines()]
        self.assertIn("__pycache__/", lines)
        self.assertIn("*.pyc", lines)


class ReadmeTests(unittest.TestCase):
    def test_img_tags_have_meaningful_alt(self):
        tags = re.findall(r"<img\b[^>]*>", README)
        self.assertTrue(tags)
        for tag in tags:
            m = re.search(r'\balt="([^"]*)"', tag)
            self.assertIsNotNone(m, tag)
            alt = m.group(1).strip()
            self.assertTrue(alt, tag)
            self.assertNotRegex(alt, r"^\d+\s*(//.*)?$", tag)
            self.assertNotRegex(alt, r"^\d{2}\s*//", tag)


if __name__ == "__main__":
    unittest.main()
