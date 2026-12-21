"""export_feature_map_xlsx.py 导出回归测试（fixture 为临时目录，不写入包内文件）。"""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

TESTS = Path(__file__).resolve().parent
BASE = TESTS.parent
sys.path.insert(0, str(TESTS))
sys.path.insert(0, str(BASE / 's2-feature-resource-map' / 'scripts'))
from workspace_temp import WorkspaceTemporaryDirectory
import export_feature_map_xlsx as export

FEATURE_MAP = """# 功能与资源映射

## 一、资源清单

| 资源ID | 名称 | 关键字段 | 业务节点 | 状态 |
| --- | --- | --- | --- | --- |
| RES-01 | 井基础信息 | 井号、区块 | 生产管理-井 | 已存在 |
| RES-02 | 生产日报 | 产量 | 生产管理-日报 | 缺失 |

## 二、功能详情

### FR-001 邻井筛选（P0）
- 来源需求：R01
- 处理逻辑：从 RES-01 取井基础信息，RES-02 取产量
- 输出：邻井清单
- 关键字段：井号、区块
- 失败：无匹配时提示
"""


class ExportFeatureMapTest(unittest.TestCase):
    def setUp(self):
        temporary = WorkspaceTemporaryDirectory(prefix='export-map-')
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)

    def _write(self, name, text):
        path = self.work / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
        return path

    def _run(self, *argv):
        out = io.StringIO()
        with mock.patch.object(sys, 'argv', ['export_feature_map_xlsx.py', *argv]), \
                contextlib.redirect_stdout(out):
            code = export.main()
        return code, out.getvalue()

    def test_parse_and_build_without_meta(self):
        frs, tables = export.parse(FEATURE_MAP)
        self.assertEqual(list(frs), ['FR-001'])
        self.assertEqual(frs['FR-001']['name'], '邻井筛选')
        rows1, miss1, rows2, miss2, stats = export.build(frs, tables, {}, {})
        self.assertEqual(rows1[0][0], 'FR-001')
        self.assertEqual(rows1[0][2], '邻井清单')
        self.assertEqual(rows1[0][4], 'RES-01 井基础信息、RES-02 生产日报')
        self.assertIn('生产管理-井', rows1[0][3])
        self.assertEqual([r[0] for r in rows2], ['RES-01', 'RES-02'])
        self.assertEqual({r[0]: r[3] for r in rows2}, {'RES-01': '已存在', 'RES-02': '缺失'})
        self.assertEqual(stats['frs'], 1)
        self.assertEqual(stats['resources'], 2)
        self.assertEqual(miss1, [False])

    def test_meta_overrides_and_extra_resources(self):
        frs, tables = export.parse(FEATURE_MAP)
        meta = {
            'resources': [
                {'id': 'RES-02', 'node': '生产管理-日报平台', 'pt': '日报接口',
                 'status': '缺失', 'expected': '接口：日报查询'},
            ],
            'functions': [{'id': 'FR-001', 'desc': '元数据描述'}],
            'extra_resources': [
                {'id': 'RES-EX-01', 'node': '运营节点', 'pt': '扩展表', 'expected': '新增资源'},
            ],
        }
        rows1, _miss1, rows2, _miss2, stats = export.build(frs, tables, meta, {})
        self.assertEqual(rows1[0][2], '元数据描述')
        self.assertEqual(rows1[0][7], '接口：日报查询')
        by_id = {r[0]: r for r in rows2}
        self.assertEqual(by_id['RES-02'][1:4], ['生产管理-日报平台', '日报接口', '缺失'])
        self.assertEqual(by_id['RES-EX-01'][3], '缺失')
        self.assertEqual(stats['extra'], 1)
        self.assertEqual(stats['resources'], 3)

    def test_prd_description_is_loaded(self):
        prd = self._write('prd.md', '# PRD\n\n### FR-001 邻井筛选\n- 用户目标：从历史井中筛出可比邻井\n')
        self.assertEqual(
            export.load_prd_descriptions(prd),
            {'FR-001': '从历史井中筛出可比邻井'})

    def test_cli_writes_bom_csv_and_refuses_overwrite(self):
        src = self._write('feature-map.md', FEATURE_MAP)
        out = self.work / 'out' / 'feature-resource-map.csv'
        code, text = self._run(str(src), '--out', str(out))
        self.assertEqual(code, 0)
        self.assertIn('已生成', text)
        out_list = out.with_name('feature-resource-map-resource-list.csv')
        self.assertTrue(out.is_file())
        self.assertTrue(out_list.is_file())
        raw = out.read_bytes()
        self.assertTrue(raw.startswith(b'\xef\xbb\xbf'))
        self.assertIn(b'\r\n', raw)
        lines = raw.decode('utf-8-sig').splitlines()
        self.assertEqual(lines[0], ','.join(export.HEADER_MAIN))
        self.assertIn('FR-001', lines[1])
        self.assertEqual(out_list.read_bytes().decode('utf-8-sig').splitlines()[0],
                         ','.join(export.HEADER_LIST))

        code, text = self._run(str(src), '--out', str(out))
        self.assertEqual(code, 2)
        self.assertIn('已存在，未覆盖', text)

        code, text = self._run(str(src), '--out', str(out), '--force')
        self.assertEqual(code, 0)

    def test_missing_source_and_selfcheck(self):
        code, text = self._run(str(self.work / 'nope.md'))
        self.assertEqual(code, 2)
        self.assertIn('找不到清单', text)
        code, text = self._run('--selfcheck')
        self.assertEqual(code, 0)
        self.assertIn('自检通过', text)

    def test_load_meta_validation(self):
        bad = self._write('bad.json', '{not json')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertIsNone(export.load_meta(bad))
        self.assertIn('--meta 不是合法 JSON', out.getvalue())
        wrong_shape = self._write('wrong.json', json.dumps({'resources': 'x'}))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertIsNone(export.load_meta(wrong_shape))
        self.assertIn('应是数组', out.getvalue())
        good = self._write('good.json', json.dumps({'resources': []}))
        self.assertEqual(export.load_meta(good), {'resources': []})


if __name__ == '__main__':
    unittest.main(verbosity=2)
