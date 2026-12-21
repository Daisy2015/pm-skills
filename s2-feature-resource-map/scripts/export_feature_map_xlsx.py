# -*- coding: utf-8 -*-
"""功能与平台资源映射 Markdown → CSV 两张表（表头以 assets 模板为准）。

用法：
    python -X utf8 export_feature_map_xlsx.py <清单.md> [--prd <PRD.md>] [--meta <meta.json>]
                                             [--out <主表.csv>] [--force]
    python -X utf8 export_feature_map_xlsx.py <清单.md> --xlsx [...]
    python -X utf8 export_feature_map_xlsx.py --selfcheck   # 内置样例自检，不写任何文件

输出（默认 CSV，与 Markdown 同目录）：
    主表    <module>-feature-resource-map-v<版本>-<YYYYMMDD>.csv
    资源表  <module>-feature-resource-map-v<版本>-<YYYYMMDD>-resource-list.csv

表 1「功能资源映射」8 列：功能点编号、功能名称、功能描述、管理业务节点名称、
关联资源名称、关键字段、调用取数逻辑、期望资源名称（真缺资源时写「缺失」）。
表 2「资源清单范围」5 列：资源编号、业务节点名称、PT 名称、状态（已存在/部分可用/缺失/待核）、期望资源名称。

CSV 口径：UTF-8 带 BOM、CRLF 换行、一行一个对象、单元格内不换行（多值用「；」分隔）。
表头直接从 assets/feature-resource-map-template.csv 与
assets/feature-resource-map-resource-list-template.csv 读；模板表头与脚本列合同不一致时
直接报错，避免「模板改了、数据列错位」。

需要带底色（缺失整行淡红）、冻结窗格、自动筛选的 Excel 时加 --xlsx，
输出单文件两 sheet 工作簿（依赖 openpyxl）。
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from io import StringIO
from pathlib import Path

FR_HEADING_RE = re.compile(r"^#{2,4}\s*(?:\d+(?:\.\d+)*\s*)?(FR-\d{3})\s+(.+?)（(P\d)[^）]*）")
BULLET_RE = re.compile(
    r"^[-*]?\s*\*{0,2}(触发|处理逻辑|取数|判定|输出|失败|关联资源|数据需求|关键字段|用途|期望资源)"
    r"\*{0,2}\s*[：:]\s*(.+)$"
)
HEADING_RE = re.compile(r"^#{2,4}\s*(?:\d+(?:\.\d+)*\s*)?(.+?)\s*$")
RES_GROUP_RE = re.compile(r"(已存在资源|部分可用|缺失资源)")
RES_ID_RE = re.compile(r"RES-(EX-)?(\d+)((?:\s*[/、]\s*\d+)*)")

ASSETS = Path(__file__).resolve().parent.parent / "assets"
TPL_MAIN = ASSETS / "feature-resource-map-template.csv"
TPL_LIST = ASSETS / "feature-resource-map-resource-list-template.csv"

# 列合同：与模板表头逐字一致，改列必须同时改模板与脚本
HEADER_MAIN = ["功能点编号", "功能名称", "功能描述", "管理业务节点名称",
               "关联资源名称", "关键字段", "调用取数逻辑", "期望资源名称"]
HEADER_LIST = ["资源编号", "业务节点名称", "PT名称", "状态", "期望资源名称"]

# 单文件 xlsx 的列宽与配色（仅 --xlsx 用）
COL_WIDTH = {
    "功能点编号": 13, "功能名称": 24, "功能描述": 34, "管理业务节点名称": 18,
    "关联资源名称": 26, "关键字段": 34, "调用取数逻辑": 62, "期望资源名称": 26,
    "资源编号": 10, "业务节点名称": 18, "PT名称": 26, "状态": 10,
}


def demd(s: str) -> str:
    return s.replace("**", "").replace("`", "").strip()


def split_row(line: str) -> list[str]:
    return [demd(c) for c in line.strip().strip("|").split("|")]


def is_sep(line: str) -> bool:
    s = line.strip()
    return bool(re.match(r"^\|[\s:|-]+\|?\s*$", s)) and "-" in s


def fr_from_bold(line: str):
    """`**FR-001 名称（P0，备注）**` 行：名称里允许嵌套括号，`**` 前允许 `→ 关联资源：…`。"""
    m = re.match(r"^\*\*(FR-\d{3})\s+(.+?)\*\*\s*$", line.strip())
    if not m:
        return None
    body = m.group(2)
    mp = re.search(r"（(P\d)", body)
    if not mp:
        return None
    tail = body[mp.start():].strip()
    return m.group(1), demd(body[:mp.start()]), mp.group(1), tail


def parse(md: str):
    frs: dict[str, dict] = {}
    tables: dict[str, dict] = {}
    section = ""
    in_fr = False
    center = ""
    cur = None

    for raw in md.splitlines():
        line = raw.rstrip()
        if line.lstrip().startswith("#"):
            mh = FR_HEADING_RE.match(line)
            fb = fr_from_bold(line)
            if in_fr and (mh or fb):
                fid, fname, prio, tail = (
                    (mh.group(1), demd(mh.group(2)), mh.group(3), "") if mh else fb
                )
                cur = {"id": fid, "name": fname, "prio": prio, "tail": tail,
                       "center": center, "取数": "", "判定": "", "输出": "", "失败": "", "触发": ""}
                frs[cur["id"]] = cur
                continue
            h = HEADING_RE.match(line)
            if h:
                section = h.group(1)
            if line.startswith("##") and not line.startswith("###"):
                in_fr = ("功能点" in section) or ("功能详情" in section)
                cur = None
            elif in_fr and line.startswith("###") and "中心" in section:
                center = section
            continue

        if in_fr:
            fb = fr_from_bold(line)
            if fb:
                cur = {"id": fb[0], "name": fb[1], "prio": fb[2], "tail": fb[3],
                       "center": center, "取数": "", "判定": "", "输出": "", "失败": "", "触发": ""}
                frs[cur["id"]] = cur
                continue
            m = BULLET_RE.match(line)
            if m and cur is not None:
                key = "取数" if m.group(1) == "处理逻辑" else m.group(1)
                cur[key] = demd(m.group(2))
                continue

        if line.startswith("|"):
            if is_sep(line):
                continue
            cells = split_row(line)
            if not any(cells):
                continue
            tbl = tables.setdefault(section, {"header": None, "rows": []})
            if tbl["header"] is None:
                tbl["header"] = cells
            else:
                tbl["rows"].append(cells)
    return frs, tables


def table_by_key(tables: dict, key: str) -> dict | None:
    for name, tbl in tables.items():
        if key in name and tbl["header"] and tbl["rows"]:
            return tbl
    return None


def col_index(header: list[str], *keys: str) -> int | None:
    for i, h in enumerate(header):
        if any(k in h for k in keys):
            return i
    return None


def brief_fields(text: str, limit: int = 3) -> str:
    """关键字段只留前若干个，避免整张资源表堆进一格。"""
    items = [x.strip() for x in re.split(r"[、，,；;]", text or "") if x.strip()]
    if not items:
        return ""
    head = "、".join(items[:limit])
    return head + (f" 等 {len(items)} 项" if len(items) > limit else "")


def brief_nodes(nodes: list[str], limit: int = 2) -> str:
    """业务节点名只留 MBU 的末段（完整路径写进 md，表格里要能一眼读完）。"""
    short = []
    for n in nodes:
        s = n.split("-")[-1].strip() if "-" in n and len(n) > 12 else n
        if s and s not in short:
            short.append(s)
    if not short:
        return "—"
    if len(short) <= limit:
        return "、".join(short)
    return "、".join(short[:limit]) + f" 等 {len(short)} 个节点"


def classify_no_resource(fr: dict, fm: dict, upstream: list[str]) -> str:
    """优先使用显式归属；缺资料按业务口径，兼容历史清单的取数写法。"""
    link = fr.get("关联资源")
    if link == "业务口径":
        return "logical"
    if link == "缺失":
        return "missing"
    if res_ids(link or fr.get("取数", "")):
        return "has"
    flag = fm.get("none")
    reuse = fm.get("reuse")
    if reuse:
        return "reuse"
    if flag is True or flag == "gate":
        return "gate"
    if flag == "ui":
        return "ui"
    take = str(fr.get("取数", ""))
    if upstream or re.search(r"FR-\d{3}", take):
        return "reuse"
    if re.search(r"无（(?:写操作|流程门禁|门控|纯后端)", take):
        return "gate"
    if re.search(r"界面内|前端计算|本地计算|内存态|不请求接口", take):
        return "ui"
    if fm.get("expected") or re.search(r"缺失（[^）]+）", fr.get("tail", "")):
        return "missing"
    return "logical"


def res_ids(text: str) -> list[str]:
    """从取数段抽资源编号：支持 `RES-09/10` 连写与 `RES-EX-01`。"""
    out: list[str] = []
    for m in re.finditer(r"RES-(EX-)?(\d+)((?:\s*[/、]\s*\d+)*)", text or ""):
        prefix = "RES-EX-" if m.group(1) else "RES-"
        out.append(prefix + m.group(2))
        out.extend(prefix + n for n in re.findall(r"\d+", m.group(3) or ""))
    return out


def load_prd_descriptions(path: Path | None) -> dict[str, str]:
    """从 PRD 取每个 FR 的「用户目标 / 功能目标」，作为功能描述。"""
    if not path or not path.is_file():
        return {}
    desc: dict[str, str] = {}
    cur = None
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^#{2,4}\s*(?:[\d.]+\s*)?(FR-\d{3})\b", line.strip())
        if m:
            cur = m.group(1)
            continue
        if cur:
            s = line.strip()
            t = re.match(r"^[-*]?\s*(?:用户目标|功能目标)\s*[：:]\s*(.+)$", s)
            if not t:
                t = re.match(r"^\|\s*(?:用户目标|功能目标)\s*\|\s*(.+?)\s*\|$", s)
            if t:
                desc[cur] = demd(t.group(1))
                cur = None
    return desc


def load_meta(path):
    """读补充口径 JSON：接受 UTF-8 与带 BOM 的 UTF-8；结构错给可读提示。"""
    if path is None:
        return {}
    if not path.exists():
        print(f"找不到 --meta 文件：{path}")
        return None
    raw = path.read_text(encoding="utf-8-sig")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"--meta 不是合法 JSON：{path}（第 {exc.lineno} 行第 {exc.colno} 列：{exc.msg}）")
        return None
    if not isinstance(data, dict):
        print(f"--meta 顶层应是对象 {{}}，实际是 {type(data).__name__}：{path}")
        return None
    for key in ("resources", "functions", "extra_resources"):
        if key in data and not isinstance(data[key], list):
            print(f"--meta 的 {key} 应是数组，实际是 {type(data[key]).__name__}：{path}")
            return None
    return data


def template_header(path: Path, default: list[str]) -> list[str]:
    """以模板首行为表头合同；模板缺失用脚本常量，模板表头被改则报错。"""
    if not path.is_file():
        return list(default)
    with path.open(encoding="utf-8-sig", newline="") as f:
        first = next(csv.reader(f), [])
    first = [c.strip() for c in first]
    if first != default:
        raise SystemExit(
            f"模板表头与脚本列合同不一致：{path}\n"
            f"  模板：{'、'.join(first)}\n  脚本：{'、'.join(default)}\n"
            "改列请同时改模板与 scripts/export_feature_map_xlsx.py 的 HEADER_MAIN / HEADER_LIST。")
    return first


def cell(value) -> str:
    """CSV 单元格：去换行、去首尾空白；空值留空，缺省用「—」。"""
    s = str(value if value is not None else "")
    return s.replace("\r", " ").replace("\n", "；").strip()


def collect_resources(tables: dict) -> dict[str, dict]:
    """资源口径：优先 `资源清单` 直表（资源ID / 名称 / 关键字段）；
    没有时退到模板 §2.1 已存在资源 / §2.2 部分可用 / §2.3 缺失资源 分组表（编号 / 平台业务节点 / 关键字段）。"""
    for name, tbl in tables.items():
        h = tbl["header"]
        i_id = col_index(h, "资源ID", "资源 ID")
        if "资源清单" not in name or i_id is None:
            continue
        i_name = col_index(h, "名称")
        i_key = col_index(h, "关键字段")
        i_node = col_index(h, "业务节点")
        i_status = col_index(h, "状态")
        res: dict[str, dict] = {}
        for row in tbl["rows"]:
            raw = demd(row[i_id]) if i_id < len(row) else ""
            m = re.match(r"^(RES-(?:EX-)?\d+)", raw)
            if not m:
                continue
            res[m.group(1)] = {
                "id": m.group(1),
                "name": row[i_name] if i_name is not None and i_name < len(row) else "",
                "key": row[i_key] if i_key is not None and i_key < len(row) else "",
                "node": row[i_node] if i_node is not None and i_node < len(row) else "",
                "status": row[i_status] if i_status is not None and i_status < len(row) else "",
                "expected": "", "pt": "",
            }
        if res:
            return res

    res = {}
    for name, tbl in tables.items():
        if not RES_GROUP_RE.search(name):
            continue
        h = tbl["header"]
        i_id = col_index(h, "编号", "资源ID")
        if i_id is None:
            continue
        i_name = col_index(h, "平台业务节点", "材料表名", "扩展项", "名称")
        i_key = col_index(h, "关键字段")
        i_exp = col_index(h, "期望资源", "期望")
        group_status = ("缺失" if "缺失" in name
                        else ("部分可用" if "部分" in name else "已存在"))
        for row in tbl["rows"]:
            raw = demd(row[i_id]) if i_id < len(row) else ""
            m = re.match(r"^(RES-(?:EX-)?\d+)", raw)
            if not m:
                continue
            name_val = row[i_name] if i_name is not None and i_name < len(row) else ""
            res[m.group(1)] = {
                "id": m.group(1),
                "name": name_val,
                "key": row[i_key] if i_key is not None and i_key < len(row) else "",
                "node": name_val,
                "status": group_status,
                "expected": (row[i_exp] if group_status == "缺失" and i_exp is not None and i_exp < len(row) else ""),
                "pt": "",
            }
    return res


def build(frs: dict, tables: dict, meta: dict, desc_map: dict):
    """按列合同组装两张表的行，返回 (row1s, miss1, row2s, miss2, stats)。"""
    res_meta = {r["id"]: r for r in meta.get("resources", [])}
    fr_meta = {f["id"]: f for f in meta.get("functions", [])}

    resources = collect_resources(tables)

    rows1: list[list[str]] = []
    miss1: list[bool] = []
    miss_fr = 0
    tally: dict[str, int] = {}
    for fid, fr in frs.items():
        ids = list(dict.fromkeys(res_ids(fr.get("关联资源") or fr.get("取数", ""))))
        names, nodes, keys = [], [], []
        for rid in ids:
            r = resources.get(rid, {})
            rm = res_meta.get(rid, {})
            label = f"{rid} {r.get('name') or rm.get('name', '')}".strip()
            names.append(label)
            node = rm.get("node") or r.get("node") or ""
            if node and node not in nodes:
                nodes.append(node)
            k = brief_fields(r.get("key") or "")
            if k:
                keys.append(f"{rid}：{k}")
        upstream = re.findall(r"FR-\d{3}", fr.get("取数", ""))
        fm = fr_meta.get(fid, {})
        kind = classify_no_resource(fr, fm, upstream)
        missing = kind == "missing"
        if kind == "reuse":
            src = fm.get("reuse") or "、".join(dict.fromkeys(upstream))
            expect, res_label = "", f"—（复用上游 {src} 结果，不单独取数）"
        elif kind == "gate":
            expect, res_label = "", "—（纯流程门禁，无需外部资源）"
        elif kind == "ui":
            expect, res_label = "", "—（界面内计算，无需外部资源）"
        elif kind == "logical":
            expect, res_label = "", "业务口径"
        elif missing:
            marker = re.search(r"缺失（([^）]+)）", fr.get("tail", ""))
            expect = fr.get("期望资源") or fm.get("expected") or (marker.group(1) if marker else "")
            res_label = "缺失"
            miss_fr += 1
        else:
            gaps = [rid for rid in ids
                    if (resources.get(rid, {}).get("status") or res_meta.get(rid, {}).get("status")) == "缺失"]
            expect = "；".join(
                x for x in (
                    resources.get(rid, {}).get("expected") or res_meta.get(rid, {}).get("expected") or ""
                    for rid in gaps
                ) if x
            )
            if not expect:
                mm = re.search(r"缺失（([^）]+)）", fr.get("tail", ""))
                expect = f"缺口：{mm.group(1)}" if mm else ""
            res_label = "、".join(names)
        tally[kind] = tally.get(kind, 0) + 1
        logic_parts = []
        for k in ("数据需求", "取数", "用途", "判定", "输出", "失败"):
            if fr.get(k):
                logic_parts.append(f"{k}：{fr[k]}")
        desc = desc_map.get(fid) or fr_meta.get(fid, {}).get("desc", "") or fr.get("输出", "")
        rows1.append([
            fid, fr["name"], desc,
            brief_nodes(nodes) if nodes else (fm.get("node") or "—"),
            res_label,
            fr.get("关键字段") or "；".join(keys) or "—",
            "；".join(logic_parts),
            expect,
        ])
        miss1.append(missing)

    rows2: list[list[str]] = []
    miss2: list[bool] = []
    for rid, r in resources.items():
        rm = res_meta.get(rid, {})
        status = rm.get("status") or r.get("status") or "已存在"
        exp = rm.get("expected") or (r.get("expected", "") if status == "缺失" else "")
        rows2.append([rid, rm.get("node") or r.get("node") or "—",
                      rm.get("pt") or r.get("pt") or r.get("name", ""), status, exp])
        miss2.append(status == "缺失")
    for extra in meta.get("extra_resources", []):
        rows2.append([extra["id"], extra.get("node", "—"), extra.get("pt", "—"), "缺失",
                      extra.get("expected", "")])
        miss2.append(True)

    stats = {
        "frs": len(frs),
        "miss_fr": miss_fr,
        "tally": tally,
        "resources": len(resources) + len(meta.get("extra_resources", [])),
        "extra": len(meta.get("extra_resources", [])),
    }
    return rows1, miss1, rows2, miss2, stats


def missing_ids(rows1: list[list[str]]) -> list[str]:
    return [r[0] for r in rows1 if len(r) > 4 and r[4] == "缺失"]


def write_csv(path: Path, header: list[str], rows: list[list[str]]) -> None:
    """UTF-8 带 BOM + CRLF；列数必须与表头一致，不写出半成品。"""
    bad = [i for i, r in enumerate(rows, start=2) if len(r) != len(header)]
    if bad:
        raise SystemExit(f"内部错误：第 {bad[:5]} 行列数与表头（{len(header)} 列）不一致，未写出文件。")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\r\n")
        w.writerow([cell(c) for c in header])
        for r in rows:
            w.writerow([cell(c) for c in r])


def write_xlsx(path: Path, header1, rows1, miss1, header2, rows2, miss2) -> int:
    """单文件工作簿（两张 sheet，带底色/冻结/筛选）。返回退出码。"""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
        from openpyxl.utils import get_column_letter
    except ImportError:
        print("缺少依赖 openpyxl：pip install openpyxl（或改用默认 CSV 输出）")
        return 2

    font = "Microsoft YaHei"
    head_fill = PatternFill("solid", fgColor="EDF3FF")
    miss_fill = PatternFill("solid", fgColor="FDECEA")
    head_font = Font(name=font, size=10, bold=True, color="1D2129")
    body_font = Font(name=font, size=10, color="1D2129")
    miss_font = Font(name=font, size=10, bold=True, color="C0392B")
    thin = Side(style="thin", color="DCE6F2")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    wb = Workbook()
    ws1 = wb.active
    ws1.title = "功能资源映射"
    ws2 = wb.create_sheet("资源清单范围")
    for ws, header, rows, marks in ((ws1, header1, rows1, miss1), (ws2, header2, rows2, miss2)):
        ws.append(header)
        for row, miss in zip(rows, marks):
            ws.append(row)
            if miss:
                for c in ws[ws.max_row]:
                    c.fill = miss_fill
                    c.font = miss_font
        for i, name in enumerate(header, start=1):
            c = ws.cell(row=1, column=i)
            c.font = head_font
            c.fill = head_fill
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            c.border = border
            ws.column_dimensions[get_column_letter(i)].width = COL_WIDTH.get(name, 20)
        ws.freeze_panes = "B2"
        ws.auto_filter.ref = f"A1:{get_column_letter(len(header))}{ws.max_row}"
        ws.row_dimensions[1].height = 26
        for row in ws.iter_rows(min_row=2):
            for c in row:
                if c.font is None or c.font.bold is not True:
                    c.font = body_font
                c.alignment = Alignment(vertical="top", wrap_text=True)
                c.border = border
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
            lines = 1
            for c in row:
                w = COL_WIDTH.get(header[c.column - 1], 20)
                units = sum(2 if ord(ch) > 127 else 1 for ch in str(c.value or ""))
                lines = max(lines, -(-units // max(1, int(w * 1.05))))
            ws.row_dimensions[row[0].row].height = min(300, max(20, lines * 15 + 6))

    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        wb.save(path)
    except PermissionError:
        print(f"写入失败：{path} 正被其它程序占用（多半是 Excel 已打开）。\n"
              "关掉该文件，或改用 --out 指定另一个路径。")
        return 2
    return 0


SELFCHECK_MD = """# 自检样例 功能资源映射清单

## 1 资源清单

| 资源ID | 名称 | 类型 | 粒度与主键 | 关键字段 | 取数方式与口径 | 依赖与限制 | 状态 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| RES-01 | 样例表 | 业务节点表 | 井 | 井名、日期、日产油 | 按井名取 | 无 | 已存在 |

## 2 功能清单

| 编号 | 功能 | 来源需求 | 场景 | 用途 | 接口状态 |
| --- | --- | --- | --- | --- | --- |
| FR-001 | 有资源的功能点 | R01 | 查询 | 展示 | 未核 |
| FR-002 | 缺资源的功能点 | R01 | 查询 | 展示 | NO_API |
| FR-003 | 查看日产量趋势 | R02 | 查询 | 趋势 | 不适用 |

## 3 功能详情

**FR-001 有资源的功能点（P0）**

- **触发**：进入页面。
- **处理逻辑**：RES-01 按井名取。
- **判定**：有值即通过。
- **输出**：一张表。
- **失败**：无数据显示空态。

**FR-002 缺资源的功能点（P0）**

- **触发**：进入页面。
- **关联资源**：缺失
- **处理逻辑**：无（需要阈值配置表）。
- **期望资源**：阈值配置表
- **判定**：无。
- **输出**：一张表。
- **失败**：无配置则用默认值。

### FR-003 查看日产量趋势（P0）

- **关联资源**：业务口径
- **数据需求**：指定井和所选日期范围内的逐日产量记录。
- **关键字段**：井、日期、日产量
- **用途**：绘制所选日期范围内的趋势。
- **处理逻辑**：按井、日期聚合日产量。
- **输出**：趋势图。
- **失败**：无记录时提示调整日期范围。
"""


def selfcheck() -> int:
    """不写任何文件的自检：模板表头 → 解析 → 组装 → 写内存 CSV → 回读断言。"""
    problems: list[str] = []

    for path, default, label in ((TPL_MAIN, HEADER_MAIN, "主表"), (TPL_LIST, HEADER_LIST, "资源表")):
        try:
            head = template_header(path, default)
        except SystemExit as exc:
            problems.append(str(exc))
            head = default
        if len(head) != len(default):
            problems.append(f"{label}模板列数 {len(head)} 与脚本 {len(default)} 不一致")

    frs, tables = parse(SELFCHECK_MD)
    if len(frs) != 3:
        problems.append(f"解析功能点数量应为 3，实际 {len(frs)}")
    if not tables:
        problems.append("解析表格数量为 0")
    if res_ids(frs.get("FR-001", {}).get("取数", "")) != ["RES-01"]:
        problems.append("RES 解析异常")
    if res_ids("RES-09/10、RES-EX-01") != ["RES-09", "RES-10", "RES-EX-01"]:
        problems.append("RES 连写/扩展编号解析异常：RES-09/10、RES-EX-01")
        problems.append("RES 解析异常")

    rows1, miss1, rows2, miss2, stats = build(frs, tables, {}, {})
    if len(rows1) != 3:
        problems.append(f"主表行数应为 3，实际 {len(rows1)}")
    if miss1 != [False, True, False]:
        problems.append(f"缺失判定异常：{miss1}（应为有资源、缺失、业务口径）")
    if missing_ids(rows1) != ["FR-002"]:
        problems.append(f"缺失功能点列表异常：{missing_ids(rows1)}")
    if len(rows2) != 1 or rows2[0][3] != "已存在":
        problems.append(f"资源表异常：{rows2}")
    if stats["miss_fr"] != 1:
        problems.append(f"缺失计数应为 1，实际 {stats['miss_fr']}")

    for label, header, rows in (("主表", HEADER_MAIN, rows1), ("资源表", HEADER_LIST, rows2)):
        bad = [i for i, r in enumerate(rows) if len(r) != len(header)]
        if bad:
            problems.append(f"{label}第 {bad} 行列数与表头不一致")
        if any("\n" in cell(v) or "\r" in cell(v) for r in rows for v in r):
            problems.append(f"{label}仍有单元格换行，CSV 会错行")

    # 写内存 CSV，验证 BOM / CRLF / 表头 / 可回读
    buf = StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(HEADER_MAIN)
    w.writerows(rows1)
    raw = buf.getvalue().encode("utf-8-sig")
    if not raw.startswith(b"\xef\xbb\xbf"):
        problems.append("CSV 未带 UTF-8 BOM")
    if b"\r\n" not in raw:
        problems.append("CSV 未使用 CRLF 换行")
    back = list(csv.reader(StringIO(raw.decode("utf-8-sig"))))
    if back[0] != HEADER_MAIN:
        problems.append(f"CSV 回读表头异常：{back[0]}")
    if len(back) != 4 or len(back[0]) != 8:
        problems.append(f"CSV 回读尺寸异常：{len(back)} 行 × {len(back[0])} 列")
    if len(back) > 2 and back[2][4] != "缺失":
        problems.append("CSV 回读缺失行异常")
    if len(back) > 3:
        logical = back[3]
        if logical[4:6] != ["业务口径", "井、日期、日产量"] or logical[7]:
            problems.append("业务口径误判为缺失，或业务字段未导出")
        if "趋势" not in logical[6] or "调整日期范围" not in logical[6]:
            problems.append("业务用途或缺数据反馈未导出")

    if problems:
        print("自检失败：" + "；".join(problems))
        return 2
    print(f"自检通过：模板表头 8/5 列一致；解析 {len(frs)} 个功能点 / 2 张表；"
          f"缺失 {stats['miss_fr']} 条；CSV 带 BOM、CRLF、回读正常。脚本目录 {ASSETS.parent / 'scripts'}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="功能与平台资源映射 Markdown → CSV 两张表（表头以 assets 模板为准）")
    ap.add_argument("md", nargs="?", help="清单 Markdown；--selfcheck 时可省略")
    ap.add_argument("--prd", help="PRD 路径，用于取功能描述（用户目标）")
    ap.add_argument("--meta", help="补充口径 JSON：资源的业务节点 / PT 名称 / 状态 / 期望名称")
    ap.add_argument("--out", help="主表 CSV 路径；默认与 md 同目录同名 .csv，资源表自动加 -resource-list")
    ap.add_argument("--xlsx", action="store_true", help="输出单文件 Excel 工作簿（两张 sheet，需 openpyxl）")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--selfcheck", action="store_true", help="内置样例自检，不写任何文件")
    args = ap.parse_args()

    if args.selfcheck:
        return selfcheck()
    if not args.md:
        ap.error("缺少清单路径（或加 --selfcheck）")

    src = Path(args.md)
    if not src.is_file():
        print(f"找不到清单：{src}")
        return 2

    if args.xlsx:
        out = Path(args.out) if args.out else src.with_suffix(".xlsx")
        if out.suffix.lower() != ".xlsx":
            out = out.with_suffix(".xlsx")
        if out.exists() and not args.force:
            print(f"已存在，未覆盖：{out}（加 --force 覆盖）")
            return 2
    else:
        out = Path(args.out) if args.out else src.with_suffix(".csv")
        if out.suffix.lower() != ".csv":
            out = out.with_suffix(".csv")
        out_list = out.with_name(f"{out.stem}-resource-list.csv")
        exists = [p for p in (out, out_list) if p.exists()]
        if exists and not args.force:
            print("已存在，未覆盖：" + "、".join(str(p) for p in exists) + "（加 --force 覆盖）")
            return 2

    try:
        header1 = template_header(TPL_MAIN, HEADER_MAIN)
        header2 = template_header(TPL_LIST, HEADER_LIST)
    except SystemExit as exc:
        print(str(exc))
        return 2

    frs, tables = parse(src.read_text(encoding="utf-8"))
    if not frs:
        print("没解析到功能点：检查是否为 `**FR-001 名称（P0）**` 或 `### FR-001 名称（P0）`")
        return 2

    meta = load_meta(Path(args.meta) if args.meta else None)
    if meta is None:
        return 2
    desc_map = load_prd_descriptions(Path(args.prd) if args.prd else None)

    rows1, miss1, rows2, miss2, stats = build(frs, tables, meta, desc_map)

    if args.xlsx:
        code = write_xlsx(out, header1, rows1, miss1, header2, rows2, miss2)
        if code:
            return code
        print(f"已生成：{out}")
    else:
        try:
            write_csv(out, header1, rows1)
            write_csv(out_list, header2, rows2)
        except PermissionError as exc:
            print(f"写入失败：{exc.filename} 正被其它程序占用（多半是 Excel 已打开）。\n"
                  "关掉该文件，或改用 --out 指定另一个路径。")
            return 2
        print(f"已生成：{out}")
        print(f"已生成：{out_list}")

    tally = stats["tally"]
    gap_fr = [r[0] for r in rows1 if len(r) > 7 and r[7] and r[4] != "缺失"]
    miss_res = [r[0] for r in rows2 if len(r) > 3 and r[3] == "缺失"]
    print(f"功能点 {stats['frs']} 条：业务口径 {tally.get('logical', 0)} / 明确缺失 {stats['miss_fr']} / 引用缺失资源 {len(gap_fr)}"
          f" / 复用上游 {tally.get('reuse', 0)} / 流程门禁 {tally.get('gate', 0)}"
          f" / 界面内计算 {tally.get('ui', 0)}"
          f"｜资源 {stats['resources']} 条（缺失 {len(miss_res)}，含补充 {stats['extra']} 条）")
    miss = missing_ids(rows1)
    if miss:
        print("明确缺失资源的功能点：" + "、".join(miss))
    if gap_fr:
        print("引用缺失资源的功能点：" + "、".join(gap_fr))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
