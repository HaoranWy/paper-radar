import unittest

from radar.emerging import discover_terms


def article(pid, title, abstract="", **fields):
    return dict(id=pid, title=title, abstract=abstract, **fields)


class EmergingTests(unittest.TestCase):
    def test_normalized_bilingual_lookup_excludes_nonpapers_and_cross_field_phrases(self):
        papers = [article("a", "Offline Reinforcement-Learning", "Bayesian optimisation", concepts=["prior"]),
                  article("b", "Zero sum", "games. Interreinforcement learning"),
                  article("c", "Monte Carlo Tree Search", document_type="expert_blog"),
                  article("d", "Zero-sum games", document_type="company_report"),
                  article("e", "Fisher information", document_type="commentary")]
        terms = discover_terms(papers, [])
        self.assertEqual({x["name"] for x in terms}, {"离线强化学习", "强化学习", "贝叶斯优化"})
        self.assertEqual({x["kind"] for x in terms}, {"lexicon"})
        self.assertEqual(papers[0]["concepts"], ["prior"])
        self.assertEqual(len(papers[0]["emerging"]), 3)
        self.assertFalse(any(p.get("emerging") for p in papers[1:]))
        for row in terms:
            self.assertRegex(row["id"], r"^auto-[a-z0-9-]+$")
            for field in ("group", "terms", "english", "intuition", "check"):
                self.assertTrue(row[field])

    def test_candidates_require_distinct_ids_and_can_disappear_on_rebuild(self):
        a = article("a", "Dynamic regret", "Dynamic regret; dynamic regret")
        b = article("b", "DYNAMIC REGRET")
        blog = article("c", "Dynamic regret", document_type="expert_blog")
        self.assertEqual(discover_terms([a, dict(a), blog], []), [])
        terms = discover_terms([a, b, blog], [])
        self.assertEqual([(x["name"], x["kind"]) for x in terms], [("动态遗憾", "candidate")])
        self.assertEqual(a["emerging"], b["emerging"])
        self.assertEqual(discover_terms([b, a], []), terms)
        self.assertEqual(discover_terms([a], []), [])
        self.assertEqual(a["emerging"], [])

    def test_new_phrases_from_paper_text_are_not_matched_by_acronym_alone(self):
        a = article("a", "Fano’s inequality", "We apply Stratified Cascade Sampling (SCS).")
        b = article("b", "Fano's inequalities", "Stratified cascade sampling.")
        c = article("c", "SCS and an upper bound", "New One Sampling (XX)")
        d = article("d", "New One Sampling (XX)", "an upper bound")
        terms = discover_terms([a, b, c, d], [])
        self.assertEqual({t["id"] for t in terms},
                         {"auto-fano-s-inequality", "auto-stratified-cascade-sampling"})
        self.assertTrue(all(t["kind"] == "candidate" and "theorem" not in t for t in terms))
        self.assertFalse(c["emerging"] or d["emerging"])

    def test_existing_glossary_has_priority_and_solution_concepts_stay_distinct(self):
        base = [{"id": "old", "terms": ["channel-capacity", "coarse correlated equilibria"]}]
        p = article("a", "Channel capacity and coarse correlated equilibria")
        q = article("b", "Coarse correlated equilibrium")
        self.assertEqual(discover_terms([p, q], base), [])
        r = article("c", "correlated equilibrium")
        s = article("d", "correlated equilibria")
        self.assertEqual(len(discover_terms([p, q, r, s], base)), 1)
        self.assertFalse(p["emerging"] or q["emerging"])
        self.assertEqual(r["emerging"], ["auto-correlated-equilibrium"])
