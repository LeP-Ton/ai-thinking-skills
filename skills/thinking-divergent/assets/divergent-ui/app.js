const state = {
  sessionId: "",
  selectionMode: false,
  activeVersionId: "",
  selectedVersionIds: [],
  currentVersionId: "",
  lastTree: null,
};

const el = {};

function byId(id) {
  return document.getElementById(id);
}

function nowTime() {
  return new Date().toLocaleTimeString();
}

function log(message, level = "info") {
  const box = el.logBox;
  if (!box) return;
  const prefix = level === "error" ? "[ERROR]" : level === "warn" ? "[WARN]" : "[INFO]";
  box.textContent += `${nowTime()} ${prefix} ${message}\n`;
  box.scrollTop = box.scrollHeight;
}

function setStatus(text, level = "ok") {
  el.serverStatus.textContent = text;
  el.serverStatus.classList.remove("ok", "err");
  el.serverStatus.classList.add(level === "err" ? "err" : "ok");
}

function storeDirValue() {
  const value = (el.storeDirInput.value || "").trim();
  return value;
}

function workspaceDirValue() {
  return (el.workspaceDirInput.value || "").trim();
}

async function apiGet(path, params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value === undefined || value === null || value === "") return;
    qs.set(key, String(value));
  });

  const url = qs.toString() ? `${path}?${qs.toString()}` : path;
  const resp = await fetch(url);
  const data = await resp.json();
  if (!resp.ok || data.ok === false) {
    throw new Error(data.error || `请求失败: ${resp.status}`);
  }
  return data;
}

async function apiPost(path, payload = {}) {
  const resp = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await resp.json();
  if (!resp.ok || data.ok === false) {
    throw new Error(data.error || `请求失败: ${resp.status}`);
  }
  return data;
}

function updateStateView() {
  el.currentSessionText.textContent = state.sessionId || "-";
  el.currentActiveText.textContent = state.activeVersionId || "-";
  el.currentSelectedText.textContent = state.selectedVersionIds.length
    ? state.selectedVersionIds.join(",")
    : "-";
  el.selectionModeBtn.textContent = `选择模式：${state.selectionMode ? "开" : "关"}`;
}

function truncate(text, maxLen = 14) {
  if (!text) return "";
  return text.length > maxLen ? `${text.slice(0, maxLen)}...` : text;
}

function renderTree(treeData) {
  state.lastTree = treeData;
  state.activeVersionId = treeData.active_version_id || "";
  state.selectedVersionIds = Array.isArray(treeData.selected_version_ids)
    ? treeData.selected_version_ids.slice()
    : [];
  updateStateView();

  const svg = el.treeSvg;
  while (svg.firstChild) svg.removeChild(svg.firstChild);

  const nodes = Array.isArray(treeData.nodes) ? treeData.nodes : [];
  const edges = Array.isArray(treeData.edges) ? treeData.edges : [];
  if (!nodes.length) {
    log("当前会话没有可展示节点", "warn");
    return;
  }

  const nodeMap = new Map(nodes.map((node) => [node.id, node]));
  const childrenMap = new Map();
  nodes.forEach((node) => childrenMap.set(node.id, []));
  edges.forEach((edge) => {
    if (!childrenMap.has(edge.from)) childrenMap.set(edge.from, []);
    if (nodeMap.has(edge.to)) {
      childrenMap.get(edge.from).push(edge.to);
    }
  });

  childrenMap.forEach((children) => children.sort());

  const rootNode = nodes.find((n) => n.is_root) || nodes[0];
  const rootId = rootNode.id;

  const positions = new Map();
  const visited = new Set();
  let leafY = 70;
  let maxDepth = 0;

  function dfs(nodeId, depth) {
    if (visited.has(nodeId)) {
      const old = positions.get(nodeId);
      return old ? old.y : leafY;
    }
    visited.add(nodeId);

    const children = (childrenMap.get(nodeId) || []).filter((cid) => cid !== nodeId);
    let y;
    if (!children.length) {
      y = leafY;
      leafY += 90;
    } else {
      const childYs = children.map((cid) => dfs(cid, depth + 1));
      y = childYs.reduce((sum, val) => sum + val, 0) / childYs.length;
    }

    const x = 120 + depth * 240;
    positions.set(nodeId, { x, y, depth });
    maxDepth = Math.max(maxDepth, depth);
    return y;
  }

  dfs(rootId, 0);

  const width = Math.max(900, (maxDepth + 1) * 260 + 220);
  const height = Math.max(420, leafY + 60);
  svg.setAttribute("width", String(width));
  svg.setAttribute("height", String(height));

  function createSvg(name) {
    return document.createElementNS("http://www.w3.org/2000/svg", name);
  }

  // 先绘制边
  edges.forEach((edge) => {
    const fromPos = positions.get(edge.from);
    const toPos = positions.get(edge.to);
    if (!fromPos || !toPos) return;

    const path = createSvg("path");
    const startX = fromPos.x + 85;
    const startY = fromPos.y;
    const endX = toPos.x - 85;
    const endY = toPos.y;
    const c1X = startX + 42;
    const c1Y = startY;
    const c2X = endX - 42;
    const c2Y = endY;
    path.setAttribute("d", `M ${startX} ${startY} C ${c1X} ${c1Y} ${c2X} ${c2Y} ${endX} ${endY}`);
    path.setAttribute("class", "edge-line");
    svg.appendChild(path);
  });

  // 再绘制节点
  nodes.forEach((node) => {
    const pos = positions.get(node.id);
    if (!pos) return;

    const group = createSvg("g");
    group.style.cursor = node.is_root ? "default" : "pointer";

    const nodeWidth = node.is_root ? 120 : 170;
    const nodeHeight = node.is_root ? 44 : 58;
    const x = pos.x - nodeWidth / 2;
    const y = pos.y - nodeHeight / 2;

    const rect = createSvg("rect");
    rect.setAttribute("x", String(x));
    rect.setAttribute("y", String(y));
    rect.setAttribute("rx", "10");
    rect.setAttribute("ry", "10");
    rect.setAttribute("width", String(nodeWidth));
    rect.setAttribute("height", String(nodeHeight));

    const classNames = ["node-card"];
    if (node.is_root) classNames.push("node-root");
    if (node.is_active) classNames.push("node-active");
    if (node.is_selected) classNames.push("node-selected");
    rect.setAttribute("class", classNames.join(" "));

    const idText = createSvg("text");
    idText.setAttribute("x", String(x + 10));
    idText.setAttribute("y", String(y + 17));
    idText.setAttribute("class", "node-text-id");
    idText.textContent = node.id;

    const labelText = createSvg("text");
    labelText.setAttribute("x", String(x + 10));
    labelText.setAttribute("y", String(y + (node.is_root ? 33 : 37)));
    labelText.setAttribute("class", "node-text-label");
    labelText.textContent = truncate(node.label || node.id, node.is_root ? 12 : 14);

    group.appendChild(rect);
    group.appendChild(idText);
    group.appendChild(labelText);

    if (!node.is_root) {
      group.addEventListener("click", async () => {
        try {
          if (state.selectionMode) {
            await toggleSelect(node.id);
          } else {
            await switchVersion(node.id);
          }
          await loadVersion(node.id);
          await loadTree();
        } catch (err) {
          log(`节点操作失败: ${err.message}`, "error");
        }
      });
    }

    svg.appendChild(group);
  });
}

async function loadConfig() {
  const config = await apiGet("/api/config");
  if (!el.storeDirInput.value) {
    el.storeDirInput.value = config.store_dir || "";
  }
  if (!el.workspaceDirInput.value) {
    el.workspaceDirInput.value = config.workspace_dir || "";
  }
}

async function loadSessions() {
  const store_dir = storeDirValue();
  const data = await apiGet("/api/list", { store_dir });
  const sessions = Array.isArray(data.sessions) ? data.sessions : [];

  el.sessionSelect.innerHTML = "";
  if (!sessions.length) {
    const option = document.createElement("option");
    option.value = "";
    option.textContent = "暂无会话";
    el.sessionSelect.appendChild(option);
    state.sessionId = "";
    updateStateView();
    return;
  }

  sessions.forEach((session) => {
    const option = document.createElement("option");
    option.value = session.session_id;
    const brief = session.question ? truncate(session.question, 18) : "无问题描述";
    option.textContent = `${session.session_id} | ${brief}`;
    el.sessionSelect.appendChild(option);
  });

  if (state.sessionId && sessions.some((item) => item.session_id === state.sessionId)) {
    el.sessionSelect.value = state.sessionId;
  } else {
    state.sessionId = sessions[0].session_id;
    el.sessionSelect.value = state.sessionId;
  }

  updateStateView();
  log(`会话列表已刷新，共 ${sessions.length} 个`);
}

async function createSession() {
  const question = (el.questionInput.value || "").trim();
  if (!question) {
    throw new Error("请先填写新问题");
  }

  const count = Number(el.countInput.value || 3);
  const sessionId = (el.sessionIdInput.value || "").trim();

  const payload = {
    question,
    count,
    store_dir: storeDirValue(),
  };
  if (sessionId) payload.session_id = sessionId;

  const data = await apiPost("/api/new", payload);
  state.sessionId = data.session_id;
  log(`新建会话成功: ${data.session_id}`);
  await loadSessions();
  await loadTree();
}

async function loadTree() {
  if (!state.sessionId) {
    throw new Error("请选择会话后再加载树图");
  }

  const data = await apiGet("/api/tree", {
    session_id: state.sessionId,
    store_dir: storeDirValue(),
  });

  renderTree(data);
  state.activeVersionId = data.active_version_id || "";
  state.selectedVersionIds = Array.isArray(data.selected_version_ids) ? data.selected_version_ids.slice() : [];
  updateStateView();

  if (state.activeVersionId) {
    await loadVersion(state.activeVersionId);
  }
}

async function switchVersion(versionId) {
  const payload = {
    session_id: state.sessionId,
    version_id: versionId,
    store_dir: storeDirValue(),
  };

  if (el.autoApplySwitchCheckbox.checked) {
    const workspace = workspaceDirValue();
    if (!workspace) {
      throw new Error("已开启“切换即落地”，请先填写 Workspace 目录");
    }
    payload.workspace_dir = workspace;
  }

  const data = await apiPost("/api/switch", payload);
  state.activeVersionId = data.active_version_id;
  if (Array.isArray(data.applied) && data.applied.length) {
    const target = data.applied.map((item) => `${item.version_id} -> ${item.target}`).join("; ");
    log(`切换并落地: ${target}`);
  } else {
    log(`切换激活版本: ${versionId}`);
  }
}

async function toggleSelect(versionId) {
  const selected = new Set(state.selectedVersionIds);
  if (selected.has(versionId)) {
    selected.delete(versionId);
  } else {
    selected.add(versionId);
  }

  const list = Array.from(selected);
  const data = await apiPost("/api/select", {
    session_id: state.sessionId,
    version_ids: list,
    store_dir: storeDirValue(),
    note: "UI 节点多选",
  });

  state.selectedVersionIds = Array.isArray(data.selected_version_ids) ? data.selected_version_ids.slice() : list;
  updateStateView();
  log(`已更新多选版本: ${state.selectedVersionIds.join(",") || "空"}`);
}

async function applySelected() {
  if (!state.sessionId) {
    throw new Error("请先选择会话");
  }
  if (!state.selectedVersionIds.length) {
    throw new Error("当前没有已选版本，请先开启选择模式并点击节点");
  }

  const workspace = workspaceDirValue();
  if (!workspace) {
    throw new Error("请先填写 Workspace 目录");
  }

  const data = await apiPost("/api/apply", {
    session_id: state.sessionId,
    store_dir: storeDirValue(),
    workspace_dir: workspace,
    mode: "multi",
    version_ids: state.selectedVersionIds,
    note: "UI 多选批量落地",
  });

  const desc = (data.applied || []).map((item) => `${item.version_id} -> ${item.target}`).join("; ");
  log(`批量落地完成: ${desc}`);
}

async function applyActive() {
  if (!state.sessionId || !state.activeVersionId) {
    throw new Error("请先加载会话并确保存在激活版本");
  }

  const workspace = workspaceDirValue();
  if (!workspace) {
    throw new Error("请先填写 Workspace 目录");
  }

  const data = await apiPost("/api/apply", {
    session_id: state.sessionId,
    store_dir: storeDirValue(),
    workspace_dir: workspace,
    mode: "active",
    version_ids: [state.activeVersionId],
    note: "UI 激活版本落地",
  });

  const desc = (data.applied || []).map((item) => `${item.version_id} -> ${item.target}`).join("; ");
  log(`激活版本落地完成: ${desc}`);
}

async function branchFromActive() {
  if (!state.sessionId || !state.activeVersionId) {
    throw new Error("请先加载会话并选择激活版本");
  }

  const count = Number(el.branchCountInput.value || 2);
  const titlePrefix = (el.branchPrefixInput.value || "分支版本-").trim();
  const copyArtifacts = Boolean(el.branchCopyArtifactsCheckbox.checked);

  const data = await apiPost("/api/branch", {
    session_id: state.sessionId,
    store_dir: storeDirValue(),
    from_version_id: state.activeVersionId,
    count,
    title_prefix: titlePrefix,
    copy_artifacts: copyArtifacts,
    note: "UI 分支生成",
  });

  log(`分支生成完成: ${data.new_version_ids.join(",")}`);
  await loadTree();
}

function renderDetail(version) {
  const template = byId("detailTemplate");
  const fragment = template.content.cloneNode(true);

  const versionIdInput = fragment.getElementById("detailVersionId");
  const parentIdInput = fragment.getElementById("detailParentId");
  const titleInput = fragment.getElementById("detailTitle");
  const summaryInput = fragment.getElementById("detailSummary");
  const approachInput = fragment.getElementById("detailApproach");
  const costInput = fragment.getElementById("detailCost");
  const riskInput = fragment.getElementById("detailRisk");
  const validationInput = fragment.getElementById("detailValidation");
  const statusInput = fragment.getElementById("detailStatus");
  const tagsInput = fragment.getElementById("detailTags");
  const artifactsInput = fragment.getElementById("detailArtifacts");

  versionIdInput.value = version.id || "";
  parentIdInput.value = version.parent_id || "R0";
  titleInput.value = version.title || "";
  summaryInput.value = version.summary || "";
  approachInput.value = version.approach || "";
  costInput.value = version.cost || "";
  riskInput.value = version.risk || "";
  validationInput.value = version.validation || "";
  statusInput.value = version.status || "draft";
  tagsInput.value = Array.isArray(version.tags) ? version.tags.join(",") : "";
  artifactsInput.value = Array.isArray(version.artifact_files)
    ? version.artifact_files.join("\n")
    : "";

  const saveBtn = fragment.getElementById("saveDetailBtn");
  const reloadBtn = fragment.getElementById("reloadDetailBtn");

  saveBtn.addEventListener("click", async () => {
    try {
      const payload = {
        session_id: state.sessionId,
        version_id: versionIdInput.value,
        store_dir: storeDirValue(),
        parent_id: parentIdInput.value,
        title: titleInput.value,
        summary: summaryInput.value,
        approach: approachInput.value,
        cost: costInput.value,
        risk: riskInput.value,
        validation: validationInput.value,
        status: statusInput.value,
        tags: tagsInput.value,
        note: "UI 详情编辑保存",
      };

      await apiPost("/api/refine", payload);
      log(`版本保存成功: ${payload.version_id}`);
      await loadTree();
      await loadVersion(payload.version_id);
    } catch (err) {
      log(`保存版本失败: ${err.message}`, "error");
    }
  });

  reloadBtn.addEventListener("click", async () => {
    try {
      await loadVersion(versionIdInput.value);
    } catch (err) {
      log(`重载详情失败: ${err.message}`, "error");
    }
  });

  el.detailBody.innerHTML = "";
  el.detailBody.appendChild(fragment);
}

async function loadVersion(versionId) {
  if (!state.sessionId || !versionId) return;

  const data = await apiGet("/api/show", {
    session_id: state.sessionId,
    version_id: versionId,
    store_dir: storeDirValue(),
  });

  if (!data.version) {
    throw new Error("未获取到版本详情");
  }

  state.currentVersionId = versionId;
  renderDetail(data.version);
}

function bindEvents() {
  el.newSessionBtn.addEventListener("click", async () => {
    try {
      await createSession();
    } catch (err) {
      log(`新建会话失败: ${err.message}`, "error");
    }
  });

  el.refreshSessionsBtn.addEventListener("click", async () => {
    try {
      await loadSessions();
    } catch (err) {
      log(`刷新会话失败: ${err.message}`, "error");
    }
  });

  el.sessionSelect.addEventListener("change", async (event) => {
    state.sessionId = event.target.value;
    updateStateView();
    if (state.sessionId) {
      try {
        await loadTree();
      } catch (err) {
        log(`加载树图失败: ${err.message}`, "error");
      }
    }
  });

  el.loadTreeBtn.addEventListener("click", async () => {
    try {
      await loadTree();
    } catch (err) {
      log(`加载树图失败: ${err.message}`, "error");
    }
  });

  el.selectionModeBtn.addEventListener("click", () => {
    state.selectionMode = !state.selectionMode;
    updateStateView();
    log(`选择模式已${state.selectionMode ? "开启" : "关闭"}`);
  });

  el.applySelectedBtn.addEventListener("click", async () => {
    try {
      await applySelected();
    } catch (err) {
      log(`批量落地失败: ${err.message}`, "error");
    }
  });

  el.applyActiveBtn.addEventListener("click", async () => {
    try {
      await applyActive();
    } catch (err) {
      log(`激活落地失败: ${err.message}`, "error");
    }
  });

  el.branchBtn.addEventListener("click", async () => {
    try {
      await branchFromActive();
    } catch (err) {
      log(`分支生成失败: ${err.message}`, "error");
    }
  });

  el.clearLogBtn.addEventListener("click", () => {
    el.logBox.textContent = "";
  });
}

async function bootstrap() {
  Object.assign(el, {
    serverStatus: byId("serverStatus"),
    storeDirInput: byId("storeDirInput"),
    workspaceDirInput: byId("workspaceDirInput"),
    questionInput: byId("questionInput"),
    countInput: byId("countInput"),
    sessionIdInput: byId("sessionIdInput"),
    newSessionBtn: byId("newSessionBtn"),
    refreshSessionsBtn: byId("refreshSessionsBtn"),
    sessionSelect: byId("sessionSelect"),
    loadTreeBtn: byId("loadTreeBtn"),
    selectionModeBtn: byId("selectionModeBtn"),
    applySelectedBtn: byId("applySelectedBtn"),
    applyActiveBtn: byId("applyActiveBtn"),
    autoApplySwitchCheckbox: byId("autoApplySwitchCheckbox"),
    branchCountInput: byId("branchCountInput"),
    branchPrefixInput: byId("branchPrefixInput"),
    branchCopyArtifactsCheckbox: byId("branchCopyArtifactsCheckbox"),
    branchBtn: byId("branchBtn"),
    currentSessionText: byId("currentSessionText"),
    currentActiveText: byId("currentActiveText"),
    currentSelectedText: byId("currentSelectedText"),
    treeSvg: byId("treeSvg"),
    detailBody: byId("detailBody"),
    logBox: byId("logBox"),
    clearLogBtn: byId("clearLogBtn"),
  });

  bindEvents();

  try {
    await apiGet("/api/health");
    setStatus("服务已连接", "ok");
    log("后端服务连接成功");
  } catch (err) {
    setStatus("服务不可用", "err");
    log(`后端服务连接失败: ${err.message}`, "error");
    return;
  }

  try {
    await loadConfig();
    await loadSessions();
    if (state.sessionId) {
      await loadTree();
    }
  } catch (err) {
    log(`初始化失败: ${err.message}`, "error");
  }
}

bootstrap();
