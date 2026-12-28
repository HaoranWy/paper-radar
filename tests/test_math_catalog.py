"""Mathematics discovery across builds, including the public search cutoff."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from radar.mathematics import build_mathematics, load_units

WEB = Path(__file__).resolve().parents[1] / "web"
BASICS = load_units(WEB)
LESSONS = json.loads((WEB / "math-expansions.json").read_text(encoding="utf-8"))
TODAY = "2026-12-27"
LEARNING = dict(latest=TODAY, as_of=TODAY, timezone="Asia/Shanghai", emerging=[])
KEY = "math-loomis-whitney-inequality"


def paper(key, abstract, day=TODAY):
    return dict(id=key, title="Study " + key, abstract=abstract, seen_day=day,
                url="https://example.org/" + key, document_type="research_article")


def catalog(rows, history=()):
    result = build_mathematics(rows, BASICS, LEARNING, expansions=LESSONS, history=history)
    return result, {u["id"]: u for u in result["units"]}


class CatalogTests(unittest.TestCase):
    def test_expansion_is_evidence_gated_and_has_complete_teaching_material(self):
        _, empty = catalog([])
        self.assertEqual(len(empty), len(BASICS))
        core = {t["id"] for t in json.loads((WEB / "theory.json").read_text(encoding="utf-8"))}
        self.assertEqual(len({u["id"] for u in LESSONS}), len(LESSONS))
        for lesson in LESSONS:
            with self.subTest(lesson=lesson["id"]):
                self.assertNotIn(lesson["id"], empty)
                self.assertTrue(set(lesson["requires"]) <= empty.keys())
                self.assertTrue(set(lesson["links"]) <= core)
                self.assertTrue(lesson["source"]["url"].startswith("https://"))
                self.assertGreaterEqual(len(lesson["steps"]), 2)
                for field in ("formula", "example", "definition", "theorem", "check"):
                    self.assertTrue(lesson[field])
                _, active = catalog([paper("A", lesson["terms"][0])])
                self.assertEqual(active[lesson["id"]]["kind"], "extension")
                self.assertEqual(active[lesson["id"]]["activated"], TODAY)

    def test_new_term_promotes_once_and_its_evidence_survives_pagination(self):
        a = paper("A", "A Loomis-Whitney inequality.", "2026-12-26")
        b = paper("B", "🎯 Using Loomis–Whitney’s inequalities in a proof.")
        c = paper("C", "Loomis-Whitney inequality.", "2026-12-27")
        self.assertNotIn(KEY, catalog([a])[1])
        results, active = catalog([a, b, c])
        self.assertEqual((active[KEY]["first"], active[KEY]["activated"]), ("2026-12-26", TODAY))
        self.assertEqual(active[KEY]["support"], 3)
        self.assertNotIn("formula", active[KEY])
        self.assertEqual(results["calendar"][0]["ids"].count(KEY), 1)
        self.assertEqual(results, catalog([a, b, c])[0])
        history = [dict(a, first_seen_at="2026-12-25T23:00:00Z"),
                   dict(b, first_seen_at="2026-12-26T17:00:00Z")]
        original = deepcopy(history)
        results, active = catalog([c], history)
        self.assertEqual(history, original)
        self.assertEqual((active[KEY]["direct"], active[KEY]["added"]), (1, 1))
        self.assertEqual(results["direct"], 1)
        self.assertEqual(active[KEY]["activated"], TODAY)
        self.assertEqual(active[KEY]["evidence"][1]["quote"], "Loomis–Whitney’s inequalities")
        self.assertFalse(active[KEY]["evidence"][1]["public"])
        self.assertEqual(catalog([], history)[1][KEY]["direct"], 0)

    def test_repeat_activity_is_not_a_new_knowledge_point(self):
        p = [paper("A", "Confidence interval and conditional expectation.", "2026-12-26"),
             paper("B", "Confidence intervals and conditional expectation.")]
        result, units = catalog(p)
        self.assertEqual(result["added"], 1)
        self.assertEqual(result["calendar"][0], dict(day=TODAY, papers=1, ids=[]))
        self.assertEqual(units["confidence-interval"]["neighbors"], [dict(id="expectation", count=2)])
        self.assertEqual(units["confidence-interval"]["added"], 1)
        self.assertFalse(any(u["kind"] == "candidate" for u in units.values() if "kind" in u))

    def test_unverified_and_non_paper_terms_never_get_links(self):
        rows = [paper("a", "No named terms."), paper("b", "No named terms.")]
        rows[0]["concepts"] = ["uncertainty"]
        rows[1].update(document_type="expert_blog", abstract="Confidence interval")
        result, units = catalog(rows)
        self.assertNotIn("confidence-interval", units)
        self.assertEqual(result["direct"], 0)
        self.assertTrue(set(rows[0]["math_related"]) <= units.keys())
