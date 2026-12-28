"""Discover mathematical phrases, never generate a definition or theorem from a match."""
from __future__ import annotations

from collections import defaultdict
import re

from .core import READING_TYPES, norm

_STATS, _OPT, _INFO = "概率与统计", "线性代数与优化", "信息与序贯决策"
# Directions for reading a family of terms, not claims about a particular result.
_GUIDES = {
    "bound": (_STATS, "expectation", "先区分被估计的量和约束它的界。",
              "界的方向是什么？它对每个样本都成立，还是只在一定概率下成立？"),
    "proof": ("数学分析与证明", "", "先找原文中给出的假设、结论和证明所用的中间步骤。",
              "作者引用了已有结果，还是给出了新的论证？关键条件在哪里得到满足？"),
    "inequality": ("数学分析与证明", "", "先写出不等式两边的量，标出常数、自变量和取值范围。",
                   "不等式成立需要哪些前提？在论文的应用场景下，哪些情形能取等号？"),
    "equation": ("数学分析与证明", "", "区分未知量、已知参数和约束，找出方程刻画的关系。",
                 "给定论文中的条件，解是否存在、是否唯一？数值结果的误差如何衡量？"),
    "distribution": (_STATS, "conditional-probability", "先标出随机变量、取值范围和分布的参数。",
                     "哪些量是已知的，哪些量要从样本估计？换一组数据后分布假设还成立吗？"),
    "process": (_STATS, "expectation", "先找随机量的索引和联合分布，区分单点波动与不同位置之间的依赖。",
                "各次观测之间可以相关吗？论文对这种依赖作了哪些假设？"),
    "sampling": (_STATS, "expectation", "区分目标分布、实际抽样的分布和要估计的量。",
                 "样本如何生成？作者怎样评估抽样偏差和估计方差？"),
    "matrix": (_OPT, "inner-product", "先写出对象的维度，检查每一步运算的输入与输出。",
               "作者利用了哪些代数性质？哪些性质来自额外的假设？"),
    "distance": (_OPT, "inner-product", "把被比较的两个对象和距离的计算方式写在一起。",
                 "改变表示、单位或尺度后，比较结果是否发生变化？"),
    "optim": (_OPT, "gradient", "找出决策变量、目标函数、可行域和求解步骤。",
              "哪些条件保证解存在？文中给出的是全局解、局部解还是近似解？"),
    "info": (_INFO, "gibbs", "先找涉及的概率分布、条件变量和对数底数。",
             "公式中的分布由什么数据得到？换用经验估计会带来哪些偏差？"),
    "decision": (_INFO, "expectation", "先列出决策者、各轮可用信息、动作和收益。",
                 "作者选用什么比较基准？比较双方掌握的信息与可用预算是否相同？"),
}
# Technical heads and productive modifier patterns. An unknown surname is allowed
# for selected heads, including names joined with a dash or a possessive ending.
_RULES = {
    "inequality": ("不等式", "inequality", "concentration:集中 variational:变分 oracle:预言机 triangle:三角"),
    "bound": ("界", "bound", "generalization:泛化 perturbation:扰动 concentration:集中"),
    "theorem": ("定理", "proof", "central_limit:中心极限 fixed_point:不动点"),
    "lemma": ("引理", "proof", ""),
    "distribution": ("分布", "distribution", "posterior:后验 predictive:预测 joint:联合 conditional:条件 "
                     "normal_inverse_gamma:正态逆伽马 inverse_gamma:逆伽马"),
    "process": ("过程", "process", "stochastic:随机 point:点 diffusion:扩散"),
    "sampling": ("采样", "sampling", "monte_carlo:蒙特卡洛 adaptive:自适应 rejection:拒绝 posterior:后验"),
    "distance": ("距离", "distance", "total_variation:全变差"),
    "divergence": ("散度", "info", ""),
    "entropy": ("熵", "info", "conditional:条件 predictive:预测 differential:微分 semantic:语义"),
    "equation": ("方程", "equation", "stochastic_differential:随机微分 ordinary_differential:常微分 partial_differential:偏微分"),
    "matrix": ("矩阵", "matrix", "covariance:协方差 stochastic:随机 projection:投影 adjacency:邻接 payoff:收益"),
    "norm": ("范数", "matrix", "nuclear:核 spectral:谱"),
    "transform": ("变换", "matrix", ""),
    "descent": ("下降法", "optim", "mirror:镜像 coordinate:坐标"),
    "optimization": ("优化", "optim", "constrained:约束 nonconvex:非凸 combinatorial:组合 robust:鲁棒 "
                     "distributionally_robust:分布鲁棒 stochastic:随机 multi_objective:多目标 bilevel:双层"),
    "programming": ("规划", "optim", "linear:线性 quadratic:二次 integer:整数 semidefinite:半正定 "
                    "mixed_integer:混合整数 stochastic:随机"),
    "regret": ("遗憾", "decision", "cumulative:累积 dynamic:动态 simple:简单 swap:交换 minimax:极小极大"),
}
_NAMED = {"theorem", "lemma", "inequality", "bound", "divergence", "distance", "entropy",
          "distribution", "process", "matrix", "norm", "transform", "equation"}
_IRREGULAR = {"inequality": "inequalities", "entropy": "entropies", "matrix": "matrices",
              "process": "processes", "optimization": "optimisation"}
_FORMS = {head: [head] if head in {"sampling", "programming", "descent", "regret"}
          else [head, _IRREGULAR.get(head, head + "s")] for head in _RULES}
_HEADS = {form: head for head, forms in _FORMS.items() for form in forms}
_TAIL = re.compile(r"\b(?ai:" + "|".join(_HEADS) + r")\b")
_MODIFIERS = {h: {p.replace("_", " "): t for p, t in (e.split(":") for e in cfg[2].split())}
              for h, cfg in _RULES.items()}
_SEP = r"[\s‐‑‒–—−-]"
_WORDS = re.compile(r"(?<!\w)(?:[A-Za-zÀ-ÖØ-öø-ÿ]+(?:['’]s?)?" + _SEP + r"+){1,3}$")
_NAME = re.compile(r"(?:Mc|Mac)?[A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]{2,24}(?:[-‐‑‒–—−][A-ZÀ-ÖØ-Þ][a-zà-öø-ÿ]{1,24}){0,2}")
_MULTI = {"von neumann": "von Neumann", "bernstein von mises": "Bernstein–von Mises",
          "jensen shannon": "Jensen–Shannon", "kullback leibler": "Kullback–Leibler",
          "cauchy schwarz": "Cauchy–Schwarz", "eckart young mirsky": "Eckart–Young–Mirsky"}
_LABELS = {"gaussian": "高斯", "euclidean": "欧氏", "fourier": "傅里叶", "poisson": "泊松",
           "markov": "马尔可夫", "shannon": "香农", "gram": "格拉姆", "laplace": "拉普拉斯",
           "hamming": "汉明", "dirichlet": "狄利克雷", "gibbs": "吉布斯", "hessian": "海森",
           "hadamard": "阿达马", "boltzmann": "玻尔兹曼", "lyapunov": "李雅普诺夫"}
_STOP = set("""
the and for its from this that these those our their such any one two both new your
using use via can are does how what when does with without which here each every all
existing general standard distribution sample model architecture datasets data system
social privacy time paper simple main agent network learning neural deep formal automated
interactive generation reasoning inference decision method approach framework policy
algorithm training author upper lower error global local linear total relative strong
optimal transport large small random noise kernel limit beyond entropy function language
improved uncertainty novel task computer linux python neural information proof theorem
matrix memory human high low rank energy value game enhanced different empirical
adaptive agentic attention business capacity chemical confidence cosine cyclical dual
efficient embedding generative governing impossibility inception lean master maximum
minimum mises neumann prophet regret robotic scientific semantic sharp structural survival
tag tight under version water center numerical estimated estimating typical foundational
scale benchmark causal robust autonomous cost well best based random distributed
calibrated test convergent as if theoretical computational underlying key bayesian bridge
""".split())


def _prefix(text, tail, head):
    # Inspect only the words immediately before this occurrence, within one field.
    match = _WORDS.search(text, max(0, tail.start() - 90), tail.start())
    if not match:
        return
    raw = re.sub(_SEP + r"+$", "", match[0])
    words = _key(raw).split()
    for length in range(min(3, len(words)), 0, -1):
        prefix = " ".join(words[-length:])
        if prefix in _MODIFIERS[head]:
            if words[:-length] and words[-length-1] == "non":
                return
            return prefix.capitalize(), _MODIFIERS[head][prefix], False
    if head not in _NAMED:
        return
    # Keep multi-word eponyms intact (e.g. Bernstein–von Mises).
    for n in (3, 2):
        name = _MULTI.get(" ".join(words[-n:]))
        if name:
            return name, name + " ", True
    last = re.sub("['’]s?$", "", raw.split()[-1])
    if not _NAME.fullmatch(last) or norm(last).split()[0] in _STOP:
        return
    if re.search(r"\bnon" + _SEP + r"+$", text[:match.start() + raw.rfind(last)], re.I):
        return
    return last, _LABELS.get(norm(last), last + " "), True


def _key(phrase):
    # Preserve a single stable slug for e.g. Fano's / Fano’s / Fano inequalities.
    return norm(re.sub(r"['’]s?\b", "", phrase, flags=re.I))


def _similar(a, b, threshold):
    return len(a & b) >= threshold * len(a | b)


def independent_evidence(papers):
    """Keep the first witness across editions, preserving the caller's date order.

    For long abstracts we also check near copies, e.g. a venue changing TeX
    notation or a verb in a title. A shared short snippet never suffices.
    """
    ids, titles, abstracts = set(), set(), set()
    prior = []
    for p in papers:
        title = norm(p.get("title") or "")
        if not title or p["id"] in ids or title in titles:
            continue
        ids.add(p["id"])
        titles.add(title)
        abstract = norm(p.get("abstract") or "")
        if len(abstract) >= 180:
            if abstract in abstracts:
                continue
            abstracts.add(abstract)
            tw, aw = set(title.split()), set(abstract.split())
            if any(_similar(tw, t, .80) and _similar(aw, a, .90) for t, a in prior):
                continue
            prior.append((tw, aw))
        yield p


def discover_math(items: list[dict], units: list[dict], learning: dict) -> list[dict]:
    """Accept a term only from at least two independent IDs and normalized titles."""
    known = {_key(alias) for u in units for alias in [u.get("english", ""), *u["terms"]]}
    used = {u["id"] for u in units}
    links = {_key(term): t["id"] for t in learning.get("emerging", []) for term in t.get("terms", [])}
    strong = set()
    voters, forms = defaultdict(list), defaultdict(set)
    for p in items:
        if not p.get("title") or p.get("document_type") in READING_TYPES | {"commentary"}:
            continue
        seen = set()
        for field in ("title", "abstract"):
            text = p.get(field) or ""
            for tail in _TAIL.finditer(text):
                head = _HEADS[tail[0].lower()]
                if head == "entropy" and re.match(r"[\s-]+rates?\b", text[tail.end():], re.I):
                    continue
                match = _prefix(text, tail, head)
                if not match:
                    continue
                prefix, label, named = match
                slug = "math-" + norm(prefix).replace(" ", "-") + "-" + head
                if slug in used or not re.fullmatch("[a-z0-9-]+", slug):
                    continue
                # Capitalized words in a paper title alone are weak evidence for
                # an eponym. Require lowercase technical context or a possessive.
                if (not named or tail[0].islower() or norm(prefix) in _LABELS
                        or re.search(r"['’]s?\s+$", text[:tail.start()])):
                    strong.add(slug)
                if slug not in seen:
                    voters[slug].append(p)
                    seen.add(slug)
                forms[slug].add((prefix, label, head, named))
    out = []
    for slug in sorted(strong):
        if len(voters[slug]) < 2:
            continue
        witnesses = independent_evidence(sorted(voters[slug], key=lambda p: p["id"]))
        if next(witnesses, None) is None or next(witnesses, None) is None:
            continue
        variants = sorted(forms[slug], key=lambda v: (-sum(not c.isascii() for c in v[0]), v))
        prefix, label, head, named = variants[0]
        noun, guide, _ = _RULES[head]
        group, prior, intuition, check = _GUIDES[guide]
        aliases = {f"{pre}{suffix} {form}" for pre, *_ in variants
                   for suffix in (("", "'s") if named else ("",)) for form in _FORMS[head]}
        keys = {_key(alias) for alias in aliases}
        if keys & known:
            continue
        known.update(keys)
        out.append(dict(id=slug, kind="candidate", group=group, name=label + noun,
                        english=f"{prefix} {head}", terms=sorted(aliases),
                        intuition=intuition, check=check, requires=[prior] if prior else [],
                        links=sorted({links[k] for k in keys if k in links})))
    return out
