#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""S1 BRD 结构与编号的确定性检查；不判断业务语义、内容深度或真实验收价值。

用法: python -B -X utf8 tools/check_brd.py <brd.md> [--json]
退出码: 0=无错误；1=存在错误或文件无法读取。
"""
from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path


ID_RE = re.compile(r'(?<![A-Za-z0-9-])(?:BR-\d{2,3}|(?:AC|Q|D|R)\d{2,3})(?![A-Za-z0-9-])')
CHAPTERS = (
    '1. 背景与问题', '2. 用户与关键场景', '3. 目标与验收', '4. 方案概述',
    '5. 范围与 MVP', '6. 排除项', '7. 依赖与风险', '8. 待确认与决策',
)
SUBSECTIONS = (
    '1.1', '1.2', '2.1', '2.2', '3.1', '3.2', '3.3',
    '4.1', '4.2', '4.3', '4.4', '4.5', '4.6', '5.1', '5.2', '8.1', '8.2',
)
INFO_FIELDS = ('项目或功能名', '版本/日期', '状态', '负责人', '确认', '上游输入', '取材状态', '本版变更')
SHAPE_FIELDS = ('产品类型与运行终端', '使用者与产物的关系', '人与系统的分工', '必须沿用的平台、规范或系统')
R_VERDICTS = {'本期', '可延后', '不做'}
R_STATES = {'草稿', '待评审', '已确认', '已废弃'}
AC_STATES = {'草稿', '待评审', '已确认'}
Q_STATES = {'open', 'blocked', 'resolved', 'accepted'}
DOC_STATES = ('已确认', '待评审', '草稿')


def without_code(text):
    return re.sub(r'```.*?```', lambda m: '\n' * m[0].count('\n'), text, flags=re.S)


def clean(cell):
    return cell.strip().strip('`').strip()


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
        return clean(row[c]) if c is not None and c < len(row) else ''


def parse_tables(text):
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


def find_table(tables, keyword):
    return next((t for t in tables if keyword in t.heading), None)


def keyed_rows(table, prefix):
    if table is None:
        return []
    out = []
    for row in table.rows:
        if not row:
            continue
        for token in ID_RE.findall(clean(row[0])):
            if token.startswith(prefix):
                out.append((token, row))
    return out


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []

    def error(self, message, line=None):
        self.errors.append({'line': line, 'message': message})

    def warn(self, message, line=None):
        self.warnings.append({'line': line, 'message': message})


def check_text(text, path):
    report = Report()
    lines = without_code(text).splitlines()

    # 章节与必需小节
    chapter_numbers = set()
    for line in lines:
        m = re.match(r'^##\s+(\d+)\.[、\s]', line)
        if m:
            chapter_numbers.add(int(m.group(1)))
    if not any(re.match(r'^##\s+文档信息\s*$', line) for line in lines):
        report.error('缺少章节：文档信息')
    for num, title in enumerate(CHAPTERS, 1):
        if num not in chapter_numbers:
            report.error(f'缺少章节：{title}')
    subs = {}
    for n, line in enumerate(lines, 1):
        m = re.match(r'^###\s+(\d+\.\d+)(?:\s|$)', line)
        if m:
            subs.setdefault(m.group(1), n)
    for sub in SUBSECTIONS:
        if sub not in subs:
            report.error(f'缺少必需小节：{sub}')

    tables = parse_tables(text)

    # 文档信息
    info_table = find_table(tables, '文档信息')
    info = {}
    if info_table is not None:
        for row in info_table.rows:
            if len(row) >= 2:
                key = re.sub(r'\s+', '', clean(row[0]))
                info[key] = clean(row[1])
    if info_table is None:
        report.error('缺少文档信息表')
    else:
        for field in INFO_FIELDS:
            key = re.sub(r'\s+', '', field)
            if key not in info:
                report.error(f'文档信息缺少字段：{field}', info_table.line)
            elif not info[key]:
                report.error(f'文档信息字段为空：{field}', info_table.line)
    state_value = info.get('状态', '')
    doc_state = next((s for s in DOC_STATES if s in state_value), '')
    if state_value and not doc_state:
        report.error(f'文档状态应为 草稿/待评审/已确认 之一，当前：{state_value!r}',
                     info_table.line if info_table else None)

    # 必需表格
    cap_table = find_table(tables, '能力清单')
    rule_table = find_table(tables, '关键规则')
    ac_table = find_table(tables, '验收基线')
    q_table = find_table(tables, '待确认')
    d_table = find_table(tables, '已确认决策')
    for label, table in (('能力清单', cap_table), ('关键规则', rule_table), ('验收基线', ac_table),
                         ('8.1 待确认', q_table), ('8.2 已确认决策', d_table)):
        if table is None:
            report.error(f'缺少表格：{label}')

    # 4.2 能力清单 R
    r_rows = keyed_rows(cap_table, 'R')
    if cap_table is not None and not r_rows:
        report.error('能力清单表没有 R 编号行', cap_table.line)
    r_seen = set()
    current_r = []
    for rid, row in r_rows:
        if rid in r_seen:
            report.error(f'编号重复：{rid}', cap_table.line)
        r_seen.add(rid)
        verdict = cap_table.value(row, '本期判定')
        status = cap_table.value(row, '状态')
        name = cap_table.value(row, '能力')
        if verdict not in R_VERDICTS:
            report.error(f'{rid} 的本期判定应为 本期/可延后/不做，当前：{verdict!r}', cap_table.line)
        if status not in R_STATES:
            report.error(f'{rid} 的状态应为 草稿/待评审/已确认/已废弃，当前：{status!r}', cap_table.line)
        if not name:
            report.error(f'{rid} 缺少能力名称', cap_table.line)
        if verdict == '本期' and status != '已废弃':
            current_r.append((rid, name, status))

    # 4.3 关键规则 BR
    br_rows = keyed_rows(rule_table, 'BR-')
    br_seen = set()
    for bid, _ in br_rows:
        if bid in br_seen:
            report.error(f'编号重复：{bid}', rule_table.line)
        br_seen.add(bid)

    # 3.3 验收基线 AC
    ac_rows = keyed_rows(ac_table, 'AC')
    ac_seen = set()
    for aid, _ in ac_rows:
        if aid in ac_seen:
            report.error(f'编号重复：{aid}', ac_table.line)
        ac_seen.add(aid)
    if ac_table is not None:
        ac_text = '\n'.join(' | '.join(r) for r in ac_table.rows)
        for aid, row in ac_rows:
            target = ac_table.value(row, '验收对象')
            obs = ac_table.value(row, '可观察业务结果')
            method = ac_table.value(row, '验证方法及记录')
            status = ac_table.value(row, '状态')
            if not target:
                report.error(f'{aid} 缺少验收对象', ac_table.line)
            if not obs:
                report.error(f'{aid} 缺少可观察业务结果', ac_table.line)
            if not method:
                report.error(f'{aid} 缺少验证方法及记录', ac_table.line)
            if status not in AC_STATES:
                report.error(f'{aid} 的状态应为 草稿/待评审/已确认，当前：{status!r}', ac_table.line)
        for rid, name, _ in current_r:
            if name and name not in ac_text:
                report.error(f'{rid}（{name}）没有对应的验收基线 AC',
                             cap_table.line if cap_table else None)

    # 8.1 待确认 Q
    q_rows = keyed_rows(q_table, 'Q')
    q_seen = set()
    pending = 0
    resolved = 0
    for qid, row in q_rows:
        if qid in q_seen:
            report.error(f'编号重复：{qid}', q_table.line)
        q_seen.add(qid)
    for qid, row in q_rows:
        for label in ('问题', '影响', '是否阻塞', '选项与推荐', '负责人'):
            if not q_table.value(row, label):
                report.error(f'{qid} 缺少字段：{label}', q_table.line)
        status = q_table.value(row, '状态')
        if status not in Q_STATES:
            report.error(f'{qid} 的状态应为 open/blocked/resolved/accepted，当前：{status!r}', q_table.line)
        elif status in {'open', 'blocked'}:
            pending += 1
        elif status == 'resolved':
            resolved += 1

    # 8.2 已确认决策 D
    d_rows = keyed_rows(d_table, 'D')
    d_seen = set()
    for did, _ in d_rows:
        if did in d_seen:
            report.error(f'编号重复：{did}', d_table.line)
        d_seen.add(did)
    for did, row in d_rows:
        if not d_table.value(row, '确认人'):
            report.error(f'{did} 缺少确认人', d_table.line)
        if not d_table.value(row, '时间'):
            report.error(f'{did} 缺少确认时间', d_table.line)
    if resolved and not d_rows:
        report.warn('8.1 有 resolved 的 Q，但 8.2 没有 D 记录', q_table.line if q_table else None)

    # 状态与确认一致性
    if doc_state == '已确认':
        confirm = info.get('确认', '')
        if not confirm or confirm.startswith('待确认'):
            report.error('文档状态为已确认，但确认栏未填写确认人/决定/日期',
                         info_table.line if info_table else None)
        if pending:
            report.error(f'文档状态为已确认，但仍有 {pending} 个 open/blocked 的 Q',
                         q_table.line if q_table else None)
        for rid, name, status in current_r:
            if status != '已确认':
                report.error(f'文档状态为已确认，但 {rid}（{name}）状态为 {status}',
                             cap_table.line if cap_table else None)
        for aid, row in ac_rows:
            if ac_table.value(row, '状态') != '已确认':
                report.error(f'文档状态为已确认，但 {aid} 状态不是已确认',
                             ac_table.line if ac_table else None)

    # 4.5 产品形态（业务层字段）
    start = next((i for i, line in enumerate(lines) if re.match(r'^###\s+4\.5\b', line)), None)
    if start is not None:
        collected = []
        for line in lines[start + 1:]:
            if line.startswith('##'):
                break
            collected.append(line)
        shape_text = '\n'.join(collected)
        for field in SHAPE_FIELDS:
            if field not in shape_text:
                report.error(f'4.5 缺少字段：{field}', subs.get('4.5'))

    # 未定义编号引用
    defined = ({rid for rid, _ in r_rows} | br_seen | ac_seen | q_seen | d_seen)
    first_line = {}
    for n, line in enumerate(lines, 1):
        for token in ID_RE.findall(line):
            first_line.setdefault(token, n)
    for token in sorted(set(first_line) - defined):
        report.error(f'引用了未定义的编号：{token}', first_line[token])

    return {
        'file': str(path),
        'ok': not report.errors,
        'errors': report.errors,
        'warnings': report.warnings,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description='检查 S1 BRD 的结构与编号一致性（不判断业务语义）。')
    parser.add_argument('brd', help='brd.md 路径')
    parser.add_argument('--json', action='store_true', help='以 JSON 输出结果')
    args = parser.parse_args(argv)
    path = Path(args.brd)
    try:
        text = path.read_text(encoding='utf-8-sig')
    except (OSError, UnicodeDecodeError) as exc:
        result = {
            'file': str(path),
            'ok': False,
            'errors': [{'line': None, 'message': f'无法读取文件：{exc}'}],
            'warnings': [],
        }
    else:
        result = check_text(text, path)

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for item in result['errors']:
            loc = f'{args.brd}:{item["line"]}' if item['line'] else args.brd
            print(f'ERROR {loc}: {item["message"]}')
        for item in result['warnings']:
            loc = f'{args.brd}:{item["line"]}' if item['line'] else args.brd
            print(f'WARN  {loc}: {item["message"]}')
        if result['ok']:
            print(f'OK: {len(result["warnings"])} warning(s)')
        else:
            print(f'FAILED: {len(result["errors"])} error(s), {len(result["warnings"])} warning(s)')
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
