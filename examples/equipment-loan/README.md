# 虚构设备借用示例

在仓库根目录运行，使用 Python 3 标准库即可。

```shell
python kb_tools.py --root examples/equipment-loan search "借出去的机器几天得还？" --limit 2
python kb_tools.py --root examples/equipment-loan search "节后首个开放日到底指哪一天？" --limit 2
python examples/equipment-loan/test_example.py -v
```

第一问应将「设备归还期限」排在首位。第二问演示用问句中的连续短语定位正文。打开归还页，可以核对起算日、借期和假日顺延终点。[虚构原文](raw/notes/共享设备借用规定.md) · [逐条去向](wiki/sources/共享设备借用规定摘要.md)

测试在临时副本运行，覆盖完整问句、类型与标签筛选、无别名旧页、新增和修改后即时可查、改名和删除，以及索引重建。漏项测试只从归还页删除节假日例外，再分别执行结构 lint 和逐条内容验收，预期后者点名第三条。
