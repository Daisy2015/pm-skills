#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Check page/data annotations and optionally regenerate the interface/data mapping.

--check-only never writes. Failed checks never replace table 6.
Static coverage is not a browser walkthrough or API verification.

用法：
  uv run "{skill-root}/scripts/check_coverage.py" --round <本轮产物根目录> --check-only
  uv run "{skill-root}/scripts/check_coverage.py" --round <本轮产物根目录> [--purpose delivery|exploration] [--json]
      [--pack <已采用设计资源根目录>] [--baseline <上一轮产物根目录>]
"""
import argparse
import hashlib
import json
from html.parser import HTMLParser
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit

KEYS = ['page','name','functions','task','entry','roles','capabilities','states','scenarios','questions','route']
VOID = {'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}
SPEC_RE = re.compile(r'<!--\s*page-spec\b(.*?)-->',re.S)
IDENT_RE = re.compile(r'(?<![A-Za-z0-9_-])(?:AC-FR-\d{3}-\d{2}|(?:FR|CAP|NP|P|SD|DF)-\d{2,3})(?![A-Za-z0-9_-])')
TRACE_RE = re.compile(
    r'AC-FR-\d{3}-\d{2}'
    r'|(?<![A-Za-z0-9_])(?:FR|CAP|DF|NP|SD|BR)-\d{2,3}(?![A-Za-z0-9_])'
    r'|(?<![A-Za-z0-9])S[1-4](?![A-Za-z0-9])'
    r'|(?<![A-Za-z0-9])[QD]\d{1,3}(?![A-Za-z0-9])'
    r'|\bTBD\b|\bTODO\b|〔|〕')


class JsonArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        if '--json' in sys.argv[1:]:
            print(json.dumps({'ok': False, 'errors': [message], 'warnings': [], 'mapping': []},
                             ensure_ascii=False, indent=2))
            print(message, file=sys.stderr)
            raise SystemExit(2)
        super().error(message)

def identifiers(text):
    return set(IDENT_RE.findall(text))

def declared_ids(text):
    result = set()
    for line in text.splitlines():
        if line.startswith('#'):
            result.update(identifiers(line))
    for row in rows(text):
        if row:
            result.update(identifiers(row[0]))
    return result

def metadata(text,key):
    return next((r[1] for r in rows(text) if len(r)>1 and r[0]==key),'')

def records(text,heading,errors=None,label=None):
    rs = rows(section(text,heading))
    if not rs:
        return []
    bad = [r for r in rs[1:] if len(r) != len(rs[0])]
    if bad and errors is not None:
        errors.append('%s 有 %d 行列数与表头不一致' % (label or heading, len(bad)))
    return [dict(zip(rs[0],r)) for r in rs[1:] if len(r)==len(rs[0])]

def is_current(row):
    return row.get('状态')!='已废弃' and row.get('本期判定','本期') not in ('可延后','不做','已废弃')

def read(p):
    return p.read_text(encoding='utf-8-sig')

def section(text, part):
    m = re.search(r'^#{1,4}\s+[^\n]*'+re.escape(part)+r'[^\n]*\n(.*?)(?=^#{1,2}\s|\Z)',text,re.M|re.S)
    return m[1] if m else ''

def rows(text):
    result = []
    for l in text.splitlines():
        if l.lstrip().startswith('|'):
            cells = [c.strip().strip('`') for c in re.split(r'(?<!\\)\|',l.strip().strip('|'))]
            if not all(re.fullmatch(r':?-{2,}:?',c) for c in cells):
                result.append(cells)
    return result


def table_blocks(text):
    """Return pipe tables as lists of cell rows, preserving table boundaries."""
    blocks, current = [], []
    for line in text.splitlines():
        if line.lstrip().startswith('|'):
            cells = [c.strip().strip('`') for c in re.split(r'(?<!\\)\|', line.strip().strip('|'))]
            if all(re.fullmatch(r':?-{2,}:?', c) for c in cells):
                continue
            current.append(cells)
        elif current:
            blocks.append(current)
            current = []
    if current:
        blocks.append(current)
    return blocks


def _name(value):
    return re.sub(r'\s+', '', value or '').strip('「」“”"`')


def _related(a, b):
    left, right = _name(a), _name(b)
    if not left or not right:
        return False
    return left == right or (len(left) >= 2 and left in right) or (len(right) >= 2 and right in left)


def s3_page_requirements(prd):
    """Extract S3 页面的区域/操作名：{P-xx: {'regions': [...], 'ops': [...]}}。"""
    body = section(prd, '页面与交互要求')
    if not body:
        return {}
    headings = list(re.finditer(r'^###\s+[^\n]*\n', body, re.M))
    result = {}
    for index, heading in enumerate(headings):
        match = re.search(r'(?<![\w-])(P-\d{2,3})(?![\w-])', heading.group(0))
        if not match:
            continue
        end = headings[index + 1].start() if index + 1 < len(headings) else len(body)
        regions, ops = [], []
        for table in table_blocks(body[heading.end():end]):
            if not table:
                continue
            key = table[0][0].strip() if table[0] else ''
            if '区域' in key or key == '组件':
                regions += [row[0].strip() for row in table[1:] if row and row[0].strip()]
            elif key.startswith('操作'):
                for row in table[1:]:
                    if not row or not row[0].strip():
                        continue
                    for op in re.split(r'[/、]', row[0]):
                        op = op.strip().strip('「」“”"')
                        if op:
                            ops.append(op)
        result[match.group(1)] = {'regions': sorted(set(regions)), 'ops': sorted(set(ops))}
    return result


class PageDocument(HTMLParser):
    """Only statically visible dependencies; dynamic loading needs a walkthrough."""
    def __init__(self):
        super().__init__()
        self.routes, self.refs, self.styles = [], [], []
        self.in_style = False
        self.in_script = False
        self.in_body = False
        self.texts = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == 'style':
            self.in_style = True
        if tag == 'script':
            self.in_script = True
        if tag == 'body':
            self.in_body = True
        if values.get('style'):
            self.styles.append(values['style'])
        # Actual Jura table pagination also uses numeric data-page values.
        # Only path-valued attributes identify logical page roots.
        if (values.get('data-page') or '').startswith('/'):
            self.routes.append(values['data-page'])
        if tag in ('script','img','iframe','source','audio','video','embed') and values.get('src'):
            self.refs.append((values['src'], tag))
        if tag == 'link' and values.get('href'):
            self.refs.append((values['href'], 'asset'))
        if tag == 'a' and values.get('href'):
            self.refs.append((values['href'], 'navigation'))
        if values.get('poster'):
            self.refs.append((values['poster'], 'asset'))

    handle_startendtag = handle_starttag

    def handle_data(self, data):
        if self.in_style:
            self.styles.append(data)
        elif self.in_body and not self.in_script:
            self.texts.append(data)

    def handle_endtag(self, tag):
        if tag == 'style':
            self.in_style = False
        if tag == 'script':
            self.in_script = False
        if tag == 'body':
            self.in_body = False


def css_references(text):
    text = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
    for pair in re.findall(r'url\(\s*[\"\']?([^\"\')]+)[\"\']?\s*\)|@import\s+[\"\']([^\"\']+)[\"\']',text):
        yield pair[0] or pair[1]


def dependency(raw, source, stage):
    """Return a stable manifest key and local path, or a remote URL."""
    raw = raw.strip()
    if not raw or raw.startswith('#') or raw.startswith(('data:','javascript:','mailto:','tel:','blob:')):
        return None, None
    if re.match(r'^[A-Za-z]:[\\/]',raw):
        target = Path(raw).resolve()
    else:
        parsed = urlsplit(raw)
        if parsed.scheme == 'file':
            value = unquote(parsed.path)
            if re.match(r'^/[A-Za-z]:/',value):
                value = value[1:]
            target = Path('//'+parsed.netloc+value if parsed.netloc else value).resolve()
        elif parsed.scheme or parsed.netloc:
            return raw, None
        else:
            value = unquote(parsed.path)
            # Root-relative links are resolved against the declared s4 serving root.
            target = ((stage/value.lstrip('/')) if value.startswith('/') else source.parent/value).resolve()
    try:
        key = target.relative_to(stage.resolve()).as_posix()
    except ValueError:
        key = str(target)
    return key, target


def check_delivery(root, texts, pages, exploratory, pack=None):
    errors, warnings, loaded = [], [], {}
    stage = root/'s4'
    page_spec = texts.get('page','')
    grade = metadata(page_spec,'交付级别')
    resource_state = metadata(page_spec,'设计资源状态')
    preview = metadata(page_spec,'主预览')
    handoff_path = stage/'handoff.md'
    handoff = read(handoff_path) if handoff_path.is_file() else ''
    if not exploratory:
        for field in ('上游版本','用途与范围','输入类型','平台映射状态','产品归属',
                      '主题','设计资源状态','交付级别','主预览','已知限制'):
            value = metadata(page_spec,field)
            if not value or '〔' in value:
                errors.append(f'page-spec.md 缺实际填写的 {field}')
        if resource_state not in ('已核','非核心缺项','核心缺失','待核'):
            errors.append('设计资源状态非法')
        if grade not in ('高保真','结构草稿'):
            errors.append('交付级别非法')
        if grade=='高保真' and resource_state not in ('已核','非核心缺项'):
            errors.append('核心资源缺失或待核，不能声明高保真')
        if grade=='高保真' and metadata(page_spec,'主题').strip() in ('待核','未提供','未确认','TBD'):
            errors.append('主题未核，不能声明高保真')
        if not handoff:
            errors.append('缺少 handoff.md，不能完成开发交接检查')
        else:
            for field in ('工作源','主预览','构建命令与结果','启动方式','资源版本',
                          '模拟与未实现范围','新增依赖候选'):
                value = metadata(handoff,field)
                if not value or '〔' in value:
                    errors.append(f'handoff.md 缺实际填写的 {field}')
            if metadata(handoff,'主预览') != preview:
                errors.append('handoff.md 与 page-spec.md 主预览不一致')
            if 'prototype/' not in metadata(handoff,'工作源'):
                errors.append('handoff.md 工作源必须引用 prototype/ 逐页源')
            if not section(handoff,'2. 实际资源'):
                errors.append('handoff.md 缺实际资源清单及无资源时的理由')
            if pack:
                manifest = Path(pack)/'manifest.json'
                if not manifest.is_file():
                    errors.append('设计资源根缺 manifest.json')
                else:
                    try:
                        info = json.loads(read(manifest))
                    except (ValueError, UnicodeError):
                        errors.append('设计资源根 manifest.json 不是合法 JSON')
                    else:
                        version = str(info.get('version','')) if isinstance(info,dict) else ''
                        if not version:
                            errors.append('设计资源根 manifest.json 缺 version')
                        elif version not in metadata(handoff,'资源版本'):
                            errors.append(f'handoff.md 资源版本未记录设计资源根版本 {version}')
    if resource_state in ('核心缺失','待核'):
        warnings.append('核心设计资源未齐，只能结构草稿；结构、状态和追溯可继续')
    candidates = list(pages)
    if (stage/'prototype/index.html').is_file():
        candidates.append(stage/'prototype/index.html')
    if preview:
        preview_path = (stage/preview).resolve()
        if stage.resolve() not in preview_path.parents or not preview_path.is_file():
            errors.append('主预览不存在或超出本阶段目录')
        elif preview_path.suffix.lower() != '.html':
            errors.append('主预览必须为可检查的 HTML 入口')
        else:
            candidates.append(preview_path)
            # An alternate preview is derived; record its exact page-source snapshot.
            direct_sources = {path.resolve() for path in pages} | {(stage/'prototype/index.html').resolve()}
            if preview_path not in direct_sources and (not exploratory or section(handoff,'预览来源')):
                recorded = {}
                for row in records(handoff,'预览来源', errors, 'handoff.md 预览来源表'):
                    key = row.get('逐页源文件','')
                    if key in recorded:
                        errors.append(f'handoff.md 重复预览来源：{key}')
                    recorded[key] = row
                expected = {path.resolve().relative_to(stage.resolve()).as_posix():path for path in pages}
                if set(recorded) != set(expected):
                    errors.append('派生主预览缺完整的逐页源快照，或包含非本期源文件')
                for key,path in expected.items():
                    row = recorded.get(key,{})
                    match = SPEC_RE.search(read(path))
                    page = re.search(r'^\s*page\s*:\s*(\S+)',match[1],re.M) if match else None
                    if row.get('SHA-256','').lower() != hashlib.sha256(path.read_bytes()).hexdigest():
                        errors.append(f'派生主预览来源快照过期或缺失：{key}，须重建并走查')
                    if page and row.get('页面') != page[1]:
                        errors.append(f'派生主预览来源页面编号不一致：{key}')
    for path in sorted(set(candidates), key=lambda item: str(item)):
        html = read(path)
        if re.search(r'@(include|fill)\b|\{\{\s*[#^/]?[A-Za-z_][\w./-]*\s*\}\}',html):
            errors.append(f'{path.name} 存在未解析的装配标记或上下文变量')
        parsed = PageDocument()
        parsed.feed(html)
        refs = parsed.refs + [(raw,'asset') for text in parsed.styles for raw in css_references(text)]
        for raw,kind in refs:
            key,target = dependency(raw,path,stage)
            if not key:
                continue
            if target is not None:
                # A logical route without an extension is not a local asset file.
                if kind=='navigation' and not target.suffix:
                    continue
                if not target.is_file():
                    errors.append(f'{path.name} 本地引用不存在：{raw}')
            if kind != 'navigation':
                loaded[key] = target
    # Include CSS imports/fonts/images; JS runtime loading is intentionally not inferred.
    queue = [(key,path) for key,path in loaded.items() if path is not None and path.is_file() and path.suffix.lower()=='.css']
    visited = set()
    while queue:
        key,path = queue.pop()
        if key in visited:
            continue
        visited.add(key)
        for value in css_references(read(path)):
            dep,target = dependency(value,path,stage)
            if not dep:
                continue
            loaded[dep] = target
            if target is not None:
                if not target.is_file():
                    errors.append(f'{path.name} CSS 引用不存在：{value}')
                elif target.suffix.lower()=='.css':
                    queue.append((dep,target))
    if handoff:
        listed = set()
        for row in records(handoff,'2. 实际资源', errors, 'handoff.md 实际资源表'):
            value = row.get('实际引用路径','')
            if not value:
                continue
            key,target = dependency(value,handoff_path,stage)
            if key:
                listed.add(key)
                if target is not None and not target.is_file():
                    errors.append(f'handoff.md 清单文件不存在：{value}')
        for missing in sorted(set(loaded)-listed):
            errors.append(f'handoff.md 未列实际加载资源：{missing}')
        for extra in sorted(listed-set(loaded)):
            warnings.append(f'资源清单 {extra} 未从静态引用发现，需实测确认动态加载或移除')
    if any(path is None for path in loaded.values()):
        warnings.append('存在远程资源，静态检查未验证网络加载或离线可用性')
    warnings.append('静态交付检查不替代构建、鼠标/键盘、视口或视觉验收；按 handoff 证据核实')
    return errors, warnings

class Regions(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack, self.regions, self.items, self.errors = [], [], [], []
        self.operations = 0
        self.op_names = []

    def handle_starttag(self,tag,attrs):
        a = dict(attrs)
        active = self.stack[-1][1] if self.stack else None
        if 'data-region' in a:
            active = {'name':a['data-region'],'dfs':set(),
                      'exempt':a.get('data-no-data')=='true','reason':a.get('data-no-data-reason','')}
            self.regions.append(active)
        if 'data-op' in a:
            self.operations += 1
            self.op_names.append(a['data-op'])
        if 'data-df' in a:
            ds = [d.strip() for d in (a['data-df'] or '').split(',') if d.strip()]
            if active is None:
                self.errors.append('data-df 不在任何 data-region 内')
            if not ds:
                self.errors.append('data-df 为空')
            for d in ds:
                if active is not None:
                    active['dfs'].add(d)
                    # An outer region contains nested data too; mapping stays
                    # attached to the nearest named region, without duplication.
                    for _, ancestor in self.stack:
                        if ancestor is not None:
                            ancestor['dfs'].add(d)
                    self.items.append((active['name'],a.get('data-show','未标注'),d,a.get('data-rule','')))
        if tag not in VOID:
            self.stack.append((tag,active))

    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                return

def _id_map_columns(header):
    def find(*names):
        return next((i for i, value in enumerate(header) if value in names), None)
    return {
        'old': find('旧编号'),
        'new': find('新编号或保留值', '新编号'),
        'meaning': find('含义'),
        'source': find('源版本'),
        'note': find('说明'),
    }


def check_baseline(root, baseline, errors, warnings):
    base = Path(baseline)
    if not base.is_dir():
        errors.append(f'基线目录不存在：{base}')
        return
    old_to_new = {}
    id_map = base/'s4/id-map.md'
    if not id_map.is_file():
        warnings.append('基线缺 s4/id-map.md，未核对编号迁移')
    else:
        map_rows = rows(read(id_map))
        header_at = next((i for i, r in enumerate(map_rows) if '旧编号' in r), None)
        if header_at is None:
            errors.append('s4/id-map.md 缺旧编号列')
        else:
            header = map_rows[header_at]
            cols = _id_map_columns(header)
            if cols['old'] is None or cols['new'] is None:
                errors.append('s4/id-map.md 缺旧编号或新编号/保留值列')
            else:
                for row in map_rows[header_at+1:]:
                    if len(row) != len(header):
                        errors.append('s4/id-map.md 有 %d 行列数与表头不一致' % 1)
                        continue
                    old = row[cols['old']].strip('` ')
                    new = row[cols['new']].strip('` ')
                    if not old or not new:
                        errors.append('s4/id-map.md 的旧编号或新编号/保留值为空')
                        continue
                    if old in old_to_new and old_to_new[old] != new:
                        errors.append(f's4/id-map.md 旧编号映射冲突：{old}')
                    old_to_new[old] = new
    # 页面编号：基线 PRD 已分配；本轮新增只允许续号。
    base_prd = base/'s3/prd.md'
    if base_prd.is_file():
        base_text = read(base_prd)
        base_pages = set()
        for line in base_text.splitlines():
            if re.match(r'^#{2,5}\s+',line):
                base_pages.update(i for i in identifiers(line) if i.startswith('P-'))
        for row in rows(section(base_text,'页面清单'))[1:]:
            if row:
                base_pages.update(i for i in identifiers(row[0]) if i.startswith('P-'))
        if base_pages:
            max_page = max(int(value.split('-')[1]) for value in base_pages)
            current_pages = set()
            for rel in ('s3/prd.md','s4/page-spec.md'):
                path = root/rel
                if path.is_file():
                    current_pages.update(i for i in identifiers(read(path)) if i.startswith('P-'))
            for path in (root/'s4/prototype').glob('*.html'):
                current_pages.update(i for i in identifiers(read(path)) if i.startswith('P-'))
            for pid in sorted(current_pages-base_pages):
                if int(pid.split('-')[1]) <= max_page:
                    errors.append(f'新增页面编号 {pid} 未在基线最大 P-{max_page:02d} 后续号')
    else:
        warnings.append('基线缺 s3/prd.md，未核对页面续号')
    # 样例场景编号：同样沿用已有、新增续号。
    base_sample = base/'s4/sample-data.md'
    if base_sample.is_file():
        base_sd = {i for i in identifiers(read(base_sample)) if i.startswith('SD-')}
        current_sd = set()
        for rel in ('s4/sample-data.md','s4/page-spec.md','s4/handoff.md'):
            path = root/rel
            if path.is_file():
                current_sd.update(i for i in identifiers(read(path)) if i.startswith('SD-'))
        for path in (root/'s4/prototype').glob('*.html'):
            current_sd.update(i for i in identifiers(read(path)) if i.startswith('SD-'))
        if base_sd:
            max_sd = max(int(value.split('-')[1]) for value in base_sd)
            for sid in sorted(current_sd-base_sd):
                if int(sid.split('-')[1]) <= max_sd:
                    errors.append(f'新增样例场景编号 {sid} 未在基线最大 SD-{max_sd:02d} 后续号')
    else:
        warnings.append('基线缺 s4/sample-data.md，未核对样例场景续号')
    # 已迁移的旧编号不得继续出现在本轮文档或页面中。
    current_texts = []
    for rel in ('s3/prd.md','s4/page-spec.md','s4/sample-data.md','s4/handoff.md'):
        path = root/rel
        if path.is_file():
            current_texts.append((rel,read(path)))
    for path in sorted((root/'s4/prototype').glob('*.html')):
        current_texts.append((path.relative_to(root).as_posix(),read(path)))
    for old, new in old_to_new.items():
        if old == new:
            continue
        for name, text in current_texts:
            if old in identifiers(text):
                errors.append(f'{name} 仍使用已迁移旧编号 {old}，应为 {new}')


def preview_source_rows(root):
    stage = Path(root) / 's4'
    rows = []
    for path in sorted((stage / 'prototype').glob('*.html')):
        if path.name == 'index.html':
            continue
        match = SPEC_RE.search(read(path))
        page = re.search(r'^\s*page\s*:\s*(\S+)', match[1], re.M) if match else None
        rows.append({
            '页面': page.group(1) if page else '',
            '逐页源文件': path.resolve().relative_to(stage.resolve()).as_posix(),
            'SHA-256': hashlib.sha256(path.read_bytes()).hexdigest(),
        })
    return rows


def check(root,purpose='delivery',pack=None,baseline=None):
    errors, warnings, mapping = [], [], []
    proto = root/'s4/prototype'
    exploratory = purpose=='exploration'
    files = {'brd':root/'s1/brd.md','feature':root/'s2/feature-map.md','spec':root/'s2/data-spec.md','prd':root/'s3/prd.md',
             'mbu':root/'s2/mbu-api-map.md',
             'page':root/'s4/page-spec.md','sample':root/'s4/sample-data.md'}
    texts = {}
    for k,p in files.items():
        required = ('brd','feature','spec','prd','page','sample')
        if not p.is_file() and k in required:
            errors.append(f'缺少 {p.relative_to(root).as_posix()}')
        elif p.is_file():
            texts[k] = read(p)
    expected_mapping = metadata(texts.get('feature',''),'平台映射状态')
    if metadata(texts.get('page',''),'平台映射状态') != expected_mapping:
        errors.append(f"{files['page'].name} 的平台映射状态与本轮 S2 不一致或未登记")
    if exploratory:
        warnings.append('探索只核上游范围内的局部页面，不代表全覆盖，不生成界面映射')
    frs = {}
    cur = None
    for line in texts.get('feature','').splitlines():
        s = line.strip()
        m = re.match(r'^#{2,4}\s*(?:\d+(?:\.\d+)*\s*)?(FR-\d{3})\s+', s)
        if m:
            cur = m.group(1)
            frs[cur] = {'编号': cur}
            continue
        if s.startswith('#'):
            cur = None
            continue
        if cur:
            f = re.match(r'^[-*]?\s*\*{0,2}([^：:*|]+?)\*{0,2}\s*[：:]\s*(.+)$', s)
            if f:
                frs[cur][f.group(1).strip()] = f.group(2).strip()
    cap_rows = records(texts.get('mbu',''),'接口能力',errors,'mbu-api-map.md 接口能力表')
    caps = {r.get('编号',''):r for r in cap_rows}
    aggregate = metadata(texts.get('feature',''),'平台映射状态')
    if aggregate not in ('已核','部分已核','待补（资料缺失）'):
        errors.append('缺有效平台映射状态')
    if aggregate!='待补（资料缺失）' and 'mbu' not in texts:
        errors.append('已核或部分已核平台映射缺 mbu-api-map.md')
    spec_text = texts.get('spec','')
    spec_heading = '数据项定义' if section(spec_text,'数据项定义') else ('表 1 ' if section(spec_text,'表 1 ') else None)
    spec_records = records(spec_text, spec_heading, errors, 'data-spec.md 数据项定义表') if spec_heading else []
    for fid,row in frs.items():
        state = row.get('接口状态','')
        if state not in ('未核','READY','PARTIAL','NO_API','AMBIGUOUS','不适用'):
            errors.append(f'S2 {fid} 非法或空接口状态')
        if aggregate=='待补（资料缺失）' and state not in ('未核','不适用'):
            errors.append(f'S2 {fid} 已有核实状态，不能汇总为全部待补')
        if aggregate=='已核' and state=='未核':
            errors.append(f'S2 {fid} 尚未核实，整体不能声明已核')
        related = [row for row in caps.values() if fid in identifiers(row.get('功能名称',row.get('功能','')))]
        if state=='READY' and (not related or any(row.get('状态')!='READY' for row in related)):
            errors.append(f'S2 {fid} READY 无对应全 READY 能力')
    if aggregate=='待补（资料缺失）':
        for row in spec_records:
            if row.get('状态')=='已核':
                errors.append('S2 已有已核数据项，不能汇总为全部待补')
    for cid,row in caps.items():
        state = row.get('状态','')
        if state not in ('未核','READY','PARTIAL','NO_API','AMBIGUOUS'):
            errors.append(f'S2 {cid} 非法或空接口状态')
        if aggregate=='待补（资料缺失）' and state!='未核':
            errors.append(f'S2 {cid} 已有核实能力，不能汇总为全部待补')
        if state=='READY':
            if row.get('证据等级')!='E2' or not row.get('证据','').strip():
                errors.append(f'S2 {cid} READY 缺 E2 或证据；不能由原型放大错误状态')
            required = ('方法与路径','使用的字段','粒度与主键','权限','空结果','无权限','超时')
            if any(row.get(key,'').strip() in ('','未核','未提供','待确认','TBD') for key in required):
                errors.append(f'S2 {cid} READY 缺契约项')
        if state in ('PARTIAL','READY') and row.get('证据等级') not in ('E0','E1','E2'):
            errors.append(f'S2 {cid} 非法或空证据等级')
        if state=='PARTIAL' and not all(word in row.get('备注','') for word in ('已确认','阻塞')):
            errors.append(f'S2 {cid} PARTIAL 缺已确认与阻塞字段说明')
        if state=='NO_API' and not row.get('证据','').strip():
            errors.append(f'S2 {cid} NO_API 缺查证依据')
    pages = sorted(p for p in proto.glob('*.html') if p.name!='index.html')
    if not pages:
        errors.append('缺少逐页 HTML；探索型可仅交草稿，不宣称正式覆盖通过')
    if not (proto/'index.html').is_file():
        errors.append('缺少 prototype/index.html 入口')
    data_section = section(spec_text,'数据项定义') or section(spec_text,'表 1 ')
    data_sets = [rows(data_section)]
    names = {}
    for data_rows in data_sets:
        if not data_rows:
            continue
        id_col = next((i for i,h in enumerate(data_rows[0]) if h=='编号'),None)
        col = next((i for i,h in enumerate(data_rows[0]) if h in ('数据项','数据项名称')),None)
        if id_col is None or col is None:
            errors.append('数据项定义必须有编号、数据项名称列')
            continue
        for r in data_rows[1:]:
            if id_col<len(r) and re.fullmatch(r'DF-\d{3}',r[id_col]):
                ident=r[id_col]
                if ident in names:
                    errors.append(f'重复 DF 定义 {ident}')
                names[ident] = r[col] if col<len(r) else ''
                if not names[ident].strip():
                    errors.append(f'{ident} 缺数据项名称')
    for key in ('page','sample','prd'):
        for ident in identifiers(texts.get(key,'')):
            if ident.startswith('DF-') and ident not in names:
                errors.append(f'{files[key].name} 引用未登记数据项 {ident}')
            if ident.startswith('CAP-') and ident not in caps:
                errors.append(f'{files[key].name} 引用未登记能力 {ident}')
    handoff_file = root/'s4/handoff.md'
    if handoff_file.is_file():
        for ident in identifiers(read(handoff_file)):
            if ident.startswith('DF-') and ident not in names:
                errors.append(f'handoff.md 引用未登记数据项 {ident}')
            if ident.startswith('CAP-') and ident not in caps:
                errors.append(f'handoff.md 引用未登记能力 {ident}')
    reference_texts = [(files[key].name,texts.get(key,'')) for key in ('page','prd','sample')]
    if handoff_file.is_file():
        reference_texts.append(('handoff.md',read(handoff_file)))
    for filename,text in reference_texts:
        for claim in re.finditer(r'(CAP-\d{2,3})`?\s*(?:[:：|]\s*)?(READY|PARTIAL|NO_API|AMBIGUOUS|未核)(?![\w-])',text):
            ident,state = claim.groups()
            if ident in caps and state != caps[ident].get('状态'):
                errors.append(f'{filename} {ident} 状态与 S2 不一致')
    revision_sections = list(re.finditer(r'^#{1,4}\s+修订记录（有变更时填写）\s*$',spec_text,re.M))
    if len(revision_sections) > 1:
        errors.append('重复修订记录章节，不能隐藏或分散当前修订依据')
    revision_rows = records(spec_text,'修订记录（有变更时填写）',errors,'data-spec.md 修订记录表')
    seen_revisions = set()
    for row in revision_rows:
        definition = row.get('定义名称',row.get('定义编号',row.get('定义',''))).strip()
        if not definition:
            continue
        if definition in seen_revisions:
            errors.append(f'修订记录重复定义 {definition}')
        seen_revisions.add(definition)
        if row.get('修订阶段') not in ('S2','S3','S4'):
            errors.append('修订记录缺合法修订阶段')
        values = (
            row.get('原值或原版本',row.get('原值','')),
            row.get('新值',''),
            row.get('依据 / 决策',row.get('依据或决策','')),
            row.get('影响范围',''),
            row.get('修订人及时间',''),
        )
        if any(not value.strip() for value in values):
            errors.append('修订记录缺原值、新值、依据或决策、影响范围或修订人及时间')
    prd = texts.get('prd','')
    s3_pages = s3_page_requirements(prd)
    # Page IDs live in page headings and the page overview table.
    prd_pages = set()
    for l in prd.splitlines():
        if re.match(r'^#{2,5}\s+',l):
            prd_pages.update(re.findall(r'(?<![\w-])P-\d{2,3}(?![\w-])',l))
    for r in rows(section(prd,'页面清单'))[1:]:
        if r:
            prd_pages.update(re.findall(r'P-\d{2,3}',r[0]))
    if not prd_pages:
        errors.append('PRD 未定义页面，不能声称页面覆盖已核实')
    seen, seen_routes = set(), set()
    for p in pages:
        html = read(p)
        m = SPEC_RE.search(html)
        if not m:
            errors.append(f'{p.name} 缺 page-spec 注释')
            continue
        kv = dict(re.findall(r'^\s*([a-z_]+)\s*:\s*(.*?)\s*$',m[1],re.M))
        missing = [k for k in KEYS if not kv.get(k,'').strip()]
        if missing:
            errors.append(f'{p.name} 缺元信息 {", ".join(missing)}')
        if any('〔' in kv.get(key,'') or 'replace-with' in kv.get(key,'') for key in KEYS):
            errors.append(f'{p.name} 元信息仍含模板占位')
        route = kv.get('route','')
        if not re.fullmatch(r'/[^\s?#]*',route):
            errors.append(f'{p.name} route 必须为不含查询/片段的逻辑路径')
        if route in seen_routes:
            errors.append(f'重复页面 route {route}')
        seen_routes.add(route)
        document = PageDocument()
        document.feed(html)
        if document.routes != [route]:
            errors.append(f'{p.name} 必须只有一个与 route 相同的根 data-page')
        page = kv.get('page','')
        if not re.fullmatch(r'P-\d{2,3}',page):
            errors.append(f'{p.name} 页面编号非法')
        if page in seen:
            errors.append(f'重复页面编号 {page}')
        seen.add(page)
        if page not in prd_pages:
            errors.append(f'{p.name} 的 {page} 不在 PRD 页面清单')
        function_ids = {i for i in identifiers(kv.get('functions','')) if i.startswith('FR-')}
        if (not function_ids or not function_ids<=set(frs)):
            errors.append(f'{p.name} functions 必须引用 S2 本期功能，未知或非本期：{sorted(function_ids-set(frs))}')
        cap_ids = {i for i in identifiers(kv.get('capabilities','')) if i.startswith('CAP-')}
        if not cap_ids and re.search(r'\b(?:READY|PARTIAL|NO_API|AMBIGUOUS)\b', kv.get('capabilities','')):
            errors.append(f'{p.name} 无 CAP 引用却声明平台能力状态')
        for cid in cap_ids:
            if cid not in caps:
                errors.append(f'{p.name} 引用 S2 未定义能力 {cid}')
            else:
                # Each CAP may have a different status; validate its own segment.
                segments = re.split(r'(?=CAP-\d{2,3})',kv.get('capabilities',''))
                seg = next((s for s in segments if re.match(re.escape(cid)+r'(?![\w-])',s)), '')
                claims = set(re.findall(r'\b(?:READY|PARTIAL|NO_API|AMBIGUOUS)\b',seg))
                if re.match(r'CAP-\d{2,3}`?\s*[:：]?\s*未核', seg):
                    claims.add('未核')
                if claims != {caps[cid].get('状态','')}:
                    errors.append(f'{p.name} {cid} 状态与 S2 不一致，或未按能力标明状态')
        parser = Regions()
        source = html[m.end():]
        parser.feed(source)
        # JS 模板字符串里的 data-op 在浏览器渲染后成为真实标注。
        op_names = sorted(set(parser.op_names) | set(
            re.findall(r'data-op\s*=\s*["\']([^"\']+)["\']', source)))
        errors.extend(f'{p.name}: {e}' for e in parser.errors)
        visible = ' '.join(document.texts)
        traces = sorted(set(TRACE_RE.findall(visible)))
        if traces:
            errors.append(f'{p.name} 可见正文含内部追溯标记：{"、".join(traces)}')
        required_page = s3_pages.get(page)
        html_regions = [region['name'] for region in parser.regions if region['name']]
        if required_page and (required_page['regions'] or required_page['ops']):
            for required in required_page['regions']:
                if not any(_related(required, actual) for actual in html_regions):
                    errors.append(f'{p.name} 缺 S3 {page} 区域标注：{required}')
            for actual in sorted(set(html_regions)):
                if not any(_related(actual, required) for required in required_page['regions']):
                    errors.append(f'{p.name} 区域 {actual} 未在 S3 {page} 区域表定义')
            for required_op in required_page['ops']:
                if not any(_related(required_op, actual) for actual in op_names):
                    errors.append(f'{p.name} 缺 S3 {page} 操作对应的 data-op：{required_op}')
            for actual_op in op_names:
                if not any(_related(actual_op, required_op) for required_op in required_page['ops']):
                    warnings.append(f'{p.name} data-op「{actual_op}」未在 S3 {page} 操作表出现，需人工核对')
        for region in parser.regions:
            if not region['name']:
                errors.append(f'{p.name} 区域名为空')
            if region['exempt']:
                if not region['reason'].strip() or region['dfs']:
                    errors.append(f'{p.name} 非数据区域豁免需原因且不能包含数据标注')
            elif not region['dfs']:
                errors.append(f'{p.name} 区域 {region["name"]} 无 data-df；纯操作/说明需显式豁免')
        if not parser.regions:
            errors.append(f'{p.name} 无区域标注')
        for region,show,df,rule in parser.items:
            if df not in names:
                errors.append(f'{p.name} 的 {df} 未在 S2 数据项定义中登记')
            mapping.append((page,region,show,df,names.get(df,''),rule))
        if not parser.operations and not op_names:
            warnings.append(f'{p.name} 无 data-op；若确实只读请人工核对')
    for pg in sorted(prd_pages-seen) if not exploratory else []:
        errors.append(f'PRD 的 {pg} 没有原型')
    coverage = section(texts.get('page',''),'覆盖与演示')
    if not exploratory and (not coverage or not re.search(r'FR-\d{3}',coverage)):
        errors.append('page-spec.md 缺已填写的覆盖与演示表')
    if not exploratory and '〔' in coverage:
        errors.append('覆盖与演示表仍为模板示例')
    if not exploratory:
        covered, covered_pages = set(), set()
        for r in rows(coverage):
            if len(r)<2:
                continue
            origin,target = identifiers(r[0]),identifiers(r[1])
            if any(i.startswith(('FR-','AC-FR-')) for i in origin):
                covered.update(origin)
                covered_pages.update(i for i in target if i.startswith('P-'))
                if not target:
                    errors.append(f'覆盖行 {r[0]} 缺 P/NP 载体')
                for ident in target:
                    if ident.startswith('P-') and ident not in seen:
                        errors.append(f'覆盖表引用不存在页面 {ident}')
                    if ident.startswith('NP-') and ident not in declared_ids(prd):
                        errors.append(f'覆盖表引用 PRD 未定义后台能力 {ident}')
        acceptance = {i for r in records(prd,'验收场景',errors,'prd.md 验收场景表') if is_current(r) for i in identifiers(' '.join(r.values())) if i.startswith('AC-FR-')}
        for ident in sorted(set(frs)|acceptance):
            if ident not in covered:
                errors.append(f'{ident} 缺需求到页面/后台的覆盖记录')
        for pg in sorted(seen-covered_pages):
            errors.append(f'{pg} 未进入覆盖与演示表；页面 functions 已核对其 FR')
    sample = texts.get('sample','')
    if not re.search(r'SD-\d{2,3}',sample) or '〔场景名称〕' in sample:
        errors.append('sample-data.md 未填写场景')
    for p in pages:
        m = SPEC_RE.search(read(p))
        if m:
            kv = dict(re.findall(r'^\s*([a-z_]+)\s*:\s*(.*?)\s*$',m[1],re.M))
            for sd in re.findall(r'SD-\d{2,3}',kv.get('scenarios','')):
                if sd not in declared_ids(sample):
                    errors.append(f'{p.name} 引用未定义场景 {sd}')
    delivery_errors, delivery_warnings = check_delivery(root,texts,pages,exploratory,pack)
    errors.extend(delivery_errors)
    warnings.extend(delivery_warnings)
    if baseline:
        check_baseline(root,baseline,errors,warnings)
    return list(dict.fromkeys(errors)),list(dict.fromkeys(warnings)),sorted(set(mapping))

def write_mapping(root,mapping):
    p = root/'s4/page-spec.md'
    def esc(s):
        return s.replace('|','\\|').replace('\n',' ')
    lines = ['## 界面区域与数据项映射','','> 从逐页原型标注生成；不是接口实测证据。','',
             '| 页面 | 区域 | 展示形态 | 数据项编号与名称 | 显示与交互规则 |',
             '| --- | --- | --- | --- | --- |']
    for page,region,show,df,name,rule in mapping:
        lines.append('| '+ ' | '.join(map(esc,[page,region,show,df+' '+name,rule]))+' |')
    new = '\n'.join(lines)+'\n\n'
    text = read(p)
    pat = r'^## 界面区域与数据项映射[^\n]*\n.*?(?=^## |\Z)'
    text = re.sub(pat,lambda _:new,text,flags=re.M|re.S) if re.search(pat,text,re.M|re.S) else text.rstrip()+'\n\n'+new
    p.write_text(text,encoding='utf-8')

def main():
    ap = JsonArgumentParser(description=__doc__)
    ap.add_argument('--round',required=True)
    ap.add_argument('--check-only',action='store_true')
    ap.add_argument('--purpose',choices=['delivery','exploration'],default='delivery')
    ap.add_argument('--json',action='store_true',help='输出 JSON')
    ap.add_argument('--pack',help='已采用设计资源根；提供时核对 handoff 资源版本')
    ap.add_argument('--baseline',help='上一轮产物根；提供时核对续号、id-map 与旧编号停用')
    ap.add_argument('--emit-preview-sources',action='store_true',
                    help='按当前逐页源输出 handoff“预览来源”表行（含 SHA-256）')
    a = ap.parse_args()
    root = Path(a.round)
    try:
        if not root.is_dir():
            message = f'目录不存在：{root}'
            if a.json:
                print(json.dumps({'ok':False,'errors':[message],'warnings':[],'mapping':[]},ensure_ascii=False,indent=2))
            else:
                print(message)
            return 2
        if a.emit_preview_sources:
            rows = preview_source_rows(root)
            if a.json:
                print(json.dumps({'ok': True, 'preview_sources': rows}, ensure_ascii=False, indent=2))
            else:
                print('| 页面 | 逐页源文件 | SHA-256 |')
                print('| --- | --- | --- |')
                for row in rows:
                    print(f"| {row['页面']} | {row['逐页源文件']} | {row['SHA-256']} |")
            return 0
        errors,warnings,mapping = check(root,a.purpose,a.pack,a.baseline)
        written = False
        if not errors and not a.check_only and a.purpose=='delivery':
            write_mapping(root,mapping)
            written = True
        if a.json:
            print(json.dumps({
                'ok': not errors,
                'purpose': a.purpose,
                'errors': errors,
                'warnings': warnings,
                'mapping': [
                    {'page':page,'region':region,'show':show,'df':df,'name':name,'rule':rule}
                    for page,region,show,df,name,rule in mapping
                ],
                'preview_sources': preview_source_rows(root),
                'mapping_written': written,
            },ensure_ascii=False,indent=2))
        else:
            for e in errors:
                print('[错误] '+e)
            for w in warnings:
                print('[提醒] '+w)
            if written:
                print(f'界面映射已生成：{len(mapping)} 行')
            print(f'合计：错误 {len(errors)}，提醒 {len(warnings)}（静态覆盖不代替实际渲染）')
        return 1 if errors else 0
    except Exception as exc:
        message = f'检查失败：{exc}'
        if a.json:
            print(json.dumps({'ok':False,'errors':[message],'warnings':[],'mapping':[]},ensure_ascii=False,indent=2))
        else:
            print(message)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
