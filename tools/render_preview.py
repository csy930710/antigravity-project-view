"""使用完全虚构的示例项目数据渲染真实的插件界面预览图 docs/preview.png."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_DIR = ROOT / "plugins" / "project-view"
OUT_PATH = ROOT / "docs" / "preview.png"

CHROME_CANDIDATES = (
    Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
    / "Google"
    / "Chrome"
    / "Application"
    / "chrome.exe",
    Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
    / "Microsoft"
    / "Edge"
    / "Application"
    / "msedge.exe",
    Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
    / "Microsoft"
    / "Edge"
    / "Application"
    / "msedge.exe",
)


def build_demo_snapshot() -> dict:
    now = int(time.time() * 1000)
    m = 60 * 1000
    h = 60 * m
    d = 24 * h

    projects = [
        {
            "id": "demo-p1",
            "name": "云枢控制台",
            "roots": [r"D:\Workspace\cloud-console"],
            "defaultBranch": "main",
            "updatedMs": now - 6 * m,
            "conversationCount": 6,
        },
        {
            "id": "demo-p2",
            "name": "星辰小程序",
            "roots": [r"D:\Workspace\star-miniapp"],
            "defaultBranch": "develop",
            "updatedMs": now - 42 * m,
            "conversationCount": 4,
        },
        {
            "id": "demo-p3",
            "name": "文档知识库",
            "roots": [r"D:\Workspace\doc-hub"],
            "defaultBranch": "main",
            "updatedMs": now - 3 * h,
            "conversationCount": 5,
        },
        {
            "id": "demo-p4",
            "name": "数据分析工具箱",
            "roots": [r"D:\Workspace\data-toolkit"],
            "defaultBranch": "main",
            "updatedMs": now - 19 * h,
            "conversationCount": 3,
        },
        {
            "id": "demo-p5",
            "name": "个人博客主题",
            "roots": [r"D:\Workspace\astro-theme"],
            "defaultBranch": "main",
            "updatedMs": now - 2 * d,
            "conversationCount": 2,
        },
    ]

    conversations = [
        {
            "id": "00000001-0000-4000-8000-000000000001",
            "title": "重构权限中间件与 RBAC 路由校验",
            "nativeTitle": "重构权限中间件与 RBAC 路由校验",
            "alias": "",
            "summary": "梳理角色权限矩阵，统一 API 路由鉴权中间件并补充边界单元测试。",
            "projectId": "demo-p1",
            "runState": "running",
            "updatedMs": now - 6 * m,
            "stepCount": 14,
            "pinned": True,
            "archived": False,
            "nativeArchived": False,
        },
        {
            "id": "00000001-0000-4000-8000-000000000002",
            "title": "排查暗色主题下虚拟表格滚动卡顿",
            "nativeTitle": "排查暗色主题下虚拟表格滚动卡顿",
            "alias": "",
            "summary": "定位大列表重绘原因，开启固定行高与局部 memo 渲染。",
            "projectId": "demo-p1",
            "runState": "idle",
            "updatedMs": now - 2 * h,
            "stepCount": 9,
            "pinned": False,
            "archived": False,
            "nativeArchived": False,
        },
        {
            "id": "00000001-0000-4000-8000-000000000003",
            "title": "补充登录态续签与异常提示用例",
            "nativeTitle": "补充登录态续签与异常提示用例",
            "alias": "",
            "summary": "覆盖 Refresh Token 并发刷新与过期回退场景。",
            "projectId": "demo-p1",
            "runState": "idle",
            "updatedMs": now - 26 * h,
            "stepCount": 7,
            "pinned": False,
            "archived": False,
            "nativeArchived": False,
        },
        {
            "id": "00000001-0000-4000-8000-000000000004",
            "title": "优化首页骨架屏与首屏分包加载",
            "nativeTitle": "优化首页骨架屏与首屏分包加载",
            "alias": "",
            "summary": "将非首屏图表组件拆入独立分包，主包体积下降 38%。",
            "projectId": "demo-p2",
            "runState": "idle",
            "updatedMs": now - 42 * m,
            "stepCount": 11,
            "pinned": True,
            "archived": False,
            "nativeArchived": False,
        },
        {
            "id": "00000001-0000-4000-8000-000000000005",
            "title": "订单支付回调签名验签排查",
            "nativeTitle": "订单支付回调签名验签排查",
            "alias": "",
            "summary": "核对请求体原始字节流，修复 JSON 序列化顺序不一致问题。",
            "projectId": "demo-p2",
            "runState": "idle",
            "updatedMs": now - 8 * h,
            "stepCount": 6,
            "pinned": False,
            "archived": False,
            "nativeArchived": False,
        },
        {
            "id": "00000001-0000-4000-8000-000000000006",
            "title": "Markdown 渲染支持 Mermaid 流程图",
            "nativeTitle": "Markdown 渲染支持 Mermaid 流程图",
            "alias": "",
            "summary": "接入客户端按需渲染并同步浅色与深色主题配色。",
            "projectId": "demo-p3",
            "runState": "idle",
            "updatedMs": now - 3 * h,
            "stepCount": 8,
            "pinned": False,
            "archived": False,
            "nativeArchived": False,
        },
        {
            "id": "00000001-0000-4000-8000-000000000007",
            "title": "FTS5 中文分词索引提速方案",
            "nativeTitle": "FTS5 中文分词索引提速方案",
            "alias": "",
            "summary": "对比前缀索引与增量触发器，查询延迟降至 15ms 以内。",
            "projectId": "demo-p3",
            "runState": "idle",
            "updatedMs": now - 28 * h,
            "stepCount": 5,
            "pinned": False,
            "archived": False,
            "nativeArchived": False,
        },
        {
            "id": "00000001-0000-4000-8000-000000000008",
            "title": "定位百万行 CSV 批处理内存泄漏",
            "nativeTitle": "定位百万行 CSV 批处理内存泄漏",
            "alias": "",
            "summary": "改为流式生成器逐块聚合，峰值内存从 2.4GB 降到 140MB。",
            "projectId": "demo-p4",
            "runState": "idle",
            "updatedMs": now - 19 * h,
            "stepCount": 10,
            "pinned": False,
            "archived": False,
            "nativeArchived": False,
        },
        {
            "id": "00000001-0000-4000-8000-000000000009",
            "title": "导出报表支持冻结表头与自动列宽",
            "nativeTitle": "导出报表支持冻结表头与自动列宽",
            "alias": "",
            "summary": "增加多 Sheet 模板导出及日期数字格式预设。",
            "projectId": "demo-p4",
            "runState": "idle",
            "updatedMs": now - 3 * d,
            "stepCount": 4,
            "pinned": False,
            "archived": False,
            "nativeArchived": False,
        },
        {
            "id": "00000001-0000-4000-8000-000000000010",
            "title": "适配移动端文章目录抽屉与阅读进度",
            "nativeTitle": "适配移动端文章目录抽屉与阅读进度",
            "alias": "",
            "summary": "使用 IntersectionObserver 高亮当前阅读章节。",
            "projectId": "demo-p5",
            "runState": "idle",
            "updatedMs": now - 2 * d,
            "stepCount": 5,
            "pinned": False,
            "archived": False,
            "nativeArchived": False,
        },
        {
            "id": "00000001-0000-4000-8000-000000000011",
            "title": "生成站点 RSS 订阅与 OpenGraph 卡片",
            "nativeTitle": "生成站点 RSS 订阅与 OpenGraph 卡片",
            "alias": "",
            "summary": "补充文章摘要自动生成与社交媒体分享预览元标签。",
            "projectId": "demo-p5",
            "runState": "idle",
            "updatedMs": now - 4 * d,
            "stepCount": 4,
            "pinned": False,
            "archived": False,
            "nativeArchived": False,
        },
        {
            "id": "00000001-0000-4000-8000-000000000012",
            "title": "对比几款本地 SQLite 可视化客户端",
            "nativeTitle": "对比几款本地 SQLite 可视化客户端",
            "alias": "",
            "summary": "整理轻量只读查询与 WAL 模式兼容性。",
            "projectId": None,
            "runState": "idle",
            "updatedMs": now - 5 * d,
            "stepCount": 3,
            "pinned": False,
            "archived": False,
            "nativeArchived": False,
        },
        {
            "id": "00000001-0000-4000-8000-000000000013",
            "title": "旧版接口兼容层清理记录（已归档）",
            "nativeTitle": "旧版接口兼容层清理记录（已归档）",
            "alias": "",
            "summary": "已完成灰度切换并下线历史兼容字段。",
            "projectId": "demo-p1",
            "runState": "idle",
            "updatedMs": now - 10 * d,
            "stepCount": 4,
            "pinned": False,
            "archived": True,
            "nativeArchived": False,
        },
    ]

    return {
        "projects": projects,
        "conversations": conversations,
        "prefs": {
            "layout": "grid",
            "showArchived": False,
            "fold": {"pinned": False, "projects": False, "recent": False},
            "sort": {"pinned": "manual", "projects": "recent", "recent": "recent"},
            "pinnedProjects": ["demo-p1", "demo-p2"],
            "projectOrder": ["demo-p3", "demo-p4", "demo-p5"],
            "pinnedConversations": [
                "00000001-0000-4000-8000-000000000001",
                "00000001-0000-4000-8000-000000000004",
            ],
            "archivedConversations": ["00000001-0000-4000-8000-000000000013"],
            "conversationAliases": {},
        },
        "meta": {
            "version": "1.1.0",
            "syncMode": "local",
            "projectCount": len(projects),
            "conversationCount": len(conversations),
            "dataDir": r"C:\Users\demo\.gemini\antigravity\plugin_data\project-view",
        },
    }


def find_browser() -> Path:
    for candidate in CHROME_CANDIDATES:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("未找到可用的 Chrome 或 Edge 浏览器用于渲染预览图")


def render_preview() -> None:
    browser = find_browser()
    html = (PLUGIN_DIR / "index.html").read_text(encoding="utf-8")
    css = (PLUGIN_DIR / "style.css").read_text(encoding="utf-8")
    js = (PLUGIN_DIR / "view.js").read_text(encoding="utf-8")
    snap_json = json.dumps(build_demo_snapshot(), ensure_ascii=False)

    frame_html = html.replace("/*STYLE*/", css).replace("/*SCRIPT*/", js)

    host_html = f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <style>
    html, body, iframe {{
      margin: 0;
      padding: 0;
      width: 100%;
      height: 100%;
      border: 0;
      display: block;
      overflow: hidden;
    }}
  </style>
</head>
<body>
  <iframe id="appFrame" src="./frame.html"></iframe>
  <script>
    const DEMO = {snap_json};
    const frame = document.getElementById("appFrame");
    window.addEventListener("message", (event) => {{
      if (event.source !== frame.contentWindow) return;
      const msg = event.data;
      if (!msg || msg.jsonrpc !== "2.0") return;
      if (msg.method === "ui/initialize") {{
        frame.contentWindow.postMessage({{
          jsonrpc: "2.0",
          id: msg.id,
          result: {{
            protocolVersion: "2026-01-26",
            hostCapabilities: {{ serverTools: {{}} }},
            hostContext: {{
              theme: "light",
              displayMode: "inline",
              platform: "web",
              styles: {{
                variables: {{
                  "--color-background-primary": "#ffffff",
                  "--color-background-secondary": "#f6f7fb",
                  "--color-background-tertiary": "#ffffff",
                  "--color-text-primary": "#1d2230",
                  "--color-text-secondary": "#4a5264",
                  "--color-text-tertiary": "#737c90",
                  "--color-border-primary": "#e3e7f0",
                  "--color-border-secondary": "#edf0f6",
                  "--color-ring-primary": "#4f46e5"
                }}
              }}
            }}
          }}
        }}, "*");
      }} else if (msg.method === "ui/notifications/initialized") {{
        frame.contentWindow.postMessage({{
          jsonrpc: "2.0",
          method: "ui/notifications/tool-result",
          params: {{ structuredContent: DEMO }}
        }}, "*");
      }} else if (msg.method === "tools/call") {{
        frame.contentWindow.postMessage({{
          jsonrpc: "2.0",
          id: msg.id,
          result: {{ structuredContent: DEMO }}
        }}, "*");
      }}
    }});
  </script>
</body>
</html>
"""

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "frame.html").write_text(frame_html, encoding="utf-8")
        page = Path(tmp) / "host.html"
        page.write_text(host_html, encoding="utf-8")
        cmd = [
            str(browser),
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            "--force-device-scale-factor=2",
            "--window-size=1280,760",
            "--virtual-time-budget=2000",
            f"--screenshot={OUT_PATH}",
            page.as_uri(),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    print(f"已生成预览图: {OUT_PATH} ({OUT_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    render_preview()
