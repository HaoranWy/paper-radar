import unittest

from radar.digest import make_digest


def paper(text, **fields):
    return {"title": "Tool use in LLM agents", "abstract": text, **fields}


class DigestTests(unittest.TestCase):
    def test_full_guide_keeps_exact_span_and_traces_numbers(self):
        p = paper("Why is tool use challenging? We propose RedOUT, a new framework for tool calling. "
                  r"Our method improves accuracy by 1.25\% on the held-out benchmark.")
        guide = make_digest(p)
        self.assertEqual(guide, make_digest(p))
        self.assertEqual([r["kind"] for r in guide["rows"]], ["问题", "方法", "结果"])
        self.assertIn("RedOUT", guide["focus"])
        self.assertIn("工具调用", guide["focus"])
        self.assertIn("作者提出了 RedOUT", guide["rows"][1]["text"])
        self.assertIn("提高了 1.25%", guide["rows"][2]["text"])
        for row in guide["rows"]:
            self.assertIn(row["quote"], p[row["field"]])

    def test_does_not_invent_results_or_upgrade_prior_work_and_plans(self):
        p = paper("Prior work shows that our method improves accuracy by 15%. "
                  "We propose a framework for tool use. We will evaluate it on a new dataset.")
        self.assertEqual([r["kind"] for r in make_digest(p)["rows"]], ["方法"])
        self.assertIsNone(make_digest(paper("Earlier studies report evidence on tools. "
                                           "We plan to compare two approaches in future work.")))

    def test_negative_claim_and_abbreviation_are_preserved(self):
        sentence = "We find that a stronger baseline, e.g. Alpha Agent, does not improve accuracy by 5.7%."
        row = make_digest(paper(sentence))["rows"][0]
        self.assertEqual(row["quote"], sentence)
        self.assertIn("否定", row["text"])
        self.assertNotIn("提高", row["text"])

    def test_theory_and_non_english_cues(self):
        guide = make_digest(paper("We prove a tight upper bound on conditional mutual information.",
                                  title="Conditional mutual-information estimation"))
        self.assertEqual(guide["focus"], "条件互信息、上界")
        self.assertIn("给定", guide["check"])
        self.assertIn("上界", guide["rows"][0]["text"])
        p = paper("本文提出一种适用于多智能体的交互协议。实验结果表明，该协议的通信开销较低。", title="多智能体协作")
        self.assertEqual([r["kind"] for r in make_digest(p)["rows"]], ["方法", "结果"])

    def test_sparse_nonpaper_or_substring_hits_are_rejected(self):
        for item in [paper(""), paper("Too short."), paper("We introduce a proof for shellms.", title="shellms")]:
            self.assertIsNone(make_digest(item))
        for kind in ("company_report", "expert_blog", "commentary"):
            self.assertIsNone(make_digest(paper("We prove an upper bound for language agents.",
                                               document_type=kind)))
