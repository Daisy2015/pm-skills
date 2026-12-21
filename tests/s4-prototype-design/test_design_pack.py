"""设计规范资源包定位与原型合规检查的回归测试（fixture 包为临时目录，不入包）。"""
import contextlib
import hashlib
import io
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

TESTS = Path(__file__).resolve().parents[1]
BASE = TESTS.parent
sys.path.insert(0, str(TESTS))
from workspace_temp import WorkspaceTemporaryDirectory
sys.path.insert(0, str(BASE / 's4-prototype-design' / 'scripts'))
import design_pack

TOKENS = """:root {
  --color-text-primary: #1d2129;
  --color-surface-header: #004296;
  --fs-14: 14px;
  --radius-8: 8px;
}
"""

GOOD_PAGE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>示例</title>
<style>
/* design-pack:tokens */
:root { --color-text-primary: #1d2129; --fs-14: 14px; --radius-8: 8px; }
/* /design-pack:tokens */
.jura-card { color: var(--color-text-primary); font-size: var(--fs-14); border-radius: var(--radius-8); }
</style></head>
<body data-zone="content"><div class="jura-card__head">示例</div></body></html>
"""


# 回归 fixture：{{var}} 占位必须被拦下（tmp/designpack_fixtures/placeholder.html 的等价内容）
PLACEHOLDER_PAGE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>占位残留样本</title>
<style>
/* design-pack:tokens */
:root { --brand: #1769ff; }
/* /design-pack:tokens */
</style></head>
<body>
<div class="jura-card__head">{{title}}</div>
<ul><!-- @slot body --></ul>
<script>var cfg = { a: { b: 1 } };</script>
</body></html>
"""

# 回归 fixture：JS/CSS 里孤立的花括号不是占位，不得误报（tmp/designpack_fixtures/braces.html 的等价内容）
BRACES_PAGE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>孤立花括号样本</title>
<style>
/* design-pack:tokens */
:root { --brand: #1769ff; }
/* /design-pack:tokens */
</style></head>
<body>
<div class="jura-card__head">季度收益</div>
<script>
var cfg = { a: { b: 1 } };
var list = [{ id: 1 }, { id: 2 }];
if (cfg) { console.log(list); }
</script>
</body></html>
"""


def build_pack(root):
    pack = Path(root)
    (pack / 'references').mkdir(parents=True)
    for name in ('01-基础设计规范.md', '02-产品与主题映射.md', '03-页面布局与交互.md', '04-组件使用与状态.md'):
        (pack / 'references' / name).write_text('# ' + name + '\n正文占位\n', encoding='utf-8')
    theme = pack / 'assets' / 'variables' / 'theme'
    theme.mkdir(parents=True)
    (theme / 'tokens.css').write_text(TOKENS, encoding='utf-8')
    (theme / 'bridge.css').write_text(':root { --brand: var(--color-surface-header); }\n', encoding='utf-8')
    (theme / 'product-tokens.css').write_text(':root { --product-x: var(--color-text-primary); }\n', encoding='utf-8')
    (theme / 'tones.css').write_text(':root { --tone-primary: var(--color-text-primary); }\n', encoding='utf-8')
    (theme / 'theme-matrix.json').write_text(json.dumps({'groups': [], 'deltas': {}}), encoding='utf-8')
    (pack / 'assets' / 'variables' / 'maps').mkdir(parents=True)
    (pack / 'assets' / 'variables' / 'maps' / 'token-map.json').write_text('{}', encoding='utf-8')
    styles = pack / 'assets' / 'components' / 'styles'
    styles.mkdir(parents=True)
    (styles / 'components.css').write_text(
        '.jura-card__head { color: var(--color-text-primary); }\n', encoding='utf-8')
    (pack / 'assets' / 'components' / 'index.json').write_text('{"fragments": []}', encoding='utf-8')
    layouts = pack / 'assets' / 'layouts'
    layouts.mkdir(parents=True)
    (layouts / 'index.json').write_text('{"families": []}', encoding='utf-8')
    (layouts / 'zones.json').write_text(
        json.dumps({'naming': {'区位': ['rail', 'head', 'res', 'content', 'side', 'evi']}}, ensure_ascii=False),
        encoding='utf-8')
    files = {}
    for path in sorted(pack.rglob('*')):
        if path.is_file():
            files[path.relative_to(pack).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    index = pack / 'FILE-INDEX.json'
    index.write_text(json.dumps({'files': files}, ensure_ascii=False, indent=2), encoding='utf-8')
    (pack / 'manifest.json').write_text(
        json.dumps({'name': 's4-prototype-design', 'version': '2.13.0',
                    'roots': {'assets': 'assets', 'references': 'references'},
                    'fileIndex': 'FILE-INDEX.json',
                    'fileIndexSha256': hashlib.sha256(index.read_bytes()).hexdigest(),
                    'builtAt': '2026-12-18T00:00:00'},
                   ensure_ascii=False),
        encoding='utf-8')
    return pack


class DesignPackLocateTest(unittest.TestCase):
    def setUp(self):
        temporary = WorkspaceTemporaryDirectory(prefix='design-pack-')
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.pack = build_pack(self.work / 'pack')

    def test_explicit_pack_is_accepted_and_all_files_present(self):
        found, source = design_pack.locate_pack(explicit=str(self.pack))
        self.assertEqual(found, str(self.pack))
        self.assertIn('--pack', source)
        _items, missing = design_pack.missing_files(self.pack)
        self.assertEqual(missing, [])

    def test_missing_pack_is_reported_not_silently_passed(self):
        with mock.patch.object(design_pack, 'BUNDLED_PACK', str(self.work / 'no-bundled')):
            found, source = design_pack.locate_pack()
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = design_pack.main(['locate'])
        self.assertIsNone(found)
        self.assertIn('未找到', source)
        self.assertEqual(code, 1)
        self.assertIn('未找到设计规范资源包', out.getvalue())

    def test_invalid_explicit_pack_is_not_replaced_by_bundled(self):
        empty = self.work / 'empty'
        empty.mkdir()
        with mock.patch.object(design_pack, 'BUNDLED_PACK', str(self.pack)):
            found, source = design_pack.locate_pack(explicit=str(empty))
        self.assertIsNone(found)
        self.assertIn('--pack', source)

    def test_bundled_pack_is_the_default_without_explicit_selection(self):
        with mock.patch.object(design_pack, 'BUNDLED_PACK', str(self.pack)):
            found, source = design_pack.locate_pack()
        self.assertEqual(found, str(self.pack))
        self.assertIn('内置', source)

    def test_environment_and_project_config_are_ignored(self):
        workspace = self.work / 'ws'
        (workspace / '.jurassic-pm').mkdir(parents=True)
        moved = self.work / 'packs' / 'custom'
        build_pack(moved)
        (workspace / '.jurassic-pm' / 'config.json').write_text(
            json.dumps({'design_pack': str(moved)}), encoding='utf-8')
        with mock.patch.dict(os.environ, {'JURASSIC_DESIGN_PACK': str(moved)}), \
                mock.patch.object(design_pack, 'BUNDLED_PACK', str(self.pack)):
            found, source = design_pack.locate_pack()
        self.assertEqual(found, str(self.pack))
        self.assertIn('内置', source)

    def test_malformed_manifest_is_an_error_not_an_empty_pack(self):
        (self.pack / 'manifest.json').write_text('{bad json', encoding='utf-8')
        with self.assertRaises(design_pack.PackError):
            design_pack.manifest_info(str(self.pack))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = design_pack.main(['locate', '--pack', str(self.pack), '--json'])
        self.assertEqual(code, 1)
        payload = json.loads(out.getvalue())
        self.assertFalse(payload['ok'])
        self.assertIn('manifest.json', payload['error'])

    def test_malformed_zones_is_an_error_not_silent_fallback(self):
        (self.pack / 'assets' / 'layouts' / 'zones.json').write_text('{bad json', encoding='utf-8')
        with self.assertRaises(design_pack.PackError):
            design_pack.zone_names(str(self.pack))

    def test_unreadable_style_is_an_error_not_a_skip(self):
        css = self.pack / 'assets' / 'components' / 'styles' / 'components.css'
        with mock.patch('builtins.open', side_effect=PermissionError('denied')):
            with mock.patch('io.open', side_effect=PermissionError('denied')):
                with self.assertRaises(design_pack.PackError):
                    design_pack.collect_css(str(self.pack))

    def test_json_failure_stdout_is_single_json_document(self):
        empty = self.work / 'empty'
        empty.mkdir()
        out = io.StringIO()
        with mock.patch.object(design_pack, 'BUNDLED_PACK', str(self.pack)):
            with contextlib.redirect_stdout(out):
                code = design_pack.main(['locate', '--pack', str(empty), '--json'])
        self.assertEqual(code, 1)
        payload = json.loads(out.getvalue())
        self.assertFalse(payload['found'])

    def test_incomplete_pack_exits_non_zero(self):
        (self.pack / 'assets' / 'layouts' / 'zones.json').unlink()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = design_pack.main(['locate', '--pack', str(self.pack)])
        self.assertEqual(code, 1)
        self.assertIn('zones.json', out.getvalue())

    def test_locate_json_payload_is_machine_readable(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = design_pack.main(['locate', '--pack', str(self.pack), '--json'])
        self.assertEqual(code, 0)
        payload = json.loads(out.getvalue())
        self.assertTrue(payload['found'])
        self.assertEqual(payload['version'], '2.13.0')
        self.assertEqual(payload['builtAt'], '2026-12-18T00:00:00')
        self.assertEqual(payload['fileIndexSha256'],
                         json.loads((self.pack / 'manifest.json').read_text(encoding='utf-8'))['fileIndexSha256'])
        self.assertEqual(payload['missing'], [])

    def test_locate_verifies_file_index_hashes(self):
        target = self.pack / 'assets' / 'components' / 'styles' / 'components.css'
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        index = self.pack / 'FILE-INDEX.json'
        index.write_text(json.dumps({'files': {'assets/components/styles/components.css': digest}}), encoding='utf-8')
        manifest = json.loads((self.pack / 'manifest.json').read_text(encoding='utf-8'))
        manifest['fileIndex'] = 'FILE-INDEX.json'
        manifest['fileIndexSha256'] = hashlib.sha256(index.read_bytes()).hexdigest()
        (self.pack / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = design_pack.main(['locate', '--pack', str(self.pack), '--json'])
        self.assertEqual(code, 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload['fileIndexFiles'], 1)
        self.assertEqual(payload['fileIndexProblems'], [])
        target.write_text('.jura-card__head { color: var(--color-text-primary); }\n/* changed */\n', encoding='utf-8')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = design_pack.main(['locate', '--pack', str(self.pack), '--json'])
        self.assertEqual(code, 1)
        payload = json.loads(out.getvalue())
        self.assertFalse(payload['ok'])
        self.assertTrue(any('哈希与 FILE-INDEX 不一致' in item for item in payload['fileIndexProblems']))

    def test_invalid_utf8_manifest_is_structured_error(self):
        (self.pack / 'manifest.json').write_bytes(b'\xff\xfe{broken')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = design_pack.main(['locate', '--pack', str(self.pack), '--json'])
        self.assertEqual(code, 1)
        payload = json.loads(out.getvalue())
        self.assertFalse(payload['ok'])
        self.assertIn('manifest.json', payload['error'])

    def test_unexpected_exception_is_single_json_document(self):
        out = io.StringIO()
        with mock.patch.object(design_pack, 'cmd_locate', side_effect=RuntimeError('boom')):
            with contextlib.redirect_stdout(out):
                code = design_pack.main(['locate', '--pack', str(self.pack), '--json'])
        self.assertEqual(code, 1)
        payload = json.loads(out.getvalue())
        self.assertFalse(payload['ok'])
        self.assertIn('boom', payload['error'])

    def test_missing_file_index_hash_is_required(self):
        index = self.pack / 'FILE-INDEX.json'
        index.write_text(json.dumps({'files': {}}), encoding='utf-8')
        manifest = json.loads((self.pack / 'manifest.json').read_text(encoding='utf-8'))
        manifest['fileIndex'] = 'FILE-INDEX.json'
        manifest.pop('fileIndexSha256', None)
        (self.pack / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = design_pack.main(['locate', '--pack', str(self.pack), '--json'])
        self.assertEqual(code, 1)
        payload = json.loads(out.getvalue())
        self.assertFalse(payload['ok'])
        self.assertTrue(any('fileIndexSha256' in item for item in payload['fileIndexProblems']))

    def test_explicit_pack_without_file_index_is_rejected(self):
        manifest = json.loads((self.pack / 'manifest.json').read_text(encoding='utf-8'))
        manifest.pop('fileIndex', None)
        manifest.pop('fileIndexSha256', None)
        (self.pack / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = design_pack.main(['locate', '--pack', str(self.pack), '--json'])
        self.assertEqual(code, 1)
        payload = json.loads(out.getvalue())
        self.assertFalse(payload['ok'])
        self.assertTrue(any('fileIndex' in item for item in payload['fileIndexProblems']))

    def test_argparse_error_is_single_json_document_when_json_requested(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as raised:
                design_pack.main(['check', '--json'])
        self.assertEqual(raised.exception.code, 2)
        payload = json.loads(out.getvalue())
        self.assertFalse(payload['ok'])
        self.assertIn('--html', payload['error'])


class DesignPackCheckTest(unittest.TestCase):
    def setUp(self):
        temporary = WorkspaceTemporaryDirectory(prefix='design-check-')
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        self.pack = build_pack(self.work / 'pack')

    def write(self, name, text):
        path = self.work / name
        path.write_text(text, encoding='utf-8')
        return path

    def problems(self, text):
        path = self.write('page.html', text)
        found, _stats, _css, _vars = design_pack.check_html(str(path), str(self.pack))
        return [msg for _code, msg in found]

    def test_token_based_page_passes(self):
        self.assertEqual(self.problems(GOOD_PAGE), [])

    def test_cli_check_returns_zero_for_clean_page(self):
        path = self.write('ok.html', GOOD_PAGE)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = design_pack.main(['check', '--html', str(path), '--pack', str(self.pack)])
        self.assertEqual(code, 0)
        self.assertIn('结论：通过', out.getvalue())

    def test_literals_outside_marker_block_are_rejected(self):
        page = GOOD_PAGE.replace(
            '.jura-card { color: var(--color-text-primary);',
            '.jura-card { color: #1769FF;')
        page = page.replace('font-size: var(--fs-14);', 'font-size: 15px;')
        page = page.replace('border-radius: var(--radius-8);', 'border-radius: 6px;')
        text = '\n'.join(self.problems(page))
        self.assertIn('颜色字面量', text)
        self.assertIn('px 字号', text)
        self.assertIn('px 圆角', text)

    def test_single_quoted_style_literals_are_rejected(self):
        page = GOOD_PAGE.replace(
            '<div class="jura-card__head">示例</div>',
            "<div class='jura-card__head' style='color:#1769FF;font-size:15px;border-radius:6px'>示例</div>")
        text = '\n'.join(self.problems(page))
        self.assertIn('颜色字面量', text)
        self.assertIn('px 字号', text)
        self.assertIn('px 圆角', text)

    def test_literals_inside_marker_block_are_allowed(self):
        page = GOOD_PAGE.replace('--fs-14: 14px;', '--fs-14: 14px; --fs-15: 15px;')
        self.assertEqual(self.problems(page), [])

    def test_undefined_variable_is_rejected(self):
        page = GOOD_PAGE.replace(
            'border-radius: var(--radius-8);',
            'border-radius: var(--radius-8); padding: var(--gap-99);')
        text = '\n'.join(self.problems(page))
        self.assertIn('未定义变量 --gap-99', text)

    def test_missing_marker_block_is_rejected(self):
        page = GOOD_PAGE.replace('/* design-pack:tokens */\n', '').replace('/* /design-pack:tokens */\n', '')
        text = '\n'.join(self.problems(page))
        self.assertIn('标记块', text)

    def test_template_markers_and_external_assets_are_rejected(self):
        page = GOOD_PAGE.replace('<div class="jura-card__head">示例</div>',
                                 '<div class="jura-card__head">{{title}}</div><!-- @slot body -->')
        page = page.replace('<meta charset="utf-8">',
                            '<meta charset="utf-8"><link rel="stylesheet" href="https://cdn.example.com/x.css">')
        text = '\n'.join(self.problems(page))
        self.assertIn('模板标记残留', text)
        self.assertIn('外链', text)

    def test_named_placeholder_is_reported_as_template_residue(self):
        text = '\n'.join(self.problems(PLACEHOLDER_PAGE))
        self.assertIn('模板占位残留 {{var}}', text)
        self.assertIn('@slot', text)

    def test_isolated_braces_in_script_are_not_template_residue(self):
        self.assertEqual(self.problems(BRACES_PAGE), [])

    def test_invalid_data_zone_is_rejected(self):
        page = GOOD_PAGE.replace('data-zone="content"', 'data-zone="sidebar"')
        text = '\n'.join(self.problems(page))
        self.assertIn('data-zone="sidebar"', text)

    def test_missing_pack_blocks_check_with_explanation(self):
        empty = self.work / 'empty'
        empty.mkdir()
        path = self.write('plain.html', GOOD_PAGE)
        out = io.StringIO()
        with mock.patch.object(design_pack, 'BUNDLED_PACK', str(self.work / 'no-bundled')):
            with contextlib.redirect_stdout(out):
                code = design_pack.main(['check', '--html', str(path)])
        self.assertEqual(code, 1)
        self.assertIn('未找到设计规范资源包', out.getvalue())

    def test_json_report_lists_codes(self):
        page = self.write('bad.html', GOOD_PAGE.replace('color: var(--color-text-primary);', 'color: #1769FF;'))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = design_pack.main(['check', '--html', str(page), '--pack', str(self.pack), '--json'])
        self.assertEqual(code, 1)
        payload = json.loads(out.getvalue())
        self.assertFalse(payload['ok'])
        self.assertIn('E4a', [item['code'] for item in payload['problems']])


class RealPackSmokeTest(unittest.TestCase):
    """技能包内置快照应可直接定位且必读文件齐全。"""

    def test_bundled_snapshot_is_located_and_complete(self):
        found, source = design_pack.locate_pack()
        self.assertEqual(found, os.path.abspath(design_pack.BUNDLED_PACK))
        self.assertIn('内置', source)
        _items, missing = design_pack.missing_files(found)
        self.assertEqual(missing, [])
        self.assertTrue(design_pack.manifest_info(found).get('version'))

    def test_bundled_snapshot_file_index_verifies(self):
        found, _source = design_pack.locate_pack()
        _rel, _count, problems = design_pack.verify_file_index(found)
        self.assertEqual(problems, [])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = design_pack.main(['locate', '--json'])
        self.assertEqual(code, 0)
        payload = json.loads(out.getvalue())
        self.assertTrue(payload['ok'])
        self.assertEqual(payload['fileIndexProblems'], [])


if __name__ == '__main__':
    unittest.main(verbosity=2)
