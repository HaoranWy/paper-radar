import hashlib
import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from bs4 import BeautifulSoup
import yaml

import run
from radar.core import Store


class PageTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        copytree(run.ROOT / "web", self.root / "web")
        self.cfg = yaml.safe_load((run.ROOT / "config.yaml").read_text())
        self.items = [dict(id=str(i), title=f"Paper {i}", url=f"https://example.org/{i}",
                           published_at="2026-12-19", record_changed_at="2026-12-20",
                           status="preprint", document_type="research_article", score=3,
                           sources=["Test"], code_status="unknown") for i in range(700)]
        for p in self.items[-2:]:
            p["title"] += " on Nash equilibria"
        for kind in ("company_report", "expert_blog"):
            self.items.append(dict(self.items[0], id=kind, document_type=kind, status="posted"))

    def build(self, preview=False):
        store = Store({"papers": self.items}, self.cfg)
        with patch.object(run, "ROOT", self.root):
            path = run.build_site(store, self.cfg, {"last_run": {"finished_at": "2026-12-21"}}, preview)
        doc = BeautifulSoup(path.read_text(), "html.parser")
        data = json.loads(doc.find("script").string.removeprefix("window.PAPER_DATA=").removesuffix(";"))
        return doc, data

    def test_first_page_and_parts_reconstruct_public_dataset(self):
        doc, data = self.build()
        self.assertEqual(doc.select_one("#stat-total").text, "700")
        self.assertEqual(doc.select_one("#updated").text, "2026-12-21")
        self.assertEqual(doc.select_one("#papers article h3 a")["href"], "https://example.org/0")
        self.assertLess(len(data["papers"]), 100)
        ids = [p["id"] for p in data["papers"]]
        self.assertTrue({"company_report", "expert_blog", "698", "699"} <= set(ids))
        self.assertEqual(data["trends"][0]["groups"][2]["rows"][0]["ids"], ["698", "699"])
        self.assertEqual(len(data["parts"]), 2)
        for part in data["parts"]:
            raw = (self.root / "site/parts" / part["name"]).read_bytes()
            self.assertEqual(part["name"], hashlib.sha256(raw).hexdigest()[:20] + ".json")
            batch = json.loads(raw)
            self.assertEqual(part["count"], len(batch))
            ids.extend(p["id"] for p in batch)
        full = json.loads((self.root / "site/papers.json").read_bytes())
        self.assertEqual(len(ids), len(set(ids)))
        self.assertCountEqual(ids, [p["id"] for p in full["papers"]])
        self.assertEqual(len(ids), full["meta"]["displayed"])

    def test_untrusted_text_and_preview_do_not_require_remote_data(self):
        self.items[0].update(title='</script><img src=x> /*__APP__*/', url='javascript:alert(1)')
        self.build()
        doc, data = self.build(preview=True)
        self.assertEqual(doc.select_one("#papers h3").text, self.items[0]["title"])
        self.assertIsNone(doc.select_one("#papers article").select_one("img, a"))
        self.assertEqual(data["papers"][0]["title"], self.items[0]["title"])
        self.assertEqual(data["parts"], [])
        self.assertEqual(len(data["papers"]), len(self.items))
        self.assertEqual(list((self.root / "site/parts").glob("*.json")), [])
