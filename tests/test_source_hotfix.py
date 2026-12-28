"""Offline regression tests; fake responses are not live paper records."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import requests
import yaml
import run
from radar.archive import Archive
from radar.collect import HTTP, Result, arxiv, openreview, retry_after_seconds, source_error, source_terms
from radar.core import Store, make_record

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / 'config.yaml').read_text(encoding='utf-8'))
VENUE = 'ICLR.cc/2026/Conference'
SINCE = '2026-09-16T00:00:00+00:00'


def config(terms=None):
    c = copy.deepcopy(CFG)
    c['topics'] = [{'id': 'agents', 'label': 'Agents', 'weight': 3,
                    'terms': terms or ['llm agent']}]
    c['fetch']['max_pages'] = 3
    return c


def http_error(status, name='TestError'):
    response = requests.Response()
    response.status_code = status
    response.url = 'https://api2.openreview.net/notes'
    response._content = json.dumps({'name': name, 'token': 'DO_NOT_LOG_THIS'}).encode()
    return requests.HTTPError('upstream refused', response=response)


def note(nid='public', venue=VENUE, **extra):
    return {'id': nid, 'readers': ['everyone'], 'content': {
        'title': {'value': 'Reliable LLM agents'},
        'abstract': {'value': 'llm agent uncertainty'},
        'authors': {'value': ['Fixture Author']},
        'venueid': {'value': venue}}, **extra}


def feed(n=1, total=None, stamp='2026-10-01T00:00:00Z'):
    entries = ''.join(f'''<entry><id>https://arxiv.org/abs/2610.{i:05d}</id>
        <title>Reliable LLM agents {i}</title><published>{stamp}</published>
        <updated>{stamp}</updated><summary>llm agent test</summary>
        <author><name>Fixture Author</name></author></entry>''' for i in range(n))
    return (f'<feed xmlns="http://www.w3.org/2005/Atom" '
            f'xmlns:opensearch="http://a9.com/-/spec/opensearch/1.1/">'
            f'<opensearch:totalResults>{n if total is None else total}</opensearch:totalResults>'
            f'{entries}</feed>').encode()


class FakeHTTP:
    def __init__(self, callback):
        self.callback = callback
        self.calls = []

    def get(self, url, params=None, **kw):
        self.calls.append((url, params))
        value = self.callback(url, params)
        return SimpleNamespace(content=value, json=lambda: value)


class ArxivHotfixTests(unittest.TestCase):
    def test_rate_limit_retries_same_request_after_cooldown(self):
        limited = http_error(429).response
        limited.headers['Retry-After'] = '45'
        ok = requests.Response()
        ok.status_code = 200
        ok._content = feed()
        h = HTTP(config())
        with patch.object(h.session, 'get', side_effect=[limited, ok]) as get, \
             patch('radar.collect.time.sleep') as sleep:
            r = arxiv(h, config(), SINCE)
        self.assertTrue(r.complete)
        self.assertFalse(r.failed)
        self.assertEqual(get.call_args_list[0], get.call_args_list[1])
        sleep.assert_any_call(45)

    def test_http_date_retry_delay(self):
        with patch('radar.collect.time.time', return_value=0):
            self.assertEqual(retry_after_seconds('Thu, 01 Jan 1970 00:01:00 GMT'), 60)
        self.assertEqual(retry_after_seconds('invalid'), 0)

    def test_persistent_rate_limit_stops_batches_and_keeps_failure(self):
        c = config([f'term {n}' for n in range(24)])
        h = HTTP(c)
        with patch.object(h.session, 'get', return_value=http_error(429).response) as get, \
             patch('radar.collect.time.sleep') as sleep:
            r = arxiv(h, c, SINCE)
        self.assertTrue(r.failed)
        self.assertFalse(r.complete)
        self.assertEqual(get.call_count, 3)
        self.assertEqual([call.args[0] for call in sleep.call_args_list if call.args[0] >= 30],
                         [30, 60])

    def test_only_finished_queries_use_incremental_cutoff_after_partial_run(self):
        c = config(['broad', 'small'])
        c['sources']['arxiv']['query_batch_size'] = 1
        c['fetch']['max_pages'] = 2
        def callback(url, params):
            return feed(1, total=100 if 'broad' in params['search_query'] else 2)
        with patch('radar.collect.now_iso', return_value='2026-10-10T00:00:00+00:00'):
            first = arxiv(FakeHTTP(callback), c, SINCE)
        self.assertFalse(first.complete)
        self.assertEqual(len(first.cursor['checked']), 1)
        h = FakeHTTP(callback)
        second = arxiv(h, c, SINCE, cursor=first.cursor)
        self.assertEqual([p['start'] for _, p in h.calls], [0, 1, 0])
        self.assertFalse(second.complete)
        c['topics'][0]['terms'][1] = 'new query'
        h = FakeHTTP(callback)
        arxiv(h, c, SINCE, cursor=first.cursor)
        self.assertEqual([p['start'] for _, p in h.calls], [0, 1, 0, 1])

    def test_all_terms_batched_without_duplicates(self):
        c = config([f'term {n}' for n in range(17)])
        h = FakeHTTP(lambda url, params: feed())
        r = arxiv(h, c, SINCE)
        self.assertEqual(len(h.calls), 3)
        self.assertEqual([p['search_query'].count('all:') for _, p in h.calls], [8, 8, 1])
        self.assertTrue(all(p['max_results'] <= 100 for _, p in h.calls))
        self.assertEqual(len(r.records), 1)
        self.assertTrue(r.complete)
        self.assertFalse(r.failed)

    def test_theory_queries_retain_ai_cursors_and_cover_crossover_papers(self):
        original = copy.deepcopy(CFG)
        original['topics'] = [t for t in original['topics']
                              if t['id'] not in {'information_theory', 'game_theory'}]
        old = FakeHTTP(lambda u, p: feed(0))
        arxiv(old, original, SINCE)
        previous = [p['search_query'] for _, p in old.calls]
        cursor = {'checked': {q: '2026-10-10T00:00:00+00:00' for q in previous}}
        h = FakeHTTP(lambda u, p: feed(1, total=2))
        with patch('radar.collect.now_iso', return_value='2026-10-11T00:00:00+00:00'):
            result = arxiv(h, CFG, SINCE, cursor=cursor)
        # The Oct 1 feed is outside the overlap of every previously scanned batch.
        self.assertEqual([p['search_query'] for _, p in h.calls[-len(previous):]], previous)
        extra = {p['search_query'] for _, p in h.calls[:-len(previous)]}
        self.assertTrue(set(previous).isdisjoint(extra))
        self.assertTrue(any('cat:cs.IT' in q and 'cat:math.IT' in q and 'mutual information' in q
                            for q in extra))
        self.assertTrue(any('cat:cs.GT' in q and 'Nash equilibrium' in q for q in extra))
        self.assertTrue(all('cat:cs.AI' in q and q.count('all:') <= 8 for q in extra))
        self.assertTrue(result.complete)

    def test_theory_backfills_once_despite_fresh_source_watermark(self):
        c = config()
        c['topics'].extend(t for t in CFG['topics'] if t['id'] in {'information_theory', 'game_theory'})
        def callback(url, params):
            query = params['search_query']
            if 'mutual information' in query:
                term, identifier = b'Mutual information', b'2609.00001'
            elif 'Nash equilibrium' in query:
                term, identifier = b'Nash equilibrium', b'2609.00002'
            else:
                return feed(0)
            stamp = '2026-09-09'
            if params['start']:
                stamp, identifier = '2026-08-20', b'2608.00001'
            return (feed(1, total=2, stamp=stamp).replace(b'2610.00000', identifier)
                    .replace(b'Reliable LLM agents', term).replace(b'llm agent test', b''))
        h = FakeHTTP(callback)
        since = '2026-09-24T00:00:00+00:00'
        with patch('radar.collect.now_iso', return_value='2026-10-01T00:00:00+00:00'):
            first = arxiv(h, c, since)
        self.assertTrue(first.complete)
        self.assertEqual(len(first.records), 2)
        store = Store({'papers': []}, c)
        store.ingest(first.records, '2026-10-01')
        self.assertEqual(sorted(p['topics'] for p in store.papers.values()),
                         [['game_theory'], ['information_theory']])
        h = FakeHTTP(callback)
        with patch('radar.collect.now_iso', return_value='2026-10-02T00:00:00+00:00'):
            second = arxiv(h, c, since, cursor=first.cursor)
        self.assertEqual(second.records, [])
        self.assertTrue(all(p['start'] == 0 for _, p in h.calls))

    def test_shared_page_limit_rotates_to_pending_query_without_claiming_success(self):
        c = config(["a", "b", "c"])
        c["sources"]["arxiv"].update(query_batch_size=1, max_requests=2)
        h = FakeHTTP(lambda u, params: feed())
        first = arxiv(h, c, SINCE)
        self.assertEqual(len(h.calls), 2)
        self.assertFalse(first.complete)
        self.assertFalse(first.failed)
        self.assertIn('all:"c"', first.cursor["next_query"])
        second = arxiv(h, c, SINCE, cursor=first.cursor)
        self.assertEqual(h.calls[2][1]["search_query"], first.cursor["next_query"])
        self.assertIn('all:"b"', second.cursor["next_query"])

    def test_rescan_head_then_resume_only_if_old_tail_overlaps(self):
        c = config()
        c["sources"]["arxiv"]["page_size"] = 2
        c["fetch"]["max_pages"] = 4
        def callback(url, params):
            day = 20 - params["start"]
            page = feed(2, total=12, stamp=f"2026-10-{day - 1:02d}T00:00:00Z")
            return page.replace(f"2026-10-{day - 1:02d}".encode(), f"2026-10-{day:02d}".encode(), 2)
        with patch("radar.collect.now_iso", return_value="2026-10-29T00:00:00+00:00"):
            first = arxiv(FakeHTTP(callback), c, SINCE)
        self.assertFalse(first.complete)
        self.assertEqual(next(iter(first.cursor["pending"].values()))["offset"], 8)
        self.assertFalse(first.cursor["checked"])
        h = FakeHTTP(callback)
        second = arxiv(h, c, SINCE, cursor=first.cursor)
        self.assertEqual([p["start"] for _, p in h.calls], [0, 6, 8, 10])
        self.assertTrue(second.complete)
        self.assertFalse(second.cursor["pending"])

        def moved(url, params):
            if params["start"] == 6:
                return feed(2, total=12, stamp="2026-10-11T00:00:00Z")
            return callback(url, params)
        h = FakeHTTP(moved)
        third = arxiv(h, c, SINCE, cursor=first.cursor)
        self.assertEqual([p["start"] for _, p in h.calls], [0, 6, 2, 4])
        self.assertFalse(third.complete)
        self.assertFalse(third.cursor["checked"])

    def test_rate_limit_preserves_failed_batch_priority_and_error(self):
        c = config(["prior", "interrupted", "last"])
        c["sources"]["arxiv"]["query_batch_size"] = 1
        def fail(url, params):
            if 'all:"interrupted"' in params["search_query"]:
                raise http_error(429)
            return feed()
        first = arxiv(FakeHTTP(fail), c, SINCE)
        self.assertTrue(first.failed)
        self.assertIn('all:"interrupted"', first.cursor["next_query"])
        h = FakeHTTP(lambda u, params: feed())
        second = arxiv(h, c, SINCE, cursor=first.cursor)
        self.assertEqual(h.calls[0][1]["search_query"], first.cursor["next_query"])
        self.assertTrue(second.complete)

    def test_successful_batch_survives_another_failure(self):
        c = config([f'term {n}' for n in range(9)])
        def callback(url, params):
            if 'all:"term 8"' in params['search_query']:
                raise http_error(500)
            return feed()
        r = arxiv(FakeHTTP(callback), c, SINCE)
        self.assertEqual(len(r.records), 1)
        self.assertFalse(r.complete)
        self.assertTrue(r.failed)

    def test_consistent_outage_stops_after_two_batches(self):
        def callback(url, params):
            raise http_error(500)
        h = FakeHTTP(callback)
        r = arxiv(h, config([f'term {n}' for n in range(40)]), SINCE)
        self.assertEqual(len(h.calls), 2)
        self.assertTrue(r.failed)
        self.assertFalse(r.complete)

    def test_empty_feed_is_valid(self):
        r = arxiv(FakeHTTP(lambda u, p: feed(0)), config(), SINCE)
        self.assertEqual(r.records, [])
        self.assertTrue(r.complete)
        self.assertFalse(r.failed)

    def test_inconsistent_empty_page_is_failure(self):
        r = arxiv(FakeHTTP(lambda u, p: feed(0, total=2)), config(), SINCE)
        self.assertFalse(r.complete)
        self.assertTrue(r.failed)

    def test_pages_continue_to_reported_total(self):
        c = config()
        c['sources']['arxiv']['page_size'] = 1
        h = FakeHTTP(lambda u, p: feed(1, total=2))
        r = arxiv(h, c, SINCE)
        self.assertEqual([p['start'] for _, p in h.calls], [0, 1])
        self.assertTrue(r.complete)

    def test_date_cutoff_stops_pagination(self):
        h = FakeHTTP(lambda u, p: feed(1, total=100, stamp='2026-01-01T00:00:00Z'))
        r = arxiv(h, config(), SINCE)
        self.assertEqual(len(h.calls), 1)
        self.assertEqual(r.records, [])
        self.assertTrue(r.complete)

    def test_page_budget_stays_partial(self):
        c = config()
        c['fetch']['max_pages'] = 1
        r = arxiv(FakeHTTP(lambda u, p: feed(1, total=100)), c, SINCE)
        self.assertFalse(r.complete)
        self.assertFalse(r.failed)
        self.assertEqual(len(r.records), 1)

    def test_terms_not_replaced_or_deleted(self):
        original = list(dict.fromkeys(t for topic in CFG['topics'] for t in topic['terms']))
        self.assertEqual(source_terms(CFG), original)

    def test_error_summary_does_not_leak_payload(self):
        message = source_error(http_error(403, 'ChallengeRequiredError'))
        self.assertIn('HTTP 403', message)
        self.assertIn('ChallengeRequiredError', message)
        self.assertNotIn('DO_NOT_LOG_THIS', message)

    def test_quick_retry_prioritizes_rate_limit_then_revisits_timeout_and_new_batch(self):
        c = config(['done', 'timeout', 'limited'])
        c['sources']['arxiv']['query_batch_size'] = 1
        attempted = '2026-10-01T00:00:00+00:00'
        retry = '2026-10-01T01:00:00+00:00'

        def interrupted(url, params):
            if 'all:"timeout"' in params['search_query']:
                raise requests.Timeout()
            if 'all:"limited"' in params['search_query']:
                raise http_error(429)
            return feed(0)

        original = FakeHTTP(interrupted)
        with patch('radar.collect.now_iso', return_value=attempted), \
             patch('radar.collect.time.time', return_value=1000):
            first = arxiv(original, c, SINCE)
        self.assertTrue(first.failed)
        done, timeout, limited = [p['search_query'] for _, p in original.calls]
        self.assertEqual(first.cursor['checked'], {done: attempted})
        self.assertEqual(first.cursor['next_query'], limited)
        c['topics'][0]['terms'].append('new')
        h = FakeHTTP(lambda u, p: feed(0))
        with patch('radar.collect.now_iso', return_value=retry), \
             patch('radar.collect.time.time', return_value=4600):
            result = arxiv(h, c, SINCE, cursor=first.cursor, resume_after=attempted)
        queries = [p['search_query'] for _, p in h.calls]
        self.assertEqual(queries[0], limited)
        self.assertEqual(len(queries), 3)
        self.assertIn(timeout, queries)
        self.assertNotIn(done, queries)
        self.assertTrue(any('all:"new"' in q for q in queries))
        self.assertTrue(result.complete)
        self.assertFalse(result.failed)
        self.assertEqual(result.cursor['checked'][done], attempted)
        self.assertEqual(result.watermark, attempted)

    def test_quick_retry_only_skips_finished_current_batches_and_keeps_earliest_check(self):
        c = config(['old', 'done', 'pending', 'next'])
        c['sources']['arxiv']['query_batch_size'] = 1
        initial = FakeHTTP(lambda u, p: feed(0))
        arxiv(initial, c, SINCE)
        old, done, pending, next_query = [p['search_query'] for _, p in initial.calls]
        attempted = '2026-10-01T00:00:00+00:00'
        checked = '2026-10-01T00:00:02+00:00'
        retry = '2026-10-01T05:59:59+00:00'
        cursor = {
            'checked': {old: '2026-09-30T23:59:59+00:00', done: checked, pending: checked,
                        next_query: checked, 'removed query': SINCE},
            'pending': {pending: dict(started=checked, oldest=attempted, cutoff=SINCE, offset=100)},
            'next_query': next_query,
        }
        h = FakeHTTP(lambda u, p: feed(0))
        with patch('radar.collect.now_iso', return_value=retry):
            result = arxiv(h, c, SINCE, cursor=cursor, resume_after=attempted)
        queries = [p['search_query'] for _, p in h.calls]
        self.assertEqual(queries[0], next_query)
        self.assertCountEqual(queries, [next_query, old, pending])
        self.assertTrue(result.complete)
        self.assertFalse(result.cursor['pending'])
        self.assertEqual(result.cursor['checked'], {done: checked, old: retry, pending: retry, next_query: retry})
        self.assertEqual(result.watermark, checked)

    def test_expired_or_future_attempt_does_not_skip_any_batch(self):
        c = config(['one', 'two', 'three'])
        c['sources']['arxiv']['query_batch_size'] = 1
        now = '2026-10-01T06:00:01+00:00'
        for attempted in ('2026-10-01T00:00:00+00:00', '2026-10-01T06:00:02+00:00'):
            with self.subTest(attempted=attempted):
                with patch('radar.collect.now_iso', return_value=attempted):
                    prior = arxiv(FakeHTTP(lambda u, p: feed(0)), c, SINCE)
                h = FakeHTTP(lambda u, p: feed(0))
                with patch('radar.collect.now_iso', return_value=now):
                    result = arxiv(h, c, SINCE, cursor=prior.cursor, resume_after=attempted)
                self.assertEqual(len(h.calls), 3)
                self.assertTrue(result.complete)
                self.assertEqual(result.watermark, now)

    def test_retry_still_reports_429_and_preserves_interrupted_query(self):
        c = config(['done', 'failed', 'remaining'])
        c['sources']['arxiv']['query_batch_size'] = 1
        attempted = '2026-10-01T00:00:00+00:00'

        def limited(url, params):
            if 'all:"failed"' in params['search_query']:
                error = http_error(429)
                error.response.headers['Retry-After'] = '600'
                raise error
            return feed(0)

        with patch('radar.collect.now_iso', return_value=attempted), \
             patch('radar.collect.time.time', return_value=1000):
            prior = arxiv(FakeHTTP(limited), c, SINCE)
        blocked = prior.cursor['next_query']
        h = FakeHTTP(limited)
        with patch('radar.collect.now_iso', return_value='2026-10-01T00:09:59+00:00'), \
             patch('radar.collect.time.time', return_value=1599):
            early = arxiv(h, c, SINCE, cursor=prior.cursor, resume_after=attempted)
        self.assertEqual(h.calls, [])
        self.assertFalse(early.complete)
        self.assertTrue(early.failed)
        self.assertEqual(early.cursor, prior.cursor)
        with patch('radar.collect.now_iso', return_value='2026-10-01T00:15:00+00:00'), \
             patch('radar.collect.time.time', return_value=1900):
            result = arxiv(h, c, SINCE, cursor=prior.cursor, resume_after=attempted)
        self.assertEqual([p['search_query'] for _, p in h.calls], [blocked])
        self.assertTrue(result.failed)
        self.assertFalse(result.complete)
        self.assertIn('429', result.note)
        self.assertEqual(result.cursor['next_query'], blocked)
        self.assertEqual(result.cursor['checked'], prior.cursor['checked'])


class OpenReviewHotfixTests(unittest.TestCase):
    def test_theory_topics_keep_openreview_fallback_rotation_unchanged(self):
        # The final old keyword should still wrap to the first without losing page offsets.
        c = config(['first keyword', 'last keyword'])
        c['sources']['openreview'].update(search_max_requests=2, search_page_size=1)
        c['topics'].extend(t for t in CFG['topics'] if t['id'] in {'information_theory', 'game_theory'})
        h = FakeHTTP(lambda u, p: {'notes': [note()]})
        h._paper_radar_openreview_notes_denied = 'HTTP 403'
        cursor = {'next_term': 'last keyword', 'offsets': {'first keyword': 2}}
        openreview(h, c, VENUE, cursor=cursor)
        self.assertEqual([(p['term'], p['offset']) for _, p in h.calls],
                         [('last keyword', 0), ('first keyword', 2)])

    def test_direct_list_success_is_unchanged(self):
        h = FakeHTTP(lambda u, p: {'notes': [note()]})
        r = openreview(h, config(), VENUE)
        self.assertTrue(r.complete)
        self.assertFalse(r.failed)
        self.assertEqual(len(h.calls), 1)
        self.assertEqual(len(r.records), 1)

    def test_search_never_accepts_unaccepted_other_venue_or_private(self):
        def callback(url, params):
            if not url.endswith('/search'):
                raise http_error(403, 'ChallengeRequiredError')
            return {'notes': [note(), note('pending', VENUE + '/Submission'),
                              note('other', 'NeurIPS.cc/2026/Conference'),
                              note('review', replyto='public'),
                              note('private', readers=['~Private_User1'])]}
        h = FakeHTTP(callback)
        r = openreview(h, config(), VENUE)
        self.assertEqual(len(r.records), 1)
        self.assertTrue(r.records[0]['url'].endswith('id=public'))
        self.assertFalse(r.complete)
        self.assertFalse(r.failed)
        self.assertIn('不是完整会集', r.note)
        self.assertEqual(h.calls[-1][1]['group'], VENUE)

    def test_search_failure_keeps_hard_alarm(self):
        def callback(url, params):
            raise http_error(403)
        h = FakeHTTP(callback)
        r = openreview(h, config(), VENUE)
        self.assertTrue(r.failed)
        self.assertFalse(r.complete)
        self.assertEqual(len(h.calls), 2)
        again = openreview(h, config(), 'ICML.cc/2026/Conference')
        self.assertEqual(len(h.calls), 2)
        self.assertTrue(again.failed)

    def test_search_results_deduplicated(self):
        def callback(url, params):
            if not url.endswith('/search'):
                raise http_error(403)
            return {'notes': [note()]}
        r = openreview(FakeHTTP(callback), config(['llm agent', 'uncertainty']), VENUE)
        self.assertEqual(len(r.records), 1)

    def test_search_budget_is_bounded_and_visible(self):
        c = config(['llm agent', 'uncertainty'])
        c['sources']['openreview']['search_max_requests'] = 1
        def callback(url, params):
            if not url.endswith('/search'):
                raise http_error(403)
            return {'notes': [note()]}
        h = FakeHTTP(callback)
        r = openreview(h, c, VENUE)
        self.assertEqual(len(h.calls), 2)
        self.assertFalse(r.complete)
        self.assertIn('1/2', r.note)
        self.assertIn('预算', r.note)

    def test_full_pages_rotate_and_resume_across_archive_checkpoints(self):
        c = config(['alpha', 'beta', 'gamma'])
        c['sources']['openreview'].update(search_max_requests=2, search_page_size=1,
                                          year_offsets=[0], venue_templates=[VENUE])
        def callback(url, params):
            if not url.endswith('/search'):
                raise http_error(403)
            return {'notes': [note()]}
        h = FakeHTTP(callback)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / 'data').mkdir()
            (root / 'config.yaml').write_text(yaml.safe_dump(c))
            (root / 'overrides.yaml').write_text('[]')
            (root / 'data/store.json').write_text('{"papers": []}')
            (root / 'data/state.json').write_text(json.dumps({
                'sources': {VENUE: {'last_success_at': SINCE}}}))
            with patch.object(run, 'ROOT', root), patch('radar.collect.HTTP', return_value=h), \
                 patch.object(run, 'build_site'), patch('sys.argv', ['run.py', '--source', VENUE]):
                for _ in range(3):
                    self.assertEqual(run.main(), 0)
            _, state = Archive(root / 'data').read()
        pages = [(p['term'], p['offset']) for url, p in h.calls if url.endswith('/search')]
        self.assertEqual(pages, [(term, offset) for offset in range(2)
                                 for term in ['alpha', 'beta', 'gamma']])
        self.assertEqual(state['sources'][VENUE]['status'], 'partial')
        self.assertEqual(state['sources'][VENUE]['last_success_at'], SINCE)
        self.assertEqual(state['cursors'][VENUE]['offsets'], {'alpha': 2, 'beta': 2, 'gamma': 2})

    def test_slow_page_stops_before_next_request_without_hiding_records(self):
        c = config(['alpha', 'beta'])
        c['sources']['openreview']['search_budget_seconds'] = 10
        h = FakeHTTP(lambda u, p: {'notes': [note()]})
        h._paper_radar_openreview_notes_denied = 'HTTP 403'
        with patch('radar.collect.time.monotonic', side_effect=[100, 100, 111]):
            r = openreview(h, c, VENUE)
        self.assertEqual(len(h.calls), 1)
        self.assertEqual(len(r.records), 1)
        self.assertFalse(r.failed)
        self.assertFalse(r.complete)
        self.assertEqual(r.cursor['next_term'], 'beta')

    def test_failed_page_keeps_its_offset_and_allows_other_queries_next_run(self):
        c = config(['alpha', 'beta'])
        c['sources']['openreview'].update(search_max_requests=2, search_page_size=1)
        def callback(url, params):
            if params['term'] == 'alpha':
                raise http_error(503)
            return {'notes': []}
        h = FakeHTTP(callback)
        h._paper_radar_openreview_notes_denied = 'HTTP 403'
        cursor = {'next_term': 'alpha', 'offsets': {'alpha': 1}}
        r = openreview(h, c, VENUE, cursor=cursor)
        self.assertTrue(r.failed)
        self.assertEqual(r.cursor, {'next_term': 'beta', 'offsets': {'alpha': 1}})
        openreview(h, c, VENUE, cursor=r.cursor)
        self.assertEqual([(p['term'], p['offset']) for _, p in h.calls],
                         [('alpha', 1), ('beta', 0), ('alpha', 1)])

    def test_retry_after_beyond_budget_keeps_rate_limit_alarm(self):
        c = config()
        h = HTTP(c)
        h._paper_radar_openreview_notes_denied = 'HTTP 403'
        limited = http_error(429).response
        limited.headers['Retry-After'] = '120'
        with patch.object(h.session, 'get', return_value=limited) as get, \
             patch('radar.collect.time.sleep') as sleep:
            r = openreview(h, c, VENUE)
            self.assertTrue(r.failed)
            self.assertIn('HTTP 429', r.note)
            self.assertTrue(openreview(h, c, 'ICML.cc/2026/Conference').failed)
            self.assertEqual(get.call_count, 1)
            self.assertFalse(any(call.args[0] > 1 for call in sleep.call_args_list))

    def test_mid_search_failure_keeps_previous_records(self):
        def callback(url, params):
            if not url.endswith('/search'):
                raise http_error(403)
            if params['term'] == 'uncertainty':
                raise http_error(503)
            return {'notes': [note()]}
        r = openreview(FakeHTTP(callback), config(['llm agent', 'uncertainty']), VENUE)
        self.assertEqual(len(r.records), 1)
        self.assertTrue(r.failed)

    def test_search_deny_is_not_hidden_as_empty_success(self):
        def callback(url, params):
            if not url.endswith('/search'):
                raise http_error(403)
            return {'error': 'not authorized'}
        r = openreview(FakeHTTP(callback), config(), VENUE)
        self.assertTrue(r.failed)

    def test_full_list_second_page_failure_keeps_previous_records(self):
        c = config()
        c['sources']['openreview']['page_size'] = 1
        def callback(url, params):
            if params['offset']:
                raise http_error(503)
            return {'notes': [note()]}
        r = openreview(FakeHTTP(callback), c, VENUE)
        self.assertEqual(len(r.records), 1)
        self.assertTrue(r.failed)

    def test_fallback_can_be_disabled_without_silencing_error(self):
        c = config()
        c['sources']['openreview']['search_fallback'] = False
        def callback(url, params):
            raise http_error(403)
        h = FakeHTTP(callback)
        r = openreview(h, c, VENUE)
        self.assertTrue(r.failed)
        self.assertEqual(len(h.calls), 1)


class PersistenceHotfixTests(unittest.TestCase):
    def execute(self, result):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / 'data').mkdir()
            (root / 'config.yaml').write_text(yaml.safe_dump(CFG), encoding='utf-8')
            (root / 'overrides.yaml').write_text('[]', encoding='utf-8')
            (root / 'data/store.json').write_text(json.dumps({'papers': []}))
            (root / 'data/state.json').write_text(json.dumps({'sources': {
                'arXiv': {'last_success_at': '2026-09-10T00:00:00+00:00'}}}))
            with patch.object(run, 'ROOT', root), \
                 patch.object(run, 'build_jobs', return_value=[('arXiv', lambda: result)]), \
                 patch.object(run, 'build_site', return_value=root / 'index.html'), \
                 patch('sys.argv', ['run.py']):
                code = run.main()
            payload, state = Archive(root / 'data').read()
            return code, state, payload

    def test_partial_failure_is_saved_but_exit_is_one(self):
        rec = make_record(source='arXiv', family='arXiv',
                          title='Reliable LLM agents', abstract='llm agents',
                          authors=['Fixture Author'], url='https://arxiv.org/abs/2610.00001',
                          arxiv_id='2610.00001', status='preprint', document_type='research_article')
        code, state, store = self.execute(Result(records=[rec], complete=False,
                                                note='test failure', failed=True))
        self.assertEqual(code, 1)
        self.assertEqual(state['last_run']['failed_sources'], 1)
        self.assertEqual(state['sources']['arXiv']['status'], 'partial')
        self.assertEqual(state['sources']['arXiv']['last_success_at'], '2026-09-10T00:00:00+00:00')
        self.assertEqual(len(store['papers']), 1)

    def test_all_failure_is_error(self):
        code, state, _ = self.execute(Result(complete=False, failed=True))
        self.assertEqual(code, 1)
        self.assertEqual(state['sources']['arXiv']['status'], 'error')

    def test_budget_limit_without_request_failure_is_partial_not_error(self):
        code, state, _ = self.execute(Result(complete=False, note='budget limited'))
        self.assertEqual(code, 0)
        self.assertEqual(state['sources']['arXiv']['status'], 'partial')
        self.assertEqual(state['sources']['arXiv']['last_success_at'], '2026-09-10T00:00:00+00:00')


class ArxivDeferredRecoveryTests(unittest.TestCase):
    def test_one_recovery_within_remaining_budget_and_only_after_cooldown(self):
        for now, success, n_calls, failed in [(100, True, 2, 0), (100, False, 2, 1), (99, True, 1, 1)]:
            with self.subTest(now=now, success=success):
                interrupted = Result(complete=False, failed=True, retry_at=100, remaining=7, note='timeout')
                later = Result(complete=success, failed=not success, retry_at=100, remaining=3, watermark=SINCE)
                job = Mock(side_effect=[interrupted, later])
                state = {}
                jobs = [('arXiv', job), ('other', lambda: Result())]
                with patch.object(run, 'time') as clock, patch.object(run, 'build_jobs', return_value=jobs), \
                     patch.object(run, 'build_site', return_value='test'):
                    clock.monotonic.return_value = 0
                    clock.time.return_value = now
                    code = run.run_live(SimpleNamespace(build_only=False, source=[]), Mock(),
                                        Store({'papers': []}, CFG), state, CFG, [])
                self.assertEqual(code, failed)
                self.assertEqual(job.call_count, n_calls)
                if n_calls == 2:
                    job.assert_called_with(retry_budget=7)
                self.assertEqual(state['last_run']['attempted_sources'], 2)
                self.assertEqual(state['last_run']['failed_sources'], failed)
                self.assertEqual(state['sources']['arXiv']['last_success_at'], '' if failed else SINCE)


if __name__ == '__main__':
    unittest.main()
