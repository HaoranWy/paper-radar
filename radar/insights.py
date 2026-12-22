"""Explainable intersections and first-publication timelines for the visible corpus."""
from __future__ import annotations

from datetime import date, timedelta

from .core import READING_TYPES, norm
from .trends import CONCEPTS, first_publication

HORIZON = 90
AGENT, INFO, GAME = "大模型与 Agent", "信息论", "博弈论"

# Reuse the homepage vocabulary. Here we additionally require evidence of BOTH
# a language model and an agent/tool action for the LLM Agent series.
LANGUAGE = ("llm", "llms", "mllm", "mllms", "language model", "language models",
            "language agent", "language agents")
ACTION = ("agent", "agents", "agentic", "multiagent", "multiagents") + CONCEPTS[AGENT]["工具调用"]
UNCERTAINTY = ("uncertainty quantification", "quantifying uncertainty", "uncertainty estimation",
               "uncertainty calibration", "confidence calibration", "conformal prediction",
               "predictive uncertainty", "epistemic uncertainty", "aleatoric uncertainty")
EVOLUTION = ("self evolving", "self evolution", "self improving", "self improvement", "agent evolution")
MECHANISM = ("mechanism design", "incentive compatibility", "incentive compatible")
EXTRA = {
    AGENT: {"置信度与校准": ("calibration", "miscalibration", "overconfidence", "underconfidence")},
    INFO: {"条件互信息": ("conditional mutual information",),
           "信息论总称": ("information theory", "information theoretic", "information theoretical"),
           "KL 散度": ("kullback leibler", "kl divergence")},
    GAME: {"博弈论总称": ("game theory", "game theoretic", "game theoretical")},
}
VOCAB = {group: {**CONCEPTS[group], **terms} for group, terms in EXTRA.items()}

# Direction totals also include the less frequent concepts from CONCEPTS.
# A single paper can contribute to multiple subtopics, never twice to one.
SUBTOPICS = {
    AGENT: {"multi-agent": "多智能体系统", "tool-use": "工具调用", "memory": "智能体记忆",
            "planning": "规划与长程任务", "evolution": "自进化与反思", "calibration": "置信度与校准",
            "reasoning": "推理与测试时计算"},
    INFO: {"mutual-information": "互信息估计与应用", "conditional-mi": "条件互信息",
           "information-bottleneck": "信息瓶颈", "rate-distortion": "率失真与信源编码",
           "entropy": "熵与相对熵", "channel": "信道容量与编码"},
    GAME: {"nash": "纳什均衡", "mechanism-design": "机制设计与激励", "no-regret": "无悔学习与相关均衡",
           "shapley": "合作博弈与 Shapley 值", "mean-field": "平均场博弈"},
}
DIRECTIONS = {
    "llm-agent": ("LLM Agent", "语言模型词（如 LLM）与智能体或工具调用词同时出现。"),
    "information": (INFO, "命中信息论、互信息、熵与相对熵、编码、信道容量等术语之一。"),
    "games": (GAME, "命中博弈论、纳什均衡、激励机制、合作博弈等术语之一。"),
}
CROSSES = {
    "agent-information": ("Agent × 信息论", "同一篇论文同时命中 LLM Agent 与信息论。"),
    "agent-games": ("Agent × 博弈论", "同一篇论文同时命中 LLM Agent 与博弈论。"),
    "agent-uq": ("Agent × 不确定性量化", "LLM Agent 同时涉及不确定性量化、估计、置信度校准或保形预测等。"),
    "multi-mechanism": ("多智能体 × 机制设计", "多智能体或智能体协作与机制设计、激励相容同时出现，不限语言模型。"),
    "evolution-stopping": ("自进化 × 最优停止", "自进化或自改进与最优停止（optimal stopping）同时出现。"),
}


def _series() -> dict:
    rows = {}

    def add(key, group, label, description):
        rows[key] = dict(key=key, group=group, label=label, description=description,
                         days=[0] * HORIZON, ids=[])

    for key, (label, description) in DIRECTIONS.items():
        add(key, "研究方向", label, description)
    for group, subtopics in SUBTOPICS.items():
        for key, label in subtopics.items():
            prefix = "命中 LLM Agent，且" if group == AGENT else ""
            add(key, group, label, prefix + "匹配任一短语（" + "、".join(VOCAB[group][label]) + "）。")
    for key, (label, description) in CROSSES.items():
        add(key, "交叉研究", label, description)
    return rows


def _signals(paper: dict) -> list[str]:
    # Double space prevents a phrase spanning the title/abstract boundary.
    words = f" {norm(paper.get('title') or '')}  {norm(paper.get('abstract') or '')} "

    def matches(terms):
        return any(f" {term} " in words for term in terms)

    agent = matches(LANGUAGE) and matches(ACTION)
    hits = {group: {label for label, terms in concepts.items() if matches(terms)}
            for group, concepts in VOCAB.items() if agent or group != AGENT}
    keys = []
    if agent:
        keys.append("llm-agent")
    if hits[INFO]:
        keys.append("information")
    if hits[GAME]:
        keys.append("games")
    for group, labels in hits.items():
        keys.extend(key for key, label in SUBTOPICS[group].items() if label in labels)
    if agent and hits[INFO]:
        keys.append("agent-information")
    if agent and hits[GAME]:
        keys.append("agent-games")
    if agent and matches(UNCERTAINTY):
        keys.append("agent-uq")
    if matches(CONCEPTS[AGENT]["多智能体系统"]) and matches(MECHANISM):
        keys.append("multi-mechanism")
    if matches(EVOLUTION) and matches(("optimal stopping",)):
        keys.append("evolution-stopping")
    return keys


def build_insights(papers: list[dict], as_of: date) -> dict:
    """Tag all academic records for filtering. Count only dated, completed UTC days."""
    rows = _series()
    coverage = [0] * HORIZON
    dated = {}
    for paper in papers:
        if paper.get("document_type") in READING_TYPES | {"commentary"}:
            continue
        day = first_publication(paper)
        paper["first_date"] = day.isoformat() if day else ""
        paper["signals"] = _signals(paper)
        if day and day < as_of:
            dated[paper["id"]] = (day, paper["signals"])

    # Match build_trends' anchor, including the stale-source guard. Do not move
    # a months-old window into the present when collection is interrupted.
    end = max((day for day, _ in dated.values()), default=None)
    if not end or (as_of - end).days > 7:
        return dict(end="", series=list(rows.values()), coverage=coverage)
    start = end - timedelta(days=HORIZON - 1)
    for pid in sorted(dated, key=lambda pid: (-dated[pid][0].toordinal(), pid)):
        day, keys = dated[pid]
        if day < start:
            break
        index = (day - start).days
        coverage[index] += 1
        for key in keys:
            row = rows[key]
            row["days"][index] += 1
            if len(row["ids"]) < 2:
                row["ids"].append(pid)
    return dict(end=end.isoformat(), series=list(rows.values()), coverage=coverage)
