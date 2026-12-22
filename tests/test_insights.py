import unittest
from datetime import date, timedelta

from radar.insights import build_insights
from radar.trends import build_trends


AS_OF = date(2026, 1, 4)


def paper(pid, title="", age=1, **fields):
    day = (AS_OF - timedelta(days=age)).isoformat()
    return dict(dict(id=pid, title=title, published_at=day), **fields)


def rows(data):
    return {row["key"]: row for row in data["series"]}


class InsightTests(unittest.TestCase):
    def test_same_paper_whole_phrases_and_explicit_agent_context(self):
        papers = [
            paper("both", "Multi-agent LLMs use conditional mutual-information",
                  abstract="Confidence calibration, Nash equilibria and mechanism design"),
            paper("tool", "Function calling in large language models", abstract="KL divergence"),
            paper("model", "LLM uncertainty quantification via mutual information"),
            paper("agents", "Multiagent incentive compatibility and conformal prediction"),
            paper("evolve", "Self-improving policies", abstract="Optimal stopping"),
            paper("separate", "Self-improving LLM agents", abstract="Adaptive stopping"),
            paper("partial", "Agentic LLMs with mutual", abstract="information"),
            paper("false", "Subagents shellm MI UQ GT games entropy calibration agent"),
            paper("prefix", "LLMs and tool usefulness in game theory"),
        ]
        data = build_insights(papers, AS_OF)
        signals = {p["id"]: set(p["signals"]) for p in papers}
        self.assertTrue({"llm-agent", "multi-agent", "information", "mutual-information",
                         "conditional-mi", "agent-information", "games", "nash", "agent-games",
                         "mechanism-design", "multi-mechanism", "agent-uq"} <= signals["both"])
        self.assertTrue({"llm-agent", "tool-use", "information", "agent-information"} <= signals["tool"])
        self.assertEqual(signals["model"], {"information", "mutual-information"})
        self.assertEqual(signals["agents"], {"games", "multi-mechanism", "mechanism-design"})
        self.assertEqual(signals["evolve"], {"evolution-stopping"})
        self.assertNotIn("evolution-stopping", signals["separate"])
        self.assertEqual(signals["partial"], {"llm-agent"})
        self.assertEqual(signals["false"], set())
        self.assertEqual(signals["prefix"], {"games"})
        self.assertEqual(sum(data["coverage"]), len(papers))
        self.assertEqual(sum(rows(data)["agent-information"]["days"]), 2)
        self.assertEqual(sum(rows(data)["agent-uq"]["days"]), 1)

    def test_first_publication_and_complete_window_match_the_filter(self):
        papers = [paper(str(age), "LLM agents in game theory", age) for age in (0, -1, 3, 4, 9, 10, 32, 33, 92, 93)]
        papers += [paper("revision", "Mutual information", 3, preprint_at="2023-11-01T10:12:04Z"),
                   paper("undated", "LLM agents", published_at="2026-01", record_changed_at="2026-01-03"),
                   paper("other", "A paper with no matching keywords", 4)]
        data = build_insights(papers, AS_OF)
        self.assertEqual(data["end"], build_trends(papers, AS_OF)[0]["end"])
        self.assertEqual(data["end"], "2026-01-01")
        self.assertEqual(len(data["coverage"]), 90)
        self.assertEqual(sum(data["coverage"]), 8)
        self.assertEqual(papers[-3]["first_date"], "2023-11-01")
        self.assertIn("mutual-information", papers[-3]["signals"])
        self.assertEqual(papers[-2]["first_date"], "")
        self.assertIn("llm-agent", papers[-2]["signals"])
        self.assertEqual(rows(data)["agent-games"]["ids"], ["3", "4"])
        for size, count in [(7, 3), (30, 5), (90, 7)]:
            self.assertEqual(sum(rows(data)["agent-games"]["days"][-size:]), count)

        end = date.fromisoformat(data["end"])
        self.assertEqual(len(rows(data)), len(data["series"]))
        for row in data["series"]:
            self.assertTrue(row["description"])
            self.assertEqual(len(row["days"]), 90)
            for i, count in enumerate(row["days"]):
                day = (end - timedelta(days=89 - i)).isoformat()
                self.assertEqual(count, sum(row["key"] in p["signals"] and p["first_date"] == day
                                            for p in papers))

    def test_deduplication_excluded_documents_and_stable_examples(self):
        title = "Language agents and mutual information, mutual information, information theory"
        papers = [paper(i, title, 2) for i in ("c", "b", "a", "b")]
        papers += [paper(kind, title, document_type=kind)
                   for kind in ("company_report", "expert_blog", "commentary")]
        data = build_insights(papers, AS_OF)
        self.assertEqual(data["end"], "2026-01-02")
        self.assertEqual(sum(data["coverage"]), 3)
        self.assertEqual(rows(data)["agent-information"]["days"][-1], 3)
        self.assertEqual(rows(data)["agent-information"]["ids"], ["a", "b"])
        for p in papers[4:]:
            self.assertNotIn("signals", p)
            self.assertNotIn("first_date", p)

    def test_stale_data_preserves_filters_without_claiming_fresh_publications(self):
        papers = [paper("stale", "Information bottleneck", 8), paper("today", "LLM agents", 0)]
        for corpus in (papers, []):
            data = build_insights(corpus, AS_OF)
            self.assertEqual(data["end"], "")
            self.assertEqual(sum(data["coverage"]), 0)
            self.assertTrue(all(not row["ids"] and not any(row["days"]) for row in data["series"]))
        self.assertIn("information-bottleneck", papers[0]["signals"])
        self.assertIn("llm-agent", papers[1]["signals"])
        self.assertEqual(build_insights([paper("week", age=7)], AS_OF)["end"], "2025-12-28")
