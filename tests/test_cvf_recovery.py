"""Offline CVF outage, fallback and recovery tests. No requests leave the process."""

import json
import unittest
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import requests
import yaml

import run
from radar.collect import HTTP, RobotsUnavailable, cvf
from radar.core import Store, make_record


CFG = yaml.safe_load((Path(__file__).resolve().parents[1] / "config.yaml").read_text(encoding="utf-8"))
ORIGIN = "https://openaccess.thecvf.com"
ROBOTS = ORIGIN + "/robots.txt"
WORKS = "https://api.crossref.org/works"
VENUE = "2025 IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR)"
MAIN = "CVPR2025"


def response(url, body="", status=200):
    r = requests.Response()
    r.url, r.status_code = url, status
    r._content = body.encode()
    return r


def crossref(*items):
    return response(WORKS, json.dumps({"message": {"items": list(items)}}))


def work(number, title="LLM agents for planning", **fields):
    return {"type": "proceedings-article", "DOI": f"10.1109/CVPR52734.2025.{number:05d}",
            "title": [title], "container-title": [VENUE],
            "published": {"date-parts": [[2025, 6, 11]]}, **fields}


def snapshot(collection=MAIN, days=2):
    last = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
    url = f"{ORIGIN}/content/{collection}/html/Test.html"
    record = make_record(source="CVF", family="会议", url=url, title="LLM Agents: Memory",
                         status="published", published=collection[-4:], venue=collection)
    return {"sources": {MAIN: {"last_success_at": last}},
            "detail_cache": {url: {"checked": last, "record": record}}}


class CVFRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.cfg = deepcopy(CFG)
        self.cfg["fetch"]["retries"] = 1
        sleep = patch("radar.collect.time.sleep")
        sleep.start()
        self.addCleanup(sleep.stop)

    def test_robots_failure_cached_once_per_host_per_run_without_html(self):
        for problem in (response(ROBOTS, status=403), requests.Timeout("timeout")):
            with self.subTest(problem=problem):
                http = HTTP(self.cfg)
                with patch.object(http.session, "get", side_effect=[problem]) as get:
                    for key in ("CVPR2026", MAIN, "ICCV2025"):
                        with self.assertRaises(RobotsUnavailable):
                            http.get(f"{ORIGIN}/{key}?day=all", html_page=True)
                self.assertEqual([call.args[0] for call in get.call_args_list], [ROBOTS])

    def collect(self, state, fallback):
        http = HTTP(self.cfg)
        with patch.object(http.session, "get", side_effect=[response(ROBOTS, status=403), fallback]) as get:
            result = cvf(http, self.cfg, MAIN, state)
        self.assertEqual([call.args[0] for call in get.call_args_list], [ROBOTS, WORKS])
        self.assertFalse(result.complete)
        return result, get.call_args.kwargs["params"]

    def test_recent_cache_keeps_history_without_reingesting_old_records(self):
        state = snapshot()
        before = deepcopy(state)
        result, params = self.collect(state, requests.Timeout("Crossref offline"))
        self.assertFalse(result.failed)
        self.assertEqual(result.records, [])
        self.assertEqual(state, before)
        self.assertIn("robots.txt", result.note)
        self.assertIn("Crossref", result.note)
        last = state["sources"][MAIN]["last_success_at"]
        self.assertIn("from-update-date:" + last[:10], params["filter"])

    def test_stale_missing_or_unrelated_cache_does_not_mask_outage(self):
        for state in ({}, snapshot(days=31), snapshot(days=-1), snapshot("CVPR2026"), snapshot("ICCV2025")):
            for fallback in (requests.Timeout(), crossref()):
                with self.subTest(last=state.get("sources"), fallback=fallback):
                    result, params = self.collect(state, fallback)
                    self.assertTrue(result.failed)
                    self.assertEqual(result.records, [])
                    self.assertNotIn("from-update-date:", params["filter"])

    def test_crossref_verifies_main_conference_independently_of_server_filter(self):
        mismatches = [
            work(1, **{"container-title": [VENUE + " Workshops"]}),
            work(2, DOI="10.1109/CVPRW52734.2025.00002"),
            work(3, DOI="10.1109/ICCV51701.2025.00003"),
            work(4, DOI="10.1109/CVPR52734.2024.00004"),
            work(5, published={"date-parts": [[2026]]}),
            work(6, type="journal-article"),
            work(7, title=""),
        ]
        result, _ = self.collect({}, crossref(*mismatches))
        self.assertTrue(result.failed)
        self.assertFalse(result.records)
        result, params = self.collect({}, crossref(*mismatches, work(8), work(8)))
        self.assertFalse(result.failed)
        self.assertIn("container-title:" + VENUE, params["filter"])
        self.assertEqual(len(result.records), 1)
        paper = result.records[0]
        self.assertEqual(paper["doi"], "10.1109/cvpr52734.2025.00008")
        self.assertEqual(paper["venue"], VENUE)
        self.assertEqual(paper["metadata_provider"], "Crossref")
        self.assertNotEqual(paper["source"], "CVF")

    def test_deduplicates_normalized_cached_titles_and_prefilters_irrelevant_work(self):
        result, _ = self.collect(snapshot(), crossref(work(1, "LLM AGENTS — memory"),
                                                     work(2, "Landscape Photography"), work(3)))
        self.assertFalse(result.failed)
        self.assertEqual([p["doi"] for p in result.records], ["10.1109/cvpr52734.2025.00003"])

    def test_source_health_watermark_and_next_run_recovery(self):
        state = snapshot()
        store = Store({"papers": []}, self.cfg)
        previous = state["sources"][MAIN]["last_success_at"]
        args = SimpleNamespace(build_only=False, source=[])
        index = '<dl><dt class="ptitle"><a href="/content/CVPR2025/html/New.html">LLM agents for images</a></dt></dl>'
        details = '<meta name="citation_title" content="LLM agents for images"><div id="abstract">Example</div>'
        endpoints = [response(ROBOTS, status=403), requests.Timeout(),
                     response(ROBOTS, "User-agent: *\nAllow: /"),
                     response(ORIGIN + "/CVPR2025?day=all", index),
                     response(ORIGIN + "/content/CVPR2025/html/New.html", details)]

        def jobs(cfg, http, source_state):
            return [(MAIN, lambda: cvf(http, cfg, MAIN, source_state))]

        with patch.object(run, "build_jobs", side_effect=jobs), patch.object(run, "build_site", return_value="test"), \
                patch("requests.Session.get", side_effect=endpoints) as get:
            self.assertEqual(run.run_live(args, Mock(), store, state, self.cfg, []), 0)
            first = state["sources"][MAIN]
            self.assertEqual(first["status"], "partial")
            self.assertEqual(first["last_success_at"], previous)
            self.assertEqual(first["fetched"], 0)
            self.assertFalse(store.papers)
            self.assertEqual(run.run_live(args, Mock(), store, state, self.cfg, []), 0)
        second = state["sources"][MAIN]
        self.assertEqual(second["status"], "ok")
        self.assertGreater(second["last_success_at"], previous)
        self.assertEqual(second["last_success_at"], second["attempted_at"])
        self.assertEqual(second["fetched"], 1)
        self.assertEqual(len(store.papers), 1)
        self.assertEqual([call.args[0] for call in get.call_args_list],
                         [ROBOTS, WORKS, ROBOTS, ORIGIN + "/CVPR2025?day=all",
                          ORIGIN + "/content/CVPR2025/html/New.html"])
