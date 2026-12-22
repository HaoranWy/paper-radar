"""Deterministic topic counts over two adjacent windows of first publication dates."""
from __future__ import annotations

from datetime import date, timedelta

from .core import READING_TYPES, norm

# A paper can contribute to several concepts, but only once per concept.
# Use whole normalized phrases, including common spelling and plural variants.
AGENT_CONTEXT = (
    "llm", "llms", "large language model", "large language models", "language agent",
    "language agents", "agentic", "ai agent", "ai agents", "foundation model", "foundation models",
)
CONCEPTS = {
    "大模型与 Agent": {
        "多智能体系统": ("multi agent", "multiagent", "agent collaboration", "agent coordination", "agent teams"),
        "工具调用": ("tool use", "tool using", "tool calling", "function calling", "tool augmented", "tool invocation"),
        "智能体记忆": ("agent memory", "long term memory", "episodic memory", "memory retrieval", "memory management", "memory augmented"),
        "规划与长程任务": ("planning", "long horizon", "task decomposition", "plan generation"),
        "代码与软件工程": ("coding agent", "coding agents", "code generation", "software engineering", "swe bench", "program repair"),
        "自进化与反思": ("self evolving", "self evolution", "self improving", "self improvement", "self refinement", "self reflection"),
        "推理与测试时计算": ("test time scaling", "test time compute", "inference time scaling", "reasoning budget", "chain of thought", "reasoning tokens", "multi hop reasoning"),
        "可靠性与校准": ("reliability", "uncertainty quantification", "calibration", "hallucination", "hallucinations", "conformal prediction"),
        "强化学习": ("reinforcement learning", "policy optimization", "reward modeling", "rlvr"),
        "多模态与交互": ("vision language", "multimodal", "gui agent", "gui agents", "computer use", "web agent", "web agents"),
        "自动化科研": ("scientific discovery", "scientific agents", "scientific agent", "research agents", "research agent", "ai scientist", "deep research"),
    },
    "信息论": {
        "互信息估计与应用": ("mutual information",),
        "信息瓶颈": ("information bottleneck",),
        "率失真与信源编码": ("rate distortion", "source coding"),
        "信道容量与编码": ("channel capacity", "channel coding", "finite blocklength"),
        "纠错码": ("error correcting codes", "error correcting code", "polar codes", "polar code", "ldpc codes"),
        "熵与相对熵": ("shannon entropy", "relative entropy", "entropy rate", "conditional entropy"),
        "网络编码": ("network coding",),
        "数据处理不等式": ("data processing inequality",),
    },
    "博弈论": {
        "纳什均衡": ("nash equilibrium", "nash equilibria"),
        "机制设计与激励": ("mechanism design", "incentive compatibility", "auction theory", "incentive compatible"),
        "平均场博弈": ("mean field game", "mean field games"),
        "随机与零和博弈": ("stochastic game", "stochastic games", "zero sum game", "zero sum games"),
        "合作博弈与 Shapley 值": ("cooperative game", "cooperative games", "shapley value", "shapley values"),
        "主从博弈": ("stackelberg game", "stackelberg games", "stackelberg equilibrium"),
        "无悔学习与相关均衡": ("no regret learning", "correlated equilibrium", "correlated equilibria"),
        "贝叶斯说服": ("bayesian persuasion",),
        "无政府代价": ("price of anarchy",),
    },
}


def first_publication(paper: dict) -> date | None:
    dates = []
    for field in ("preprint_at", "published_at"):
        try:
            dates.append(date.fromisoformat((paper.get(field) or "")[:10]))
        except ValueError:
            pass  # No day-level precision. Never substitute ingestion or revision time.
    return min(dates, default=None)


def build_trends(papers: list[dict], as_of: date) -> list[dict]:
    """Use the latest available completed UTC publication day within the last week."""
    dated = []
    for p in papers:
        if p.get("document_type") in READING_TYPES | {"commentary"}:
            continue
        day = first_publication(p)
        if day and 0 < (as_of - day).days <= 34:
            dated.append((day, p))
    end = max((day for day, _ in dated), default=None)
    if end is None or (as_of - end).days > 7:
        return []

    hits = {label: {} for group in CONCEPTS.values() for label in group}
    for day, p in dated:
        age = (end - day).days
        if age >= 28:
            continue
        # Two spaces at the join prevent a phrase crossing the title/abstract boundary.
        words = f" {norm(p['title'])}  {norm(p.get('abstract') or '')} "
        for name, concepts in CONCEPTS.items():
            if name == "大模型与 Agent" and not any(f" {t} " in words for t in AGENT_CONTEXT):
                continue
            for label, terms in concepts.items():
                if any(f" {term} " in words for term in terms):
                    hits[label][p["id"]] = age

    windows = []
    for days in (7, 14):
        groups = []
        for name, concepts in CONCEPTS.items():
            rows = []
            for label in concepts:
                ages = hits[label]
                ids = [pid for pid in ages if ages[pid] < days]
                if len(ids) < 2:
                    continue
                ids.sort(key=lambda pid: (ages[pid], pid))
                previous = sum(days <= age < 2 * days for age in ages.values())
                rows.append(dict(label=label, ids=ids, previous=previous))
            rows.sort(key=lambda row: (-len(row["ids"]), row["previous"], row["label"]))
            groups.append(dict(name=name, rows=rows))
        windows.append(dict(days=days, start=(end - timedelta(days=days - 1)).isoformat(),
                            end=end.isoformat(), groups=groups))
    return windows
