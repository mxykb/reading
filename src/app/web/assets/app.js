const form = document.getElementById("chat-form");
const submitBtn = document.getElementById("submit-btn");
const newThreadBtn = document.getElementById("new-thread-btn");
const logoutBtn = document.getElementById("logout-btn");
const uploadInput = document.getElementById("document-file");

const bookTitleInput = document.getElementById("book-title");
const authorInput = document.getElementById("author");
const messageInput = document.getElementById("message");

const chatStream = document.getElementById("chat-stream");
const sessionsList = document.getElementById("sessions-list");
const sessionsCount = document.getElementById("sessions-count");
const requestStatus = document.getElementById("request-status");

const DEFAULT_TIMEOUT_MS = 130000;
// 主界面不再暴露会话 ID 输入框，因此当前线程只在前端内存里维护。
let currentThreadId = "";

function ensureThreadId() {
  if (currentThreadId) {
    return currentThreadId;
  }
  currentThreadId = `thread-${Date.now()}`;
  return currentThreadId;
}

function setStatus(text) {
  requestStatus.textContent = text;
}

function setBusy(isBusy, label = "发送") {
  submitBtn.disabled = isBusy;
  submitBtn.textContent = isBusy ? "等待中" : label;
}

function safeText(value) {
  if (value === null || value === undefined || value === "") {
    return "-";
  }
  return String(value);
}

function buildApiUrl(path) {
  return path;
}

function buildWebSocketUrl(path) {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const host = window.location.host || "127.0.0.1:8000";
  return `${protocol}//${host}${path}`;
}

// 所有普通 HTTP 请求统一走同一个超时包装，避免某个接口卡死后界面一直没有反馈。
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

function createThreadId() {
  return `thread-${Date.now()}`;
}

// 新会话会立刻切到一个新的 thread_id，并把聊天区重置到初始引导状态。
function startNewThread(showGreeting = true) {
  currentThreadId = createThreadId();
  clearChatStream();
  if (showGreeting) {
    appendMessage("assistant", "今天从哪一段文字开始？");
  }
  renderSessions(window.__readingSessions || []);
  setStatus("就绪");
}

// WebSocket 对话被封装成一个 Promise：
// - accepted / chunk 通过回调实时驱动 UI
// - done 统一 resolve
// - error / close / timeout 统一 reject
// 这样调用方只需要处理一次成功/失败分支，同时还能拿到流式增量内容。
function sendChatOverWebSocket(payload, handlers = {}) {
  return new Promise((resolve, reject) => {
    const socket = new WebSocket(buildWebSocketUrl("/ws/chat"));
    let settled = false;
    const timer = setTimeout(() => {
      finishWithError(new Error(`请求超时（>${Math.floor(DEFAULT_TIMEOUT_MS / 1000)}s）`));
    }, DEFAULT_TIMEOUT_MS);

    // Promise 一旦 settle，就把所有事件监听和超时计时器一起回收，避免重复响应。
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

    // 只有连接真正建立后才发送首包，避免浏览器在 CONNECTING 状态下丢消息。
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

      // 普通聊天只关心四类协议事件：accepted / chunk / done / error。
      // 其它事件一律视为协议不兼容，直接走失败分支，避免界面停在半完成状态。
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

// 历史会话列表始终以服务端返回结果为准，前端只负责高亮当前会话并回放消息。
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
    const button = document.createElement("button");
    button.type = "button";
    button.className = `session-item${thread.id === activeThreadId ? " active" : ""}`;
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
  renderSessions(window.__readingSessions || []);
  setStatus("就绪");
}

// 发送动作先把用户气泡落到界面上，再去建立 WebSocket，
// 这样即使网络稍慢，用户也能立刻看到“消息已经发出”的反馈。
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

// 上传流程单独走 FormData，保持和聊天主链路隔离，避免文件上传影响当前会话状态。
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
  messageInput.style.height = `${Math.min(messageInput.scrollHeight, 160)}px`;
});

form.addEventListener("submit", submitChat);
newThreadBtn.addEventListener("click", startNewThread);
uploadInput.addEventListener("change", uploadDocument);
logoutBtn.addEventListener("click", handleLogout);

startNewThread();
loadSessions().catch(() => setStatus("就绪"));
