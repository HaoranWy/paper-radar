from __future__ import annotations
import os
import calendar
import re
import time
import xml.etree.ElementTree as ET
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import quote, quote_plus, urljoin, urlparse
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup
from .core import (arxiv_of, classify, code_links, doi_of, iso, make_record, now_iso, rank, text, norm)

def public_note(value: object, limit: int = 1500) -> str:
    """Remove contact credentials from diagnostics before persisting public metadata."""
    message = str(value)
    contact = os.getenv("CROSSREF_MAILTO", "")
    if contact:
        for variant in {contact, quote(contact, safe=""), quote_plus(contact)}:
            message = message.replace(variant, "[redacted]")
    message = re.sub(r"([?&](?:mailto|api_key|apikey|access_token|token)=)[^&\s)]+",
                     r"\1[redacted]", message, flags=re.IGNORECASE)
    return message[:limit]


@dataclass
class Result:
    records: list[dict] = field(default_factory=list)
    complete: bool = True
    note: str = ""
    available: bool = True
    failed: bool = False  # Preserve partial records while still failing source-health.
    cursor: dict | None = None
    watermark: str = ""  # A recovered scan is only as fresh as its oldest batch.
    retry_at: float = 0
    remaining: int = 0


def retry_after_seconds(value: str) -> float:
    """Retry-After can be either a delay in seconds or an HTTP date."""
    value = value.strip()
    if value.isdigit():
        return float(value)
    try:
        return max(0, parsedate_to_datetime(value).timestamp() - time.time()) if value else 0
    except (TypeError, ValueError, OverflowError):
        return 0


class RobotsUnavailable(RuntimeError):
    """No HTML may be fetched when the site's access rules cannot be confirmed."""


class HTTP:
    """Serial, per-host throttled requests; no CAPTCHA/paywall bypass."""
    search_intervals = {"export.arxiv.org": 10.0, "api2.openreview.net": 4.0}

    def __init__(self, config: dict):
        self.config = config
        self.session = requests.Session()
        self.session.headers["User-Agent"] = config["fetch"]["user_agent"]
        self.last: dict[str, float] = {}
        self.robots: dict[str, RobotFileParser | None] = {}
        self.robots_errors: dict[str, str] = {}

    def get(self, url: str, params: dict | None = None, html_page: bool = False,
            *, retry_deadline: float | None = None) -> requests.Response:
        host = urlparse(url).netloc
        if html_page:
            origin = f"{urlparse(url).scheme}://{host}"
            # The initial request already used the host retry policy. Do not repeat
            # a failed check for other proceedings on this host during this run.
            if origin in self.robots_errors:
                raise RobotsUnavailable(self.robots_errors[origin])
            if origin not in self.robots:
                try:
                    rr = self.get(origin + "/robots.txt")
                    parser = RobotFileParser()
                    parser.parse(rr.text.splitlines())
                    self.robots[origin] = parser
                except requests.RequestException as exc:
                    if exc.response is not None and exc.response.status_code == 404:
                        self.robots[origin] = None
                    else:
                        reason = f"无法确认 robots.txt，跳过 HTML 抓取: {origin} ({source_error(exc)})"
                        self.robots_errors[origin] = reason
                        raise RobotsUnavailable(reason) from exc
            parser = self.robots[origin]
            if parser is not None and not parser.can_fetch(self.session.headers["User-Agent"], url):
                raise RuntimeError(f"robots.txt 不允许此页面: {url}")
        delay = self.search_intervals.get(host, 1.0)
        for attempt in range(self.config["fetch"]["retries"]):
            time.sleep(max(0, delay - (time.monotonic() - self.last.get(host, 0))))
            self.last[host] = time.monotonic()
            try:
                timeout = self.config["fetch"]["timeout_seconds"]
                if host == "export.arxiv.org":
                    timeout = (timeout, self.config.get("sources", {}).get("arxiv", {}).get("read_timeout_seconds", timeout))
                response = self.session.get(url, params=params, timeout=timeout)
                response.raise_for_status()
                if len(response.content) > 100_000_000:
                    raise RuntimeError(f"响应过大，停止处理: {host}")
                return response
            except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as exc:
                if attempt + 1 == self.config["fetch"]["retries"]:
                    raise
                backoff = 2 ** (attempt + 1)
                if isinstance(exc, requests.HTTPError) and exc.response is not None:
                    if exc.response.status_code not in {429, 500, 502, 503, 504}:
                        raise
                    retry = retry_after_seconds(exc.response.headers.get("Retry-After", ""))
                    if exc.response.status_code == 429 and host in self.search_intervals:
                        backoff = max(retry, 30 * 2 ** attempt)
                    else:
                        backoff += retry or min(45, backoff)
                    if backoff > 120:
                        raise
                # Do not retry early or mask the original failure when a wait won't fit.
                if retry_deadline is not None and time.monotonic() + backoff >= retry_deadline:
                    raise
                time.sleep(backoff)
        raise RuntimeError("request failed")

def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()

def values(node: ET.Element, name: str) -> list[str]:
    return ["".join(x.itertext()).strip() for x in node.iter() if local(x.tag) == name.lower()]

def first(node: ET.Element, *names: str) -> str:
    for name in names:
        vv = values(node, name)
        if vv:
            return vv[0]
    return ""

def feed_entries(content: bytes) -> tuple[ET.Element, list[ET.Element]]:
    if b"<!ENTITY" in content or b"<!DOCTYPE" in content:
        raise ValueError("XML DTD/entity is not supported")
    root = ET.fromstring(content)
    entries = [x for x in root.iter() if local(x.tag) in {"item", "entry"}]
    if not entries and local(root.tag) not in {"feed", "rss", "rdf"}:
        raise ValueError("响应不是 RSS/Atom；可能返回了登录或验证码页面")
    return root, entries

def parse_feed(content: bytes, source: str, family: str, is_arxiv: bool = False) -> tuple[list[dict], int]:
    root, entries = feed_entries(content)
    total = int(first(root, "totalresults") or len(entries))
    records = []
    for e in entries:
        title = first(e, "title")
        if title.casefold().strip() == "error":
            raise ValueError(first(e, "summary", "description") or "feed error")
        url, pdf_url = "", ""
        for link in [x for x in e if local(x.tag) == "link"]:
            href = link.attrib.get("href") or (link.text or "").strip()
            rel = link.attrib.get("rel", "alternate")
            if link.attrib.get("title") == "pdf" or link.attrib.get("type") == "application/pdf":
                pdf_url = href
            elif rel == "alternate":
                url = href
        url = url or first(e, "url", "guid", "id")
        abstract = first(e, "summary", "description", "abstract", "encoded")
        authors = []
        for child in e:
            if local(child.tag) == "author":
                authors.append(first(child, "name") or text("".join(child.itertext())))
            elif local(child.tag) == "creator":
                authors.append(text("".join(child.itertext())))
        doi = doi_of(first(e, "doi", "identifier")) or doi_of(url)
        entry_type = first(e, "section", "category", "genre")
        records.append(make_record(source=source, family=family, url=url, title=title, authors=authors,
                    abstract=abstract, published=first(e, "published", "publicationdate", "pubdate", "date"),
                    updated=first(e, "updated", "modified"), status="preprint" if is_arxiv else "published",
                    document_type="research_article" if is_arxiv else classify(entry_type, title, doi),
                    doi=doi, arxiv_id=first(e, "id") if is_arxiv else "", pdf_url=pdf_url,
                    code=code_links(abstract + " " + first(e, "comment"))))
    return records, total

def source_error(exc: Exception) -> str:
    """Keep a short, redacted diagnostic, rather than an entire long query URL."""
    response = getattr(exc, "response", None)
    if response is None:
        return public_note(f"{type(exc).__name__}: {exc}", 400)
    code = response.status_code
    label = ""
    try:
        payload = response.json()
        if isinstance(payload, dict):
            error = payload.get("error", payload)
            if isinstance(error, dict):
                # Name/type only: never print tokens, cookies, or a full response body.
                label = str(error.get("name") or error.get("type") or "")
            label = label or str(payload.get("name") or "")
    except (ValueError, TypeError):
        pass
    host = urlparse(response.url or "").hostname or "upstream"
    return public_note(f"HTTP {code} from {host}" + (f" ({label})" if label else ""), 400)


def source_terms(cfg: dict) -> list[str]:
    return list(dict.fromkeys(str(term).replace('"', '').strip()
                             for topic in cfg["topics"] for term in topic["terms"]
                             if str(term).replace('"', '').strip()))


def arxiv_batches(cfg: dict, batch_size: int) -> list[tuple[str, int, bool]]:
    """Group by category scope so adding theory terms leaves existing query keys intact."""
    groups: dict[tuple[str, ...], list[dict]] = {}
    for topic in cfg["topics"]:
        groups.setdefault(tuple(topic.get("arxiv_extra_categories", [])), []).append(topic)
    base = cfg["sources"]["arxiv"]["categories"]
    batches = []
    for extra, topics in groups.items():
        cats = " OR ".join("cat:" + c for c in dict.fromkeys([*base, *extra]))
        terms = source_terms({"topics": topics})
        for i in range(0, len(terms), batch_size):
            batch = terms[i:i + batch_size]
            query = f'({cats}) AND (' + " OR ".join(f'all:"{t}"' for t in batch) + ")"
            batches.append((query, len(batch), bool(extra)))
    if not base or not batches:
        raise ValueError("arXiv categories and topic terms must not be empty")
    return batches


def arxiv(http: HTTP, cfg: dict, since: str, *, cursor: dict | None = None,
          resume_after: str = "", retry_budget: int | None = None) -> Result:
    """Bounded, serial batches. Keep successful batches if another request fails."""
    source = cfg["sources"]["arxiv"]
    batch_size = max(1, min(8, int(source.get("query_batch_size", 8))))
    page_size = max(1, min(100, int(source.get("page_size", 100))))
    max_pages = max(1, int(cfg["fetch"]["max_pages"]))
    batches = arxiv_batches(cfg, batch_size)
    # One broad query can hit max_pages for weeks. Keep independent progress for
    # exactly matching, fully scanned queries without advancing the source watermark.
    cursor = cursor or {}
    prior_checks = cursor.get("checked", {})
    checked = {q: prior_checks[q] for q, _, _ in batches if q in prior_checks}
    pending = {q: cursor["pending"][q] for q, _, _ in batches if q in cursor.get("pending", {})}
    started = now_iso()
    if cursor.get("retry_at", 0) > time.time():
        return Result(complete=False, failed=True, cursor=cursor,
                      note="arXiv 尚在限流冷却期，未发出新请求。")
    # Only skip batches confirmed in this interrupted scan. Keep previous-day
    # batches, changed queries, interrupted requests and unfinished pages due.
    resumed = 0
    if resume_after:
        try:
            end, begin = datetime.fromisoformat(started), datetime.fromisoformat(resume_after)
            if timedelta(0) <= end - begin <= timedelta(hours=6):
                done = {q for q, stamp in checked.items()
                        if q not in pending and q != cursor.get("next_query")
                        and begin <= datetime.fromisoformat(stamp) <= end}
                if len(done) < len(batches):
                    batches = [b for b in batches if b[0] not in done]
                    resumed = len(done)
        except (ValueError, TypeError):
            pass  # No reliable start date: refresh every batch.
    # Resume an interrupted rotation before polling the same busy queries again.
    resume = cursor.get("next_query")
    if resume:
        first = next((i for i, batch in enumerate(batches) if batch[0] == resume), 0)
        batches = batches[first:] + batches[:first]
    elif checked:
        # New category scopes have no history and can otherwise starve behind a large AI query.
        batches.sort(key=lambda batch: not (batch[2] and batch[0] not in checked))
    budget = max(1, int(source.get("max_requests", max_pages * len(batches))))
    pages = 0
    next_query = None
    if retry_budget is not None:
        budget = min(budget, retry_budget)
    result = Result()
    rows: dict[str, dict] = {}
    warnings = []
    errors = 0
    transient_only = True
    retry_at = server_cooldown = 0.0
    first_failed = None
    requested = 0
    # Avoid issuing every batch against an API that is consistently unavailable.
    consecutive_errors = 0
    for index, (query, size, expanded) in enumerate(batches, 1):
        if pages >= budget:
            result.complete = False
            next_query = next_query or query
            break
        if consecutive_errors >= 2:
            next_query = query
            result.complete = False
            warnings.append(f"连续两个批次请求失败；本次停止其余 {len(batches) - index + 1} 个批次，保留时间水位")
            break
        cutoff = since
        if query in checked:
            overlap = datetime.fromisoformat(checked[query]) - timedelta(days=cfg["fetch"]["overlap_days"])
            cutoff = max(since, overlap.isoformat(timespec="seconds"))
        elif expanded:
            # The shared last-success date predates coverage of this category scope.
            bootstrap = datetime.fromisoformat(started) - timedelta(days=cfg["fetch"]["bootstrap_days"])
            cutoff = bootstrap.isoformat(timespec="seconds")
        print(f"[arXiv] batch {index}/{len(batches)} ({size} terms)", flush=True)
        requested += 1
        reached_end = False
        start = 0
        batch_failed = False
        rate_limited = False
        # A capped scan covers a continuous prefix of lastUpdatedDate results.
        # Re-read the overlap at the head. Only skip the middle if a page near the
        # old tail still overlaps it in time, despite insertions or removals.
        checkpoint = pending.get(query)
        if checkpoint:
            cutoff = min(cutoff, checkpoint["cutoff"])
            overlap_start = datetime.fromisoformat(checkpoint["started"]) - timedelta(days=cfg["fetch"]["overlap_days"])
        jump = None
        oldest = ""
        for _ in range(min(max_pages, budget - pages)):
            try:
                pages += 1
                response = http.get("https://export.arxiv.org/api/query", params={
                    "search_query": query, "start": start, "max_results": page_size,
                    "sortBy": "lastUpdatedDate", "sortOrder": "descending"})
                records, total = parse_feed(response.content, "arXiv", "arXiv", True)
                if jump is not None:
                    first_stamp = (records[0]["updated_at"] or records[0]["published_at"]) if records else ""
                    if first_stamp <= checkpoint["oldest"]:
                        start = jump  # The tail moved. Resume sequentially, never skip a gap.
                        jump = checkpoint = None
                        continue
                    jump = checkpoint = None
                if not records and start < total:
                    raise ValueError("arXiv returned an empty page before totalResults was reached")
                for record in records:
                    stamp = record["updated_at"] or record["published_at"]
                    if stamp >= cutoff:
                        key = record.get("arxiv_id") or record["url"]
                        existing = rows.get(key)
                        if existing is None or stamp > (existing["updated_at"] or existing["published_at"]):
                            rows[key] = record
                start += len(records)
                if not records or start >= total:
                    reached_end = True
                    break
                oldest = min(r["updated_at"] or r["published_at"] for r in records)
                if oldest < cutoff:
                    reached_end = True
                    break
                if checkpoint and oldest < overlap_start.isoformat(timespec="seconds"):
                    probe = checkpoint["offset"] - page_size
                    if start < probe < total:
                        jump, start = start, probe
            except (requests.RequestException, ValueError, RuntimeError, ET.ParseError) as exc:
                errors += 1
                batch_failed = True
                first_failed = first_failed or query
                response = getattr(exc, "response", None)
                status = getattr(response, "status_code", None)
                rate_limited = status == 429
                if isinstance(exc, (requests.Timeout, requests.ConnectionError)) or status in (429, 500, 502, 503, 504):
                    delay = retry_after_seconds(response.headers.get("Retry-After", "")) if response is not None else 0
                    if delay:
                        server_cooldown = max(server_cooldown, time.time() + delay)
                    retry_at = max(retry_at, time.time() + max(300, delay))
                else:
                    transient_only = False
                warnings.append(f"批次 {index}: {source_error(exc)}")
                print(f"[arXiv] {warnings[-1]}", flush=True)
                break
        if batch_failed:
            consecutive_errors += 1
        else:
            consecutive_errors = 0
        if reached_end:
            checked[query] = started
            pending.pop(query, None)
        else:
            result.complete = False
            if oldest and (not checkpoint or oldest < checkpoint["oldest"]):
                pending[query] = dict(started=started, oldest=oldest, cutoff=cutoff,
                                      offset=jump if jump is not None else start)
            if pages >= budget:
                next_query = query
            elif not batch_failed:
                warnings.append(f"批次 {index} 达到分页上限；保留时间水位")
        if rate_limited:
            next_query = query
            warnings.append("arXiv 持续限流，本次停止请求，保留未完成批次的时间水位")
            break
    # Keep completed keys even after a full scan to avoid re-bootstrapping new scopes.
    if pages >= budget and not result.complete and next_query:
        warnings.append(f"已用完 {budget} 页检索预算，下次从未完成的批次继续")
    next_query = next_query or first_failed
    if checked or pending or next_query:
        result.cursor = {"checked": checked, "pending": pending, "next_query": next_query}
        if server_cooldown:
            result.cursor["retry_at"] = server_cooldown
    if errors and transient_only:
        result.retry_at = retry_at
        result.remaining = max(0, budget - pages)
    if resumed:
        warnings.insert(0, f"复用本轮已完整查过的 {resumed} 批，只补查余下批次")
    if result.complete and checked:
        result.watermark = min(checked.values())
    result.records = list(rows.values())
    result.failed = errors > 0
    result.note = (f"分批检索 {requested}/{len(batches)}，每批最多 {batch_size} 个词，每页最多 {page_size} 条。"
                   + " | ".join(warnings))
    return result


def crossref_date(item: dict) -> str:
    for key in ["published-online", "published-print", "published", "issued"]:
        parts = item.get(key, {}).get("date-parts", [[]])[0]
        if parts:
            return "-".join(str(v) if i == 0 else f"{v:02d}" for i, v in enumerate(parts))
    return ""

def parse_crossref(item: dict, journal: dict) -> dict:
    title = " ".join(item.get("title", []))
    doi = item.get("DOI", "")
    abstract = item.get("abstract", "")
    published = crossref_date(item)
    return make_record(source=journal["name"], family=journal["family"], title=title,
                url=item.get("URL") or "https://doi.org/" + doi,
                authors=[(" ".join([a.get("given", ""), a.get("family", "")]).strip() or a.get("name", "")) for a in item.get("author", [])],
                abstract=abstract, published=published, updated=item.get("deposited", {}).get("date-time", ""),
                status="published", document_type=classify(item.get("subtype", ""), title, doi), doi=doi,
                code=code_links(abstract), metadata_provider="Crossref")

def journal(http: HTTP, cfg: dict, spec: dict, since: str) -> Result:
    result = Result()
    warnings = []
    try:
        records, _ = parse_feed(http.get(spec["rss"]).content, spec["name"], spec["family"])
        # Keep missing publication dates, explicitly unknown; do not invent today's date.
        result.records.extend(r for r in records if not r["published_at"] or r["published_at"] >= since)
    except Exception as exc:
        warnings.append("RSS失败，使用Crossref元数据: " + public_note(exc, 180))
    # Always supplement RSS. Rolling feeds alone do not guarantee missed-run recovery.
    try:
        cursor = "*"
        for page in range(cfg["fetch"]["max_pages"]):
            params: dict[str, Any] = {"filter": f"from-update-date:{since[:19]},type:journal-article", "rows": 1000, "cursor": cursor}
            if os.getenv("CROSSREF_MAILTO"):
                params["mailto"] = os.environ["CROSSREF_MAILTO"]
            data = http.get(f'https://api.crossref.org/journals/{spec["issn"]}/works', params=params).json()["message"]
            items = data.get("items", [])
            result.records.extend(parse_crossref(x, spec) for x in items)
            if len(items) < 1000:
                result.note = "; ".join(warnings)
                return result
            cursor = data.get("next-cursor")
            if not cursor:
                raise ValueError("Crossref游标缺失，不能确认增量完整性")
        result.complete = False
        warnings.append("Crossref达到分页上限，时间水位不前移")
    except Exception as exc:
        result.complete = False
        warnings.append("Crossref失败: " + public_note(exc, 180))
        if not result.records:
            raise RuntimeError("; ".join(warnings)) from exc
    result.note = "; ".join(warnings)
    return result

def content_value(content: dict, key: str, default: Any = "") -> Any:
    value = content.get(key, default)
    return value.get("value", default) if isinstance(value, dict) else value

def parse_openreview(note: dict, venue_id: str) -> dict | None:
    c = note.get("content", {})
    # Critically, a public submission is not an acceptance. Exact accepted venueid only.
    if content_value(c, "venueid") != venue_id:
        return None
    nid = note["id"]
    abstract = content_value(c, "abstract")
    urls = " ".join(str(content_value(c, k)) for k in ["code", "code_url", "code_of_ethics", "supplementary_material", "abstract"])
    venue_name = content_value(c, "venue") or venue_id
    return make_record(source="OpenReview", family="会议", url=f"https://openreview.net/forum?id={nid}",
                title=content_value(c, "title"), authors=content_value(c, "authors", []), abstract=abstract,
                # cdate/tcdate are creation times, not the acceptance/publication date.
                published=note.get("pdate", ""), updated=note.get("mdate", ""), status="accepted",
                document_type="research_article", venue=venue_name,
                pdf_url="https://openreview.net" + content_value(c, "pdf") if str(content_value(c, "pdf")).startswith("/") else content_value(c, "pdf"),
                doi=content_value(c, "doi"), code=code_links(urls), venue_id=venue_id,
                submitted_at=iso(note.get("cdate", "")))

def openreview_search(http: HTTP, cfg: dict, venue: str, reason: str,
                      previous: list[dict] | None = None, *, cursor: dict | None = None) -> Result:
    """Round-robin public search. Only an exact venueid confirms acceptance."""
    spec = cfg["sources"]["openreview"]
    size = max(1, min(100, int(spec.get("search_page_size", 100))))
    max_requests = max(1, int(spec.get("search_max_requests", 18)))
    deadline = time.monotonic() + max(1, int(spec.get("search_budget_seconds", 90)))
    max_pages = max(1, int(cfg["fetch"]["max_pages"]))
    excluded = set(spec.get("search_exclude_topics", []))
    terms = source_terms({"topics": [t for t in cfg["topics"] if t["id"] not in excluded]})
    if not terms:
        raise ValueError("OpenReview fallback requires nonempty topic terms")
    rows = {record["url"]: record for record in (previous or [])}
    previous_deny = getattr(http, "_paper_radar_openreview_search_denied", None)
    if previous_deny:
        return Result(records=list(rows.values()), complete=False, failed=True,
                      note="本次运行搜索接口已拒绝访问，不重复请求。" + previous_deny)

    # Resume by keyword. Only reuse offsets that still fall on a valid page.
    cursor = cursor or {}
    pending = deque(terms)
    if cursor.get("next_term") in terms:
        pending.rotate(-terms.index(cursor["next_term"]))
    offsets = {term: offset for term, offset in cursor.get("offsets", {}).items()
               if term in terms and 0 < offset < size * max_pages and offset % size == 0}
    requests_used = finished_terms = 0
    error = ""
    while pending and requests_used < max_requests and time.monotonic() < deadline:
        term = pending[0]
        start = offsets.get(term, 0)
        requests_used += 1
        try:
            payload = http.get("https://api2.openreview.net/notes/search", params={
                "term": term, "content": "all", "group": venue,
                "source": "all", "limit": size, "offset": start}, retry_deadline=deadline).json()
            if not isinstance(payload, dict) or not isinstance(payload.get("notes"), list):
                raise ValueError("OpenReview search response has no notes list")
            notes = payload["notes"]
            for note in notes:
                if not isinstance(note, dict):
                    raise ValueError("OpenReview search returned an invalid note")
                # No replies, reviews, private items, or unaccepted submissions.
                if note.get("replyto"):
                    continue
                if "readers" in note and "everyone" not in note["readers"]:
                    continue
                if record := parse_openreview(note, venue):
                    prior = rows.get(record["url"])
                    if prior is None or record["updated_at"] >= prior["updated_at"]:
                        rows[record["url"]] = record
        except (requests.RequestException, ValueError, RuntimeError, KeyError, TypeError) as exc:
            error = f"搜索请求失败: {source_error(exc)}"
            response = getattr(exc, "response", None)
            if response is not None and response.status_code in {401, 403, 429}:
                http._paper_radar_openreview_search_denied = error
            # Retain this offset but don't let one bad query block the others every day.
            pending.rotate(-1)
            break

        pending.popleft()
        offsets.pop(term, None)
        if len(notes) < size:
            finished_terms += 1
        elif start + size < max_pages * size:
            offsets[term] = start + size
            pending.append(term)

    note = (f"/notes 不可用 ({reason})；使用官方 /notes/search 主题检索。"
            f"本次请求 {requests_used} 页，完成 {finished_terms}/{len(terms)} 个关键词；仅保留 venueid 精确匹配的公开已录用论文。"
            "这是降级检索，不是完整会集，时间水位不前移。")
    if not rows:
        note += " 当前未检索到可确认录用的论文；不能据此断言该会议没有论文。"
    if error:
        note += " " + error
    elif finished_terms < len(terms):
        note += " 达到分页上限或检索预算，部分关键词未完成。"
    next_cursor = {"next_term": pending[0], "offsets": offsets} if pending else None
    return Result(records=list(rows.values()), complete=False, note=note, failed=bool(error), cursor=next_cursor)


def openreview(http: HTTP, cfg: dict, venue: str, *, cursor: dict | None = None) -> Result:
    result = Result()
    spec = cfg["sources"]["openreview"]
    size = max(1, min(1000, int(spec.get("page_size", 1000))))
    denied = getattr(http, "_paper_radar_openreview_notes_denied", None)
    if denied and spec.get("search_fallback", True):
        return openreview_search(http, cfg, venue, denied, cursor=cursor)
    for page in range(max(1, int(cfg["fetch"]["max_pages"]))):
        try:
            payload = http.get("https://api2.openreview.net/notes", params={
                "content.venueid": venue, "limit": size, "offset": page * size}).json()
            if not isinstance(payload, dict) or not isinstance(payload.get("notes"), list):
                raise ValueError("OpenReview response has no notes list")
            notes = payload["notes"]
            result.records.extend(r for n in notes if (r := parse_openreview(n, venue)))
            if len(notes) < size:
                if not result.records:
                    result.note = "未找到公开已录用条目；可能尚未公开或 venue ID 需要核对。"
                return result
        except (requests.RequestException, ValueError, RuntimeError, KeyError, TypeError) as exc:
            response = getattr(exc, "response", None)
            if (response is not None and response.status_code in {401, 403}
                    and spec.get("search_fallback", True)):
                reason = source_error(exc)
                http._paper_radar_openreview_notes_denied = reason
                print(f"[OpenReview] {reason}; trying documented public search", flush=True)
                return openreview_search(http, cfg, venue, reason, result.records, cursor=cursor)
            result.complete = False
            result.failed = True
            result.note = source_error(exc)
            return result
    result.complete = False
    result.note = "OpenReview达到分页上限；不能把当前结果视为完整会集。"
    return result


def xml_text(node: ET.Element | None) -> str:
    return text("".join(node.itertext())) if node is not None else ""

def parse_acl(content: bytes, collection: str, allowed_volumes: list[str]) -> list[dict]:
    if b"<!ENTITY" in content or b"<!DOCTYPE" in content:
        raise ValueError("XML DTD/entity is not supported")
    root = ET.fromstring(content)
    output = []
    for volume in root.findall("volume"):
        vid = volume.attrib.get("id", "")
        if vid not in allowed_volumes:
            continue
        venue = xml_text(volume.find("meta/booktitle")) or f"{collection}.{vid}"
        for paper in volume.findall("paper"):
            paper_id = paper.attrib.get("id", "")
            if not paper_id.isdigit() or int(paper_id) <= 0:
                continue
            authors = [" ".join(filter(None, [xml_text(a.find("first")), xml_text(a.find("last"))])) for a in paper.findall("author")]
            abstract = xml_text(paper.find("abstract"))
            url = f"https://aclanthology.org/{collection}-{vid}.{paper_id}/"
            year = xml_text(volume.find("meta/year")) or collection.split(".")[0]
            # ACL XML dates often have only month/year; do not treat event day as online date.
            month = xml_text(volume.find("meta/month"))
            month_names = {v.casefold(): str(i) for names in [calendar.month_name, calendar.month_abbr] for i, v in enumerate(names) if v}
            month = month_names.get(month.casefold(), month)
            published = year
            if month.isdigit() and 1 <= int(month) <= 12:
                published = f"{year}-{int(month):02d}"
            output.append(make_record(source="ACL Anthology", family="会议", url=url,
                title=xml_text(paper.find("title")), authors=authors, abstract=abstract, published=published,
                status="published", document_type="research_article", venue=venue,
                doi=xml_text(paper.find("doi")), pdf_url=url.rstrip("/") + ".pdf", code=code_links(abstract)))
    return output

def acl(http: HTTP, cfg: dict, collection: str) -> Result:
    root = cfg["sources"]["acl"]["raw_root"].rstrip("/")
    try:
        response = http.get(f"{root}/{collection}.xml")
        return Result(parse_acl(response.content, collection, cfg["sources"]["acl"]["volumes"]))
    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code == 404:
            return Result(available=False, note="官方集合尚未发布，或需要更新集合路径；未改用非官方投稿列表。")
        raise

def parse_article_html(content: str, url: str, source: str, venue: str, fallback_title: str = "") -> dict:
    soup = BeautifulSoup(content, "html.parser")
    def metas(name: str) -> list[str]:
        return [m.get("content", "") for m in soup.find_all("meta", attrs={"name": name})]
    def meta(name: str) -> str:
        return next(iter(metas(name)), "")
    title = meta("citation_title") or text(soup.select_one("#papertitle, h1")) or fallback_title
    abstract_node = soup.select_one("#abstract, .abstract")
    abstract = abstract_node.get_text(" ", strip=True) if abstract_node else ""
    author_names = metas("citation_author")
    if not author_names:
        author_node = soup.select_one("#authors, .authors")
        author_names = [s.strip() for s in author_node.get_text(" ", strip=True).split(",")] if author_node else []
    pdf_url = meta("citation_pdf_url")
    if not pdf_url:
        pdf_link = next((a for a in soup.find_all("a", href=True) if a["href"].lower().endswith(".pdf")), None)
        pdf_url = urljoin(url, pdf_link["href"]) if pdf_link else ""
    explicit_software = [urljoin(url, a["href"]) for a in soup.find_all("a", href=True)
                         if any(s in a.get_text(" ", strip=True).lower() for s in ["software", "code", "github"])
                         and any(h in a["href"] for h in ["github.com", "gitlab.com", "codeberg.org"])]
    return make_record(source=source, family="会议", url=url, title=title, authors=author_names,
        abstract=abstract, published=meta("citation_publication_date") or meta("citation_date"),
        status="published", document_type="research_article", venue=meta("citation_conference_title") or venue,
        doi=meta("citation_doi"), pdf_url=pdf_url, code=code_links(abstract) + explicit_software)

def parse_pmlr_index(content: str, base: str) -> list[tuple[str, str, str]]:
    soup = BeautifulSoup(content, "html.parser")
    entries = []
    for paper in soup.select(".paper"):
        title_node = paper.select_one(".title")
        title = title_node.get_text(" ", strip=True) if title_node else ""
        link = next((a for a in paper.find_all("a", href=True) if re.search(r"/v\d+/[^/]+\.html$", urljoin(base, a["href"]))), None)
        if title and link:
            entries.append((title, urljoin(base, link["href"]), ""))
    return list(dict.fromkeys(entries))

def parse_cvf_index(content: str, base: str) -> list[tuple[str, str, str]]:
    soup = BeautifulSoup(content, "html.parser")
    entries = []
    for a in soup.select("dt.ptitle a[href]"):
        title = a.get_text(" ", strip=True)
        url = urljoin(base, a["href"])
        if "/html/" not in url:
            continue
        author_dd = a.find_parent("dt").find_next_sibling("dd")
        authors = author_dd.get_text(" ", strip=True) if author_dd else ""
        entries.append((title, url, authors))
    return list(dict.fromkeys(entries))

def detail_collection(http: HTTP, cfg: dict, entries: list[tuple[str, str, str]], source: str,
                      venue: str, state: dict) -> Result:
    result = Result()
    title_filter = cfg["fetch"].get("title_prefilter", True)
    selected = [e for e in entries if not title_filter or rank(e[0], "", cfg)[0] >= cfg["site"]["minimum_score"]]
    cache = state.setdefault("detail_cache", {})
    # Cache successes per detail page. Daily runs continue the pending queue, not restart it.
    now = now_iso()
    cutoff = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    pending = [e for e in selected if e[1] not in cache or cache[e[1]].get("checked", "") < cutoff]
    selected_urls = {e[1] for e in selected}
    result.records.extend(v["record"] for u, v in cache.items() if u in selected_urls)
    pending.sort(key=lambda e: (e[1] in cache, -rank(e[0], "", cfg)[0], e[1]))
    limit = cfg["fetch"]["max_details_per_collection"]
    errors = []
    for title, url, _ in pending[:limit]:
        try:
            content = http.get(url, html_page=True).text
            record = parse_article_html(content, url, source, venue, title)
            if not record["title"]:
                raise ValueError("详情页面标题缺失，可能页面结构已变")
            cache[url] = {"record": record, "checked": now}
            result.records.append(record)
        except Exception as exc:
            errors.append(str(exc)[:100])
    left = max(0, len(pending) - limit) + len(errors)
    result.complete = left == 0
    result.note = f"会集 {len(entries)} 篇；{'标题初筛' if title_filter else '全摘要扫描'} {len(selected)} 篇；待抓详情 {left} 篇。"
    if title_filter:
        result.note += " 仅标题初筛不保证语义召回完整。"
    if errors:
        result.note += " " + " | ".join(errors[:2])
    return result

def pmlr(http: HTTP, cfg: dict, state: dict) -> Result:
    base = "https://proceedings.mlr.press/"
    soup = BeautifulSoup(http.get(base, html_page=True).text, "html.parser")
    year = datetime.now(timezone.utc).year
    years = {str(year + x) for x in cfg["sources"]["pmlr"]["year_offsets"]}
    confs = cfg["sources"]["pmlr"]["conferences"]
    volumes: dict[str, str] = {}
    for a in soup.find_all("a", href=True):
        href = urljoin(base, a["href"])
        if not re.fullmatch(r"https://proceedings\.mlr\.press/v\d+/?", href):
            continue
        parent = a.find_parent("li") or a.parent
        label = parent.get_text(" ", strip=True)
        if any(re.search(r"\b" + re.escape(c) + r"\b", label) for c in confs) and any(y in label for y in years):
            volumes[href] = label
    if not volumes:
        return Result(available=False, note="未发现所选年份/会议的官方PMLR卷；需核对索引或等待出版。")
    combined = Result()
    notes = []
    for url, venue in volumes.items():
        try:
            entries = parse_pmlr_index(http.get(url, html_page=True).text, url)
            if not entries:
                raise ValueError("PMLR卷页未解析到论文，需检查解析器")
            result = detail_collection(http, cfg, entries, "PMLR", venue, state)
            combined.records += result.records
            combined.complete &= result.complete
            notes.append(venue + ": " + result.note)
        except Exception as exc:
            combined.complete = False
            notes.append(venue + ": " + str(exc)[:160])
    combined.note = " | ".join(notes)
    return combined

def _cvf_backup(http: HTTP, cfg: dict, collection: str, state: dict, reason: str) -> Result:
    """Keep the last complete index date separate from a partial metadata refresh."""
    match = re.fullmatch(r"(CVPR|ICCV)(\d{4})", collection)
    if not match:
        raise ValueError("Unknown CVF collection")
    conf, year = match.groups()
    prefix = f"https://openaccess.thecvf.com/content/{collection}/html/"
    cached = {norm(v["record"]["title"]) for url, v in state.get("detail_cache", {}).items()
              if url.startswith(prefix) and v.get("record", {}).get("source") == "CVF"
              and v["record"].get("url") == url and v["record"].get("title")}
    previous = state.get("sources", {}).get(collection, {})
    last = previous.get("last_success_at", "")
    now = datetime.now(timezone.utc)
    month = cfg["sources"]["cvf"].get("expected_month", {}).get(conf)
    # A new calendar year adds conferences long before proceedings are due.
    # Keep probing, even in January. An edition that has already
    # appeared must never revert to "awaiting publication" during an outage.
    awaiting = (int(year) == now.year and isinstance(month, int) and now.month < month <= 12
                and not (cached or last or previous.get("fetched"))
                and previous.get("status") not in {"ok", "partial"}
                and collection not in state.get("cvf_first_seen", {}))
    try:
        age = now - datetime.fromisoformat(last)
        recent = bool(cached) and timedelta(0) <= age <= timedelta(days=30)
    except (ValueError, TypeError):
        recent = False
    # No ingestion of cached data, no changes to the original success timestamp.
    notes = [reason]
    if recent:
        notes.append(f"保留 {last[:10]} 完成初筛的会集，详情缓存 {len(cached)} 篇，不计为本次读取。")
    else:
        notes.append("缺少近 30 天内完整初筛的会集缓存。")

    name = {"CVPR": "Conference on Computer Vision and Pattern Recognition",
            "ICCV": "International Conference on Computer Vision"}[conf]
    venue = f"{year} IEEE/CVF {name} ({conf})"
    filters = f"type:proceedings-article,container-title:{venue}"
    if recent:
        filters += f",from-update-date:{last[:10]}"
    # Validate the exact main proceedings, year and IEEE DOI independently of
    # the API filter. Never label workshop papers or title-only guesses as CVF.
    doi_pattern = re.compile(rf"10\.1109/{conf}\d+\.{year}\.\d+", re.I)
    cursor, records, verified = "*", {}, 0
    try:
        for _ in range(6):
            params = dict(filter=filters, rows=1000, cursor=cursor,
                          select="DOI,title,author,container-title,type,published,abstract")
            if os.getenv("CROSSREF_MAILTO"):
                params["mailto"] = os.environ["CROSSREF_MAILTO"]
            reply = http.get("https://api.crossref.org/works", params=params).json()
            if not isinstance(reply, dict) or reply.get("status", "ok") != "ok":
                raise ValueError("Crossref 返回异常状态")
            items = reply["message"]
            if not isinstance(items, dict) or not isinstance(items.get("items"), list):
                raise ValueError("Crossref 返回的论文列表格式异常")
            # Only a successful, explicitly empty *full* query qualifies. An
            # empty page after filtering, a malformed reply or a timeout does not.
            if (awaiting and cursor == "*" and not items["items"]
                    and type(items.get("total-results")) is int
                    and items["total-results"] == 0):
                return Result(complete=False, available=False, note=(
                    f"{collection} 待公开核对。Crossref 主会检索返回 0 条，未发现该届历史记录。"
                    f"每天复查，提前检出即收录。自 {year} 年 {month} 月起，仍无可核验记录将告警。{reason}"))
            for item in items["items"]:
                doi = item.get("DOI") or ""
                if (item.get("type") != "proceedings-article" or not doi_pattern.fullmatch(doi)
                        or venue.casefold() not in [v.casefold() for v in item.get("container-title", [])]
                        or crossref_date(item)[:4] != year):
                    continue
                title = text(" ".join(item.get("title", [])))
                if not title:
                    continue
                verified += 1
                if norm(title) in cached:
                    continue
                if cfg["fetch"].get("title_prefilter", True) and rank(title, "", cfg)[0] < cfg["site"]["minimum_score"]:
                    continue
                record = parse_crossref(item, {"name": "Crossref · " + collection, "family": "会议"})
                record["venue"] = venue
                records[record["doi"]] = record
            if len(items["items"]) < 1000:
                break
            cursor = items["next-cursor"]
            if not cursor:
                raise ValueError("Crossref 游标为空")
        else:
            notes.append("Crossref 已达分页上限。")
        notes.append(f"Crossref 核对到 {verified} 条主会元数据，未核验 CVF 全集。")
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        notes.append("Crossref 补查未完成，" + source_error(exc))
    if verified:
        # Remember publication even if every paper was below the site's score threshold.
        state.setdefault("cvf_first_seen", {}).setdefault(collection, now_iso())
    # An empty/invalid response cannot substitute for a missing or stale cache.
    return Result(records=list(records.values()), complete=False, failed=not (recent or verified),
                  note=" ".join(notes))


def cvf(http: HTTP, cfg: dict, collection: str, state: dict) -> Result:
    url = f"https://openaccess.thecvf.com/{collection}?day=all"
    try:
        page = http.get(url, html_page=True)
    except (RobotsUnavailable, requests.RequestException) as exc:
        return _cvf_backup(http, cfg, collection, state, source_error(exc))
    entries = parse_cvf_index(page.text, url)
    if not entries:
        return _cvf_backup(http, cfg, collection, state, "未解析到 CVF 主会索引，需核对发布进度或页面结构。")
    state.setdefault("cvf_first_seen", {}).setdefault(collection, now_iso())
    return detail_collection(http, cfg, entries, "CVF", collection, state)
