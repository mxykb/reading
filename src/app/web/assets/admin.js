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
    meta.textContent = `${session.turn_count} 轮 · ${session.total_tokens} tokens · ${session.avg_duration_ms}ms`;
    button.append(name, meta);
    button.addEventListener("click", () => selectSession(session));
    sessionsList.appendChild(button);
  });
}

function renderStats(user) {
  statSessions.textContent = String(user.session_count || 0);
  statTurns.textContent = String(user.turn_count || 0);
  statTokens.textContent = String(user.total_tokens || 0);
  statDuration.textContent = `${user.avg_duration_ms || 0}ms`;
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
    const user = document.createElement("p");
    user.className = "admin-turn-user";
    user.textContent = text(turn.user_message && turn.user_message.content);
    const assistant = document.createElement("p");
    assistant.className = "admin-turn-assistant";
    assistant.textContent = text(turn.assistant_message && turn.assistant_message.content);
    item.append(meta, user, assistant);
    turnsPanel.appendChild(item);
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
    renderStats(selectedUser);
  }
  setStatus("就绪");
}

async function loadSessions(userId) {
  const data = await request(`/admin/users/${encodeURIComponent(userId)}/sessions`);
  sessions = data.sessions || [];
  selectedSession = sessions[0] || null;
  renderSessions();
  if (selectedSession) {
    await loadTurns(selectedSession.id);
  } else {
    turnsPanel.innerHTML = "";
    const empty = document.createElement("p");
    empty.className = "empty-text";
    empty.textContent = "这个用户还没有会话";
    turnsPanel.appendChild(empty);
  }
}

async function loadTurns(sessionId) {
  const data = await request(`/admin/sessions/${encodeURIComponent(sessionId)}/turns`);
  title.textContent = selectedSession ? selectedSession.title : sessionId;
  renderTurns(data.turns || []);
}

async function selectUser(user) {
  selectedUser = user;
  selectedSession = null;
  renderUsers();
  renderStats(user);
  await loadSessions(user.id);
}

async function selectSession(session) {
  selectedSession = session;
  renderSessions();
  await loadTurns(session.id);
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
