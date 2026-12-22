import unittest
from datetime import date

from radar.trends import build_trends


AS_OF = date(2026, 12, 30)


def paper(pid, day=29, title="Nash equilibrium", **fields):
    return dict(id=pid, title=title, published_at=f"2026-12-{day:02d}", **fields)


def rows(window):
    return {group["name"]: group["rows"] for group in window["groups"]}


class TrendTests(unittest.TestCase):
    def test_adjacent_complete_windows(self):
        papers = [paper(str(day), day) for day in (1, 2, 15, 16, 22, 23, 29, 30, 31)]
        week, fortnight = build_trends(papers, AS_OF)
        for window, days, start, ids in (
            (week, 7, "2026-12-23", ["29", "23"]),
            (fortnight, 14, "2026-12-16", ["29", "23", "22", "16"]),
        ):
            self.assertEqual((window["days"], window["start"], window["end"]),
                             (days, start, "2026-12-29"))
            self.assertEqual(rows(window)["博弈论"],
                             [dict(label="纳什均衡", ids=ids, previous=2)])

    def test_aliases_and_context_across_title_and_abstract(self):
        papers = [
            paper("a", title="LLMs and tool-use", abstract="Mutual information, Nash equilibria"),
            paper("b", title="Nash equilibrium via mutual information",
                  abstract="Function calling in large language models"),
            paper("c", title="Tool calling in a laboratory"),
            paper("d", title="LLMs and tool usefulness"),
            paper("e", title="Mutual", abstract="information"),
        ]
        groups = rows(build_trends(papers, AS_OF)[0])
        for group, label in (("大模型与 Agent", "工具调用"), ("信息论", "互信息估计与应用"),
                             ("博弈论", "纳什均衡")):
            self.assertEqual(groups[group], [dict(label=label, ids=["a", "b"], previous=0)])

    def test_first_appearance_and_distinct_papers_only(self):
        one = paper("a", title="Nash equilibria and Nash equilibrium", abstract="Nash equilibrium")
        papers = [one, one, paper("old", preprint_at="2026-12-20T08:00:00Z")]
        papers.extend(paper(kind, document_type=kind)
                      for kind in ("company_report", "expert_blog", "commentary"))
        self.assertEqual(rows(build_trends(papers, AS_OF)[0])["博弈论"], [])
        papers.append(paper("b", 28))
        self.assertEqual(rows(build_trends(papers, AS_OF)[0])["博弈论"],
                         [dict(label="纳什均衡", ids=["a", "b"], previous=1)])

    def test_rank_by_current_count_then_absolute_growth(self):
        papers = [paper(pid, title="Nash equilibrium, mechanism design, mean-field games")
                  for pid in ("a", "b")]
        papers += [paper("c"), paper("d", 22, "Nash equilibrium and mechanism design")]
        ranked = rows(build_trends(papers, AS_OF)[0])["博弈论"]
        self.assertEqual([r["label"] for r in ranked], ["纳什均衡", "平均场博弈", "机制设计与激励"])

    def test_no_recent_publication_or_day_precision(self):
        papers = [paper("stale", 22)]
        for stamp in ("", "2026", "2026-12", "2026-12-99"):
            papers.append(dict(paper(stamp), published_at=stamp, record_changed_at="2026-12-29"))
        self.assertEqual(build_trends(papers, AS_OF), [])
        self.assertEqual(build_trends([paper("latest", 23)], AS_OF)[0]["end"], "2026-12-23")
