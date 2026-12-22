# Antigravity 项目视图 · Antigravity Project View

在 Windows 版 Antigravity 左侧点击 **项目视图**，在主内容区按项目聚合浏览本地项目与历史对话，支持**点击对话一键跳转**、**新建/编辑项目与本地文件夹**、卡片/列表切换、`Ctrl + K` 实时搜索、项目置顶与拖拽排序、打开本地目录以及对话置顶、重命名与归档。

**[下载安装包](https://github.com/csy930710/antigravity-project-view/releases/latest) · [安装与更新说明](INSTALL.md) · [MIT](LICENSE)**

![使用示例数据展示 Antigravity 项目视图，左侧有置顶项目、所有项目与最近对话，右侧是项目卡片](docs/preview.png)

> 这是基于 Antigravity MCP Apps（SEP-1865 + `com.google.antigravity/ui`）规范开发的社区插件。界面在 Antigravity 内原生运行并自动跟随浅色/深色主题。项目配置保存至 `%USERPROFILE%\.gemini\config\projects\<id>.json`（编辑时无损保留原有权限与设置）；视图偏好（项目置顶/排序、对话置顶/别名/归档）独立保存在插件专属数据目录，不修改 `config.json` 或内部对话数据库。

## 让 AI 帮你安装

在 **Windows 版 Antigravity 的本地对话** 中直接发送下面这段话（需已安装 Python 3.10+）：

```text
请帮我安装 https://github.com/csy930710/antigravity-project-view 的稳定版本 v1.1.0。
先查看 README.md 和 INSTALL.md，并检查本机 Windows 与 Python 3.10+ 环境。
将仓库克隆到用户目录下独立的 antigravity-project-view 文件夹（不要覆盖已有项目），或下载最新 Release 的安装包。
检查 install.ps1 后执行安装，并运行 python -m unittest discover -s tests -v 验证。
不要关闭 Antigravity，安装完成后告诉我如何打开「项目视图」。
```

安装完成后，在 Antigravity 左侧点击 **项目视图**（或在 **Plugins > Installed** 中查看 `project-view`，如左侧入口未立即出现可重启一次 Antigravity 桌面端）。

## 手动安装

当前版本在 Windows + Python 3.13 上验证，运行插件无需 Node.js、第三方 Python 包或 API Key。提供以下三种方式（任选其一）：

### 方式一：下载标准单插件包（最简，免脚本、免 Git）

Antigravity 插件标准格式为顶层包含 `plugin.json` 和 `mcp_config.json` 的自包含目录。

1. 前往 [Releases](https://github.com/csy930710/antigravity-project-view/releases/latest) 下载 **`project-view-1.1.0.zip`**。
2. 将压缩包内全部文件解压到：
   ```text
   %USERPROFILE%\.gemini\config\plugins\project-view\
   ```
   确保 `plugin.json` 与 `mcp_config.json` 位于该目录的第一层。
3. 如本机装有 Antigravity CLI，也可对解压目录执行 `agy plugin install <解压目录>`。

### 方式二：下载完整安装包并运行脚本（免 Git）

1. 前往 [Releases](https://github.com/csy930710/antigravity-project-view/releases/latest) 下载 **`antigravity-project-view-1.1.0.zip`** 并解压。
2. 在解压后的根目录打开 PowerShell 运行：
   ```powershell
   .\install.ps1
   ```

### 方式三：使用 Git 克隆安装

```powershell
git clone --depth 1 --branch v1.1.0 https://github.com/csy930710/antigravity-project-view.git
Set-Location antigravity-project-view
.\install.ps1
```

详细校验、更新与卸载步骤请参阅 [安装与更新说明 (INSTALL.md)](INSTALL.md)。

## 功能一览

| 功能 | 说明 |
| --- | --- |
| **点击对话一键跳转** | 点击对话自动切回 Antigravity 主窗口并联动 `Ctrl + K` 定位原生标题；标题唯一时自动回车直达对话，存在重名对话时停在搜索列表供确认 |
| **新建 / 编辑项目与文件夹** | 支持弹出 Windows 原生目录选择器添加已有目录、自选父目录创建本地新文件夹、配置多目录项目并原子保存至 Antigravity 项目配置目录（自动识别已有 Git 仓库分支，编辑时无损保留项目权限与设置） |
| **左侧全局入口 & 侧栏面板** | 支持通过左侧 **项目视图**（`global`）全宽打开，也支持在对话右侧辅助面板（`aux_pane`）呼出 |
| **按项目聚合浏览对话** | 自动解析 `~/.gemini/config/projects/*.json`（过滤内部 Sidecar 虚拟项目）与主对话索引（自动过滤子代理对话），未归属项目的对话归入“独立对话” |
| **卡片 / 列表视图切换** | 卡片视图直观展示项目路径、对话数与最近 3 条对话预览；列表视图紧凑高密度，点击进入项目详情 |
| **实时搜索（`Ctrl + K`）** | 按项目名、目录路径、对话标题与摘要实时过滤 |
| **项目置顶与拖拽排序** | 支持图钉置顶、侧栏/卡片/列表拖拽手动排序，或按最近更新 / 名称排序 |
| **打开本地项目文件夹** | 一键用 Windows 资源管理器打开对应项目目录 |
| **对话置顶 / 重命名 / 归档** | 支持置顶对话、设置自定义显示别名（可随时恢复原生标题）及归档/取消归档；点行内 `i` 图标可查看完整摘要、复制标题或发起关联新对话 |
| **宿主明暗主题自适应** | 自动读取 Antigravity 宿主主题与 CSS 变量，浅色/深色无缝融合 |

> 页面可见时每 5 秒自动检查本地索引变化。

## 数据与隐私

- **只读对话索引**：仅只读读取 `%USERPROFILE%\.gemini\antigravity\conversation_summaries.db` 与 `annotations\*.pbtxt`，绝不修改 Antigravity 内部对话数据库或 `config.json`。
- **标准项目配置**：新建或编辑项目时仅原子读写 `%USERPROFILE%\.gemini\config\projects\<uuid>.json`，编辑已有项目时完整保留原权限与设置字段。
- **独立持久化**：项目置顶/排序、对话置顶/别名/归档及视图布局偏好均保存在 Antigravity 分配的 `${PLUGIN_DATA}\prefs.json` 中。
- **零联网外传**：纯本地 Python 标准库 stdio 服务，无外网请求、无遥测统计、不监听本地网络端口。

## 开发与打包

```powershell
# 运行单元测试
python -m unittest discover -s tests -v

# 用虚拟示例数据重新生成界面预览图 (docs/preview.png)
python tools/render_preview.py

# 构建 Release 压缩包与 SHA256SUMS.txt（输出到 dist/）
python tools/package.py
```

本项目基于 [MIT 许可证](LICENSE) 发布。
