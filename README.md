# 论文雷达 · Paper Radar

[论文](https://haoranwy.github.io/paper-radar/) · [研究热点](https://haoranwy.github.io/paper-radar/#trends) · [顶级公司的研究报告](https://haoranwy.github.io/paper-radar/#reports) · [顶级大牛的博客](https://haoranwy.github.io/paper-radar/#blogs)

每日自动更新，关注智能体、自进化、不确定性量化、可靠停止、推理预算与 AI for Science。三个入口独立筛选，收藏夹支持跨分类查看和导出。

## 研究热点

首页并排显示「大模型与 Agent」「信息论」「博弈论」，默认比较两个相邻的 7 天，也可切换为 14 天。点击专题可查看当期论文、来源原文和摘要。每个方向默认展示前三项，点击“展开全部”查看其余专题。

- 每次构建使用当前网页论文的标题和摘要，按 `radar/trends.py` 的专题词组和别名匹配。大模型与 Agent 专题需要同时命中相应的上下文词。此过程不调用大模型、向量服务或外部打分接口。
- 按预印本和正式发表日期中较早的确切日期统计。只精确到年或月、日期不明、当天尚未结束、未来日期的记录不参与计数。最近采集结束前 7 个完整 UTC 日内有论文的最后一天为榜单截止日，页面显示实际起止日期。没有近期数据时暂停出榜。
- 已合并的同一论文在每个专题内只计一次，可以跨专题。报告和博客不计入。仅展示本期至少 2 篇的专题，按本期篇数降序，同量时增量大的优先。“较上期”是两期篇数之差。只反映本站覆盖范围内的发文量，来源回填、收录延迟和关键词选择均会影响结果。
- `config.yaml` 中新增信息论、博弈论的采集词和筛选标签。arXiv 对相关查询额外覆盖 cs.IT、math.IT 或 cs.GT，单独回看 30 天再按批次增量更新。OpenReview 读取全会集时匹配新主题，限流降级到关键词搜索时保留原有轮询范围。

## 交叉研究与趋势演化

[交叉热点](https://haoranwy.github.io/paper-radar/#cross) · [趋势演化图](https://haoranwy.github.io/paper-radar/#evolution) · [理论知识体系](https://haoranwy.github.io/paper-radar/#theory) · [数学基础](https://haoranwy.github.io/paper-radar/#math) · [精读与笔记](https://haoranwy.github.io/paper-radar/#reading)

- `radar/insights.py` 每次构建对可检索的论文匹配 3 个方向、18 个专题和 5 个交叉方向。LLM Agent 同时要求语言模型词及智能体或工具使用词。Agent × 信息论、Agent × 博弈论、Agent × 不确定性量化均基于这一条件。多智能体 × 机制设计、自进化 × 最优停止可跨语言模型以外的领域。共现只提供阅读线索，是否真正结合了两种方法还需查原文。
- 默认看 90 天，也可选 7 天、30 天。每柱分别覆盖 6 天、1 天、2 天。点击柱形筛选论文，再点一次恢复。篇数和占比都按合并后的论文首发日期统计，占比分母是同一时间段内有确切首发日的可检索论文总量。网页条数上限、历史覆盖范围和来源回填都会影响走势。首屏先显示构建时统计的完整图表，论文列表在全部分片加载完成后才完整。
- 走势用窗口前后等长两段的占比比较，7 天时各取 3 天。后一段高于前一段的 1.25 倍为升温，低于 0.8 倍为降温，其余两段占比都达到 1% 为持续热门，否则为平稳。两段命中合计少于 6 篇或任一段有记录的天数不到一半时不判断走势。这些是浏览用的经验规则。
- “精确筛选”提供模型置信度、条件互信息和智能体快速定位。可限定主搜索框的搜索范围、同时包含多个词组和排除词组。附加研究方向与下方主题取交集，可自行组合方向。搜索条件只影响列表和导出。

## 理论学习与精读

[每日中文导读](https://haoranwy.github.io/paper-radar/#reading) 和 [理论知识体系](https://haoranwy.github.io/paper-radar/#theory) 随每天的采集自动重建，无需模型、推理服务或额外密钥。运行 `python run.py --build-only` 也可以直接用现有档案重算。

- **按首次收录日阅读**。每日导读按 `first_seen_at` 归档，使用站点时区（默认北京时间）。同一篇论文再次更新会重新提取导读，保留原来的收录日。首次收录日可能晚于发表日。可以切换历史日期或全部日期，最近一天没有新导读时会标出最近有导读的日期。导读与概念统计限于网页可检索的论文，不纳入报告和博客。超过网页条数上限的旧记录可能退出列表。
- **核对原文**。`radar/digest.py` 按英文短语、作者陈述和句式规则提取问题或背景、方法和结果，并给出中文阅读提示与核对问题。每条提示均保留原句位置，支持展开和定位。中文提示不能代替逐句翻译或人工审稿。缺少摘要、没有命中主题或无法提取方法和结果中的任一类时，保留原文入口。缺失的栏目不会凭空补齐。
- **跟踪理论更新**。`radar/learning.py` 每次重算新收录数量、最近示例、相关论文和最近 30 天共同出现的概念。点击共同出现的概念可筛选同时提到两者的论文。共现只说明标题或摘要中出现了这些术语。
- **区分知识来源**。`web/theory.json` 维护 19 个核心概念的公式、定理条件、应用、原始参考和自测。它们的论文例子与关联会自动更新。`radar/emerging.py` 从有论文支持的双语词表中加载扩展概念，并识别专业词组、具名不等式和给出全称的缩写。新的候选术语至少需要两篇不同论文匹配完整短语，单独的缩写不计。候选项只给出出处和阅读问题，公式、定理和测验继续人工维护。
- **精读与对照**。原来的 3 组、6 篇精选导读及配对自测保留在“精选导读”标签。仅在 `web/guides.json` 的条目 ID 和摘要原句仍吻合时采用该导读，原句改变后重新按当前摘要提取。超出检索上限的精选示例可从归档单独引用，不计入统计。任意两篇可加入对照，检查方法、结果和导读的差异。
- 收藏、已读状态和笔记按浏览器保存。切换设备或清理浏览器前，可从“精读笔记”导出 Markdown。存储受限时只保留在当前页面。对照选择与自测回答仅本次打开页面有效。

## 数学基础与推导

[按研究问题学习](https://haoranwy.github.io/paper-radar/#math) 提供七条路径，覆盖概率与统计、线性代数与优化、信息与序贯决策三个方向。每节有公式与符号、成立条件、分步推导、可调参数的智能体算例、论文核查问题和教材出处。可从中文导读进入相应专题，再点“继续读这篇论文”返回。

- 想看测试样本量与误差界的关系，打开 [Hoeffding 不等式](https://haoranwy.github.io/paper-radar/#math/hoeffding)。如果根据观察结果提前停止，还需另行核对停时条件。
- 想判断是否值得继续调用工具，打开 [贝尔曼最优方程](https://haoranwy.github.io/paper-radar/#math/bellman)，调整成本并比较两个动作。算例中的数字均为教学设定。
- 阅读多智能体论文时，可从 [极小极大定理](https://haoranwy.github.io/paper-radar/#math/minimax) 进入纳什均衡，核对零和与随机策略等前提。

`radar/mathematics.py` 在每次构建时重新索引当前可检索论文，不需要大模型、向量库或额外 API。按标题优先、摘要其次保留每篇每节的第一个完整英文术语及其位置。匹配允许常见连字符、空格和大小写差异，可能遗漏其他写法，也可能命中仅作为背景的术语。页面高亮原文供核查，不能由此推断作者使用了某条定理。

“从论文发现”支持中英文搜索、按方向浏览、按日期回看。课程和候选术语分开标注。

- 18 节基础课始终开放。另有 10 节带出处的扩展课，只有论文标题或摘要命中对应术语才开放，例如[重要性采样](https://haoranwy.github.io/paper-radar/#math/importance-sampling)。公式、推导和条件来自 `web/math-*.json` 中的教学内容，交互算例在浏览器本地计算。
- `radar/math_discovery.py` 识别新的数学专名和术语结构，包含具名定理、不等式、散度、分布、矩阵、优化等。至少有两篇不同标题的论文支持后加入候选目录，同时排除重复 ID、相同长摘要和高度相似的版本。比如[镜像下降法](https://haoranwy.github.io/paper-radar/#math/math-mirror-descent)展示原文、前置知识、阅读问题和同篇提及的其他数学术语。开放发现不要求预先为每个新名词写课程，候选项不会从摘要推断公式或证明。
- 发现范围覆盖符合筛选条件的历史归档。到达收录条件的日期按支持论文的首次收录日期和站点时区推算，回填或更正记录时可能变化。仅有旧知识点的新增论文会更新提及数，新知识点数量允许为零。超过网页列表上限的旧论文保留可核对的原文片段和来源链接。
- “当日提及”取最近一个有论文首次收录的站点日期。“建议补读”排除同节已命中的记录。页面论文统计只覆盖当前可检索论文，全站总数按论文去重，不计入报告、博客和评论。关联只表明文字共现，术语可能有歧义或漏检。

## 公司报告与个人博客

- **公司报告**涵盖 OpenAI、Anthropic、Google DeepMind、Google Research、Microsoft Research、Apple Machine Learning Research、Amazon Science、DeepSeek 和月之暗面 Kimi。来源包括官方研究索引、技术报告、模型卡和团队研究文章。混合新闻源会按栏目、路径或标题筛选。
- **个人博客**涵盖 Lilian Weng、Andrej Karpathy、Shunyu Yao、Jason Wei、Sebastian Raschka、Nathan Lambert、Chip Huyen、Eugene Yan、Hamel Husain、Tim Dettmers、Sebastian Ruder 和 Sander Dieleman。名单为人工选取，按作者原始订阅源更新。
- 在 `config.yaml` 的 `sources.company_reports` 和 `sources.expert_blogs` 中管理来源。RSS 或 Atom 只需配置 `name` 和 `url`。可用 `path_prefix`、`categories`、`title_pattern`、`exclude_title` 筛选内容，用 `extra_hosts` 允许其他原文域名。HTML 目录依照 robots.txt 访问，按 `layout` 选择解析器。禁用某个来源可设置 `enabled: false`，原有归档仍保留。
- 每个订阅或目录默认选取最近 24 条符合条件的记录，可用 `limit` 调整。低频博客保留旧文的真实日期。每条记录按内容类型和原文网址去重，只保存公开元数据及简短节选。每日重读最新列表，不保证回填所有历史文章。新分类按来源日期排序，只有更新日期时标明“更新于”。
- 公司报告与博客的 `document_type` 分别为 `company_report`、`expert_blog`，状态为 `posted`。两类记录独立于论文录用状态，均可按研究主题筛选。`topics[].reading_terms` 只补充这两类的匹配词。论文仍按原有的最低匹配分筛选，网页最多展示 12,000 篇论文，报告和博客分别另有 500 条名额，可通过 `site.max_per_reading_section` 调整。

## 先看页面

直接打开根目录的 `preview.html`。这是单文件离线预览；部分浏览器或企业管理策略可能阻止本地脚本，此时按下面方法启动本地 HTTP 服务。

预览包含 6 篇论文、3 篇公司研究报告和 3 篇个人博客样例。预览中的简短中文导读是人工整理，生产采集保留来源摘要，不会自动翻译。`data/preview.json` 不会被每日生产任务导入。

## 本地运行

要求 Python 3.11 或更新版本。测试环境为 Python 3.13；GitHub 工作流配置为 Python 3.12。

```bash
cd paper-radar
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v

# 无需联网，生成离线样例网页
python run.py --preview
python -m http.server 8080 --bind 127.0.0.1 --directory site
```

然后打开 `http://127.0.0.1:8080`。Windows PowerShell 的环境激活命令改为 `.\.venv\Scripts\Activate.ps1`。

真实采集时，在另一个终端中运行：

```bash
source .venv/bin/activate
# 可选：Crossref polite pool 使用真实联系邮箱；不是 API 密钥。
export CROSSREF_MAILTO="your-email@example.com"
python run.py
```

论文按现有 ID 的前两个十六进制字符存入 `data/papers/00.jsonl` 至 `ff.jsonl`，每行保存一篇完整论文。每个来源处理完后，仅写入发生变化的分片，并将 `data/state.json` 的来源水位、详情缓存与 `data/manifest.json` 一起保存。建站时会核对分片数量、论文 ID、别名、条数和 SHA-256，再生成 `site/index.html`、`site/parts/` 和 `site/papers.json`。

正式首页直接包含统计、首批论文和热点榜数据。其余记录通过同站点的 JSON 分片分批载入，缺失分片可以单独重试。载入期间只检索已载入的内容，完整载入后可导出。禁用脚本时仍能直接打开首批论文的原文。部署时请发布整个 `site/` 目录，离线样例 `preview.html` 仍可单文件打开。

已有单文件归档可运行 `python run.py --migrate-archive` 离线转换和校验。首次 Actions 迁移单独发布这个快照，下次定时或手动运行恢复采集。切换后 `data/store.json` 是冻结的迁移基线，每日更新写入分片。需要用旧版程序时，先运行 `python run.py --export-v1 ../paper-radar-v1`，在指定的新目录得到最新的完整 `store.json` 和同版 `state.json`。网页端不会跨域直接抓论文，也不会因浏览器关闭而中断服务器上的任务。

单独调试某类来源：

```bash
python run.py --source arxiv
python run.py --source Science
python run.py --source ICLR.cc
python run.py --source 公司报告 --source 专家博客
python run.py --source "Lilian Weng"
python run.py --build-only
```

返回码 1 表示至少一个来源失败，其他来源的数据和此前记录仍保留；返回码 2 表示未选中来源。未公开会集、初次详情回填未完成等情况会显示专门状态。

## 发布到 GitHub Pages

这里会创建公开可访问的网站，默认仓库也可设为公开。`data/` 中的论文元数据、研究关键词和核验配置会随仓库公开；不要放未公开手稿、账户凭据或个人敏感材料。是否使用私有仓库及对应 Pages 能力，应以你的 GitHub 计划与组织设置为准。

1. 创建你授权发布的仓库，默认分支使用 `main`，上传项目文件；务必包含隐藏目录 `.github/workflows/`。
2. 在 **Settings → Pages → Build and deployment → Source** 选择 **GitHub Actions**。
3. 确认仓库允许 Actions 运行，以及工作流具有写入 `contents` 和部署 Pages 的权限；组织限制或受保护分支可能阻止机器人保存数据。
4. 可在 **Settings → Secrets and variables → Actions** 添加 `CROSSREF_MAILTO`，值为真实联系邮箱。不需要付费大模型 API Key。
5. 进入 **Actions → Daily Paper Radar → Run workflow** 手动运行一次，检查每个来源日志。Pages 部署步骤会返回实际网址；不要在成功前把示例域名当作已部署地址。

默认每天 **北京时间 08:17** 运行，位置在 `.github/workflows/daily.yml`：

```yaml
schedule:
  - cron: '17 0 * * *'  # UTC 00:17，即北京时间 08:17
```

`config.yaml` 中的 `site.timezone` 只影响网页显示；要改运行时间，请修改工作流中的 UTC cron 表达式。这是配置，不是当前已启用的任务。

GitHub 官方明确说明：定时工作流可能延迟，繁忙时可能被丢弃；公共仓库长期无活动时也可能停用计划任务。不要把它当作保证准点的调度服务。本项目每天保存运行状态，有持续仓库写入，但仍需要关注任务失败通知和页面的陈旧提示。相关官方说明：
- https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule
- https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages

工作流使用独立 build、deploy 和 source-health 作业，先从正式档案重建网页，网页构建和发布不导入预览数据。它会在部署后报告采集失败，因此网页可保留旧记录并呈现失败来源，而不是直接消失。

## 已配置的来源与边界

| 来源 | 采集方式 | 默认范围与边界 |
|---|---|---|
| arXiv | 官方 Atom API | cs.AI / cs.CL / cs.LG / stat.ML / cs.CV / cs.RO，理论方向另含 cs.IT / math.IT / cs.GT，按主题查询、最近修改时间排序，单连接且请求间隔至少 10 秒 |
| Nature 系列 | 官方 RSS + Crossref 增量 | Nature、Nature Machine Intelligence、Nature Computational Science、Nature Communications |
| Science 系列 | 官方 RSS + Crossref 增量 | Science、Science Advances、Science Robotics |
| OpenReview | API v2 公共已录用集合 | ICLR、ICML、NeurIPS；当前年和前一年，**只接受精确匹配的正式 venueid**，不把公开投稿当录用 |
| PMLR | 官方卷索引与论文详情 | ICML、AISTATS、UAI、COLT 的当前年卷；自动发现卷号，不把固定卷号套到未来年份 |
| ACL Anthology | 官方仓库批量 XML | ACL、EMNLP、NAACL 当前年主会 long/short/main；不混入 Findings、workshops、tutorials、卷首材料 |
| CVF | 官方主会论文集与详情，异常时补查 Crossref | CVPR、ICCV 近期会集；不抓 workshop 集合 |

这不是所有“顶会”的全集。AAAI、IJCAI、ECCV、SIGGRAPH、ICRA 等未在第一版中默认接入；没有把它们虚标为已覆盖。即使已配置的会集也可能尚未公开、受访问策略影响或变更路径，页面会显示状态。

arXiv 按查询批次保存进度。如果某一批达到分页上限或请求失败，已查完的批次下次只需回看上次成功时间前 7 天以来的记录。未完成的批次保留原来的采集范围。所有批次都完成后，才会更新整个来源的成功时间。

arXiv 每批最多 30 页、所有批次每次合计最多 52 页（`sources.arxiv.max_requests`），每页最多 100 条。已知未完成的批次轮到下一次优先查询。新分类优先回填。大批次会保留已覆盖的时间范围和分页位置，下次先回看最新记录，再检查旧分页位置是否仍与已覆盖范围重叠。无法确认衔接时退回连续翻页。用完预算时标为部分完成，实际请求失败仍会触发来源告警。

arXiv 和 OpenReview 请求分别至少间隔 10 秒和 4 秒。收到 HTTP 429 后，默认等待 30 秒、60 秒再重试。若服务器要求更久，则按 `Retry-After` 等待。等待超过 120 秒或超出本次检索预算时停止重试并报告失败。

arXiv 按检索批次保存完成时间与分页进度。超时或限流后先处理其他来源。如果距首次运行不足 30 分钟、已冷却至少 5 分钟、服务器指定的等待时间已过且仍有请求预算，最后再补查一次。仅在 6 小时内的同一轮恢复中跳过已确认完成的批次，未完成分页和新增查询继续检查。恢复后完整时间取各批次完成时间的最早值。补查仍失败时保留错误与断点。

OpenReview 的 `/notes` 返回 401 或 403 时，采集器会改用公开的 `/notes/search`，每个关键词轮流查一页。每个会场每次最多查 18 页（`sources.openreview.search_max_requests`），经过 90 秒（`search_budget_seconds`）后停止发起新一页查询，已发出的请求可继续完成。采集器在 `data/state.json` 中按会场保存下一关键词和各词的分页位置。降级检索标记为 `partial`，保留上次完整采集时间。检索请求失败仍会触发 `source-health` 告警。

CVF 如无法确认 `robots.txt`，本轮不再请求该站的 HTML，下一轮重新检查。无法读取主会索引时，按完整会名补查 Crossref，并核对出版类型、年份、主会名称和 IEEE DOI，排除 workshop。最近 30 天内完成过初筛且有对应会集详情缓存时，只补查上次完整采集后的更新。缓存不计作本次读取，也不改写完整成功时间。降级状态为 `partial`，在网页“来源状态”中列出原因。无近期有效缓存且备用源也没有可核验记录时，保留失败告警，以下待公开情况除外。

跨年后每天继续探测当年会集。参照 [CVPR](https://cvpr.thecvf.com/Conferences/2027/Dates) 与 [ICCV](https://iccv.thecvf.com/Conferences/2027/CallForPapers) 会期，`sources.cvf.expected_month` 将两者的严格检查起始月分别设为 6 月和 10 月（UTC）。这是告警阈值，论文提前上线就会处理。在起始月之前，只有当届从未发现过主会记录、且 Crossref 全量查询明确返回空列表与零总数时，才标记为 `unavailable`（待公开核对）。该状态不会推进成功时间。超时、无效响应、仅有不匹配记录或已有会集失去可用来源均不适用。网页和运行摘要仅统计本轮检查过的来源，往年记录、缓存和进度保留在归档中。

PMLR/CVF 默认**先筛标题、再抓候选详情**，因此可能漏掉标题不含关键词、但摘要相关的工作。`fetch.title_prefilter: false` 可关闭初筛，对已发现会集分批读取全部摘要；每会集每次默认 60 个详情页面，初次回填需要多次运行。`data/state.json` 保存队列进度。arXiv/OpenReview/ACL 的主题判断使用元数据中的标题和摘要；RSS/Crossref 没有摘要时只能按标题筛。

官方文档：
- arXiv API: https://info.arxiv.org/help/api/user-manual.html
- arXiv API 使用限制: https://info.arxiv.org/help/api/tou.html
- Nature RSS 说明示例: https://www.nature.com/nmeth/web-feeds
- Science feeds: https://www.science.org/content/page/email-alerts-and-rss-feeds
- Crossref 元数据与同步: https://www.crossref.org/documentation/retrieve-metadata/rest-api/tips-for-using-the-crossref-rest-api
- OpenReview 状态字段: https://docs.openreview.net/how-to-guides/data-retrieval-and-modification/how-to-get-all-notes-for-submissions-reviews-rebuttals-etc
- PMLR: https://proceedings.mlr.press/
- ACL 数据访问: https://aclanthology.org/info/development/
- CVF: https://openaccess.thecvf.com/

## “相关”如何定义

在 `config.yaml` 的 `topics` 中编辑英文检索词和权重。标题命中的权重为摘要命中的两倍，分数用于排序，不是质量、创新性、可信度或统计概率。默认最低分为 3；视觉/机器人作为低权重扩展方向，单一弱命中可能不会入库。

当前不使用语义向量或大模型筛选。关键词法可解释且不需要模型费用，但会有漏检/误检；“可靠停止”在扩散模型和智能体中可能不是同一问题，因此最终相关性需要阅读核查。仅切换网页主题筛选不会修改服务器采集关键词，必须编辑配置并重新运行。

## 版本与时间

- arXiv 版本号归一化；DOI、arXiv ID 优先去重；无稳定标识时仅在规范化标题与第一作者完全一致的情况下合并，不做宽松模糊合并。
- 题目变化大、第一作者格式不同、缺 DOI 的跨源版本可能仍保留为两条。没有声称百分之百合并。
- `published_at` 保留正式来源提供的日期精度；只有年/月就显示年/月，未知则明确显示未知。
- `preprint_at`、`first_seen_at`、`record_changed_at`、`source_updated_at` 分开记录。首次导入旧会集不会被伪装成今天发表。
- 初始 arXiv/期刊窗口 30 天；后续增量使用最后完整成功时间，回看 7 天补漏。跨来源永久档案按已有数据逐步累积；新增索引到的旧论文可以进入档案，而非伪装成新发表。
- 分页上限触发时不前移增量时间水位，并显示部分完成；应扩大上限或缩小主题，不能把截断结果当全量。

## 官方开源代码与“严选对比”

严选视图要求：已录用/已发表 + 明确为研究论文 + 有人工核验的官方开源代码证据。代码 URL 只要出现在摘要里，最多标为“待核验”，不自动认定为官方实现或具有开源许可证。

使用 `overrides.yaml` 记录核验结果，并附作者/出版方的来源页面。本项目附带一条 LACE 样例，证据来自出版社 Code availability 对官方代码及 MIT 许可的明确声明；并未实际运行代码或验证论文结果。

```yaml
- match: "doi:10.xxxx/example"
  document_type: research_article
  official_code: true
  code_url: "https://github.com/author/repository"
  evidence_url: "https://publisher.example/article#code-availability"
  checked_at: "2026-10-16"
  note: "人工核验官方归属和许可依据；未验证可复现性。"
```

该严格筛选并非完全自动核验服务。否则极易把第三方复现、空仓库、只写了 accepted 的预印本当成可靠对比方法。Crossref 的 `journal-article` 也可能涵盖新闻等内容，本项目对类型不明条目保留“待确认”，而不是强行标为研究论文。

## Linux 服务器日更

用系统的 cron 或 systemd timer 执行同一个 `python run.py` 即可。示例见 `deploy/README.md`。网页可由你已有的静态站点服务提供，不需要数据库服务器、Node 构建系统或大型 Agent 框架。文件存储采用 JSON，适合个人中小规模档案；大规模长期采集需另行规划存储、分页与索引。

## 测试

执行 `python -m unittest discover -s tests -v` 检查解析、来源筛选、日期标记、分类隔离、去重、归档与部署配置。离线测试使用固定样例，线上来源可用性见网页的“来源状态”和 GitHub Actions 运行记录。首次搭建自己的站点时可参考 [部署说明](START_HERE.md)。
