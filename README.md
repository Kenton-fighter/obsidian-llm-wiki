# LLM Wiki 知识库模板（Obsidian + Agent）

一个开箱即用的 **LLM Wiki + Obsidian** 通用知识库空模板：人负责挑选资料与提出问题，AI Agent 负责摄取归档、编译知识页、建立双向链接、运行机械体检（Lint）并管理 Git 检查点。知识只“编译”一次并持续更新，避免每次检索都从原始文档重新推导。

## 核心特点

- **分层目录与只读原文溯源**：`inbox/` 暂存待处理资料，`raw/` 归档只读原文并由 `kb_tools.py stamp` 登记 SHA-256 哈希与来源元数据，`wiki/` 存放结构化编译页面。
- **内置维护技能与 Obsidian 插件**：自带 `.agents/skills/`（`kb-ingest`、`kb-query`、`kb-lint`、`kb-maintain`）与 `.agents/plugins/obsidian/`（支持 Obsidian Flavored Markdown、Bases、JSON Canvas 等规范）。
- **摄取防漏与检索保障**：`wiki/SCHEMA.md` 固化四条硬规则——双轨别名必填、一级章节覆盖核对、四类关键红线必提、提交前大白话检索抽测，降低长文档遗漏与术语检索失灵风险。
- **Obsidian Bases 总控台**：内置 [wiki/知识库总控台.base](wiki/知识库总控台.base)，提供「全部知识页（按类型）」「待复查与口径争议」「原始来源台账」「类型看板」四个视图。
- **本地 CLI 工具链**：通过 `kb_tools.py` 完成全文检索、自动生成 `wiki/index.md`、格式转换（`convert` / `convert-batch`）、机械 Lint 以及基于 Git 的安全检查点与回滚。

## 目录结构

```text
.
├── AGENTS.md                 # Agent 维护总则（身份边界、确认分级、安全与 Git 检查点规则）
├── kb_tools.py               # 知识库辅助脚本（检索、索引、Lint、哈希登记、Git 检查点等）
├── convert_to_md.py          # 配套文档转 Markdown 脚本
├── inbox/                    # 收件箱：存放尚未摄取的原始资料
│   └── README.md
├── raw/                      # 已归档的原始资料（正文只读）
│   ├── articles/
│   ├── assets/
│   ├── notes/
│   └── papers/
├── wiki/                     # 编译后的知识库主体（可用 Obsidian 直接打开）
│   ├── SCHEMA.md             # 领域定义、frontmatter 约定、标签体系与摄取规则
│   ├── index.md              # 由 kb_tools.py index 自动生成的索引目录
│   ├── log.md                # 只追加的操作日志
│   ├── 知识库总控台.base       # Obsidian Bases 多视图总控台
│   ├── sources/              # 来源摘要页
│   ├── concepts/             # 概念页
│   ├── entities/             # 实体页（人物、组织、工具、项目等）
│   ├── comparisons/          # 并列对比分析页
│   └── queries/              # 值得沉淀的查询结果页
├── outputs/                  # 一次性报告与交付物（不纳入 wiki 索引）
├── templates/                # 页面骨架模板（source / concept / entity / comparison / query）
└── .agents/
    ├── skills/               # kb-ingest / kb-query / kb-lint / kb-maintain
    └── plugins/obsidian/     # Obsidian 官方技能集
```

## 快速上手

1. **克隆或使用本模板创建仓库**
   - 在 GitHub 点击 **Use this template**，或执行 `git clone` 到本地（建议安装 Python 3）。
2. **用 Obsidian 与 AI Agent 打开目录**
   - 在 Obsidian 中将仓库根目录作为 Vault 打开，即可直接使用 `wiki/知识库总控台.base` 和双向链接视图。
   - 在支持 `AGENTS.md` / `.agents/skills/` 的 AI Agent 中打开该工作区。
3. **初始化领域与标签体系**
   - 直接编辑 [wiki/SCHEMA.md](wiki/SCHEMA.md) 中的 `## 领域` 和 `## 标签体系`，或对 Agent 说：「帮我确定这个知识库的领域和标签体系」。
4. **开始首次摄取**
   - 将文章、PDF、DOCX 或笔记放入 `inbox/`，对 Agent 说：「处理 inbox」。
   - Agent 会按 `AGENTS.md` 中的确认分级（前 3 次摄取用于校准，默认先确认计划）归档原文、建页互链、重建索引并提交检查点。

## `kb_tools.py` 常用命令

```bash
python kb_tools.py search 关键词1 关键词2       # 搜索页面（按命中词数排序）
python kb_tools.py search 词 --type concept   # 按页面类型筛选（source/concept/entity/comparison/query）
python kb_tools.py search --tag 标签 --limit 20
python kb_tools.py index                      # 自动重建 wiki/index.md（不要手改）
python kb_tools.py lint                       # 机械体检（frontmatter、死链、标签等）
python kb_tools.py recent 5                   # 查看最近 5 条操作日志与统计
python kb_tools.py stamp raw/articles/x.md --url <来源链接>
python kb_tools.py convert-batch              # 批量转换 raw/ 中文档为 Markdown
python kb_tools.py checkpoint "标题"          # 改动前建立 Git 检查点
python kb_tools.py commit "标题"              # 提交为一次 ingest（非摄取可用 --type query/lint/update）
python kb_tools.py diff                       # 查看本次改动与风险提示
python kb_tools.py undo                       # 撤销最近一次已提交的改动
python kb_tools.py rollback                   # 放弃未提交的改动并回到检查点
```

## 直接调用 LLM Wiki 的检查模块

本项目随附 [nashsu/llm_wiki](https://github.com/nashsu/llm_wiki) 的三个预编译 JavaScript 模块。安装 Node.js 后可在库根直接运行增强检查，免装 TypeScript、npm 依赖和桌面客户端。

```shell
python kb_tools.py lint --llm-wiki
```

基础 `python kb_tools.py lint` 只需 Python。增强检查默认加载 [JavaScript 模块](vendor/llm_wiki/)，上游提交为 `e08cfce`。已有本地源码时也可用 `lint --llm-wiki ../llm_wiki` 指向可信的源码目录，路径相对当前工作目录。此时支持直接加载 TypeScript 的 Node.js 使用指定源码，其他环境先核对三个源文件的 SHA-256，一致后使用随附版本。

| 直接调用的模块 | 本库如何使用 |
|---|---|
| [sources-merge.ts](https://github.com/nashsu/llm_wiki/blob/e08cfce65aad8b76b13546a081c1a8d4422b70c3/src/lib/sources-merge.ts) | 用上游数组解析和合并函数对照 Git HEAD，提示同路径页面减少的来源、标签、别名和 related。无可用 HEAD 时跳过此项。 |
| [ingest-sanitize.ts](https://github.com/nashsu/llm_wiki/blob/e08cfce65aad8b76b13546a081c1a8d4422b70c3/src/lib/ingest-sanitize.ts) | 在内存中清理生成页，展示每页第一处格式差异，例如双链缺括号。 |
| [lint-structural-core.ts](https://github.com/nashsu/llm_wiki/blob/e08cfce65aad8b76b13546a081c1a8d4422b70c3/src/lib/lint-structural-core.ts) | 为断链推荐近似目标，利用已有标签、别名和共同来源为孤立页推荐关联。 |

检查只输出建议。先对照正文和原件判断删改是否有意，再决定如何处理。基础检查发现的断链仍会报错。

维护者升级上游模块时可用 Node.js 24 运行 `node scripts/build_llm_wiki.mjs ../llm_wiki` 重新生成 JavaScript、源文件指纹和许可文件。在 PowerShell 中将 `$env:LLM_WIKI_DIR` 设为源码绝对路径，运行 `python examples/equipment-loan/test_example.py -v` 对照两个入口的结果。

## 原文核查、换版复核与检索评估

在仓库根目录用虚构的设备借用规定试跑。三条命令都只读。

```shell
python kb_tools.py --root examples/equipment-loan evidence deadline --original
python kb_tools.py --root examples/equipment-loan review
python kb_tools.py --root examples/equipment-loan evaluate questions.json
```

### 登记重要结论

在库内按[登记样例](examples/equipment-loan/wiki/_meta/evidence.json)创建 `wiki/_meta/evidence.json`。旧库可从少量关键时限、例外和统计口径开始。所有路径从库根起算，使用正斜杠。

- `sources` 中每个版本有独立编号、原件路径 `path`、`stamp` 登记的 `sha256` 和人工核实的状态 `status`。文本使用正文哈希，其他格式使用文件哈希。每次换版单独归档，保留前版。
- `claims` 中每条记录关联一个结论和一份依据。填写页面路径 `page`、在页面正文里唯一出现的原句 `text`、版本编号 `source`、条号 `clause` 和原文短引 `quote`。同一结论引用多份资料时，每份依据分别登记。页面的 `sources` 也要列出对应原件。
- `python kb_tools.py evidence` 核对全部登记。指定结论编号可单查，追加 `--original` 只显示出处、原文行和核查提示。Markdown、TXT 以条号和引文同时出现的唯一一行定位，行号从原文件第一行起算。PDF、Word 等文件校验哈希后仍需人工打开核对。退出码 2 表示有待核项。

逐句比对时还要核对上下文、否定词、范围和生效条件。工具检查已登记的文本和路径，未登记的遗漏、归纳是否准确仍需对照原件确认。

### 复核版本变化

新版本的 `previous` 填前版编号。已确认变更范围时，在 `changed` 列出**前版**的条号。省略该字段会列出前版全部登记结论。版本关系用于发起复核，生效和废止状态依据正式文件填写。

`python kb_tools.py review` 列出争议页、低可信度页、证据问题和换版任务，并展示新旧同条号的候选原文。注意核对条号调整。对同一来源，已登记页面按所登记的条款筛选，其余直接在 `sources` 引用前版的页面按整页提示。仅有间接链接的页面、未登记的段落需另行核对。

核对后可在库根运行以下命令，将编号换成清单中对应的编号。

```shell
python kb_tools.py review --resolve 任务编号 --note "已对照两版第二条。新稿尚未生效，保留原借期。"
```

结果保存在 `wiki/_meta/reviews/`。换版任务绑定页面内容、版本登记和相关结论，内容变动后需要重新核对。缺件、哈希变化等无编号问题需先核查原件和登记。再次运行 `review` 可查看进度。在 PowerShell 中可用 `python kb_tools.py review | Set-Content -Encoding utf8 outputs/复核清单.md` 导出供 Obsidian 浏览的快照，勾选快照不会写回复核记录。

### 评估中文搜索

参考[中文题集](examples/equipment-loan/questions.json)，每题用 `query` 写完整问句，`expected` 列出应召回的页面路径。空列表表示预期零命中。运行 `python kb_tools.py evaluate 题集.json`，路径相对于库根。工具复用日常搜索排序，列出每题前两名，统计首位、前两名命中率、首个相关页面的平均倒数排名（MRR）和前 3、5 名平均召回率。零命中题单独计分。

有目标的题至少一页进入前两名、零命中题确实无结果才通过。存在失败题返回 2，题集错误或目标页缺失返回 1。检索结果还需对照原文核查答案。

## 许可与致谢

- `vendor/llm_wiki/` 中的模块由 [Yong Su 的 LLM Wiki 源码](https://github.com/nashsu/llm_wiki/tree/e08cfce65aad8b76b13546a081c1a8d4422b70c3/src/lib) 转译，附[上游 GPL v3 许可](vendor/llm_wiki/LICENSE)。
- `.agents/plugins/obsidian/` 目录遵循其自带的 MIT License（详见 [.agents/plugins/obsidian/LICENSE](.agents/plugins/obsidian/LICENSE)）。
- 仓库其余脚本、模板与规则文件可按个人或团队需要自由裁剪与复用。
