"""S2 功能与平台映射静态检查；不验证业务语义或真实接口。S3 使用 s3-prd-writer/scripts/check_prd.py。"""
from __future__ import annotations
import argparse
from dataclasses import dataclass
from pathlib import Path
import re

ID_RE = re.compile(r'(?<![A-Za-z0-9-])(?:AC-FR-\d{3}-\d{2}|(?:BR|FR|RES|CAP|DF|NP|P|SD|DD|WB)-\d{2,3}|(?:AC|Q|D|R)\d{2,3})(?![A-Za-z0-9-])')
API_RE = re.compile(r'/[\w./{}-]*(?:/api/|/v\d(?:/|\b))[\w./{}-]*')

def read(path):
    return Path(path).read_text(encoding='utf-8-sig')

def without_code(text):
    return re.sub(r'```.*?```', lambda m: '\n' * m[0].count('\n'), text, flags=re.S)

def ids(text):
    return ID_RE.findall(text)

def split_row(line):
    return [c.strip() for c in re.split(r'(?<!\\)\|', line.strip().strip('|'))]

@dataclass
class Table:
    heading: str
    header: list[str]
    rows: list[list[str]]
    line: int

    def col(self, part):
        return next((i for i, h in enumerate(self.header) if part in h), None)

    def value(self, row, part):
        c = self.col(part)
        return row[c] if c is not None and c < len(row) else ''

    def exact(self, row, name):
        c = next((i for i, h in enumerate(self.header) if h.strip() == name), None)
        return row[c] if c is not None and c < len(row) else ''

def parse_tables(text, path=None):
    lines = without_code(text).splitlines()
    result, heading, i = [], '', 0
    while i < len(lines):
        line = lines[i]
        if line.startswith('#'):
            heading = line.lstrip('#').strip()
        if not line.lstrip().startswith('|'):
            i += 1
            continue
        start, block = i, []
        while i < len(lines) and lines[i].lstrip().startswith('|'):
            block.append(split_row(lines[i]))
            i += 1
        if len(block) >= 2 and all(re.fullmatch(r':?-{2,}:?', c) for c in block[1]):
            result.append(Table(heading, block[0], block[2:], start + 1))
    return result

def find_definitions(text):
    definitions = set()
    for t in parse_tables(text):
        for row in t.rows:
            if row:
                definitions.update(ids(row[0]))
    for line in without_code(text).splitlines():
        if line.startswith('#'):
            definitions.update(ids(line))
    return definitions

def find_table(tables, heading):
    return next((t for t in tables if heading in t.heading), None)

def keyed_rows(table, prefix):
    if table is None:
        return {}
    return {i: r for r in table.rows if r for i in ids(r[0]) if i.startswith(prefix)}

def metadata(text, key):
    for t in parse_tables(text):
        for row in t.rows:
            if len(row) > 1 and row[0].strip('` ') == key:
                return row[1].strip('` ')
    return ''

def active_rows(table, prefix):
    """Tables without scope columns are treated as current scope."""
    return {i:r for i,r in keyed_rows(table,prefix).items()
            if table.value(r,'状态') != '已废弃'
            and table.value(r,'本期判定') not in ('可延后','不做','已废弃')}

FR_HEAD = re.compile(r'^#{2,4}\s*(?:\d+(?:\.\d+)*\s*)?(FR-\d{3})\s+(.+?)（(P\d)')
FR_FIELD = re.compile(r'^[-*]?\s*\*{0,2}([^：:*|]+?)\*{0,2}\s*[：:]\s*(.+)$')
CARRY_RE = re.compile(r'^(直接复用|部分复用|无现成能力|待核|不适用)(?:$|[（(；;，,\s])')

def carry_value(text):
    m = CARRY_RE.match((text or '').strip())
    return m.group(1) if m else ''

def fr_sections(text):
    """功能详情小节：### FR-001 名称（P0） + 字段子弹项；小节即本期功能。"""
    result, cur = {}, None
    for line in without_code(text).splitlines():
        line = line.strip()
        m = FR_HEAD.match(line)
        if m:
            cur = m.group(1)
            result[cur] = {'name': m.group(2).strip(), 'prio': m.group(3)}
            continue
        if line.startswith('#'):
            cur = None
            continue
        if cur:
            f = FR_FIELD.match(line)
            if f:
                result[cur][f.group(1).strip()] = f.group(2).strip()
    return result

def definition_tables(text):
    """Only headings and identifier columns define IDs, never reference columns."""
    result = set()
    for t in parse_tables(text):
        if not t.header or not re.search(r'编号|^页面$|^业务节点$|^功能$|资源\s*ID',t.header[0]):
            continue
        for row in t.rows:
            if row:
                result.update(ids(row[0]))
    for line in without_code(text).splitlines():
        if line.startswith('#'):
            result.update(ids(line))
    return result

def check(root, stage='s2'):
    if stage != 's2':
        return ['S3 由 s3-prd-writer/scripts/check_prd.py 检查'], []
    paths = {k: root/v for k, v in {'brd':'s1/brd.md','feature':'s2/feature-map.md',
             'spec':'s2/data-spec.md','mbu':'s2/mbu-api-map.md'}.items()}
    texts = {k: read(p) for k, p in paths.items() if p.is_file()}
    errors, warnings = [], []
    for k in ['brd','feature','spec']:
        if k not in texts:
            errors.append(f'缺少 {paths[k].relative_to(root)}')
    tables = {k: parse_tables(v) for k, v in texts.items()}
    for k, ts in tables.items():
        for t in ts:
            for n, r in enumerate(t.rows, t.line+2):
                if len(r) != len(t.header):
                    errors.append(f'{paths[k].name}:{n} 列数 {len(r)} != {len(t.header)}（{t.heading}）')
    definitions = set().union(*(definition_tables(v) for v in texts.values())) if texts else set()
    for k, text in texts.items():
        for n, line in enumerate(without_code(text).splitlines(),1):
            for ident in ids(line):
                if ident in definitions:
                    continue
                if ident.startswith(('P-','NP-')):
                    continue  # 页面与后台能力由 S3/S4 定义；S2 修订记录可引用下游编号
                errors.append(f'{paths[k].name}:{n} 未定义 {ident}')
            if k != 'mbu' and API_RE.search(line):
                errors.append(f'{paths[k].name}:{n} 接口路径只能在 mbu-api-map.md')
    feature_text = texts.get('feature','')
    frs = fr_sections(feature_text)
    current_frs = frs
    if not frs:
        errors.append('feature-map.md 缺有效功能详情小节（### FR-xxx 名称（优先级））')
    fr_heads = re.findall(r'^#{2,4}\s*(?:\d+(?:\.\d+)*\s*)?(FR-\d{3})\s+', without_code(feature_text), re.M)
    if len(fr_heads) != len(set(fr_heads)):
        errors.append('功能详情存在重复 FR 定义')
    for fid, fields in frs.items():
        for required in ('来源需求','触发','关联资源','承载方式','数据需求','关键字段','用途','处理逻辑','输出','失败','接口状态'):
            if not fields.get(required,'').strip():
                errors.append(f'{fid} 缺字段：{required}')
    fl = find_table(tables.get('feature',[]), '功能清单')
    if not fl:
        errors.append('feature-map.md 缺功能清单表')
    else:
        listed = {i for r in fl.rows if r for i in ids(r[0]) if i.startswith('FR-')}
        for fid in current_frs:
            if fid not in listed:
                errors.append(f'{fid} 未列入功能清单')
    bt = find_table(tables.get('brd',[]), '能力清单')
    requirements = keyed_rows(bt,'R') if bt else {}
    if not bt:
        errors.append('brd.md 缺能力清单，返回 S1 补齐正式上游产物')
    else:
        for rid, row in active_rows(bt,'R').items():
            if bt.value(row,'本期判定') == '本期' and not any(rid in ids(fields.get('来源需求','')) for fields in current_frs.values()):
                errors.append(f'本期需求 {rid} 无功能承接')
    for fid, fields in frs.items():
        if bt:
            for rid in ids(fields.get('来源需求','')):
                if rid not in requirements:
                    errors.append(f'{fid} 来源需求 {rid} 不在 S1 需求清单')
                elif bt.value(requirements[rid],'本期判定') in ('可延后','不做') or bt.value(requirements[rid],'状态') == '已废弃':
                    errors.append(f'{fid} 将 S1 非本期需求 {rid} 纳入本期')
    st = find_table(tables.get('spec',[]), '数据项定义')
    dfs = keyed_rows(st,'DF-')
    if not st:
        errors.append('data-spec.md 缺数据项定义表')
    if st:
        for required in ('编号','数据项','口径与来源'):
            if st.col(required) is None:
                errors.append(f'数据项定义缺 {required} 列')
        df_list = [i for r in st.rows if r for i in ids(r[0]) if i.startswith('DF-')]
        if len(df_list) != len(set(df_list)):
                errors.append('数据项定义存在重复 DF 定义')
    for k in ('feature',):
        for ident in ids(texts.get(k,'')):
            if ident.startswith('DF-') and ident not in dfs:
                errors.append(f'{paths[k].name} 的 {ident} 未在数据项定义中登记')
    status = metadata(texts.get('feature',''),'平台映射状态')
    pending = status.startswith('待补')
    if status not in ('已核','部分已核','待补（资料缺失）'):
        errors.append('平台映射状态必须为已核 / 部分已核 / 待补（资料缺失）')
    if pending:
        warnings.append('平台资料待补，仅检查业务口径，未核能力不能用于真实联调')
        # Catalog field mappings are evidence too, even when no CAP exists.
        # Do not discard verified field mappings under an all-pending label.
        for did, row in dfs.items():
            if st.value(row, '状态') == '已核':
                errors.append(f'{did} 已有已核数据项，整体应为部分已核或已核，不能声明待补（资料缺失）')
    if 'mbu' not in texts and not pending:
        errors.append('非待补状态缺 mbu-api-map.md')
    ct = find_table(tables.get('mbu',[]),'接口能力')
    caps = keyed_rows(ct,'CAP-')
    node_table = find_table(tables.get('mbu',[]),'功能与平台节点')
    mapped = keyed_rows(node_table,'FR-')
    if node_table:
        for r in node_table.rows:
            if not ids(r[0]):
                for fid in ids(' '.join(r)):
                    if fid.startswith('FR-'):
                        mapped[fid] = r
    rt = find_table(tables.get('feature',[]),'资源清单')
    resources = keyed_rows(rt,'RES-') if rt else {}
    if rt:
        for rid, row in resources.items():
            rs = rt.value(row,'状态').strip()
            if rs not in ('已存在','部分可用','缺失','待核'):
                errors.append(f'{rid} 资源状态非法或为空：{rs or "空"}（应为 已存在/部分可用/缺失/待核）')
    fl_rows = keyed_rows(fl,'FR-') if fl else {}
    for fid, row in fl_rows.items():
        listed_carry = carry_value(fl.value(row,'承载方式'))
        if not listed_carry:
            errors.append(f'{fid} 功能清单缺合法承载方式：{fl.value(row,"承载方式") or "空"}')
        elif fid in frs:
            detail_carry = carry_value(frs[fid].get('承载方式',''))
            if detail_carry and listed_carry != detail_carry:
                errors.append(f'{fid} 承载方式与功能详情不一致（清单 {listed_carry}，详情 {detail_carry}）')
    for fid, fields in current_frs.items():
        s = fields.get('接口状态','')
        if s not in ('未核','READY','PARTIAL','NO_API','AMBIGUOUS','不适用'):
            errors.append(f'{fid} 非法或空接口状态 {s}')
        if not pending and s not in ('未核','不适用') and fid not in mapped:
            errors.append(f'{fid} 缺平台映射或缺口说明')
        if pending and s != '未核' and s != '不适用':
            errors.append(f'{fid} 平台待补却声明 {s}；已有核实部分应汇总为部分已核')
        related = [c for c in caps.values() if fid in ids(ct.value(c,'功能'))]
        if s == 'READY' and (not related or any(ct.value(c,'状态') != 'READY' for c in related)):
            errors.append(f'{fid} READY 无对应的全 READY 能力')
        if s in ('NO_API','AMBIGUOUS'):
            treatment = fields.get('无接口时的处理','').strip('—- ')
            related_decisions = [x for x in ids(treatment) if re.fullmatch(r'[QD]\d+',x)]
            if not treatment or treatment == '不适用' or not related_decisions:
                errors.append(f'{fid} {s} 缺处置或关联 Q/D')
        if status == '已核' and s == '未核':
            errors.append(f'{fid} 尚未核实，整体不能声明已核')
        raw_carry = fields.get('承载方式','').strip()
        carrier = carry_value(raw_carry)
        if raw_carry and not carrier:
            errors.append(f'{fid} 非法承载方式 {raw_carry}')
        if carrier:
            res_states = [rt.value(resources[x],'状态').strip()
                          for x in ids(fields.get('关联资源','')) if x in resources]
            node_row = mapped.get(fid)
            node_verified = bool(node_table and node_row
                                 and node_table.value(node_row,'状态').strip() == '已核'
                                 and node_table.value(node_row,'证据').strip() not in ('','未提供','待确认'))
            cap_states = [ct.value(c,'状态').strip() for c in related]
            res_reuse = any(x in ('已存在','部分可用') for x in res_states)
            cap_reuse = any(x in ('READY','PARTIAL') for x in cap_states)
            if carrier == '直接复用':
                if not (any(x == '已存在' for x in res_states) or node_verified or cap_reuse):
                    errors.append(f'{fid} 直接复用缺依据（需已存在 RES、已核节点或 READY/PARTIAL CAP）')
                if any(x in ('部分可用','缺失','待核') for x in res_states):
                    errors.append(f'{fid} 直接复用只能引用已存在资源')
                if cap_states and any(x not in ('READY','PARTIAL') for x in cap_states):
                    errors.append(f'{fid} 直接复用关联了未核实的能力')
            elif carrier == '部分复用':
                if not (res_reuse or node_verified or cap_reuse):
                    errors.append(f'{fid} 部分复用缺依据（需已存在/部分可用 RES、已核节点或 READY/PARTIAL CAP）')
                gap = fields.get('失败','') + ' ' + fields.get('无接口时的处理','')
                if not any(re.fullmatch(r'[QD]\d+', x) for x in ids(gap)):
                    errors.append(f'{fid} 部分复用缺缺口说明或关联 Q/D')
            elif carrier == '无现成能力':
                if s != 'NO_API':
                    errors.append(f'{fid} 无现成能力需接口状态为 NO_API')
                if res_reuse or node_verified or cap_reuse:
                    errors.append(f'{fid} 无现成能力与已有可复用依据冲突')
            elif carrier == '待核':
                if s not in ('未核','AMBIGUOUS'):
                    errors.append(f'{fid} 承载方式待核时接口状态应为 未核 或 AMBIGUOUS')
            elif carrier == '不适用':
                if s != '不适用':
                    errors.append(f'{fid} 承载方式不适用时接口状态应为不适用')
            if pending and carrier not in ('待核','不适用'):
                errors.append(f'{fid} 平台待补却声明承载方式 {carrier}')
            if status == '已核' and carrier == '待核' and s != 'AMBIGUOUS':
                errors.append(f'{fid} 平台已核却声明承载方式 待核')
        if s == '不适用' and carrier and carrier != '不适用':
            errors.append(f'{fid} 接口状态不适用时承载方式应为不适用')
    for cid, r in caps.items():
        s, level = ct.value(r,'状态'), ct.value(r,'证据等级')
        if s not in ('未核','READY','PARTIAL','NO_API','AMBIGUOUS'):
            errors.append(f'{cid} 接口状态非法或为空')
        if pending and s != '未核':
            errors.append(f'{cid} 已有核实能力，整体应改为部分已核而非待补')
        if s == 'READY' and (level != 'E2' or not ct.exact(r,'证据').strip()):
            errors.append(f'{cid} READY 需要 E2 和非空证据；真实性需人工核对')
        if s == 'READY':
            needed = ['方法与路径','使用的字段','粒度与主键','权限','空结果','无权限','超时']
            missing = [key for key in needed if ct.value(r,key).strip() in ('','未核','未提供','待确认','TBD')]
            if missing:
                errors.append(f'{cid} READY 缺契约项：{", ".join(missing)}')
        if s in ('PARTIAL','READY') and level not in ('E0','E1','E2'):
            errors.append(f'{cid} 证据等级非法或为空')
        if s == 'NO_API' and not ct.exact(r,'证据').strip():
            errors.append(f'{cid} NO_API 缺查询或材料依据')
        if s == 'PARTIAL' and not all(x in ct.value(r,'备注') for x in ('已确认','阻塞')):
            errors.append(f'{cid} PARTIAL 需已确认和被阻塞字段')
    return list(dict.fromkeys(errors)), warnings

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--round',required=True)
    ap.add_argument('--stage',choices=['s2'],default='s2')
    ap.add_argument('--impact',nargs='*')
    args = ap.parse_args()
    root = Path(args.round)
    if not root.is_dir():
        print(f'目录不存在：{root}')
        return 2
    if args.impact is not None:
        wanted = set(args.impact)
        for folder in ('s1','s2','s3','s4'):
            for p in sorted((root/folder).rglob('*')):
                if p.is_file() and p.suffix in ('.md','.html'):
                    for n,l in enumerate(read(p).splitlines(),1):
                        if wanted.intersection(ids(l)):
                            print(f'{p.relative_to(root)}:{n}: {l.strip()[:160]}')
        return 0
    errors, warnings = check(root,args.stage)
    for e in errors:
        print('[错误] '+e)
    for w in warnings:
        print('[提醒] '+w)
    print(f'合计：错误 {len(errors)}，提醒 {len(warnings)}（仅静态检查）')
    return 1 if errors else 0

if __name__ == '__main__':
    raise SystemExit(main())
