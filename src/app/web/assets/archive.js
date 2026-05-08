const archiveSearchInput = document.getElementById("archive-search");
const archiveStatusFilters = document.getElementById("archive-status-filters");
const archiveListCount = document.getElementById("archive-list-count");
const archiveActiveFilter = document.getElementById("archive-active-filter");
const archiveList = document.getElementById("archive-list");
const archiveSortTimeBtn = document.getElementById("archive-sort-time");
const archiveSortImportanceBtn = document.getElementById("archive-sort-importance");

const archiveRequestStatus = document.getElementById("archive-request-status");
const archiveThemeToggleBtn = document.getElementById("archive-theme-toggle-btn");
const archiveUserMenuBtn = document.getElementById("archive-user-menu-btn");

const archiveDetailEmpty = document.getElementById("archive-detail-empty");
const archiveDetailView = document.getElementById("archive-detail-view");
const archiveDetailPhase = document.getElementById("archive-detail-phase");
const archiveDetailTitle = document.getElementById("archive-detail-title");
const archiveDetailMeta = document.getElementById("archive-detail-meta");
const archiveDetailKind = document.getElementById("archive-detail-kind");
const archiveDetailStatus = document.getElementById("archive-detail-status");
const archiveDetailSession = document.getElementById("archive-detail-session");
const archiveDetailContent = document.getElementById("archive-detail-content");
const archiveContextCaption = document.getElementById("archive-context-caption");
const archiveDetailContext = document.getElementById("archive-detail-context");
const archiveDetailContextState = document.getElementById("archive-detail-context-state");
const archiveDetailThreadMessages = document.getElementById("archive-detail-thread-messages");
const returnSessionLink = document.getElementById("return-session-link");

const helpBtn = document.getElementById("archive-help-btn");
const settingsBtn = document.getElementById("archive-settings-btn");
const logoutBtn = document.getElementById("archive-logout-btn");
const helpModal = document.getElementById("archive-help-modal");
const helpModalBody = document.getElementById("archive-help-modal-body");
const helpModalClose = document.getElementById("archive-help-modal-close");

const HELP_MANUAL_ENDPOINT = "/help/user-manual";
const DEFAULT_TIMEOUT_MS = 30000;
const COMING_SOON_NOTICE_MS = 2200;

const archiveState = {
  archives: [],
  filteredArchives: [],
  selectedArchiveId: "",
  selectedStatus: "all",
  search: "",
  sort: "time",
  helpManualLoaded: false,
  helpManualLoadPromise: null,
  threadMessagesCache: new Map(),
  activeThreadRequestId: 0,
};

let archiveStatusText = archiveRequestStatus.textContent || "就绪";
let archiveStatusTimer = null;

function safeText(value, fallback = "-") {
  if (value === null || value === undefined) {
    return fallback;
  }
  const text = String(value).trim();
  return text || fallback;
}

function normalizeText(value) {
  return safeText(value, "").toLowerCase();
}

function clearArchiveStatusNotice() {
  if (archiveStatusTimer) {
    window.clearTimeout(archiveStatusTimer);
    archiveStatusTimer = null;
  }
}

function setArchiveStatus(text, persist = true) {
  clearArchiveStatusNotice();
  archiveRequestStatus.textContent = text;
  if (persist) {
    archiveStatusText = text;
  }
}

function showTemporaryArchiveStatus(text) {
  clearArchiveStatusNotice();
  archiveRequestStatus.textContent = text;
  archiveStatusTimer = window.setTimeout(() => {
    archiveRequestStatus.textContent = archiveStatusText;
    archiveStatusTimer = null;
  }, COMING_SOON_NOTICE_MS);
}

function fetchWithTimeout(path, options = {}, timeoutMs = DEFAULT_TIMEOUT_MS) {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  return fetch(path, {...options, signal: controller.signal})
    .catch((error) => {
      if (error instanceof DOMException && error.name === "AbortError") {
        throw new Error(`请求超时（${Math.floor(timeoutMs / 1000)}s）`);
      }
      throw error;
    })
    .finally(() => {
      window.clearTimeout(timer);
    });
}

function formatShortDate(value) {
  if (!value) {
    return "刚刚";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "刚刚";
  }
  return new Intl.DateTimeFormat("zh-CN", {month: "numeric", day: "numeric"}).format(date);
}

function formatLongDate(value) {
  if (!value) {
    return "时间未知";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "时间未知";
  }
  return new Intl.DateTimeFormat("zh-CN", {
    year: "numeric",
    month: "long",
    day: "numeric",
  }).format(date);
}

function buildArchivePhase(archive) {
  return safeText(archive.source_session_title || archive.title, "未命名阶段");
}

function buildArchiveSummary(archive) {
  return safeText(archive.content, "这条归档还没有形成可回看的总结。");
}

function buildArchiveStatus(archive) {
  const text = normalizeText([archive.title, archive.content, archive.session_summary].join("\n"));
  // 归档实体暂时没有单独的状态字段，这里用内容里的行动信号做轻量分组。
  if (/(行动|下一步|待办|待行动|实践|执行|回去做)/.test(text)) {
    return "pending";
  }
  return "completed";
}

function buildImportanceScore(archive) {
  const summaryScore = buildArchiveSummary(archive).length;
  const statusBonus = buildArchiveStatus(archive) === "pending" ? 400 : 0;
  const sourceBonus = archive.source_session_id ? 60 : 0;
  return summaryScore + statusBonus + sourceBonus;
}

function getStatusCounts(archives) {
  const counts = {all: archives.length, completed: 0, pending: 0};
  archives.forEach((archive) => {
    counts[buildArchiveStatus(archive)] += 1;
  });
  return counts;
}

function getFilteredArchives() {
  const query = normalizeText(archiveState.search);
  return archiveState.archives.filter((archive) => {
    const status = buildArchiveStatus(archive);
    if (archiveState.selectedStatus !== "all" && status !== archiveState.selectedStatus) {
      return false;
    }
    if (!query) {
      return true;
    }
    const haystack = normalizeText(
      [
        archive.title,
        archive.book_title,
        archive.author,
        archive.content,
        archive.source_session_title,
        archive.session_summary,
      ].join("\n"),
    );
    return haystack.includes(query);
  });
}

function sortArchives(archives) {
  const sorted = [...archives];
  if (archiveState.sort === "importance") {
    sorted.sort((left, right) => buildImportanceScore(right) - buildImportanceScore(left));
    return sorted;
  }
  sorted.sort((left, right) => new Date(right.created_at || 0).getTime() - new Date(left.created_at || 0).getTime());
  return sorted;
}

function ensureSelectedArchive() {
  if (archiveState.filteredArchives.length === 0) {
    archiveState.selectedArchiveId = "";
    return;
  }

  const stillVisible = archiveState.filteredArchives.some((item) => item.id === archiveState.selectedArchiveId);
  if (stillVisible) {
    return;
  }
  archiveState.selectedArchiveId = archiveState.filteredArchives[0].id;
}

function getSelectedArchive() {
  return archiveState.filteredArchives.find((item) => item.id === archiveState.selectedArchiveId) || null;
}

function showHelpModalLoading() {
  helpModalBody.innerHTML = '<p class="help-modal-loading">正在加载说明书...</p>';
}

function showHelpModalError(detail) {
  helpModalBody.innerHTML = `
    <div class="help-modal-state">
      <p>读取说明书失败：${safeText(detail)}</p>
      <button type="button" class="secondary-action help-modal-retry" data-help-retry="true">重新加载</button>
    </div>
  `;
}

async function loadHelpManualContent(forceReload = false) {
  if (archiveState.helpManualLoaded && !forceReload) {
    return;
  }
  if (archiveState.helpManualLoadPromise && !forceReload) {
    return archiveState.helpManualLoadPromise;
  }

  showHelpModalLoading();
  archiveState.helpManualLoadPromise = (async () => {
    try {
      const response = await fetchWithTimeout(HELP_MANUAL_ENDPOINT, {}, 30000);
      if (response.status === 401) {
        window.location.href = "/login";
        return;
      }
      if (!response.ok) {
        throw new Error("无法读取用户手册");
      }
      helpModalBody.innerHTML = await response.text();
      archiveState.helpManualLoaded = true;
    } catch (error) {
      archiveState.helpManualLoaded = false;
      showHelpModalError(error instanceof Error ? error.message : "unknown error");
      throw error;
    } finally {
      archiveState.helpManualLoadPromise = null;
    }
  })();
  return archiveState.helpManualLoadPromise;
}

function openHelpModal() {
  helpModal.hidden = false;
  document.body.classList.add("modal-open");
  helpModalClose.focus({preventScroll: true});
  void loadHelpManualContent();
}

function closeHelpModal() {
  if (helpModal.hidden) {
    return;
  }
  helpModal.hidden = true;
  document.body.classList.remove("modal-open");
  helpBtn.focus({preventScroll: true});
}

function handleLogout() {
  return fetchWithTimeout("/auth/logout", {method: "POST"}, 10000).finally(() => {
    window.location.href = "/login";
  });
}

function renderStatusFilters() {
  const counts = getStatusCounts(archiveState.archives);
  const items = [
    {key: "all", label: "全部", count: counts.all},
    {key: "pending", label: "待行动", count: counts.pending},
    {key: "completed", label: "已完成", count: counts.completed},
  ];

  archiveStatusFilters.innerHTML = "";
  items.forEach((item) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `archive-status-pill${archiveState.selectedStatus === item.key ? " is-active" : ""}`;
    button.dataset.status = item.key;

    const label = document.createElement("span");
    label.textContent = item.label;

    const count = document.createElement("strong");
    count.textContent = String(item.count);

    button.append(label, count);
    button.addEventListener("click", () => {
      archiveState.selectedStatus = item.key;
      refreshArchiveBoard();
    });
    archiveStatusFilters.appendChild(button);
  });
}

function updateArchiveBoardCopy() {
  const selectedArchive = getSelectedArchive();
  const statusLabel =
    archiveState.selectedStatus === "pending"
      ? "待行动"
      : archiveState.selectedStatus === "completed"
        ? "已完成"
        : "全部";
  const sortLabel = archiveState.sort === "importance" ? "按重要性排序" : "按时间排序";
  archiveListCount.textContent = String(archiveState.filteredArchives.length);
  archiveActiveFilter.textContent = `${statusLabel} · ${sortLabel} · 共 ${archiveState.filteredArchives.length} 条`;
  archiveContextCaption.textContent = selectedArchive
    ? "帮助你回到当时的思路里。"
    : "选择一条归档，我们就在这里展开它。";
}

function buildArchiveListItem(archive) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = `session-item archive-list-item${archive.id === archiveState.selectedArchiveId ? " is-active" : ""}`;
  button.dataset.archiveId = archive.id;

  const header = document.createElement("div");
  header.className = "archive-list-item-header";

  const phase = document.createElement("span");
  phase.className = "archive-list-item-phase";
  phase.textContent = buildArchiveStatus(archive) === "pending" ? "待行动" : "已完成";

  const date = document.createElement("span");
  date.className = "archive-list-item-date";
  date.textContent = formatShortDate(archive.created_at);

  header.append(phase, date);

  const title = document.createElement("div");
  title.className = "session-title archive-list-item-title";
  title.textContent = safeText(archive.title, buildArchivePhase(archive));

  const meta = document.createElement("div");
  meta.className = "archive-list-item-meta";
  meta.textContent = `${safeText(archive.book_title, "未标注书名")} · ${safeText(archive.author, "作者未填写")}`;

  const preview = document.createElement("p");
  preview.className = "archive-list-item-preview";
  preview.textContent = buildArchiveSummary(archive);

  button.append(header, title, meta, preview);
  button.addEventListener("click", () => {
    selectArchive(archive.id);
  });
  return button;
}

function renderArchiveList() {
  archiveList.innerHTML = "";

  if (archiveState.filteredArchives.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty-text";
    empty.textContent = "这个范围里还没有归档。";
    archiveList.appendChild(empty);
    return;
  }

  archiveState.filteredArchives.forEach((archive) => {
    archiveList.appendChild(buildArchiveListItem(archive));
  });
}

function renderArchiveSummary(archive) {
  archiveDetailContent.innerHTML = "";
  const paragraphs = buildArchiveSummary(archive)
    .split(/\n{2,}/)
    .map((item) => item.trim())
    .filter(Boolean);
  (paragraphs.length ? paragraphs : [buildArchiveSummary(archive)]).forEach((text) => {
    const paragraph = document.createElement("p");
    paragraph.textContent = text;
    archiveDetailContent.appendChild(paragraph);
  });
}

function renderArchiveThreadMessages(messages) {
  archiveDetailThreadMessages.innerHTML = "";
  messages.forEach((message) => {
    const role = message.role === "assistant" ? "assistant" : "user";

    const item = document.createElement("article");
    item.className = `message ${role}`;

    const label = document.createElement("div");
    label.className = "message-label";
    label.textContent = role === "assistant" ? "GUIDANCE" : "REFLECTION";

    const bubble = document.createElement("div");
    bubble.className = "bubble";

    const body = document.createElement("div");
    body.className = "bubble-text";
    body.textContent = safeText(message.content, "");

    bubble.appendChild(body);
    item.append(label, bubble);
    archiveDetailThreadMessages.appendChild(item);
  });
}

function renderArchiveContextState(text) {
  archiveDetailContextState.textContent = text;
}

function renderArchiveDetail() {
  const archive = getSelectedArchive();

  if (!archive) {
    archiveDetailView.hidden = true;
    archiveDetailEmpty.hidden = false;
    archiveDetailThreadMessages.innerHTML = "";
    renderArchiveContextState("");
    return;
  }

  archiveDetailEmpty.hidden = true;
  archiveDetailView.hidden = false;
  archiveDetailPhase.textContent = buildArchivePhase(archive);
  archiveDetailTitle.textContent = safeText(archive.title, buildArchivePhase(archive));
  archiveDetailMeta.textContent = `${formatLongDate(archive.created_at)} · ${safeText(archive.book_title, "未标注书名")} · ${safeText(archive.author, "作者未填写")}`;
  archiveDetailKind.textContent = archive.archive_kind === "manual" ? "手动归档" : safeText(archive.archive_kind);
  archiveDetailStatus.textContent = buildArchiveStatus(archive) === "pending" ? "待行动" : "已完成";
  archiveDetailSession.textContent = `来源会话：${safeText(archive.source_session_title, "未命名会话")}`;

  if (archive.source_session_id) {
    returnSessionLink.href = `/?thread_id=${encodeURIComponent(archive.source_session_id)}`;
    returnSessionLink.hidden = false;
  } else {
    returnSessionLink.hidden = true;
  }

  renderArchiveSummary(archive);
  archiveDetailThreadMessages.innerHTML = "";
  renderArchiveContextState("正在加载聊天上下文...");
}

// 归档页右侧详情复用真实会话消息，按 source_session_id 做缓存，避免同一条归档反复请求。
async function loadArchiveThreadMessages(archive) {
  if (!archive || !archive.source_session_id) {
    archiveDetailThreadMessages.innerHTML = "";
    renderArchiveContextState("这条归档没有可回放的来源会话。");
    return;
  }

  const threadId = archive.source_session_id;
  const cachedMessages = archiveState.threadMessagesCache.get(threadId);
  if (cachedMessages) {
    renderArchiveContextState("");
    renderArchiveThreadMessages(cachedMessages);
    return;
  }

  const requestId = archiveState.activeThreadRequestId + 1;
  archiveState.activeThreadRequestId = requestId;
  archiveDetailThreadMessages.innerHTML = "";
  renderArchiveContextState("正在加载聊天上下文...");

  try {
    const response = await fetchWithTimeout(`/threads/${encodeURIComponent(threadId)}/messages`);
    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }
    if (!response.ok) {
      throw new Error("无法读取来源会话");
    }
    const data = await response.json();
    const messages = data.messages || [];
    archiveState.threadMessagesCache.set(threadId, messages);

    // 只有最新一次点开的归档能更新右侧，避免旧请求回来的时候把当前详情冲掉。
    if (requestId !== archiveState.activeThreadRequestId || archiveState.selectedArchiveId !== archive.id) {
      return;
    }

    if (messages.length === 0) {
      renderArchiveContextState("来源会话里还没有可显示的聊天记录。");
      archiveDetailThreadMessages.innerHTML = "";
      return;
    }

    renderArchiveContextState("");
    renderArchiveThreadMessages(messages);
  } catch (error) {
    if (requestId !== archiveState.activeThreadRequestId || archiveState.selectedArchiveId !== archive.id) {
      return;
    }
    archiveDetailThreadMessages.innerHTML = "";
    renderArchiveContextState(error instanceof Error ? error.message : "读取上下文失败");
  }
}

function selectArchive(archiveId) {
  archiveState.selectedArchiveId = archiveId;
  renderArchiveList();
  renderArchiveDetail();
  void loadArchiveThreadMessages(getSelectedArchive());
}

function refreshArchiveBoard() {
  archiveState.filteredArchives = sortArchives(getFilteredArchives());
  ensureSelectedArchive();

  archiveSortTimeBtn.classList.toggle("is-active", archiveState.sort === "time");
  archiveSortImportanceBtn.classList.toggle("is-active", archiveState.sort === "importance");

  renderStatusFilters();
  renderArchiveList();
  renderArchiveDetail();
  updateArchiveBoardCopy();

  const selectedArchive = getSelectedArchive();
  if (selectedArchive) {
    void loadArchiveThreadMessages(selectedArchive);
  }
}

async function loadArchives() {
  setArchiveStatus("加载中", false);
  const response = await fetchWithTimeout("/archives");
  if (response.status === 401) {
    window.location.href = "/login";
    return;
  }
  if (!response.ok) {
    throw new Error("无法读取归档列表");
  }
  const data = await response.json();
  archiveState.archives = data.archives || [];
  refreshArchiveBoard();
  setArchiveStatus("就绪");
}

function showComingSoon() {
  showTemporaryArchiveStatus("功能正在实现中");
}

function announceThemeChange(theme) {
  showTemporaryArchiveStatus(theme === "dark" ? "已切换到暗色" : "已切换到浅色");
}

archiveSearchInput.addEventListener("input", () => {
  archiveState.search = archiveSearchInput.value || "";
  refreshArchiveBoard();
});

archiveSortTimeBtn.addEventListener("click", () => {
  archiveState.sort = "time";
  refreshArchiveBoard();
});

archiveSortImportanceBtn.addEventListener("click", () => {
  archiveState.sort = "importance";
  refreshArchiveBoard();
});

if (window.__readingTheme) {
  // 归档页和主界面共享同一份主题持久化状态，避免两页切换后出现色彩断层。
  window.__readingTheme.initThemeToggle(archiveThemeToggleBtn, {onThemeChange: announceThemeChange});
}
archiveUserMenuBtn.addEventListener("click", showComingSoon);

helpBtn.addEventListener("click", openHelpModal);
if (settingsBtn) {
  settingsBtn.addEventListener("click", () => {
    window.location.href = "/settings";
  });
}
logoutBtn.addEventListener("click", () => {
  void handleLogout();
});
helpModalClose.addEventListener("click", closeHelpModal);
helpModal.addEventListener("click", (event) => {
  const target = event.target;
  if (target instanceof HTMLElement && target.dataset.helpClose === "backdrop") {
    closeHelpModal();
  }
});
helpModalBody.addEventListener("click", (event) => {
  const target = event.target;
  if (target instanceof HTMLElement && target.closest("[data-help-retry='true']")) {
    void loadHelpManualContent(true);
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !helpModal.hidden) {
    closeHelpModal();
  }
});

loadArchives().catch((error) => {
  setArchiveStatus("失败", false);
  archiveState.archives = [];
  archiveState.filteredArchives = [];
  archiveList.innerHTML = `<p class="empty-text">${safeText(error instanceof Error ? error.message : "unknown error")}</p>`;
  archiveListCount.textContent = "0";
  archiveActiveFilter.textContent = "归档列表加载失败";
  archiveDetailView.hidden = true;
  archiveDetailEmpty.hidden = false;
  archiveDetailEmpty.innerHTML = `
    <p class="eyebrow">归档详情</p>
    <h3>归档页加载失败</h3>
    <p>${safeText(error instanceof Error ? error.message : "unknown error")}</p>
  `;
});
