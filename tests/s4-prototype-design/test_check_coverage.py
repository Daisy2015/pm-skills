"""check_coverage.py 静态覆盖检查回归测试（fixture 为临时目录，不写入包内文件）。"""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

TESTS = Path(__file__).resolve().parents[1]
BASE = TESTS.parent
sys.path.insert(0, str(TESTS))
sys.path.insert(0, str(BASE / 's4-prototype-design' / 'scripts'))
from workspace_temp import WorkspaceTemporaryDirectory
import check_coverage

BRD = """# 业务需求文档

## 能力清单

| 编号 | 能力 | 本期判定 | 状态 |
| --- | --- | --- | --- |
| R01 | 压裂参数优选 | 本期 | 生效 |
"""

FEATURE_MAP = """# 功能与资源映射

| 项 | 内容 |
| --- | --- |
| 平台映射状态 | 待补（资料缺失） |

## 功能清单

| 功能编号 | 功能名称 | 优先级 |
| --- | --- | --- |
| FR-001 | 压裂参数优选 | P0 |

## 功能详情

### FR-001 压裂参数优选（P0）
- 来源需求：R01
- 接口状态：未核
"""

DATA_SPEC = """# 数据规格

## 数据项定义

| 编号 | 数据项 | 数据项名称 | 口径与来源 | 状态 |
| --- | --- | --- | --- | --- |
| DF-001 | 井号 | 井号 | 生产日报 | 业务口径 |
"""

PRD = """# 产品需求规格说明书

## 页面清单

| 页面 | 说明 |
| --- | --- |
| P-01 | 首页 |
"""

PAGE_SPEC = """# 页面规格

## 文档信息

| 项 | 内容 |
| --- | --- |
| 上游版本 | s1/brd.md v0.1、s2/feature-map.md v0.1、s2/data-spec.md v0.1、s3/prd.md v0.1 |
| 用途与范围 | 开发交接；完整页面 |
| 输入类型 | 只有文字 |
| 平台映射状态 | 待补（资料缺失） |
| 产品归属 | 压裂参数优选 |
| 主题 | 默认主题 |
| 设计资源状态 | 待核 |
| 交付级别 | 结构草稿 |
| 主预览 | prototype/index.html |
| 已知限制 | 全部为模拟数据 |

## 覆盖与演示

| 需求 | 载体 | 说明 |
| --- | --- | --- |
| FR-001 | P-01 | 演示 |
"""

SAMPLE = """# 样例数据

### SD-01 初始状态

| 数据项 | 值 |
| --- | --- |
| DF-001 | 永页1-12HF |
"""

HANDOFF = """# 开发交接

| 项 | 内容 |
| --- | --- |
| 工作源 | prototype/index.html、page-spec.md、sample-data.md |
| 主预览 | prototype/index.html |
| 构建命令与结果 | 无需构建；静态检查通过 |
| 启动方式 | 直接浏览器打开 prototype/index.html |
| 资源版本 | 本次编写 |
| 模拟与未实现范围 | 全部为模拟数据 |
| 新增依赖候选 | 无 |

## 2. 实际资源

| 类别 | 实际引用路径 | 用途 | 资源版本 | 加载 / 核验结果 |
| --- | --- | --- | --- | --- |
| 样式 | assets/app.css | 布局 | v1 | 静态引用存在 |
"""

PAGE_HTML = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>首页</title>
<link rel="stylesheet" href="../assets/app.css">
</head>
<body>
<!-- page-spec
page: P-01
name: 首页
functions: FR-001
task: 查看推荐
entry: /home
roles: 工程师
capabilities: 未核（平台资料待补），仅模拟
states: 初始
scenarios: SD-01
questions: 无
route: /home
-->
<div data-page="/home">
  <div data-region="main" data-df="DF-001">
    <button data-op="refresh">刷新</button>
  </div>
</div>
</body>
</html>
"""

INDEX_HTML = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>入口</title></head><body><p>入口</p></body></html>
"""

CSS = ".card { color: #111; }\n"

FILES = {
    's1/brd.md': BRD,
    's2/feature-map.md': FEATURE_MAP,
    's2/data-spec.md': DATA_SPEC,
    's3/prd.md': PRD,
    's4/page-spec.md': PAGE_SPEC,
    's4/sample-data.md': SAMPLE,
    's4/handoff.md': HANDOFF,
    's4/assets/app.css': CSS,
    's4/prototype/P-01-home.html': PAGE_HTML,
    's4/prototype/index.html': INDEX_HTML,
}


class CheckCoverageTest(unittest.TestCase):
    def setUp(self):
        temporary = WorkspaceTemporaryDirectory(prefix='check-coverage-')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        for rel, text in FILES.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8')

    def _run_cli(self, *argv):
        out = io.StringIO()
        with mock.patch.object(sys, 'argv', ['check_coverage.py', *argv]), \
                contextlib.redirect_stdout(out):
            code = check_coverage.main()
        return code, out.getvalue()

    def _append_data_spec(self, extra):
        path = self.root / 's2/data-spec.md'
        path.write_text(
            path.read_text(encoding='utf-8') + '\n\n## 修订记录（有变更时填写）\n\n' + extra,
            encoding='utf-8')

    def _revision_table(self, row):
        return (
            '| 定义名称 | 修订阶段 | 原值或原版本 | 新值 | 依据或决策 | 影响范围 | 修订人及时间 |\n'
            '| --- | --- | --- | --- | --- | --- | --- |\n'
            + row + '\n')

    def test_valid_fixture_passes_and_builds_mapping(self):
        errors, warnings, mapping = check_coverage.check(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(mapping, [('P-01', 'main', '未标注', 'DF-001', '井号', '')])
        self.assertTrue(any('不替代' in w for w in warnings))

    def test_missing_upstream_file_reported(self):
        (self.root / 's2/data-spec.md').unlink()
        errors, _warnings, _mapping = check_coverage.check(self.root)
        self.assertIn('缺少 s2/data-spec.md', errors)

    def test_route_mismatch_reported(self):
        page = self.root / 's4/prototype/P-01-home.html'
        page.write_text(PAGE_HTML.replace('route: /home', 'route: /other'), encoding='utf-8')
        errors, _warnings, _mapping = check_coverage.check(self.root)
        self.assertTrue(any('根 data-page' in e for e in errors))

    def test_unregistered_df_reported(self):
        page = self.root / 's4/prototype/P-01-home.html'
        page.write_text(PAGE_HTML.replace('data-df="DF-001"', 'data-df="DF-001,DF-999"'), encoding='utf-8')
        errors, _warnings, _mapping = check_coverage.check(self.root)
        self.assertTrue(any('DF-999 未在 S2 数据项定义中登记' in e for e in errors))

    def test_check_only_does_not_write_and_default_writes_mapping(self):
        spec = self.root / 's4/page-spec.md'
        code, _out = self._run_cli('--round', str(self.root), '--check-only')
        self.assertEqual(code, 0)
        self.assertNotIn('界面区域与数据项映射', spec.read_text(encoding='utf-8'))
        code, out = self._run_cli('--round', str(self.root))
        self.assertEqual(code, 0)
        text = spec.read_text(encoding='utf-8')
        self.assertIn('## 界面区域与数据项映射', text)
        self.assertIn('DF-001 井号', text)
        self.assertIn('界面映射已生成', out)

    def test_exploration_skips_coverage_table(self):
        spec = self.root / 's4/page-spec.md'
        spec.write_text(PAGE_SPEC.split('\n## 覆盖与演示')[0] + '\n', encoding='utf-8')
        errors, _warnings, _mapping = check_coverage.check(self.root, 'delivery')
        self.assertIn('page-spec.md 缺已填写的覆盖与演示表', errors)
        errors, _warnings, _mapping = check_coverage.check(self.root, 'exploration')
        self.assertEqual(errors, [])

    def test_missing_round_dir_returns_2(self):
        code, out = self._run_cli('--round', str(self.root / 'no-such-dir'))
        self.assertEqual(code, 2)
        self.assertIn('目录不存在', out)

    def test_revision_record_accepts_s2_columns(self):
        self._append_data_spec(self._revision_table(
            '| 井号 | S4 | 井号 | 井号（补录） | 演示需要 | P-01 | 张三 2026-12-18 |'))
        errors, _warnings, _mapping = check_coverage.check(self.root)
        self.assertEqual(errors, [])

    def test_revision_record_requires_impact_and_stage(self):
        self._append_data_spec(self._revision_table(
            '| 井号 | S9 | 井号 | 井号（补录） | 演示需要 |  | 张三 2026-12-18 |'))
        errors, _warnings, _mapping = check_coverage.check(self.root)
        self.assertIn('修订记录缺合法修订阶段', errors)
        self.assertIn('修订记录缺原值、新值、依据或决策、影响范围或修订人及时间', errors)

    def test_duplicate_revision_section_reported(self):
        self._append_data_spec(self._revision_table(
            '| 井号 | S4 | 井号 | 井号（补录） | 演示需要 | P-01 | 张三 2026-12-18 |'))
        path = self.root / 's2/data-spec.md'
        text = path.read_text(encoding='utf-8')
        path.write_text(text + '\n## 修订记录（有变更时填写）\n\n无变更。\n', encoding='utf-8')
        errors, _warnings, _mapping = check_coverage.check(self.root)
        self.assertIn('重复修订记录章节，不能隐藏或分散当前修订依据', errors)

    def test_revision_duplicate_definition_reported(self):
        self._append_data_spec(self._revision_table(
            '| 井号 | S4 | 井号 | 井号（补录） | 演示需要 | P-01 | 张三 2026-12-18 |\n'
            '| 井号 | S4 | 井号 | 井号（二次） | 演示需要 | P-01 | 张三 2026-12-18 |'))
        errors, _warnings, _mapping = check_coverage.check(self.root)
        self.assertIn('修订记录重复定义 井号', errors)

    def test_malformed_table_rows_are_reported(self):
        self._append_data_spec(
            '| 定义名称 | 修订阶段 | 原值或原版本 | 新值 | 依据或决策 | 影响范围 | 修订人及时间 |\n'
            '| --- | --- | --- | --- | --- | --- | --- |\n'
            '| 井号 | S4 | 井号 |\n')
        errors, _warnings, _mapping = check_coverage.check(self.root)
        self.assertTrue(any('修订记录表 有 1 行列数与表头不一致' in e for e in errors))

    def test_page_spec_requires_all_design_basis_fields(self):
        path = self.root / 's4/page-spec.md'
        path.write_text(PAGE_SPEC.replace('| 已知限制 | 全部为模拟数据 |\n', ''), encoding='utf-8')
        errors, _warnings, _mapping = check_coverage.check(self.root)
        self.assertIn('page-spec.md 缺实际填写的 已知限制', errors)

    def test_handoff_requires_start_mode_and_dependency_field(self):
        path = self.root / 's4/handoff.md'
        path.write_text(HANDOFF.replace('| 新增依赖候选 | 无 |\n', ''), encoding='utf-8')
        errors, _warnings, _mapping = check_coverage.check(self.root)
        self.assertIn('handoff.md 缺实际填写的 新增依赖候选', errors)

    def test_sample_cap_claim_must_match_s2(self):
        (self.root / 's2/mbu-api-map.md').write_text(
            '## 接口能力\n\n'
            '| 编号 | 功能名称 | 状态 |\n'
            '| --- | --- | --- |\n'
            '| CAP-001 | FR-001 筛选 | 未核 |\n',
            encoding='utf-8')
        sample = self.root / 's4/sample-data.md'
        sample.write_text(SAMPLE + '\n能力：CAP-001 READY\n', encoding='utf-8')
        errors, _warnings, _mapping = check_coverage.check(self.root)
        self.assertIn('sample-data.md CAP-001 状态与 S2 不一致', errors)

    def test_handoff_resource_version_checked_when_pack_given(self):
        pack = self.root / 'design-pack'
        pack.mkdir()
        (pack / 'manifest.json').write_text(json.dumps({'name': 'p', 'version': '9.9.9'}), encoding='utf-8')
        errors, _warnings, _mapping = check_coverage.check(self.root, 'delivery', str(pack))
        self.assertIn('handoff.md 资源版本未记录设计资源根版本 9.9.9', errors)

    def test_baseline_rejects_non_continuing_page_and_sd_numbers(self):
        base = self.root / 'baseline'
        (base / 's3').mkdir(parents=True)
        (base / 's4').mkdir()
        (base / 's3/prd.md').write_text(
            '# PRD\n\n## 页面清单\n\n| 页面 | 说明 |\n| --- | --- |\n| P-02 | 原页面 |\n',
            encoding='utf-8')
        (base / 's4/sample-data.md').write_text('## SD-02 原场景\n', encoding='utf-8')
        (base / 's4/id-map.md').write_text(
            '| 源版本 | 旧编号 | 含义 | 新编号或保留值 | 说明 |\n'
            '| --- | --- | --- | --- | --- |\n'
            '| S3 v0.1 | P-02 | 旧页面 | P-02 | 保留 |\n',
            encoding='utf-8')
        errors, _warnings, _mapping = check_coverage.check(self.root, baseline=str(base))
        self.assertIn('新增页面编号 P-01 未在基线最大 P-02 后续号', errors)
        self.assertIn('新增样例场景编号 SD-01 未在基线最大 SD-02 后续号', errors)

    def test_baseline_rejects_retired_old_id(self):
        base = self.root / 'baseline'
        (base / 's3').mkdir(parents=True)
        (base / 's4').mkdir()
        (base / 's3/prd.md').write_text('# PRD\n\n## 页面清单\n\n| 页面 | 说明 |\n| --- | --- |\n| P-01 | 原页面 |\n', encoding='utf-8')
        (base / 's4/sample-data.md').write_text('## SD-01 原场景\n', encoding='utf-8')
        (base / 's4/id-map.md').write_text(
            '| 源版本 | 旧编号 | 含义 | 新编号或保留值 | 说明 |\n'
            '| --- | --- | --- | --- | --- |\n'
            '| S3 v0.1 | P-01 | 旧页面 | P-09 | 迁移 |\n',
            encoding='utf-8')
        errors, _warnings, _mapping = check_coverage.check(self.root, baseline=str(base))
        self.assertTrue(any('仍使用已迁移旧编号 P-01，应为 P-09' in e for e in errors))

    def test_json_failure_is_single_document(self):
        out = io.StringIO()
        with mock.patch.object(check_coverage, 'check', side_effect=RuntimeError('boom')):
            with mock.patch.object(sys, 'argv', ['check_coverage.py', '--round', str(self.root), '--json']), \
                    contextlib.redirect_stdout(out):
                code = check_coverage.main()
        self.assertEqual(code, 1)
        payload = json.loads(out.getvalue())
        self.assertFalse(payload['ok'])
        self.assertIn('boom', payload['errors'][0])

    def test_json_output_is_pure_json(self):
        code, out = self._run_cli('--round', str(self.root), '--check-only', '--json')
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertTrue(payload['ok'])
        self.assertEqual(payload['purpose'], 'delivery')
        self.assertIn('mapping', payload)

    def test_missing_round_dir_json_contains_error(self):
        code, out = self._run_cli('--round', str(self.root / 'no-such-dir'), '--json')
        self.assertEqual(code, 2)
        payload = json.loads(out)
        self.assertFalse(payload['ok'])
        self.assertIn('目录不存在', payload['errors'][0])

    def test_malformed_data_spec_rows_are_reported(self):
        path = self.root / 's2/data-spec.md'
        path.write_text(DATA_SPEC + '\n| DF-002 | 异常行 | 已核 |\n', encoding='utf-8')
        errors, _warnings, _mapping = check_coverage.check(self.root)
        self.assertTrue(any('data-spec.md 数据项定义表 有 1 行列数与表头不一致' in e for e in errors))

    def test_identifiers_accept_ids_adjacent_to_chinese(self):
        self.assertEqual(check_coverage.identifiers('页面P-01的说明'), {'P-01'})
        self.assertEqual(check_coverage.identifiers('能力CAP-001'), {'CAP-001'})
        self.assertNotIn('P-001', check_coverage.identifiers('CAP-001'))

    def test_baseline_page_numbers_do_not_match_cap_ids(self):
        base = self.root / 'baseline'
        (base / 's3').mkdir(parents=True)
        (base / 's4').mkdir()
        (base / 's3/prd.md').write_text(
            '# PRD\n\n## 页面清单\n\n| 页面 | 说明 |\n| --- | --- |\n| P-01 | 原页面 |\n',
            encoding='utf-8')
        (base / 's4/sample-data.md').write_text('## SD-01 原场景\n', encoding='utf-8')
        prd = self.root / 's3/prd.md'
        prd.write_text(prd.read_text(encoding='utf-8') + '\n### CAP-002 接口\n', encoding='utf-8')
        errors, _warnings, _mapping = check_coverage.check(self.root, baseline=str(base))
        self.assertFalse(any('新增页面编号 P-002' in e for e in errors))

    def test_argparse_error_is_json_when_json_requested(self):
        out = io.StringIO()
        with mock.patch.object(sys, 'argv', ['check_coverage.py', '--json']), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                check_coverage.main()
        self.assertEqual(raised.exception.code, 2)
        payload = json.loads(out.getvalue())
        self.assertFalse(payload['ok'])
        self.assertIn('--round', payload['errors'][0])

    def test_visible_internal_trace_tokens_are_rejected(self):
        page = self.root / 's4/prototype/P-01-home.html'
        page.write_text(PAGE_HTML.replace('<div data-page="/home">',
                                          '<div data-page="/home">\n<p>参考 FR-001 与 Q02</p>'),
                        encoding='utf-8')
        errors, _warnings, _mapping = check_coverage.check(self.root)
        self.assertTrue(any('可见正文含内部追溯标记' in e and 'FR-001' in e and 'Q02' in e
                            for e in errors))

    def test_non_visible_internal_tokens_are_ignored(self):
        page = self.root / 's4/prototype/P-01-home.html'
        page.write_text(PAGE_HTML.replace(
            '<button data-op="refresh">刷新</button>',
            '<!-- DF-001 --><script>var trace = "FR-001";</script>'
            '<button data-op="refresh" title="CAP-002">刷新</button>'),
            encoding='utf-8')
        errors, _warnings, _mapping = check_coverage.check(self.root)
        self.assertFalse(any('可见正文含内部追溯标记' in e for e in errors))

    def test_s3_page_region_and_op_names_are_checked(self):
        prd = self.root / 's3/prd.md'
        prd.write_text(PRD + '\n## 页面与交互要求\n\n'
                       '### P-01 首页（/home）\n\n'
                       '| 区域或组件 | 内容与字段 | 关键操作与联动 |\n'
                       '| --- | --- | --- |\n'
                       '| 主区 | 井号 | 查看 |\n\n'
                       '| 操作 | 前置校验与权限 | 处理、状态变化与反馈 | 失败、撤销与返回 |\n'
                       '| --- | --- | --- | --- |\n'
                       '| 打开详情 | 无 | 跳转详情 | 无 |\n',
                       encoding='utf-8')
        errors, warnings, _mapping = check_coverage.check(self.root)
        self.assertIn('P-01-home.html 缺 S3 P-01 区域标注：主区', errors)
        self.assertIn('P-01-home.html 区域 main 未在 S3 P-01 区域表定义', errors)
        self.assertIn('P-01-home.html 缺 S3 P-01 操作对应的 data-op：打开详情', errors)
        self.assertTrue(any('data-op「refresh」' in w for w in warnings))
        page = self.root / 's4/prototype/P-01-home.html'
        page.write_text(PAGE_HTML.replace('data-region="main"', 'data-region="主区"')
                        .replace('data-op="refresh"', 'data-op="打开详情"'), encoding='utf-8')
        errors, _warnings, _mapping = check_coverage.check(self.root)
        self.assertEqual(errors, [])

    def _derived_preview(self, rows=None, page_override=None):
        spec = self.root / 's4/page-spec.md'
        spec.write_text(spec.read_text(encoding='utf-8').replace(
            '| 主预览 | prototype/index.html |',
            '| 主预览 | preview.html |'), encoding='utf-8')
        handoff = self.root / 's4/handoff.md'
        text = handoff.read_text(encoding='utf-8').replace(
            '| 主预览 | prototype/index.html |',
            '| 主预览 | preview.html |')
        if rows is None:
            rows = check_coverage.preview_source_rows(self.root)
        if rows:
            table = '\n## 预览来源\n\n| 页面 | 逐页源文件 | SHA-256 |\n| --- | --- | --- |\n'
            for row in rows:
                page = page_override if page_override is not None else row['页面']
                table += f"| {page} | {row['逐页源文件']} | {row['SHA-256']} |\n"
            text += table
        handoff.write_text(text, encoding='utf-8')
        (self.root / 's4/preview.html').write_text(INDEX_HTML, encoding='utf-8')

    def test_derived_preview_source_snapshot_is_accepted(self):
        self._derived_preview()
        errors, _warnings, _mapping = check_coverage.check(self.root)
        self.assertEqual(errors, [])

    def test_derived_preview_requires_source_snapshot(self):
        self._derived_preview(rows=[])
        errors, _warnings, _mapping = check_coverage.check(self.root)
        self.assertTrue(any('派生主预览缺完整的逐页源快照' in e for e in errors))

    def test_derived_preview_source_snapshot_must_match_bytes(self):
        self._derived_preview()
        page = self.root / 's4/prototype/P-01-home.html'
        page.write_text(page.read_text(encoding='utf-8') + '\n<!-- changed -->\n', encoding='utf-8')
        errors, _warnings, _mapping = check_coverage.check(self.root)
        self.assertTrue(any('派生主预览来源快照过期或缺失' in e and 'P-01-home.html' in e
                            for e in errors))

    def test_derived_preview_source_page_id_must_match(self):
        self._derived_preview(page_override='P-99')
        errors, _warnings, _mapping = check_coverage.check(self.root)
        self.assertTrue(any('派生主预览来源页面编号不一致' in e for e in errors))

    def test_emit_preview_sources_outputs_handoff_rows(self):
        code, out = self._run_cli('--round', str(self.root), '--emit-preview-sources', '--json')
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertTrue(payload['ok'])
        self.assertEqual(len(payload['preview_sources']), 1)
        row = payload['preview_sources'][0]
        self.assertEqual(row['页面'], 'P-01')
        self.assertEqual(row['逐页源文件'], 'prototype/P-01-home.html')
        self.assertEqual(row['SHA-256'],
                         check_coverage.hashlib.sha256(
                             (self.root / 's4/prototype/P-01-home.html').read_bytes()
                         ).hexdigest())


if __name__ == '__main__':
    unittest.main(verbosity=2)
