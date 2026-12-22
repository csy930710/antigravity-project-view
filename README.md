# Antigravity 项目视图插件 (`project-view`)

在 Antigravity 左侧点击 **项目视图**，按项目聚合浏览本地项目与历史对话。基于零依赖 Python 3 标准库与原生 HTML/CSS/JS 构建，遵循 Antigravity MCP Apps（SEP-1865 + `com.google.antigravity/ui`）规范。

## 功能特性

- **左侧全局入口**：通过 `global` 入口全宽打开，同时支持在右侧辅助面板（`aux_pane`）呼出。
- **按项目聚合展示对话**：自动解析 `~/.gemini/config/projects/*.json`（兼容本地目录与 Git 仓库，过滤内部 Sidecar 虚拟项目）与 `~/.gemini/antigravity/conversation_summaries.db`（过滤子代理会话，自动合并 `annotations/*.pbtxt` 标题）。
- **卡片 / 列表视图切换**：卡片展示项目路径、对话数与最近 3 条对话预览；列表紧凑浏览，支持一键切换。
- **实时搜索（`Ctrl + K`）**：按项目名称、本地目录路径、对话标题与摘要实时过滤。
- **插件内项目管理**：项目置顶/取消置顶、拖拽手动排序及按名称/最近更新排序，一键打开本地项目文件夹。
- **对话管理与快捷继续**：支持对话置顶、重命名（自定义别名，可恢复原标题）、归档/取消归档（右上角可切“显示已归档”）；点击对话查看完整摘要，支持一键复制标题（配合 `Ctrl + K` 快速切回原对话）或通过 `antigravity://open?prompt=...` 预填上下文发起新对话。
- **宿主主题自适应**：自动同步 Antigravity 明暗主题及宿主 CSS 变量。

> **说明**：所有置顶、项目排序、对话别名与归档状态保存在插件专属的 `${PLUGIN_DATA}/prefs.json`，不篡改 Antigravity 内部文件。

## 安装与更新（Windows）

需要 Python 3.10+。在 PowerShell 中克隆仓库并运行安装脚本：

```powershell
git clone https://github.com/csy930710/antigravity-project-view.git
Set-Location antigravity-project-view
.\install.ps1
```

脚本会将插件复制到 `%USERPROFILE%\.gemini\config\plugins\project-view`；如当前在 Antigravity 终端内运行，会自动触发刷新 MCP 服务。

首次安装或更新后端代码后，如左侧尚未出现最新状态，可在 **Plugins > Installed > project-view** 重启 MCP 服务，或重新打开项目视图页面。

## 运行测试

```powershell
python -m unittest discover -s tests -v
```

## 许可证

本项目基于 [MIT License](LICENSE) 开源发布。
