import unittest
from pathlib import Path

from radar.mathematics import _mentions, _patterns, load_units
from radar.math_discovery import discover_math, independent_evidence


def article(pid, abstract, **kwargs):
    return dict(dict(id=pid, title=f"Study {pid}", abstract=abstract,
                     document_type="research_article"), **kwargs)


class MathDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.units = load_units(Path(__file__).resolve().parents[1] / "web")
        self.learning = {"emerging": []}

    def find(self, *papers):
        return discover_math(list(papers), self.units, self.learning)

    def test_unknown_name_added_by_second_new_paper(self):
        a = article("a", "First Loomis–Whitney inequality. Another Loomis–Whitney inequality.")
        b = article("b", "A proof of Loomis-Whitney’s inequalities.")
        self.assertEqual(self.find(a), [])
        self.assertEqual(self.find(a, dict(b, id=a["id"])), [])
        self.assertEqual(self.find(a, dict(b, title="STUDY A!")), [])
        result = self.find(a, b)
        self.assertEqual(result, self.find(b, a))
        self.assertEqual(len(result), 1)
        candidate = result[0]
        self.assertEqual(candidate["id"], "math-loomis-whitney-inequality")
        self.assertEqual(candidate["kind"], "candidate")
        self.assertTrue(candidate["check"])
        self.assertNotIn("formula", candidate)
        self.assertNotIn("theorem", candidate)
        for p in (a, b):
            self.assertIn(candidate["id"], _mentions(p, _patterns(result)))
        self.assertFalse(self.find(a, dict(b, abstract="The authors revised the abstract.")))

    def test_excludes_non_papers_noise_cross_fields_and_duplicate_lessons(self):
        a = article("a", "Fano's inequality.")
        for kind in ("company_report", "expert_blog", "commentary"):
            self.assertFalse(self.find(a, article("other", "Fano inequality.", document_type=kind)))
        for phrase in ("The theorem. This process. Our distribution. Lean theorem proving.",
                       "Bayesian matrix completion. The Bridge processes source representations.",
                       "A Bayesian matrix game and neural Bridge Processes.",
                       "Learning with non-convex optimization and non-linear programming.",
                       "Kullback–Leibler divergence, Gibbs' inequality, Hoeffding’s inequality.",
                       "Before distributional shift. A neural network's process."):
            self.assertFalse(self.find(article("a", phrase), article("b", phrase)))
        self.assertFalse(self.find(a, article("b", "inequality", title="Related work on Fano")))
        self.units.append(dict(id="extra", english="Special case", terms=["Fano inequality"]))
        self.assertFalse(self.find(a, article("b", "Fano’s inequalities.")))

    def test_copied_abstracts_do_not_promote_candidates_or_backdate_their_support(self):
        body = "We apply McDiarmid's inequality to compare sequences. " + " ".join(
            f"observation{i}" for i in range(40))
        a = article("a", body, title="On bounded differences in stochastic decisions")
        clone = article("b", body.upper(), title="A different title")
        revised = article("c", body + " Updated.", title=a["title"] + " revisited")
        independent = article("d", "Independent use of McDiarmid inequalities.")
        self.assertFalse(self.find(a, clone, revised))
        witnesses = list(independent_evidence([a, clone, revised, independent]))
        self.assertEqual(witnesses, [a, independent])
        self.assertEqual(self.find(*witnesses)[0]["id"], "math-mcdiarmid-inequality")

    def test_aliases_and_links_match_the_current_build(self):
        a = article("a", "Rényi divergences and partial differential equations.")
        b = article("b", "Renyi divergence and a partial-differential equation.")
        self.learning["emerging"] = [dict(id="auto-renyi-divergence", terms=["Renyi divergence"])]
        result = self.find(a, b)
        candidates = {v["id"]: v for v in result}
        self.assertEqual(set(candidates), {"math-renyi-divergence", "math-partial-differential-equation"})
        self.assertEqual(candidates["math-renyi-divergence"]["links"], ["auto-renyi-divergence"])
        self.assertEqual(candidates["math-partial-differential-equation"]["name"], "偏微分方程")
        for p in (a, b):
            self.assertEqual(set(_mentions(p, _patterns(result))), set(candidates))
        self.learning["emerging"] = []
        self.assertFalse(any(v["links"] for v in self.find(a, b)))
