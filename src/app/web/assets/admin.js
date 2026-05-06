const loginForm = document.getElementById("admin-login-form");
const passwordInput = document.getElementById("admin-password");
const loginError = document.getElementById("admin-login-error");
const logoutBtn = document.getElementById("admin-logout-btn");
const contentNav = document.getElementById("admin-content-nav");
const usersList = document.getElementById("admin-users-list");
const sessionsList = document.getElementById("admin-sessions-list");
const userCount = document.getElementById("admin-user-count");
const sessionCount = document.getElementById("admin-session-count");
const statusPill = document.getElementById("admin-status");
const title = document.getElementById("admin-title");
const stats = document.getElementById("admin-stats");
const turnsPanel = document.getElementById("admin-turns");
const factsPanel = document.getElementById("admin-facts");
const memoryRecordsPanel = document.getElementById("admin-memory-records");
const factCount = document.getElementById("admin-fact-count");
const memoryCount = document.getElementById("admin-memory-count");

const statSessions = document.getElementById("stat-sessions");
const statTurns = document.getElementById("stat-turns");
const statTokens = document.getElementById("stat-tokens");
const statDuration = document.getElementById("stat-duration");

let selectedUser = null;
let selectedSession = null;
let users = [];
let sessions = [];

function text(value) {
  if (value === null || value === undefined || value === "") {
    return "-";
  }
  return String(value);
}

function formatTime(value) {
  if (!value) {
    return "刚刚";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "刚刚";
  }
  return new Intl.DateTimeFormat("zh-CN", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

function setStatus(value) {
  statusPill.textContent = value;
}

async function request(path, options = {}) {
  const response = await fetch(path, options);
  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json") ? await response.json() : null;
  if (!response.ok) {
    const error = new Error((data && data.detail) || "请求失败");
    error.status = response.status;
    throw error;
  }
  return data;
}

async function consumeTicketIfPresent() {
  const params = new URLSearchParams(window.location.search);
  const ticket = params.get("ticket");
  if (!ticket) {
    return false;
  }
  await request("/admin/auth/ticket", {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({token: ticket}),
  });
  window.history.replaceState({}, "", "/__admin");
  return true;
}

function showAuthed(isAuthed) {
  loginForm.hidden = isAuthed;
  contentNav.hidden = !isAuthed;
  logoutBtn.hidden = !isAuthed;
  stats.hidden = !isAuthed;
  setStatus(isAuthed ? "已登录" : "未登录");
  title.textContent = isAuthed ? "选择用户" : "等待登录";
}

function renderStats() {
  const sessionsValue = selectedUser ? selectedUser.session_count || 0 : 0;
  const turnsValue = selectedSession ? selectedSession.turn_count || 0 : selectedUser ? selectedUser.turn_count || 0 : 0;
  const tokensValue = selectedSession ? selectedSession.total_tokens || 0 : selectedUser ? selectedUser.total_tokens || 0 : 0;
  const durationValue = selectedSession ? selectedSession.avg_duration_ms || 0 : selectedUser ? selectedUser.avg_duration_ms || 0 : 0;

  statSessions.textContent = String(sessionsValue);
  statTurns.textContent = String(turnsValue);
  statTokens.textContent = String(tokensValue);
  statDuration.textContent = `${durationValue}ms`;
}

function renderUsers() {
  usersList.innerHTML = "";
  userCount.textContent = String(users.length);
  users.forEach((user) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `admin-list-item${selectedUser && selectedUser.id === user.id ? " active" : ""}`;

    const name = document.createElement("span");
    name.textContent = text(user.display_name);

    const meta = document.createElement("small");
    meta.textContent = `${text(user.username)} · ${user.turn_count} 轮 · ${user.total_tokens} tokens`;

    button.append(name, meta);
    button.addEventListener("click", () => selectUser(user));
    usersList.appendChild(button);
  });
}

function renderSessions() {
  sessionsList.innerHTML = "";
  sessionCount.textContent = String(sessions.length);
  sessions.forEach((session) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `admin-list-item${selectedSession && selectedSession.id === session.id ? " active" : ""}`;

    const name = document.createElement("span");
    name.textContent = text(session.title);

    const meta = document.createElement("small");
    meta.textContent = `${session.turn_count} 轮 · ${session.total_tokens} tokens · ${formatTime(session.last_message_at || session.updated_at)}`;

    button.append(name, meta);
    button.addEventListener("click", () => selectSession(session));
    sessionsList.appendChild(button);
  });
}

function renderTurns(turns) {
  turnsPanel.innerHTML = "";
  if (!turns || turns.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty-text";
    empty.textContent = "这个会话还没有可统计的对话轮次";
    turnsPanel.appendChild(empty);
    return;
  }

  turns.forEach((turn) => {
    const item = document.createElement("article");
    item.className = "admin-turn";

    const meta = document.createElement("div");
    meta.className = "admin-turn-meta";
    [`#${turn.turn_index}`, `模式：${text(turn.mode)}`, `Token：${turn.total_tokens}`, `耗时：${turn.duration_ms}ms`]
      .forEach((label) => {
        const chip = document.createElement("span");
        chip.textContent = label;
        meta.appendChild(chip);
      });

    const userSection = document.createElement("div");
    userSection.className = "admin-turn-section";
    const userLabel = document.createElement("div");
    userLabel.className = "admin-turn-label";
    userLabel.textContent = "User";
    const user = document.createElement("p");
    user.className = "admin-turn-user";
    user.textContent = text(turn.user_message && turn.user_message.content);
    userSection.append(userLabel, user);

    const assistantSection = document.createElement("div");
    assistantSection.className = "admin-turn-section";
    const assistantLabel = document.createElement("div");
    assistantLabel.className = "admin-turn-label";
    assistantLabel.textContent = "Assistant";
    const assistant = document.createElement("p");
    assistant.className = "admin-turn-assistant";
    assistant.textContent = text(turn.assistant_message && turn.assistant_message.content);
    assistantSection.append(assistantLabel, assistant);

    item.append(meta, userSection, assistantSection);
    turnsPanel.appendChild(item);
  });
}

function renderFacts(facts) {
  factsPanel.innerHTML = "";
  factCount.textContent = String((facts || []).length);
  if (!facts || facts.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty-text";
    empty.textContent = "这个用户还没有长期事实记忆";
    factsPanel.appendChild(empty);
    return;
  }

  facts.forEach((fact) => {
    const item = document.createElement("article");
    item.className = "admin-record-item";

    const meta = document.createElement("div");
    meta.className = "admin-record-meta";
    [`${text(fact.fact_type)}`, `置信度 ${text(fact.confidence)}`, `状态 ${text(fact.status)}`].forEach((label) => {
      const chip = document.createElement("span");
      chip.textContent = label;
      meta.appendChild(chip);
    });

    const content = document.createElement("pre");
    content.className = "admin-record-body";
    content.textContent = fact.content;

    const evidence = document.createElement("p");
    evidence.className = "admin-record-note";
    evidence.textContent = `证据：${text(fact.evidence)}`;

    item.append(meta, content, evidence);
    factsPanel.appendChild(item);
  });
}

function renderMemoryRecords(data) {
  memoryRecordsPanel.innerHTML = "";
  const segments = data.segments || [];
  const phaseMemories = data.phase_memories || [];
  const evaluations = data.turn_memory_evaluations || [];
  memoryCount.textContent = String(segments.length + phaseMemories.length + evaluations.length);

  const groups = [
    ["memory_segments", segments],
    ["phase_memories", phaseMemories],
    ["turn_memory_evaluations", evaluations],
  ];

  groups.forEach(([label, rows]) => {
    const block = document.createElement("section");
    block.className = "admin-record-group";

    const heading = document.createElement("h3");
    heading.textContent = `${label} (${rows.length})`;
    block.appendChild(heading);

    if (!rows.length) {
      const empty = document.createElement("p");
      empty.className = "empty-text";
      empty.textContent = `${label} 暂无内容`;
      block.appendChild(empty);
      memoryRecordsPanel.appendChild(block);
      return;
    }

    rows.forEach((row) => {
      const item = document.createElement("article");
      item.className = "admin-record-item";
      const body = document.createElement("pre");
      body.className = "admin-record-body";
      body.textContent = JSON.stringify(row, null, 2);
      item.appendChild(body);
      block.appendChild(item);
    });

    memoryRecordsPanel.appendChild(block);
  });
}

async function loadUsers() {
  setStatus("读取用户");
  const data = await request("/admin/users");
  users = data.users || [];
  selectedUser = users[0] || null;
  renderUsers();
  if (selectedUser) {
    await loadSessions(selectedUser.id);
  } else {
    renderStats();
  }
  setStatus("就绪");
}

async function loadSessions(userId) {
  const data = await request(`/admin/users/${encodeURIComponent(userId)}/sessions`);
  sessions = data.sessions || [];
  selectedSession = sessions[0] || null;
  renderSessions();
  await loadLongTermFacts(userId);
  renderStats();

  if (selectedSession) {
    await loadTurns(selectedSession.id);
  } else {
    title.textContent = selectedUser ? selectedUser.display_name : "等待登录";
    turnsPanel.innerHTML = "";
    renderMemoryRecords({segments: [], phase_memories: [], turn_memory_evaluations: []});
    const empty = document.createElement("p");
    empty.className = "empty-text";
    empty.textContent = "这个用户还没有会话";
    turnsPanel.appendChild(empty);
  }
}

async function loadTurns(sessionId) {
  const [turnData, memoryData] = await Promise.all([
    request(`/admin/sessions/${encodeURIComponent(sessionId)}/turns`),
    request(`/admin/sessions/${encodeURIComponent(sessionId)}/memory-records`),
  ]);
  title.textContent = selectedSession ? selectedSession.title : sessionId;
  renderStats();
  renderTurns(turnData.turns || []);
  renderMemoryRecords(memoryData);
}

async function loadLongTermFacts(userId) {
  const data = await request(`/admin/users/${encodeURIComponent(userId)}/long-term-facts`);
  renderFacts(data.facts || []);
}

async function selectUser(user) {
  selectedUser = user;
  selectedSession = null;
  renderUsers();
  await loadSessions(user.id);
}

async function selectSession(session) {
  selectedSession = session;
  renderSessions();
  await loadTurns(session.id);
  setStatus("就绪");
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  loginError.textContent = "";
  try {
    await request("/admin/auth/login", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({password: passwordInput.value}),
    });
    passwordInput.value = "";
    showAuthed(true);
    await loadUsers();
  } catch (error) {
    loginError.textContent = error instanceof Error ? error.message : "登录失败";
  }
});

logoutBtn.addEventListener("click", async () => {
  await request("/admin/auth/logout", {method: "POST"}).catch(() => null);
  users = [];
  sessions = [];
  selectedUser = null;
  selectedSession = null;
  turnsPanel.innerHTML = "";
  factsPanel.innerHTML = "";
  memoryRecordsPanel.innerHTML = "";
  factCount.textContent = "0";
  memoryCount.textContent = "0";
  renderStats();
  showAuthed(false);
});

consumeTicketIfPresent()
  .catch(() => false)
  .then(async (ticketAuthed) => {
    const data = ticketAuthed ? {success: true} : await request("/admin/auth/status");
    showAuthed(Boolean(data.success));
    if (data.success) {
      await loadUsers();
    }
  })
  .catch(() => showAuthed(false));
