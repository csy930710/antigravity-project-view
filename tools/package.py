"""构建 Antigravity 项目视图发布包与 SHA256 校验和（零依赖、可复现打包）."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_REL = "plugins/project-view"
DIST = ROOT / "dist"

PLUGIN_FILES = (
    "plugin.json",
    "mcp_config.json",
    "README.md",
    "assets/logo.svg",
    "server.py",
    "index.html",
    "style.css",
    "view.js",
)

REPO_FILES = (
    "README.md",
    "INSTALL.md",
    "LICENSE",
    "install.ps1",
    "docs/preview.png",
    "tests/test_server.py",
    "tools/package.py",
    "tools/render_preview.py",
)

BINARY_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def read_source(rel_path: str) -> bytes:
    file = ROOT / rel_path
    if not file.is_file() or file.is_symlink() or not file.resolve().is_relative_to(ROOT):
        raise ValueError(f"非法的打包路径: {rel_path}")
    if file.suffix.lower() in BINARY_EXTS:
        return file.read_bytes()
    text = file.read_text(encoding="utf-8").replace("\r\n", "\n")
    if file.suffix.lower() == ".ps1":
        text = text.replace("\n", "\r\n")
    return text.encode("utf-8")


def validate_manifest() -> str:
    manifest = json.loads(read_source(f"{PLUGIN_REL}/plugin.json").decode("utf-8"))
    version = manifest.get("version", "")
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError(f"plugin.json 的 version 必须为 MAJOR.MINOR.PATCH，当前: {version!r}")
    if manifest.get("name") != "project-view":
        raise ValueError(f"意外的插件名称: {manifest.get('name')!r}")
    if manifest.get("license") != "MIT":
        raise ValueError(f"意外的许可证字段: {manifest.get('license')!r}")
    if not (ROOT / PLUGIN_REL / manifest.get("logo", "")).is_file():
        raise ValueError("plugin.json 声明的 logo 文件不存在")

    mcp = json.loads(read_source(f"{PLUGIN_REL}/mcp_config.json").decode("utf-8"))
    servers = mcp.get("mcpServers") or {}
    entry = servers.get("project-view")
    if (
        list(servers.keys()) != ["project-view"]
        or not isinstance(entry, dict)
        or entry.get("command") != "python"
        or entry.get("args") != ["-u", "${PLUGIN_ROOT}/server.py", "--data-dir", "${PLUGIN_DATA}"]
        or entry.get("env")
    ):
        raise ValueError("mcp_config.json 必须保持可移植，不包含本机绝对路径或私密环境变量")

    if version.encode("utf-8") not in read_source(f"{PLUGIN_REL}/view.js"):
        raise ValueError("view.js 中的版本号与 plugin.json 不一致")

    return version


def build_zip(filename: str, mapping: dict[str, str]) -> str:
    out_file = DIST / filename
    with ZipFile(out_file, "w") as zf:
        for arcname, src_rel in sorted(mapping.items()):
            info = ZipInfo(arcname, date_time=(2026, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            zf.writestr(info, read_source(src_rel), compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(out_file) as zf:
        if zf.testzip() is not None or set(zf.namelist()) != set(mapping.keys()):
            raise RuntimeError(f"压缩包校验失败: {filename}")
    digest = hashlib.sha256(out_file.read_bytes()).hexdigest()
    return f"{digest}  {filename}\n"


def main() -> None:
    DIST.mkdir(parents=True, exist_ok=True)
    version = validate_manifest()

    # 1. 完整源码 + 安装包（解压后运行 install.ps1 即可）
    full_map = {rel: rel for rel in REPO_FILES}
    for rel in PLUGIN_FILES:
        full_path = f"{PLUGIN_REL}/{rel}"
        full_map[full_path] = full_path

    # 2. Antigravity 纯插件标准包（顶层即 plugin.json，解压到 ~/.gemini/config/plugins/project-view/ 或 agy plugin install 直接可用）
    plugin_only_map = {rel: f"{PLUGIN_REL}/{rel}" for rel in PLUGIN_FILES}
    plugin_only_map["LICENSE"] = "LICENSE"

    sums = ""
    sums += build_zip(f"antigravity-project-view-{version}.zip", full_map)
    sums += build_zip(f"project-view-{version}.zip", plugin_only_map)
    (DIST / "SHA256SUMS.txt").write_bytes(sums.encode("ascii"))
    print(sums, end="")


if __name__ == "__main__":
    main()
