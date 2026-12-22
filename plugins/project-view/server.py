"""Antigravity 项目视图插件 - 零依赖纯 Python MCP Server."""

from __future__ import annotations

import argparse
import ctypes
import json
import ntpath
import os
import re
import sqlite3
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE = Path(__file__).resolve().parent
PLUGIN_META = json.loads((BASE / "plugin.json").read_text(encoding="utf-8"))
VERSION = PLUGIN_META.get("version", "1.0.0")
APP_URI = "ui://project-view/app.html"
APP_MIME = "text/html;profile=mcp-app"

GUID_RE = re.compile(r"^[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$")
PBTXT_TITLE_RE = re.compile(r'(?:^|\s)title\s*:\s*"((?:[^"\\]|\\.)*)"')
PBTXT_ESC_RE = re.compile(r'\\([0-7]{1,3}|[abfnrtv\\\'"]|x[0-9a-fA-F]{2})')

VALID_LAYOUTS = {"grid", "list"}
VALID_SORTS = {"manual", "recent", "name"}
VALID_SECTIONS = ("pinned", "projects", "recent")

CONFIG_DIR = Path.home() / ".gemini" / "config"
ANTIGRAVITY_DIR = Path.home() / ".gemini" / "antigravity"
DATA_DIR = Path(os.environ.get("PLUGIN_DATA") or BASE / ".data")


def default_prefs() -> dict[str, Any]:
    return {
        "layout": "grid",
        "showArchived": False,
        "fold": {"pinned": False, "projects": False, "recent": False},
        "sort": {"pinned": "manual", "projects": "recent", "recent": "recent"},
        "pinnedProjects": [],
        "projectOrder": [],
        "pinnedConversations": [],
        "archivedConversations": [],
        "conversationAliases": {},
    }


def _dedup_str_list(values: Any, max_len: int = 2000) -> list[str]:
    if not isinstance(values, list):
        return []
    seen: set[str] = set()
    out: list[str] = []
    for item in values:
        if isinstance(item, str):
            val = item.strip()
            if val and val not in seen:
                seen.add(val)
                out.append(val)
                if len(out) >= max_len:
                    break
    return out


def sanitize_prefs(raw: Any) -> dict[str, Any]:
    base = default_prefs()
    if not isinstance(raw, dict):
        return base

    if raw.get("layout") in VALID_LAYOUTS:
        base["layout"] = raw["layout"]
    if isinstance(raw.get("showArchived"), bool):
        base["showArchived"] = raw["showArchived"]

    fold = raw.get("fold")
    if isinstance(fold, dict):
        for sec in VALID_SECTIONS:
            if isinstance(fold.get(sec), bool):
                base["fold"][sec] = fold[sec]

    sort = raw.get("sort")
    if isinstance(sort, dict):
        for sec in VALID_SECTIONS:
            val = sort.get(sec)
            if val in VALID_SORTS:
                if sec == "recent" and val == "manual":
                    base["sort"][sec] = "recent"
                else:
                    base["sort"][sec] = val

    base["pinnedProjects"] = _dedup_str_list(raw.get("pinnedProjects"))
    base["projectOrder"] = _dedup_str_list(raw.get("projectOrder"))
    base["pinnedConversations"] = _dedup_str_list(raw.get("pinnedConversations"))
    base["archivedConversations"] = _dedup_str_list(raw.get("archivedConversations"))

    aliases = raw.get("conversationAliases")
    if isinstance(aliases, dict):
        clean_aliases: dict[str, str] = {}
        for k, v in aliases.items():
            if isinstance(k, str) and isinstance(v, str):
                ck = k.strip()
                cv = " ".join(v.split())[:160]
                if ck and cv:
                    clean_aliases[ck] = cv
        base["conversationAliases"] = clean_aliases

    return base


def prefs_path(data_dir: Path | None = None) -> Path:
    return (data_dir or DATA_DIR) / "prefs.json"


def load_prefs(data_dir: Path | None = None) -> dict[str, Any]:
    path = prefs_path(data_dir)
    if not path.is_file():
        return default_prefs()
    try:
        return sanitize_prefs(json.loads(path.read_text(encoding="utf-8")))
    except Exception:
        return default_prefs()


def save_prefs(prefs: dict[str, Any], data_dir: Path | None = None) -> dict[str, Any]:
    clean = sanitize_prefs(prefs)
    path = prefs_path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".prefs-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(clean, handle, ensure_ascii=False, indent=2)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
    return clean


def norm_path(path: str) -> str:
    if not path:
        return ""
    cleaned = path.removeprefix("\\\\?\\")
    return ntpath.normcase(ntpath.normpath(cleaned))


def uri_to_local_path(uri: str) -> str:
    if not uri:
        return ""
    parsed = urllib.parse.urlparse(uri)
    if parsed.scheme != "file":
        return uri
    raw = urllib.parse.unquote(parsed.path)
    if re.match(r"^/[a-zA-Z]:", raw):
        raw = raw[1:]
    return os.path.normpath(raw)


def parse_timestamp_ms(value: Any) -> int:
    if isinstance(value, (int, float)):
        return int(value * 1000) if value < 1e12 else int(value)
    if not isinstance(value, str) or not value.strip():
        return 0
    text = value.strip().replace(" ", "T")
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    # Python fromisoformat 只稳定接受最多 6 位微秒，截断多余纳秒位
    text = re.sub(r"\.(\d{6})\d+", r".\1", text)
    try:
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return int(dt.timestamp() * 1000)
    except ValueError:
        return 0


def decode_pbtxt_string(escaped: str) -> str:
    """将 protobuf text format 字符串字面量解码为 UTF-8 文本."""
    simple = {
        "a": b"\a",
        "b": b"\b",
        "f": b"\f",
        "n": b"\n",
        "r": b"\r",
        "t": b"\t",
        "v": b"\v",
        "\\": b"\\",
        "'": b"'",
        '"': b'"',
    }
    buf = bytearray()
    pos = 0
    for match in PBTXT_ESC_RE.finditer(escaped):
        if match.start() > pos:
            buf.extend(escaped[pos : match.start()].encode("utf-8"))
        token = match.group(1)
        if token in simple:
            buf.extend(simple[token])
        elif token.startswith("x"):
            buf.append(int(token[1:], 16))
        else:
            buf.append(int(token, 8) & 0xFF)
        pos = match.end()
    if pos < len(escaped):
        buf.extend(escaped[pos:].encode("utf-8"))
    return buf.decode("utf-8", errors="replace")


def load_annotations(antigravity_dir: Path | None = None) -> dict[str, dict[str, Any]]:
    ann_dir = (antigravity_dir or ANTIGRAVITY_DIR) / "annotations"
    result: dict[str, dict[str, Any]] = {}
    if not ann_dir.is_dir():
        return result
    for file in ann_dir.glob("*.pbtxt"):
        cid = file.stem
        try:
            text = file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        entry: dict[str, Any] = {}
        title_match = PBTXT_TITLE_RE.search(text)
        if title_match:
            decoded = " ".join(decode_pbtxt_string(title_match.group(1)).split())
            if decoded:
                entry["title"] = decoded
        if entry:
            result[cid] = entry
    return result


def load_projects(config_dir: Path | None = None) -> list[dict[str, Any]]:
    projects_dir = (config_dir or CONFIG_DIR) / "projects"
    items: list[dict[str, Any]] = []
    if not projects_dir.is_dir():
        return items
    for file in sorted(projects_dir.glob("*.json")):
        try:
            raw = json.loads(file.read_text(encoding="utf-8"))
        except Exception:
            continue
        if not isinstance(raw, dict):
            continue
        # 过滤系统 Sidecar 专用虚拟项目
        if raw.get("sidecar"):
            continue
        roots: list[str] = []
        branches: list[str] = []
        resources = (raw.get("projectResources") or {}).get("resources") or []
        for res in resources:
            if not isinstance(res, dict):
                continue
            git_info = res.get("gitFolder") if isinstance(res.get("gitFolder"), dict) else None
            folder_uri = res.get("folderUri") or (git_info.get("folderUri") if git_info else "")
            if folder_uri:
                local = uri_to_local_path(folder_uri)
                if local and local not in roots:
                    roots.append(local)
            if git_info and git_info.get("defaultBranch"):
                branches.append(str(git_info["defaultBranch"]))

        pid = str(raw.get("id") or file.stem).strip()
        if not pid:
            continue
        try:
            mtime_ms = int(file.stat().st_mtime * 1000)
        except OSError:
            mtime_ms = 0
        items.append(
            {
                "id": pid,
                "name": str(raw.get("name") or pid).strip() or pid,
                "roots": roots,
                "defaultBranch": branches[0] if branches else "",
                "updatedMs": mtime_ms,
            }
        )
    return items


def _ls_request(method: str, body: dict[str, Any]) -> dict[str, Any] | None:
    addr = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
    if not addr:
        return None
    token = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    url = f"http://{addr}/product.v1.ConversationService/{method}"
    headers = {
        "Content-Type": "application/json",
        "Connect-Protocol-Version": "1",
    }
    if token:
        headers["x-antigravity-csrf-token"] = token
        headers["x-codeium-csrf-token"] = token
    req = urllib.request.Request(
        url,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def _normalize_run_state(raw: str) -> str:
    upper = (raw or "").upper()
    if "RUNNING" in upper:
        return "running"
    if "CANCELLING" in upper:
        return "cancelling"
    return "idle"


def load_conversations_from_ls(project_ids: set[str]) -> list[dict[str, Any]] | None:
    if not os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip():
        return None
    items: list[dict[str, Any]] = []
    page_token = ""
    for _ in range(20):
        req_body: dict[str, Any] = {"pageSize": 100, "includeArchived": True}
        if page_token:
            req_body["pageToken"] = page_token
        resp = _ls_request("ListConversations", req_body)
        if resp is None:
            return None
        for conv in resp.get("conversations") or []:
            meta = conv.get("metadata") or {}
            ann = conv.get("annotations") or {}
            state = conv.get("state") or {}
            if meta.get("parentConversationId"):
                continue
            cid = str(conv.get("id") or "").strip()
            if not cid:
                continue
            raw_pid = str(meta.get("projectId") or "").strip()
            pid = raw_pid if raw_pid in project_ids else None
            native_title = " ".join(str(ann.get("title") or "").split())
            summary = " ".join(str(state.get("summary") or "").split())
            items.append(
                {
                    "id": cid,
                    "nativeTitle": native_title,
                    "summary": summary[:280],
                    "projectId": pid,
                    "runState": _normalize_run_state(str(state.get("runState") or "")),
                    "updatedMs": parse_timestamp_ms(state.get("updateTime") or meta.get("createTime")),
                    "stepCount": 0,
                    "nativePinned": bool(ann.get("pinned")),
                    "nativeArchived": bool(ann.get("archived")),
                }
            )
        page_token = str(resp.get("nextPageToken") or "").strip()
        if not page_token:
            break
    return items


def load_conversations_from_sqlite(
    projects: list[dict[str, Any]],
    antigravity_dir: Path | None = None,
) -> list[dict[str, Any]]:
    base_dir = antigravity_dir or ANTIGRAVITY_DIR
    db_path = base_dir / "conversation_summaries.db"
    if not db_path.is_file():
        return []

    project_ids = {p["id"] for p in projects}
    by_root: dict[str, str | None] = {}
    for proj in projects:
        for root in proj["roots"]:
            key = norm_path(root)
            by_root[key] = proj["id"] if key not in by_root else None

    annotations = load_annotations(base_dir)
    archived_ids: set[str] = set()
    items: list[dict[str, Any]] = []

    uri = db_path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=2)) as con:
        con.execute("PRAGMA query_only = ON")
        con.row_factory = sqlite3.Row

        tables = {
            row[0]
            for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        if "conversations_fts" in tables:
            try:
                for row in con.execute(
                    "SELECT DISTINCT conversation_id FROM conversations_fts WHERE archived = 1"
                ):
                    archived_ids.add(str(row[0]))
            except sqlite3.Error:
                pass

        if "conversation_summaries" not in tables:
            return []

        rows = con.execute(
            """
            SELECT conversation_id, title, preview, step_count,
                   last_modified_time, workspace_uris, status, project_id
            FROM conversation_summaries
            WHERE nesting_depth = 0
              AND coalesce(parent_conversation_id, '') = ''
            ORDER BY last_modified_time DESC
            """
        ).fetchall()

        for row in rows:
            cid = str(row["conversation_id"] or "").strip()
            if not cid:
                continue

            raw_pid = str(row["project_id"] or "").strip()
            pid: str | None = raw_pid if raw_pid in project_ids else None
            if pid is None and raw_pid != "outside-of-project":
                raw_uris = str(row["workspace_uris"] or "").strip()
                if raw_uris.startswith("["):
                    try:
                        uris = json.loads(raw_uris)
                    except json.JSONDecodeError:
                        uris = []
                    for u in uris:
                        if isinstance(u, str):
                            matched = by_root.get(norm_path(uri_to_local_path(u)))
                            if matched:
                                pid = matched
                                break

            ann_title = (annotations.get(cid) or {}).get("title", "")
            db_title = " ".join(str(row["title"] or "").split())
            preview = " ".join(str(row["preview"] or "").split())
            native_title = ann_title or db_title

            items.append(
                {
                    "id": cid,
                    "nativeTitle": native_title,
                    "summary": preview[:280],
                    "projectId": pid,
                    "runState": _normalize_run_state(str(row["status"] or "")),
                    "updatedMs": parse_timestamp_ms(row["last_modified_time"]),
                    "stepCount": int(row["step_count"] or 0),
                    "nativePinned": False,
                    "nativeArchived": cid in archived_ids,
                }
            )
    return items


def build_snapshot(
    config_dir: Path | None = None,
    antigravity_dir: Path | None = None,
    data_dir: Path | None = None,
) -> dict[str, Any]:
    projects = load_projects(config_dir)
    project_ids = {p["id"] for p in projects}
    prefs = load_prefs(data_dir)

    ls_convs = load_conversations_from_ls(project_ids)
    if ls_convs is not None:
        raw_convs = ls_convs
        sync_mode = "live"
    else:
        raw_convs = load_conversations_from_sqlite(projects, antigravity_dir)
        sync_mode = "local"

    pinned_conv_set = set(prefs["pinnedConversations"])
    archived_conv_set = set(prefs["archivedConversations"])
    aliases = prefs["conversationAliases"]

    conversations: list[dict[str, Any]] = []
    project_latest: dict[str, int] = {}
    project_counts: dict[str, int] = {}

    for item in raw_convs:
        cid = item["id"]
        alias = aliases.get(cid, "")
        display_title = alias or item["nativeTitle"] or item["summary"][:60] or "未命名对话"
        pinned = item["nativePinned"] or (cid in pinned_conv_set)
        archived = item["nativeArchived"] or (cid in archived_conv_set)
        pid = item["projectId"]

        conversations.append(
            {
                "id": cid,
                "title": display_title,
                "nativeTitle": item["nativeTitle"],
                "alias": alias,
                "summary": item["summary"],
                "projectId": pid,
                "runState": item["runState"],
                "updatedMs": item["updatedMs"],
                "stepCount": item["stepCount"],
                "pinned": pinned,
                "archived": archived,
                "nativeArchived": item["nativeArchived"],
            }
        )
        if pid and not archived:
            project_counts[pid] = project_counts.get(pid, 0) + 1
            if item["updatedMs"] > project_latest.get(pid, 0):
                project_latest[pid] = item["updatedMs"]

    for proj in projects:
        pid = proj["id"]
        proj["conversationCount"] = project_counts.get(pid, 0)
        proj["updatedMs"] = max(proj["updatedMs"], project_latest.get(pid, 0))

    conversations.sort(key=lambda c: c["updatedMs"], reverse=True)

    return {
        "projects": projects,
        "conversations": conversations,
        "prefs": prefs,
        "meta": {
            "version": VERSION,
            "syncMode": sync_mode,
            "projectCount": len(projects),
            "conversationCount": len(conversations),
            "dataDir": str(data_dir or DATA_DIR),
        },
    }


def apply_conversation_update(
    args: dict[str, Any],
    config_dir: Path | None = None,
    antigravity_dir: Path | None = None,
    data_dir: Path | None = None,
) -> dict[str, Any]:
    cid = str(args.get("conversationId") or "").strip()
    if not cid or not GUID_RE.fullmatch(cid):
        raise ValueError("无效的对话 ID")

    prefs = load_prefs(data_dir)
    ls_annotations: dict[str, Any] = {}

    if "pinned" in args:
        pinned = bool(args["pinned"])
        ls_annotations["pinned"] = pinned
        current = [x for x in prefs["pinnedConversations"] if x != cid]
        if pinned:
            current.insert(0, cid)
        prefs["pinnedConversations"] = current

    if "archived" in args:
        archived = bool(args["archived"])
        ls_annotations["archived"] = archived
        current = [x for x in prefs["archivedConversations"] if x != cid]
        if archived:
            current.insert(0, cid)
        prefs["archivedConversations"] = current

    if "title" in args:
        new_title = " ".join(str(args["title"] or "").split())[:160]
        if new_title:
            prefs["conversationAliases"][cid] = new_title
            ls_annotations["title"] = new_title
        else:
            prefs["conversationAliases"].pop(cid, None)

    if ls_annotations:
        _ls_request(
            "UpdateConversation",
            {"conversationId": cid, "annotations": ls_annotations},
        )

    save_prefs(prefs, data_dir)
    return build_snapshot(config_dir, antigravity_dir, data_dir)


def set_windows_clipboard(text: str) -> None:
    if sys.platform != "win32":
        raise ValueError("仅支持在 Windows 下写入系统剪贴板")
    cf_unicodetext = 13
    gmem_moveable = 0x0002

    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    kernel32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
    kernel32.GlobalAlloc.restype = ctypes.c_void_p
    kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalFree.argtypes = [ctypes.c_void_p]
    user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
    user32.SetClipboardData.restype = ctypes.c_void_p

    encoded = (text + "\0").encode("utf-16-le")
    hmem = kernel32.GlobalAlloc(gmem_moveable, len(encoded))
    if not hmem:
        raise OSError("无法分配剪贴板内存")
    ptr = kernel32.GlobalLock(hmem)
    if not ptr:
        kernel32.GlobalFree(hmem)
        raise OSError("无法锁定剪贴板内存")
    ctypes.memmove(ptr, encoded, len(encoded))
    kernel32.GlobalUnlock(hmem)

    if not user32.OpenClipboard(None):
        kernel32.GlobalFree(hmem)
        raise OSError("剪贴板被其他程序占用，请重试")
    try:
        user32.EmptyClipboard()
        if not user32.SetClipboardData(cf_unicodetext, hmem):
            kernel32.GlobalFree(hmem)
            raise OSError("写入剪贴板失败")
    finally:
        user32.CloseClipboard()


def render_html() -> str:
    html = (BASE / "index.html").read_text(encoding="utf-8")
    css = (BASE / "style.css").read_text(encoding="utf-8")
    js = (BASE / "view.js").read_text(encoding="utf-8")
    return html.replace("/*STYLE*/", css).replace("/*SCRIPT*/", js)


TOOLS = [
    {
        "name": "project_view",
        "title": "项目视图",
        "description": "打开 Antigravity 项目视图，按项目聚合浏览本地项目和对话。",
        "inputSchema": {
            "type": "object",
            "properties": {},
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "openWorldHint": False,
        },
        "_meta": {
            "ui": {
                "resourceUri": APP_URI,
                "visibility": ["app"],
            },
            "com.google.antigravity/ui": {
                "entrypoints": [
                    {"type": "global", "title": "项目视图"},
                    {"type": "aux_pane", "title": "项目视图"},
                ]
            },
        },
    },
    {
        "name": "save_prefs",
        "title": "保存项目视图偏好设置",
        "description": "保存项目置顶、项目顺序、排序方式、布局和分区折叠状态。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "prefs": {"type": "object"},
            },
            "required": ["prefs"],
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": False,
            "destructiveHint": False,
            "openWorldHint": False,
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "update_conversation",
        "title": "更新对话状态",
        "description": "在项目视图内置顶/取消置顶、重命名（或恢复原标题）、归档/取消归档对话。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "conversationId": {"type": "string"},
                "pinned": {"type": "boolean"},
                "archived": {"type": "boolean"},
                "title": {"type": "string"},
            },
            "required": ["conversationId"],
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": False,
            "destructiveHint": False,
            "openWorldHint": False,
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "open_folder",
        "title": "打开本地项目文件夹",
        "description": "使用系统文件管理器打开指定项目的本地文件夹。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "projectId": {"type": "string"},
                "rootIndex": {"type": "integer", "minimum": 0},
            },
            "required": ["projectId"],
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "openWorldHint": False,
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "open_prompt",
        "title": "在 Antigravity 预填提示词发起新对话",
        "description": "通过 antigravity://open?prompt=... 打开主窗口并预填提示词。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string"},
            },
            "required": ["prompt"],
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "openWorldHint": False,
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "copy_text",
        "title": "复制文本到系统剪贴板",
        "description": "当 iframe 剪贴板权限受限时，将标题或路径复制到系统剪贴板。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string"},
            },
            "required": ["text"],
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "openWorldHint": False,
        },
        "_meta": {"ui": {"visibility": ["app"]}},
    },
]


def call_tool(
    name: str,
    args: dict[str, Any],
    config_dir: Path | None = None,
    antigravity_dir: Path | None = None,
    data_dir: Path | None = None,
) -> dict[str, Any]:
    try:
        if name == "project_view":
            snap = build_snapshot(config_dir, antigravity_dir, data_dir)
            meta = snap["meta"]
            summary = f"项目视图已就绪：{meta['projectCount']} 个项目，{meta['conversationCount']} 条主对话。"
            return {
                "content": [{"type": "text", "text": summary}],
                "structuredContent": snap,
            }

        if name == "save_prefs":
            saved = save_prefs(args.get("prefs"), data_dir)
            return {
                "content": [{"type": "text", "text": "已保存视图偏好"}],
                "structuredContent": {"ok": True, "prefs": saved},
            }

        if name == "update_conversation":
            snap = apply_conversation_update(args, config_dir, antigravity_dir, data_dir)
            return {
                "content": [{"type": "text", "text": "已更新对话状态"}],
                "structuredContent": snap,
            }

        if name == "open_folder":
            pid = str(args.get("projectId") or "").strip()
            root_idx = int(args.get("rootIndex") or 0)
            proj = next((p for p in load_projects(config_dir) if p["id"] == pid), None)
            if not proj or not proj["roots"]:
                raise ValueError("该项目没有关联的本地文件夹")
            if root_idx < 0 or root_idx >= len(proj["roots"]):
                root_idx = 0
            root = proj["roots"][root_idx]
            if not re.match(r"^[a-zA-Z]:[\\/]", root) or not Path(root).is_dir():
                raise ValueError(f"找不到本地目录，可能已移动：{root}")
            os.startfile(root)
            return {
                "content": [{"type": "text", "text": f"已打开目录：{root}"}],
                "structuredContent": {"ok": True, "path": root},
            }

        if name == "open_prompt":
            prompt = str(args.get("prompt") or "").strip()[:1200]
            if not prompt:
                raise ValueError("提示词不能为空")
            uri = "antigravity://open?prompt=" + urllib.parse.quote(prompt, safe="")
            os.startfile(uri)
            return {
                "content": [{"type": "text", "text": "已在 Antigravity 打开新对话草稿"}],
                "structuredContent": {"ok": True},
            }

        if name == "copy_text":
            text = str(args.get("text") or "")
            if not text:
                raise ValueError("没有可复制的内容")
            set_windows_clipboard(text[:4000])
            return {
                "content": [{"type": "text", "text": "已复制到剪贴板"}],
                "structuredContent": {"ok": True},
            }

        raise ValueError(f"未知操作：{name}")
    except Exception as exc:
        msg = str(exc) if isinstance(exc, (ValueError, OSError)) else "操作失败，请稍后重试"
        return {"content": [{"type": "text", "text": msg}], "isError": True}


def dispatch(
    method: str,
    params: dict[str, Any],
    config_dir: Path | None = None,
    antigravity_dir: Path | None = None,
    data_dir: Path | None = None,
) -> Any:
    if method == "initialize":
        return {
            "protocolVersion": params.get("protocolVersion") or "2025-06-18",
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": {
                "name": "project-view",
                "title": "项目视图",
                "version": VERSION,
            },
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method == "resources/list":
        return {
            "resources": [
                {"uri": APP_URI, "name": "项目视图", "mimeType": APP_MIME}
            ]
        }
    if method == "resources/templates/list":
        return {"resourceTemplates": []}
    if method == "resources/read":
        uri = params.get("uri")
        if uri != APP_URI:
            raise LookupError(f"Unknown resource URI: {uri}")
        return {
            "contents": [
                {
                    "uri": APP_URI,
                    "mimeType": APP_MIME,
                    "text": render_html(),
                    "_meta": {"ui": {"prefersBorder": False}},
                }
            ]
        }
    if method == "tools/call":
        return call_tool(
            params.get("name", ""),
            params.get("arguments") or {},
            config_dir=config_dir,
            antigravity_dir=antigravity_dir,
            data_dir=data_dir,
        )
    raise LookupError(f"Unsupported method: {method}")


def write_message(payload: dict[str, Any]) -> None:
    raw = (json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()


def serve() -> None:
    for raw_line in sys.stdin.buffer:
        line = raw_line.strip()
        if not line:
            continue
        msg: dict[str, Any] = {}
        try:
            msg = json.loads(line.decode("utf-8"))
            if "id" not in msg:
                continue
            result = dispatch(msg.get("method", ""), msg.get("params") or {})
            write_message({"jsonrpc": "2.0", "id": msg["id"], "result": result})
        except LookupError as exc:
            write_message(
                {
                    "jsonrpc": "2.0",
                    "id": msg.get("id"),
                    "error": {"code": -32601, "message": str(exc)},
                }
            )
        except Exception as exc:
            write_message(
                {
                    "jsonrpc": "2.0",
                    "id": msg.get("id"),
                    "error": {"code": -32603, "message": str(exc)},
                }
            )


def main() -> None:
    global DATA_DIR
    parser = argparse.ArgumentParser(description="Antigravity Project View MCP Server")
    parser.add_argument("--data-dir", default="")
    args, _ = parser.parse_known_args()
    if args.data_dir:
        DATA_DIR = Path(args.data_dir)
    serve()


if __name__ == "__main__":
    main()
