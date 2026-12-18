"""Exercise the real ingestion and site builder with small, offline publisher fixtures."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from shutil import copytree
import unittest
from unittest.mock import Mock, patch

import yaml
import run
from radar import reading
from radar.core import Store, make_record

CFG = yaml.safe_load((run.ROOT / "config.yaml").read_text(encoding="utf-8"))


def collect_feed(content, kind="company_report", **overrides):
    spec = dict(name="Author", url="https://example.org/feed")
    spec.update(overrides)
    http = Mock()
    http.get.return_value = SimpleNamespace(content=content.encode())
    result = reading.collect(http, kind, spec)
    http.get.assert_called_once()
    if spec.get("layout"):
        assert http.get.call_args.kwargs["html_page"]
    return result.records


class ReadingTests(unittest.TestCase):
    def test_company_filters_and_stable_links(self):
        feed = """<rss><channel>
          <item><title>New office</title><link>/index/office</link><category>Company</category></item>
          <item><title>Evaluation</title><link>/index/eval?utm_source=rss&amp;v=2#main</link>
          <category>Research</category><pubDate>Fri, 18 Dec 2026 00:00:00 GMT</pubDate></item>
          <item><title>Duplicate</title><link>/index/eval?v=2</link><category>Research</category></item>
          <item><title>New system card</title><link>/index/card</link></item>
          <item><title>Off site</title><link>https://bad.example/index/x</link><category>Research</category></item>
        </channel></rss>"""
        rows = collect_feed(feed, path_prefix="/index/", categories=["Research"], title_pattern="system card")
        self.assertEqual([r["title"] for r in rows], ["Evaluation", "New system card"])
        self.assertEqual(rows[0]["url"], "https://example.org/index/eval?v=2")
        self.assertEqual(rows[0]["document_type"], "company_report")
        self.assertEqual(rows[0]["status"], "posted")
        self.assertEqual(rows[1]["published_at"], "")

    def test_atom_preserves_author_and_uses_short_metadata_only(self):
        feed = """<feed xmlns="http://www.w3.org/2005/Atom"><entry>
          <title>Independent post</title><link rel="self" href="/wrong"/>
          <link rel="alternate" href="http://example.org//essay/"/>
          <author><name>Guest</name></author><updated>2026-02-03T10:00:00Z</updated>
          <summary>&lt;b&gt;Brief summary&lt;/b&gt;</summary><content>Entire article</content>
        </entry></feed>"""
        row, = collect_feed(feed, "expert_blog")
        self.assertEqual(row["authors"], ["Guest"])
        self.assertEqual(row["url"], "https://example.org/essay/")
        self.assertEqual(row["abstract"], "Brief summary")
        self.assertEqual(row["published_at"], "")
        self.assertTrue(row["updated_at"].startswith("2026-02-03"))

    def test_blog_backfill_limit_and_html(self):
        feed = """<rss><channel>
          <item><title>Earlier</title><link>/a</link><pubDate>2016-01-02</pubDate></item>
          <item><title>Recent</title><link>/b</link><pubDate>2018-03-04</pubDate>
            <description><![CDATA[<style>body{}</style><p>%s</p>]]></description></item>
        </channel></rss>""" % ("Long text " * 200)
        row, = collect_feed(feed, "expert_blog", limit=1)
        self.assertEqual(row["authors"], ["Author"])
        self.assertEqual(row["title"], "Recent")
        self.assertTrue(row["abstract"].startswith("Long text"))
        self.assertLessEqual(len(row["abstract"]), 321)
        self.assertEqual(row["code_links"], [])

    def test_company_indexes_keep_source_dates_and_links(self):
        samples = [
            ("anthropic", '<article><time>Dec 15, 2026</time><h3><a href="/research/agents">Agents</a></h3><p>Study</p></article>'),
            ("deepmind_cards", '<main><tr><th>Model X</th><td>Updated 15 December 2026</td><td><a href="/card">View</a></td></tr></main>'),
            ("deepseek", '<a class="ds-research-item" href="https://arxiv.org/abs/2601.12345"><span class="ds-research-date">2026 年 12 月 15 日</span><span class="ds-research-title">Technical report</span></a>'),
            ("kimi", '<div class="menu-card"><a href="/en/blog/kimi" aria-label="Kimi"></a>2026-12-15</div>'),
        ]
        for layout, html in samples:
            with self.subTest(layout=layout):
                row, = collect_feed(html, layout=layout, extra_hosts=["arxiv.org"])
                self.assertTrue((row["published_at"] or row["updated_at"]).startswith("2026-12-15"))
                self.assertEqual(bool(row["published_at"]), layout != "deepmind_cards")
                self.assertTrue(row["url"].startswith("https://"))

    def test_invalid_or_denied_source_cannot_claim_success(self):
        for body in ("<html>Access denied</html>", "<!DOCTYPE rss><rss/>",
                     "<rss><item><link>javascript:alert(1)</link><title>X</title></item></rss>"):
            with self.subTest(body=body), self.assertRaises(ValueError):
                collect_feed(body)

    def test_separate_identity_quota_and_replay(self):
        cfg = {**CFG, "site": {**CFG["site"], "max_display": 1, "max_per_reading_section": 1}}
        store = Store({"papers": []}, cfg)
        record = make_record(source="Lab", family="Lab", document_type="research_article",
                             title="A long identical title for all three entries",
                             authors=["Author"], url="https://example.org/shared", abstract="LLM agents")
        store.ingest([record], "2026-01-01")
        pid = next(iter(store.papers))
        rows = [dict(record, status="posted", document_type=kind, abstract="")
                for kind in ("company_report", "expert_blog")]
        self.assertEqual(store.ingest(rows, "2026-01-02"), (2, 0))
        self.assertEqual(store.ingest(rows, "2026-01-03"), (0, 0))
        self.assertEqual(store.papers[pid]["status"], "preprint")
        store.ingest([dict(rows[1], url="https://example.org/new", published_at="2026-03-02")], "2026-03-03")
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            copytree(run.ROOT / "web", root / "web")
            with patch.object(run, "ROOT", root):
                run.build_site(store, cfg, {})
            data = json.loads((root / "site/papers.json").read_text())
        self.assertEqual(data["meta"]["displayed"], 3)
        self.assertTrue(data["meta"]["display_truncated"])
        self.assertEqual({r["document_type"] for r in data["papers"]},
                         {"research_article", "company_report", "expert_blog"})
        self.assertIn("https://example.org/new", {r["url"] for r in data["papers"]})

    def test_daily_jobs_have_separate_status_and_disable_switch(self):
        cfg = {**CFG, "sources": {**CFG["sources"], "expert_blogs": [
            {"name": "A", "url": "https://example.org/a"},
            {"name": "B", "url": "https://example.org/b", "enabled": False}]}}
        jobs = dict(run.build_jobs(cfg, Mock(), {}))
        self.assertIn("专家博客 · A", jobs)
        self.assertNotIn("专家博客 · B", jobs)
        self.assertIn("公司报告 · OpenAI", jobs)
        with patch.object(reading, "collect") as collect:
            jobs["专家博客 · A"]()
            self.assertEqual(collect.call_args.args[1:], ("expert_blog", cfg["sources"]["expert_blogs"][0]))

    def test_reading_terms_do_not_expand_paper_search(self):
        store = Store({"papers": []}, CFG)
        record = make_record(source="Lab", family="Lab", title="Chain of Thought",
                             url="https://example.org/post")
        self.assertEqual(store.ingest([record], "2026-01-01"), (0, 0))
        store.ingest([dict(record, status="posted", document_type="expert_blog")], "2026-01-01")
        self.assertEqual(next(iter(store.papers.values()))["topics"], ["reasoning"])
        self.assertNotIn("chain of thought", run.collect.source_terms(CFG))
