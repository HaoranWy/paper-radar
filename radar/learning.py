"""Build dated reading lists and theory examples from searchable papers only."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .core import READING_TYPES
from .digest import make_digest
from .emerging import discover_terms


def local_day(value: str, tz) -> str:
    """Convert an instant to the site's calendar. Preserve dates with no time."""
    if not value:
        return ""
    try:
        if len(value) == 10:
            return date.fromisoformat(value).isoformat()
        instant = datetime.fromisoformat(value)
        if not instant.tzinfo:
            instant = instant.replace(tzinfo=timezone.utc)
        return instant.astimezone(tz).date().isoformat()
    except (ValueError, OverflowError):
        return ""


def offsets(paper: dict, digest: dict | None) -> dict | None:
    """Only ship evidence found verbatim, with JS-compatible UTF-16 offsets."""
    if not digest:
        return None
    rows = []
    for row in digest["rows"]:
        field, quote = row["field"], row["quote"]
        if field not in {"title", "abstract"} or not quote.strip():
            continue
        source = paper.get(field) or ""
        at = source.find(quote)
        if at < 0:
            continue
        start = len(source[:at].encode("utf-16-le")) // 2
        end = start + len(quote.encode("utf-16-le")) // 2
        rows.append(dict(kind=row["kind"], text=row["text"], field=field, start=start, end=end))
    return dict(focus=digest["focus"], check=digest["check"], rows=rows) if rows else None


def highlights(items: list[dict]) -> list[str]:
    """Prefer well-anchored readings, with different topics on the first row."""
    ranked = sorted(items, key=lambda p: (-len(p["digest"]["rows"]), -p.get("score", 0), p["id"]))
    selected, topics, focuses = [], set(), set()
    for p in ranked:
        main = (p.get("topics") or [""])[0]
        focus = p["digest"]["focus"]
        if main not in topics and focus not in focuses:
            selected.append(p["id"])
            topics.add(main)
            focuses.add(focus)
            if len(selected) == 3:
                return selected
    for p in ranked:
        if p["id"] not in selected:
            selected.append(p["id"])
        if len(selected) == 3:
            break
    return selected


def build_learning(items: list[dict], theory: list[dict], guides: list[dict], meta: dict) -> dict:
    """Recompute from immutable first-seen timestamps, even on repeat builds."""
    try:
        tz = ZoneInfo(meta["timezone"])
    except (KeyError, ZoneInfoNotFoundError, ValueError):
        tz = timezone.utc
    last = meta.get("last_run") or {}
    as_of = local_day(last.get("checked_at" if meta["mode"] == "preview" else "finished_at")
                      or meta.get("generated_at"), tz)
    papers = [p for p in items if p.get("document_type") not in READING_TYPES | {"commentary"}]
    emerging = discover_terms(papers, theory)
    fixed = {a["id"]: a["quote"] for group in guides for a in group["pair"]}
    by_day = defaultdict(list)
    by_term = defaultdict(list)
    for p in papers:
        p.pop("digest", None)
        p["seen_day"] = local_day(p.get("first_seen_at"), tz)
        if p["seen_day"] and (not as_of or p["seen_day"] <= as_of):
            by_day[p["seen_day"]].append(p)
        else:
            p["seen_day"] = ""
        quote = fixed.get(p["id"])
        if not (quote and quote in (p.get("abstract") or "")):
            digest = offsets(p, make_digest(p))
            if digest:
                p["digest"] = digest
        for key in set(p.get("concepts", []) + p.get("emerging", [])):
            by_term[key].append(p)

    calendar = []
    for day, group in sorted(by_day.items(), reverse=True):
        available = [p for p in group if p.get("digest")]
        linked = sum(bool(p.get("concepts") or p.get("emerging")) for p in group)
        calendar.append(dict(day=day, papers=len(group), automatic=len(available),
                             linked=linked, picks=highlights(available)))
    latest = calendar[0]["day"] if calendar else ""
    recent = (date.fromisoformat(latest) - timedelta(days=29)).isoformat() if latest else ""
    activity = {}
    for key in sorted(by_term):
        group = sorted(by_term[key], key=lambda p: (p["seen_day"], bool(p.get("digest")),
                                                   p.get("score", 0), p["id"]), reverse=True)
        adjacent = Counter()
        for p in group:
            if recent and recent <= p["seen_day"] <= latest:
                adjacent.update(set(p.get("concepts", []) + p.get("emerging", [])) - {key})
        nearby = sorted(adjacent, key=lambda k: (-adjacent[k], k))[:3]
        activity[key] = dict(count=len(group), latest=group[0]["seen_day"],
                             added=sum(bool(latest) and p["seen_day"] == latest for p in group),
                             examples=[p["id"] for p in group[:2]],
                             related=[dict(id=k, count=adjacent[k]) for k in nearby])
    return dict(as_of=as_of, latest=latest, recent=recent, timezone=str(tz), calendar=calendar, activity=activity,
                emerging=emerging, automatic=sum(bool(p.get("digest")) for p in papers))
