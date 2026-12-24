"""Index literal mathematical vocabulary separately from suggested background."""
from __future__ import annotations

from collections import defaultdict
import json
from pathlib import Path
import re

from .core import READING_TYPES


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


def build_mathematics(items: list[dict], units: list[dict], learning: dict) -> dict:
    """Rebuild from public papers only. All counts are per paper, never per mention."""
    latest = learning["latest"]
    available = {t["id"] for t in learning["emerging"]}
    patterns = _patterns(units)
    index, by_concept = {}, defaultdict(list)
    for u in units:
        key = u["id"]
        extra = [f"auto-{s}" for s in EXTENSIONS.get(key, ()) if f"auto-{s}" in available]
        index[key] = dict(u, links=u["links"] + extra, direct=0, related=0, added=0)
        for term in index[key]["links"]:
            by_concept[term].append(key)

    direct = added = 0
    examples = {}
    for p in items:
        p.pop("math_hits", None)
        p.pop("math_related", None)
        if p.get("document_type") in READING_TYPES | {"commentary"}:
            continue
        hits = _mentions(p, patterns)
        if hits:
            p["math_hits"] = list(hits.values())
            new = bool(latest) and p.get("seen_day") == latest
            direct += 1
            added += new
            for key in hits:
                index[key]["direct"] += 1
                index[key]["added"] += new
                rank = (p.get("seen_day") or "", p.get("score", 0), p["id"])
                if key not in examples or rank > examples[key]:
                    examples[key] = rank
        concepts = p.get("concepts", []) + p.get("emerging", [])
        related = {k for c in concepts for k in by_concept.get(c, ()) if k not in hits}
        if related:
            p["math_related"] = sorted(related)
            for key in related:
                index[key]["related"] += 1
    for key, rank in examples.items():
        index[key]["example_id"] = rank[-1]
    return dict(units=list(index.values()), direct=direct, added=added)
