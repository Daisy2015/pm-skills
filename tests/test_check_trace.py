"""check_trace.py 静态检查回归测试（fixture 为临时目录，不写入包内文件）。"""
import contextlib
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

TESTS = Path(__file__).resolve().parent
BASE = TESTS.parent
sys.path.insert(0, str(TESTS))
sys.path.insert(0, str(BASE / 'tools'))
from workspace_temp import WorkspaceTemporaryDirectory
import check_trace

BRD = """# 业务需求文档

## 能力清单

| 编号 | 能力 | 本期判定 | 状态 |
| --- | --- | --- | --- |
| R01 | 压裂参数优选 | 本期 | 生效 |

## 验收基线

| 编号 | 验收内容 |
| --- | --- |
| AC01 | 推荐值可追溯 |

## 关键规则

| 编号 | 规则 |
| --- | --- |
| BR-001 | 推荐必须来自入选邻井 |
"""

FEATURE_MAP = """# 功能与资源映射

| 项 | 内容 |
| --- | --- |
| 平台映射状态 | 待补（资料缺失） |

## 功能清单

| 功能编号 | 功能名称 | 优先级 | 承载方式 |
| --- | --- | --- | --- |
| FR-001 | 压裂参数优选 | P0 | 待核 |

## 功能详情

### FR-001 压裂参数优选（P0）
- 来源需求：R01
- 触发：工程师发起优选
- 关联资源：业务口径
- 承载方式：待核
- 数据需求：DF-001
- 关键字段：井号
- 用途：生成推荐
- 处理逻辑：按权重计算
- 输出：推荐方案
- 失败：提示原因
- 接口状态：未核
"""

DATA_SPEC = """# 数据规格

## 数据项定义

| 编号 | 数据项 | 口径与来源 | 状态 |
| --- | --- | --- | --- |
| DF-001 | 井号 | 生产日报 | 业务口径 |
"""

FILES = {
    's1/brd.md': BRD,
    's2/feature-map.md': FEATURE_MAP,
    's2/data-spec.md': DATA_SPEC,
}

READY_FEATURE = FEATURE_MAP.replace(
    '| 平台映射状态 | 待补（资料缺失） |', '| 平台映射状态 | 已核 |').replace(
    '| P0 | 待核 |', '| P0 | 直接复用 |').replace(
    '- 承载方式：待核', '- 承载方式：直接复用（CAP-001 READY）').replace(
    '- 接口状态：未核', '- 接口状态：READY')

READY_MBU = """# 功能与平台接口映射

## 功能与平台节点

| 功能 | 平台节点 | 说明 |
| --- | --- | --- |
| FR-001 | 压裂参数优选 | 推荐查询 |

## 接口能力

| 编号 | 状态 | 证据等级 | 证据 | 功能 | 方法与路径 | 使用的字段 | 粒度与主键 | 权限 | 空结果 | 无权限 | 超时 | 备注 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CAP-001 | READY | E2 | E2 真实联调响应 | FR-001 | GET /jmodel/api/wells | 井号、井距 | 井号 | 登录用户可读 | 空列表 | 403 提示 | 30 秒提示 | 已确认 |
"""

DECISIONS = """
## 待确认与决策

| 编号 | 内容 | 状态 |
| --- | --- | --- |
| Q02 | 线下导入方式 | 待确认 |
| D01 | 按线下导入处理 | 已确认 |
"""


class CheckTraceTest(unittest.TestCase):
    def setUp(self):
        temporary = WorkspaceTemporaryDirectory(prefix='check-trace-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for rel, text in FILES.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8')

    def _write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')

    def _ready(self):
        self._write('s2/feature-map.md', READY_FEATURE)
        self._write('s2/mbu-api-map.md', READY_MBU)

    def _run_cli(self, *argv):
        out = io.StringIO()
        with mock.patch.object(sys, 'argv', ['check_trace.py', *argv]), \
                contextlib.redirect_stdout(out):
            code = check_trace.main()
        return code, out.getvalue()

    def test_valid_s2_fixture_passes(self):
        errors, warnings = check_trace.check(self.root, 's2')
        self.assertEqual(errors, [])
        self.assertTrue(any('平台资料待补' in w for w in warnings))

    def test_missing_required_file_reported(self):
        (self.root / 's2/data-spec.md').unlink()
        errors, _ = check_trace.check(self.root, 's2')
        normalized = [e.replace('\\', '/') for e in errors]
        self.assertIn('缺少 s2/data-spec.md', normalized)

    def test_undefined_identifier_and_api_path_reported(self):
        path = self.root / 's2/feature-map.md'
        path.write_text(
            path.read_text(encoding='utf-8') + '\n## 备注\n引用 FR-999。\n接口 /service/api/wells 由后端提供。\n',
            encoding='utf-8')
        errors, _ = check_trace.check(self.root, 's2')
        joined = '\n'.join(errors)
        self.assertIn('未定义 FR-999', joined)
        self.assertIn('接口路径只能在 mbu-api-map.md', joined)

    def test_table_column_mismatch_reported(self):
        path = self.root / 's2/data-spec.md'
        path.write_text(
            DATA_SPEC.replace('| DF-001 | 井号 | 生产日报 | 业务口径 |', '| DF-001 | 井号 | 生产日报 |'),
            encoding='utf-8')
        errors, _ = check_trace.check(self.root, 's2')
        self.assertTrue(any('列数' in e for e in errors))

    def test_s2_check_ignores_downstream_prd(self):
        (self.root / 's3').mkdir(exist_ok=True)
        (self.root / 's3/prd.md').write_text('# 未完成的 PRD\n', encoding='utf-8')
        errors, _ = check_trace.check(self.root, 's2')
        self.assertEqual(errors, [])

    def test_s3_stage_delegates_to_check_prd(self):
        errors, _ = check_trace.check(self.root, 's3')
        self.assertTrue(any('check_prd.py' in e for e in errors))

    def test_cli_exit_codes_and_totals(self):
        code, out = self._run_cli('--round', str(self.root), '--stage', 's2')
        self.assertEqual(code, 0)
        self.assertIn('合计：错误 0，提醒 1', out)
        missing = self.root / 'no-such-dir'
        code, out = self._run_cli('--round', str(missing), '--stage', 's2')
        self.assertEqual(code, 2)
        self.assertIn('目录不存在', out)

    def test_impact_lists_matching_lines(self):
        code, out = self._run_cli('--round', str(self.root), '--impact', 'BR-001')
        self.assertEqual(code, 0)
        normalized = out.replace('\\', '/')
        self.assertIn('s1/brd.md:', normalized)
        self.assertIn('BR-001', out)

    def test_verified_status_requires_mbu_api_map(self):
        self._write('s2/feature-map.md', READY_FEATURE)
        errors, _ = check_trace.check(self.root, 's2')
        self.assertIn('非待补状态缺 mbu-api-map.md', errors)

    def test_valid_ready_fixture_passes(self):
        self._ready()
        errors, warnings = check_trace.check(self.root, 's2')
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])

    def test_ready_cap_requires_e2_nonempty_evidence_and_contract(self):
        self._ready()
        bad = READY_MBU.replace('E2 真实联调响应', '').replace('| 井号 | 登录用户可读 |', '| 未核 | 登录用户可读 |')
        self._write('s2/mbu-api-map.md', bad)
        errors, _ = check_trace.check(self.root, 's2')
        joined = '\n'.join(errors)
        self.assertIn('CAP-001 READY 需要 E2 和非空证据', joined)
        self.assertIn('CAP-001 READY 缺契约项：粒度与主键', joined)

    def test_partial_cap_requires_confirmed_and_blocked_note(self):
        self._ready()
        partial = READY_MBU.replace('| CAP-001 | READY | E2 | E2 真实联调响应 |', '| CAP-001 | PARTIAL | E1 | catalog 字段映射 |').replace(
            '| 已确认 |', '| 已确认：井号可查；阻塞：井距字段待确认 |')
        self._write('s2/feature-map.md', READY_FEATURE.replace('接口状态：READY', '接口状态：PARTIAL'))
        self._write('s2/mbu-api-map.md', partial)
        errors, _ = check_trace.check(self.root, 's2')
        self.assertEqual(errors, [])
        bad = partial.replace('已确认：井号可查；阻塞：井距字段待确认', '待确认')
        self._write('s2/mbu-api-map.md', bad)
        errors, _ = check_trace.check(self.root, 's2')
        self.assertIn('CAP-001 PARTIAL 需已确认和被阻塞字段', errors)

    def test_no_api_and_ambiguous_require_treatment_with_decision(self):
        self._ready()
        for state, carrier in (('NO_API', '无现成能力'), ('AMBIGUOUS', '待核')):
            feature = READY_FEATURE.replace(
                '- 承载方式：直接复用（CAP-001 READY）', f'- 承载方式：{carrier}').replace(
                '| P0 | 直接复用 |', f'| P0 | {carrier} |').replace(
                '接口状态：READY', f'接口状态：{state}\n- 无接口时的处理：见 D01 与 Q02') + DECISIONS
            self._write('s2/feature-map.md', feature)
            cap_row = '| CAP-001 | NO_API |  | catalog 无此节点 | FR-001 | - | - | - | - | - | - | - | 已确认 |'
            mbu = READY_MBU.split('| CAP-001')[0] + cap_row + '\n'
            self._write('s2/mbu-api-map.md', mbu)
            errors, _ = check_trace.check(self.root, 's2')
            self.assertEqual(errors, [], state)
            bad = feature.replace('见 D01 与 Q02', '不适用')
            self._write('s2/feature-map.md', bad)
            errors, _ = check_trace.check(self.root, 's2')
            self.assertTrue(any(f'FR-001 {state} 缺处置或关联 Q/D' in e for e in errors), errors)

    def test_pending_conflicts_with_verified_cap_and_df(self):
        self._write('s2/mbu-api-map.md', READY_MBU)
        self._write('s2/data-spec.md', DATA_SPEC.replace('| 业务口径 |', '| 已核 |'))
        errors, _ = check_trace.check(self.root, 's2')
        joined = '\n'.join(errors)
        self.assertIn('CAP-001 已有核实能力，整体应改为部分已核而非待补', joined)
        self.assertIn('DF-001 已有已核数据项，整体应为部分已核或已核，不能声明待补（资料缺失）', joined)

    def test_invalid_status_reported(self):
        self._write('s2/feature-map.md', FEATURE_MAP.replace('待补（资料缺失）', '已完成').replace('接口状态：未核', '接口状态：完成'))
        errors, _ = check_trace.check(self.root, 's2')
        joined = '\n'.join(errors)
        self.assertIn('平台映射状态必须为已核 / 部分已核 / 待补（资料缺失）', joined)
        self.assertIn('FR-001 非法或空接口状态 完成', joined)

    def test_ready_fr_requires_all_related_caps_ready(self):
        self._ready()
        partial = READY_MBU.replace('| CAP-001 | READY | E2 | E2 真实联调响应 |', '| CAP-001 | PARTIAL | E1 | catalog 字段映射 |').replace(
            '| 已确认 |', '| 已确认：井号可查；阻塞：井距字段待确认 |')
        self._write('s2/mbu-api-map.md', partial)
        errors, _ = check_trace.check(self.root, 's2')
        self.assertIn('FR-001 READY 无对应的全 READY 能力', errors)

    def test_carrier_required_in_details_and_matches_feature_list(self):
        self._write('s2/feature-map.md', FEATURE_MAP.replace('- 承载方式：待核\n', ''))
        errors, _ = check_trace.check(self.root, 's2')
        self.assertIn('FR-001 缺字段：承载方式', errors)
        self._write('s2/feature-map.md', FEATURE_MAP.replace('| P0 | 待核 |', '| P0 | 不适用 |'))
        errors, _ = check_trace.check(self.root, 's2')
        self.assertTrue(any('承载方式与功能详情不一致' in e for e in errors), errors)

    def test_invalid_carrier_reported_in_list_and_detail(self):
        feature = FEATURE_MAP.replace('| P0 | 待核 |', '| P0 | 全部复用 |').replace(
            '- 承载方式：待核', '- 承载方式：全部复用')
        self._write('s2/feature-map.md', feature)
        errors, _ = check_trace.check(self.root, 's2')
        self.assertIn('FR-001 功能清单缺合法承载方式：全部复用', errors)
        self.assertIn('FR-001 非法承载方式 全部复用', errors)

    def test_direct_reuse_requires_verified_evidence(self):
        feature = FEATURE_MAP.replace('| P0 | 待核 |', '| P0 | 直接复用 |').replace(
            '- 承载方式：待核', '- 承载方式：直接复用')
        self._write('s2/feature-map.md', feature)
        errors, _ = check_trace.check(self.root, 's2')
        joined = '\n'.join(errors)
        self.assertIn('FR-001 直接复用缺依据（需已存在 RES、已核节点或 READY/PARTIAL CAP）', joined)
        self.assertIn('FR-001 平台待补却声明承载方式 直接复用', joined)

    def test_partial_reuse_requires_evidence_and_gap_decision(self):
        feature = FEATURE_MAP.replace('| P0 | 待核 |', '| P0 | 部分复用 |').replace(
            '- 承载方式：待核', '- 承载方式：部分复用')
        self._write('s2/feature-map.md', feature)
        errors, _ = check_trace.check(self.root, 's2')
        joined = '\n'.join(errors)
        self.assertIn('FR-001 部分复用缺依据', joined)
        self.assertIn('FR-001 部分复用缺缺口说明或关联 Q/D', joined)
        self._write('s2/mbu-api-map.md', READY_MBU.replace(
            '| CAP-001 | READY | E2 | E2 真实联调响应 |', '| CAP-001 | PARTIAL | E1 | catalog 字段映射 |').replace(
            '| 已确认 |', '| 已确认：井号可查；阻塞：井距字段待确认 |'))
        self._write('s2/feature-map.md', READY_FEATURE.replace(
            '| P0 | 直接复用 |', '| P0 | 部分复用 |').replace(
            '- 承载方式：直接复用（CAP-001 READY）', '- 承载方式：部分复用').replace(
            '接口状态：READY', '接口状态：PARTIAL').replace(
            '- 失败：提示原因', '- 失败：提示原因，缺口见 Q02 与 D01') + DECISIONS)
        errors, _ = check_trace.check(self.root, 's2')
        self.assertEqual(errors, [])

    def test_no_capability_conflicts_with_verified_cap(self):
        self._ready()
        feature = READY_FEATURE.replace(
            '| P0 | 直接复用 |', '| P0 | 无现成能力 |').replace(
            '- 承载方式：直接复用（CAP-001 READY）', '- 承载方式：无现成能力').replace(
            '接口状态：READY', '接口状态：NO_API\n- 无接口时的处理：见 D01 与 Q02') + DECISIONS
        self._write('s2/feature-map.md', feature)
        errors, _ = check_trace.check(self.root, 's2')
        self.assertIn('FR-001 无现成能力与已有可复用依据冲突', errors)

    def test_direct_reuse_accepts_verified_node(self):
        self._ready()
        feature = READY_FEATURE.replace(
            '- 承载方式：直接复用（CAP-001 READY）', '- 承载方式：直接复用').replace(
            '接口状态：READY', '接口状态：PARTIAL')
        self._write('s2/feature-map.md', feature)
        self._write('s2/mbu-api-map.md',
                    "# 功能与平台接口映射\n\n## 功能与平台节点\n\n"
                    "| 功能 | 业务对象 | 平台对象与节点 | 工作域 | 使用方式 | 状态 | 证据 |\n"
                    "| --- | --- | --- | --- | --- | --- | --- |\n"
                    "| FR-001 压裂参数优选 | 井 | 压裂方案节点 | 参数优选 | 查询 | 已核 | 资源模型清单 v3 |\n")
        errors, _ = check_trace.check(self.root, 's2')
        self.assertEqual(errors, [])

    def test_direct_reuse_accepts_existing_resource(self):
        self._ready()
        feature = READY_FEATURE.replace(
            '- 关联资源：业务口径', '- 关联资源：井台账（RES-01）').replace(
            '- 承载方式：直接复用（CAP-001 READY）', '- 承载方式：直接复用').replace(
            '接口状态：READY', '接口状态：PARTIAL').replace(
            '## 功能详情',
            '## 资源清单\n\n| 资源ID | 名称 | 业务节点 | 关键字段 | 材料出处 | 状态 |\n'
            '| --- | --- | --- | --- | --- | --- |\n'
            '| RES-01 | 压裂方案 | 方案节点 | 井号 | 台账 v3 | 已存在 |\n\n## 功能详情')
        self._write('s2/feature-map.md', feature)
        self._write('s2/mbu-api-map.md', READY_MBU.split('## 接口能力')[0])
        errors, _ = check_trace.check(self.root, 's2')
        self.assertEqual(errors, [])

    def test_resource_status_must_use_current_values(self):
        feature = FEATURE_MAP.replace(
            '## 功能详情',
            '## 资源清单\n\n| 资源ID | 名称 | 业务节点 | 关键字段 | 材料出处 | 状态 |\n'
            '| --- | --- | --- | --- | --- | --- |\n'
            '| RES-01 | 压裂方案 | 方案节点 | 井号 | 台账 | 在建 |\n\n## 功能详情')
        self._write('s2/feature-map.md', feature)
        errors, _ = check_trace.check(self.root, 's2')
        self.assertTrue(any('RES-01 资源状态非法或为空：在建' in e for e in errors), errors)


if __name__ == '__main__':
    unittest.main(verbosity=2)
