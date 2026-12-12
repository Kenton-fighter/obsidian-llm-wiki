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

    def test_query_plan(self):
        def snapshot():
            return {p: p.read_bytes() for p in self.vault.rglob("*") if p.is_file()}

        before = snapshot()
        for question, rewrite, title, required in [
            ("借出去的机器几天得还？", "", RETURN, ["普通设备", "领取次日", "7个自然日", "节后首个开放日"]),
            ("出借的仪器多长时间必须交回来？", "设备借期", RETURN, ["第二条", "第三条"]),
            ("登记编号谁来填", "", PICKUP, ["借用人", "设备编号", "领取日期"]),
        ]:
            with self.subTest(question=question):
                result = self.cli("search", "--joint", question, "--limit", "1")
                if rewrite and title not in result.splitlines()[0]:
                    result = self.cli("search", "--joint", rewrite, "--limit", "1")
                self.assertIn(title, result.splitlines()[0])
                for phrase in required:
                    self.assertIn(phrase, result)
                self.assertIn("关联线索", result)
        for question in ("1个自然日", "会议室如何预约？"):
            self.assertIn("没有找到", self.cli("search", "--joint", question))
        result = self.cli("search", "--raw-only", "7个自然日")
        self.assertIn("原文 · raw/notes/共享设备借用规定.md · L5–9", result)
        self.assertNotIn("wiki/", result)
        self.assertEqual(before, snapshot())

    def test_version_and_synthesis(self):
        source = self.vault / "raw/notes/修订草案.md"
        source.write_text("拟将借期改为10个自然日。", encoding="utf-8")
        self.cli("stamp", str(source))
        original = self.vault / "wiki/sources/共享设备借用规定摘要.md"
        header = original.read_text(encoding="utf-8").split("\n---\n")[0]
        draft = original.with_name("修订草案.md")
        draft.write_text(header.replace("共享设备借用规定摘要", "修订草案")
                         .replace("共享设备借用规定.md", "修订草案.md")
                         + "\nsource_status: draft\n---\n借期调整建议", encoding="utf-8")
        result = self.cli("search", "--joint", "10个自然日")
        self.assertIn("source_status=draft", result)
        self.assertNotIn("7个自然日", result)
        self.assertNotIn("source_status", self.cli("search", "--raw-only", "10个自然日"))
        page = self.vault / "wiki/syntheses/设备管理.md"
        page.parent.mkdir(exist_ok=True)
        page.write_text(header.replace("共享设备借用规定摘要", "设备管理")
                        .replace("type: source", "type: synthesis")
                        .replace("规定.md]", "规定.md, raw/notes/修订草案.md]")
                        + "\n---\n[[设备归还期限]] 与 [[修订草案]] 分列。", encoding="utf-8")
        self.cli("index")
        self.cli("lint")
        self.assertIn("## 综合", (self.vault / "wiki/index.md").read_text(encoding="utf-8"))
        self.assertEqual(self.titles("设备管理", "--type", "synthesis"), ["设备管理"])
        draft.write_text(draft.read_text(encoding="utf-8").replace(
            "source_status: draft", "source_status: effective\neffective: 2027-02-30\nsupersedes: [无此页]"),
            encoding="utf-8")
        report = self.cli("lint", code=1)
        self.assertIn("有效日期", report)
        self.assertIn("supersedes", report)
        source.write_text(source.read_text(encoding="utf-8") + "篡改", encoding="utf-8")
        result = self.cli("search", "--raw-only", "10个自然日")
        self.assertIn("哈希变化", result)
        self.assertIn("没有找到", result)

    def test_report_and_budget(self):
        report = self.vault / "raw/notes/调查报告.md"
        table = "|分组|例数|单位|\n|---|---|---|\n|抽样组|60|人|\n|干预组|13|人|"
        report.write_bytes(("# 调查\n" + "说明\n" * 600 + "## 结果\n" + table +
                            "\n\n## 限制\n仅限在校样本。").replace("\n", "\r\n").encode("utf-8-sig"))
        result = self.cli("search", "--raw-only", "干预组")
        self.assertIn("L603–606", result)
        self.assertIn("调查 > 结果", result)
        self.assertIn(table, result)
        report.write_text(table + "\n|其他|0|人|" * 300, encoding="utf-8")
        result = self.cli("search", "--joint", "干预组", "--context-chars", "256")
        self.assertLessEqual(len(result.rstrip()), 256)
        self.assertIn("超出", result)
        self.assertNotIn("|其他|", result)
        report.write_text("甲" * 1199 + "限于受访者" + "乙" * 9000, encoding="utf-8")
        result = self.cli("search", "--raw-only", "限于受访者")
        self.assertIn("限于受访者", result)
        self.assertIn("L1–1", result)

    def test_conversion_copy(self):
        import hashlib
        name = "raw/notes/报告.pdf"
        raw = self.vault / name
        raw.write_bytes(b"sample")
        digest = hashlib.sha256(raw.read_bytes()).hexdigest()
        copy = self.vault / "outputs/转换/样例/文件" / name / "阅读稿.md"
        copy.parent.mkdir(parents=True)
        copy.write_text(f"---\nconverted_from: {name}\nsource_file_sha256: {digest}\n"
                        "review_status: 完成\n---\n样本局限说明", encoding="utf-8")
        self.cli("stamp", str(copy))
        args = ("search", "--raw-only", "样本局限")
        result = self.cli(*args)
        self.assertIn("阅读稿 · " + name, result)
        self.assertIn("行号对应 outputs/转换/", result)
        raw.write_bytes(b"new version")
        self.assertIn("没有找到", self.cli(*args))

    def test_official_version_and_contested_page(self):
        original = self.vault / "wiki/sources/共享设备借用规定摘要.md"
        page = original.read_text(encoding="utf-8")
        new = self.vault / "raw/notes/修订版.md"
        new.write_text("第二条改为借期10个自然日，第三条继续执行。", encoding="utf-8")
        self.cli("stamp", str(new))
        revised = page.replace("共享设备借用规定摘要", "修订版").replace("共享设备借用规定.md", "修订版.md")
        revised = revised.replace("confidence: medium", "source_status: effective\neffective: 2026-01-01\n"
                                  "supersedes: [共享设备借用规定摘要]\ncontested: true")
        original.with_name("修订版.md").write_text(revised, encoding="utf-8")
        self.cli("index")
        self.assertIn("未解决的矛盾", self.cli("lint"))
        result = self.cli("search", "--joint", "修订版")
        self.assertIn("存在争议", result)
        self.assertIn("effective=2026-01-01", result)
        self.assertIn("supersedes=[共享设备借用规定摘要]", result)
        self.assertIn("第三条继续执行", result)

    def test_review_dependencies_and_archive(self):
        wiki = self.vault / "wiki"
        old = wiki / "sources/共享设备借用规定摘要.md"
        raw = self.vault / "raw/notes/正式版.md"
        raw.write_text("第二条修订，第三条沿用。", encoding="utf-8")
        self.cli("stamp", str(raw))
        header = old.read_text(encoding="utf-8").split("\n---\n")[0]
        new = old.with_name("正式版.md")
        new.write_text(header.replace("共享设备借用规定摘要", "正式版")
                       .replace("共享设备借用规定.md", "正式版.md") +
                       "\nsource_status: effective\nsupersedes: [共享设备借用规定摘要]\n---\n新版。",
                       encoding="utf-8")
        summary = wiki / "concepts/汇总.md"
        summary.write_text(header.replace("type: source", "type: synthesis")
                           .replace("共享设备借用规定摘要", "汇总")
                           .replace("raw/notes/共享设备借用规定.md", "") +
                           "\n---\n见 [[设备归还期限]]。", encoding="utf-8")
        unrelated = wiki / "concepts/无关页.md"
        unrelated.write_text(summary.read_text(encoding="utf-8").replace("汇总", "无关页")
                             .replace("[[设备归还期限]]", "其他资料"), encoding="utf-8")
        report = self.cli("review")
        self.assertIn("直接引用 · wiki/concepts/设备归还期限.md", report)
        self.assertIn("间接引用 · wiki/concepts/设备归还期限.md → wiki/concepts/汇总.md", report)
        self.assertNotIn("无关页", report)
        checklist = wiki / "_meta/review.md"
        self.assertFalse(checklist.exists())
        key = re.search(r"([0-9a-f]{16}) 间接引用", report)[1]
        self.cli("review", "--sync")
        with checklist.open("a", encoding="utf-8") as stream:
            stream.write("\n- [ ] 人工记录\n")
        before = checklist.read_bytes()
        self.cli("review", "--sync")
        self.assertEqual(checklist.read_bytes(), before)
        args = ("review", "--resolve", key, "--note", "第三条沿用")
        self.cli(*args)
        self.assertIn("[x] " + key, self.cli("review"))
        raw.write_text(raw.read_text(encoding="utf-8") + "又有修改", encoding="utf-8")
        self.assertIn("依据已变化", self.cli(*args, code=1))
        self.assertIn("原件哈希变化", self.cli("review"))
        raw.write_text("又有修改", encoding="utf-8")
        self.assertIn("原件未登记哈希", self.cli("review"))
        self.cli("review", "--sync")
        updated = checklist.read_text(encoding="utf-8")
        for needle in ("第三条沿用", "人工记录", "- [ ] 间接引用"):
            self.assertIn(needle, updated)
        (wiki / "_archive").mkdir(exist_ok=True)
        old.rename(wiki / "_archive" / old.name)
        for page in (wiki / "concepts").glob("*.md"):
            page.write_text(page.read_text(encoding="utf-8").replace("[[共享设备借用规定摘要]]", "原版"),
                            encoding="utf-8")
        self.cli("index")
        self.cli("lint")
        self.assertIn("wiki/_archive/", self.cli("review"))
        self.assertNotIn("wiki/_archive/", self.cli("search", "共享设备借用规定摘要"))

    def add_version(self, name, previous):
        path = self.vault / f"wiki/sources/{name}.md"
        raw = self.vault / f"raw/notes/{name}.md"
        raw.write_text(name, encoding="utf-8")
        self.cli("stamp", str(raw))
        path.write_text(f"---\ntype: source\nsources: [raw/notes/{name}.md]\n"
                        f"supersedes: [{previous}]\n---\n{name}", encoding="utf-8")
        return path

    def test_review_all_branches_and_cycle(self):
        self.add_version("V2", "共享设备借用规定摘要")
        wiki = self.vault / "wiki"
        summary = wiki / "syntheses/C.md"
        summary.parent.mkdir(exist_ok=True)
        summary.write_text("[[A]] [[B]]", encoding="utf-8")
        for name in ("A", "B"):
            (wiki / f"concepts/{name}.md").write_text("[[共享设备借用规定摘要]]", encoding="utf-8")

        def current():
            rows = [s for s in self.cli("review").splitlines() if "→ wiki/syntheses/C.md ·" in s]
            self.assertEqual(len(rows), 1)
            return rows[0].split("] ")[1].split()[0]

        key = current()
        self.cli("review", "--sync")
        self.cli("review", "--resolve", key, "--note", "两条依据已核")
        (wiki / "concepts/D.md").write_text("无关", encoding="utf-8")
        self.assertEqual(current(), key)
        for name in ("B", "A"):
            with (wiki / f"concepts/{name}.md").open("a", encoding="utf-8") as f:
                f.write("修改")
            self.assertNotEqual(current(), key)
            key = current()
        self.cli("review", "--sync")
        self.assertIn("[ ] " + key, self.cli("review"))
        with (wiki / "concepts/B.md").open("a", encoding="utf-8") as f:
            f.write("[[C]]")
        cycle_key = current()
        self.assertNotEqual(cycle_key, key)
        self.assertEqual(current(), cycle_key)

    def test_archive_middle_version(self):
        middle = self.add_version("V2", "共享设备借用规定摘要")
        self.add_version("V3", "V2")
        self.cli("review", "--sync")
        archive = self.vault / "wiki/_archive"
        archive.mkdir(exist_ok=True)
        middle.rename(archive / middle.name)
        self.cli("review", "--sync")
        text = (self.vault / "wiki/_meta/review.md").read_text(encoding="utf-8")
        self.assertRegex(text, r"- \[ \] 直接引用 · wiki/concepts/设备归还期限.md .*→ wiki/_archive/V2.md")
        self.assertNotIn("共享设备借用规定摘要.md → wiki/sources/V3.md", text)

    def test_unreadable_raw_preserves_checklist(self):
        page = self.vault / "wiki/concepts/issue.md"
        page.write_text("---\ncontested: true\n---\n", encoding="utf-8")
        self.cli("review", "--sync")
        checklist = self.vault / "wiki/_meta/review.md"
        before = checklist.read_bytes()
        raw = self.vault / "raw/notes/共享设备借用规定.md"
        original = raw.read_bytes()
        raw.write_bytes(b"\xff")
        report = self.cli("review")
        self.assertIn("原件无法读取", report)
        self.assertIn("raw/notes/共享设备借用规定.md", report)
        self.assertIn("争议 · wiki/concepts/issue.md", report)
        self.assertIn("扫描不完整", self.cli("review", "--sync", code=1))
        key = re.search(r"([0-9a-f]{16}) 争议", report)[1]
        self.assertIn("扫描不完整", self.cli("review", "--resolve", key, "--note", "已核", code=1))
        self.assertEqual(before, checklist.read_bytes())
        raw.write_bytes(original)
        self.cli("review", "--sync")
        self.assertEqual(before, checklist.read_bytes())

    def test_lint_unreadable_raw(self):
        raw = self.vault / "raw/notes/共享设备借用规定.md"
        raw.write_bytes(b"\xff")
        report = self.cli("lint", code=1)
        self.assertIn("原件无法读取", report)
        self.assertIn(raw.name, report)
        self.assertNotIn("尚未登记哈希", report)

    def test_review_strict_dates(self):
        page = self.vault / f"wiki/concepts/{RETURN}.md"
        original = page.read_text(encoding="utf-8")
        for value in ("20000101", "2023-02-29", "2024-02-29"):
            page.write_text(original.replace("---\n", f"---\nreview_due: {value}\n", 1), encoding="utf-8")
            invalid = value != "2024-02-29"
            self.assertIn("复核日期无效" if invalid else "到期复核", self.cli("review"))
            self.assertEqual("review_due 日期无效" in self.cli("lint", code=int(invalid)), invalid)
        page.write_text(original.replace("---\n", "---\nlast_reviewed: 20240230\n", 1), encoding="utf-8")
        self.assertIn("last_reviewed=20240230", self.cli("review"))
        self.assertIn("last_reviewed 日期无效", self.cli("lint", code=1))

    def test_domains_and_due_dates(self):
        schema = self.vault / "wiki/SCHEMA.md"
        base = schema.read_text(encoding="utf-8")
        config = self.vault / "domains/示例/DOMAIN.md"
        config.parent.mkdir(parents=True)
        shutil.copyfile(CLI.parent / "domains/_template/DOMAIN.md", config)
        schema.write_text("---\ndomains: [示例]\n---\n" + base, encoding="utf-8")
        self.assertIn("领域 示例 缺少 publisher", self.cli("lint"))
        self.assertIn("缺少 publisher", self.cli("review"))
        self.assertNotIn("设备归还期限.md", self.cli("review"))
        schema.write_text(base, encoding="utf-8")
        self.assertNotIn("缺少 publisher", self.cli("lint"))
        self.assertIn("待核 0 项", self.cli("review"))
        self.assertEqual(self.titles("借出去的机器几天得还？")[0], RETURN)
        source = self.vault / "wiki/sources/共享设备借用规定摘要.md"
        source.write_text(source.read_text(encoding="utf-8").replace("type: source",
                          "type: source\nreview_due: 2020-01-01"), encoding="utf-8")
        self.assertIn("到期复核", self.cli("review"))
        schema.write_text("---\ndomains: [../invalid]\n---\n" + base, encoding="utf-8")
        self.assertIn("无效领域", self.cli("review", code=1))

    def test_missing_holiday_exception(self):
        self.cli("index")
        self.cli("lint")
        self.assertEqual(missing_clauses(self.vault), [])
        page = self.vault / "wiki/concepts" / (RETURN + ".md")
        lines = page.read_text(encoding="utf-8").splitlines(keepends=True)
        page.write_text("".join(line for line in lines if not line.startswith("依据第三条")), encoding="utf-8")
        self.cli("lint")
        self.assertEqual(missing_clauses(self.vault), [("第三条", RETURN)])

    def test_duplicate_and_missing_source(self):
        source = self.vault / "raw/notes/共享设备借用规定.md"
        before = source.read_bytes()
        self.cli("stamp", str(source))
        self.assertEqual(before, source.read_bytes())
        self.assertNotIn("请核对摄取进度", self.cli("lint"))
        (self.vault / "wiki/sources/共享设备借用规定摘要.md").unlink()
        self.assertIn("请核对摄取进度", self.cli("lint", code=1))

    @unittest.skipUnless(shutil.which("git"), "需要 Git")
    def test_temporary_vault_undo(self):
        subprocess.run(["git", "init", "-q"], cwd=self.vault, check=True, timeout=30)
        self.cli("checkpoint", "测试前")
        page = self.vault / "wiki/concepts/设备归还期限.md"
        previous = page.read_text(encoding="utf-8")
        page.write_text(previous + "\n临时更新\n", encoding="utf-8")
        self.cli("commit", "临时测试", "--type", "update")
        self.cli("undo")
        self.assertEqual(page.read_text(encoding="utf-8"), previous)


if __name__ == "__main__":
    unittest.main()
