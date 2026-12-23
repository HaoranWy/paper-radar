"""Build a corpus-backed reading index without generating definitions or theorems."""

from __future__ import annotations

from collections import defaultdict
import re

from .core import READING_TYPES, norm


INFO, GAME, DECISION, AGENT = "信息论", "博弈论", "不确定性与决策", "智能体学习"

# Publish an entry only if a searchable paper contains one of its phrases.
# No bare acronyms. Prompts are reading aids, never claims about a paper.
LEXICON = (
    (INFO, "信道容量", "Channel capacity", (),
     "先找发送端、接收端和噪声模型。容量讨论在给定约束下可可靠传输的信息速率。",
     "论文对输入功率、带宽和允许的错误概率分别作了什么约束？"),
    (INFO, "交叉熵", "Cross entropy", (),
     "用一个分布给另一个分布产生的观测打分，关注观测结果的平均负对数概率。",
     "目标分布来自真实标签、教师模型还是经验频率？"),
    (INFO, "语义熵", "Semantic entropy", (),
     "按含义聚合候选回答，关注不同含义之间的概率分散程度。",
     "两条回答是否等义由谁判定，分组错误会如何影响估计？"),
    (INFO, "费舍尔信息", "Fisher information", (),
     "关注观测能为估计未知参数提供多少信息。先辨认所用的统计模型和参数。",
     "作者用的是理论期望、样本近似还是对角近似？"),
    (INFO, "信源编码", "Source coding", (),
     "在给定重构要求下，怎样用更少的符号描述数据？",
     "压缩率以什么为单位，接收端掌握哪些额外信息？"),
    (INFO, "联合信源信道编码", "Joint source-channel coding", (),
     "把数据压缩和应对信道噪声放在同一个编码问题中考虑。",
     "与分离编码方案比较时，两者的带宽和信噪比是否一致？"),
    (INFO, "f 散度", "f-divergence", ("f-divergences",),
     "一类借助凸函数比较概率分布差异的量。阅读时先找两个分布的角色。",
     "具体选了哪个凸函数，调换两个分布的顺序会怎样？"),
    (GAME, "零和博弈", "Zero-sum game", ("zero-sum games",),
     "各方收益之和固定为零，先把双方收益写到同一张表里。",
     "智能体能否观察对手的行动，求解时是否允许随机策略？"),
    (GAME, "主从博弈", "Stackelberg game", ("stackelberg games", "stackelberg equilibrium", "stackelberg equilibria"),
     "领导者先承诺策略，跟随者再作响应。行动顺序影响双方的选择。",
     "跟随者有多个最优响应时，论文如何选取？"),
    (GAME, "平均场博弈", "Mean field game", ("mean field games",),
     "用群体的分布描述大量参与者对单个决策者的影响。",
     "个体最优响应诱导出的群体分布是否与起初假设的一致？"),
    (GAME, "势博弈", "Potential game", ("potential games",),
     "通过公共势函数分析单个参与者改变策略时的收益变化。",
     "论文中势函数的变化与个体收益变化是数值相等还是仅方向一致？"),
    (GAME, "贝叶斯说服", "Bayesian persuasion", (),
     "信息发送者通过选择披露规则影响接收者根据观测作出的判断。",
     "接收者有哪些先验，发送者能否预先承诺披露规则？"),
    (GAME, "拥塞博弈", "Congestion game", ("congestion games",),
     "多个参与者选择共享资源，使用成本会随使用人数发生变化。",
     "单个参与者改换资源时会怎样改变其他参与者的成本？"),
    (DECISION, "贝叶斯优化", "Bayesian optimization", ("bayesian optimisation",),
     "用已有观测拟合目标函数，再决定下一次值得在哪里进行成本较高的评估。",
     "下一次评估如何权衡当前表现和未探索区域的不确定性？"),
    (DECISION, "汤普森采样", "Thompson sampling", (),
     "从后验分布抽取一组可能的参数，按这组参数选择行动。",
     "观察到奖励之后，作者怎样更新后验分布？"),
    (DECISION, "重要性采样", "Importance sampling", (),
     "给已采集的样本重新加权，用于估计另一个目标分布下的期望。",
     "采样分布是否覆盖目标分布，少数大权重是否主导结果？"),
    (DECISION, "分布外检测", "Out-of-distribution detection", ("out of distribution data detection",),
     "判断当前输入与已知数据分布是否有显著差异。",
     "设定检测阈值时能否接触到测试阶段的分布外样本？"),
    (DECISION, "分布鲁棒优化", "Distributionally robust optimization", ("distributionally robust optimisation",),
     "在指定的候选分布集合中考虑最不利的分布，再选择决策方案。",
     "候选分布集合如何构造，集合半径是否依赖测试数据？"),
    (DECISION, "置信上界", "Upper confidence bound", ("upper confidence bounds",),
     "把当前估计和表示不确定性的上偏余量结合起来，观察这个上界如何影响决策。",
     "余量依赖哪些观测，置信水平如何选择？"),
    (DECISION, "置信下界", "Lower confidence bound", ("lower confidence bounds",),
     "用估计值下方的置信界评估较保守的结果，先核对被估计的量是收益还是代价。",
     "下界用于筛除哪个候选，样本量不足时会怎样变化？"),
    (DECISION, "置信区间", "Confidence interval", ("confidence intervals",),
     "研究区间估计程序在重复抽样中覆盖目标参数的频率。",
     "作者实际估计哪个参数，数据是否满足所用区间的抽样假设？"),
    (DECISION, "极小极大遗憾", "Minimax regret", (),
     "关注在最不利环境中，相对参照策略的损失最小能做到多少。",
     "比较对象知道哪些环境信息，遗憾计算覆盖多少轮？"),
    (DECISION, "主动特征获取", "Active feature acquisition", (),
     "根据已经观察到的特征决定还要获取哪些信息，通常还需支付观测成本。",
     "在相同获取预算下，主动选择是否优于固定顺序？"),
    (DECISION, "最优传输", "Optimal transport", (),
     "研究如何在两个分布之间分配质量，使传输代价尽可能低。",
     "分布之间采用什么代价函数，改变代价会不会改变结论？"),
    (AGENT, "监督微调", "Supervised fine-tuning", ("supervised finetuning",),
     "用带有参考输出的样本继续训练已有模型，让它学习目标任务的输出方式。",
     "训练时用了哪些参考答案，评估样本与训练样本如何隔离？"),
    (AGENT, "奖励建模", "Reward modeling", ("reward modelling",),
     "用可观察的反馈拟合对行为或输出的评分，先找清楚评分对象和标注来源。",
     "奖励分数提高是否同时改善独立的任务指标？"),
    (AGENT, "束搜索", "Beam search", (),
     "每一步保留一组得分较高的候选序列，再从这些序列继续扩展。",
     "束宽如何确定，比较方法时解码的总预算是否相同？"),
    (AGENT, "检索增强生成", "Retrieval-augmented generation", (),
     "让模型在生成答案时参考外部检索结果，分别考察检索质量和回答是否有依据。",
     "给出正确资料后，模型能否区分资料中支持和不支持的说法？"),
    (AGENT, "离线强化学习", "Offline reinforcement learning", ("offline rl",),
     "利用已经收集好的交互数据学习策略，训练时无需为每次更新重新探索环境。",
     "新策略会选到数据中很少出现的动作吗，作者如何处理这类估计误差？"),
    (AGENT, "强化学习", "Reinforcement learning", (),
     "把问题拆成状态、动作与奖励，追踪当前行动怎样影响后续回报。",
     "训练奖励能否准确反映最终目标，评估时是否使用独立指标？"),
    (AGENT, "近端策略优化", "Proximal policy optimization", (),
     "观察新旧策略的变化幅度，以及训练时如何限制过大的策略更新。",
     "作者采用了概率比裁剪还是散度惩罚，阈值如何确定？"),
    (AGENT, "组相对策略优化", "Group relative policy optimization", (),
     "比较同一输入下多条候选输出的奖励，据此给策略更新提供相对信号。",
     "同组奖励全部相同时，训练代码如何处理这一组样本？"),
    (AGENT, "直接偏好优化", "Direct preference optimization", ("direct preference optimisation",),
     "通过偏好数据调整策略，让被偏好的输出相对另一个输出更有优势。",
     "成对样本来自同一输入吗，谁给出了偏好标签？"),
    (AGENT, "蒙特卡洛树搜索", "Monte Carlo tree search", (),
     "把后续动作展开为搜索树，利用多次模拟结果决定下一步重点探索的分支。",
     "每次扩展需要多少次模型或环境调用，比较方法的预算是否相同？"),
    (AGENT, "对比学习", "Contrastive learning", (),
     "利用样本之间的相似与差异学习表示，先检查怎样构造正负样本。",
     "语义相似的样本会不会被错误地作为负样本？"),
    (AGENT, "混合专家模型", "Mixture of experts", ("mixture of expert models",),
     "多个专家分担计算，由路由机制选择或组合专家的输出。",
     "论文报告的是全部参数还是每个样本实际激活的参数？"),
)

# Candidates are reading questions, not verified concepts. Restrict each
# technical head to meaningful modifiers; avoid fragments like "upper bound".
HEADS = {
    "regret": (DECISION, "遗憾", "作者选用了哪种参照策略，比较的是单轮还是累计表现？",
               {"dynamic": "动态", "bayesian": "贝叶斯", "counterfactual": "反事实",
                "cumulative": "累积", "swap": "交换", "internal": "内部", "policy": "策略"}),
    "equilibrium": (GAME, "均衡", "哪些参与方可以偏离策略，偏离时掌握什么信息？",
                    {"correlated": "相关", "subgame perfect": "子博弈精炼", "perfect bayesian": "完美贝叶斯"}),
    "game": (GAME, "博弈", "谁先行动，各方能看到哪些信息，收益怎样计算？",
             {"stochastic": "随机", "matrix": "矩阵", "evolutionary": "演化", "repeated": "重复",
              "dynamic": "动态", "bayesian": "贝叶斯"}),
    "sampling": (DECISION, "采样", "样本是从什么分布抽取的，抽样过程是否依赖历史结果？",
                 {"adaptive": "自适应", "posterior": "后验", "rejection": "拒绝", "diffusion tree": "扩散树"}),
    "stopping": (DECISION, "停止", "触发停止的信号是什么，它是否只依赖当时能获得的信息？",
                 {"adaptive": "自适应", "optional": "可选"}),
    "bound": (DECISION, "界", "被约束的量是什么，界在哪些假设和取值范围下成立？",
              {"generalization": "泛化", "perturbation": "扰动", "concentration": "集中", "minimax": "极小极大"}),
    "divergence": (INFO, "散度", "比较的对象是什么，调换顺序是否会改变数值？",
                   {"Rényi": "Rényi ", "Bregman": "布雷格曼", "Jensen–Shannon": "詹森–香农"}),
    "inequality": (DECISION, "不等式", "不等式两侧分别是什么，使用它需要满足哪些条件？",
                   {"variational": "变分", "concentration": "集中", "oracle": "预言机"}),
}
PLURALS = {"equilibrium": "equilibria", "game": "games", "bound": "bounds",
           "inequality": "inequalities", "divergence": "divergences"}
# Unknown eponyms require an explicit possessive, e.g. "Fano's inequality".
_NAMED = re.compile(r"\b([A-Z][a-zA-Z]{2,22})['’]s\s+(inequalit(?:y|ies)|bounds?|divergences?)\b")
# A new paper may spell out a previously unknown term before its acronym.
# Require exact initials and a technical head; the acronym alone never votes.
_DEFINED = re.compile(r"\b(" + "|".join([*HEADS, *PLURALS.values()]) + r")\s*\(([A-Z]{2,5})\)", re.I)
# Prefer Chinese labels for common expansions. Other names stay traceable
# to their actual spelling rather than conflating papers sharing an acronym.
_PREFIXES = {
    "bayesian nash": "贝叶斯纳什", "feedback nash": "反馈纳什", "generalized nash": "广义纳什",
    "markov perfect": "马尔可夫完美",
    "multiple importance": "多重重要性", "partially observable stochastic": "部分可观测随机",
    "verbalized": "语言化",
}
_SKIP_NAMES = {"Agent", "Model", "Method", "System", "Algorithm", "Paper", "Network", "Author"}


def _key(english):
    return "auto-" + norm(english).replace(" ", "-")


def _candidate(prefix, translated, head):
    group, noun, question, _ = HEADS[head]
    english = f"{prefix} {head}"
    aliases = [english]
    if head in PLURALS:
        aliases.append(f"{prefix} {PLURALS[head]}")
    return dict(id=_key(english), kind="candidate", name=translated + noun,
                english=english, terms=aliases, group=group,
                intuition=f"先在原文中定位 {english}，比较各篇论文使用这个词时的具体含义。",
                check=question)


def _entries(papers):
    for group, name, english, extra, intuition, check in LEXICON:
        yield dict(id=_key(english), kind="lexicon", name=name, english=english, group=group,
                   terms=[english, *extra], intuition=intuition, check=check)
    for head, (_, _, _, modifiers) in HEADS.items():
        for word, label in modifiers.items():
            yield _candidate(word[0].upper() + word[1:], label, head)
    singular = {plural: head for head, plural in PLURALS.items()}
    for p in papers:
        for field in ("title", "abstract"):
            text = p.get(field) or ""
            for name, suffix in _NAMED.findall(text):
                if name not in _SKIP_NAMES:
                    yield _candidate(name + "'s", name + " ", singular.get(suffix, suffix))
            for match in _DEFINED.finditer(text):
                tail, initials = match.groups()
                if not initials.isupper() or initials[-1] != tail[0].upper():
                    continue
                raw = text[max(0, match.start() - 100):match.start()]
                words = re.split(r"[\s‐‑–—-]+", raw.strip())[-(len(initials) - 1):]
                if not all(re.fullmatch("[A-Za-z]{2,26}", w) for w in words):
                    continue
                if "".join(w[0].upper() for w in words) != initials[:-1]:
                    continue
                head = singular.get(tail.lower(), tail.lower())
                prefix = " ".join(words).title()
                label = _PREFIXES.get(prefix.lower(), prefix + " ")
                if prefix.lower() == "pure nash" and head == "equilibrium":
                    continue  # Already explained under pure strategy equilibrium.
                if prefix.lower() in {"lower prediction", "lower predictive"} and head == "bound":
                    row = _candidate("Lower prediction", "预测下", head)
                    row["terms"].extend(["lower predictive bound", "lower predictive bounds"])
                    yield row
                else:
                    yield _candidate(prefix, label, head)


def discover_terms(papers: list[dict], theory: list[dict]) -> list[dict]:
    """Attach lookup IDs in 'emerging', leaving the textbook 'concepts' intact.

    'kind' distinguishes bilingual lookup entries (one paper) from possible
    concepts (two distinct IDs). Only visible academic documents vote.
    """
    academic = [p for p in papers if p.get("document_type") not in READING_TYPES | {"commentary"}]
    known = {norm(phrase) for t in theory for phrase in [t.get("english", ""), *t["terms"]]}
    ids = {t["id"] for t in theory}
    entries = {}
    index = defaultdict(list)
    for entry in _entries(academic):
        aliases = {norm(t) for t in entry["terms"]}
        key = entry["id"]
        if key in entries or key in ids or aliases & known:
            continue
        entries[key] = entry
        for phrase in aliases:
            index[phrase.rsplit(" ", 1)[-1]].append((key, f" {phrase} "))

    support = defaultdict(set)
    for p in academic:
        # Never synthesize a phrase from the end of the title and start of the abstract.
        words = f" {norm(p.get('title') or '')}  {norm(p.get('abstract') or '')} "
        hits = set()
        for head in index.keys() & set(words.split()):
            for key, phrase in index[head]:
                if phrase not in words:
                    continue
                # Coarse correlated equilibria are a different solution concept.
                if key == "auto-correlated-equilibrium" and phrase not in words.replace(" coarse" + phrase, " "):
                    continue
                hits.add(key)
                support[key].add(p["id"])
        p["emerging"] = sorted(hits)
    published = {key for key, voters in support.items()
                 if len(voters) >= (1 if entries[key]["kind"] == "lexicon" else 2)}
    for p in academic:
        p["emerging"] = [key for key in p["emerging"] if key in published]
    return [entries[key] for key in sorted(published)]
