# LLM Wiki 知识库模板（Obsidian + Agent）

一个开箱即用的 **LLM Wiki + Obsidian** 通用知识库空模板：人负责挑选资料与提出问题，AI Agent 负责摄取归档、编译知识页、建立双向链接、运行机械体检（Lint）并管理 Git 检查点。知识只“编译”一次并持续更新，避免每次检索都从原始文档重新推导。

[《Obsidian LLM Wiki 总体设计文档》](docs/Obsidian%20LLM%20Wiki%20总体设计文档.md) 涵盖架构决策、数据规范、核心工作流、分期范围和验收条件。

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

## 许可与致谢

- `.agents/plugins/obsidian/` 目录遵循其自带的 MIT License（详见 [.agents/plugins/obsidian/LICENSE](.agents/plugins/obsidian/LICENSE)）。
- 仓库其余脚本、模板与规则文件可按个人或团队需要自由裁剪与复用。
