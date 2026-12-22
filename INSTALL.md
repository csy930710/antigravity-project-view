# 安装、更新与卸载指南

适用于 Windows 本地 Antigravity 桌面端（支持 MCP Apps `global` 入口）。

## 1. 环境要求

在 PowerShell 中运行以下命令确认 Python 环境可用：

```powershell
python --version
python -c "import sqlite3, sys; print(sys.executable)"
```

- 需要 **Python 3.10+**，且 `python` 命令在系统 `PATH` 中可见（不需要安装任何第三方 Python 依赖包）。
- 如果使用 Git 方式安装，需具备可用的 `git` 命令；使用 ZIP 安装包则**无需 Git**。

## 2. 发布包格式说明

Antigravity 插件的官方标准格式是**自包含插件目录**（顶层包含 `plugin.json`、`mcp_config.json`、`README.md`、`assets/logo.svg` 及服务端文件），放入 `%USERPROFILE%\.gemini\config\plugins\<插件目录>\` 即可被自动发现。

每次在 [Releases](https://github.com/csy930710/antigravity-project-view/releases) 提供两份压缩包与 `SHA256SUMS.txt`：

| 发行文件 | 适用场景 | 安装操作 |
| --- | --- | --- |
| `project-view-<版本>.zip` | **标准单插件包**（最简、免跑脚本，也可交给 `agy plugin install`） | 直接解压到 `%USERPROFILE%\.gemini\config\plugins\project-view\` |
| `antigravity-project-view-<版本>.zip` | **完整安装包**（含 `install.ps1`、文档与单元测试） | 解压后在根目录运行 `.\install.ps1` |
| `SHA256SUMS.txt` | 完整性校验 | 通过 `Get-FileHash <文件名> -Algorithm SHA256` 核对哈希 |

## 3. 安装步骤

### 方式 A：标准单插件包直装（无需脚本）

1. 下载 `project-view-1.0.0.zip`。
2. 在 PowerShell 中解压到 Antigravity 全局插件目录：
   ```powershell
   $dest = Join-Path $env:USERPROFILE '.gemini\config\plugins\project-view'
   New-Item -ItemType Directory -Force -Path $dest | Out-Null
   Expand-Archive -Path .\project-view-1.0.0.zip -DestinationPath $dest -Force
   ```
3. 确认 `%USERPROFILE%\.gemini\config\plugins\project-view\plugin.json` 位于第一层。
4. 如果已安装 Antigravity CLI（`agy`），也可直接运行：
   ```powershell
   agy plugin validate --strict "$env:USERPROFILE\.gemini\config\plugins\project-view"
   ```

### 方式 B：完整 ZIP 或 Git 克隆 + 安装脚本

```powershell
# Git 方式（ZIP 用户直接进入解压目录跳过前两行）
git clone --depth 1 --branch v1.0.0 https://github.com/csy930710/antigravity-project-view.git
Set-Location .\antigravity-project-view

# 安装到 %USERPROFILE%\.gemini\config\plugins\project-view
.\install.ps1
```

如果脚本在 Antigravity 内置终端运行，会自动通知语言服务刷新 `project-view_project-view` MCP 服务；在外部 PowerShell 运行后，打开或重启一次 Antigravity 即可加载。

## 4. 校验与打开

1. 打开 Antigravity 桌面端，在左侧边栏点击 **项目视图**（或在 **Plugins > Installed** 确认 `project-view` 处于启用状态）。
2. 如首次安装后左侧尚未显示入口，完全退出并重新打开一次 Antigravity 桌面端即可刷新 UI 缓存。
3. 在完整源码目录下可运行测试确认本地环境健康：
   ```powershell
   python -m unittest discover -s tests -v
   ```

## 5. 更新与卸载

- **更新**：
  - 使用安装脚本的用户：拉取新版本代码（或解压新版 ZIP）后重新运行 `.\install.ps1`，然后在 **Plugins > Installed > project-view** 重启 MCP 服务（或重启 Antigravity）。
  - 使用标准单插件包的用户：覆盖解压到 `%USERPROFILE%\.gemini\config\plugins\project-view\` 后重启 MCP 服务。
  - 更新不会丢失已保存的项目置顶、排序、对话别名和归档偏好（数据存放在独立的 `${PLUGIN_DATA}` 目录）。
- **卸载**：
  - 在 Antigravity 的 **Plugins > Installed** 中找到 **项目视图** 执行卸载，或直接删除目录 `%USERPROFILE%\.gemini\config\plugins\project-view\`。
  - 如需一并清理插件保存的个人视图偏好，可手动删除 `%USERPROFILE%\.gemini\antigravity\plugin_data\project-view`（若存在）。
