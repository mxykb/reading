const form = document.getElementById("chat-form");
const submitBtn = document.getElementById("submit-btn");
const generateCardBtn = document.getElementById("generate-card-btn");
const refreshBtn = document.getElementById("refresh-btn");
const logoutBtn = document.getElementById("logout-btn");
const uploadInput = document.getElementById("document-file");

const threadInput = document.getElementById("thread-id");
const modeSelect = document.getElementById("mode");
const bookTitleInput = document.getElementById("book-title");
const authorInput = document.getElementById("author");
const messageInput = document.getElementById("message");

const chatStream = document.getElementById("chat-stream");
const cardsList = document.getElementById("cards-list");
const cardsCount = document.getElementById("cards-count");
const requestStatus = document.getElementById("request-status");

const DEFAULT_TIMEOUT_MS = 130000;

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

async function fetchWithTimeout(path, options = {}, timeoutMs = DEFAULT_TIMEOUT_MS) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(path, {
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
  const message = messageInput.value.trim();
  if (!message) {
    return;
  }

  const threadId = ensureThreadId();
  appendMessage("user", message);
  messageInput.value = "";
  messageInput.style.height = "auto";

  setBusy(true);
  setStatus("思考中");

  try {
    const response = await fetchWithTimeout("/chat", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        thread_id: threadId,
        message,
        book_title: bookTitleInput.value || null,
        author: authorInput.value || null,
        mode: null,
      }),
    });
    const data = await response.json();
    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }
    if (!response.ok) {
      throw new Error(data.detail || "请求失败");
    }
    appendMessage("assistant", safeText(data.response));
    setStatus("就绪");
  } catch (error) {
    appendMessage("assistant", `请求失败：${error instanceof Error ? error.message : "unknown error"}`);
    setStatus("失败");
  } finally {
    setBusy(false);
  }
}

async function generateCard() {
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
    setStatus("已归档");
  } catch (error) {
    appendMessage("assistant", `归档失败：${error instanceof Error ? error.message : "unknown error"}`);
    setStatus("失败");
  } finally {
    setBusy(false);
  }
}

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

messageInput.addEventListener("input", () => {
  messageInput.style.height = "auto";
  messageInput.style.height = `${Math.min(messageInput.scrollHeight, 160)}px`;
});

form.addEventListener("submit", submitChat);
generateCardBtn.addEventListener("click", generateCard);
refreshBtn.addEventListener("click", () => refreshCards().catch((error) => {
  appendMessage("assistant", `刷新失败：${error instanceof Error ? error.message : "unknown error"}`);
}));
uploadInput.addEventListener("change", uploadDocument);
logoutBtn.addEventListener("click", handleLogout);

threadInput.value = `thread-${Date.now()}`;
appendMessage("assistant", "今天从哪一段文字开始？");
refreshCards().catch(() => setStatus("就绪"));
