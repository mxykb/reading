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

const modeBadge = document.getElementById("mode-badge");
const responsePanel = document.getElementById("response-markdown");
const analysisPanel = document.getElementById("analysis-json");
const growthCardPanel = document.getElementById("growth-card-panel");
const memoryList = document.getElementById("memory-list");
const cardsList = document.getElementById("cards-list");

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
  const [memoryResp, cardsResp] = await Promise.all([
    fetch(`/threads/${encodedId}/memory`),
    fetch(`/threads/${encodedId}/cards`),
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
  const threadId = ensureThreadId();

  const payload = {
    thread_id: threadId,
    message: messageInput.value,
    book_title: bookTitleInput.value || null,
    author: authorInput.value || null,
    mode: modeSelect.value || null,
  };

  setLoading(true);
  responsePanel.textContent = "正在生成结果...";

  try {
    const response = await fetch("/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    });

    const data = await response.json();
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
  } catch (error) {
    responsePanel.textContent = `请求失败: ${error instanceof Error ? error.message : "unknown error"}`;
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
  const threadId = ensureThreadId();
  try {
    await refreshMemoryAndCards(threadId);
  } catch (error) {
    responsePanel.textContent = `刷新失败: ${error instanceof Error ? error.message : "unknown error"}`;
  }
}

async function handleLogout() {
  try {
    await fetch("/auth/logout", { method: "POST" });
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

fillSample();
