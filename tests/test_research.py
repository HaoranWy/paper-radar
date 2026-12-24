import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup
import yaml

from radar.core import Store, safe_url
from radar.page import index_concepts
import run


WEB = run.ROOT / "web"
THEORY = json.loads((WEB / "theory.json").read_text())
GUIDES = json.loads((WEB / "guides.json").read_text())


class ResearchTests(unittest.TestCase):
    def check_quiz(self, quiz):
        self.assertEqual(len(set(quiz["choices"])), 3)
        self.assertIn(quiz["correct"], range(3))

    def test_theory_links_and_quizzes(self):
        keys = {item["id"] for item in THEORY}
        self.assertEqual(len(keys), len(THEORY))
        self.assertTrue({"mutual-information", "nash", "optimal-stopping", "calibration"} <= keys)
        for t in THEORY:
            with self.subTest(t["id"]):
                self.assertRegex(t["id"], r"^[a-z0-9-]+$")
                self.assertTrue(set(t["related"]) <= keys - {t["id"]})
                self.assertTrue(safe_url(t["source"]["url"]))
                for name in ("name", "intuition", "formula", "definition", "theorem", "agent", "terms", "related"):
                    self.assertTrue(t[name])
                self.check_quiz(t["quiz"])
                self.assertTrue(t["quiz"]["question"] and t["quiz"]["explanation"])

    def test_whole_phrase_index_is_shared_with_reading_entries(self):
        rows = [dict(title="Estimating Conditional Mutual-Information", abstract="Nash equilibria"),
                dict(title="conditional mutual", abstract="information in superentropy"),
                dict(title="A post about mutual information", document_type="expert_blog")]
        index_concepts(rows, THEORY)
        self.assertTrue({"conditional-mi", "mutual-information", "nash"} <= set(rows[0]["concepts"]))
        self.assertNotIn("mutual-information", rows[1]["concepts"])
        self.assertNotIn("entropy", rows[1]["concepts"])
        self.assertIn("mutual-information", rows[2]["concepts"])

    def test_guide_pairs_are_distinct_and_anchored_to_source_text(self):
        ids = set()
        for g in GUIDES:
            self.check_quiz(g)
            self.assertTrue(g["quiz"] and g["answer"])
            self.assertEqual(len(g["pair"]), 2)
            for a in g["pair"]:
                self.assertNotIn(a["id"], ids)
                ids.add(a["id"])
                self.assertTrue(a["quote"] and a["method"] and a["result"] and a["check"])
        self.assertGreaterEqual(len(ids), 6)

    def test_pinned_examples_do_not_inflate_search_or_trends(self):
        cfg = yaml.safe_load((run.ROOT / "config.yaml").read_text())
        cfg["site"]["max_display"] = 1
        sample = GUIDES[0]["pair"][0]
        paper = dict(id="new", title="LLM agents and mutual information", document_type="research_article",
                     published_at="2026-12-19", record_changed_at="2026-12-20", sources=["Test"],
                     status="preprint", score=100, code_status="unknown")
        archive = dict(paper, id=sample["id"], abstract=sample["quote"], aliases=["private"],
                       record_changed_at="2026-12-18")
        store = Store({"papers": [archive, paper]}, cfg)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            copytree(WEB, root / "web")
            with patch.object(run, "ROOT", root):
                path = run.build_site(store, cfg, {"last_run": {"finished_at": "2026-12-21"}})
            doc = BeautifulSoup(path.read_text(), "html.parser")
            data = json.loads(doc.find("script").string.removeprefix("window.PAPER_DATA=").removesuffix(";"))
            self.assertEqual(data["counts"]["all"], 1)
            self.assertEqual(sum(data["insights"]["coverage"]), 1)
            self.assertEqual(data["references"][0]["id"], sample["id"])
            self.assertNotIn("aliases", data["references"][0])
            self.assertEqual([p["id"] for p in data["papers"]], ["new"])
            self.assertNotIn("concepts", paper)
            self.assertNotIn("signals", archive)
            self.assertNotIn("/*__MODULES__*/", doc.find_all("script")[-1].string)
            self.assertEqual({b["data-view"] for b in doc.select(".research-nav button")},
                             {"cross", "evolution", "theory", "reading", "math"})
