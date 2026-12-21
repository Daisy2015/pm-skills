"""S2 样例 data-spec 回归：指标公式只在 S1/S3 定义，不在 S2 数据项口径中展开。"""
import re
import sys
import unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA_SPEC = BASE / "examples" / "round-001" / "s2" / "data-spec.md"
sys.path.insert(0, str(BASE / "tools"))
import check_trace
FORMULA_MARKERS = ("归一化", "加权平均", "极差", "四舍五入", "保留 1 位小数", "保留1位小数", "×", "÷", "=", "*", "+")


class ExampleDataSpecTest(unittest.TestCase):
    def test_data_spec_leaves_formulas_to_s1_and_s3(self):
        text = DATA_SPEC.read_text(encoding="utf-8")
        self.assertIn("指标与算法公式在 S3 PRD 定义", text)
        rows = [line for line in text.splitlines() if re.match(r"^\| DF-\d{3} \|", line)]
        self.assertGreaterEqual(len(rows), 30)
        for line in rows:
            cols = [cell.strip() for cell in line.strip().strip("|").split("|")]
            df_id, source = cols[0], cols[7]
            for marker in FORMULA_MARKERS:
                self.assertNotIn(marker, source, f"{df_id} 口径与来源含公式片段 {marker!r}: {source}")

    def test_data_spec_points_calculated_items_to_s1_rules(self):
        text = DATA_SPEC.read_text(encoding="utf-8")
        rows = [line for line in text.splitlines() if re.match(r"^\| DF-\d{3} \|", line)]
        referenced = [line for line in rows if "S1 BR-002" in line]
        self.assertGreaterEqual(len(referenced), 15)

    def test_feature_map_example_passes_trace_check(self):
        errors, _ = check_trace.check(BASE / "examples" / "round-001", "s2")
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
