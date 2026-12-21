#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""设计规范资源包（s4-prototype-design / jura-app-ui-ux）定位与原型合规检查。

用法：
    uv run "{skill-root}/scripts/design_pack.py" locate [--pack DIR] [--json]
    uv run "{skill-root}/scripts/design_pack.py" check  --html FILE [--pack DIR] [--json]

locate：只使用显式 --pack 或技能包内置快照，不读取项目配置或环境变量。
check ：检查一个原型 HTML 是否按资源包生成：
        1. 包完整性（manifest + 四份规范正文 + 令牌 + 组件/布局索引）
        2. var(--x) 的每个变量都能在包内 CSS 找到定义
        3. 标记块 /* design-pack:tokens */ … /* /design-pack:tokens */ 存在且闭合
        4. 标记块外无颜色字面量、无 px 字号、无 px 圆角
        5. 无模板标记残留（{{var}} 占位、@slot、@fill、@include、@defaults）
        6. 无外链资源（CDN、外链字体/图标/图片、@import url(http…)）
        7. data-zone 只用 zones.json 声明的区位名
        8. 统计引用了多少个包内组件 class
退出码：0 通过；1 有问题；--json 时 stdout 只输出 JSON，错误提示走 stderr。
"""
import argparse
import hashlib
import io
import json
import re
import os
import sys

MANIFEST_NAME = "s4-prototype-design"
DEFAULT_ASSETS = "assets"
DEFAULT_REFERENCES = "references"
SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUNDLED_PACK = os.path.join(SKILL_ROOT, "assets", "design-pack")

MARK_OPEN = "/* design-pack:tokens */"
MARK_CLOSE = "/* /design-pack:tokens */"

COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\s*\(|\bhsla?\s*\(")
FONT_SIZE_RE = re.compile(r"font-size\s*:\s*[^;}]*?\d+(?:\.\d+)?\s*(?:px|pt)\b", re.I)
RADIUS_RE = re.compile(r"border-radius\s*:\s*[^;}]*?\d+(?:\.\d+)?\s*(?:px|rem)\b", re.I)
VAR_USE_RE = re.compile(r"var\(\s*(--[A-Za-z0-9_-]+)")
VAR_DEF_RE = re.compile(r"(--[A-Za-z0-9_-]+)\s*:")
CLASS_DEF_RE = re.compile(r"\.(-?[A-Za-z_][A-Za-z0-9_-]*)")
ZONE_RE = re.compile(r"data-zone\s*=\s*[\"']([^\"']*)[\"']", re.I)
EXTERNAL_RE = re.compile(r"(?:href|src)\s*=\s*[\"']?(?:https?:)?//", re.I)
IMPORT_RE = re.compile(r"@import\s+(?:url\()?\s*[\"']?(?:https?:)?//", re.I)
STYLE_BLOCK_RE = re.compile(r"<style[^>]*>(.*?)</style>", re.S | re.I)
STYLE_ATTR_RE = re.compile(r"style\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", re.I)
TEMPLATE_MARKERS = ["@slot", "@fill", "@include", "@defaults"]
# 只认真正的装配占位（{{var}}），不把 JS/CSS 的孤立花括号当成残留
PLACEHOLDER_RE = re.compile(r"\{\{\s*[A-Za-z_][\w.-]*\s*\}\}")


class PackError(Exception):
    """资源包内容不可读或不符合约定。"""


JSON_MODE = False


class JsonArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        if JSON_MODE:
            print(json.dumps({"ok": False, "error": message}, ensure_ascii=False, indent=2))
            print(message, file=sys.stderr)
            raise SystemExit(2)
        super().error(message)


def sha256_normalized(data):
    """按 LF 规范化换行后计算哈希，兼容 Windows/Linux 检出的同一快照。"""
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def read(path):
    with io.open(path, encoding="utf-8") as handle:
        return handle.read()


def is_pack(path):
    return os.path.isfile(os.path.join(path, "manifest.json"))


def manifest_info(pack):
    try:
        data = json.loads(read(os.path.join(pack, "manifest.json")))
    except OSError as exc:
        raise PackError("无法读取 manifest.json：%s" % exc) from exc
    except ValueError as exc:
        raise PackError("manifest.json 不是合法 JSON：%s" % exc) from exc
    if not isinstance(data, dict):
        raise PackError("manifest.json 顶层必须是对象")
    roots = data.get("roots")
    if roots is not None and not isinstance(roots, dict):
        raise PackError("manifest.json 的 roots 必须是对象")
    return data


def required_files(pack):
    """按 manifest 的 roots 拼出必读文件清单；返回 [(相对路径, 是否必需)]。"""
    info = manifest_info(pack)
    roots = info.get("roots") if isinstance(info.get("roots"), dict) else {}
    assets = (roots.get("assets") or DEFAULT_ASSETS).strip("/\\")
    refs = (roots.get("references") or DEFAULT_REFERENCES).strip("/\\")

    items = [("manifest.json", True)]
    ref_dir = os.path.join(pack, refs)
    try:
        ref_docs = sorted(
            n for n in (os.listdir(ref_dir) if os.path.isdir(ref_dir) else []) if n.lower().endswith(".md")
        )
    except OSError as exc:
        raise PackError("无法读取规范正文目录 %s：%s" % (ref_dir, exc)) from exc
    for name in ref_docs:
        items.append(("%s/%s" % (refs, name), True))
    if len(ref_docs) < 4:
        items.append(("%s/（至少四份规范正文）" % refs, True))

    for rel in [
        "variables/theme/tokens.css",
        "variables/theme/bridge.css",
        "variables/theme/product-tokens.css",
        "variables/theme/tones.css",
        "variables/theme/theme-matrix.json",
        "variables/maps/token-map.json",
        "components/index.json",
        "layouts/index.json",
        "layouts/zones.json",
    ]:
        items.append(("%s/%s" % (assets, rel), True))

    style_dir = os.path.join(pack, assets, "components", "styles")
    try:
        styles = sorted(n for n in (os.listdir(style_dir) if os.path.isdir(style_dir) else []) if n.lower().endswith(".css"))
    except OSError as exc:
        raise PackError("无法读取样式目录 %s：%s" % (style_dir, exc)) from exc
    if styles:
        for name in styles:
            items.append(("%s/components/styles/%s" % (assets, name), False))
    else:
        items.append(("%s/components/styles/（至少一个样式表）" % assets, True))
    return items


def missing_files(pack):
    items = required_files(pack)
    missing = []
    for rel, required in items:
        if rel.endswith("）"):
            missing.append(rel)
            continue
        if not os.path.exists(os.path.join(pack, *rel.split("/"))):
            missing.append(rel)
    return items, missing


def verify_file_index(pack, require_index=False):
    """校验 manifest 指向的文件索引、索引哈希与索引内全部文件。"""
    info = manifest_info(pack)
    rel = info.get("fileIndex")
    if not rel:
        problems = ["manifest 缺 fileIndex，无法核对索引完整性"] if require_index else []
        return None, 0, problems
    rel = str(rel).strip("/\\")
    path = os.path.join(pack, *rel.split("/"))
    if not os.path.isfile(path):
        raise PackError("缺文件索引：%s" % rel)
    try:
        with io.open(path, "rb") as handle:
            raw = handle.read()
    except OSError as exc:
        raise PackError("无法读取文件索引 %s：%s" % (rel, exc)) from exc
    problems = []
    expected_index = info.get("fileIndexSha256")
    if not expected_index:
        problems.append("manifest 缺 fileIndexSha256，未校验文件索引完整性：%s" % rel)
    elif str(expected_index).lower() not in (hashlib.sha256(raw).hexdigest(), sha256_normalized(raw)):
        problems.append("FILE-INDEX 哈希与 manifest 不一致：%s" % rel)
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise PackError("文件索引不是合法 JSON：%s（%s）" % (rel, exc)) from exc
    files = data.get("files") if isinstance(data, dict) else None
    if not isinstance(files, dict):
        raise PackError("文件索引的 files 必须是对象")
    for name, digest in files.items():
        file_path = os.path.join(pack, *str(name).split("/"))
        if not os.path.isfile(file_path):
            problems.append("文件索引列出的文件不存在：%s" % name)
            continue
        try:
            with io.open(file_path, "rb") as handle:
                raw_file = handle.read()
        except OSError as exc:
            problems.append("无法读取文件 %s：%s" % (name, exc))
            continue
        if str(digest).lower() not in (hashlib.sha256(raw_file).hexdigest(), sha256_normalized(raw_file)):
            problems.append("文件哈希与 FILE-INDEX 不一致：%s" % name)
    return rel, len(files), problems


def locate_pack(explicit=None):
    """返回 (pack 或 None, 解析来源说明)。"""
    if explicit:
        if is_pack(os.path.abspath(explicit)):
            return (os.path.abspath(explicit), "命令行 --pack")
        return (None, "命令行 --pack 指向的目录不是有效资源包（缺 manifest.json）")
    if BUNDLED_PACK and is_pack(BUNDLED_PACK):
        return (os.path.abspath(BUNDLED_PACK), "技能包内置快照")
    return (None, "未找到（已查 --pack 与技能包内置快照）")


def collect_css(pack):
    """包内全部 CSS：(路径, 文本)。"""
    out = []
    for root, dirs, files in os.walk(pack):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__")]
        for name in files:
            if name.lower().endswith(".css"):
                path = os.path.join(root, name)
                try:
                    out.append((path, read(path)))
                except (OSError, UnicodeError) as exc:
                    raise PackError("无法读取样式文件 %s：%s" % (path, exc)) from exc
    return out


def zone_names(pack):
    roots = manifest_info(pack).get("roots") or {}
    assets = (roots.get("assets") or DEFAULT_ASSETS).strip("/\\")
    path = os.path.join(pack, assets, "layouts", "zones.json")
    try:
        data = json.loads(read(path))
    except OSError as exc:
        raise PackError("无法读取 zones.json：%s" % exc) from exc
    except ValueError as exc:
        raise PackError("zones.json 不是合法 JSON：%s" % exc) from exc
    names = ((data.get("naming") or {}).get("区位")) if isinstance(data, dict) else None
    if isinstance(names, list) and names and all(isinstance(n, str) for n in names):
        return names
    raise PackError("zones.json 缺 naming.区位 非空字符串数组")


def marker_ranges(html):
    """标记块在 HTML 中的绝对区间列表。"""
    ranges = []
    start = 0
    while True:
        open_at = html.find(MARK_OPEN, start)
        if open_at < 0:
            break
        close_at = html.find(MARK_CLOSE, open_at + len(MARK_OPEN))
        if close_at < 0:
            ranges.append((open_at, len(html)))
            break
        ranges.append((open_at, close_at + len(MARK_CLOSE)))
        start = close_at + len(MARK_CLOSE)
    return ranges


def in_ranges(pos, ranges):
    return any(a <= pos < b for a, b in ranges)


def css_chunks(html):
    """(绝对起点, CSS 文本)。"""
    chunks = []
    for m in STYLE_BLOCK_RE.finditer(html):
        chunks.append((m.start(1), m.group(1)))
    for m in STYLE_ATTR_RE.finditer(html):
        group = 1 if m.group(1) is not None else 2
        chunks.append((m.start(group), m.group(group)))
    return chunks


def line_of(text, pos):
    return text.count("\n", 0, pos) + 1


def describe(path, root):
    try:
        return os.path.relpath(path, root).replace("\\", "/")
    except ValueError:
        return path


def check_html(html_path, pack):
    html = read(html_path)
    problems = []
    stats = {}

    items, missing = missing_files(pack)
    for rel in missing:
        problems.append(("E1", "包文件缺失：%s" % rel))

    css = collect_css(pack)
    defined_vars = set()
    defined_classes = set()
    for _path, text in css:
        defined_vars.update(VAR_DEF_RE.findall(text))
        defined_classes.update(CLASS_DEF_RE.findall(text))

    ranges = marker_ranges(html)
    if not ranges:
        problems.append(
            ("E3", "未找到 %s 标记块：令牌必须整段内联并用该注释包起来，否则无法判断字面量位置" % MARK_OPEN)
        )
    elif MARK_OPEN in html and html.count(MARK_OPEN) != html.count(MARK_CLOSE):
        problems.append(("E3", "标记块未闭合：%s 与 %s 数量不一致" % (MARK_OPEN, MARK_CLOSE)))

    chunks = css_chunks(html)

    used_vars = set()
    for base, text in chunks:
        for m in VAR_USE_RE.finditer(text):
            rel_pos = m.start(1)
            if not in_ranges(base + rel_pos, ranges):
                used_vars.add(m.group(1))
    if defined_vars:
        unknown = sorted(used_vars - defined_vars)
        for name in unknown:
            problems.append(("E2", "未定义变量 %s：包内 CSS 没有这个令牌" % name))
    stats["used_vars"] = len(used_vars)

    checks = [(COLOR_RE, "E4a", "颜色字面量"), (FONT_SIZE_RE, "E4b", "px 字号"), (RADIUS_RE, "E4c", "px 圆角")]
    literal_count = 0
    for base, text in chunks:
        for pattern, code, label in checks:
            for m in pattern.finditer(text):
                pos = base + m.start()
                if in_ranges(pos, ranges):
                    continue
                literal_count += 1
                if literal_count <= 20:
                    problems.append(
                        ("%s" % code, "标记块外出现%s（第 %d 行）：%s" % (label, line_of(html, pos), m.group(0).strip()))
                    )
    if literal_count > 20:
        problems.append(("E4", "标记块外字面量共 %d 处，只列出前 20 处" % literal_count))
    stats["literals"] = literal_count

    for marker in TEMPLATE_MARKERS:
        hits = [m.start() for m in re.finditer(re.escape(marker), html)]
        if hits:
            problems.append(
                ("E5", "模板标记残留 %s（%d 处，首个在第 %d 行）：交付前必须替换成真实内容" % (marker, len(hits), line_of(html, hits[0])))
            )

    placeholder_hits = [m.start() for m in PLACEHOLDER_RE.finditer(html)]
    if placeholder_hits:
        problems.append(
            ("E5", "模板占位残留 {{var}}（%d 处，首个在第 %d 行）：交付前必须替换成真实内容" % (len(placeholder_hits), line_of(html, placeholder_hits[0])))
        )

    for pattern, code, label in [(EXTERNAL_RE, "E6a", "外链 href/src"), (IMPORT_RE, "E6b", "外链 @import")]:
        hits = list(pattern.finditer(html))
        for m in hits[:5]:
            problems.append(("%s" % code, "发现%s（第 %d 行）：单文件原型必须离线可开" % (label, line_of(html, m.start()))))
        if len(hits) > 5:
            problems.append(("%s" % code, "%s 共 %d 处，只列出前 5 处" % (label, len(hits))))

    allowed_zones = set(zone_names(pack))
    for m in ZONE_RE.finditer(html):
        value = m.group(1).strip()
        if value and value not in allowed_zones:
            problems.append(
                ("E7", "data-zone=\"%s\" 不在区位白名单（%s）" % (value, " / ".join(sorted(allowed_zones))))
            )

    used_classes = sorted(c for c in defined_classes if len(c) > 2 and re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(c), html))
    stats["used_pack_classes"] = len(used_classes)

    return problems, stats, css, defined_vars


def cmd_locate(args):
    pack, source = locate_pack(args.pack)
    if not pack:
        if args.json:
            print(json.dumps({"found": False, "ok": False, "source": source}, ensure_ascii=False, indent=2))
            print("未找到设计规范资源包（s4-prototype-design / jura-app-ui-ux）。解析来源：%s" % source, file=sys.stderr)
        else:
            print("未找到设计规范资源包（s4-prototype-design / jura-app-ui-ux）。")
            print("解析来源：%s" % source)
        return 1
    try:
        info = manifest_info(pack)
        items, missing = missing_files(pack)
        index_rel, index_count, index_problems = verify_file_index(pack, require_index=bool(args.pack))
    except PackError as exc:
        if args.json:
            print(json.dumps({"found": True, "ok": False, "pack": pack, "source": source, "error": str(exc)}, ensure_ascii=False, indent=2))
            print(str(exc), file=sys.stderr)
        else:
            print("资源包无效：%s" % exc)
        return 1
    version = info.get("version") or "未知"
    name = info.get("name") or ""
    if args.json:
        print(
            json.dumps(
                {
                    "found": True,
                    "source": source,
                    "pack": pack,
                    "name": name,
                    "version": version,
                    "builtAt": info.get("builtAt"),
                    "fileIndexSha256": info.get("fileIndexSha256"),
                    "required": [rel for rel, required in items if required],
                    "missing": missing,
                    "fileIndex": index_rel,
                    "fileIndexFiles": index_count,
                    "fileIndexProblems": index_problems,
                    "hashMode": "lf-normalized",
                    "ok": not missing and not index_problems,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print("包根：%s" % pack)
        print("来源：%s" % source)
        print("版本：%s（%s）" % (version, name or "未声明 name"))
        if info.get("builtAt") or info.get("fileIndexSha256"):
            print("固定标识：builtAt=%s，fileIndexSha256=%s" % (
                info.get("builtAt") or "未声明", info.get("fileIndexSha256") or "未声明"))
        print("必读文件：%d 个%s" % (len(items), "，缺 %d 个" % len(missing) if missing else "，齐全"))
        if index_rel:
            print("文件索引：%s，%d 个文件%s（哈希按 LF 规范化核对）" % (
                index_rel, index_count, "，问题 %d 个" % len(index_problems) if index_problems else "，哈希一致"))
            for problem in index_problems:
                print("  ✗ %s" % problem)
        for rel, required in items:
            if rel.endswith("）"):
                print("  ✗ %s" % rel)
            else:
                print("  %s %s" % ("✓" if os.path.exists(os.path.join(pack, *rel.split("/"))) else "✗", rel))
    return 0 if not missing and not index_problems else 1


def cmd_check(args):
    pack, source = locate_pack(args.pack)
    if not pack:
        message = "未找到设计规范资源包，无法校验。解析来源：%s。用 --pack 指定包目录，或先按 references/design-resources.md 定位。" % source
        if args.json:
            print(json.dumps({"ok": False, "pack": None, "source": source, "error": message, "problems": []}, ensure_ascii=False, indent=2))
            print(message, file=sys.stderr)
        else:
            print(message)
        return 1
    html_path = os.path.abspath(args.html)
    if not os.path.isfile(html_path):
        message = "原型文件不存在：%s" % html_path
        if args.json:
            print(json.dumps({"ok": False, "html": html_path, "pack": pack, "error": message, "problems": []}, ensure_ascii=False, indent=2))
            print(message, file=sys.stderr)
        else:
            print(message)
        return 1

    try:
        problems, stats, _css, _vars = check_html(html_path, pack)
        info = manifest_info(pack)
        _rel, _count, index_problems = verify_file_index(pack, require_index=bool(args.pack))
        problems = problems + [("E0", message) for message in index_problems]
    except PackError as exc:
        problems, stats, info = [("E0", str(exc))], {}, {}

    if args.json:
        print(
            json.dumps(
                {
                    "ok": not problems,
                    "html": html_path,
                    "pack": pack,
                    "packVersion": info.get("version"),
                    "hashMode": "lf-normalized",
                    "stats": stats,
                    "problems": [{"code": code, "message": msg} for code, msg in problems],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print("设计规范资源包：%s（v%s）" % (pack, info.get("version") or "未知"))
        print("原型：%s" % html_path)
        print("变量：引用 %d 个；包内组件 class：命中 %d 个；标记块外字面量：%d 处" % (
            stats.get("used_vars", 0), stats.get("used_pack_classes", 0), stats.get("literals", 0)))
        if problems:
            print("\n问题 %d 条：" % len(problems))
            grouped = {}
            for code, msg in problems:
                grouped.setdefault(code, []).append(msg)
            for code in sorted(grouped):
                for msg in grouped[code]:
                    print("  [%s] %s" % (code, msg))
            print("\n结论：不通过。修完重跑本命令；规则见 references/design-resources.md。")
        else:
            print("\n结论：通过。")
    return 0 if not problems else 1


def main(argv=None):
    global JSON_MODE
    argv = list(sys.argv[1:] if argv is None else argv)
    JSON_MODE = "--json" in argv
    parser = JsonArgumentParser(description="设计规范资源包定位与原型合规检查")
    sub = parser.add_subparsers(dest="command", parser_class=JsonArgumentParser)

    p_locate = sub.add_parser("locate", help="定位资源包并列出必读文件")
    p_locate.add_argument("--pack", help="资源包目录")
    p_locate.add_argument("--json", action="store_true", help="输出 JSON")
    p_locate.set_defaults(func=cmd_locate)

    p_check = sub.add_parser("check", help="检查原型 HTML 是否符合资源包")
    p_check.add_argument("--html", required=True, help="要检查的原型 HTML")
    p_check.add_argument("--pack", help="资源包目录")
    p_check.add_argument("--json", action="store_true", help="输出 JSON")
    p_check.set_defaults(func=cmd_check)

    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        if JSON_MODE:
            print(json.dumps({"ok": False, "error": "缺少子命令（locate 或 check）"},
                             ensure_ascii=False, indent=2))
            print("缺少子命令（locate 或 check）", file=sys.stderr)
            return 2
        parser.print_help()
        return 2
    try:
        return args.func(args)
    except Exception as exc:
        message = "执行失败：%s" % exc
        if getattr(args, "json", False):
            print(json.dumps({"ok": False, "error": message}, ensure_ascii=False, indent=2))
        print(message, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
