"""Exercise the real CLI against a fictional, self-contained vault."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
CLI = HERE.parents[1] / "kb_tools.py"
RETURN = "设备归还期限"
PICKUP = "设备领取登记"
CLAUSES = [
    ("第一条", PICKUP, ("借用人", "设备编号", "领取日期")),
    ("第二条", RETURN, ("普通设备", "自领取次日起算", "7个自然日")),
    ("第三条", RETURN, ("到期日遇节假日", "顺延至节后首个开放日")),
]


def missing_clauses(vault):
    raw = (vault / "raw/notes/共享设备借用规定.md").read_text(encoding="utf-8")
    missing = []
    for clause, title, terms in CLAUSES:
        source_line = next(line for line in raw.splitlines() if line.startswith(clause))
        if not all(term in source_line for term in terms):
            raise ValueError(f"{clause} 原件已改变，请重新核对验收条件")
        page = (vault / "wiki/concepts" / (title + ".md")).read_text(encoding="utf-8")
        body = page.split("\n---\n", 1)[1]
        if not any(clause in line and all(term in line for term in terms) for line in body.splitlines()):
            missing.append((clause, title))
    return missing


class EquipmentLoanTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.vault = Path(tmp.name)
        for folder in ("wiki", "raw"):
            shutil.copytree(HERE / folder, self.vault / folder)

    def cli(self, *args):
        run = subprocess.run([sys.executable, str(CLI), *args], cwd=self.vault,
                             capture_output=True, encoding="utf-8", timeout=30)
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        return run.stdout

    def titles(self, *args):
        return re.findall(r"^\d+\..*?\s+\[[\w?]+\]\s+(.+)$", self.cli("search", *args), re.M)

    def test_questions(self):
        self.assertEqual(self.titles("借出去的机器几天得还？")[0], RETURN)
        self.assertEqual(self.titles("节后首个开放日到底指哪一天？", "--limit", "2")[0], RETURN)
        self.assertEqual(missing_clauses(self.vault), [])

    def test_filters_and_legacy_page_without_aliases(self):
        self.assertEqual(self.titles("设备编号", "--type", "concept", "--tag", "登记"), [PICKUP])
        self.assertEqual(self.titles("设备编号", "--type", "source", "--tag", "登记"), [])

    def test_page_lifecycle(self):
        page = self.vault / "wiki/concepts/备用设备.md"
        page.write_text("借用测试标识甲", encoding="utf-8-sig")
        self.assertEqual(self.titles("借用测试标识甲"), ["备用设备"])
        page.write_text("借用测试标识乙", encoding="utf-8")
        self.assertEqual(self.titles("借用测试标识甲"), [])
        renamed = page.with_name("周转设备.md")
        page.rename(renamed)
        self.assertEqual(self.titles("借用测试标识乙"), ["周转设备"])
        renamed.unlink()
        self.assertEqual(self.titles("借用测试标识乙"), [])

    def test_missing_holiday_exception(self):
        self.cli("index")
        self.cli("lint")
        self.assertEqual(missing_clauses(self.vault), [])
        page = self.vault / "wiki/concepts" / (RETURN + ".md")
        lines = page.read_text(encoding="utf-8").splitlines(keepends=True)
        page.write_text("".join(line for line in lines if not line.startswith("依据第三条")), encoding="utf-8")
        self.cli("lint")
        self.assertEqual(missing_clauses(self.vault), [("第三条", RETURN)])


if __name__ == "__main__":
    unittest.main()
