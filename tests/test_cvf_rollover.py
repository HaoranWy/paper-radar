"""Exercise the January rollover and the transition to published proceedings offline."""

import json
import unittest
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import Mock, patch

import requests

import run
from radar.collect import HTTP, cvf
from radar.core import Store
if __package__:
    from .test_cvf_recovery import CFG, ORIGIN, ROBOTS, WORKS, VENUE, response, work
else:
    from test_cvf_recovery import CFG, ORIGIN, ROBOTS, WORKS, VENUE, response, work


JAN = datetime(2027, 1, 1, 7, 17, tzinfo=timezone.utc)
EDITION = "CVPR2027"


def feed(*items, total=None):
    return response(WORKS, json.dumps({"message": {
        "items": list(items), "total-results": len(items) if total is None else total,
    }}))


def previous_error(edition):
    return {"sources": {edition: {"status": "error", "fetched": 0, "last_success_at": ""}}}


def early_work(title="LLM agents for planning"):
    return work(1, title, DOI="10.1109/CVPR52734.2027.00001",
                **{"container-title": [VENUE.replace("2025", "2027")],
                   "published": {"date-parts": [[2027, 1, 1]]}})


class CVFRolloverTests(unittest.TestCase):
    def setUp(self):
        self.cfg = deepcopy(CFG)
        self.cfg["fetch"]["retries"] = 1
        self.clock = self.enterContext(patch("radar.collect.datetime", wraps=datetime))
        self.clock.now.return_value = JAN
        self.enterContext(patch("radar.collect.time.sleep"))

    def probe(self, edition, fallback, *, at=JAN, state=None):
        self.clock.now.return_value = at
        if state is None:
            state = previous_error(edition)
        http = HTTP(self.cfg)
        with patch.object(http.session, "get", side_effect=[response(ROBOTS, status=403), fallback]) as get:
            result = cvf(http, self.cfg, edition, state)
        self.assertEqual([call.args[0] for call in get.call_args_list], [ROBOTS, WORKS])
        self.assertFalse(result.complete)
        return result

    def test_january_recovery_and_first_day_of_expected_month(self):
        for edition, month in [(EDITION, 6), ("ICCV2027", 10)]:
            cutoff = datetime(2027, month, 1, tzinfo=timezone.utc)
            for at in (JAN, cutoff - timedelta(seconds=1)):
                with self.subTest(edition=edition, at=at):
                    result = self.probe(edition, feed(), at=at)
                    self.assertFalse(result.available)
                    self.assertFalse(result.failed)
                    self.assertFalse(result.records)
            with self.subTest(edition=edition, at=cutoff):
                self.assertTrue(self.probe(edition, feed(), at=cutoff).failed)
        self.assertTrue(self.probe("CVPR2026", feed()).failed)

    def test_calendar_uses_configured_month(self):
        self.cfg["sources"]["cvf"]["expected_month"]["CVPR"] = 2
        self.assertTrue(self.probe(EDITION, feed(), at=JAN.replace(month=2)).failed)

    def test_missing_or_inconsistent_evidence_is_still_an_error(self):
        for fallback in (requests.Timeout(), response(WORKS, "not JSON"),
                         response(WORKS, '{"status":"error","message":{"items":[],"total-results":0}}'),
                         response(WORKS, '{"message":{"items":[]}}'),
                         feed(total=2), feed(total=False), feed(work(1))):
            with self.subTest(fallback=fallback):
                result = self.probe(EDITION, fallback)
                self.assertTrue(result.failed)
                self.assertFalse(result.records)

    def test_missing_index_probes_backup_before_and_after_cutoff(self):
        for status in (404, 200):
            for month in (1, 6):
                with self.subTest(status=status, month=month):
                    self.clock.now.return_value = JAN.replace(month=month)
                    http = HTTP(self.cfg)
                    endpoints = [response(ROBOTS, "User-agent: *\nAllow: /"),
                                 response(ORIGIN, "<html></html>", status), feed()]
                    with patch.object(http.session, "get", side_effect=endpoints) as get:
                        result = cvf(http, self.cfg, EDITION, previous_error(EDITION))
                    self.assertEqual(get.call_args.args[0], WORKS)
                    self.assertFalse(result.complete)
                    self.assertEqual(result.failed, month == 6)

    def test_previously_active_edition_cannot_revert_to_not_yet_published(self):
        for old in ({"status": "ok", "last_success_at": JAN.isoformat()},
                    {"status": "partial", "fetched": 1, "last_success_at": ""}):
            with self.subTest(old=old):
                state = {"sources": {EDITION: old}}
                self.assertTrue(self.probe(EDITION, feed(), state=state).failed)

    def test_valid_but_filtered_paper_still_proves_publication(self):
        state = previous_error(EDITION)
        result = self.probe(EDITION, feed(early_work("Landscape Photography")), state=state)
        self.assertTrue(result.available)
        self.assertFalse(result.failed)
        self.assertFalse(result.records)
        # Only the persistent publication marker survives successive failed probes.
        self.assertTrue(self.probe(EDITION, feed(), state=state).failed)

    def test_early_release_then_official_recovery_and_outage(self):
        state = previous_error(EDITION)
        store = Store({"papers": []}, self.cfg)
        args = SimpleNamespace(build_only=False, source=[EDITION])
        index = '<dt class="ptitle"><a href="/content/CVPR2027/html/New.html">LLM agents for images</a></dt>'
        details = '<meta name="citation_title" content="LLM agents for images"><div id="abstract">Example</div>'
        endpoints = [response(ROBOTS, status=403), feed(),
                     response(ROBOTS, status=403), feed(early_work()),
                     response(ROBOTS, "User-agent: *\nAllow: /"), response(ORIGIN, index), response(ORIGIN, details),
                     response(ROBOTS, status=403), feed()]
        with patch.object(run, "datetime", wraps=datetime) as clock, patch.object(run, "now_iso") as now, \
                patch.object(run, "build_site", return_value="test"), patch("requests.Session.get", side_effect=endpoints):
            last = ""
            for days, status, code in [(0, "unavailable", 0), (1, "partial", 0), (2, "ok", 0), (33, "error", 1)]:
                at = JAN + timedelta(days=days)
                clock.now.return_value = self.clock.now.return_value = at
                now.return_value = at.isoformat()
                self.assertEqual(run.run_live(args, Mock(), store, state, self.cfg, []), code)
                report = state["sources"][EDITION]
                self.assertEqual(report["status"], status)
                self.assertEqual(state["last_run"]["failed_sources"], code)
                if status == "ok":
                    last = at.isoformat()
                self.assertEqual(report["last_success_at"], last)
                if status == "partial":
                    self.assertEqual(report["fetched"], 1)
                    self.assertEqual(len(store.papers), 1)
