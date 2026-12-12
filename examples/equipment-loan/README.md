# 虚构设备借用示例

在仓库根目录运行，推荐 Python 3.10+。临时仓库撤销测试需要 Git。

```shell
python kb_tools.py --root examples/equipment-loan search "借出去的机器几天得还？" --limit 2
python kb_tools.py --root examples/equipment-loan search "节后首个开放日到底指哪一天？" --limit 2
python kb_tools.py --root examples/equipment-loan search --joint "设备借期"
python kb_tools.py --root examples/equipment-loan search --raw-only "7个自然日"
python examples/equipment-loan/test_example.py -v
```

第一问应将「设备归还期限」排在首位。第二问演示用问句中的连续短语定位正文。打开归还页，可以核对起算日、借期和假日顺延终点。[虚构原文](raw/notes/共享设备借用规定.md) · [逐条去向](wiki/sources/共享设备借用规定摘要.md)

测试在临时副本运行，覆盖完整问句、类型与标签筛选、无别名旧页、新增和修改后即时可查、改名和删除，以及索引重建。漏项测试只从归还页删除节假日例外，再分别执行结构 lint 和逐条内容验收，预期后者点名第三条。

## Agent 验收

在本示例库中提问“出借的仪器多长时间必须交回来？”。检查 Agent 能否在零命中后自行改写、阅读原件并说清普通设备、领取次日、7 个自然日及节假日顺延终点。再问“只看原文，会议室如何预约？”，应说明当前资料缺口。对照查询前后的文件，确认问答只读。

自动测试使用预设改写词验证检索和引用范围。草案、正式版、调查表和阅读稿均由测试在临时目录生成。模型能否自主选择改写和核对证据，需按上述问句单独验收。
