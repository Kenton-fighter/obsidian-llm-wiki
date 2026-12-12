---
name: kb-lint
description: 检查知识库的页面、来源、链接和索引，按要求修复问题。
---

# kb-lint

1. 在库根运行 `python kb_tools.py lint`，分别汇报错误、警告和提示，列出涉及的文件。
   - 有 Node.js 时可追加 `--llm-wiki`，用随附的 JavaScript 模块检查链接、格式和字段。用户指定本地源码时可追加 `--llm-wiki <源码目录>`。候选目标要核对页面内容，减少的字段要对照 Git HEAD 和本次变更目的。
   - 运行 `python kb_tools.py review` 查看争议、证据异常和版本变化。已登记结论时运行 `python kb_tools.py evidence` 核查引文。仅在用户要求记录已完成的复核且有依据时使用 `review --resolve 任务编号 --note "依据和结论"`。无编号问题应核对原件及登记。
2. 来源路径报错时定位归档原件。关联提示只用来发现可能遗漏的关系，允许单页或只有一个相关页面。
3. 请求修复时按 AGENTS.md 分级确认并建检查点，修复后重建索引、追加日志、重新运行 lint 并按结果提交。提交使用 lint 类型。
