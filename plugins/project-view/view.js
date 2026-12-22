(() => {
  const $ = (s) => document.querySelector(s);
  const appEl = $("#app");
  const navEl = $("#nav");
  const crumbEl = $("#crumb");
  const toolbarEl = $("#toolbar");
  const contentEl = $("#content");
  const searchInput = $("#searchInput");
  const statusDot = $("#statusDot");
  const statusText = $("#statusText");
  const toastEl = $("#toast");
  const convDialog = $("#convDialog");
  const renameDialog = $("#renameDialog");
  const renameForm = $("#renameForm");
  const renameInput = $("#renameInput");
  const renameOriginHint = $("#renameOriginHint");
  const renameResetBtn = $("#renameResetBtn");
  const projectDialog = $("#projectDialog");
  const projectForm = $("#projectForm");
  const projectDialogTitle = $("#projectDialogTitle");
  const projectNameInput = $("#projectNameInput");
  const projectRootsList = $("#projectRootsList");
  const newFolderBox = $("#newFolderBox");
  const newFolderParent = $("#newFolderParent");
  const newFolderName = $("#newFolderName");
  const saveProjectBtn = $("#saveProjectBtn");

  const ICONS = {
    panel: "M3 5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2ZM9 3v18",
    search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6",
    pin: "m14 3 7 7-3 1-4 5-.2 3L5 10l3-.2 5-4ZM9.5 14.5 3 21",
    projects: "M3 7V5a1 1 0 0 1 1-1h6l2 3h8a1 1 0 0 1 1 1v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2ZM3 10h18",
    recent: "M3 4v5h5M3.5 9A9 9 0 1 1 4 17M12 7v5l3 2",
    chat: "M21 11.5a9 8.5 0 0 1-12 8L4 21l1-4a9 8.5 0 1 1 16-5.5Z",
    down: "m6 9 6 6 6-6",
    right: "m9 6 6 6-6 6",
    back: "m15 18-6-6 6-6",
    grid: "M4 4h6v6H4ZM14 4h6v6h-6ZM4 14h6v6H4ZM14 14h6v6h-6Z",
    list: "M8 6h13M8 12h13M8 18h13M3 6h1M3 12h1M3 18h1",
    refresh: "M20 10a8 8 0 0 0-14-4L3 9m0-5v5h5M4 14a8 8 0 0 0 14 4l3-3m0 5v-5h-5",
    folderOpen: "M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v1H3V7Zm0 3h18l-1.5 7.5A2 2 0 0 1 17.5 19h-11a2 2 0 0 1-2-1.5L3 10Z",
    edit: "M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z",
    archive: "M3 5h18v4H3ZM5 9v10a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V9M10 13h4",
    copy: "M9 9h10v10H9ZM5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1",
    launch: "M7 17 18 6M7 6h11v11",
    close: "M6 6l12 12M18 6 6 18",
    inbox: "M4 4h16v12l-3 4H7l-3-4V4Zm0 10h4l2 2h4l2-2h4",
    plus: "M12 5v14M5 12h14",
    info: "M12 16v-4M12 8h.01M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z",
    trash: "M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14",
  };

  const FOLDER_COLORS = ["#6377eb", "#3b9ae1", "#2fa891", "#e59a3c", "#8e6ee2", "#548cd8", "#d9756a"];

  const iconSvg = (name) =>
    `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${ICONS[name] || ""}"/></svg>`;

  const folderSvg = (seedName) => {
    let h = 0;
    for (const ch of String(seedName || "")) h = (h * 31 + ch.charCodeAt(0)) % 65536;
    const color = FOLDER_COLORS[h % FOLDER_COLORS.length];
    return `<svg class="folder-icon" viewBox="0 0 40 34" fill="${color}" aria-hidden="true"><path d="M1 7Q1 3 5 3H15L20 8H35Q38 8 38 12V27Q38 31 34 31H5Q1 31 1 27Z"/><path fill="#fff" opacity=".76" d="M4 11H35V25H4Z"/><path d="M1 15Q1 12.5 4 12.5H36Q39 12.5 39 15L38 28Q38 31 34 31H5Q2 31 2 28Z"/><path fill="#fff" opacity=".18" d="M1 15Q1 12.5 4 12.5H36Q39 12.5 39 15L38 28Q38 31 34 31H5Q2 31 2 28Z"/></svg>`;
  };

  const esc = (v) =>
    String(v ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");

  document.querySelectorAll("[data-icon]").forEach((el) => {
    el.innerHTML = iconSvg(el.dataset.icon);
  });

  function defaultPrefs() {
    return {
      layout: "grid",
      showArchived: false,
      fold: { pinned: false, projects: false, recent: false },
      sort: { pinned: "manual", projects: "recent", recent: "recent" },
      pinnedProjects: [],
      projectOrder: [],
      pinnedConversations: [],
      archivedConversations: [],
      conversationAliases: {},
    };
  }

  let seq = 0;
  const pending = new Map();
  let ready = false;
  let data = null;
  let prefs = defaultPrefs();
  let projectsById = new Map();
  let convsById = new Map();
  let convsByProject = new Map();

  let activePage = "projects"; // "pinned" | "projects" | "recent" | "standalone"
  let activeProjectId = null;
  let query = "";
  let busy = false;
  let jumping = false;
  let savingChain = Promise.resolve();
  let snapshotSig = "";
  let toastTimer = null;
  let renamingConvId = null;
  let dragState = null;

  // 新建/编辑项目表单状态
  let editingProjectId = null;
  let editingRoots = []; // [{ path, branch }]

  function showToast(msg) {
    clearTimeout(toastTimer);
    toastEl.textContent = msg;
    toastEl.hidden = false;
    toastTimer = setTimeout(() => {
      toastEl.hidden = true;
    }, 2800);
  }

  function applyHostContext(ctx) {
    if (!ctx) return;
    if (ctx.theme) {
      document.documentElement.dataset.theme = ctx.theme;
      document.documentElement.style.colorScheme = ctx.theme;
    }
    const vars = ctx.styles?.variables;
    if (vars && typeof vars === "object") {
      for (const [k, v] of Object.entries(vars)) {
        if (typeof v === "string") {
          document.documentElement.style.setProperty(k, v);
        }
      }
    }
  }

  function rpcRequest(method, params = {}, timeoutMs = 10000) {
    return new Promise((resolve, reject) => {
      const id = ++seq;
      const timer = setTimeout(() => {
        pending.delete(id);
        reject(new Error(`本地服务响应超时 (${method})`));
      }, timeoutMs);
      pending.set(id, (msg) => {
        clearTimeout(timer);
        pending.delete(id);
        if (msg.error) {
          reject(new Error(msg.error.message || "RPC 请求失败"));
        } else {
          resolve(msg.result);
        }
      });
      window.parent.postMessage({ jsonrpc: "2.0", id, method, params }, "*");
    });
  }

  function rpcNotify(method, params = {}) {
    window.parent.postMessage({ jsonrpc: "2.0", method, params }, "*");
  }

  async function callTool(name, args = {}, timeoutMs = 10000) {
    if (!ready) throw new Error("MCP App 尚未初始化完成");
    const res = await rpcRequest("tools/call", { name, arguments: args }, timeoutMs);
    if (res?.isError) {
      throw new Error(res.content?.[0]?.text || `工具调用失败: ${name}`);
    }
    return res?.structuredContent;
  }

  window.addEventListener("message", (event) => {
    if (event.source !== window.parent) return;
    const msg = event.data;
    if (!msg || msg.jsonrpc !== "2.0") return;

    if (msg.id != null && !msg.method) {
      const fn = pending.get(msg.id);
      if (fn) fn(msg);
      return;
    }

    if (msg.method === "ping" && msg.id != null) {
      window.parent.postMessage({ jsonrpc: "2.0", id: msg.id, result: {} }, "*");
      return;
    }

    if (msg.method === "ui/notifications/host-context-changed") {
      applyHostContext(msg.params);
      return;
    }

    if (msg.method === "ui/notifications/tool-result") {
      const sc = msg.params?.structuredContent;
      if (sc && Array.isArray(sc.projects) && !data) {
        ingestSnapshot(sc);
      }
    }
  });

  function formatTime(ms) {
    if (!ms) return "暂无记录";
    const diffMin = Math.floor((Date.now() - ms) / 60000);
    if (diffMin < 1) return "刚刚";
    if (diffMin < 60) return `${diffMin} 分钟前`;
    if (diffMin < 1440) return `${Math.floor(diffMin / 60)} 小时前`;
    if (diffMin < 10080) return `${Math.floor(diffMin / 1440)} 天前`;
    const d = new Date(ms);
    const sameYear = d.getFullYear() === new Date().getFullYear();
    return d.toLocaleDateString("zh-CN", {
      month: "short",
      day: "numeric",
      ...(sameYear ? {} : { year: "numeric" }),
    });
  }

  function formatFullTime(ms) {
    if (!ms) return "未知";
    return new Date(ms).toLocaleString("zh-CN", { hour12: false });
  }

  function folderBaseName(fullPath) {
    const clean = String(fullPath || "").replace(/[\\/]+$/, "");
    const parts = clean.split(/[\\/]/);
    return parts[parts.length - 1] || "";
  }

  function ingestSnapshot(snap) {
    snapshotSig = JSON.stringify([snap.projects, snap.conversations, snap.prefs, snap.meta?.syncMode]);
    data = snap;
    prefs = { ...defaultPrefs(), ...(snap.prefs || {}) };
    prefs.fold = { ...defaultPrefs().fold, ...(prefs.fold || {}) };
    prefs.sort = { ...defaultPrefs().sort, ...(prefs.sort || {}) };

    projectsById = new Map(snap.projects.map((p) => [p.id, p]));
    convsById = new Map(snap.conversations.map((c) => [c.id, c]));
    convsByProject = new Map();

    for (const c of snap.conversations) {
      const key = c.projectId || "__standalone__";
      if (!convsByProject.has(key)) convsByProject.set(key, []);
      convsByProject.get(key).push(c);
    }

    if (activeProjectId && !projectsById.has(activeProjectId)) {
      activeProjectId = null;
    }

    const isLive = snap.meta?.syncMode === "live";
    statusDot.className = "status-dot " + (isLive ? "" : "local");
    statusText.textContent = isLive ? "已连接 Antigravity 服务" : "本地索引 · 视图偏好独立保存";
    statusText.title = isLive
      ? "实时读写同步 ConversationService"
      : "只读读取本地索引；新建/编辑项目直接落盘，视图置顶与排序独立保存";

    render();
  }

  function visibleConversations(list) {
    return prefs.showArchived ? list : list.filter((c) => !c.archived);
  }

  function sortConversations(list) {
    const mode = prefs.sort.recent || "recent";
    return [...list].sort((a, b) => {
      if (a.pinned !== b.pinned) return a.pinned ? -1 : 1;
      if (mode === "name") return a.title.localeCompare(b.title, "zh-CN");
      return (b.updatedMs || 0) - (a.updatedMs || 0);
    });
  }

  function sortProjects(list, sectionKey) {
    const mode = prefs.sort[sectionKey] || "recent";
    if (mode === "name") {
      return [...list].sort((a, b) => a.name.localeCompare(b.name, "zh-CN"));
    }
    if (mode === "recent") {
      return [...list].sort((a, b) => (b.updatedMs || 0) - (a.updatedMs || 0));
    }
    const orderList = sectionKey === "pinned" ? prefs.pinnedProjects : prefs.projectOrder;
    const rank = new Map(orderList.map((id, idx) => [id, idx]));
    return [...list].sort((a, b) => {
      const ra = rank.has(a.id) ? rank.get(a.id) : 1e9;
      const rb = rank.has(b.id) ? rank.get(b.id) : 1e9;
      if (ra !== rb) return ra - rb;
      return (b.updatedMs || 0) - (a.updatedMs || 0);
    });
  }

  function matchesQuery(text) {
    if (!query) return true;
    return String(text || "").toLowerCase().includes(query);
  }

  function projectMatches(proj) {
    if (!query) return true;
    if (matchesQuery(proj.name)) return true;
    if ((proj.roots || []).some((r) => matchesQuery(r))) return true;
    const chats = visibleConversations(convsByProject.get(proj.id) || []);
    return chats.some((c) => convMatches(c));
  }

  function convMatches(conv) {
    if (!query) return true;
    const proj = conv.projectId ? projectsById.get(conv.projectId) : null;
    return (
      matchesQuery(conv.title) ||
      matchesQuery(conv.nativeTitle) ||
      matchesQuery(conv.summary) ||
      matchesQuery(proj?.name) ||
      (proj?.roots || []).some((r) => matchesQuery(r))
    );
  }

  function getPartitionedProjects() {
    const pinSet = new Set(prefs.pinnedProjects);
    const all = (data?.projects || []).filter(projectMatches);
    const pinned = sortProjects(
      all.filter((p) => pinSet.has(p.id)),
      "pinned"
    );
    const unpinned = sortProjects(
      all.filter((p) => !pinSet.has(p.id)),
      "projects"
    );
    return { pinned, unpinned, allSorted: [...pinned, ...unpinned], pinSet };
  }

  function persistPrefs() {
    const payload = structuredClone(prefs);
    savingChain = savingChain
      .then(() => callTool("save_prefs", { prefs: payload }))
      .catch((err) => showToast(`保存偏好失败：${err.message}`));
    return savingChain;
  }

  function toggleProjectPin(projectId) {
    const list = prefs.pinnedProjects.filter((id) => id !== projectId);
    const wasPinned = list.length !== prefs.pinnedProjects.length;
    if (!wasPinned) {
      list.unshift(projectId);
    }
    prefs.pinnedProjects = list;
    render();
    persistPrefs();
    showToast(wasPinned ? "已取消项目置顶" : "已置顶项目");
  }

  function reorderProject(sectionKey, draggedId, targetId) {
    if (!draggedId || !targetId || draggedId === targetId) return;
    const { pinned, unpinned } = getPartitionedProjects();
    const pool = sectionKey === "pinned" ? pinned : unpinned;
    const ids = pool.map((p) => p.id);
    const from = ids.indexOf(draggedId);
    const to = ids.indexOf(targetId);
    if (from === -1 || to === -1) return;
    ids.splice(from, 1);
    ids.splice(to, 0, draggedId);

    if (sectionKey === "pinned") {
      const rest = prefs.pinnedProjects.filter((id) => !ids.includes(id));
      prefs.pinnedProjects = [...ids, ...rest];
      prefs.sort.pinned = "manual";
    } else {
      const rest = prefs.projectOrder.filter((id) => !ids.includes(id));
      prefs.projectOrder = [...ids, ...rest];
      prefs.sort.projects = "manual";
    }
    render();
    persistPrefs();
    showToast("已更新项目手动排序");
  }

  async function jumpToConversation(conversationId) {
    if (jumping) return;
    const conv = convsById.get(conversationId);
    if (!conv) return;
    jumping = true;
    showToast(`正在跳转到「${conv.title}」…`);
    try {
      const res = await callTool("jump_to_conversation", { conversationId }, 15000);
      if (convDialog.open) convDialog.close();
      if (res && !res.autoEntered) {
        showToast(`存在 ${res.matchCount} 条相似标题对话，已打开搜索框请确认回车`);
      }
    } catch (err) {
      showToast(`跳转失败：${err.message}`);
    } finally {
      setTimeout(() => {
        jumping = false;
      }, 1800);
    }
  }

  async function updateConversation(conversationId, patch, toastMsg) {
    try {
      const snap = await callTool("update_conversation", { conversationId, ...patch });
      if (snap && Array.isArray(snap.projects)) {
        ingestSnapshot(snap);
      }
      if (convDialog.open && convDialog.dataset.convId === conversationId) {
        openConvDetail(conversationId);
      }
      if (toastMsg) showToast(toastMsg);
    } catch (err) {
      showToast(`更新失败：${err.message}`);
    }
  }

  async function copyToClipboard(text, successMsg) {
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      showToast(successMsg);
      return;
    } catch {
      // iframe 剪贴板权限受限时自动回退到后端系统剪贴板
    }
    try {
      await callTool("copy_text", { text });
      showToast(successMsg);
    } catch (err) {
      showToast(`复制失败：${err.message}`);
    }
  }

  // ======================== 项目配置弹窗 ========================

  function renderProjectRoots() {
    if (!editingRoots.length) {
      projectRootsList.innerHTML =
        '<div class="roots-empty">尚未添加本地文件夹，请点击上方「选择已有目录」或「新建本地文件夹」。</div>';
      return;
    }
    projectRootsList.innerHTML = editingRoots
      .map(
        (item, idx) => `
        <div class="root-item">
          <span class="root-item-path clip" title="${esc(item.path)}">${esc(item.path)}</span>
          ${item.branch ? `<span class="branch-tag">git: ${esc(item.branch)}</span>` : ""}
          <button type="button" class="icon-btn" data-action="remove-editing-root" data-index="${idx}" title="移除该目录">
            ${iconSvg("trash")}
          </button>
        </div>
      `
      )
      .join("");
  }

  function addRootToEditor(path, branch = "") {
    if (!path) return;
    const norm = path.toLowerCase().replace(/[\\/]+$/, "");
    if (editingRoots.some((r) => r.path.toLowerCase().replace(/[\\/]+$/, "") === norm)) {
      showToast("该文件夹已在关联列表中");
      return;
    }
    editingRoots.push({ path, branch });
    if (!projectNameInput.value.trim()) {
      projectNameInput.value = folderBaseName(path);
    }
    renderProjectRoots();
  }

  function openProjectModal(projectId = null) {
    editingProjectId = projectId;
    newFolderBox.hidden = true;
    newFolderParent.value = "";
    newFolderName.value = "";

    if (projectId) {
      const proj = projectsById.get(projectId);
      if (!proj) return;
      projectDialogTitle.textContent = "编辑项目";
      projectNameInput.value = proj.name;
      editingRoots = (proj.roots || []).map((r, i) => ({
        path: r,
        branch: i === 0 ? proj.defaultBranch || "" : "",
      }));
    } else {
      projectDialogTitle.textContent = "新建项目";
      projectNameInput.value = "";
      editingRoots = [];
    }

    renderProjectRoots();
    projectDialog.showModal();
    setTimeout(() => projectNameInput.focus(), 20);
  }

  // ======================== 主视图渲染 ========================

  function renderNav() {
    const { pinned, unpinned, pinSet } = getPartitionedProjects();
    const recentConvs = sortConversations(
      visibleConversations(data.conversations).filter(convMatches)
    ).slice(0, 12);
    const standaloneCount = visibleConversations(convsByProject.get("__standalone__") || []).filter(
      convMatches
    ).length;

    const renderProjRow = (p, sectionKey) => `
      <div class="nav-row ${activeProjectId === p.id ? "selected" : ""}"
           draggable="true"
           data-drag-section="${sectionKey}"
           data-drag-id="${esc(p.id)}"
           data-action="open-project"
           data-project-id="${esc(p.id)}">
        <span class="row-title clip">${esc(p.name)}</span>
        <span class="row-meta">${visibleConversations(convsByProject.get(p.id) || []).length}</span>
        <button class="icon-btn mini-pin ${pinSet.has(p.id) ? "pinned" : ""}"
                data-action="pin-project"
                data-project-id="${esc(p.id)}"
                title="${pinSet.has(p.id) ? "取消置顶" : "置顶项目"}">${iconSvg("pin")}</button>
      </div>
    `;

    navEl.innerHTML = `
      <section class="nav-section">
        <div class="nav-head ${!activeProjectId && activePage === "pinned" ? "active" : ""}">
          <button class="icon-btn fold-btn" data-action="fold" data-section="pinned" title="折叠或展开">
            ${iconSvg(prefs.fold.pinned ? "right" : "down")}
          </button>
          <button class="nav-label" data-action="switch-page" data-page="pinned">
            ${iconSvg("pin")}<span class="clip">置顶项目</span>
          </button>
          <span class="count-pill">${pinned.length}</span>
        </div>
        ${
          prefs.fold.pinned
            ? ""
            : `<div class="nav-items">${
                pinned.map((p) => renderProjRow(p, "pinned")).join("") ||
                '<div class="nav-row" style="cursor:default;opacity:.6">暂无置顶项目</div>'
              }</div>`
        }
      </section>

      <section class="nav-section">
        <div class="nav-head ${!activeProjectId && activePage === "projects" ? "active" : ""}">
          <button class="icon-btn fold-btn" data-action="fold" data-section="projects" title="折叠或展开">
            ${iconSvg(prefs.fold.projects ? "right" : "down")}
          </button>
          <button class="nav-label" data-action="switch-page" data-page="projects">
            ${iconSvg("projects")}<span class="clip">所有项目</span>
          </button>
          <span class="count-pill">${pinned.length + unpinned.length}</span>
        </div>
        ${
          prefs.fold.projects
            ? ""
            : `<div class="nav-items">${
                unpinned.map((p) => renderProjRow(p, "projects")).join("") ||
                (pinned.length
                  ? '<div class="nav-row" style="cursor:default;opacity:.6">其余项目均已置顶</div>'
                  : '<div class="nav-row" style="cursor:default;opacity:.6">暂无匹配项目</div>')
              }</div>`
        }
      </section>

      <section class="nav-section">
        <div class="nav-head ${!activeProjectId && activePage === "recent" ? "active" : ""}">
          <button class="icon-btn fold-btn" data-action="fold" data-section="recent" title="折叠或展开">
            ${iconSvg(prefs.fold.recent ? "right" : "down")}
          </button>
          <button class="nav-label" data-action="switch-page" data-page="recent">
            ${iconSvg("recent")}<span class="clip">最近对话</span>
          </button>
          <span class="count-pill">${visibleConversations(data.conversations).filter(convMatches).length}</span>
        </div>
        ${
          prefs.fold.recent
            ? ""
            : `<div class="nav-items">${
                recentConvs
                  .map(
                    (c) => `
                    <div class="nav-row" data-action="jump-conv" data-conv-id="${esc(c.id)}" title="点击一键跳转到对话：${esc(c.title)}">
                      <span class="run-dot ${c.runState === "running" ? "running" : ""}"></span>
                      <span class="row-title clip">${esc(c.title)}</span>
                      <span class="row-meta">${formatTime(c.updatedMs)}</span>
                    </div>
                  `
                  )
                  .join("") || '<div class="nav-row" style="cursor:default;opacity:.6">暂无匹配对话</div>'
              }</div>`
        }
      </section>

      ${
        standaloneCount > 0 || activePage === "standalone"
          ? `
        <section class="nav-section">
          <div class="nav-head ${!activeProjectId && activePage === "standalone" ? "active" : ""}">
            <button class="nav-label" style="padding-left:24px" data-action="switch-page" data-page="standalone">
              ${iconSvg("inbox")}<span class="clip">独立对话（未归属项目）</span>
            </button>
            <span class="count-pill">${standaloneCount}</span>
          </div>
        </section>
      `
          : ""
      }
    `;
  }

  function renderHeader() {
    const archivedTotal = (data?.conversations || []).filter((c) => c.archived).length;
    if (activeProjectId) {
      const proj = projectsById.get(activeProjectId);
      crumbEl.innerHTML = `
        <button class="crumb-btn" data-action="back-projects">${iconSvg("back")}所有项目</button>
        <span class="crumb-sep">/</span>
        <span class="clip">${esc(proj?.name || "项目详情")}</span>
      `;
    } else {
      const titles = {
        pinned: "置顶项目",
        projects: "所有项目",
        recent: "最近对话",
        standalone: "独立对话（未归属项目）",
      };
      crumbEl.innerHTML = `<span class="clip">${titles[activePage] || "所有项目"}</span>`;
    }

    const isProjectBoard = !activeProjectId && (activePage === "projects" || activePage === "pinned");
    const sortTarget =
      activeProjectId || activePage === "recent" || activePage === "standalone"
        ? "recent"
        : activePage;
    const currentSort = prefs.sort[sortTarget] || "recent";

    toolbarEl.innerHTML = `
      <select class="select-pill" id="sortSelect" data-sort-target="${sortTarget}" aria-label="排序方式">
        <option value="recent" ${currentSort === "recent" ? "selected" : ""}>按最近更新</option>
        <option value="name" ${currentSort === "name" ? "selected" : ""}>按名称排序</option>
        ${
          isProjectBoard
            ? `<option value="manual" ${currentSort === "manual" ? "selected" : ""}>手动拖拽排序</option>`
            : ""
        }
      </select>

      ${
        isProjectBoard
          ? `
        <div class="seg" role="group" aria-label="视图布局">
          <button class="${prefs.layout === "grid" ? "active" : ""}" data-action="set-layout" data-layout="grid" title="卡片视图">
            ${iconSvg("grid")}卡片
          </button>
          <button class="${prefs.layout === "list" ? "active" : ""}" data-action="set-layout" data-layout="list" title="列表视图">
            ${iconSvg("list")}列表
          </button>
        </div>
      `
          : ""
      }

      <button class="btn ${prefs.showArchived ? "active-toggle" : ""}" data-action="toggle-archived" title="切换显示已归档对话">
        ${iconSvg("archive")}已归档 (${archivedTotal})
      </button>

      <button class="btn primary" data-action="new-project" title="新建本地项目与文件夹">
        ${iconSvg("plus")}新建项目
      </button>
    `;
  }

  function renderProjectCard(proj, sectionKey, isPinned) {
    const chats = sortConversations(
      visibleConversations(convsByProject.get(proj.id) || []).filter(convMatches)
    );
    const totalChats = visibleConversations(convsByProject.get(proj.id) || []).length;
    const previewChats = chats.slice(0, 3);
    const primaryRoot = proj.roots?.[0] || "";

    return `
      <article class="project-card"
               draggable="true"
               data-drag-section="${sectionKey}"
               data-drag-id="${esc(proj.id)}">
        <div class="card-head" data-action="open-project" data-project-id="${esc(proj.id)}">
          ${folderSvg(proj.name)}
          <div class="card-title-wrap">
            <div class="card-title-line">
              <span class="card-title clip">${esc(proj.name)}</span>
              ${proj.defaultBranch ? `<span class="branch-tag">${esc(proj.defaultBranch)}</span>` : ""}
            </div>
            <div class="card-path clip" title="${esc(primaryRoot)}">${esc(primaryRoot || "无本地目录")}</div>
          </div>
          <div class="card-actions">
            <button class="icon-btn ${isPinned ? "active" : ""}"
                    data-action="pin-project"
                    data-project-id="${esc(proj.id)}"
                    title="${isPinned ? "取消置顶" : "置顶项目"}">${iconSvg("pin")}</button>
            <button class="icon-btn"
                    data-action="edit-project"
                    data-project-id="${esc(proj.id)}"
                    title="编辑项目配置">${iconSvg("edit")}</button>
            ${
              primaryRoot
                ? `<button class="icon-btn"
                           data-action="open-folder"
                           data-project-id="${esc(proj.id)}"
                           title="打开项目文件夹">${iconSvg("folderOpen")}</button>`
                : ""
            }
          </div>
        </div>

        <div class="card-meta">
          <span>${totalChats} 条对话</span>
          <span>·</span>
          <span>最近更新 ${formatTime(proj.updatedMs)}</span>
        </div>

        <div class="card-chats">
          ${
            previewChats
              .map(
                (c) => `
                <div class="mini-chat" data-action="jump-conv" data-conv-id="${esc(c.id)}" title="点击一键跳转到该对话">
                  <span class="run-dot ${c.runState === "running" ? "running" : ""}"></span>
                  ${c.pinned ? '<span class="tag pin">置顶</span>' : ""}
                  ${c.archived ? '<span class="tag archived">归档</span>' : ""}
                  <span class="mini-chat-title clip">${esc(c.title)}</span>
                  <span class="mini-chat-time">${formatTime(c.updatedMs)}</span>
                </div>
              `
              )
              .join("") || '<div class="muted" style="font-size:12px;padding:6px 2px">暂无可见对话</div>'
          }
        </div>

        <div class="card-foot">
          <button class="link-btn" data-action="open-project" data-project-id="${esc(proj.id)}">
            查看项目详情${totalChats > 3 ? `（全部 ${totalChats} 条）` : ""}
          </button>
          <button class="icon-btn" data-action="new-project-prompt" data-project-id="${esc(proj.id)}" title="基于该项目发起新对话">
            ${iconSvg("launch")}
          </button>
        </div>
      </article>
    `;
  }

  function renderProjectListRow(proj, sectionKey, isPinned) {
    const totalChats = visibleConversations(convsByProject.get(proj.id) || []).length;
    const primaryRoot = proj.roots?.[0] || "";
    return `
      <div class="list-row"
           draggable="true"
           data-drag-section="${sectionKey}"
           data-drag-id="${esc(proj.id)}"
           data-action="open-project"
           data-project-id="${esc(proj.id)}">
        ${folderSvg(proj.name)}
        <div class="list-main">
          <div class="card-title-line">
            <span class="card-title clip">${esc(proj.name)}</span>
            ${proj.defaultBranch ? `<span class="branch-tag">${esc(proj.defaultBranch)}</span>` : ""}
          </div>
          <div class="card-path clip">${esc(primaryRoot || "无本地目录")}</div>
        </div>
        <div class="list-stats">
          <span>${totalChats} 条对话</span>
          <span>${formatTime(proj.updatedMs)}</span>
        </div>
        <div class="card-actions">
          <button class="icon-btn ${isPinned ? "active" : ""}"
                  data-action="pin-project"
                  data-project-id="${esc(proj.id)}"
                  title="${isPinned ? "取消置顶" : "置顶项目"}">${iconSvg("pin")}</button>
          <button class="icon-btn"
                  data-action="edit-project"
                  data-project-id="${esc(proj.id)}"
                  title="编辑项目配置">${iconSvg("edit")}</button>
          ${
            primaryRoot
              ? `<button class="icon-btn"
                         data-action="open-folder"
                         data-project-id="${esc(proj.id)}"
                         title="打开项目文件夹">${iconSvg("folderOpen")}</button>`
              : ""
          }
        </div>
      </div>
    `;
  }

  function renderProjectCollection(projects, sectionKey, isPinned) {
    if (prefs.layout === "list") {
      return `<div class="project-list">${projects
        .map((p) => renderProjectListRow(p, sectionKey, isPinned))
        .join("")}</div>`;
    }
    return `<div class="card-grid">${projects
      .map((p) => renderProjectCard(p, sectionKey, isPinned))
      .join("")}</div>`;
  }

  function renderConversationRow(conv, showProjectTag = false) {
    const proj = conv.projectId ? projectsById.get(conv.projectId) : null;
    const summaryDiffers = conv.summary && conv.summary !== conv.title;
    return `
      <div class="conv-row ${conv.archived ? "archived" : ""}"
           data-action="jump-conv"
           data-conv-id="${esc(conv.id)}"
           title="点击一键跳转到该对话">
        <span class="run-dot ${conv.runState === "running" ? "running" : ""}"
              title="${conv.runState === "running" ? "运行中" : "空闲"}"></span>
        <div class="conv-main">
          <div class="conv-title-line">
            <span class="conv-title clip">${esc(conv.title)}</span>
            ${conv.pinned ? '<span class="tag pin">已置顶</span>' : ""}
            ${conv.archived ? '<span class="tag archived">已归档</span>' : ""}
            ${conv.alias ? '<span class="tag">已重命名</span>' : ""}
            ${
              showProjectTag && proj
                ? `<span class="tag project-link" data-action="open-project" data-project-id="${esc(proj.id)}">${esc(proj.name)}</span>`
                : showProjectTag
                ? '<span class="tag">独立对话</span>'
                : ""
            }
          </div>
          ${summaryDiffers ? `<div class="conv-summary clip">${esc(conv.summary)}</div>` : ""}
        </div>
        <span class="conv-time">${formatTime(conv.updatedMs)}</span>
        <div class="conv-ops">
          <button class="icon-btn" data-action="open-conv" data-conv-id="${esc(conv.id)}" title="查看对话详情与摘要">
            ${iconSvg("info")}
          </button>
          <button class="icon-btn ${conv.pinned ? "active" : ""}" data-action="toggle-conv-pin" data-conv-id="${esc(conv.id)}" title="${conv.pinned ? "取消置顶" : "置顶对话"}">
            ${iconSvg("pin")}
          </button>
          <button class="icon-btn" data-action="rename-conv" data-conv-id="${esc(conv.id)}" title="重命名对话">
            ${iconSvg("edit")}
          </button>
          <button class="icon-btn ${conv.archived ? "active" : ""}" data-action="toggle-conv-archive" data-conv-id="${esc(conv.id)}" title="${conv.archived ? "取消归档" : "归档对话"}">
            ${iconSvg("archive")}
          </button>
        </div>
      </div>
    `;
  }

  function renderMain() {
    if (activeProjectId) {
      const proj = projectsById.get(activeProjectId);
      const isPinned = prefs.pinnedProjects.includes(proj.id);
      const primaryRoot = proj.roots?.[0] || "";
      const allConvs = sortConversations(
        visibleConversations(convsByProject.get(proj.id) || []).filter(convMatches)
      );

      contentEl.innerHTML = `
        <section class="detail-hero">
          ${folderSvg(proj.name)}
          <div class="detail-info">
            <div class="detail-title">
              <span>${esc(proj.name)}</span>
              ${proj.defaultBranch ? `<span class="branch-tag">${esc(proj.defaultBranch)}</span>` : ""}
            </div>
            <div class="detail-path">${esc((proj.roots || []).join(" · ") || "无本地目录")}</div>
          </div>
          <div class="detail-actions">
            <button class="btn ${isPinned ? "active-toggle" : ""}" data-action="pin-project" data-project-id="${esc(proj.id)}">
              ${iconSvg("pin")}${isPinned ? "已置顶" : "置顶项目"}
            </button>
            <button class="btn" data-action="edit-project" data-project-id="${esc(proj.id)}">
              ${iconSvg("edit")}编辑项目
            </button>
            ${
              primaryRoot
                ? `<button class="btn" data-action="open-folder" data-project-id="${esc(proj.id)}">${iconSvg("folderOpen")}打开文件夹</button>`
                : ""
            }
            <button class="btn primary" data-action="new-project-prompt" data-project-id="${esc(proj.id)}">
              ${iconSvg("launch")}发起新对话
            </button>
          </div>
        </section>

        <div class="section-bar">
          <h2>对话列表（${allConvs.length}，点击对话即可一键跳转）</h2>
        </div>

        ${
          allConvs.length
            ? `<div class="conv-list">${allConvs.map((c) => renderConversationRow(c, false)).join("")}</div>`
            : '<div class="empty-state">该项目下暂无符合条件的对话</div>'
        }
      `;
      return;
    }

    if (activePage === "recent" || activePage === "standalone") {
      const source =
        activePage === "standalone"
          ? convsByProject.get("__standalone__") || []
          : data.conversations || [];
      const list = sortConversations(visibleConversations(source).filter(convMatches));
      contentEl.innerHTML = list.length
        ? `<div class="conv-list">${list.map((c) => renderConversationRow(c, activePage === "recent")).join("")}</div>`
        : '<div class="empty-state">没有找到符合条件的对话</div>';
      return;
    }

    const { pinned, unpinned } = getPartitionedProjects();

    if (activePage === "pinned") {
      contentEl.innerHTML = pinned.length
        ? renderProjectCollection(pinned, "pinned", true)
        : '<div class="empty-state">还没有置顶项目，点击任意项目右上角的图钉即可置顶。</div>';
      return;
    }

    if (!pinned.length && !unpinned.length) {
      contentEl.innerHTML = '<div class="empty-state">没有匹配的项目，可点击右上角「新建项目」或清空搜索条件。</div>';
      return;
    }

    let html = "";
    if (pinned.length) {
      html += `
        <section class="section-block">
          <div class="section-bar">
            <h2>置顶项目 (${pinned.length})</h2>
          </div>
          ${renderProjectCollection(pinned, "pinned", true)}
        </section>
      `;
    }
    if (unpinned.length) {
      html += `
        <section class="section-block">
          <div class="section-bar">
            <h2>${pinned.length ? `其他项目 (${unpinned.length})` : `全部项目 (${unpinned.length})`}</h2>
          </div>
          ${renderProjectCollection(unpinned, "projects", false)}
        </section>
      `;
    }
    contentEl.innerHTML = html;
  }

  function render() {
    if (!data) return;
    renderNav();
    renderHeader();
    renderMain();
  }

  function openConvDetail(convId) {
    const conv = convsById.get(convId);
    if (!conv) return;
    const proj = conv.projectId ? projectsById.get(conv.projectId) : null;
    convDialog.dataset.convId = conv.id;

    convDialog.innerHTML = `
      <div class="modal-head">
        <h3 class="clip">${esc(conv.title)}</h3>
        <button type="button" class="icon-btn" data-close-dialog="convDialog" title="关闭">${iconSvg("close")}</button>
      </div>
      <div class="modal-body">
        <dl class="kv-grid">
          <dt>所属项目</dt>
          <dd>${proj ? esc(proj.name) : "独立对话（未归属项目）"}</dd>
          ${proj?.roots?.length ? `<dt>项目路径</dt><dd>${esc(proj.roots[0])}</dd>` : ""}
          ${conv.alias && conv.nativeTitle ? `<dt>原生标题</dt><dd>${esc(conv.nativeTitle)}</dd>` : ""}
          <dt>最近更新</dt>
          <dd>${formatFullTime(conv.updatedMs)}（${formatTime(conv.updatedMs)}）</dd>
          <dt>运行状态</dt>
          <dd>${conv.runState === "running" ? "运行中" : "空闲"}${conv.stepCount ? ` · ${conv.stepCount} 步` : ""}</dd>
          <dt>对话 ID</dt>
          <dd><code>${esc(conv.id)}</code></dd>
        </dl>

        <div class="summary-box">${esc(conv.summary || "暂无对话摘要")}</div>

        <div class="tip-box">
          点击「一键跳转」会自动呼出 Antigravity 对话搜索并定位该对话（标题唯一时自动回车进入）。
        </div>
      </div>
      <div class="modal-foot">
        <button type="button" class="btn primary" data-action="jump-conv" data-conv-id="${esc(conv.id)}">
          ${iconSvg("launch")}一键跳转
        </button>
        <button type="button" class="btn" data-action="copy-conv-title" data-conv-id="${esc(conv.id)}">
          ${iconSvg("copy")}复制标题
        </button>
        <button type="button" class="btn" data-action="continue-conv-prompt" data-conv-id="${esc(conv.id)}">
          发起关联新对话
        </button>
        <div class="spacer"></div>
        <button type="button" class="btn ${conv.pinned ? "active-toggle" : ""}" data-action="toggle-conv-pin" data-conv-id="${esc(conv.id)}">
          ${iconSvg("pin")}${conv.pinned ? "取消置顶" : "置顶"}
        </button>
        <button type="button" class="btn" data-action="rename-conv" data-conv-id="${esc(conv.id)}">
          ${iconSvg("edit")}重命名
        </button>
        <button type="button" class="btn ${conv.archived ? "active-toggle" : ""}" data-action="toggle-conv-archive" data-conv-id="${esc(conv.id)}">
          ${iconSvg("archive")}${conv.archived ? "取消归档" : "归档"}
        </button>
      </div>
    `;
    if (!convDialog.open) convDialog.showModal();
  }

  function openRenameModal(convId) {
    const conv = convsById.get(convId);
    if (!conv) return;
    renamingConvId = conv.id;
    renameInput.value = conv.alias || conv.title;
    renameOriginHint.textContent = conv.nativeTitle
      ? `原生标题：${conv.nativeTitle}`
      : "当前对话无原生自定义标题";
    renameResetBtn.hidden = !conv.alias;
    renameDialog.showModal();
    setTimeout(() => {
      renameInput.focus();
      renameInput.select();
    }, 20);
  }

  async function refresh(manual = false) {
    if (busy || dragState || jumping) return;
    if (!manual && (convDialog.open || renameDialog.open || projectDialog.open)) return;
    busy = true;
    try {
      const snap = await callTool("project_view", {});
      if (!snap || !Array.isArray(snap.projects)) return;
      const sig = JSON.stringify([snap.projects, snap.conversations, snap.prefs, snap.meta?.syncMode]);
      if (manual || !data || sig !== snapshotSig) {
        ingestSnapshot(snap);
      }
      if (manual) showToast("已刷新本地项目与对话索引");
    } catch (err) {
      statusDot.className = "status-dot err";
      statusText.textContent = "读取本地服务失败";
      if (!data) {
        contentEl.innerHTML = `<div class="empty-state">${esc(err.message)}</div>`;
      }
      if (manual) showToast(err.message);
    } finally {
      busy = false;
    }
  }

  // 事件绑定
  const STOP_ACTIONS = new Set([
    "pin-project",
    "edit-project",
    "open-folder",
    "new-project-prompt",
    "open-conv",
    "copy-conv-title",
    "toggle-conv-pin",
    "rename-conv",
    "toggle-conv-archive",
  ]);

  document.addEventListener("click", async (event) => {
    const closeTarget = event.target.closest("[data-close-dialog]");
    if (closeTarget) {
      const dlg = document.getElementById(closeTarget.dataset.closeDialog);
      if (dlg?.open) dlg.close();
      return;
    }

    const actionEl = event.target.closest("[data-action]");
    if (!actionEl) return;

    const action = actionEl.dataset.action;
    if (STOP_ACTIONS.has(action)) {
      event.stopPropagation();
    }

    switch (action) {
      case "toggle-sidebar":
        appEl.classList.toggle("collapsed");
        break;
      case "refresh":
        await refresh(true);
        break;
      case "fold": {
        const sec = actionEl.dataset.section;
        prefs.fold[sec] = !prefs.fold[sec];
        renderNav();
        persistPrefs();
        break;
      }
      case "switch-page":
        activePage = actionEl.dataset.page;
        activeProjectId = null;
        if (window.innerWidth <= 780) appEl.classList.add("collapsed");
        render();
        break;
      case "back-projects":
        activeProjectId = null;
        render();
        break;
      case "open-project":
        event.stopPropagation();
        activeProjectId = actionEl.dataset.projectId;
        if (window.innerWidth <= 780) appEl.classList.add("collapsed");
        render();
        break;
      case "pin-project":
        toggleProjectPin(actionEl.dataset.projectId);
        break;
      case "new-project":
        openProjectModal(null);
        break;
      case "edit-project":
        openProjectModal(actionEl.dataset.projectId);
        break;
      case "pick-project-folder":
        try {
          const res = await callTool("pick_folder", {}, 120000);
          if (res && !res.cancelled && res.path) {
            addRootToEditor(res.path, res.defaultBranch || "");
          }
        } catch (err) {
          showToast(`选择文件夹失败：${err.message}`);
        }
        break;
      case "toggle-new-folder":
        newFolderBox.hidden = !newFolderBox.hidden;
        if (!newFolderBox.hidden) {
          setTimeout(() => newFolderParent.focus(), 20);
        }
        break;
      case "pick-parent-folder":
        try {
          const res = await callTool(
            "pick_folder",
            { initialDir: newFolderParent.value.trim() },
            120000
          );
          if (res && !res.cancelled && res.path) {
            newFolderParent.value = res.path;
            newFolderName.focus();
          }
        } catch (err) {
          showToast(`选择父目录失败：${err.message}`);
        }
        break;
      case "create-project-folder": {
        const parentDir = newFolderParent.value.trim();
        const folderName = newFolderName.value.trim();
        if (!parentDir) return showToast("请先选择或填写父目录路径");
        if (!folderName) return showToast("请输入新文件夹名称");
        try {
          const res = await callTool("create_folder", {
            parentDir,
            folderName,
          });
          if (res?.path) {
            addRootToEditor(res.path, res.defaultBranch || "");
            newFolderName.value = "";
            newFolderBox.hidden = true;
            showToast(`已创建并添加文件夹：${res.path}`);
          }
        } catch (err) {
          showToast(`创建文件夹失败：${err.message}`);
        }
        break;
      }
      case "remove-editing-root": {
        const idx = Number(actionEl.dataset.index);
        if (!Number.isNaN(idx)) {
          editingRoots.splice(idx, 1);
          renderProjectRoots();
        }
        break;
      }
      case "set-layout":
        prefs.layout = actionEl.dataset.layout;
        render();
        persistPrefs();
        break;
      case "toggle-archived":
        prefs.showArchived = !prefs.showArchived;
        render();
        persistPrefs();
        break;
      case "open-folder":
        try {
          const res = await callTool("open_folder", { projectId: actionEl.dataset.projectId });
          showToast(`已打开目录：${res?.path || ""}`);
        } catch (err) {
          showToast(err.message);
        }
        break;
      case "new-project-prompt": {
        const proj = projectsById.get(actionEl.dataset.projectId);
        if (!proj) break;
        const prompt = `继续在项目「${proj.name}」(${proj.roots?.[0] || ""}) 中工作：`;
        try {
          await callTool("open_prompt", { prompt });
          showToast("已在 Antigravity 预填新对话草稿");
        } catch (err) {
          showToast(err.message);
        }
        break;
      }
      case "jump-conv":
        await jumpToConversation(actionEl.dataset.convId);
        break;
      case "open-conv":
        openConvDetail(actionEl.dataset.convId);
        break;
      case "copy-conv-title": {
        const conv = convsById.get(actionEl.dataset.convId);
        if (!conv) break;
        const text = conv.nativeTitle || conv.title;
        await copyToClipboard(text, "已复制对话标题，按 Ctrl+K 粘贴可直达原对话");
        break;
      }
      case "continue-conv-prompt": {
        const conv = convsById.get(actionEl.dataset.convId);
        if (!conv) break;
        const proj = conv.projectId ? projectsById.get(conv.projectId) : null;
        const prefix = proj
          ? `围绕项目「${proj.name}」之前的对话「${conv.title}」继续：`
          : `围绕之前的对话「${conv.title}」继续：`;
        try {
          await callTool("open_prompt", { prompt: prefix });
          showToast("已在 Antigravity 预填关联新对话");
        } catch (err) {
          showToast(err.message);
        }
        break;
      }
      case "toggle-conv-pin": {
        const conv = convsById.get(actionEl.dataset.convId);
        if (!conv) break;
        await updateConversation(
          conv.id,
          { pinned: !conv.pinned },
          conv.pinned ? "已取消对话置顶" : "已置顶对话"
        );
        break;
      }
      case "toggle-conv-archive": {
        const conv = convsById.get(actionEl.dataset.convId);
        if (!conv) break;
        if (conv.nativeArchived && conv.archived) {
          showToast("该对话已在 Antigravity 原生归档，请在原生侧栏取消归档");
          break;
        }
        await updateConversation(
          conv.id,
          { archived: !conv.archived },
          conv.archived ? "已取消归档" : "已归档对话（可在右上角查看已归档）"
        );
        break;
      }
      case "rename-conv":
        openRenameModal(actionEl.dataset.convId);
        break;
    }
  });

  projectForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const name = projectNameInput.value.trim();
    if (!name) return showToast("请输入项目名称");
    if (!editingRoots.length) return showToast("请至少选择一个或新建一个本地文件夹");

    saveProjectBtn.disabled = true;
    try {
      const payload = {
        name,
        roots: editingRoots.map((r) => r.path),
      };
      if (editingProjectId) payload.projectId = editingProjectId;
      const snap = await callTool("save_project", payload);
      projectDialog.close();
      if (snap && Array.isArray(snap.projects)) {
        ingestSnapshot(snap);
      }
      showToast(editingProjectId ? "已保存项目配置" : "已新建并保存项目");
    } catch (err) {
      showToast(`保存失败：${err.message}`);
    } finally {
      saveProjectBtn.disabled = false;
    }
  });

  document.addEventListener("change", (event) => {
    const select = event.target.closest("#sortSelect");
    if (!select) return;
    const target = select.dataset.sortTarget;
    prefs.sort[target] = select.value;
    render();
    persistPrefs();
  });

  searchInput.addEventListener("input", () => {
    query = searchInput.value.trim().toLowerCase();
    render();
  });

  renameForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!renamingConvId) return;
    const val = renameInput.value.trim();
    renameDialog.close();
    await updateConversation(
      renamingConvId,
      { title: val },
      val ? "已更新对话显示名称" : "已恢复原生标题"
    );
    renamingConvId = null;
  });

  renameResetBtn.addEventListener("click", async () => {
    if (!renamingConvId) return;
    renameDialog.close();
    await updateConversation(renamingConvId, { title: "" }, "已恢复原生标题");
    renamingConvId = null;
  });

  // 拖拽项目排序
  document.addEventListener("dragstart", (event) => {
    const item = event.target.closest("[data-drag-id]");
    if (!item) return;
    dragState = {
      section: item.dataset.dragSection,
      id: item.dataset.dragId,
    };
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", item.dataset.dragId);
  });

  document.addEventListener("dragover", (event) => {
    if (!dragState) return;
    const item = event.target.closest("[data-drag-id]");
    if (!item || item.dataset.dragSection !== dragState.section || item.dataset.dragId === dragState.id) {
      return;
    }
    event.preventDefault();
    document.querySelectorAll(".drag-over").forEach((el) => el.classList.remove("drag-over"));
    item.classList.add("drag-over");
  });

  document.addEventListener("dragleave", (event) => {
    const item = event.target.closest("[data-drag-id]");
    if (item) item.classList.remove("drag-over");
  });

  document.addEventListener("drop", (event) => {
    if (!dragState) return;
    const item = event.target.closest("[data-drag-id]");
    document.querySelectorAll(".drag-over").forEach((el) => el.classList.remove("drag-over"));
    if (item && item.dataset.dragSection === dragState.section) {
      event.preventDefault();
      reorderProject(dragState.section, dragState.id, item.dataset.dragId);
    }
    dragState = null;
  });

  document.addEventListener("dragend", () => {
    dragState = null;
    document.querySelectorAll(".drag-over").forEach((el) => el.classList.remove("drag-over"));
  });

  // 快捷键 Ctrl+K 聚焦插件内搜索 / Esc 清空搜索
  document.addEventListener("keydown", (event) => {
    if (jumping) return;
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      if (appEl.classList.contains("collapsed")) {
        appEl.classList.remove("collapsed");
      }
      searchInput.focus();
      searchInput.select();
    } else if (event.key === "Escape" && document.activeElement === searchInput && searchInput.value) {
      searchInput.value = "";
      query = "";
      render();
    }
  });

  // 轻量定时刷新（仅页面可见且无弹窗打开时）
  setInterval(() => {
    if (document.visibilityState === "visible" && ready) {
      refresh(false);
    }
  }, 5000);

  async function init() {
    try {
      const initRes = await rpcRequest("ui/initialize", {
        protocolVersion: "2026-01-26",
        appInfo: { name: "project-view", version: "1.1.0" },
        appCapabilities: {},
      });
      applyHostContext(initRes?.hostContext);
      rpcNotify("ui/notifications/initialized", {});
      ready = true;
      setTimeout(() => {
        if (!data) refresh(false);
      }, 250);
    } catch (err) {
      statusDot.className = "status-dot err";
      statusText.textContent = "宿主桥接初始化失败";
      contentEl.innerHTML = `<div class="empty-state">无法连接 Antigravity MCP App 宿主：${esc(err.message)}</div>`;
    }
  }

  init();
})();
