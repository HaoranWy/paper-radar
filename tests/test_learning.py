import unittest
from zoneinfo import ZoneInfo
from unittest.mock import patch

from radar.learning import build_learning, local_day, offsets


def paper(pid, seen, concepts=("calibration",), **overrides):
    item = dict(id=pid, title="Confidence calibration for LLM agents",
                abstract="We propose Alpha, a framework for confidence calibration of LLM agents. "
                         "Our method improves accuracy by 4%.",
                score=8, document_type="research_article", topics=["agents"], first_seen_at=seen,
                published_at="2022-01-01", record_changed_at="2026-12-23", concepts=list(concepts))
    return dict(item, **overrides)


def update(items, stamp="2026-12-23T11:00:00+00:00", guides=None):
    meta = dict(mode="live", timezone="Asia/Shanghai", last_run=dict(finished_at=stamp))
    return build_learning(items, [], guides or [], meta)


class LearningTests(unittest.TestCase):
    def test_instant_and_calendar_precision(self):
        tz = ZoneInfo("Asia/Shanghai")
        self.assertEqual(local_day("2026-12-22T16:00:00Z", tz), "2026-12-23")
        self.assertEqual(local_day("2026-12-22", tz), "2026-12-22")
        for value in ("2026", "2026-12", "", "2026-02-30", None):
            self.assertFalse(local_day(value, tz))

    def test_next_day_no_false_additions_or_duplicates(self):
        items = [paper("a", "2026-12-22T15:59:00+00:00")]
        first = update(items, "2026-12-22T15:59:03Z")
        self.assertEqual(first["latest"], "2026-12-22")
        items.append(paper("b", "2026-12-22T16:00:00Z", ("calibration", "entropy")))
        items += [paper("blog", "2026-12-23", document_type="expert_blog"),
                  paper("report", "2026-12-23", document_type="company_report"),
                  paper("short", "2026-12-23", (), abstract="")]
        second = update(items)
        self.assertEqual(second, update(items))
        self.assertEqual(second["latest"], "2026-12-23")
        self.assertEqual(second["calendar"][0], dict(day="2026-12-23", papers=2, automatic=1,
                                                    linked=1, picks=["b"]))
        self.assertEqual(second["calendar"][1], first["calendar"][0])
        self.assertEqual(second["automatic"], 2)
        self.assertEqual(second["activity"]["calibration"]["added"], 1)
        self.assertEqual(second["activity"]["calibration"]["examples"], ["b", "a"])
        self.assertFalse(any("digest" in p for p in items[2:]))
        # Re-running collection without new records retains a visibly dated edition.
        third = update(items, "2026-12-24T04:00:00Z")
        self.assertEqual(third["as_of"], "2026-12-24")
        self.assertEqual(third["calendar"], second["calendar"])

    def test_cooccurrence_window_and_incomplete_dates(self):
        items = [paper("old", "2026-11-23", ("x", "y")), paper("new", "2026-12-23", ("x", "y", "y")),
                 paper("start", "2026-11-24", ("x", "y")), paper("unknown", "", ("x", "y"))]
        data = update(items)
        self.assertEqual(data["activity"]["x"]["related"], [dict(id="y", count=2)])
        self.assertEqual(data["activity"]["y"]["count"], 4)
        self.assertEqual(len(data["calendar"]), 3)
        self.assertEqual(data["activity"]["x"]["added"], 1)

    def test_original_quotes_only_and_browser_offsets(self):
        p = dict(title="Title", abstract="🎯 𝑃(X) & 中文. We find no effect.")
        row = dict(field="abstract", quote="We find no effect.", kind="结果", text="检查条件")
        guide = dict(focus="校准", check="是否有效？", rows=[row, dict(row, quote="unrelated")])
        result = offsets(p, guide)
        self.assertEqual(len(result["rows"]), 1)
        r = result["rows"][0]
        raw = p["abstract"].encode("utf-16-le")[2*r["start"]:2*r["end"]]
        self.assertEqual(raw.decode("utf-16-le"), row["quote"])
        self.assertNotIn("quote", r)
        self.assertIsNone(offsets(dict(p, abstract="changed"), guide))

    def test_manual_guide_precedence_and_rebuild_after_revision(self):
        items = [paper("a", "2026-12-23")]
        guides = [dict(pair=[dict(id="a", quote="Alpha, a framework")])]
        self.assertEqual(update(items, guides=guides)["automatic"], 0)
        items[0]["abstract"] = items[0]["abstract"].replace("Alpha", "Bravo")
        self.assertEqual(update(items, guides=guides)["automatic"], 1)
        self.assertIn("Bravo", items[0]["digest"]["focus"])
        items[0]["abstract"] = ""
        self.assertEqual(update(items, guides=guides)["automatic"], 0)
        self.assertNotIn("digest", items[0])

    def test_no_verified_excerpts_never_count_as_guided(self):
        items = [paper("a", "2026-12-23")]
        guide = dict(focus="test", check="test", rows=[dict(quote="wrong excerpt", field="abstract")])
        with patch("radar.learning.make_digest", return_value=guide):
            data = update(items)
        self.assertEqual(data["automatic"], 0)
        self.assertFalse(data["calendar"][0]["picks"])
        self.assertNotIn("digest", items[0])
