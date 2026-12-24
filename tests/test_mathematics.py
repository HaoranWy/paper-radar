import json
import unittest
from copy import deepcopy
from graphlib import TopologicalSorter
from pathlib import Path
from urllib.parse import urlsplit

from radar.mathematics import build_mathematics, load_units


WEB = Path(__file__).resolve().parents[1] / "web"
LATEST = "2026-12-24"


def article(pid, title, abstract="", **fields):
    paper = dict(id=pid, title=title, abstract=abstract, seen_day=LATEST,
                 document_type="research_article", concepts=[], emerging=[])
    return dict(paper, **fields)


class MathematicsTests(unittest.TestCase):
    def setUp(self):
        self.units = load_units(WEB)
        self.learning = dict(latest=LATEST, emerging=[])

    def test_curriculum_content_sources_and_prerequisites(self):
        self.assertEqual(len(self.units), 18)
        self.assertEqual(len({u["group"] for u in self.units}), 3)
        for key in ("id", "name", "english"):
            self.assertEqual(len({u[key] for u in self.units}), len(self.units), key)
        graph = {u["id"]: u["requires"] for u in self.units}
        for unit in self.units:
            with self.subTest(unit=unit["id"]):
                self.assertRegex(unit["id"], r"^[a-z0-9-]+$")
                for key in ("group", "name", "english", "intuition", "formula", "definition",
                            "theorem", "example", "check"):
                    self.assertIsInstance(unit[key], str, key)
                    self.assertTrue(unit[key].strip(), key)
                for key in ("terms", "steps", "requires", "links"):
                    values = unit[key]
                    self.assertIsInstance(values, list, key)
                    if key != "requires":
                        self.assertTrue(values, key)
                    self.assertTrue(all(isinstance(v, str) and v.strip() for v in values), key)
                    self.assertEqual(len(set(values)), len(values), key)
                self.assertGreaterEqual(len(unit["steps"]), 2)
                self.assertLessEqual(set(unit["requires"]), graph.keys())
                self.assertTrue(unit["source"]["title"].strip())
                url = urlsplit(unit["source"]["url"])
                self.assertEqual(url.scheme, "https")
                self.assertTrue(url.hostname)
        # static_order raises CycleError even for a cycle in a disconnected component.
        self.assertCountEqual(TopologicalSorter(graph).static_order(), graph)

    def test_all_core_concepts_have_a_math_connection(self):
        concepts = json.loads((WEB / "theory.json").read_text(encoding="utf-8"))
        core = {entry["id"] for entry in concepts}
        self.assertEqual(len(core), 19)
        links = {link for u in self.units for link in u["links"]}
        self.assertEqual({link for link in links if not link.startswith("auto-")}, core)

    def test_title_priority_verbatim_utf16_spans_and_distinct_paper_counts(self):
        p = article("a", "🎯 Applying Hoeffding’s inequality to agents",
                    "𝑃(X) uses KL-divergence. KL divergence and Hoeffding bounds.")
        old = article("b", "Hoeffding bound", seen_day="2026-12-23")
        result = build_mathematics([p, old], self.units, self.learning)
        self.assertEqual((result["direct"], result["added"]), (2, 1))
        units = {u["id"]: u for u in result["units"]}
        self.assertEqual((units["hoeffding"]["direct"], units["hoeffding"]["added"]), (2, 1))
        self.assertEqual((units["gibbs"]["direct"], units["gibbs"]["added"]), (1, 1))
        self.assertCountEqual([h["id"] for h in p["math_hits"]], ["hoeffding", "gibbs"])
        expected = {"hoeffding": ("title", "Hoeffding’s inequality"),
                    "gibbs": ("abstract", "KL-divergence")}
        for hit in p["math_hits"]:
            field, quote = expected[hit["id"]]
            self.assertEqual(hit["field"], field)
            raw = p[field].encode("utf-16-le")[2*hit["start"]:2*hit["end"]]
            self.assertEqual(raw.decode("utf-16-le"), quote)

    def test_related_by_core_and_emerging_links_never_duplicates_a_direct_match(self):
        self.learning["emerging"] = [dict(id="auto-concentration-bound", english="Concentration bound")]
        items = [article("a", "Hoeffding inequality", concepts=["best-arm", "uncertainty"]),
                 article("b", "Exploration", concepts=["best-arm", "uncertainty"]),
                 article("c", "Concentration bound", emerging=["auto-concentration-bound"])]
        result = build_mathematics(items, self.units, self.learning)
        self.assertEqual((result["direct"], result["added"]), (1, 1))
        stats = next(u for u in result["units"] if u["id"] == "hoeffding")
        self.assertEqual(stats["links"].count("auto-concentration-bound"), 1)
        self.assertEqual((stats["direct"], stats["related"], stats["added"]), (1, 2, 1))
        self.assertNotIn("hoeffding", items[0].get("math_related", []))
        for paper in items[1:]:
            self.assertEqual(paper["math_related"].count("hoeffding"), 1)
            self.assertFalse(paper.get("math_hits"))

    def test_whole_phrases_within_one_field_and_only_academic_documents(self):
        items = [article("a", "Union", "bound on the score"),
                 article("b", "Submartingales and autocovariance", "KL and probability")]
        items.append(article("c", "Non-zero-sum games and non-convex optimization"))
        items.extend(article(kind, "Union bound", concepts=["best-arm"], document_type=kind)
                     for kind in ("expert_blog", "company_report", "commentary"))
        result = build_mathematics(items, self.units, self.learning)
        self.assertEqual((result["direct"], result["added"]), (0, 0))
        self.assertFalse(any(p.get("math_hits") or p.get("math_related") for p in items))
        self.assertFalse(any(u["direct"] or u["related"] or u["added"] for u in result["units"]))

    def test_rebuild_replaces_evidence_and_never_counts_unknown_dates_as_new(self):
        p = article("a", "Union bound", concepts=["best-arm"], seen_day="")
        self.learning["latest"] = ""
        first = build_mathematics([p], self.units, self.learning)
        self.assertEqual((first["direct"], first["added"]), (1, 0))
        self.assertTrue(p["math_related"])
        snapshot = deepcopy((first, p))
        self.assertEqual((build_mathematics([p], self.units, self.learning), p), snapshot)
        p.update(title="Revised title", concepts=[])
        rebuilt = build_mathematics([p], self.units, self.learning)
        self.assertFalse(p.get("math_hits") or p.get("math_related"))
        self.assertFalse(any(u["direct"] or u["related"] or u["added"] for u in rebuilt["units"]))
