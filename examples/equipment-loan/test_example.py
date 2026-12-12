"""Exercise the real CLI against a fictional, self-contained vault."""
import hashlib
import json
import os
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

    def cli(self, *args, code=0):
        run = subprocess.run([sys.executable, str(CLI), *args], cwd=self.vault,
                             capture_output=True, encoding="utf-8", timeout=30)
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        return run.stdout + run.stderr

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
        self.assertIn("结论在页面正文中缺失", self.cli("evidence", "holiday", code=2))
        self.assertIn("holiday", self.cli("review"))

    def test_question_set_and_failures(self):
        questions = self.vault / "questions.json"
        shutil.copyfile(HERE / questions.name, questions)
        summary = self.cli("evaluate", questions.name)
        self.assertIn("首位命中率 100.0%", summary)
        self.assertIn("预期零命中 1 题，正确 1 题", summary)
        questions.write_text('[{"query":"设备","expected":[]}]', encoding="utf-8")
        self.assertIn("未通过", self.cli("evaluate", questions.name, code=2))
        questions.write_text('[{"query":"会议室","expected":["wiki/concepts/设备归还期限.md"]}]', encoding="utf-8")
        self.assertIn("MRR 0.000", self.cli("evaluate", questions.name, code=2))
        questions.write_text('[{"query":"设备","expected":["wiki/丢失.md"]}]', encoding="utf-8")
        self.assertIn("现有页面", self.cli("evaluate", questions.name, code=1))

    def test_original_only_and_changed_raw(self):
        result = self.cli("evidence", "deadline", "--original")
        self.assertIn("原文 L8 第二条", result)
        self.assertNotIn("依据第二条", result)
        self.assertNotIn("第三条", result)
        original = self.vault / "raw/notes/共享设备借用规定.md"
        original.write_text("变动后的内容", encoding="utf-8")
        result = self.cli("evidence", "deadline", "--original", code=2)
        self.assertIn("哈希变化", result)
        self.assertNotIn("7个自然日", result)
        self.assertNotIn("变动后的内容", result)

    def test_review_is_versioned(self):
        report = self.cli("review")
        self.assertIn("deadline 第二条", report)
        self.assertRegex(report, "前版原文 .*7个自然日")
        self.assertRegex(report, "新版同条号候选 .*10个自然日")
        self.assertIn("共享设备借用规定摘要.md", report)
        self.assertNotIn(PICKUP, report)
        self.assertNotIn("holiday", report)
        token = re.search(r"\[ \] (\w+) .*deadline", report)[1]
        self.assertFalse((self.vault / "wiki/_meta/reviews").exists())
        args = ("review", "--resolve", token, "--note", "修订稿未生效，保留原值")
        self.assertIn("已核 1 项", self.cli(*args))
        self.assertIn("已有复核记录", self.cli(*args, code=1))
        self.assertIn("保留原值", self.cli("review"))
        page = self.vault / "wiki/concepts/设备归还期限.md"
        with page.open("a", encoding="utf-8") as stream:
            stream.write("\n补充说明。\n")
        self.assertIn("已核 0 项", self.cli("review"))
        self.assertIn("内容已变化", self.cli(*args, code=1))

    def test_revision_recheck_and_full_review(self):
        path = self.vault / "wiki/_meta/evidence.json"
        ledger = json.loads(path.read_text(encoding="utf-8"))
        revision = ledger["sources"]["loan-v2"]
        del revision["changed"]
        path.write_text(json.dumps(ledger), encoding="utf-8")
        report = self.cli("review")
        self.assertIn("holiday 第三条", report)
        self.assertIn("pickup 第一条", report)
        token = re.search(r"\[ \] (\w+) .*deadline", report)[1]
        (self.vault / revision["path"]).write_text("已修改", encoding="utf-8")
        self.assertIn("哈希变化", self.cli("review"))
        self.assertIn("内容已变化", self.cli("review", "--resolve", token, "--note", "过期", code=1))

    def test_bad_registration(self):
        path = self.vault / "wiki/_meta/evidence.json"
        ledger = json.loads(path.read_text(encoding="utf-8"))
        ledger["claims"]["holiday"]["clause"] = "第二条"
        path.write_text(json.dumps(ledger), encoding="utf-8")
        self.assertIn("未能唯一定位", self.cli("evidence", "holiday", code=2))
        ledger["sources"]["loan-v1"]["previous"] = "loan-v2"
        path.write_text(json.dumps(ledger), encoding="utf-8")
        self.assertIn("成环", self.cli("review", code=1))
        ledger["sources"]["loan-v1"]["path"] = "raw/../wiki/index.md"
        path.write_text(json.dumps(ledger), encoding="utf-8")
        self.assertIn("路径应位于", self.cli("review", code=1))
        path.write_text('{"sources":{}, "claims":{}, "claims":{}}', encoding="utf-8")
        self.assertIn("重复键", self.cli("review", code=1))

    def test_binary_needs_manual_check(self):
        path = self.vault / "wiki/_meta/evidence.json"
        ledger = json.loads(path.read_text(encoding="utf-8"))
        source = ledger["sources"]["loan-v1"]
        binary = "raw/notes/sample.pdf"
        (self.vault / binary).write_bytes(b"binary placeholder")
        page = self.vault / "wiki/concepts/设备归还期限.md"
        page.write_text(page.read_text(encoding="utf-8").replace(source["path"], binary), encoding="utf-8")
        source.update(path=binary, sha256=hashlib.sha256(b"binary placeholder").hexdigest())
        path.write_text(json.dumps(ledger), encoding="utf-8")
        result = self.cli("evidence", "deadline", "--original", code=2)
        self.assertIn("人工核对", result)
        self.assertNotIn("7个自然日", result)

    def test_legacy_review_without_registry(self):
        (self.vault / "wiki/_meta/evidence.json").unlink()
        page = self.vault / "wiki/concepts/设备领取登记.md"
        page.write_text(page.read_text(encoding="utf-8").replace("medium", "low"), encoding="utf-8")
        self.assertIn("待核 1 项", self.cli("review"))
        self.assertIn("暂无登记结论", self.cli("evidence", code=1))

    @unittest.skipUnless(shutil.which("node") and shutil.which("git"), "增强检查测试需要 Node.js 和 Git")
    def test_upstream_lint_with_real_modules(self):
        args = ("lint", "--llm-wiki")
        # 临时目录可能位于另一仓库下，先为样例建立独立的 Git 根目录。
        subprocess.run(["git", "init", "-q"], cwd=self.vault, check=True, timeout=30)
        self.cli("checkpoint")
        self.assertIn("0 条建议", self.cli(*args))
        page = self.vault / "wiki/concepts/设备归还期限.md"
        text = page.read_text(encoding="utf-8")
        text = text.replace("设备借期, ", "").replace("设备管理, ", "")
        text = text.replace("sources: [raw/notes/共享设备借用规定.md]", "sources: []")
        text += "\n[[设备领取登计]]\n[[设备领取登记|登记]\n"
        page.write_text(text, encoding="utf-8")
        before = page.read_bytes()
        report = self.cli(*args, code=1)
        self.assertIn("可能指向 concepts/设备领取登记.md", report)
        self.assertIn("→ [[设备领取登记|登记]]", report)
        self.assertIn("sources 减少：raw/notes/共享设备借用规定.md", report)
        self.assertIn("aliases 减少：设备借期", report)
        self.assertIn("tags 减少：设备管理", report)
        if os.environ.get("LLM_WIKI_DIR"):
            checkout = Path(os.environ["LLM_WIKI_DIR"]).resolve()
            self.assertEqual(report, self.cli(*args, str(checkout), code=1))
        self.assertEqual(page.read_bytes(), before)
        self.assertNotIn("llm_wiki", self.cli("lint", code=1))


if __name__ == "__main__":
    unittest.main()
