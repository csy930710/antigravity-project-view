"""Antigravity 项目视图插件 - 零依赖纯 Python MCP Server."""

from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
import json
import ntpath
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

BASE = Path(__file__).resolve().parent
PLUGIN_META = json.loads((BASE / "plugin.json").read_text(encoding="utf-8"))
VERSION = PLUGIN_META.get("version", "1.1.0")
APP_URI = "ui://project-view/app.html"
APP_MIME = "text/html;profile=mcp-app"

GUID_RE = re.compile(r"^[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$")
PBTXT_TITLE_RE = re.compile(r'(?:^|\s)title\s*:\s*"((?:[^"\\]|\\.)*)"')
PBTXT_ESC_RE = re.compile(r'\\([0-7]{1,3}|[abfnrtv\\\'"]|x[0-9a-fA-F]{2})')
INVALID_FOLDER_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
WINDOWS_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}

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


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.stem}-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, indent=2)
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            try:
                os.unlink(tmp_name)
            except OSError:
                pass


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
    _atomic_write_json(prefs_path(data_dir), clean)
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


def local_path_to_uri(path: str) -> str:
    """将 Windows 本地路径编码为与 Antigravity 原生一致的 file:///g%3A/... URI."""
    cleaned = os.path.normpath(path.strip().removeprefix("\\\\?\\"))
    m = re.match(r"^([a-zA-Z]):(?:\\(.*))?$", cleaned)
    if m:
        drive = m.group(1).lower()
        rest = (m.group(2) or "").replace("\\", "/")
        encoded_rest = urllib.parse.quote(rest, safe="/")
        return f"file:///{drive}%3A/{encoded_rest}" if encoded_rest else f"file:///{drive}%3A"
    return Path(cleaned).resolve().as_uri()


def detect_git_branch(folder: Path) -> str | None:
    """检测目录是否为 Git 仓库；若是，解析其当前/默认分支名."""
    git_entry = folder / ".git"
    if not git_entry.exists():
        return None
    head_file = git_entry / "HEAD" if git_entry.is_dir() else None
    if head_file is None and git_entry.is_file():
        try:
            content = git_entry.read_text(encoding="utf-8", errors="replace").strip()
            if content.lower().startswith("gitdir:"):
                gitdir = Path(content.split(":", 1)[1].strip())
                if not gitdir.is_absolute():
                    gitdir = (folder / gitdir).resolve()
                head_file = gitdir / "HEAD"
        except OSError:
            head_file = None
    if head_file and head_file.is_file():
        try:
            first_line = head_file.read_text(encoding="utf-8", errors="replace").splitlines()[0].strip()
            if first_line.startswith("ref: refs/heads/"):
                branch = first_line.removeprefix("ref: refs/heads/").strip()
                if branch:
                    return branch
        except (OSError, IndexError):
            pass
    return "main"


def parse_timestamp_ms(value: Any) -> int:
    if isinstance(value, (int, float)):
        return int(value * 1000) if value < 1e12 else int(value)
    if not isinstance(value, str) or not value.strip():
        return 0
    text = value.strip().replace(" ", "T")
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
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


# ======================== 项目与本地文件夹管理 ========================


def create_local_folder(parent_dir: str, folder_name: str) -> dict[str, Any]:
    parent_str = str(parent_dir or "").strip()
    name = str(folder_name or "").strip()
    if not parent_str:
        raise ValueError("请先选择父目录")
    parent = Path(parent_str)
    if not parent.is_dir():
        raise ValueError(f"父目录不存在：{parent_str}")
    if (
        not name
        or name in (".", "..")
        or name.endswith((" ", "."))
        or INVALID_FOLDER_CHARS_RE.search(name)
        or name.upper().split(".")[0] in WINDOWS_RESERVED_NAMES
    ):
        raise ValueError("文件夹名称不合法，请避免包含特殊字符或系统保留名")

    target = parent / name
    if target.exists():
        raise ValueError(f"目标路径已存在：{target}")

    target.mkdir(parents=False, exist_ok=False)
    return {
        "ok": True,
        "path": str(target),
        "isGit": False,
        "defaultBranch": "",
    }


def pick_local_folder(initial_dir: str = "") -> dict[str, Any]:
    if sys.platform != "win32":
        raise ValueError("文件夹选择对话框仅支持 Windows 环境")
    init_dir = str(initial_dir or "").strip()
    if not init_dir or not Path(init_dir).is_dir():
        init_dir = str(Path.home())

    script = (
        "import json, sys, tkinter as tk\n"
        "from tkinter import filedialog\n"
        "req = json.loads(sys.stdin.read() or '{}')\n"
        "root = tk.Tk()\n"
        "root.withdraw()\n"
        "root.attributes('-topmost', True)\n"
        "root.update()\n"
        "path = filedialog.askdirectory(title='选择项目文件夹', initialdir=req.get('initialDir') or '', mustexist=True)\n"
        "root.destroy()\n"
        "sys.stdout.write(json.dumps({'path': path or ''}, ensure_ascii=True))\n"
    )
    req_bytes = json.dumps({"initialDir": init_dir}, ensure_ascii=True).encode("ascii")
    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        res = subprocess.run(
            [sys.executable, "-X", "utf8", "-c", script],
            input=req_bytes,
            capture_output=True,
            creationflags=creation_flags,
            timeout=115,
        )
    except subprocess.TimeoutExpired as exc:
        raise ValueError("等待选择文件夹超时，请重新点击选择") from exc
    if res.returncode != 0:
        err_text = (res.stderr or b"").decode("utf-8", errors="replace").strip()
        raise OSError(f"打开系统文件夹选择框失败{('：' + err_text[:120]) if err_text else ''}")
    raw_out = (res.stdout or b"").decode("utf-8", errors="replace").strip()
    data = json.loads(raw_out or "{}")
    selected = str(data.get("path") or "").strip()
    if not selected:
        return {"ok": True, "cancelled": True, "path": ""}
    normed = os.path.normpath(selected)
    branch = detect_git_branch(Path(normed))
    return {
        "ok": True,
        "cancelled": False,
        "path": normed,
        "isGit": branch is not None,
        "defaultBranch": branch or "",
    }


def save_project_config(
    args: dict[str, Any],
    config_dir: Path | None = None,
    antigravity_dir: Path | None = None,
    data_dir: Path | None = None,
) -> dict[str, Any]:
    name = " ".join(str(args.get("name") or "").split())[:120]
    if not name:
        raise ValueError("请输入项目名称")

    raw_roots = args.get("roots")
    if not isinstance(raw_roots, list) or not raw_roots:
        raise ValueError("请至少添加一个有效的本地文件夹")

    cleaned_roots: list[Path] = []
    seen_norm: set[str] = set()
    for item in raw_roots:
        if not isinstance(item, str) or not item.strip():
            continue
        p = Path(os.path.normpath(item.strip()))
        if not p.is_dir():
            raise ValueError(f"本地目录不存在：{p}")
        key = norm_path(str(p))
        if key not in seen_norm:
            seen_norm.add(key)
            cleaned_roots.append(p)

    if not cleaned_roots:
        raise ValueError("请至少添加一个有效的本地文件夹")

    projects_dir = (config_dir or CONFIG_DIR) / "projects"
    projects_dir.mkdir(parents=True, exist_ok=True)

    raw_pid = str(args.get("projectId") or "").strip()
    is_new = not raw_pid
    if is_new:
        pid = str(uuid.uuid4())
        payload: dict[str, Any] = {
            "id": pid,
            "name": name,
            "projectResources": {"resources": []},
            "settings": {},
            "isWorkspaceOnly": False,
        }
    else:
        if not GUID_RE.fullmatch(raw_pid):
            raise ValueError("无效的项目 ID")
        pid = raw_pid
        file_path = projects_dir / f"{pid}.json"
        if not file_path.is_file():
            raise ValueError("找不到要编辑的项目配置文件")
        existing = json.loads(file_path.read_text(encoding="utf-8"))
        if not isinstance(existing, dict) or existing.get("sidecar"):
            raise ValueError("不支持修改系统内置 Sidecar 项目")
        payload = dict(existing)
        payload["id"] = pid
        payload["name"] = name

    resources: list[dict[str, Any]] = []
    for folder in cleaned_roots:
        uri = local_path_to_uri(str(folder))
        branch = detect_git_branch(folder)
        if branch is not None:
            resources.append({"gitFolder": {"folderUri": uri, "defaultBranch": branch}})
        else:
            resources.append({"folderUri": uri})

    payload["projectResources"] = {"resources": resources}
    _atomic_write_json(projects_dir / f"{pid}.json", payload)

    snap = build_snapshot(config_dir, antigravity_dir, data_dir)
    snap["savedProjectId"] = pid
    snap["isNewProject"] = is_new
    return snap


# ======================== Windows 剪贴板与一键跳转 ========================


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

    opened = False
    for _ in range(4):
        if user32.OpenClipboard(None):
            opened = True
            break
        time.sleep(0.03)
    if not opened:
        kernel32.GlobalFree(hmem)
        raise OSError("剪贴板被其他程序占用，请重试")
    try:
        user32.EmptyClipboard()
        if not user32.SetClipboardData(cf_unicodetext, hmem):
            kernel32.GlobalFree(hmem)
            raise OSError("写入剪贴板失败")
    finally:
        user32.CloseClipboard()


_ULONG_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", _ULONG_PTR),
    ]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", _ULONG_PTR),
    ]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT), ("hi", _HARDWAREINPUT)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("union", _INPUT_UNION)]


def get_windows_clipboard() -> str:
    if sys.platform != "win32":
        return ""
    cf_unicodetext = 13
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    user32.GetClipboardData.argtypes = [ctypes.c_uint]
    user32.GetClipboardData.restype = ctypes.c_void_p
    kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]

    for _ in range(4):
        if user32.OpenClipboard(None):
            break
        time.sleep(0.03)
    else:
        return ""
    try:
        handle = user32.GetClipboardData(cf_unicodetext)
        if not handle:
            return ""
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            return ""
        try:
            return ctypes.wstring_at(ptr)
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


_JUMP_LOCK = threading.Lock()


def _send_key_events(events: list[tuple[int, bool]]) -> None:
    """使用 Win32 SendInput 发送按键序列（附带硬件扫描码 wScan，确保 Electron/Chromium 识别）."""
    input_keyboard = 1
    keyeventf_keyup = 0x0002
    user32 = ctypes.windll.user32
    arr = (_INPUT * len(events))()
    for idx, (vk, is_up) in enumerate(events):
        scan = user32.MapVirtualKeyW(vk, 0)
        arr[idx].type = input_keyboard
        arr[idx].union.ki.wVk = vk
        arr[idx].union.ki.wScan = scan
        arr[idx].union.ki.dwFlags = keyeventf_keyup if is_up else 0
        arr[idx].union.ki.time = 0
        arr[idx].union.ki.dwExtraInfo = 0
    user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(_INPUT), ctypes.c_int]
    user32.SendInput.restype = wintypes.UINT
    sent = user32.SendInput(len(events), arr, ctypes.sizeof(_INPUT))
    if sent != len(events):
        raise OSError("发送快捷键到 Antigravity 窗口失败")


def _tap_key(vk: int) -> None:
    _send_key_events([(vk, False)])
    time.sleep(0.03)
    _send_key_events([(vk, True)])


def _press_combo(mod_vk: int, key_vk: int) -> None:
    _send_key_events([(mod_vk, False)])
    time.sleep(0.025)
    _send_key_events([(key_vk, False)])
    time.sleep(0.03)
    _send_key_events([(key_vk, True)])
    time.sleep(0.025)
    _send_key_events([(mod_vk, True)])


def _foreground_process_name() -> str:
    if sys.platform != "win32":
        return ""
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return ""
    pid = wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if not pid.value:
        return ""
    process_query_limited = 0x1000
    handle = kernel32.OpenProcess(process_query_limited, False, pid.value)
    if not handle:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(512)
        size = wintypes.DWORD(512)
        if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return Path(buf.value).name.lower()
        return ""
    finally:
        kernel32.CloseHandle(handle)


def _perform_antigravity_jump(query_text: str, auto_enter: bool) -> None:
    """在互斥锁内执行切窗 + Ctrl+K + 清空粘贴 + 可选回车，避免时序竞态与视图切走中断 RPC."""
    with _JUMP_LOCK:
        # 稍微让出时间，确保 MCP JSON-RPC 响应已返回前端，再切走当前全页视图
        time.sleep(0.06)
        set_windows_clipboard(query_text)
        os.startfile("antigravity://open")

        deadline = time.monotonic() + 1.4
        while time.monotonic() < deadline:
            if "antigravity" in _foreground_process_name():
                break
            time.sleep(0.05)

        # 等待 Electron 完成从全页插件切回主窗口并稳定焦点
        time.sleep(0.55)

        # 再次确认剪贴板内容无残留，避免粘贴成前一次点击的对话标题
        if get_windows_clipboard() != query_text:
            set_windows_clipboard(query_text)
            time.sleep(0.04)

        vk_control = 0x11
        vk_escape = 0x1B
        vk_back = 0x08
        vk_return = 0x0D
        vk_a = 0x41
        vk_k = 0x4B
        vk_v = 0x56

        # 先清理可能存在的浮层，再单独呼出对话搜索面板 Ctrl+K
        _tap_key(vk_escape)
        time.sleep(0.10)
        _press_combo(vk_control, vk_k)
        time.sleep(0.38)

        # 独立分步执行全选、清空、粘贴，确保触发搜索框过滤事件
        _press_combo(vk_control, vk_a)
        time.sleep(0.06)
        _tap_key(vk_back)
        time.sleep(0.06)
        _press_combo(vk_control, vk_v)

        if auto_enter:
            # 留足命令面板搜索防抖与结果列表重绘时间，避免误回车进入默认第一条对话
            time.sleep(0.75)
            _tap_key(vk_return)


def _trigger_antigravity_jump(query_text: str, auto_enter: bool) -> None:
    """校验环境、先写入剪贴板，并在独立后台线程执行切窗与按键联动."""
    if sys.platform != "win32":
        raise ValueError("一键跳转仅支持 Windows 桌面端")
    set_windows_clipboard(query_text)
    worker = threading.Thread(
        target=_perform_antigravity_jump,
        args=(query_text, auto_enter),
        daemon=True,
    )
    worker.start()


def resolve_jump_plan(
    conversation_id: str,
    conversations: list[dict[str, Any]],
) -> dict[str, Any]:
    """根据对话列表确定原生检索词，并判断标题是否唯一（决定是否自动回车进入）."""
    target = next((c for c in conversations if c["id"] == conversation_id), None)
    if not target:
        raise ValueError("找不到目标对话，请刷新后重试")

    native_title = " ".join(str(target.get("nativeTitle") or "").split())
    summary = " ".join(str(target.get("summary") or "").split())
    query_text = native_title or summary[:48].strip()
    if not query_text:
        raise ValueError("该对话暂无可检索的标题或摘要，无法自动定位")

    norm_query = query_text.lower()
    active_convs = [c for c in conversations if not c.get("nativeArchived")]
    matches = 0
    for c in active_convs:
        cand_title = " ".join(str(c.get("nativeTitle") or "").split()).lower()
        cand_summary = " ".join(str(c.get("summary") or "").split()).lower()
        if cand_title == norm_query or (cand_title and norm_query in cand_title):
            matches += 1
        elif not cand_title and norm_query in cand_summary:
            matches += 1

    unique = matches == 1 and len(query_text) >= 2
    return {
        "query": query_text,
        "unique": unique,
        "matchCount": matches,
        "autoEntered": unique,
    }


def jump_to_conversation(
    conversation_id: str,
    config_dir: Path | None = None,
    antigravity_dir: Path | None = None,
    data_dir: Path | None = None,
) -> dict[str, Any]:
    cid = str(conversation_id or "").strip()
    if not cid or not GUID_RE.fullmatch(cid):
        raise ValueError("无效的对话 ID")
    snap = build_snapshot(config_dir, antigravity_dir, data_dir)
    plan = resolve_jump_plan(cid, snap["conversations"])
    _trigger_antigravity_jump(plan["query"], auto_enter=plan["autoEntered"])
    return {"ok": True, **plan}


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
            "properties": {"prefs": {"type": "object"}},
            "required": ["prefs"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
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
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "jump_to_conversation",
        "title": "一键跳转到目标对话",
        "description": "在 Antigravity 主窗口自动呼出 Ctrl+K 搜索目标对话；标题唯一时自动回车直达。",
        "inputSchema": {
            "type": "object",
            "properties": {"conversationId": {"type": "string"}},
            "required": ["conversationId"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "pick_folder",
        "title": "弹出系统文件夹选择器",
        "description": "调用 Windows 原生目录选择对话框，返回所选本地文件夹路径。",
        "inputSchema": {
            "type": "object",
            "properties": {"initialDir": {"type": "string"}},
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "create_folder",
        "title": "新建本地文件夹",
        "description": "在指定父目录下安全创建新文件夹。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "parentDir": {"type": "string"},
                "folderName": {"type": "string"},
            },
            "required": ["parentDir", "folderName"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "save_project",
        "title": "新建或保存项目配置",
        "description": "新建项目或编辑已有项目的名称与关联文件夹，并原子保存到 Antigravity 项目目录。",
        "inputSchema": {
            "type": "object",
            "properties": {
                "projectId": {"type": "string"},
                "name": {"type": "string"},
                "roots": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["name", "roots"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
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
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "open_prompt",
        "title": "在 Antigravity 预填提示词发起新对话",
        "description": "通过 antigravity://open?prompt=... 打开主窗口并预填提示词。",
        "inputSchema": {
            "type": "object",
            "properties": {"prompt": {"type": "string"}},
            "required": ["prompt"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
        "_meta": {"ui": {"visibility": ["app"]}},
    },
    {
        "name": "copy_text",
        "title": "复制文本到系统剪贴板",
        "description": "当 iframe 剪贴板权限受限时，将标题或路径复制到系统剪贴板。",
        "inputSchema": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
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

        if name == "jump_to_conversation":
            res = jump_to_conversation(
                str(args.get("conversationId") or ""),
                config_dir=config_dir,
                antigravity_dir=antigravity_dir,
                data_dir=data_dir,
            )
            msg = (
                "已自动定位并进入目标对话"
                if res["autoEntered"]
                else f"存在 {res['matchCount']} 条相似标题对话，已为你打开搜索框请确认回车"
            )
            return {
                "content": [{"type": "text", "text": msg}],
                "structuredContent": res,
            }

        if name == "pick_folder":
            res = pick_local_folder(str(args.get("initialDir") or ""))
            return {
                "content": [{"type": "text", "text": res["path"] or "已取消选择"}],
                "structuredContent": res,
            }

        if name == "create_folder":
            res = create_local_folder(
                str(args.get("parentDir") or ""),
                str(args.get("folderName") or ""),
            )
            return {
                "content": [{"type": "text", "text": f"已创建文件夹：{res['path']}"}],
                "structuredContent": res,
            }

        if name == "save_project":
            snap = save_project_config(args, config_dir, antigravity_dir, data_dir)
            return {
                "content": [{"type": "text", "text": "已保存项目配置"}],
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
        if isinstance(exc, (ValueError, OSError)):
            msg = str(exc)
        else:
            msg = f"操作失败（{type(exc).__name__}），请稍后重试"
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
