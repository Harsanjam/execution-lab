"""Keep the public guide's navigation, diagram blocks and featured replay in sync."""

import re
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit

from execution_lab.engine import replay
from execution_lab.market import simulate
from execution_lab.report import load_release

ROOT = Path(__file__).resolve().parents[1]
DOCUMENTS = [ROOT / "README.md", ROOT / "CHANGELOG.md", *sorted((ROOT / "docs").rglob("*.md"))]
LINK = re.compile(r"!?\[[^\]\n]*\]\(([^)\s]+)\)")
FENCE = re.compile(r"^```[^\n]*\n.*?^```\s*$", re.MULTILINE | re.DOTALL)


def heading_ids(document):
    ids = set()
    for line in FENCE.sub("", document).splitlines():
        if line.startswith("#"):
            words = re.sub(r"[^\w -]", "", line.lstrip("#").strip().lower())
            ids.add(words.replace(" ", "-"))
    return ids


class DocumentationTests(unittest.TestCase):
    def test_relative_links_and_sections_exist(self):
        for source in DOCUMENTS:
            body = FENCE.sub("", source.read_text(encoding="utf-8"))
            for target in LINK.findall(body):
                url = urlsplit(target)
                if url.scheme or url.netloc:
                    continue
                dest = (source.parent / unquote(url.path)).resolve() if url.path else source
                with self.subTest(source=source.relative_to(ROOT), target=target):
                    self.assertTrue(dest.is_relative_to(ROOT) and dest.exists())
                    if url.fragment and dest.suffix == ".md":
                        self.assertIn(unquote(url.fragment), heading_ids(dest.read_text(encoding="utf-8")))

    def test_mermaid_blocks_have_expected_entry_points(self):
        for file, kinds in (("README.md", ["flowchart TD"]),
                            ("docs/architecture.md", ["flowchart TD", "sequenceDiagram"])):
            content = (ROOT / file).read_text(encoding="utf-8")
            diagrams = re.findall(r"^```mermaid\n(.*?)\n```", content, re.MULTILINE | re.DOTALL)
            self.assertEqual([d.splitlines()[0] for d in diagrams], kinds)
            self.assertTrue(all(len(d.splitlines()) >= 5 for d in diagrams))

    def test_featured_quote_matches_walkthrough(self):
        model, _ = load_release()
        case = replay(simulate(91001, "shock"), 12000, "buy", model)
        sixth = case["strategies"]["learned"]["fills"][5]
        self.assertEqual(sixth["shares"], 0)
        self.assertEqual(sixth["what_if"]["half_spread_shares"], 0)
        for file in ("README.md", "docs/walkthrough.md"):
            body = (ROOT / file).read_text(encoding="utf-8")
            for value in (case["market"][5]["ask_size"], sixth["remaining"], sixth["what_if"]["double_depth_shares"]):
                self.assertIn(f"{value:,}", body)
