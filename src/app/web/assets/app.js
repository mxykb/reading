const form = document.getElementById("chat-form");
const submitBtn = document.getElementById("submit-btn");
const newThreadBtn = document.getElementById("new-thread-btn");
const generateCardBtn = document.getElementById("generate-card-btn");
const refreshBtn = document.getElementById("refresh-btn");
const logoutBtn = document.getElementById("logout-btn");
const uploadInput = document.getElementById("document-file");

const threadInput = document.getElementById("thread-id");
const modeSelect = document.getElementById("mode");
const bookTitleInput = document.getElementById("book-title");
const authorInput = document.getElementById("author");
const messageInput = document.getElementById("message");
const apiBaseInput = document.getElementById("api-base");

const chatStream = document.getElementById("chat-stream");
const sessionsList = document.getElementById("sessions-list");
const sessionsCount = document.getElementById("sessions-count");
const cardsList = document.getElementById("cards-list");
const cardsCount = document.getElementById("cards-count");
const requestStatus = document.getElementById("request-status");

const DEFAULT_TIMEOUT_MS = 130000;
const API_BASE_STORAGE_KEY = "reading_assistant_api_base";

function ensureThreadId() {
  const raw = (threadInput.value || "").trim();
  if (raw) {
    return raw;
  }
  const generated = `thread-${Date.now()}`;
  threadInput.value = generated;
  return generated;
}

function setStatus(text) {
  requestStatus.textContent = text;
}

function setBusy(isBusy, label = "发送") {
  submitBtn.disabled = isBusy;
  generateCardBtn.disabled = isBusy;
  submitBtn.textContent = isBusy ? "等待中" : label;
}

function safeText(value) {
  if (value === null || value === undefined || value === "") {
    return "-";
  }
  return String(value);
}

function normalizeApiBase(raw) {
  const value = (raw || "").trim();
  if (!value) {
    return "";
  }
  return value.replace(/\/+$/, "");
}

function getApiBase() {
  const fromInput = normalizeApiBase(apiBaseInput ? apiBaseInput.value : "");
  if (fromInput) {
    return fromInput;
  }
  const fromStorage = normalizeApiBase(window.localStorage.getItem(API_BASE_STORAGE_KEY) || "");
  if (fromStorage) {
    return fromStorage;
  }
  return "";
}

function persistApiBase() {
  const base = normalizeApiBase(apiBaseInput ? apiBaseInput.value : "");
  if (!base) {
    window.localStorage.removeItem(API_BASE_STORAGE_KEY);
    return;
  }
  window.localStorage.setItem(API_BASE_STORAGE_KEY, base);
}

function buildApiUrl(path) {
  const base = getApiBase();
  return base ? `${base}${path}` : path;
}

function buildWebSocketUrl(path) {
  const base = getApiBase();
  if (base) {
    const url = new URL(path, base);
    url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
    return url.toString();
  }

  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const host = window.location.host || "127.0.0.1:8000";
  return `${protocol}//${host}${path}`;
}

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
      throw new Error(`请求超时（>${Math.floor(timeoutMs / 1000)}s）`);
    }
    throw error;
  } finally {
    clearTimeout(timer);
  }
}

function appendMessage(role, content) {
  const item = document.createElement("article");
  item.className = `message ${role}`;

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = content;

  item.appendChild(bubble);
  chatStream.appendChild(item);
  chatStream.scrollTop = chatStream.scrollHeight;
  return bubble;
}

function clearChatStream() {
  chatStream.innerHTML = "";
}

function updateMessageBubble(bubble, content) {
  bubble.textContent = content;
  chatStream.scrollTop = chatStream.scrollHeight;
}

function startNewThread() {
  threadInput.value = `thread-${Date.now()}`;
  clearChatStream();
  appendMessage("assistant", "今天从哪一段文字开始？");
  renderSessions(window.__readingSessions || []);
  refreshCards().catch(() => setStatus("就绪"));
}

function sendChatOverWebSocket(payload, handlers = {}) {
  return new Promise((resolve, reject) => {
    const socket = new WebSocket(buildWebSocketUrl("/ws/chat"));
    let settled = false;
    const timer = setTimeout(() => {
      finishWithError(new Error(`请求超时（>${Math.floor(DEFAULT_TIMEOUT_MS / 1000)}s）`));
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
      finishWithError(new Error("WebSocket 连接失败，请检查后端地址和服务状态"));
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

function renderCards(cards) {
  cardsList.innerHTML = "";
  cardsCount.textContent = String((cards || []).length);
  if (!cards || cards.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty-text";
    empty.textContent = "还没有归档的成长卡片";
    cardsList.appendChild(empty);
    return;
  }

  cards.forEach((card) => {
    const item = document.createElement("article");
    item.className = "card-item";
    const title = document.createElement("h3");
    title.textContent = safeText(card.title);
    const summary = document.createElement("p");
    summary.textContent = safeText(card.summary);
    const action = document.createElement("small");
    action.textContent = `微行动：${safeText(card.micro_action)}`;
    item.append(title, summary, action);
    cardsList.appendChild(item);
  });
}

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

  const currentThreadId = ensureThreadId();
  threads.forEach((thread) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `session-item${thread.id === currentThreadId ? " active" : ""}`;
    const title = document.createElement("span");
    title.textContent = safeText(thread.title);
    const meta = document.createElement("small");
    meta.textContent = `${thread.message_count || 0} 条消息`;
    button.append(title, meta);
    button.addEventListener("click", () => {
      loadThreadMessages(thread.id).catch((error) => {
        appendMessage("assistant", `读取会话失败：${error instanceof Error ? error.message : "unknown error"}`);
        setStatus("失败");
      });
    });
    sessionsList.appendChild(button);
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
  threadInput.value = threadId;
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
  await refreshCards();
  renderSessions(window.__readingSessions || []);
  setStatus("就绪");
}

async function refreshCards() {
  const threadId = ensureThreadId();
  setStatus("读取卡片");
  const response = await fetchWithTimeout(`/threads/${encodeURIComponent(threadId)}/cards`);
  if (response.status === 401) {
    window.location.href = "/login";
    return;
  }
  if (!response.ok) {
    throw new Error("无法读取成长卡片");
  }
  const data = await response.json();
  renderCards(data.cards || []);
  setStatus("就绪");
}

async function submitChat(event) {
  event.preventDefault();
  persistApiBase();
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

async function generateCard() {
  persistApiBase();
  const threadId = ensureThreadId();
  setBusy(true, "发送");
  setStatus("归档中");
  try {
    const response = await fetchWithTimeout(`/threads/${encodeURIComponent(threadId)}/cards/generate`, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        book_title: bookTitleInput.value || null,
        author: authorInput.value || null,
        mode: modeSelect.value || null,
      }),
    });
    const data = await response.json();
    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }
    if (!response.ok) {
      throw new Error(data.detail || "生成失败");
    }
    appendMessage("assistant", safeText(data.response));
    await refreshCards();
    await loadSessions();
    setStatus("已归档");
  } catch (error) {
    appendMessage("assistant", `归档失败：${error instanceof Error ? error.message : "unknown error"}`);
    setStatus("失败");
  } finally {
    setBusy(false);
  }
}

async function uploadDocument() {
  persistApiBase();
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
  persistApiBase();
  try {
    await fetchWithTimeout("/auth/logout", {method: "POST"}, 10000);
  } finally {
    window.location.href = "/login";
  }
}

messageInput.addEventListener("input", () => {
  messageInput.style.height = "auto";
  messageInput.style.height = `${Math.min(messageInput.scrollHeight, 160)}px`;
});

form.addEventListener("submit", submitChat);
newThreadBtn.addEventListener("click", startNewThread);
generateCardBtn.addEventListener("click", generateCard);
refreshBtn.addEventListener("click", () => refreshCards().catch((error) => {
  appendMessage("assistant", `刷新失败：${error instanceof Error ? error.message : "unknown error"}`);
}));
uploadInput.addEventListener("change", uploadDocument);
logoutBtn.addEventListener("click", handleLogout);

if (apiBaseInput) {
  apiBaseInput.value = window.localStorage.getItem(API_BASE_STORAGE_KEY) || "";
  apiBaseInput.addEventListener("change", persistApiBase);
}

threadInput.value = `thread-${Date.now()}`;
appendMessage("assistant", "今天从哪一段文字开始？");
refreshCards().catch(() => setStatus("就绪"));
loadSessions().catch(() => setStatus("就绪"));
