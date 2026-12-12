# LLM Wiki 知识库模板（Obsidian + Agent）

一个开箱即用的 **LLM Wiki + Obsidian** 通用知识库空模板：人负责挑选资料与提出问题，AI Agent 负责摄取归档、编译知识页、建立双向链接、运行机械体检（Lint）并管理 Git 检查点。知识只“编译”一次并持续更新，避免每次检索都从原始文档重新推导。

[《Obsidian LLM Wiki 总体设计文档》](docs/Obsidian%20LLM%20Wiki%20总体设计文档.md) 涵盖架构决策、数据规范、核心工作流、分期范围和验收条件。

## 核心特点

- **分层目录与只读原文溯源**：`inbox/` 暂存待处理资料，`raw/` 归档只读原文并由 `kb_tools.py stamp` 登记 SHA-256 哈希与来源元数据，`wiki/` 存放结构化编译页面。
- **内置维护技能与 Obsidian 插件**：自带 `.agents/skills/`（`kb-ingest`、`kb-query`、`kb-lint`、`kb-maintain`）与 `.agents/plugins/obsidian/`（支持 Obsidian Flavored Markdown、Bases、JSON Canvas 等规范）。
- **摄取防漏与检索保障**：`wiki/SCHEMA.md` 固化四条硬规则——双轨别名必填、一级章节覆盖核对、四类关键红线必提、提交前大白话检索抽测，降低长文档遗漏与术语检索失灵风险。
- **Obsidian Bases 总控台**：内置 [wiki/知识库总控台.base](wiki/知识库总控台.base)，提供「全部知识页（按类型）」「到期复核」「待复查与口径争议」「原始来源台账」「类型看板」五个视图。
- **本地 CLI 工具链**：通过 `kb_tools.py` 完成全文检索、自动生成 `wiki/index.md`、格式转换（`convert` / `convert-batch`）、机械 Lint 以及基于 Git 的安全检查点与回滚。

## 目录结构

```text
.
├── AGENTS.md                 # Agent 维护总则（身份边界、确认分级、安全与 Git 检查点规则）
├── kb_tools.py               # 知识库辅助脚本（检索、索引、Lint、哈希登记、Git 检查点等）
├── kb_retrieval.py           # 联合检索、原文定位和关联线索
├── convert_to_md.py          # 配套文档转 Markdown 脚本
├── inbox/                    # 收件箱：存放尚未摄取的原始资料
│   └── README.md
├── raw/                      # 已归档的原始资料（正文只读）
│   ├── articles/
│   ├── documents/            # 正式文档、报告、规范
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
│   ├── syntheses/            # 持续更新的跨来源综合页
│   └── queries/              # 值得沉淀的查询结果页
├── outputs/                  # 一次性报告与交付物（不纳入 wiki 索引）
├── templates/                # 页面骨架模板（source / concept / entity / comparison / synthesis / query）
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

## 如何查到具体依据

在 Agent 中直接提问，例如“出借的仪器多长时间必须交回来？”或“只看原文，到期日碰上节假日怎么办？”。[查询技能](.agents/skills/kb-query/SKILL.md) 负责改写、补查和判断依据。下列命令可独立试跑虚构样例的检索步骤。

```shell
python kb_tools.py --root examples/equipment-loan search --joint "设备借期" --limit 2
python kb_tools.py --root examples/equipment-loan search --raw-only "节后首个开放日"
python -B examples/equipment-loan/test_example.py -v
```

推荐 Python 3.10+。检索使用标准库，按次扫描，每个文件返回一个最相关的片段。短页提供全文，长文显示章节和行号。联合检索显示来源页登记的效力信息与双链、共同来源线索。原文限定只查 raw 内的 Markdown、TXT 及对应的转换阅读稿。阅读稿取最后修改的一份，要求转换完成、原件指纹与正文哈希均匹配。哈希变化或阅读稿异常会在标准错误流提示，引用前核对原件。

`--context-chars` 限制片段输出总字符数（默认 8000，最小 256）。超预算段落仅返回定位提示。限定某一份文件时直接打开该文件核对。基础页面搜索支持类型和标签筛选。

## 换版与复核

向 Agent 提出“核对这份新版影响了哪些页面”或“检查哪些知识需要复核”。先用 `python kb_tools.py review` 只读预览。来源页用 `supersedes: [前版来源页名]` 表示有依据的替代关系。工具按原件相对路径和旧来源页链接查直接引用，沿反向链接给出间接引用路径。候选页面仍需核实具体条款、时点及例外。历史来源页归档时保留唯一的文件名，原件继续保存在 raw。

维护清单时按 AGENTS.md 建检查点。以下命令按顺序展示登记与处理，编号替换为实际输出。

```shell
python kb_tools.py review --sync
python kb_tools.py review
python kb_tools.py review --resolve 编号 --note "已核对新版第二条，第三条例外沿用"
```

清单位于 `wiki/_meta/review.md`。同步会追加新事项并标记失效的未结快照，保留处理记录和人工条目。编号关联页面和原件内容，修改后需重新核对。手动勾选会改变任务状态，建议通过命令记录日期与依据。人工条目在 Markdown 中管理。完成后按维护技能运行检查、追加日志并提交。

复核清单只展示一条最短引用路径。编号同时跟踪其他相关引用分支，任一分支内容变化都需重新核对。归档中间版本后，工具仍会从活跃来源沿 `supersedes` 逐版检查，保留历史依据。每一版的实际替代范围须分别核对。

若出现“扫描不完整”，只读预览仍列出其他问题。此时 `--sync` 与 `--resolve` 都会停止写入。先按路径检查原件及登记文件的读取权限和文本编码，恢复可读后重新预览。不要覆盖原件或重登哈希来消除提示。

可按需设置 `review_due` 和 `last_reviewed`。日期由使用者确定，须为有效的 `YYYY-MM-DD`。领域专用检查参考[扩展模板](domains/_template/DOMAIN.md)，通过 Schema 顶部的 `domains` 列表启用。检查字段适用范围和必填项可运行 `lint` 与 `review`。

## `kb_tools.py` 常用命令

```bash
python kb_tools.py search 关键词1 关键词2       # 搜索页面（按命中词数排序）
python kb_tools.py search 词 --type concept   # 按页面类型筛选，综合页用 synthesis
python kb_tools.py search --joint "完整问题"  # 联合检索知识页与原件
python kb_tools.py search --raw-only "关键词" # 查原件及阅读稿
python kb_tools.py search --tag 标签 --limit 20
python kb_tools.py index                      # 自动重建 wiki/index.md（不要手改）
python kb_tools.py lint                       # 机械体检（frontmatter、死链、标签等）
python kb_tools.py recent 5                   # 查看最近 5 条操作日志与统计
python kb_tools.py stamp raw/articles/x.md --url <来源链接>
python kb_tools.py convert-batch raw/documents # 转换归档文档
python kb_tools.py checkpoint "标题"          # 改动前建立 Git 检查点
python kb_tools.py commit "标题"              # 提交为一次 ingest（非摄取可用 --type query/lint/update）
python kb_tools.py diff                       # 查看本次改动与风险提示
python kb_tools.py undo                       # 撤销最近一次已提交的改动
python kb_tools.py rollback                   # 放弃未提交的改动并回到检查点
```

## 许可与致谢

- `.agents/plugins/obsidian/` 目录遵循其自带的 MIT License（详见 [.agents/plugins/obsidian/LICENSE](.agents/plugins/obsidian/LICENSE)）。
- 仓库其余脚本、模板与规则文件可按个人或团队需要自由裁剪与复用。
