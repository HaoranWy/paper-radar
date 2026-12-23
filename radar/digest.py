"""Sentence-level reading prompts. Never translate or infer an experimental finding."""
from __future__ import annotations

import re

from .core import READING_TYPES


# The label means only that the phrase occurs. The follow-up is a question,
# not a statement that a method was used or an assumption was satisfied.
_LENSES = (
    ("条件互信息", "conditional mutual information", "给定了哪个变量？固定它以后，额外观测还能提供多少信息？"),
    ("互信息", "mutual information", "互信息度量哪两个变量的依赖？估计时如何构造联合分布与边缘分布？"),
    ("信息瓶颈", "information bottleneck", "压缩的是哪部分信息？保留任务信息的约束如何体现？"),
    ("率失真", "rate distortion", "失真函数怎样定义？比较时通信速率是否相同？"),
    ("信道编码", "channel capacity|channel coding|finite blocklength|polar codes|error correcting codes",
     "信道模型、码长和允许的错误概率分别是什么？"),
    ("熵", "shannon entropy|entropy rate|relative entropy|structural entropy|conditional entropy",
     "熵是对哪个分布计算的？改变采样过程会怎样影响估计？"),
    ("夏普利值", "shapley value|shapley values", "参与者和联盟收益分别是什么？近似计算对贡献排序有多大影响？"),
    ("纳什均衡", "nash equilibrium|nash equilibria", "谁可以单方面改变策略？允许的最大偏离收益是多少？"),
    ("机制设计", "mechanism design|incentive compatibility|incentive compatible|auction theory",
     "哪些信息只有参与者自己知道？偏离规则能得到什么收益？"),
    ("主从博弈", "stackelberg|stackelberg game", "谁先承诺策略？后行动者能观察到哪些信息？"),
    ("粗相关均衡", "coarse correlated equilibrium|coarse correlated equilibria", "允许玩家在获得行动建议前还是之后决定是否偏离？"),
    ("相关均衡", "correlated equilibrium|correlated equilibria", "玩家何时能看到行动建议？允许哪些偏离策略？"),
    ("无悔学习", "no regret|external regret|minimax regret|regret minimization", "遗憾相对哪类策略计算？保证针对单轮还是时间平均？"),
    ("博弈策略", "cooperative game|cooperative games|stochastic games|zero sum games|zero sum game|game theory|game theoretic|mean field games",
     "玩家分别观察到什么？每一方的收益由哪些行动决定？"),
    ("多臂老虎机", "multi armed bandits|multi armed bandit|best arm identification", "目标是降低探索期间的损失，还是最终选出最优方案？"),
    ("保形预测", "conformal prediction|split conformal|conformal inference|conformal calibration", "覆盖率保证针对总体还是子群？校准样本与测试样本在哪些条件下可交换？"),
    ("不确定性量化", "uncertainty quantification|predictive uncertainty|uncertainty estimation|uncertainty aware",
     "不确定性来自数据噪声还是模型知识不足？作者如何检验估计可靠性？"),
    ("置信度校准", "confidence calibration|calibration error|expected calibration error|miscalibration|well calibrated",
     "对同一置信度区间的预测，实际正确率与报告值相差多少？"),
    ("校准", "calibration|recalibration", "校准针对什么量？用于校准和最终检验的数据是否分开？"),
    ("停止决策", "optimal stopping|stopping rule|adaptive stopping|sequential testing|confidence sequence",
     "每步允许看到哪些信息？继续计算的预期收益怎样与额外成本比较？"),
    ("信息价值", "value of information|value of computation", "获得新信息前后，最优决策发生了什么变化？获取信息的成本是多少？"),
    ("自进化", "self evolving|self improvement|self improving|self evolution|agent evolution|safe policy improvement",
     "更新的是策略、提示还是工具？如何检查新版本在旧任务上是否退步？"),
    ("多智能体", "multiagent|multi agent|agent collaboration|agent coordination|agent teams",
     "各智能体能共享哪些信息？比较时是否控制了总调用次数和通信成本？"),
    ("工具调用", "tool use|tool calling|function calling|tool augmented|tools use", "怎样区分工具选择错误、参数错误和执行失败？"),
    ("推理预算", "test time scaling|inference time scaling|reasoning budget|reasoning tokens|compute budget|adaptive computation|budget aware",
     "同等令牌数、推理时间或成本下，结论是否保留？"),
    ("强化学习", "reinforcement learning|policy optimization|reward modeling|rlvr", "奖励在什么时候给出？它与最终任务的评价指标是否一致？"),
    ("视觉语言动作模型", "vision language action", "测试是否包含新场景、新指令或未见过的动作组合？"),
    ("机器人学习", "robot learning|embodied agents|embodied agent|robot manipulation", "训练和执行阶段使用的传感信息有何差异？"),
    ("自动化科研", "ai for science|scientific discovery|autonomous discovery|ai scientist|autonomous research|research agents",
     "候选发现由谁独立验证？怎样排除重复已有结论？"),
    ("智能体", "agentic|llm agents|llm agent|ai agents|ai agent|language agents|language agent|autonomous agents|agent reliability",
     "每步决策获得什么反馈？失败发生在规划、执行还是结果核验阶段？"),
    ("因果推断", "causal inference|causal effects|causality|causal model|causal representation|average treatment effect",
     "哪些变量可以观测？识别因果关系需要排除哪些混杂因素？"),
    ("主动特征获取", "active feature acquisition", "获取一项特征的代价有多高？何时停止获取并作预测？"),
    ("置信区间", "confidence intervals|confidence interval", "区间覆盖的目标量是什么？缩短区间后是否仍有覆盖保证？"),
    ("分布偏移", "distribution shift|distribution shifts", "训练与测试的分布在哪些变量上不同？保证能容许多大的变化？"),
    ("模型剪枝", "pruning", "相同剪枝比例下与哪些方法比较？推理成本和任务表现怎样变化？"),
    ("候选筛选", "candidate selection|pairwise comparisons", "可用多少次比较或评估？最终选错候选的概率如何估计？"),
    ("信息论", "information theory|information theoretic", "随机变量分别代表什么？哪些假设决定了界的适用范围？"),
)

_EXTRA = {
    "混合专家模型": "mixture of experts|moe", "脉冲神经网络": "spiking neural networks|snns",
    "输入熵": "input entropy", "回声状态网络": "echo state networks|echo state network",
    "联邦标签分布学习": "federated label distribution learning", "标签分布学习": "label distribution learning",
    "超声计算机断层成像": "ultrasound computed tomography", "储备池计算": "reservoir computing",
    "生成模型": "generative models|generative model", "分布外检测": "out of distribution detection|ood detection",
    "视觉语言模型": "vision language models|vision language model",
    "模型压缩": "model compression|post training quantization", "泛化误差": "generalization error|generalization bounds",
    "风险控制": "risk control", "熵估计": "entropy estimation", "熵正则化": "entropy regularization",
    "基于人类反馈的强化学习": "rlhf|reinforcement learning from human feedback",
    "不确定性": "uncertainty|uncertainties", "假设检验": "hypothesis testing",
    "束搜索": "beam search", "图像分割": "image segmentation", "扩散模型": "diffusion models|diffusion model",
    "多模态交互": "multimodal interaction|multimodal interactions", "异常检测": "anomaly detection",
    "时间序列": "time series", "多面体博弈": "polyhedral games", "马尔可夫博弈": "markov game|markov games",
    "分布式学习": "distributed learning", "联邦学习": "federated learning", "混合策略": "mixed strategies|mixed strategy",
    "隐变量模型": "latent variable model|latent variable models", "组合优化": "combinatorial optimization",
    "模仿学习": "imitation learning", "动态定价": "dynamic pricing", "泛化能力": "generalization",
    "检验器": "verifier|verifiers", "策略迭代": "policy iteration", "推理时计算": "test time compute|inference time compute",
    "最优传输": "optimal transport", "序贯决策": "sequential decision making", "目标导航": "object goal navigation",
    "大语言模型": "large language models|large language model|llms|llm", "代码生成": "code generation",
    "模型对齐": "alignment with human preferences|preference alignment|model alignment", "检索增强生成": "retrieval augmented generation",
    "蒙特卡洛采样": "monte carlo sampling", "知识蒸馏": "knowledge distillation", "监督微调": "supervised fine tuning",
    "消融实验": "ablation studies|ablation study", "对比学习": "contrastive learning",
    "上界": "upper bound|upper bounds", "下界": "lower bound|lower bounds", "收敛性": "convergence",
    "信息增益": "information gain", "通信开销": "communication cost|communication costs",
    "查询复杂度": "query complexity", "样本复杂度": "sample complexity",
}
_METRICS = {
    "准确率": "accuracy|accuracies", "成功率": "success rate|success rates", "召回率": "recall",
    "覆盖率": "coverage probability|coverage rate", "困惑度": "perplexity", "校准误差": "calibration error",
    "推理成本": "inference cost|inference costs", "延迟": "latency", "能耗": "energy cost|energy consumption",
    "F1": "f1|f1 score", "AUROC": "auroc", "平均绝对误差": "mean absolute error",
}
_CHECKS = {name: question for name, _, question in _LENSES}
_VOCAB = {**{name: variants for name, variants, _ in _LENSES}, **_EXTRA, **_METRICS}
_LABELS = {phrase: name for name, variants in _VOCAB.items() for phrase in variants.split("|")}
_PHRASES = re.compile(r"\b(?:" + "|".join(sorted(_LABELS, key=len, reverse=True)) + r")\b")
_SPACE = re.compile(r"[\s‐‑–—-]+")


def _labels(sentence: str) -> list[str]:
    text = _SPACE.sub(" ", sentence.casefold())
    labels = [_LABELS[m[0]] for m in _PHRASES.finditer(text)]
    if re.search(r"[\u4e00-\u9fff]", sentence):
        labels.extend(k for k in _VOCAB if len(k) >= 3 and k in sentence)
    return list(dict.fromkeys(labels))


# Split only at plausible sentence boundaries. Preserve the original string
# (including symbols, digits and negations) for the reader's evidence links.
_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"“(])|(?<=[。！？])\s*")
_ABBREV = re.compile(r"\b(?:e\.g|i\.e|et al|fig|eq|vs|dr|prof|[A-Z])\.$", re.I)
_QUESTION = re.compile(
    r"\bwe (?:also |then |further )?(?:study|examine|investigate|analy[sz]e|ask|explore|consider|revisit|address)\b|"
    r"\b(?:question|open problem|challeng(?:e|es|ing)|limitations?|suffers? from|struggle to|underexplored|unclear)\b|"
    r"(?:本文|我们)(?:分析|研究|探讨)|[?？]$", re.I)
_METHOD = re.compile(
    r"\b(?:we (?:also |further |first |then |therefore )?|(?:this paper|this study|this work) )"
    r"(?:propose|introduce|present|develop|design|formulate|construct|define|derive|build|model|apply|use|train|adopt|provide|"
    r"frame|give|extend|leverage|implement|combine|establish|create|transform|reformulate|generalize|integrate|evaluate)s?\b"
    r"|(?:本文|我们)(?:提出|设计|引入|采用|构建|定义|推导)", re.I)
_RESULT = re.compile(
    r"\b(?:we (?:also |further |empirically |theoretically )?(?:show|prove|demonstrate|observe|find|obtain|establish|achieve|report|validate)|"
    r"(?:our |experimental |empirical |numerical )(?:results?|experiments?|evaluations?|analys[ei]s) (?:further |also )?"
    r"(?:show|demonstrate|indicate|reveal|suggest|confirm|validate)s?|"
    r"experiments? (?:on|across) [^.!?]{1,100} (?:show|demonstrate|reveal|confirm)s?|"
    r"our (?:method|model|approach|framework|algorithm|system|policy) "
    r"(?:achieves?|outperforms?|improves?|reduces?|increases?|fails?|does not|cannot|matches?))\b"
    r"|(?:我们(?:发现|证明|表明|观察到)|实验(?:结果)?(?:表明|显示))", re.I)
_CONTEXT = re.compile(
    r"\b(?:prior|previous|earlier|future|existing|related) (?:work|studies|research|experiments?|results?)\b|"
    r"\b(?:we (?:will|plan to|aim to|intend to|hope to)|future work|will be|et al\.)|未来工作|已有研究|我们将", re.I)
_THEORY = re.compile(r"\b(?:prove|theorem|sufficient condition|necessary condition|upper bound|lower bound|provably|theoretically)\b|证明|定理", re.I)
_LIMIT = re.compile(r"\b(?:not|no|never|cannot|fails?|failed|neither|without|unable|doesn't|didn't|worse|insufficient)\b|未能|无法|并不", re.I)
_VALUE = re.compile(r"(?<!\w)[+-]?\d+(?:\.\d+)?(?:\\?%| percentage points?\b|×)")
_NAME = re.compile(r"(?i:\b(?:propose|introduce|present|develop|called|named)\s+)([A-Z][\w-]{1,31})(?=[,:]|\s+(?:for|to|that|which)\b)")
_CODE = re.compile(r"\b(?:code|dataset|implementation|model weights) (?:is|are|will be) available\b", re.I)


def _sentences(abstract: str):
    start = 0
    for boundary in _END.finditer(abstract):
        piece = abstract[start:boundary.start()].strip()
        if _ABBREV.search(piece):
            continue
        if piece:
            yield piece
        start = boundary.end()
    tail = abstract[start:].strip()
    if tail:
        yield tail


_INTRO = re.compile(r"\b(?:we (?:also |further |first |then )?|this (?:paper|work) )"
                    r"(proposes?|introduces?|presents?|develops?|designs?|constructs?)\b", re.I)
_ARTIFACTS = {
    "framework": "框架", "algorithm": "算法", "model": "模型", "method": "方法", "strategy": "策略",
    "estimator": "估计量", "dataset": "数据集", "benchmark": "评测基准", "protocol": "协议",
    "approach": "方案", "architecture": "架构", "module": "模块", "procedure": "流程", "loss": "损失函数",
}
_ARTIFACT = re.compile(r"\b(" + "|".join(_ARTIFACTS) + r")\b", re.I)
_SHORT = re.compile(r"\(([A-Z][A-Za-z0-9-]{1,21})\)")
_BOUND = re.compile(r"\bwe (?:also |further )?(?:prove|derive|obtain|establish|provide|give|show) "
                    r"(?:an? |the )?(?:new |tight |theoretical |matching |finite sample |nonasymptotic )*"
                    r"(upper|lower) bounds?\b", re.I)
_CHANGE = re.compile(r"\b(?:our (?:method|model|approach|framework|algorithm|system|policy)|we)\s+"
                      r"(increases?|improves?|reduces?|decreases?) (?:the )?(accuracy|success rate|inference cost|latency|perplexity) "
                      r"(by|to) (\d+(?:\.\d+)?(?:\\?%| percentage points?\b))", re.I)
_CAVEAT = re.compile(r"\b(?:may|might|can|could|would|should|if|under|unless|only|except|but|assuming|whether|hypothesis)\b", re.I)


def _introduced(quote: str) -> str:
    intro = _INTRO.search(quote)
    if not intro:
        return ""
    tail = quote[intro.end():].strip().split(",")[0]
    named = _NAME.search(quote, intro.start())
    if named and named[1] not in {"The", "An", "Our", "We", "This"}:
        return f"作者提出了 {named[1]}。"
    artifact = _ARTIFACT.search(tail)
    if not artifact:
        return ""
    # Avoid attributing the name of a dataset/model used *by* the method to the method itself.
    name = _SHORT.search(tail)
    if name and not re.search(r"\b(for|with|using|of|based on)\b", tail[:name.start()], re.I):
        return f"作者介绍了{_ARTIFACTS[artifact[1].lower()]} {name[1]}。"
    return f"作者介绍了一种{_ARTIFACTS[artifact[1].lower()]}。"


def _prompt(kind: str, quote: str, labels: list[str], focus: str) -> str:
    refs = "、".join(labels[:2])
    if kind == "背景":
        return f"摘要提到{refs}。先分清哪些属于已有工作，哪些是本文要解决的问题。"
    if kind == "问题":
        return f"原句涉及{refs}。作者把研究范围限定在哪些条件下？"
    if kind == "方法":
        intro = _introduced(quote)
        if len(labels) > 1:
            return intro + f"原句提到{refs}，请核对它们在方案中的作用。"
        if refs:
            return intro + f"原句中的{refs}用于哪一步？"
        return intro + f"围绕{focus}，这一步改变了哪些输入、规则或约束？"
    if _LIMIT.search(quote):
        return f"此句含否定或限制词。关于{refs or focus}，它具体排除了哪些情形？"
    bound = _BOUND.search(quote)
    if bound:
        direction = "上界" if bound[1].lower() == "upper" else "下界"
        return f"作者给出了{direction}。核对它约束的量及成立所需的假设。"
    if _THEORY.search(quote):
        return "作者在此讨论理论结论。哪些是假设，哪些是命题所保证的性质？"
    change = _CHANGE.search(quote)
    if change and not _CAVEAT.search(quote):
        change_word = "下降" if change[1].lower().startswith(("reduc", "decreas")) else "提高"
        target = "至" if change[3].lower() == "to" else "了"
        value = change[4].replace("\\%", "%").replace(" percentage points", " 个百分点").replace(" percentage point", " 个百分点")
        return f"作者报告{_LABELS[change[2].lower()]}{change_word}{target} {value}。比较对象与测试条件是什么？"
    numbers = [v.replace("\\%", "%") for v in _VALUE.findall(quote)[:2]]
    metrics = "、".join(l for l in labels if l in _METRICS)
    if numbers:
        return f"原句给出的数值有 {'、'.join(numbers)}。核对{metrics or '各数值'}的参照基准和统计口径。"
    if metrics:
        return f"原句涉及{metrics}。对照相同设置下的基线数值。"
    return f"作者对{refs or focus}报告了什么现象？在哪些条件下成立？"


def make_digest(p: dict) -> dict | None:
    """Build at most one exact excerpt per role; an absent role is not filled in."""
    if p.get("document_type") in READING_TYPES | {"commentary"}:
        return None
    abstract = (p.get("abstract") or "").strip()
    if len(abstract) < 25:
        return None
    candidates = {}
    for i, quote in enumerate(_sentences(abstract)):
        if len(quote) < 12 or len(quote) > 850 or _CODE.search(quote) or _CONTEXT.search(quote):
            continue
        labels = _labels(quote)
        if _RESULT.search(quote) or _BOUND.search(quote):
            kind = "结果"
            score = 4 * bool(_THEORY.search(quote)) + 3 * bool(_VALUE.search(quote)) + bool(labels)
        elif _METHOD.search(quote):
            kind = "方法"
            score = 3 * bool(_NAME.search(quote)) + 2 * bool(_INTRO.search(quote)) + bool(labels)
        elif labels and _QUESTION.search(quote):
            kind = "问题"
            score = -i
        elif labels:
            kind = "背景"
            score = 3 * any(k in _CHECKS for k in labels) - i
        else:
            continue
        if kind not in candidates or score > candidates[kind][0]:
            candidates[kind] = (score, quote, labels)
    if not ({"方法", "结果"} & candidates.keys()):
        return None
    context = "问题" if "问题" in candidates else "背景"
    roles = [kind for kind in (context, "方法", "结果") if kind in candidates]
    terms = _labels(p.get("title") or "")
    for kind in roles:
        terms.extend(candidates[kind][2])
    terms = list(dict.fromkeys(terms))
    if not terms:
        return None
    focus = "、".join(terms[:2])
    if "方法" in candidates:
        name = _NAME.search(candidates["方法"][1])
        if name and name[1] not in {"The", "An", "Our", "We", "This"}:
            focus = name[1] + " · " + focus
    rows = []
    for kind in roles:
        _, quote, labels = candidates[kind]
        rows.append(dict(kind=kind, text=_prompt(kind, quote, labels, focus), quote=quote, field="abstract"))
    lens = next((key for key in terms if key in _CHECKS), None)
    check = _CHECKS.get(lens) or f"把{terms[0]}的评价条件列出来，哪些变量在比较中保持不变？"
    return dict(focus=focus, rows=rows, check=check)
