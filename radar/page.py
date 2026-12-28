"""Publish a small standalone first page plus content-addressed search data."""
from __future__ import annotations

import hashlib
import json
import re
from html import escape
from pathlib import Path

from .core import READING_TYPES, norm, safe_url
from .learning import build_learning
from .mathematics import build_mathematics, load_units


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


def index_concepts(items: list[dict], theory: list[dict]) -> None:
    """Use the same whole-phrase index for the glossary and its reading list."""
    aliases = {entry["id"]: tuple(f" {norm(term)} " for term in entry["terms"]) for entry in theory}
    for p in items:
        text = f" {norm(p['title'])}  {norm(p.get('abstract') or '')} "
        p["concepts"] = [key for key, terms in aliases.items() if any(t in text for t in terms)]


def publish(root: Path, payload: dict, archive: dict | None = None, *, math_history=()) -> Path:
    out = root / "site"
    out.mkdir(exist_ok=True)
    meta = payload["meta"]
    items = payload["papers"]
    web = root / "web"
    theory = json.loads((web / "theory.json").read_text(encoding="utf-8"))
    guides = json.loads((web / "guides.json").read_text(encoding="utf-8"))
    guide_ids = {article["id"] for group in guides for article in group["pair"]}
    # Keep editorial examples readable if they age out of the public search quota.
    # Never feed these extra records into aggregate statistics or search results.
    references = []
    if archive and meta["mode"] != "preview":
        for key in sorted(guide_ids.difference(p["id"] for p in items)):
            if key in archive:
                references.append({k: v for k, v in archive[key].items() if k not in {"records", "aliases"}})
    index_concepts(items + references, theory)
    learning = payload["learning"] = build_learning(items, theory, guides, meta)
    expansions = json.loads((web / "math-expansions.json").read_text(encoding="utf-8"))
    math_data = payload["mathematics"] = build_mathematics(
        items, load_units(web), learning, expansions=expansions, history=math_history)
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
        ids.update(guide_ids)
        ids.update(u["example_id"] for u in math_data["units"] if "example_id" in u and not u.get("kind"))
        # Keep the latest reading highlights accessible if a JSON part is slow.
        newest = next((row for row in learning["calendar"] if row["picks"]), None)
        if newest:
            ids.update(newest["picks"])
        active = sorted(learning["activity"].values(), key=lambda a: -a["added"])
        for summary in active[:6]:
            ids.update(summary["examples"][:1])
        for signal in payload["insights"]["series"]:
            ids.update(signal["ids"][:2])
        initial = [p for p in items if p["id"] in ids]
        # Reading sections fit in the first part. Newest papers follow immediately.
        remaining = [p for p in reports + blogs + papers if p["id"] not in ids]
    bootstrap = dict(payload, papers=initial, counts=counts, parts=write_parts(out, remaining),
                     theory=theory, guides=guides, references=references)
    packed = compact(bootstrap).replace("<", "\\u003c").replace(">", "\\u003e")
    packed = packed.replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    def bundle(*files: str) -> str:
        return "\n".join((web / file).read_text(encoding="utf-8") for file in files)

    last = meta["last_run"]
    updated = last.get("checked_at" if meta["mode"] == "preview" else "finished_at", "")
    values = {
        "STYLE": bundle("style.css", "research.css", "learning.css", "reader.css", "math.css"),
        "DATA": "window.PAPER_DATA=" + packed + ";",
        "APP": bundle("app.js").replace("/*__MODULES__*/", bundle("research.js", "learning.js", "reader.js", "math.js")),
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
