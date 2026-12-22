"""Publish a small standalone first page plus content-addressed search data."""
from __future__ import annotations

import hashlib
import json
import re
from html import escape
from pathlib import Path

from .core import READING_TYPES, safe_url


def compact(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def fallback_cards(papers: list[dict]) -> str:
    # Remain readable with JavaScript disabled or while the HTML is in transit.
    cards = []
    for p in papers[:8]:
        title = escape(p["title"])
        link = safe_url(p.get("url"))
        if link:
            title = f'<a href="{escape(link)}" target="_blank" rel="noopener noreferrer">{title}</a>'
        venue = escape(p.get("venue") or " / ".join(p["sources"]))
        day = escape((p.get("published_at") or "")[:10])
        snippet = (p.get("abstract") or "")[:240]
        cards.append(f'<article class="paper"><span class="badge">{venue} · {day}</span>'
                     f'<h3>{title}</h3><div class="abstract">{escape(snippet)}</div></article>')
    return "".join(cards) or '<div class="empty">暂无可展示的论文。</div>'


def write_parts(out: Path, remaining: list[dict]) -> list[dict]:
    directory = out / "parts"
    directory.mkdir(exist_ok=True)
    parts = []
    for i in range(0, len(remaining), 600):
        batch = remaining[i:i + 600]
        content = compact(batch).encode("utf-8")
        name = hashlib.sha256(content).hexdigest()[:20] + ".json"
        (directory / name).write_bytes(content)
        parts.append(dict(name=name, count=len(batch)))
    current = {part["name"] for part in parts}
    for path in directory.glob("*.json"):
        if path.name not in current and re.fullmatch(r"[0-9a-f]{20}\.json", path.name):
            path.unlink()
    return parts


def publish(root: Path, payload: dict) -> Path:
    out = root / "site"
    out.mkdir(exist_ok=True)
    meta = payload["meta"]
    items = payload["papers"]
    papers = [p for p in items if p["document_type"] not in READING_TYPES]
    reports = [p for p in items if p["document_type"] == "company_report"]
    blogs = [p for p in items if p["document_type"] == "expert_blog"]
    published = [p for p in papers if p["status"] in {"accepted", "published"}]
    preprints = [p for p in papers if p["status"] == "preprint"]
    verified = [p for p in papers if p["code_status"] == "verified"]
    counts = dict(all=len(papers), reports=len(reports), blogs=len(blogs),
                  published=len(published), code=len(verified))
    # Stable ties follow the site's record-change order.
    ranked = sorted(papers, key=lambda p: p["score"], reverse=True)
    initial = items
    remaining = []
    if meta["mode"] != "preview" and len(items) > 150:
        # Supply a real first page, every hotspot and each main view before any fetch.
        ids = {p["id"] for p in ranked[:25] + papers[:5] + preprints[:5] + published[:5] + verified[:5]
               + reports[:10] + blogs[:10]}
        for window in payload["trends"]:
            for group in window["groups"]:
                for row in group["rows"]:
                    ids.update(row["ids"][:2])
        initial = [p for p in items if p["id"] in ids]
        # Reading sections fit in the first part. Newest papers follow immediately.
        remaining = [p for p in reports + blogs + papers if p["id"] not in ids]
    bootstrap = dict(payload, papers=initial, counts=counts, parts=write_parts(out, remaining))
    packed = compact(bootstrap).replace("<", "\\u003c").replace(">", "\\u003e")
    packed = packed.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    web = root / "web"
    last = meta["last_run"]
    updated = last.get("checked_at" if meta["mode"] == "preview" else "finished_at", "")
    values = {
        "STYLE": (web / "style.css").read_text(encoding="utf-8"),
        "DATA": "window.PAPER_DATA=" + packed + ";",
        "APP": (web / "app.js").read_text(encoding="utf-8"),
        "CARDS": fallback_cards(ranked),
        "UPDATED": escape(updated[:10] or "暂无记录"),
        "SUBTITLE": escape(meta["subtitle"]),
        "NEW": escape(str(last.get("added", "—"))),
        **{key.upper(): str(value) for key, value in counts.items()},
    }
    # Substitute once only. A title or abstract can itself contain a template marker.
    template = (web / "index.html").read_text(encoding="utf-8")
    html = re.sub(r"/\*__([A-Z]+)__\*/", lambda m: values[m[1]], template)
    (out / "index.html").write_text(html, encoding="utf-8")
    (out / "papers.json").write_text(compact(payload), encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return out / "index.html"
