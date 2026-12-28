"""Index literal mathematical vocabulary separately from suggested background."""
from __future__ import annotations

from collections import Counter, defaultdict
from zoneinfo import ZoneInfo
import json
from pathlib import Path
import re

from .core import READING_TYPES, safe_url
from .learning import local_day
from .math_discovery import discover_math, independent_evidence


# Only link to concepts present in this build. These are reading suggestions,
# never evidence for a theorem being used.
EXTENSIONS = {
    "conditional-probability": ["posterior-sampling", "thompson-sampling", "bayesian-game", "bayesian-optimization"],
    "expectation": ["importance-sampling", "multiple-importance-sampling", "reward-modeling"],
    "variance": ["confidence-interval", "importance-sampling", "adaptive-sampling"],
    "union-bound": ["generalization-bound", "confidence-interval"],
    "hoeffding": ["concentration-inequality", "concentration-bound", "upper-confidence-bound", "lower-confidence-bound"],
    "martingale": ["optional-stopping", "adaptive-stopping", "ville-s-inequality"],
    "inner-product": ["retrieval-augmented-generation", "contrastive-learning"],
    "gradient": ["group-relative-policy-optimization", "proximal-policy-optimization"],
    "convexity": ["bregman-divergence", "f-divergence", "jensen-shannon-divergence"],
    "gradient-descent": ["direct-preference-optimization", "supervised-fine-tuning"],
    "duality": ["distributionally-robust-optimization", "optimal-transport"],
    "gibbs": ["cross-entropy", "jensen-shannon-divergence", "pinsker-s-inequality"],
    "chain-rule": ["semantic-entropy", "channel-capacity", "fano-s-inequality"],
    "markov": ["markov-perfect-equilibrium", "stochastic-game"],
    "bellman": ["offline-reinforcement-learning", "reinforcement-learning", "monte-carlo-tree-search"],
    "minimax": ["matrix-game", "zero-sum-game"],
}


def load_units(web: Path) -> list[dict]:
    return [unit for name in ("probability", "optimization", "decisions")
            for unit in json.loads((web / f"math-{name}.json").read_text(encoding="utf-8"))]


# Search original strings, retaining offsets across whitespace and punctuation.
_SEPARATOR = re.compile(r"[\s'’‐‑‒–—−-]+")
_WORD = re.compile(r"\w+")


def _patterns(units: list[dict]) -> dict:
    prefixes = defaultdict(list)
    for unit in units:
        for alias in unit["terms"]:
            words = _SEPARATOR.split(alias.lower())
            phrase = _SEPARATOR.pattern.join(map(re.escape, words))
            prefixes[words[0]].append((unit["id"], re.compile(phrase + r"(?!\w)", re.I)))
    return {key: sorted(rows, key=lambda row: -len(row[1].pattern)) for key, rows in prefixes.items()}


def _mentions(paper: dict, patterns: dict) -> dict:
    hits = {}
    for field in ("title", "abstract"):
        text = paper.get(field) or ""
        for word in _WORD.finditer(text):
            for key, pattern in patterns.get(word[0].lower(), ()):
                if key in hits:
                    continue
                match = pattern.match(text, word.start())
                if match:
                    # Exclude e.g. non-zero-sum games and non-convex optimization.
                    if re.search(r"\bnon[\s‐‑‒–—−-]+$", text[:word.start()], re.I):
                        continue
                    start = len(text[:match.start()].encode("utf-16-le")) // 2
                    end = start + len(match[0].encode("utf-16-le")) // 2
                    hits[key] = dict(id=key, field=field, start=start, end=end)
    return hits


def _evidence(paper, hit, day):
    """An exact fragment stays available when a paper ages out of search."""
    raw = paper[hit["field"]].encode("utf-16-le")
    a, b = hit["start"] * 2, hit["end"] * 2
    before, after = raw[:a].decode("utf-16-le"), raw[b:].decode("utf-16-le")
    return dict(id=paper["id"], title=paper["title"], day=day, url=safe_url(paper.get("url")),
                field=hit["field"], quote=raw[a:b].decode("utf-16-le"),
                before=("…" if len(before) > 65 else "") + before[-65:],
                after=after[:95] + ("…" if len(after) > 95 else ""))


def build_mathematics(items: list[dict], units: list[dict], learning: dict, *,
                      expansions=(), history=()) -> dict:
    """Discover over the eligible archive, but count/filter just the public list."""
    latest = learning["latest"]
    available = {t["id"] for t in learning["emerging"]}
    tz = ZoneInfo(learning.get("timezone") or "UTC")
    curriculum = units + [dict(u, kind="extension") for u in expansions]
    discovered = discover_math([*items, *history], curriculum, learning)
    patterns = _patterns(curriculum + discovered)
    index, by_concept = {}, defaultdict(list)
    for u in curriculum + discovered:
        key = u["id"]
        extra = [f"auto-{s}" for s in EXTENSIONS.get(key, ()) if f"auto-{s}" in available]
        index[key] = dict(u, links=u["links"] + extra, direct=0, related=0, added=0)

    # Track normalized titles separately. Duplicate editions cannot promote a
    # term on their own. Evidence dates come from ingestion, not publication.
    witnesses = defaultdict(list)
    daily = Counter()
    examples, neighbors = {}, defaultdict(Counter)
    for public, group in ((True, items), (False, history)):
        for p in group:
            if public:
                p.pop("math_hits", None)
                p.pop("math_related", None)
            if p.get("document_type") in READING_TYPES | {"commentary"}:
                continue
            hits = _mentions(p, patterns)
            if not hits:
                continue
            day = p.get("seen_day", "") if public else local_day(p.get("first_seen_at"), tz)
            if day > learning.get("as_of", "") and learning.get("as_of"):
                day = ""
            for key, hit in hits.items():
                if index[key].get("kind"):
                    witnesses[key].append((day, p, hit, public))
            if not public:
                continue
            p["math_hits"] = list(hits.values())
            for key in hits:
                rank = (day, p.get("score", 0), p["id"])
                if key not in examples or rank > examples[key]:
                    examples[key] = rank

    active, activated = {}, defaultdict(list)
    for key, u in index.items():
        if u.get("kind"):
            required = 2 if u["kind"] == "candidate" else 1
            rows = sorted(witnesses[key], key=lambda r: (r[0], r[1]["id"]))
            by_id = {r[1]["id"]: r for r in reversed(rows)}
            rows = [by_id[p["id"]] for p in independent_evidence(r[1] for r in rows)]
            if len(rows) < required:
                continue
            # Use the first day the evidence threshold is met. No counter is
            # incremented on a rebuild. Unknown dates never count as today's.
            u.update(support=len(rows), first=rows[0][0], activated=rows[required-1][0])
            if u["activated"]:
                activated[u["activated"]].append(key)
            newest = sorted(rows, key=lambda r: (r[3], r[0], r[1]["id"]), reverse=True)
            u["evidence"] = [dict(_evidence(p, h, day), public=public)
                             for day, p, h, public in newest[:2]]
        if key in examples:
            u["example_id"] = examples[key][-1]
        active[key] = u
        for term in u["links"]:
            by_concept[term].append(key)

    # Count only activated units and public papers with an exact, verifiable span.
    direct = added = 0
    for p in items:
        if p.get("document_type") in READING_TYPES | {"commentary"}:
            continue
        hits = [h for h in p.pop("math_hits", ()) if h["id"] in active]
        direct_ids = [h["id"] for h in hits]
        if hits:
            p["math_hits"] = hits
            day = p.get("seen_day")
            new = bool(latest) and day == latest
            direct += 1
            added += new
            if day:
                daily[day] += 1
            for key in direct_ids:
                active[key]["direct"] += 1
                active[key]["added"] += new
                neighbors[key].update(k for k in direct_ids if k != key)
        concepts = p.get("concepts", []) + p.get("emerging", [])
        related = {k for c in concepts for k in by_concept.get(c, ())} - set(direct_ids)
        if related:
            p["math_related"] = sorted(related)
            for key in related:
                active[key]["related"] += 1
    for key, u in active.items():
        u["neighbors"] = [dict(id=k, count=n) for k, n in sorted(
            neighbors[key].items(), key=lambda row: (-row[1], row[0])) if n >= 2][:4]
    calendar = [dict(day=day, ids=activated[day], papers=daily[day])
                for day in sorted(set(activated) | set(daily) | ({latest} if latest else set()), reverse=True)]
    return dict(units=list(active.values()), direct=direct, added=added, calendar=calendar)
