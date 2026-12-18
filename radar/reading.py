"""First-party research reports and personal essays. Only keep public metadata."""
from __future__ import annotations

import re
import time
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

from bs4 import BeautifulSoup

from .collect import HTTP, Result, feed_entries, first, local
from .core import iso, make_record, text

SECTIONS = {"company_report": "公司报告", "expert_blog": "专家博客"}


def article_url(spec: dict, href: str) -> str:
    """Constrain links to the publisher or explicitly listed research hosts."""
    if not href or href.startswith("#"):
        return ""
    try:
        u = urlsplit(urljoin(spec["url"], href.strip()))
        hosts = {urlsplit(spec["url"]).hostname, *spec.get("extra_hosts", [])}
        if u.scheme not in {"http", "https"} or u.netloc.lower() not in hosts:
            return ""
    except ValueError:
        return ""
    path = re.sub(r"/+", "/", u.path)
    if path in {"", "/"} or not path.startswith(spec.get("path_prefix", "/")):
        return ""
    query = [(k, v) for k, v in parse_qsl(u.query, keep_blank_values=True)
             if not k.lower().startswith("utm_") and k.lower() not in {"fbclid", "gclid"}]
    return urlunsplit(("https", u.netloc.lower(), path, urlencode(query), ""))


def rss_rows(content: bytes, spec: dict):
    _, entries = feed_entries(content)
    for entry in entries:
        title = first(entry, "title")
        categories = {n.get("term") or (n.text or "").strip() for n in entry if local(n.tag) == "category"}
        # A mixed news feed must positively identify research, e.g. via an
        # editorial category or an explicit "System Card" title.
        if spec.get("categories") or spec.get("title_pattern"):
            if not categories.intersection(spec.get("categories", [])) and not (
                spec.get("title_pattern") and re.search(spec["title_pattern"], title, re.I)
            ):
                continue
        link = next((n.get("href") or n.text for n in entry if local(n.tag) == "link"
                     and n.get("rel", "alternate") == "alternate"), None)
        authors = [first(n, "name") or n.text for n in entry if local(n.tag) in {"author", "creator"}]
        # Some feeds carry the complete article or a media attachment. Prefer the short summary.
        summary = first(entry, "summary", "description") or first(entry, "content", "encoded")
        yield dict(title=title, url=link or first(entry, "guid", "id"),
                   authors=[a.strip() for a in authors if a and a.strip()],
                   abstract="" if summary.strip() in categories else summary,
                   published=first(entry, "published", "pubdate", "date"), updated=first(entry, "updated"))


def index_rows(content: bytes, layout: str):
    soup = BeautifulSoup(content, "html.parser", from_encoding="utf-8")
    if layout == "anthropic":
        for row in soup.select("article"):
            a = row.select_one('h3 a[href^="/research/"], h3 a[href^="/institute/"]')
            if a:
                summary, date = row.select_one("h3 + p"), row.find("time")
                yield dict(title=a.get_text(" ", strip=True), url=a["href"],
                           published=date.get_text(strip=True) if date else "",
                           abstract=summary.get_text(" ", strip=True) if summary else "")
    elif layout == "deepmind_cards":
        for row in soup.select("main tr"):
            name, date, a = row.find("th"), row.find("td"), row.select_one("a[href]")
            if name and date and a:
                yield dict(title=name.get_text(" ", strip=True) + " · Model Card", url=a["href"],
                           updated=date.get_text(strip=True).removeprefix("Updated "))
    elif layout == "deepseek":
        for a in soup.select('a.ds-research-item[href^="https://arxiv.org/abs/"]'):
            name, date = a.select_one(".ds-research-title"), a.select_one(".ds-research-date")
            if name:
                parts = re.findall(r"\d+", date.get_text()) if date else []
                yield dict(title=name.get_text(" ", strip=True), url=a["href"],
                           published="-".join(n.zfill(2) for n in parts) if len(parts) == 3 else "")
    elif layout == "kimi":
        for a in soup.select('.menu-card a[aria-label][href*="/blog/"]'):
            date = re.search(r"\d{4}-\d{2}-\d{2}", a.parent.get_text(" ", strip=True))
            yield dict(title=a["aria-label"], url=a["href"], published=date.group() if date else "")
    else:
        raise ValueError(f"Unknown research index layout: {layout}")


def collect(http: HTTP, kind: str, spec: dict) -> Result:
    family = SECTIONS[kind]
    layout = spec.get("layout")
    response = http.get(spec["url"], html_page=bool(layout), retry_deadline=time.monotonic() + 30)
    items = index_rows(response.content, layout) if layout else rss_rows(response.content, spec)
    rows = {}
    for item in items:
        if spec.get("exclude_title") and re.search(spec["exclude_title"], item["title"], re.I):
            continue
        url = article_url(spec, item["url"])
        if not url or not item["title"].strip():
            continue
        item["url"] = url
        item["published"] = iso(item.get("published", ""))
        item["updated"] = iso(item.get("updated", ""))
        rows.setdefault(url, item)
    if not rows:
        raise ValueError(f"{spec['name']} 未解析到有效条目，请核对来源及筛选条件")
    newest = sorted(rows.values(), key=lambda r: r["published"] or r["updated"], reverse=True)
    records = []
    for item in newest[:spec.get("limit", 24)]:
        # Don't archive article bodies or treat repository links in prose as official code.
        snippet = text(item.pop("abstract", "")[:8192])
        if len(snippet) > 320:
            snippet = snippet[:320].rsplit(" ", 1)[0].rstrip() + "…"
        if kind == "expert_blog" and not item.get("authors"):
            item["authors"] = [spec["name"]]
        records.append(make_record(source=spec.get("publisher", spec["name"]), family=family,
                                   status="posted", document_type=kind, abstract=snippet,
                                   abstract_note="来源简介或正文节选", **item))
    return Result(records=records, note=f"按来源日期选取近期 {len(records)} 条，保留历史归档。")
