#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""S3 PRD 确定性检查与上游清单提取。

检查：FR、S1 AC/BR、DF、CAP 的编号覆盖与状态一致，页面与验收覆盖，review.md 结论。
清单：上游版本、编号及状态；有基线时给出新增、修改、废弃、不变。
JSON 输出；退出码 0 无错误，1 有错误，2 用法或文件错误。

用法：
  uv run "{skill-root}/scripts/check_prd.py" --round <本轮产物根目录>
  uv run "{skill-root}/scripts/check_prd.py" --mode inventory --round <本轮产物根目录> [--baseline <上一轮根目录>]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

ID_RE = re.compile(
    r"(?<![A-Za-z0-9-])(?:AC-FR-\d{3}-\d{2}|(?:BR|FR|RES|CAP|DF|NP|P|SD|DD|WB)-\d{2,3}"
    r"|(?:AC|Q|D|R)\d{2,3})(?![A-Za-z0-9-])"
)
API_RE = re.compile(r"/[\w./{}-]*(?:/api/|/v\d(?:/|\b))[\w./{}-]*")
FR_HEAD_RE = re.compile(r"^#{2,4}\s*(?:\d+(?:\.\d+)*\s*)?`?(FR-\d{3})`?\s+", re.M)
PAGE_HEAD_RE = re.compile(r"^#{2,4}\s*(?:\d+(?:\.\d+)*\s*)?`?(P-\d{2})`?\b", re.M)
STATUS_WORD_RE = re.compile(r"(?<![A-Za-z0-9_])(?:READY|PARTIAL|NO_API|AMBIGUOUS)(?![A-Za-z0-9_])|未核|不适用")
INTERFACE_FIELD_RE = re.compile(r"^\s*(?:[-*]\s*)?\**\s*(平台与接口限制|平台限制|接口状态)\s*\**\s*[：:]\s*(.*)$")
REQUIRED_SECTIONS = (
    "文档信息", "产品定位", "产品方案概述", "用户流程与信息架构", "功能需求", "业务规则",
    "页面与交互要求", "数据、权限与埋点", "异常与边界", "依赖、风险与发布", "验收标准", "待确认事项",
)
REQUIRED_SUBSECTIONS = (
    "修改记录", "方案原则", "能力范围", "MVP 与暂缓", "非功能需求", "涉及系统与影响范围",
    "主流程", "分支与异常流程", "页面清单与导航", "关键状态",
    "模块规划", "功能总览", "后台与外部能力",
    "业务规则", "状态转换", "指标与算法",
    "交互与反馈规则", "文案与术语", "响应式与多端",
    "业务数据对象与用途", "功能权限矩阵", "数据权限", "埋点",
    "依赖", "风险", "发布",
    "验收场景", "Given / When / Then", "验收清单",
    "待确认", "已确认决策",
)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def without_code(text: str) -> str:
    return re.sub(r"```.*?```", lambda m: "\n" * m[0].count("\n"), text, flags=re.S)


def ids(text: str) -> list[str]:
    return ID_RE.findall(text)


def _duplicates(values: list[str]) -> list[str]:
    return sorted({v for v in values if values.count(v) > 1})


def _prd_owned(ident: str) -> bool:
    return ident.startswith(("AC-FR-", "NP-", "P-")) or re.fullmatch(r"[QD]\d{2,3}", ident) is not None


def _status_words(text: str) -> set[str]:
    return set(m.group(0) for m in STATUS_WORD_RE.finditer(text))


def _prd_fr_interface(body: str) -> tuple[bool, set[str], str]:
    """取 FR 详设里结构化的接口字段值，不把正文里碰巧提到状态词的句子当字段。"""
    values: list[str] = []
    for raw in body.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("|"):
            cells = split_row(line)
            if cells and cells[0].strip("* ") in ("平台与接口限制", "平台限制", "接口状态"):
                values.append(cells[1] if len(cells) > 1 else "")
            continue
        field = INTERFACE_FIELD_RE.match(line)
        if field:
            values.append(field.group(2))
    value = "；".join(v for v in values if v)
    return bool(values), _status_words(value), value


def _has_interface_disposition(expected: str, value: str) -> bool:
    if expected in ("READY", "不适用"):
        return True
    residual = re.sub(r"接口状态|平台映射状态|平台与接口限制|平台限制|READY|PARTIAL|NO_API|AMBIGUOUS|未核|不适用|[：:，,。;；()（）\-\s]", "", value)
    return len(residual) >= 2


def _family_index(ident: str) -> tuple[str, int] | None:
    m = re.fullmatch(r"AC-(FR-\d{3})-(\d{2})", ident)
    if m:
        return ("AC-" + m.group(1), int(m.group(2)))
    m = re.fullmatch(r"([A-Z]+)-?(\d+)", ident)
    return (m.group(1), int(m.group(2))) if m else None


def split_row(line: str) -> list[str]:
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


@dataclass
class Table:
    heading: str
    header: list[str]
    rows: list[list[str]]
    line: int

    def col(self, part: str):
        return next((i for i, h in enumerate(self.header) if part in h), None)

    def value(self, row: list[str], part: str) -> str:
        c = self.col(part)
        return row[c] if c is not None and c < len(row) else ""


def parse_tables(text: str) -> list[Table]:
    lines = without_code(text).splitlines()
    result: list[Table] = []
    heading, i = "", 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("#"):
            heading = line.lstrip("#").strip()
        if not line.lstrip().startswith("|"):
            i += 1
            continue
        start, block = i, []
        while i < len(lines) and lines[i].lstrip().startswith("|"):
            block.append(split_row(lines[i]))
            i += 1
        if len(block) >= 2 and all(re.fullmatch(r":?-{2,}:?", c) for c in block[1]):
            result.append(Table(heading, block[0], block[2:], start + 1))
    return result


def find_table(tables: list[Table], heading: str):
    return next((t for t in tables if heading in t.heading), None)


def keyed_rows(table: Table | None, prefix: str) -> dict[str, list[str]]:
    if table is None:
        return {}
    return {i: r for r in table.rows if r for i in ids(r[0]) if i.startswith(prefix)}


def metadata(text: str, key: str) -> str:
    for t in parse_tables(text):
        for row in t.rows:
            if len(row) > 1 and row[0].strip("` ") == key:
                return row[1].strip("` ")
    return ""


def active_rows(table: Table | None, prefix: str) -> dict[str, list[str]]:
    """无范围列的表格按本期处理。"""
    if table is None:
        return {}
    return {
        i: r for i, r in keyed_rows(table, prefix).items()
        if table.value(r, "状态") != "已废弃"
        and table.value(r, "本期判定") not in ("可延后", "不做", "已废弃")
    }


def definition_tables(text: str) -> set[str]:
    result: set[str] = set()
    for t in parse_tables(text):
        if not t.header or not re.search(r"编号|^页面$|^业务节点$|^功能$|资源\s*ID", t.header[0]):
            continue
        for row in t.rows:
            if row:
                result.update(ids(row[0]))
    for line in without_code(text).splitlines():
        if line.startswith("#"):
            result.update(ids(line))
    return result


def headings(text: str) -> str:
    return "\n".join(line for line in without_code(text).splitlines() if line.startswith("#"))


def heading_texts(text: str) -> set[str]:
    result = set()
    for line in without_code(text).splitlines():
        if not line.startswith("#"):
            continue
        name = line.lstrip("#").strip()
        name = re.sub(r"^\d+(?:\.\d+)*\s+", "", name)
        result.add(name)
    return result


def fr_body(text: str) -> dict[str, str]:
    """PRD 每个 FR 详设标题下的正文。"""
    result: dict[str, str] = {}
    cur = None
    for line in without_code(text).splitlines():
        m = re.match(r"^#{2,4}\s*(?:\d+(?:\.\d+)*\s*)?`?(FR-\d{3})`?\s*(.*)$", line.strip())
        if m:
            cur = m.group(1)
            result[cur] = ""
            continue
        if line.startswith("#"):
            cur = None
            continue
        if cur:
            result[cur] += line.strip() + "\n"
    return result


def fr_fields(text: str) -> dict[str, dict[str, str]]:
    """S2 功能详情字段。"""
    result: dict[str, dict[str, str]] = {}
    cur = None
    field_re = re.compile(r"^[-*]?\s*\*{0,2}([^：:*|]+?)\*{0,2}\s*[：:]\s*(.+)$")
    heading_re = re.compile(r"^#{2,4}\s*(?:\d+(?:\.\d+)*\s*)?`?(FR-\d{3})`?\s+")
    for line in without_code(text).splitlines():
        line = line.strip()
        if line.startswith("#") and heading_re.match(line):
            cur = heading_re.match(line).group(1)
            result[cur] = {}
            continue
        if line.startswith("#"):
            cur = None
            continue
        if cur:
            f = field_re.match(line)
            if f:
                result[cur][f.group(1).strip()] = f.group(2).strip()
    return result


def fr_ids(text: str) -> set[str]:
    return set(FR_HEAD_RE.findall(without_code(text)))


def check(root: Path, baseline: Path | None = None) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    paths = {
        "brd": root / "s1" / "brd.md",
        "feature": root / "s2" / "feature-map.md",
        "spec": root / "s2" / "data-spec.md",
        "mbu": root / "s2" / "mbu-api-map.md",
        "prd": root / "s3" / "prd.md",
        "review": root / "s3" / "review.md",
    }
    texts = {k: read(p) for k, p in paths.items() if p.is_file()}
    for k in ("brd", "feature", "spec", "prd", "review"):
        if k not in texts:
            errors.append(f"缺少 {paths[k].relative_to(root)}")

    tables = {k: parse_tables(v) for k, v in texts.items()}
    for k, ts in tables.items():
        for t in ts:
            for n, r in enumerate(t.rows, t.line + 2):
                if len(r) != len(t.header):
                    errors.append(f"{paths[k].name}:{n} 列数 {len(r)} != {len(t.header)}（{t.heading}）")

    upstream_defs: set[str] = set()
    for k in ("brd", "feature", "spec", "mbu"):
        if k in texts:
            upstream_defs |= definition_tables(texts[k])
    prd_defs = definition_tables(texts["prd"]) if "prd" in texts else set()
    for k in ("brd", "feature", "spec", "mbu", "prd"):
        if k not in texts:
            continue
        for n, line in enumerate(without_code(texts[k]).splitlines(), 1):
            for ident in ids(line):
                if ident not in upstream_defs and not (
                    k == "prd" and _prd_owned(ident) and ident in prd_defs
                ):
                    errors.append(f"{paths[k].name}:{n} 未定义 {ident}")
            if k != "mbu" and API_RE.search(line):
                errors.append(f"{paths[k].name}:{n} 接口路径只能在 mbu-api-map.md")

    feature = texts.get("feature", "")
    frs = fr_ids(feature)
    s2_fields = fr_fields(feature)
    platform_status = metadata(feature, "平台映射状态")
    if platform_status and not platform_status.startswith("待补") and "mbu" not in texts:
        errors.append("平台映射状态非待补，缺 s2/mbu-api-map.md")
    if not frs:
        errors.append("feature-map.md 缺有效功能详情小节（### FR-xxx 名称（优先级））")
    for n, line in enumerate(without_code(feature).splitlines(), 1):
        if line.startswith("###") and re.search(r"FR-\d{3}", line) and not FR_HEAD_RE.search(line):
            errors.append(f"feature-map.md:{n} FR 标题格式应为 ### FR-xxx 名称（优先级）")

    prd = texts.get("prd", "")
    if prd:
        prd_tables = tables.get("prd", [])
        prd_heads = headings(prd)
        for section in REQUIRED_SECTIONS:
            if section not in prd_heads:
                errors.append(f"prd.md 缺章节：{section}")
        subheads = heading_texts(prd)
        for section in REQUIRED_SUBSECTIONS:
            if section not in subheads:
                errors.append(f"prd.md 缺模板小节：{section}")
        prd_fr_head_list = FR_HEAD_RE.findall(without_code(prd))
        for dup in _duplicates(prd_fr_head_list):
            errors.append(f"prd.md 存在重复 FR 标题：{dup}")
        pfrs = set(prd_fr_head_list)
        for fid in sorted(frs - pfrs):
            errors.append(f"{fid} 缺 PRD 逐功能定义标题")
        for fid in sorted(pfrs - frs):
            errors.append(f"PRD 新增未回写 S2 的 {fid}")
        body_map = fr_body(prd)
        for fid, body in body_map.items():
            if fid in frs and not body.strip():
                errors.append(f"{fid} 的 PRD 逐功能定义无内容")

        overview = find_table(prd_tables, "功能总览")
        if overview is None:
            errors.append("prd.md 缺功能总览表")
        else:
            listed_list = [i for r in overview.rows if r for i in ids(r[0]) if i.startswith("FR-")]
            for dup in _duplicates(listed_list):
                errors.append(f"prd.md 功能总览存在重复 FR 行：{dup}")
            listed_frs = set(listed_list)
            for fid in sorted(frs - listed_frs):
                errors.append(f"{fid} 未列入功能总览")
            inactive = set()
            for row in overview.rows:
                if not row:
                    continue
                if overview.value(row, "本期判定") in ("可延后", "不做", "已废弃"):
                    inactive.update(i for i in ids(row[0]) if i.startswith("FR-"))
            for fid in sorted(inactive & pfrs):
                errors.append(f"非本期或已废弃功能 {fid} 不应有 PRD 逐功能定义")

        page_table = find_table(prd_tables, "页面清单")
        page_ids: set[str] = set()
        covered_frs: set[str] = set()
        if page_table is None:
            errors.append("prd.md 缺页面清单表")
        else:
            page_list = [i for row in page_table.rows if row for i in ids(row[0]) if i.startswith("P-")]
            for dup in _duplicates(page_list):
                errors.append(f"prd.md 页面清单存在重复页面行：{dup}")
            for row in page_table.rows:
                if not row:
                    continue
                page_ids.update(i for i in ids(row[0]) if i.startswith("P-"))
                covered_frs.update(i for i in ids(" ".join(row)) if i.startswith("FR-"))
        page_head_list = PAGE_HEAD_RE.findall(without_code(prd))
        for dup in _duplicates(page_head_list):
            errors.append(f"prd.md 存在重复页面标题：{dup}")
        page_heads = set(page_head_list)
        for pid in sorted(page_ids - page_heads):
            errors.append(f"{pid} 缺页面详设标题")
        for pid in sorted(page_heads - page_ids):
            errors.append(f"{pid} 未列入页面清单")
        np_table = find_table(prd_tables, "后台与外部能力")
        np_covered: set[str] = set()
        if np_table:
            np_list = [i for row in np_table.rows if row for i in ids(row[0]) if i.startswith("NP-")]
            for dup in _duplicates(np_list):
                errors.append(f"prd.md 后台与外部能力存在重复 NP 行：{dup}")
            for row in np_table.rows:
                if row:
                    np_covered.update(i for i in ids(" ".join(row)) if i.startswith("FR-"))
        for fid in sorted(frs - covered_frs - np_covered):
            errors.append(f"{fid} 无页面或后台能力承接")

        if "非功能需求" not in prd_heads:
            errors.append("prd.md 缺非功能需求")
        if re.search(r"^#{1,6}\s*评审记录\s*$", without_code(prd), re.M):
            errors.append("评审结论只在 review.md 记录，prd.md 不设评审记录")

        ac_table = find_table(prd_tables, "验收场景")
        acceptance = keyed_rows(ac_table, "AC-FR-")
        if ac_table is None:
            errors.append("prd.md 缺验收场景表")
        else:
            ac_list = [i for r in ac_table.rows if r for i in ids(r[0]) if i.startswith("AC-FR-")]
            for dup in _duplicates(ac_list):
                errors.append(f"prd.md 验收场景存在重复验收编号：{dup}")
        for ac in sorted(acceptance):
            link = re.match(r"AC-(FR-\d{3})-\d{2}$", ac)
            if link and link.group(1) not in frs:
                errors.append(f"{ac} 引用的功能 {link.group(1)} 不在本期功能中")
        for fid in sorted(frs):
            if not any(
                ac.startswith("AC-" + fid + "-") or fid in ids(" ".join(row))
                for ac, row in acceptance.items()
            ):
                errors.append(f"{fid} 缺功能级验收定义，不能只在正文提到 AC")
        for label, prefix in (("待确认", "Q"), ("已确认决策", "D")):
            t = find_table(prd_tables, label)
            if t:
                vals = [
                    i for r in t.rows if r for i in ids(r[0])
                    if re.fullmatch(prefix + r"\d{2,3}", i)
                ]
                for dup in _duplicates(vals):
                    errors.append(f"prd.md {label}表存在重复编号：{dup}")

        active_baselines: set[str] = set()
        for label, prefix in (("验收基线", "AC"), ("关键规则", "BR-")):
            t = find_table(tables.get("brd", []), label)
            active_baselines.update(active_rows(t, prefix))
        for ident in sorted(active_baselines):
            if re.fullmatch(r"AC\d+", ident):
                if not any(ident in ids(" ".join(row)) for row in acceptance.values()):
                    errors.append(f"{ident} 未在功能级验收表承接")
            elif ident.startswith("BR-") and ident not in ids(prd):
                errors.append(f"S1 的 {ident} 在 PRD 未承接")

        spec = texts.get("spec", "")
        st = find_table(tables.get("spec", []), "数据项定义")
        dfs = keyed_rows(st, "DF-")
        df_fp: dict[str, str] = {}
        if st is None:
            errors.append("data-spec.md 缺数据项定义表")
        if st:
            df_list = [i for r in st.rows if r for i in ids(r[0]) if i.startswith("DF-")]
            for dup in _duplicates(df_list):
                errors.append(f"数据项定义存在重复 DF 定义：{dup}")
            for r in st.rows:
                if r:
                    for i in ids(r[0]):
                        if i.startswith("DF-"):
                            df_fp[i] = "|".join(c.strip() for c in r)
        for k in ("feature", "prd"):
            for ident in ids(texts.get(k, "")):
                if ident.startswith("DF-") and ident not in dfs:
                    errors.append(f"{paths[k].name} 的 {ident} 未在数据项定义中登记")
        revision = find_table(tables.get("spec", []), "修订记录")
        revised: list[str] = []
        if revision:
            revised = [i for r in revision.rows if r for i in ids(r[0]) if i.startswith("DF-")]
            for dup in _duplicates(revised):
                errors.append(f"data-spec.md 修订记录存在重复 DF 行：{dup}")
            missing_rev = sorted(set(revised) - set(dfs))
            if missing_rev:
                errors.append(f"data-spec.md 修订记录含未定义数据项：{', '.join(missing_rev)}")
        if baseline is not None:
            required_base = ("s1/brd.md", "s2/feature-map.md", "s2/data-spec.md")
            missing_base = [rel for rel in required_base if not (baseline / rel).is_file()]
            for rel in missing_base:
                errors.append(f"基线缺必需文件：{rel}")
            base_texts: dict[str, str] = {}
            if not missing_base:
                base_spec = baseline / "s2" / "data-spec.md"
                bst = find_table(parse_tables(read(base_spec)), "数据项定义")
                base_fp: dict[str, str] = {}
                if bst:
                    for r in bst.rows:
                        if r:
                            for i in ids(r[0]):
                                if i.startswith("DF-"):
                                    base_fp[i] = "|".join(c.strip() for c in r)
                for fid, fp in df_fp.items():
                    if base_fp.get(fid) != fp and fid not in set(revised):
                        errors.append(f"data-spec.md 新增或修订 {fid} 未在修订记录登记")
                for key, rel in (
                    ("brd", "s1/brd.md"),
                    ("feature", "s2/feature-map.md"),
                    ("spec", "s2/data-spec.md"),
                    ("mbu", "s2/mbu-api-map.md"),
                    ("prd", "s3/prd.md"),
                ):
                    base_path = baseline / rel
                    if base_path.is_file():
                        try:
                            base_texts[key] = read(base_path)
                        except OSError as exc:
                            errors.append(f"读取基线 {rel} 失败：{exc}")
            else:
                warnings.append("基线必需文件不完整，跳过新增/修订 DF 登记、编号续号与废弃复用检查")
            if base_texts:
                baseline_ids = set().union(*(set(ids(t)) for t in base_texts.values()))
                base_max: dict[str, int] = {}
                for ident in baseline_ids:
                    indexed = _family_index(ident)
                    if indexed:
                        base_max[indexed[0]] = max(base_max.get(indexed[0], 0), indexed[1])
                current_ids = set().union(
                    *(set(ids(texts.get(k, ""))) for k in ("brd", "feature", "spec", "mbu", "prd"))
                )
                for ident in sorted(current_ids - baseline_ids):
                    indexed = _family_index(ident)
                    if not indexed:
                        continue
                    family, number = indexed
                    if number <= base_max.get(family, 0):
                        errors.append(f"新增编号 {ident} 未接续基线 {family} 最大号")
                base_deprecated: set[str] = set()
                for text in base_texts.values():
                    for line in without_code(text).splitlines():
                        if "已废弃" in line:
                            base_deprecated.update(ids(line))
                if base_deprecated:
                    active = set()
                    for k in ("brd", "feature", "spec", "mbu", "prd"):
                        for line in without_code(texts.get(k, "")).splitlines():
                            if "已废弃" not in line:
                                active.update(ids(line))
                    for ident in sorted(base_deprecated & active):
                        errors.append(f"编号 {ident} 已废弃后不得复用")
        if len(ids(prd)) and any(i.startswith("DF-") for i in ids(prd)) and not revision:
            warnings.append("data-spec.md 未提供修订记录表，无法静态核对新增或修订 DF 的登记")

        for fid in sorted(frs):
            expected = s2_fields.get(fid, {}).get("接口状态", "").strip()
            if not expected:
                continue
            present, claimed, value = _prd_fr_interface(body_map.get(fid, ""))
            if not present:
                errors.append(f"PRD {fid} 缺“平台与接口限制”，未保留 S2 接口状态 {expected}")
            elif not claimed:
                errors.append(f"PRD {fid} 未写 S2 接口状态 {expected}")
            elif claimed != {expected}:
                errors.append(f"PRD {fid} 的接口状态与 S2 不一致（S2={expected}）")
            if present and not _has_interface_disposition(expected, value):
                errors.append(f"PRD {fid} 未写接口限制与处置（S2={expected}）")

        ct = find_table(tables.get("mbu", []), "接口能力")
        caps = keyed_rows(ct, "CAP-")
        if "mbu" in texts:
            for ident in ids(prd):
                if ident.startswith("CAP-") and ident not in caps:
                    errors.append(f"PRD 的 {ident} 不在 S2 接口能力表")
            for line in without_code(prd).splitlines():
                if "CAP-" not in line:
                    continue
                for segment in re.split(r"(?=CAP-\d{2,3}(?![\w-]))", line):
                    cap_ids = [i for i in ids(segment) if i.startswith("CAP-")]
                    if not cap_ids:
                        continue
                    claimed = _status_words(segment)
                    if not claimed:
                        continue
                    ident = next((i for i in ids(segment) if i.startswith("CAP-")), None)
                    if claimed and ident in caps:
                        expected = ct.value(caps[ident], "状态").strip()
                        if expected and claimed != {expected}:
                            errors.append(f"PRD {ident} 的接口状态与 S2 不一致（S2={expected}）")

        if platform_status.startswith("待补"):
            warnings.append("平台资料待补，仅检查业务口径，未核能力不能用于真实联调")
        warnings.append("静态检查不判断规则语义、验收质量或真实证据，需按 review.md 审查")

    review = texts.get("review", "")
    if review:
        review_heads = headings(review)
        for section in ("审查对象", "结论", "问题列表", "验证与交接"):
            if section not in review_heads:
                errors.append(f"review.md 缺章节：{section}")
        m = re.search(r"审查结论\s*[:：]\s*\*{0,2}\s*(通过|需修改)", review)
        conclusion = m.group(1) if m else ""
        if not conclusion:
            errors.append("review.md 的审查结论必须为 通过 或 需修改")
        problem = find_table(tables.get("review", []), "问题列表")
        rows = problem.rows if problem else []
        if conclusion == "需修改" and not rows:
            errors.append("review.md 结论为需修改但问题列表为空")
        if conclusion == "通过":
            for row in rows:
                if not row:
                    continue
                severity = row[0].strip()
                state = row[-1].strip() if row else ""
                if severity in ("P0", "P1") and state not in ("已修复", "接受风险"):
                    errors.append(f"review.md 结论为通过但仍有未关闭的 {severity} 问题")
        independent = metadata(review, "是否独立审查")
        if not independent:
            errors.append("review.md 缺“是否独立审查”字段")
        elif not independent.strip().startswith(("是", "否")):
            errors.append("review.md 的“是否独立审查”字段必须取值 是 或 否")
        elif conclusion == "通过" and not independent.strip().startswith("是"):
            errors.append("review.md 未独立审查（是否独立审查：否）不得判为通过")

    return {"ok": not errors, "errors": list(dict.fromkeys(errors)), "warnings": list(dict.fromkeys(warnings))}


def _status_columns(table: Table) -> list[tuple[int, str]]:
    result = []
    for i, header in enumerate(table.header):
        if any(x in header for x in ("状态", "本期判定", "承载方式")):
            result.append((i, header))
    return result


def _version(text: str) -> str:
    for key in ("版本 / 日期", "版本、日期", "版本与日期", "版本"):
        value = metadata(text, key)
        if value:
            return value
    m = re.search(r"V\d+(?:\.\d+)+", text[:4000])
    return m.group(0) if m else ""


def _doc_inventory(text: str, path: Path, *, feature: bool = False) -> tuple[dict, dict[str, str]]:
    grouped: dict[str, set[str]] = {}
    statuses: dict[str, dict[str, str]] = {}
    fingerprints: dict[str, str] = {}
    for t in parse_tables(text):
        if not t.header or not re.search(r"编号|^页面$|^业务节点$|^功能$|资源\s*ID", t.header[0]):
            continue
        columns = _status_columns(t)
        for row in t.rows:
            if not row:
                continue
            row_ids = [i for i in ids(row[0])]
            if not row_ids:
                continue
            for ident in row_ids:
                prefix = _prefix(ident)
                if prefix:
                    grouped.setdefault(prefix, set()).add(ident)
                status = {header: row[i] for i, header in columns if i < len(row) and row[i].strip()}
                if status:
                    statuses.setdefault(ident, {}).update(status)
                fingerprints[ident] = "|".join(c.strip() for c in row)
    for line in without_code(text).splitlines():
        if not line.startswith("#"):
            continue
        for ident in ids(line):
            prefix = _prefix(ident)
            if prefix:
                grouped.setdefault(prefix, set()).add(ident)
                fingerprints.setdefault(ident, line.strip())
    data = {
        "path": str(path),
        "version": _version(text),
        "ids": {k: sorted(v) for k, v in sorted(grouped.items())},
        "status": {k: statuses[k] for k in sorted(statuses)},
    }
    if feature:
        data["platform_status"] = metadata(text, "平台映射状态")
    return data, fingerprints


def _prefix(ident: str) -> str:
    for p in ("AC-FR-", "CAP-", "FR-", "BR-", "DF-", "RES-", "NP-", "P-", "SD-", "DD-", "WB-", "AC", "Q", "D", "R"):
        if ident.startswith(p):
            return p.rstrip("-")
    return ""


def inventory(root: Path, baseline: Path | None = None) -> dict:
    docs = {
        "s1": ("s1/brd.md", False),
        "s2_feature": ("s2/feature-map.md", True),
        "s2_data": ("s2/data-spec.md", False),
        "s2_api": ("s2/mbu-api-map.md", False),
        "s3_prd": ("s3/prd.md", False),
        "s3_review": ("s3/review.md", False),
    }
    current: dict[str, dict] = {}
    current_fp: dict[tuple[str, str], str] = {}
    statuses: dict[str, dict[str, dict[str, str]]] = {}
    errors: list[str] = []
    warnings: list[str] = []
    for key, (rel, feature) in docs.items():
        path = root / rel
        if not path.is_file():
            continue
        try:
            text = read(path)
        except OSError as exc:
            errors.append(f"读取失败 {rel}: {exc}")
            continue
        data, fp = _doc_inventory(text, path, feature=feature)
        current[key] = data
        statuses[key] = data["status"]
        for ident, value in fp.items():
            current_fp[(key, ident)] = value
    for key, (rel, _feature) in docs.items():
        if key in current:
            continue
        if key in ("s1", "s2_feature", "s2_data"):
            errors.append(f"缺少 {rel}")
        elif key == "s2_api":
            warnings.append(f"当前缺 {rel}，未纳入清单")

    result: dict = {"ok": not errors, "errors": errors, "warnings": warnings, "documents": current}
    if baseline is not None:
        required_base = {"s1": "s1/brd.md", "s2_feature": "s2/feature-map.md", "s2_data": "s2/data-spec.md"}
        missing_base = [rel for rel in required_base.values() if not (baseline / rel).is_file()]
        for rel in missing_base:
            errors.append(f"基线缺必需文件：{rel}")
        base_fp: dict[tuple[str, str], str] = {}
        if not missing_base:
            for key, (rel, _feature) in docs.items():
                path = baseline / rel
                if not path.is_file():
                    continue
                try:
                    text = read(path)
                except OSError as exc:
                    errors.append(f"读取失败 {rel}: {exc}")
                    continue
                _data, fp = _doc_inventory(text, path)
                for ident, value in fp.items():
                    base_fp[(key, ident)] = value
            diff_keys = ("s1", "s2_feature", "s2_data", "s2_api")
            current_diff = {k: v for k, v in current_fp.items() if k[0] in diff_keys}
            base_diff = {k: v for k, v in base_fp.items() if k[0] in diff_keys}
            added = sorted(f"{kind}:{i}" for (kind, i) in set(current_diff) - set(base_diff))
            removed = sorted(f"{kind}:{i}" for (kind, i) in set(base_diff) - set(current_diff))
            modified = sorted(
                f"{kind}:{i}" for (kind, i) in set(current_diff) & set(base_diff)
                if current_diff[(kind, i)] != base_diff[(kind, i)]
            )
            deprecated = sorted(
                f"{kind}:{i}" for (kind, i), value in current_diff.items()
                if "已废弃" in value
            )
            unchanged = sorted(
                f"{kind}:{i}" for (kind, i) in set(current_diff) & set(base_diff)
                if current_diff[(kind, i)] == base_diff[(kind, i)] and "已废弃" not in current_diff[(kind, i)]
            )
            result["diff"] = {
                "added": added,
                "modified": modified,
                "removed": removed,
                "deprecated": deprecated,
                "unchanged": unchanged,
            }
        else:
            warnings.append("基线必需文件不完整，跳过差异比较")
    result["ok"] = not errors
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--round", help="本轮产物根目录，含 s1/ s2/ s3/")
    parser.add_argument("--mode", choices=("check", "inventory"), default="check")
    parser.add_argument("--baseline", help="上一轮产物根目录，用于 inventory 差异与新增/修订 DF 登记核对")
    args = parser.parse_args(argv)
    if not args.round:
        parser.error("缺 --round")
    root = Path(args.round)
    if not root.is_dir():
        print(json.dumps({"ok": False, "errors": [f"目录不存在：{root}"], "warnings": []}, ensure_ascii=False, indent=2))
        return 2
    if args.mode == "inventory":
        baseline = Path(args.baseline) if args.baseline else None
        if baseline is not None and not baseline.is_dir():
            print(json.dumps({"ok": False, "errors": [f"基线目录不存在：{baseline}"]}, ensure_ascii=False, indent=2))
            return 2
        result = inventory(root, baseline)
    else:
        baseline = Path(args.baseline) if args.baseline else None
        if baseline is not None and not baseline.is_dir():
            print(json.dumps({"ok": False, "errors": [f"基线目录不存在：{baseline}"]}, ensure_ascii=False, indent=2))
            return 2
        result = check(root, baseline)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
