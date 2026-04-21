const form = document.getElementById("chat-form");
const submitBtn = document.getElementById("submit-btn");
const sampleBtn = document.getElementById("sample-btn");
const refreshBtn = document.getElementById("refresh-btn");
const logoutBtn = document.getElementById("logout-btn");

const threadInput = document.getElementById("thread-id");
const modeSelect = document.getElementById("mode");
const bookTitleInput = document.getElementById("book-title");
const authorInput = document.getElementById("author");
const messageInput = document.getElementById("message");
const apiBaseInput = document.getElementById("api-base");

const modeBadge = document.getElementById("mode-badge");
const responsePanel = document.getElementById("response-markdown");
const analysisPanel = document.getElementById("analysis-json");
const growthCardPanel = document.getElementById("growth-card-panel");
const memoryList = document.getElementById("memory-list");
const cardsList = document.getElementById("cards-list");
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

function setLoading(isLoading) {
  submitBtn.disabled = isLoading;
  submitBtn.textContent = isLoading ? "生成中..." : "生成成长卡片";
}

function safeText(value) {
  if (value === null || value === undefined) {
    return "-";
  }
  return String(value);
}

function setStatus(text) {
  if (requestStatus) {
    requestStatus.textContent = `请求状态: ${text}`;
  }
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
  if (!base) {
    return path;
  }
  return `${base}${path}`;
}

async function fetchWithTimeout(path, options = {}, timeoutMs = DEFAULT_TIMEOUT_MS) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const url = buildApiUrl(path);
    console.info("[reading-ui] fetch", { url, method: options.method || "GET" });
    const response = await fetch(url, {
      ...options,
      signal: controller.signal,
    });
    return response;
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new Error(`请求超时（>${Math.floor(timeoutMs / 1000)}s），请检查后端是否可达或模型是否卡住`);
    }
    throw error;
  } finally {
    clearTimeout(timer);
  }
}

function renderGrowthCard(card) {
  if (!card) {
    growthCardPanel.textContent = "暂无卡片";
    return;
  }
  growthCardPanel.textContent = [
    `标题: ${safeText(card.title)}`,
    `模式: ${safeText(card.mode)}`,
    `摘要: ${safeText(card.summary)}`,
    `成长主题: ${(card.growth_themes || []).join("、") || "-"}`,
    `反思问题: ${(card.reflection_questions || []).join(" | ") || "-"}`,
    `微行动: ${safeText(card.micro_action)}`,
    `创建时间: ${safeText(card.created_at)}`,
  ].join("\n");
}

function renderList(target, rows, emptyText) {
  target.innerHTML = "";
  if (!rows || rows.length === 0) {
    const li = document.createElement("li");
    li.textContent = emptyText;
    target.appendChild(li);
    return;
  }
  rows.forEach((row) => {
    const li = document.createElement("li");
    li.textContent = typeof row === "string" ? row : JSON.stringify(row, null, 2);
    target.appendChild(li);
  });
}

async function refreshMemoryAndCards(threadId) {
  const encodedId = encodeURIComponent(threadId);
  setStatus("读取会话记忆");
  const [memoryResp, cardsResp] = await Promise.all([
    fetchWithTimeout(`/threads/${encodedId}/memory`),
    fetchWithTimeout(`/threads/${encodedId}/cards`),
  ]);

  if (memoryResp.status === 401 || cardsResp.status === 401) {
    window.location.href = "/login";
    return;
  }

  if (!memoryResp.ok || !cardsResp.ok) {
    throw new Error("无法读取会话记忆或卡片列表");
  }

  const memoryData = await memoryResp.json();
  const cardsData = await cardsResp.json();

  renderList(memoryList, memoryData.memory, "暂无会话记忆");
  renderList(
    cardsList,
    (cardsData.cards || []).map((card) => `${card.created_at} | ${card.title} | ${card.summary}`),
    "暂无成长卡片",
  );
}

async function submitChat(event) {
  event.preventDefault();
  persistApiBase();
  const threadId = ensureThreadId();

  const payload = {
    thread_id: threadId,
    message: messageInput.value,
    book_title: bookTitleInput.value || null,
    author: authorInput.value || null,
    mode: modeSelect.value || null,
  };

  setLoading(true);
  setStatus("发送 /chat 请求");
  responsePanel.textContent = "正在生成结果...";

  try {
    const response = await fetchWithTimeout("/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    });

    setStatus(`收到响应 ${response.status}`);
    let data = {};
    try {
      data = await response.json();
    } catch (parseError) {
      throw new Error(`后端响应无法解析为 JSON（HTTP ${response.status}）`);
    }

    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }
    if (!response.ok) {
      throw new Error(data.detail || "请求失败");
    }

    modeBadge.textContent = `mode: ${safeText(data.mode)}`;
    responsePanel.textContent = safeText(data.response);
    analysisPanel.textContent = JSON.stringify(data.analysis_object || {}, null, 2);
    renderGrowthCard(data.growth_card);

    await refreshMemoryAndCards(threadId);
    setStatus("完成");
  } catch (error) {
    const errText = error instanceof Error ? error.message : "unknown error";
    setStatus(`失败: ${errText}`);
    responsePanel.textContent = `请求失败: ${errText}`;
    console.error("[reading-ui] submitChat failed", error);
  } finally {
    setLoading(false);
  }
}

function fillSample() {
  if (!threadInput.value.trim()) {
    threadInput.value = `thread-${Date.now()}`;
  }
  bookTitleInput.value = "自控力";
  authorInput.value = "凯利";
  modeSelect.value = "";
  messageInput.value = "摘抄：真正的自由来自自律。我总是计划很多但执行很弱，请帮我生成一个今天就能完成的微行动。";
}

async function handleRefresh() {
  persistApiBase();
  const threadId = ensureThreadId();
  try {
    await refreshMemoryAndCards(threadId);
    setStatus("刷新完成");
  } catch (error) {
    const errText = error instanceof Error ? error.message : "unknown error";
    setStatus(`刷新失败: ${errText}`);
    responsePanel.textContent = `刷新失败: ${errText}`;
  }
}

async function handleLogout() {
  try {
    await fetchWithTimeout("/auth/logout", { method: "POST" }, 10000);
  } finally {
    window.location.href = "/login";
  }
}

form.addEventListener("submit", submitChat);
sampleBtn.addEventListener("click", fillSample);
refreshBtn.addEventListener("click", handleRefresh);
if (logoutBtn) {
  logoutBtn.addEventListener("click", handleLogout);
}

if (apiBaseInput) {
  apiBaseInput.value = window.localStorage.getItem(API_BASE_STORAGE_KEY) || "";
  apiBaseInput.addEventListener("change", persistApiBase);
}

setStatus("idle");
fillSample();
