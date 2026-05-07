const form = document.getElementById("chat-form");
const submitBtn = document.getElementById("submit-btn");
const newThreadBtn = document.getElementById("new-thread-btn");
const archiveThreadBtn = document.getElementById("archive-thread-btn");
const helpBtn = document.getElementById("help-btn");
const logoutBtn = document.getElementById("logout-btn");
const uploadInput = document.getElementById("document-file");

const bookTitleInput = document.getElementById("book-title");
const authorInput = document.getElementById("author");
const messageInput = document.getElementById("message");

const chatStream = document.getElementById("chat-stream");
const chatColumn = chatStream.querySelector(".reading-column") || chatStream;
const sessionsList = document.getElementById("sessions-list");
const sessionsCount = document.getElementById("sessions-count");
const archivesList = document.getElementById("archives-list");
const archivesCount = document.getElementById("archives-count");
const requestStatus = document.getElementById("request-status");
const comingSoonTriggers = document.querySelectorAll("[data-coming-soon]");
const helpModal = document.getElementById("help-modal");
const helpModalBody = document.getElementById("help-modal-body");
const helpModalClose = document.getElementById("help-modal-close");

const DEFAULT_TIMEOUT_MS = 130000;
const COMING_SOON_NOTICE_MS = 2200;
const HELP_MANUAL_ENDPOINT = "/help/user-manual";
// 主界面不暴露 thread_id 输入框，当前会话只在前端状态中维护。
let currentThreadId = "";
let persistedStatusText = requestStatus.textContent || "就绪";
let statusNoticeTimer = null;
let helpManualLoaded = false;
let helpManualLoadPromise = null;

function ensureThreadId() {
  if (currentThreadId) {
    return currentThreadId;
  }
  currentThreadId = `thread-${Date.now()}`;
  return currentThreadId;
}

function clearTemporaryStatusNotice() {
  if (statusNoticeTimer) {
    clearTimeout(statusNoticeTimer);
    statusNoticeTimer = null;
  }
}

function setStatus(text) {
  clearTemporaryStatusNotice();
  persistedStatusText = text;
  requestStatus.textContent = text;
}

// 视觉稿里保留了若干尚未接通业务的标签页入口，点击时统一提示“实现中”，避免用户误以为页面失效。
function showComingSoon() {
  clearTemporaryStatusNotice();
  requestStatus.textContent = "功能正在实现中";
  statusNoticeTimer = window.setTimeout(() => {
    requestStatus.textContent = persistedStatusText;
    statusNoticeTimer = null;
  }, COMING_SOON_NOTICE_MS);
}

function setBusy(isBusy, label = "发送") {
  submitBtn.disabled = isBusy;
  archiveThreadBtn.disabled = isBusy;
  submitBtn.textContent = isBusy ? "发送中..." : label;
}

function safeText(value) {
  if (value === null || value === undefined || value === "") {
    return "-";
  }
  return String(value);
}

function formatShortDate(value) {
  if (!value) {
    return "刚刚";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "刚刚";
  }
  return new Intl.DateTimeFormat("zh-CN", {month: "short", day: "numeric"}).format(date);
}

function buildApiUrl(path) {
  return path;
}

function buildWebSocketUrl(path) {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const host = window.location.host || "127.0.0.1:8000";
  return `${protocol}//${host}${path}`;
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

// 帮助弹窗直接读取仓库里的用户手册渲染结果，避免前端维护另一份说明文案。
async function loadHelpManualContent(forceReload = false) {
  if (helpManualLoaded && !forceReload) {
    return;
  }
  if (helpManualLoadPromise && !forceReload) {
    return helpManualLoadPromise;
  }

  showHelpModalLoading();
  helpManualLoadPromise = (async () => {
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
      helpManualLoaded = true;
    } catch (error) {
      helpManualLoaded = false;
      showHelpModalError(error instanceof Error ? error.message : "unknown error");
      throw error;
    } finally {
      helpManualLoadPromise = null;
    }
  })();
  return helpManualLoadPromise;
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

// 所有普通 HTTP 请求统一走同一个超时包装，避免接口卡住后界面一直没有反馈。
async function fetchWithTimeout(path, options = {}, timeoutMs = DEFAULT_TIMEOUT_MS) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(buildApiUrl(path), {
      ...options,
      signal: controller.signal,
    });
    return response;
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new Error(`请求超时（${Math.floor(timeoutMs / 1000)}s）`);
    }
    throw error;
  } finally {
    clearTimeout(timer);
  }
}

function appendMessage(role, content) {
  const item = document.createElement("article");
  item.className = `message ${role}`;

  const label = document.createElement("div");
  label.className = "message-label";
  label.append(document.createTextNode(role === "assistant" ? "GUIDANCE" : "REFLECTION"));

  const bubble = document.createElement("div");
  bubble.className = "bubble";

  const body = document.createElement("div");
  body.className = "bubble-text";
  body.textContent = content;

  bubble.appendChild(body);
  item.append(label, bubble);
  chatColumn.appendChild(item);
  chatStream.scrollTop = chatStream.scrollHeight;
  return body;
}

function clearChatStream() {
  chatColumn.innerHTML = "";
}

function updateMessageBubble(node, content) {
  node.textContent = content;
  chatStream.scrollTop = chatStream.scrollHeight;
}

function createThreadId() {
  return `thread-${Date.now()}`;
}

function applyThreadContext(thread) {
  if (!thread) {
    return;
  }
  bookTitleInput.value = thread.book_title || "";
  authorInput.value = thread.author || "";
}

// 新会话只切换前端当前 thread_id；真正的会话记录会在第一条消息落库后出现在侧边栏。
function startNewThread(showGreeting = true) {
  currentThreadId = createThreadId();
  clearChatStream();
  if (showGreeting) {
    appendMessage("assistant", "今天从哪一段文字开始？你可以贴一句摘抄，也可以直接说出你的困惑。");
  }
  renderSessions(window.__readingSessions || []);
  setStatus("就绪");
}

// WebSocket 对话封装成 Promise，accepted/chunk/done/error 分别驱动 UI 状态。
function sendChatOverWebSocket(payload, handlers = {}) {
  return new Promise((resolve, reject) => {
    const socket = new WebSocket(buildWebSocketUrl("/ws/chat"));
    let settled = false;
    const timer = setTimeout(() => {
      finishWithError(new Error(`请求超时（${Math.floor(DEFAULT_TIMEOUT_MS / 1000)}s）`));
    }, DEFAULT_TIMEOUT_MS);

    function cleanup() {
      clearTimeout(timer);
      socket.removeEventListener("open", handleOpen);
      socket.removeEventListener("message", handleMessage);
      socket.removeEventListener("error", handleError);
      socket.removeEventListener("close", handleClose);
    }

    function finishWithError(error) {
      if (settled) {
        return;
      }
      settled = true;
      cleanup();
      try {
        socket.close();
      } catch (_) {
        // Closing an already-failed socket is harmless.
      }
      reject(error);
    }

    function finishWithData(data) {
      if (settled) {
        return;
      }
      settled = true;
      cleanup();
      socket.close();
      resolve(data);
    }

    function handleOpen() {
      socket.send(JSON.stringify(payload));
    }

    function handleMessage(event) {
      let data;
      try {
        data = JSON.parse(event.data);
      } catch (_) {
        finishWithError(new Error("WebSocket 响应不是合法 JSON"));
        return;
      }

      if (data.type === "accepted") {
        if (handlers.onAccepted) {
          handlers.onAccepted(data);
        }
        return;
      }

      if (data.type === "chunk") {
        if (handlers.onChunk) {
          handlers.onChunk(data.content || "");
        }
        return;
      }

      if (data.type === "done") {
        finishWithData(data);
        return;
      }

      if (data.type === "error") {
        const error = new Error(data.detail || "请求失败");
        error.status = data.status;
        finishWithError(error);
        return;
      }

      finishWithError(new Error(`未知 WebSocket 事件：${safeText(data.type)}`));
    }

    function handleError() {
      finishWithError(new Error("WebSocket 连接失败，请检查服务状态"));
    }

    function handleClose(event) {
      if (!settled) {
        finishWithError(new Error(`WebSocket 已断开（${event.code || "unknown"}）`));
      }
    }

    socket.addEventListener("open", handleOpen);
    socket.addEventListener("message", handleMessage);
    socket.addEventListener("error", handleError);
    socket.addEventListener("close", handleClose);
  });
}

// 会话列表沿用后端真实数据，但用卡片化结构表达“可继续的阅读阶段”。
function renderSessions(threads) {
  window.__readingSessions = threads || [];
  sessionsList.innerHTML = "";
  sessionsCount.textContent = String(window.__readingSessions.length);
  if (!threads || threads.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty-text";
    empty.textContent = "还没有聊天会话";
    sessionsList.appendChild(empty);
    return;
  }

  const activeThreadId = ensureThreadId();
  threads.forEach((thread) => {
    const item = document.createElement("div");
    item.className = `session-item-wrap${thread.id === activeThreadId ? " active" : ""}`;

    const button = document.createElement("button");
    button.type = "button";
    button.className = "session-item";

    const title = document.createElement("div");
    title.className = "session-title";
    title.textContent = safeText(thread.title);

    const meta = document.createElement("div");
    meta.className = "session-meta";
    meta.textContent = `${thread.message_count || 0} 条消息 · ${formatShortDate(thread.last_message_at || thread.updated_at)}`;

    button.append(title, meta);
    button.addEventListener("click", () => {
      loadThreadMessages(thread.id).catch((error) => {
        appendMessage("assistant", `读取会话失败：${error instanceof Error ? error.message : "unknown error"}`);
        setStatus("失败");
      });
    });

    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "session-delete-btn";
    deleteButton.textContent = "删除";
    deleteButton.title = "从侧边栏隐藏这个会话";
    deleteButton.addEventListener("click", (event) => {
      event.stopPropagation();
      deleteThread(thread.id).catch((error) => {
        appendMessage("assistant", `删除会话失败：${error instanceof Error ? error.message : "unknown error"}`);
        setStatus("失败");
      });
    });

    item.append(button, deleteButton);
    sessionsList.appendChild(item);
  });
}

async function loadSessions() {
  const response = await fetchWithTimeout("/threads");
  if (response.status === 401) {
    window.location.href = "/login";
    return;
  }
  if (!response.ok) {
    throw new Error("无法读取历史会话");
  }
  const data = await response.json();
  renderSessions(data.threads || []);
}

function renderThreadMessages(messages) {
  clearChatStream();
  if (!messages || messages.length === 0) {
    appendMessage("assistant", "这个会话还没有消息，可以直接继续聊。");
    return;
  }
  messages.forEach((message) => {
    appendMessage(message.role === "assistant" ? "assistant" : "user", safeText(message.content));
  });
}

async function loadThreadMessages(threadId) {
  currentThreadId = threadId;
  setStatus("读取会话");
  const response = await fetchWithTimeout(`/threads/${encodeURIComponent(threadId)}/messages`);
  if (response.status === 401) {
    window.location.href = "/login";
    return;
  }
  if (!response.ok) {
    throw new Error("无法读取会话内容");
  }
  const data = await response.json();
  renderThreadMessages(data.messages || []);
  const thread = (window.__readingSessions || []).find((item) => item.id === threadId);
  applyThreadContext(thread);
  renderSessions(window.__readingSessions || []);
  setStatus("就绪");
}

async function deleteThread(threadId) {
  const response = await fetchWithTimeout(`/threads/${encodeURIComponent(threadId)}`, {method: "DELETE"}, 30000);
  if (response.status === 401) {
    window.location.href = "/login";
    return;
  }
  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    throw new Error(data.detail || "无法删除会话");
  }
  if (currentThreadId === threadId) {
    startNewThread();
  }
  await loadSessions();
  setStatus("已删除");
}

function renderArchives(archives) {
  window.__readingArchives = archives || [];
  archivesList.innerHTML = "";
  archivesCount.textContent = String(window.__readingArchives.length);
  if (!archives || archives.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty-text";
    empty.textContent = "还没有读书归档";
    archivesList.appendChild(empty);
    return;
  }

  archives.forEach((archive) => {
    const item = document.createElement("article");
    item.className = "archive-item";

    const card = document.createElement("div");
    card.className = "archive-card";

    const meta = document.createElement("div");
    meta.className = "archive-meta";
    meta.textContent = `${formatShortDate(archive.created_at)} · ${safeText(archive.source_session_title)}`;

    const title = document.createElement("h3");
    title.textContent = safeText(archive.title);

    const content = document.createElement("p");
    content.textContent = safeText(archive.content);

    card.append(meta, title, content);
    item.appendChild(card);

    const context = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = "查看当时会话上下文";
    const body = document.createElement("pre");
    body.textContent = safeText(archive.session_summary);
    context.append(summary, body);
    item.appendChild(context);

    archivesList.appendChild(item);
  });
}

async function loadArchives() {
  const response = await fetchWithTimeout("/archives");
  if (response.status === 401) {
    window.location.href = "/login";
    return;
  }
  if (!response.ok) {
    throw new Error("无法读取读书归档");
  }
  const data = await response.json();
  renderArchives(data.archives || []);
}

async function archiveCurrentThread() {
  const threadId = ensureThreadId();
  setBusy(true);
  setStatus("归档中");
  try {
    const response = await fetchWithTimeout(`/threads/${encodeURIComponent(threadId)}/archive`, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        book_title: bookTitleInput.value || null,
        author: authorInput.value || null,
      }),
    });
    const data = await response.json();
    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }
    if (!response.ok) {
      throw new Error(data.detail || "归档失败");
    }
    appendMessage("assistant", `已归档：${data.archive.title}\n\n${data.archive.content}`);
    await loadArchives();
    setStatus("已归档");
  } catch (error) {
    appendMessage("assistant", `归档失败：${error instanceof Error ? error.message : "unknown error"}`);
    setStatus("失败");
  } finally {
    setBusy(false);
  }
}

// 发送动作先把用户气泡落到界面上，再建立 WebSocket，保证点击后立刻有反馈。
async function submitChat(event) {
  event.preventDefault();
  const message = messageInput.value.trim();
  if (!message) {
    return;
  }

  const threadId = ensureThreadId();
  appendMessage("user", message);
  messageInput.value = "";
  messageInput.style.height = "auto";
  const assistantBubble = appendMessage("assistant", "连接中...");

  setBusy(true);
  setStatus("连接中");

  try {
    let assistantText = "";
    const data = await sendChatOverWebSocket(
      {
        thread_id: threadId,
        message,
        book_title: bookTitleInput.value || null,
        author: authorInput.value || null,
        mode: null,
      },
      {
        onAccepted: () => setStatus("已发送"),
        onChunk: (chunk) => {
          assistantText += chunk;
          updateMessageBubble(assistantBubble, assistantText || "思考中...");
          setStatus("接收中");
        },
      },
    );
    if (!assistantText) {
      updateMessageBubble(assistantBubble, safeText(data.response));
    }
    await loadSessions();
    if (data.archive) {
      await loadArchives();
    }
    setStatus("就绪");
  } catch (error) {
    if (error && error.status === 401) {
      window.location.href = "/login";
      return;
    }
    updateMessageBubble(assistantBubble, `请求失败：${error instanceof Error ? error.message : "unknown error"}`);
    setStatus("失败");
  } finally {
    setBusy(false);
  }
}

// 上传流程与聊天主链路隔离，避免文件上传状态影响当前会话。
async function uploadDocument() {
  const file = uploadInput.files && uploadInput.files[0];
  if (!file) {
    return;
  }
  const body = new FormData();
  body.append("file", file);
  setStatus("上传中");
  try {
    const response = await fetchWithTimeout("/documents/upload", {
      method: "POST",
      body,
    }, 60000);
    const data = await response.json();
    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }
    if (!response.ok) {
      throw new Error(data.detail || "上传失败");
    }
    appendMessage("assistant", `文档已上传：${data.filename}\n存储位置：${data.storage_backend} / ${data.object_name}`);
    setStatus("就绪");
  } catch (error) {
    appendMessage("assistant", `上传失败：${error instanceof Error ? error.message : "unknown error"}`);
    setStatus("失败");
  } finally {
    uploadInput.value = "";
  }
}

async function handleLogout() {
  try {
    await fetchWithTimeout("/auth/logout", {method: "POST"}, 10000);
  } finally {
    window.location.href = "/login";
  }
}

// 输入框高度跟随内容增长，但限制最大高度，避免长文本把发送按钮挤出视口。
messageInput.addEventListener("input", () => {
  messageInput.style.height = "auto";
  messageInput.style.height = `${Math.min(messageInput.scrollHeight, 180)}px`;
});

form.addEventListener("submit", submitChat);
newThreadBtn.addEventListener("click", () => startNewThread());
archiveThreadBtn.addEventListener("click", archiveCurrentThread);
uploadInput.addEventListener("change", uploadDocument);
helpBtn.addEventListener("click", openHelpModal);
logoutBtn.addEventListener("click", handleLogout);
comingSoonTriggers.forEach((trigger) => {
  trigger.addEventListener("click", showComingSoon);
});
helpModalClose.addEventListener("click", closeHelpModal);
helpModal.addEventListener("click", (event) => {
  const target = event.target;
  if (!(target instanceof HTMLElement)) {
    return;
  }
  if (target.dataset.helpClose === "backdrop") {
    closeHelpModal();
  }
});
helpModalBody.addEventListener("click", (event) => {
  const target = event.target;
  if (!(target instanceof HTMLElement)) {
    return;
  }
  if (target.closest("[data-help-retry='true']")) {
    void loadHelpManualContent(true);
  }
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !helpModal.hidden) {
    closeHelpModal();
  }
});

startNewThread();
loadSessions().catch(() => setStatus("就绪"));
loadArchives().catch(() => setStatus("就绪"));
