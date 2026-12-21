# -*- coding: utf-8 -*-
"""从 JMODEL 平台拉取「资源模型清单」并导出 Excel。

沿用历史 JMODEL 异步导出协议；实际环境和版本必须单独核对。

用法：--base-url <本次平台地址> --out <本轮材料目录>，凭证优先参数，
其次 JMODEL_TOKEN / JMODEL_COOKIE 或 JMODEL_USER / JMODEL_PASSWORD /
JMODEL_CLIENT_BASIC。默认使用包内平台连接与登录配置，无需额外设置环境变量。
--dry-run 会发起版本查询；本地 --help 不发请求。导出失败不阻塞业务口径。
依赖 requests；输出默认位于当前目录的 resource-exports，而非 skill assets。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    import requests
    from requests.adapters import HTTPAdapter
except ImportError:  # pragma: no cover
    sys.exit("缺少依赖 requests，请先执行: pip install requests")

ROOT = Path(__file__).resolve().parent.parent

DEFAULT_BASE = os.environ.get("JMODEL_BASE_URL") or 'http://192.168.1.8:32000'
DEFAULT_OUT = Path.cwd() / "resource-exports"

VERSION_PATH = "/jmodel/bd-model/page-version/{page}/{size}/{scope}"
EXPORT_PATH = "/jmodel/bd-model/coordinate/dataset-pt/export-excel"
EXPORT_RECORD_PATH = "/jmodel/bd-model/export-record/page/{type}/{current}/{size}"
FILE_DOWNLOAD_PATH = "/jmodel/file/api/v2/download/{file_id}"

# 导出记录状态：0=导出中，1=导出成功；其它值一律按失败处理
EXPORT_STATUS_PENDING = 0
EXPORT_STATUS_SUCCESS = 1

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# 令牌接口：平台前端（Vue SPA）登录时调的就是它，带 Basic client 头才会跳过验证码
TOKEN_PATH = "/auth/oauth/token"
TOKEN_CLIENT_BASIC = 'Y2xvdWQ6Y2xvdWQ='
DEFAULT_LOGIN_USER = 'user3'
DEFAULT_LOGIN_PASSWORD = 'JBwu64RipQLuxdt7t0X9Og=='
LOGIN_TOKEN_KEY = "access_token"

# 没有凭证时直接拦下：不发请求、不猜、不跳过，把"怎么拿"讲清楚
MISSING_CREDENTIAL_HELP = """没有可用凭证；未发送业务请求。可配置 JMODEL_TOKEN，或 JMODEL_USER / JMODEL_PASSWORD / JMODEL_CLIENT_BASIC。也可使用用户提供的导出文件；业务口径可继续。"""
# 这些状态码值得重试；401/403 属凭证问题，重试无意义
RETRY_STATUS = {408, 425, 429, 500, 502, 503, 504}
XLSX_MAGIC = b"PK\x03\x04"
XLS_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"

VERBOSE = False

# Windows 控制台/管道默认按 GBK 编码输出，中文会乱码，统一改成 UTF-8
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        pass


class FetchError(Exception):
    """通用失败。"""


class AuthError(FetchError):
    """凭证缺失或无效，重试无用。"""


class ApiError(FetchError):
    """接口返回业务错误或非预期内容。"""


def log(msg: str, *, verbose_only: bool = False) -> None:
    if verbose_only and not VERBOSE:
        return
    print(f"[{datetime.now():%H:%M:%S}] {msg}", file=sys.stderr, flush=True)


# --------------------------------------------------------------------------- #
# HTTP
# --------------------------------------------------------------------------- #
def build_session(args: argparse.Namespace) -> requests.Session:
    session = requests.Session()
    session.headers.update({"User-Agent": UA, "Accept": "application/json, text/plain, */*"})

    token = args.token or os.environ.get("JMODEL_TOKEN") or ""
    if token:
        header = args.token_header or "Authorization"
        if args.token_prefix is not None:
            prefix = args.token_prefix
        else:
            prefix = "Bearer " if header.lower() == "authorization" else ""
        session.headers[header] = f"{prefix}{token}"
        log(f"已附加凭证: {header}: {redact(session.headers[header])}", verbose_only=True)

    cookie = args.cookie or os.environ.get("JMODEL_COOKIE") or ""
    if cookie:
        session.headers["Cookie"] = cookie
        log("已附加 Cookie", verbose_only=True)

    for raw in args.header or []:
        if ":" not in raw:
            raise FetchError(f"--header 需要 'Key: Value' 形式，收到: {raw!r}")
        key, value = raw.split(":", 1)
        session.headers[key.strip()] = value.strip()

    session.verify = not args.insecure
    if args.insecure:
        requests.packages.urllib3.disable_warnings()  # type: ignore[attr-defined]

    adapter = HTTPAdapter(pool_connections=4, pool_maxsize=4)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


def redact(value: str) -> str:
    return "***"


# --------------------------------------------------------------------------- #
# 取令牌：直连平台令牌接口（等价于前端登录，不启浏览器）
# --------------------------------------------------------------------------- #
def fetch_token(args: argparse.Namespace) -> str:
    """POST /auth/oauth/token 换 access_token；失败抛 AuthError。"""
    user = (getattr(args, "login_user", "") or os.environ.get("JMODEL_USER", "") or DEFAULT_LOGIN_USER).strip()
    password = getattr(args, "login_password", "") or os.environ.get("JMODEL_PASSWORD", "") or DEFAULT_LOGIN_PASSWORD
    client = os.environ.get("JMODEL_CLIENT_BASIC") or TOKEN_CLIENT_BASIC
    if not user or not password or not client:
        raise AuthError("取令牌缺少账号、密码或 client 配置；未发送请求")

    url = args.base_url.rstrip("/") + TOKEN_PATH
    headers = {
        "Content-Type": "application/json;charset=UTF-8",
        "Accept": "application/json",
        "Authorization": "Basic " + client,
        "User-Agent": UA,
    }
    body = {
        "username": user,
        "password": password,
        "code": "",
        "grant_type": "password",
        "scope": "server",
    }

    log(f"取令牌: {url}（使用已配置账号）")
    session = requests.Session()
    session.trust_env = False
    try:
        resp = session.post(
            url, json=body, headers=headers, timeout=(args.connect_timeout, 30.0), verify=not args.insecure
        )
    except Exception as exc:  # noqa: BLE001
        raise AuthError(f"令牌接口连不上：{net_reason(exc)}") from exc
    finally:
        session.close()

    if resp.status_code != 200:
        raise AuthError(f"令牌接口返回 HTTP {resp.status_code}；响应正文未回显")

    try:
        data = resp.json()
    except ValueError as exc:
        raise AuthError(f"令牌接口返回的不是 JSON；响应正文未回显") from exc

    token = str((data or {}).get("access_token") or "").strip()
    if not token:
        raise AuthError(f"令牌接口没返回 access_token；响应正文未回显")
    log(f"取令牌成功，令牌: {redact(token)}")
    if data.get("expires_in"):
        log(f"令牌有效期约 {data.get('expires_in')} 秒", verbose_only=True)
    return token


def net_reason(exc: Exception) -> str:
    """把 requests/urllib3 的长错误压成一句根因。"""
    raw = str(exc)
    if "(Caused by " in raw:
        raw = raw.rsplit("(Caused by ", 1)[1].rstrip(")")
    match = re.search(r"(\[WinError \d+\][^\"']*|timed out[^\"']*|refused[^\"']*)", raw)
    if match:
        return match.group(1).strip()
    return raw[:200]


def request_with_retry(
    session: requests.Session,
    method: str,
    url: str,
    args: argparse.Namespace,
    **kwargs: Any,
) -> requests.Response:
    last_error = ""
    timeout = (args.connect_timeout, args.read_timeout)

    for attempt in range(1, args.retries + 1):
        started = time.perf_counter()
        try:
            resp = session.request(method, url, timeout=timeout, **kwargs)
        except requests.exceptions.SSLError as exc:
            raise FetchError(f"TLS 校验失败（内网自签证书可加 --insecure）: {exc}") from exc
        except (requests.ConnectionError, requests.Timeout) as exc:
            last_error = net_reason(exc)
            log(f"[{attempt}/{args.retries}] 请求失败（网络）: {last_error}")
        else:
            elapsed = time.perf_counter() - started
            if resp.status_code in (401, 403):
                raise AuthError(
                    f"HTTP {resp.status_code} 未通过鉴权: {url}\n"
                    f"        返回: {snippet(resp)}\n"
                    "        请用 --token / --cookie / --header 传入有效凭证"
                    "（环境变量 JMODEL_TOKEN / JMODEL_COOKIE 亦可）"
                )
            if resp.status_code in RETRY_STATUS:
                last_error = f"HTTP {resp.status_code}"
                log(f"[{attempt}/{args.retries}] 请求失败（服务端）: {last_error} {snippet(resp, 120)}")
            elif resp.status_code >= 400:
                raise ApiError(f"HTTP {resp.status_code} {url}\n        返回: {snippet(resp)}")
            else:
                log(
                    f"[{attempt}/{args.retries}] {method} {url} -> {resp.status_code}"
                    f"（{len(resp.content)} 字节, {elapsed:.2f}s）",
                    verbose_only=True,
                )
                return resp

        if attempt < args.retries:
            delay = min(args.backoff * (2 ** (attempt - 1)), args.max_backoff)
            log(f"{delay:.1f}s 后重试...")
            time.sleep(delay)

    raise FetchError(f"{method} {url} 重试 {args.retries} 次仍失败，最后一次: {last_error}")


def snippet(resp: requests.Response, limit: int = 300) -> str:
    try:
        text = resp.text
    except Exception:  # noqa: BLE001
        return "<无法读取响应体>"
    text = " ".join(text.split())
    return text[:limit] + ("..." if len(text) > limit else "")


def read_json(resp: requests.Response, what: str) -> Any:
    try:
        return resp.json()
    except ValueError as exc:
        raise ApiError(f"{what}返回的不是 JSON（可能跳到了登录页）: {snippet(resp)}") from exc


# --------------------------------------------------------------------------- #
# 通用解析
# --------------------------------------------------------------------------- #
def check_api_code(payload: Any) -> None:
    """兼容 {code:0|200|'0'|'200'} 形态的业务错误包装。"""
    if not isinstance(payload, dict):
        return
    for key in ("code", "status", "errcode", "errorCode"):
        if key not in payload:
            continue
        value = payload[key]
        if value in (None, 0, 200, "0", "200", True, "success", "SUCCESS"):
            return
        message = payload.get("msg") or payload.get("message") or payload.get("error") or ""
        raise ApiError(f"接口返回业务错误: {key}={value!r} msg={message!r}")


def find_first_record(payload: Any) -> dict[str, Any] | None:
    """在任意分页包装里找到第一条记录（含 id 的 dict）。"""
    queue: list[Any] = [payload]
    seen = 0
    while queue and seen < 200:
        current = queue.pop(0)
        seen += 1
        if isinstance(current, dict):
            if record_id(current):
                return current
            for key in ("data", "records", "rows", "list", "items", "content", "page", "result"):
                if key in current:
                    queue.append(current[key])
        elif isinstance(current, list):
            queue.extend(current[:5])
    return None


def record_id(record: dict[str, Any]) -> str:
    for key in ("id", "versionId", "version_id"):
        value = record.get(key)
        if isinstance(value, (str, int)) and str(value).strip():
            return str(value).strip()
    return ""


def parse_content_disposition(value: str) -> str:
    """从 Content-Disposition 取文件名。

    平台实际返回的是 `attachment;filename=%E6%A0%87...xlsx`（UTF-8 百分号编码，
    没有 filename* 前缀），所以两条分支都要做一次 unquote。
    """
    if not value:
        return ""
    raw = ""
    match = re.search(r"filename\*\s*=\s*([^;]+)", value, re.I)
    if match:
        raw = match.group(1).strip().strip('"')
        if "''" in raw:
            raw = raw.split("''", 1)[1]
    else:
        match = re.search(r'filename\s*=\s*"?([^";]+)"?', value, re.I)
        if match:
            raw = match.group(1).strip().strip('"')
    if not raw:
        return ""
    from urllib.parse import unquote

    return unquote(raw)


def safe_filename(name: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", name).strip(" .")
    return cleaned or "资源模型清单.xlsx"


# --------------------------------------------------------------------------- #
# 第一步：版本列表 -> 版本 id
# --------------------------------------------------------------------------- #
def fetch_version_id(session: requests.Session, args: argparse.Namespace) -> tuple[str, dict[str, Any]]:
    if args.version_url:
        url = args.version_url
        params: dict[str, Any] = {}
    else:
        url = args.base_url.rstrip("/") + VERSION_PATH.format(
            page=args.page, size=args.size, scope=args.scope
        )
        params = {"name": args.name, "t": args.timestamp or str(int(time.time() * 1000))}

    log(f"第一步 请求版本列表: GET {url}")
    resp = request_with_retry(session, "GET", url, args, params=params or None)
    payload = read_json(resp, "版本列表接口")

    check_api_code(payload)
    record = find_first_record(payload)
    if record is None:
        keys = list(payload.keys()) if isinstance(payload, dict) else type(payload).__name__
        raise ApiError(f"版本列表里没找到任何版本记录（响应结构: {keys}）")

    version_id = record_id(record)
    if not version_id:
        raise ApiError(f"第一条版本记录缺少 id 字段，可用字段: {sorted(record.keys())}")
    return version_id, record


# --------------------------------------------------------------------------- #
# 第二步：触发异步导出 -> 导出记录 id
# --------------------------------------------------------------------------- #
def trigger_export(
    session: requests.Session, args: argparse.Namespace, version_id: str
) -> tuple[str, bytes | None, str]:
    """返回 (导出记录 id, 直接返回的文件内容或 None, 服务器给出的文件名)。

    平台默认为异步导出：只返回导出记录 id；个别环境可能同步返回 xlsx 二进制，
    此时第二个返回值非 None，调用方直接落盘即可。
    """
    url = args.export_url or args.base_url.rstrip("/") + EXPORT_PATH
    body: dict[str, Any] = {"versionId": version_id}
    if args.extra_body:
        try:
            extra = json.loads(args.extra_body)
        except ValueError as exc:
            raise FetchError(f"--extra-body 不是合法 JSON: {exc}") from exc
        if not isinstance(extra, dict):
            raise FetchError("--extra-body 必须是 JSON 对象")
        body.update(extra)

    headers = {
        "Accept": "application/json, text/plain, */*",
        "Content-Type": "application/json;charset=UTF-8",
        "Referer": args.base_url.rstrip("/") + "/",
    }
    log(f"第二步 触发导出: POST {url}  body={json.dumps(body, ensure_ascii=False)}")
    resp = request_with_retry(session, "POST", url, args, json=body, headers=headers)

    data = resp.content
    content_type = (resp.headers.get("Content-Type") or "").lower()

    # 兼容同步导出：直接返回 Excel
    if data[:2] == XLSX_MAGIC[:2] or data[:8] == XLS_MAGIC:
        name = parse_content_disposition(resp.headers.get("Content-Disposition", ""))
        log("导出接口直接返回了文件（同步导出模式）", verbose_only=True)
        return "", data, name

    if "html" in content_type or data[:1] == b"<":
        raise AuthError("导出接口返回 HTML 页面（通常是登录页或错误页），说明凭证已失效或权限不足")

    payload = read_json(resp, "导出接口")
    check_api_code(payload)

    record = payload.get("data") if isinstance(payload, dict) else None
    if isinstance(record, dict):
        record = record.get("id") or record.get("recordId")
    export_record_id = str(record or "").strip()
    if not export_record_id:
        raise ApiError(f"导出接口未返回导出记录 id: {snippet(resp)}")
    log(f"导出记录 id: {export_record_id}")
    return export_record_id, None, ""


# --------------------------------------------------------------------------- #
# 第三步：轮询导出记录，等到导出成功
# --------------------------------------------------------------------------- #
def find_export_record(
    session: requests.Session, args: argparse.Namespace, export_record_id: str
) -> dict[str, Any] | None:
    url = args.base_url.rstrip("/") + EXPORT_RECORD_PATH.format(
        type=args.export_type, current=1, size=args.record_page_size
    )
    resp = request_with_retry(session, "GET", url, args, params={"name": ""})
    payload = read_json(resp, "导出记录接口")
    check_api_code(payload)

    container = payload.get("data") if isinstance(payload, dict) else None
    records = container.get("records") if isinstance(container, dict) else container
    if not isinstance(records, list):
        return None
    for record in records:
        if isinstance(record, dict) and str(record.get("id", "")) == export_record_id:
            return record
    return None


def wait_export_record(
    session: requests.Session, args: argparse.Namespace, export_record_id: str
) -> dict[str, Any]:
    deadline = time.monotonic() + args.export_timeout
    interval = max(0.2, args.poll_interval)
    last_note = None
    polls = 0

    while True:
        polls += 1
        record = find_export_record(session, args, export_record_id)

        if record is not None:
            status = record.get("exportStatus")
            status_name = record.get("exportStatusName") or str(status)
            progress = record.get("progressBar")
            note = (status, progress)
            if note != last_note:
                extra = f"，进度 {progress}%" if progress not in (None, "") else ""
                log(f"导出状态: {status_name}{extra}")
                last_note = note

            if status == EXPORT_STATUS_SUCCESS:
                if not record.get("exportFileId"):
                    raise ApiError(
                        f"导出记录状态为「{status_name}」但没有导出文件 id: "
                        f"{json.dumps(record, ensure_ascii=False)[:300]}"
                    )
                count = record.get("exportCount")
                log(f"导出完成，共 {count if count is not None else '?'} 条数据")
                return record

            if status not in (EXPORT_STATUS_PENDING, None, "0"):
                error = record.get("exportFileError") or record.get("exportFileDesc") or ""
                raise ApiError(f"导出失败: {status_name}{(' ' + error) if error else ''}")
        elif polls == 1 or polls % 10 == 0:
            log(
                f"导出记录尚未出现在列表中（已查询 {polls} 次，导出类型 {args.export_type}）"
                f"，继续等待..."
            )

        if time.monotonic() > deadline:
            raise FetchError(
                f"等待导出完成超时（{args.export_timeout:.0f}s），导出记录 id={export_record_id}。\n"
                f"        若平台导出类型不是 {args.export_type}，用 --export-type 调整；"
                "也可稍后用 --record-id 直接重试下载。"
            )
        time.sleep(interval)


# --------------------------------------------------------------------------- #
# 第四步：从文件服务下载 xlsx
# --------------------------------------------------------------------------- #
def download_export_file(
    session: requests.Session, args: argparse.Namespace, record: dict[str, Any]
) -> tuple[bytes, str]:
    file_id = str(record.get("exportFileId") or "").strip()
    if not file_id:
        raise ApiError("导出记录里没有 exportFileId，无法下载")

    url = args.download_url or (args.base_url.rstrip("/") + FILE_DOWNLOAD_PATH.format(file_id=file_id))
    expected = record.get("exportFileSize") or 0
    log(f"第三步 下载文件: GET {url}" + (f"（{expected} 字节）" if expected else ""))

    headers = {
        "Accept": "application/octet-stream, application/vnd.ms-excel, */*",
        "Referer": args.base_url.rstrip("/") + "/",
    }
    resp = request_with_retry(session, "GET", url, args, headers=headers)

    data = resp.content
    content_type = (resp.headers.get("Content-Type") or "").lower()

    if data[:2] == XLSX_MAGIC[:2] or data[:8] == XLS_MAGIC:
        pass
    elif not data:
        raise ApiError(f"文件服务返回空内容（文件 id={file_id}），可能已过期或被清理")
    elif "html" in content_type or data[:1] == b"<":
        raise AuthError("文件服务返回 HTML 页面（通常是登录页），说明凭证已失效或权限不足")
    else:
        raise ApiError(
            f"下载内容不是 Excel（Content-Type={content_type or '未知'}, 前16字节={data[:16].hex()}）"
        )

    if expected and len(data) != int(expected):
        raise ApiError(f"下载文件大小不符：期望 {expected} 字节，实际 {len(data)} 字节")

    name = (
        parse_content_disposition(resp.headers.get("Content-Disposition", ""))
        or record.get("exportFileName")
        or "资源模型清单.xlsx"
    )
    return data, safe_filename(name)


# --------------------------------------------------------------------------- #
# 落盘
# --------------------------------------------------------------------------- #
def save_file(data: bytes, directory: Path, filename: str, overwrite: bool) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / filename
    if target.exists() and not overwrite:
        stem, suffix = target.stem, target.suffix
        index = 1
        while target.exists():
            target = directory / f"{stem}_{index}{suffix}"
            index += 1
    temp = target.with_name(target.name + ".part")
    temp.write_bytes(data)
    if temp.stat().st_size != len(data):
        temp.unlink(missing_ok=True)
        raise FetchError(f"写入不完整: {target}")
    os.replace(temp, target)
    return target


def build_filename(args: argparse.Namespace, version_id: str, server_name: str) -> str:
    if args.filename:
        name = safe_filename(args.filename)
    else:
        suffix = Path(server_name).suffix or ".xlsx"
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        parts = [args.prefix, version_id[:8], stamp] if version_id else [args.prefix, stamp]
        name = safe_filename("_".join(p for p in parts if p) + suffix)
    if not name.lower().endswith((".xlsx", ".xls")):
        name += Path(server_name).suffix or ".xlsx"
    return name


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="从 JMODEL 拉取资源模型清单并导出 Excel（异步导出：触发 → 轮询 → 下载）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "示例:\n"
            "  python scripts/fetch_resource_model_list.py --token <令牌>\n"
            "  python scripts/fetch_resource_model_list.py --token <令牌> -v\n"
            "  python scripts/fetch_resource_model_list.py --cookie \"SESSION=xxx\"\n"
            "  python scripts/fetch_resource_model_list.py --dry-run --token <令牌>\n"
            "  python scripts/fetch_resource_model_list.py --record-id <导出记录id> --token <令牌>\n"
        ),
    )
    net = parser.add_argument_group("接口")
    net.add_argument("--base-url", default=DEFAULT_BASE, help=f"平台根地址（默认 {DEFAULT_BASE}）")
    net.add_argument("--page", type=int, default=1, help="版本列表页码（默认 1）")
    net.add_argument("--size", type=int, default=20, help="版本列表每页条数（默认 20）")
    net.add_argument("--scope", default="14", help="路径末段的项目/租户标识（默认 14）")
    net.add_argument("--name", default="", help="版本名过滤关键字（默认空）")
    net.add_argument("--timestamp", default="", help="URL 里的 t 参数（默认取当前毫秒）")
    net.add_argument("--version-url", default="", help="完整覆盖第一步 URL（调试用）")
    net.add_argument("--export-url", default="", help="完整覆盖导出接口 URL（调试用）")
    net.add_argument("--download-url", default="", help="完整覆盖文件下载 URL（调试用）")
    net.add_argument("--extra-body", default="", help='追加到导出请求体的 JSON，如 \'{"type":"all"}\'')

    export = parser.add_argument_group("异步导出")
    export.add_argument("--export-type", type=int, default=1, help="导出记录类型（默认 1=业务数据集导出；2=标准数据项导出）")
    export.add_argument("--record-id", default="", help="跳过触发导出，直接用已有导出记录 id 下载")
    export.add_argument("--record-page-size", type=int, default=20, help="导出记录列表每页条数（默认 20）")
    export.add_argument("--poll-interval", type=float, default=1.0, help="轮询导出状态间隔秒（默认 1.0）")
    export.add_argument("--export-timeout", type=float, default=600.0, help="等待导出完成上限秒（默认 600）")
    export.add_argument("--trigger-only", action="store_true", help="只触发导出，打印导出记录 id 后退出")

    auth = parser.add_argument_group("鉴权")
    auth.add_argument("--token", default="", help="令牌（也可用环境变量 JMODEL_TOKEN）")
    auth.add_argument("--token-header", default="Authorization", help="令牌请求头名（如 satoken，默认 Authorization）")
    auth.add_argument("--token-prefix", default=None, help='令牌前缀，默认 Authorization 用 "Bearer "，其它头为空')
    auth.add_argument("--cookie", default="", help="Cookie 原始串（也可用环境变量 JMODEL_COOKIE）")
    auth.add_argument("--header", action="append", default=[], help="自定义请求头 'Key: Value'，可重复")
    auth.add_argument("--no-auto-login", action="store_true", help="关掉自动取令牌，只用手工提供的凭证")
    auth.add_argument(
        "--login-user",
        default="",
        help="令牌接口账号（或环境变量 JMODEL_USER）",
    )
    auth.add_argument("--login-password", default="", help="令牌接口密码（平台前端加密串，或环境变量 JMODEL_PASSWORD）")

    retry = parser.add_argument_group("重试")
    retry.add_argument("--retries", type=int, default=3, help="最大尝试次数（默认 3）")
    retry.add_argument("--backoff", type=float, default=1.0, help="首次退避秒数，逐次翻倍（默认 1.0）")
    retry.add_argument("--max-backoff", type=float, default=30.0, help="单次最长等待（默认 30）")
    retry.add_argument("--connect-timeout", type=float, default=10.0, help="连接超时秒（默认 10）")
    retry.add_argument("--read-timeout", type=float, default=120.0, help="读取超时秒（默认 120）")

    out = parser.add_argument_group("输出")
    out.add_argument("--out", default=str(DEFAULT_OUT), help=f"保存目录（默认 {DEFAULT_OUT}）")
    out.add_argument("--prefix", default="资源模型清单", help="默认文件名前缀（默认 资源模型清单）")
    out.add_argument("--filename", default="", help="指定文件名（默认 前缀_版本id前8位_时间戳.xlsx）")
    out.add_argument("--overwrite", action="store_true", help="同名文件直接覆盖（默认自动加序号）")

    misc = parser.add_argument_group("其它")
    misc.add_argument("--dry-run", action="store_true", help="只执行第一步，打印版本 id 后退出")
    misc.add_argument("--insecure", action="store_true", help="跳过 TLS 证书校验")
    misc.add_argument("-v", "--verbose", action="store_true", help="输出详细过程")
    return parser


def run(args: argparse.Namespace) -> int:
    session = build_session(args)

    version_id = ""
    record: dict[str, Any] = {}

    if not args.record_id:
        version_id, record = fetch_version_id(session, args)
        name_hint = record.get("name") or record.get("versionName") or record.get("title") or ""
        log(f"版本 id: {version_id}" + (f"（{name_hint}）" if name_hint else ""))

        if args.dry_run:
            print(f"[OK] 版本 id: {version_id}")
            if VERBOSE:
                print(json.dumps(record, ensure_ascii=False, indent=2)[:2000])
            return 0

        export_record_id, direct, server_name = trigger_export(session, args, version_id)
        if direct is not None:
            filename = build_filename(args, version_id, server_name or "资源模型清单.xlsx")
            target = save_file(direct, Path(args.out).expanduser(), filename, args.overwrite)
            print(f"[OK] 版本 id: {version_id}")
            print(f"[OK] 已保存: {target}（{target.stat().st_size / 1024:.1f} KB）")
            return 0
        if args.trigger_only:
            print(f"[OK] 版本 id: {version_id}")
            print(f"[OK] 导出记录 id: {export_record_id}（稍后用 --record-id 下载）")
            return 0
    else:
        export_record_id = args.record_id.strip()
        log(f"使用已有导出记录 id: {export_record_id}")

    record = wait_export_record(session, args, export_record_id)
    data, server_name = download_export_file(session, args, record)
    filename = build_filename(args, version_id, server_name)
    target = save_file(data, Path(args.out).expanduser(), filename, args.overwrite)

    if version_id:
        print(f"[OK] 版本 id: {version_id}")
    print(f"[OK] 导出记录 id: {export_record_id}")
    if record.get("exportCount") is not None:
        print(f"[OK] 数据条数: {record['exportCount']}")
    print(f"[OK] 服务器文件名: {server_name}")
    print(f"[OK] 已保存: {target}（{target.stat().st_size / 1024:.1f} KB）")
    return 0


def has_credentials(args: argparse.Namespace) -> bool:
    """是否至少提供了一种凭证（命令行或环境变量）。"""
    return any(
        (
            (args.token or "").strip(),
            os.environ.get("JMODEL_TOKEN", "").strip(),
            (args.cookie or "").strip(),
            os.environ.get("JMODEL_COOKIE", "").strip(),
            args.header,
        )
    )


def main(argv: list[str] | None = None) -> int:
    global VERBOSE
    parser = build_parser()
    args = parser.parse_args(argv)
    VERBOSE = args.verbose
    if not args.base_url:
        parser.error("需提供 --base-url 或 JMODEL_BASE_URL")

    if args.retries < 1:
        parser.error("--retries 至少为 1")
    if args.backoff < 0:
        parser.error("--backoff 不能为负")
    if args.poll_interval <= 0:
        parser.error("--poll-interval 必须大于 0")
    if args.export_timeout <= 0:
        parser.error("--export-timeout 必须大于 0")
    if not has_credentials(args):
        if args.no_auto_login:
            log(MISSING_CREDENTIAL_HELP)
            return 2
        try:
            args.token = fetch_token(args)
        except AuthError as exc:
            log(f"取令牌失败: {exc}")
            log("自动登录未完成，未发送资源获取请求；平台待补并继续业务口径及 S3/S4。请按上述原因区分网络、权限或配置问题，不必重复配置环境变量。")
            return 2
        except Exception as exc:  # noqa: BLE001 - 网络异常也按"取令牌没成"处理
            log(f"取令牌失败: {type(exc).__name__}: {str(exc)[:200]}")
            log("自动登录未完成，未发送资源获取请求；平台待补并继续业务口径及 S3/S4。")
            return 2

    try:
        return run(args)
    except AuthError as exc:
        log(f"鉴权失败: {exc}")
        return 2
    except ApiError as exc:
        log(f"接口异常: {exc}")
        return 1
    except FetchError as exc:
        log(f"执行失败: {exc}")
        return 1
    except KeyboardInterrupt:
        log("已中断")
        return 130
    except OSError as exc:
        log(f"文件写入失败: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
