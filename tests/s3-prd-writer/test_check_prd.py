"""check_prd.py 的 S3 结构与追溯检查回归测试。"""
import io
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "s3-prd-writer"
sys.path.insert(0, str(SKILL / "scripts"))
import check_prd  # noqa: E402


class CheckPrdTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.round = Path(self._tmp.name) / "round-001"
        shutil.copytree(ROOT / "examples" / "round-001", self.round)

    def tearDown(self):
        self._tmp.cleanup()

    def edit(self, rel, old, new, count=1):
        path = self.round / rel
        text = path.read_text(encoding="utf-8")
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, count), encoding="utf-8")

    def errors(self):
        result = check_prd.check(self.round)
        return result["errors"]

    def test_example_round_passes(self):
        result = check_prd.check(self.round)
        self.assertTrue(result["ok"], result["errors"])
        self.assertEqual(result["errors"], [])
        self.assertEqual(len(result["warnings"]), 2)

    def test_template_headings_are_accepted(self):
        template = (SKILL / "assets" / "prd-template.md").read_text(encoding="utf-8")
        self.assertTrue(check_prd.FR_HEAD_RE.search(template))
        self.assertTrue(check_prd.PAGE_HEAD_RE.search(template))

    def test_table_and_id_parsing(self):
        tables = check_prd.parse_tables(
            "## 功能总览\n\n| 编号 | 本期判定 |\n| --- | --- |\n| FR-001 | 本期 |\n"
        )
        self.assertEqual(tables[0].rows[0], ["FR-001", "本期"])
        self.assertEqual(check_prd.fr_ids("### FR-001 名称（P0）\n"), {"FR-001"})
        self.assertEqual(check_prd.ids("见 DF-001，不是 XDF-009"), ["DF-001"])

    def test_missing_function_overview_is_reported(self):
        self.edit("s3/prd.md", "### 功能总览", "### 功能概览")
        errors = self.errors()
        self.assertIn("prd.md 缺功能总览表", errors)
        self.assertIn("prd.md 缺模板小节：功能总览", errors)

    def test_missing_template_subsection_is_reported(self):
        self.edit("s3/prd.md", "### 方案原则", "### 原则")
        self.assertIn("prd.md 缺模板小节：方案原则", self.errors())

    def test_unknown_and_missing_fr_are_reported(self):
        self.edit("s3/prd.md", "### FR-001 筛选可比邻井（P0）", "### FR-099 筛选可比邻井（P0）")
        errors = self.errors()
        self.assertIn("FR-001 缺 PRD 逐功能定义标题", errors)
        self.assertIn("PRD 新增未回写 S2 的 FR-099", errors)

    def test_fr_without_page_or_backend_is_reported(self):
        self.edit(
            "s3/prd.md",
            "| P-04 | 优选方案 | 邻井优选 | 压裂工程师 | P-03 下一步或顶部导航；返回 P-03 | 保存、确认与导出优选方案（FR-004） |",
            "| P-04 | 优选方案 | 邻井优选 | 压裂工程师 | P-03 下一步或顶部导航；返回 P-03 | 保存、确认与导出优选方案 |",
        )
        self.assertIn("FR-004 无页面或后台能力承接", self.errors())

    def test_missing_fr_interface_status_is_reported(self):
        self.edit(
            "s3/prd.md",
            "| 平台与接口限制 | 平台映射状态待补（资料缺失）；接口状态未核（待 Q06） |",
            "| 平台与接口限制 | 平台映射状态待补（资料缺失） |",
        )
        self.assertIn("PRD FR-001 未写 S2 接口状态 未核", self.errors())

    def test_fr_interface_status_mismatch_is_reported(self):
        self.edit(
            "s3/prd.md",
            "| 平台与接口限制 | 平台映射状态待补（资料缺失）；接口状态未核（待 Q06） |",
            "| 平台与接口限制 | 平台映射状态待补（资料缺失）；接口状态 READY（待 Q06） |",
        )
        self.assertIn("PRD FR-001 的接口状态与 S2 不一致（S2=未核）", self.errors())

    def test_interface_status_is_read_from_field_not_prose(self):
        self.edit(
            "s3/prd.md",
            "### FR-002 查看并勾选邻井对比（P0）",
            "平台映射状态待补，测试环境标记 READY。\n\n### FR-002 查看并勾选邻井对比（P0）",
        )
        self.assertEqual(self.errors(), [])

    def test_non_ready_status_needs_disposition(self):
        self.edit(
            "s3/prd.md",
            "| 平台与接口限制 | 平台映射状态待补（资料缺失）；接口状态未核（待 Q06） |",
            "| 平台与接口限制 | 接口状态未核 |",
        )
        self.assertIn("PRD FR-001 未写接口限制与处置（S2=未核）", self.errors())

    def test_missing_mbu_when_platform_not_pending_is_reported(self):
        self.edit("s2/feature-map.md", "| 平台映射状态 | 待补（资料缺失） |", "| 平台映射状态 | 已核 |")
        self.assertIn("平台映射状态非待补，缺 s2/mbu-api-map.md", self.errors())

    def test_duplicate_fr_heading_is_reported(self):
        with (self.round / "s3" / "prd.md").open("a", encoding="utf-8") as fh:
            fh.write("\n### FR-001 筛选可比邻井（P0）\n\n重复。\n")
        self.assertIn("prd.md 存在重复 FR 标题：FR-001", self.errors())

    def test_duplicate_page_row_is_reported(self):
        path = self.round / "s3" / "prd.md"
        lines = path.read_text(encoding="utf-8").splitlines()
        row = next(line for line in lines if line.startswith("| P-01 | 优选工作台首页"))
        lines.insert(lines.index(row) + 1, row)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.assertIn("prd.md 页面清单存在重复页面行：P-01", self.errors())

    def test_duplicate_acceptance_row_is_reported(self):
        path = self.round / "s3" / "prd.md"
        lines = path.read_text(encoding="utf-8").splitlines()
        row = next(line for line in lines if line.startswith("| AC-FR-001-01 |"))
        lines.insert(lines.index(row) + 1, row)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.assertIn("prd.md 验收场景存在重复验收编号：AC-FR-001-01", self.errors())

    def test_unknown_prd_df_reference_is_reported(self):
        with (self.round / "s3" / "prd.md").open("a", encoding="utf-8") as fh:
            fh.write("\n依赖 DF-099。\n")
        self.assertIn("prd.md 的 DF-099 未在数据项定义中登记", self.errors())

    def test_invalid_review_conclusion_is_reported(self):
        self.edit("s3/review.md", "**审查结论：需修改。**", "**审查结论：待评审。**")
        self.assertIn("review.md 的审查结论必须为 通过 或 需修改", self.errors())

    def test_pass_with_open_p1_is_reported(self):
        self.edit("s3/review.md", "**审查结论：需修改。**", "**审查结论：通过。**")
        errors = self.errors()
        self.assertIn("review.md 结论为通过但仍有未关闭的 P1 问题", errors)

    def test_non_current_feature_has_no_detail(self):
        self.edit(
            "s3/prd.md",
            "| FR-004 | 保存、确认、导出与重新优选压裂方案，保留历史方案 | 邻井优选 | P0 | 本期 |",
            "| FR-004 | 保存、确认、导出与重新优选压裂方案，保留历史方案 | 邻井优选 | P0 | 可延后 |",
        )
        self.assertIn("非本期或已废弃功能 FR-004 不应有 PRD 逐功能定义", self.errors())

    def test_pass_requires_independent_review(self):
        self.edit("s3/review.md", "**审查结论：需修改。**", "**审查结论：通过。**")
        self.edit("s3/review.md", "| 等待确认 |", "| 已修复 |")
        errors = self.errors()
        self.assertIn("review.md 未独立审查（是否独立审查：否）不得判为通过", errors)
        self.assertNotIn("review.md 结论为通过但仍有未关闭的 P1 问题", errors)

    def test_independent_review_passes(self):
        self.edit("s3/review.md", "**审查结论：需修改。**", "**审查结论：通过。**")
        self.edit(
            "s3/review.md",
            "| 是否独立审查 | 否（编写者会话内自检） |",
            "| 是否独立审查 | 是（独立审查） |",
        )
        self.edit("s3/review.md", "| 等待确认 |", "| 已修复 |")
        self.assertEqual(self.errors(), [])

    def test_missing_independent_review_field_is_reported(self):
        path = self.round / "s3" / "review.md"
        lines = path.read_text(encoding="utf-8").splitlines()
        kept = [line for line in lines if not line.startswith("| 是否独立审查 |")]
        path.write_text("\n".join(kept) + "\n", encoding="utf-8")
        self.assertIn("review.md 缺“是否独立审查”字段", self.errors())

    def test_invalid_independent_review_value_is_reported(self):
        self.edit(
            "s3/review.md",
            "| 是否独立审查 | 否（编写者会话内自检） |",
            "| 是否独立审查 | 待定 |",
        )
        self.assertIn("review.md 的“是否独立审查”字段必须取值 是 或 否", self.errors())

    def test_needs_revision_without_issue_is_reported(self):
        path = self.round / "s3" / "review.md"
        lines = path.read_text(encoding="utf-8").splitlines()
        kept = [line for line in lines if not line.startswith("| P1 |")]
        path.write_text("\n".join(kept) + "\n", encoding="utf-8")
        self.assertIn("review.md 结论为需修改但问题列表为空", self.errors())

    def test_prd_review_record_is_rejected(self):
        with (self.round / "s3" / "prd.md").open("a", encoding="utf-8") as fh:
            fh.write("\n## 评审记录\n\n自检通过。\n")
        self.assertIn("评审结论只在 review.md 记录，prd.md 不设评审记录", self.errors())

    def test_duplicate_df_definition_is_reported(self):
        path = self.round / "s2" / "data-spec.md"
        lines = path.read_text(encoding="utf-8").splitlines()
        row = next(line for line in lines if line.startswith("| DF-001 |"))
        i = lines.index(row)
        lines.insert(i + 1, row)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.assertTrue(
            any(e.startswith("数据项定义存在重复 DF 定义：DF-001") for e in self.errors())
        )

    def test_s1_acceptance_not_traced_is_reported(self):
        path = self.round / "s3" / "prd.md"
        path.write_text(path.read_text(encoding="utf-8").replace("AC03", "AC01"), encoding="utf-8")
        self.assertIn("AC03 未在功能级验收表承接", self.errors())

    def test_cap_status_mismatch_is_reported(self):
        (self.round / "s2" / "mbu-api-map.md").write_text(
            "# 接口能力\n\n## 接口能力\n\n"
            "| 编号 | 接口能力 | 状态 |\n| --- | --- | --- |\n"
            "| CAP-001 | 邻井查询 | READY |\n",
            encoding="utf-8",
        )
        path = self.round / "s3" / "prd.md"
        path.write_text(path.read_text(encoding="utf-8") + "\n接口能力：CAP-001 READY。\n", encoding="utf-8")
        self.assertFalse(self.errors())
        (self.round / "s2" / "mbu-api-map.md").write_text(
            (self.round / "s2" / "mbu-api-map.md").read_text(encoding="utf-8").replace("| READY |", "| PARTIAL |"),
            encoding="utf-8",
        )
        self.assertIn("PRD CAP-001 的接口状态与 S2 不一致（S2=PARTIAL）", self.errors())

    def test_baseline_revision_not_logged_is_reported(self):
        baseline = Path(self._tmp.name) / "round-000"
        shutil.copytree(self.round, baseline)
        self.edit(
            "s2/data-spec.md",
            "整体见「关键对象契约」；井号",
            "整体见「关键对象契约（修订）」；井号",
        )
        errors = check_prd.check(self.round, baseline)["errors"]
        self.assertIn("data-spec.md 新增或修订 DF-001 未在修订记录登记", errors)

    def test_baseline_numbering_must_continue(self):
        baseline = Path(self._tmp.name) / "round-000"
        shutil.copytree(self.round, baseline)
        with (self.round / "s3" / "prd.md").open("a", encoding="utf-8") as fh:
            fh.write("\n## 附录 Q00\n")
        errors = check_prd.check(self.round, baseline)["errors"]
        self.assertIn("新增编号 Q00 未接续基线 Q 最大号", errors)

    def test_baseline_deprecated_id_reuse_is_reported(self):
        baseline = Path(self._tmp.name) / "round-000"
        shutil.copytree(self.round, baseline)
        feature = baseline / "s2" / "feature-map.md"
        feature.write_text(
            feature.read_text(encoding="utf-8").replace(
                "### FR-004 保存、确认与导出优选方案（P0）",
                "### FR-004 保存、确认与导出优选方案（P0）（已废弃）",
                1,
            ),
            encoding="utf-8",
        )
        errors = check_prd.check(self.round, baseline)["errors"]
        self.assertIn("编号 FR-004 已废弃后不得复用", errors)

    def test_inventory_reports_documents_and_diff(self):
        baseline = Path(self._tmp.name) / "round-000"
        shutil.copytree(self.round, baseline)
        path = self.round / "s2" / "data-spec.md"
        path.write_text(
            path.read_text(encoding="utf-8").replace("整体见「关键对象契约」", "整体见「关键对象契约（修订）」", 1),
            encoding="utf-8",
        )
        result = check_prd.inventory(self.round, baseline)
        self.assertTrue(result["ok"], result["errors"])
        self.assertEqual(result["documents"]["s2_feature"]["platform_status"], "待补（资料缺失）")
        self.assertIn("s2_data:DF-001", result["diff"]["modified"])

    def test_inventory_reports_missing_upstream(self):
        (self.round / "s1" / "brd.md").unlink()
        result = check_prd.inventory(self.round)
        self.assertFalse(result["ok"])
        self.assertIn("缺少 s1/brd.md", result["errors"])

    def test_exit_codes(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(check_prd.main(["--round", str(self.round)]), 0)
        self.edit("s3/review.md", "**审查结论：需修改。**", "**审查结论：待评审。**")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(check_prd.main(["--round", str(self.round)]), 1)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(check_prd.main(["--round", str(self.round / "missing")]), 2)

    def test_baseline_missing_required_doc_is_error(self):
        baseline = Path(self._tmp.name) / "round-000"
        shutil.copytree(self.round, baseline)
        (baseline / "s1" / "brd.md").unlink()
        result = check_prd.check(self.round, baseline)
        self.assertFalse(result["ok"])
        self.assertIn("基线缺必需文件：s1/brd.md", result["errors"])
        self.assertFalse(any("未接续基线" in e for e in result["errors"]))

    def test_inventory_missing_baseline_doc_is_error(self):
        baseline = Path(self._tmp.name) / "round-000"
        shutil.copytree(self.round, baseline)
        (baseline / "s2" / "data-spec.md").unlink()
        result = check_prd.inventory(self.round, baseline)
        self.assertFalse(result["ok"])
        self.assertIn("基线缺必需文件：s2/data-spec.md", result["errors"])
        self.assertNotIn("diff", result)

    def test_inventory_removed_id_is_reported(self):
        baseline = Path(self._tmp.name) / "round-000"
        shutil.copytree(self.round, baseline)
        path = self.round / "s2" / "data-spec.md"
        lines = path.read_text(encoding="utf-8").splitlines()
        kept = [line for line in lines if not line.startswith("| DF-034 |")]
        self.assertLess(len(kept), len(lines))
        path.write_text("\n".join(kept) + "\n", encoding="utf-8")
        result = check_prd.inventory(self.round, baseline)
        self.assertIn("s2_data:DF-034", result["diff"]["removed"])


if __name__ == "__main__":
    unittest.main()
