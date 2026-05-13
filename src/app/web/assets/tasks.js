const HELP_MANUAL_ENDPOINT = "/help/user-manual";
const TASKS_STORAGE_KEY = "reading-task-center-v1";
const STATUS_RESET_MS = 2200;

const requestStatus = document.getElementById("tasks-request-status");
const themeToggleBtn = document.getElementById("tasks-theme-toggle-btn");
const userMenuBtn = document.getElementById("tasks-user-menu-btn");
const userMenuPanel = document.getElementById("tasks-user-menu-panel");

const helpBtn = document.getElementById("tasks-help-btn");
const helpModal = document.getElementById("tasks-help-modal");
const helpModalBody = document.getElementById("tasks-help-modal-body");
const helpModalClose = document.getElementById("tasks-help-modal-close");

const viewButtons = Array.from(document.querySelectorAll(".tasks-view-switch"));
const viewSections = {
  today: document.getElementById("tasks-view-today"),
  calendar: document.getElementById("tasks-view-calendar"),
  templates: document.getElementById("tasks-view-templates"),
  plans: document.getElementById("tasks-view-plans"),
  stats: document.getElementById("tasks-view-stats"),
};

const todayCount = document.getElementById("tasks-today-count");
const quickTemplateCount = document.getElementById("tasks-quick-template-count");
const quickPlanCount = document.getElementById("tasks-quick-plan-count");
const quickDoneCount = document.getElementById("tasks-quick-done-count");

const todayDateLabel = document.getElementById("tasks-today-date-label");
const progressPercent = document.getElementById("tasks-progress-percent");
const progressRatio = document.getElementById("tasks-progress-ratio");
const plannedMinutes = document.getElementById("tasks-planned-minutes");
const completedMinutes = document.getElementById("tasks-completed-minutes");
const inProgressCount = document.getElementById("tasks-in-progress-count");
const pendingCount = document.getElementById("tasks-pending-count");
const todayList = document.getElementById("tasks-today-list");
const todayRefreshBtn = document.getElementById("tasks-today-refresh-btn");

const calendarTitle = document.getElementById("tasks-calendar-title");
const calendarGrid = document.getElementById("tasks-calendar-grid");
const calendarPrevBtn = document.getElementById("tasks-calendar-prev-btn");
const calendarNextBtn = document.getElementById("tasks-calendar-next-btn");
const calendarTodayBtn = document.getElementById("tasks-calendar-today-btn");

const templateCreateBtn = document.getElementById("tasks-template-create-btn");
const templateList = document.getElementById("tasks-template-list");
const planCreateBtn = document.getElementById("tasks-plan-create-btn");
const planList = document.getElementById("tasks-plan-list");

const statsTotalPlans = document.getElementById("tasks-stats-total-plans");
const statsTotalTemplates = document.getElementById("tasks-stats-total-templates");
const statsTotalMinutes = document.getElementById("tasks-stats-total-minutes");
const priorityBars = document.getElementById("tasks-priority-bars");

const drawerBackdrop = document.getElementById("tasks-drawer-backdrop");
const calendarDrawer = document.getElementById("tasks-calendar-drawer");
const calendarDrawerClose = document.getElementById("tasks-calendar-drawer-close");
const calendarDrawerTitle = document.getElementById("tasks-calendar-drawer-title");
const calendarDrawerSummary = document.getElementById("tasks-calendar-drawer-summary");
const calendarDayList = document.getElementById("tasks-calendar-day-list");

const templateDrawer = document.getElementById("tasks-template-drawer");
const templateDrawerTitle = document.getElementById("tasks-template-drawer-title");
const templateDrawerClose = document.getElementById("tasks-template-drawer-close");
const templateForm = document.getElementById("tasks-template-form");
const templateTitleInput = document.getElementById("tasks-template-title");
const templatePriorityInput = document.getElementById("tasks-template-priority");
const templateDurationInput = document.getElementById("tasks-template-duration");
const templateTagInput = document.getElementById("tasks-template-tag");
const templateColorInput = document.getElementById("tasks-template-color");
const templateIconInput = document.getElementById("tasks-template-icon");
const templateNoteInput = document.getElementById("tasks-template-note");
const templateDeleteBtn = document.getElementById("tasks-template-delete-btn");

const planDrawer = document.getElementById("tasks-plan-drawer");
const planDrawerTitle = document.getElementById("tasks-plan-drawer-title");
const planDrawerClose = document.getElementById("tasks-plan-drawer-close");
const planForm = document.getElementById("tasks-plan-form");
const planTemplateInput = document.getElementById("tasks-plan-template");
const planTitleInput = document.getElementById("tasks-plan-title");
const planDateInput = document.getElementById("tasks-plan-date");
const planTimeInput = document.getElementById("tasks-plan-time");
const planCycleInput = document.getElementById("tasks-plan-cycle");
const planPriorityInput = document.getElementById("tasks-plan-priority");
const planDurationInput = document.getElementById("tasks-plan-duration");
const planColorInput = document.getElementById("tasks-plan-color");
const planIconInput = document.getElementById("tasks-plan-icon");
const planNoteInput = document.getElementById("tasks-plan-note");
const planDeleteBtn = document.getElementById("tasks-plan-delete-btn");

const state = {
  view: "today",
  selectedDate: dateKey(new Date()),
  calendarYear: new Date().getFullYear(),
  calendarMonth: new Date().getMonth(),
  templates: [],
  plans: [],
  editingTemplateId: "",
  editingPlanId: "",
  helpManualLoaded: false,
  helpManualLoadPromise: null,
  statusText: requestStatus.textContent || "就绪",
  statusTimer: null,
  activeDrawer: "",
};

function uid(prefix) {
  return `${prefix}-${Math.random().toString(36).slice(2, 10)}`;
}

function dateKey(date) {
  return date.toISOString().slice(0, 10);
}

function parseDateKey(key) {
  return new Date(`${key}T00:00:00`);
}

function toLocalDateTimeInputValue(date) {
  const pad = (value) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function formatDateLabel(key) {
  return new Intl.DateTimeFormat("zh-CN", {
    year: "numeric",
    month: "long",
    day: "numeric",
    weekday: "long",
  }).format(parseDateKey(key));
}

function formatDateTime(isoText) {
  const date = new Date(isoText);
  if (Number.isNaN(date.getTime())) {
    return "-";
  }
  return new Intl.DateTimeFormat("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

function safeText(value, fallback = "-") {
  if (value === null || value === undefined) {
    return fallback;
  }
  const text = String(value).trim();
  return text || fallback;
}

function priorityLabel(priority) {
  if (priority === "high") return "高";
  if (priority === "low") return "低";
  return "中";
}

function statusLabel(status) {
  if (status === "done") return "已完成";
  if (status === "in_progress") return "进行中";
  return "未完成";
}

function priorityClass(priority) {
  if (priority === "high") return "is-high";
  if (priority === "low") return "is-low";
  return "is-medium";
}

function statusClass(status) {
  if (status === "done") return "is-done";
  if (status === "in_progress") return "is-progress";
  return "is-todo";
}

function setStatus(text, persist = true) {
  if (state.statusTimer) {
    window.clearTimeout(state.statusTimer);
    state.statusTimer = null;
  }
  requestStatus.textContent = text;
  if (persist) {
    state.statusText = text;
  }
}

function flashStatus(text) {
  setStatus(text, false);
  state.statusTimer = window.setTimeout(() => {
    requestStatus.textContent = state.statusText;
    state.statusTimer = null;
  }, STATUS_RESET_MS);
}

// 任务进度按“计划 x 日期”记录，支持一次性和周期任务在不同日期保持独立状态。
function getPlanStatus(plan, dayKey) {
  if (!plan.progressByDate) {
    return "todo";
  }
  return plan.progressByDate[dayKey] || "todo";
}

function setPlanStatus(planId, dayKey, status) {
  const plan = state.plans.find((item) => item.id === planId);
  if (!plan) {
    return;
  }
  if (!plan.progressByDate) {
    plan.progressByDate = {};
  }
  plan.progressByDate[dayKey] = status;
  plan.updatedAt = new Date().toISOString();
  saveState();
  refreshBoard();
}

function planOccursOnDate(plan, dayKey) {
  const target = parseDateKey(dayKey);
  const start = new Date(plan.startAt);
  const startDay = new Date(start.getFullYear(), start.getMonth(), start.getDate());
  const targetDay = new Date(target.getFullYear(), target.getMonth(), target.getDate());
  if (targetDay < startDay) {
    return false;
  }

  if (plan.cycle === "daily") {
    return true;
  }
  if (plan.cycle === "weekly") {
    return startDay.getDay() === targetDay.getDay();
  }
  if (plan.cycle === "monthly") {
    return startDay.getDate() === targetDay.getDate();
  }
  return dateKey(startDay) === dayKey;
}

function getTasksByDate(dayKey) {
  return state.plans
    .filter((plan) => planOccursOnDate(plan, dayKey))
    .map((plan) => ({
      ...plan,
      status: getPlanStatus(plan, dayKey),
    }))
    .sort((left, right) => new Date(left.startAt).getTime() - new Date(right.startAt).getTime());
}

function summarizeDay(dayKey) {
  const tasks = getTasksByDate(dayKey);
  const done = tasks.filter((item) => item.status === "done").length;
  const inProgress = tasks.filter((item) => item.status === "in_progress").length;
  const planned = tasks.reduce((sum, item) => sum + Number(item.duration || 0), 0);
  const completed = tasks.reduce((sum, item) => {
    if (item.status === "done") return sum + Number(item.duration || 0);
    if (item.status === "in_progress") return sum + Math.round(Number(item.duration || 0) * 0.5);
    return sum;
  }, 0);
  return {tasks, done, inProgress, planned, completed};
}

function ensureStateDefaults() {
  if (state.templates.length > 0 || state.plans.length > 0) {
    return;
  }
  const now = new Date();
  const today = dateKey(now);
  const tomorrow = dateKey(new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1));
  const templateA = {
    id: uid("tpl"),
    title: "章节精读",
    priority: "high",
    duration: 45,
    tag: "阅读",
    color: "#5f79d6",
    icon: "📘",
    note: "聚焦当前章节关键论点。",
    createdAt: new Date().toISOString(),
    updatedAt: new Date().toISOString(),
  };
  const templateB = {
    id: uid("tpl"),
    title: "读书笔记整理",
    priority: "medium",
    duration: 30,
    tag: "整理",
    color: "#4f9d68",
    icon: "📝",
    note: "提炼观点并补上个人判断。",
    createdAt: new Date().toISOString(),
    updatedAt: new Date().toISOString(),
  };
  const templateC = {
    id: uid("tpl"),
    title: "阶段复盘",
    priority: "low",
    duration: 20,
    tag: "复盘",
    color: "#c29b52",
    icon: "🔎",
    note: "回看近期会话和行动结果。",
    createdAt: new Date().toISOString(),
    updatedAt: new Date().toISOString(),
  };
  state.templates = [templateA, templateB, templateC];
  state.plans = [
    {
      id: uid("plan"),
      templateId: templateA.id,
      title: "《置身事内》第五节精读",
      startAt: `${today}T19:30`,
      cycle: "once",
      priority: "high",
      duration: 50,
      color: templateA.color,
      icon: "📘",
      note: "记录两个可复用模型。",
      progressByDate: {[today]: "in_progress"},
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    },
    {
      id: uid("plan"),
      templateId: templateB.id,
      title: "整理读书笔记并同步归档",
      startAt: `${today}T21:00`,
      cycle: "daily",
      priority: "medium",
      duration: 30,
      color: templateB.color,
      icon: "📝",
      note: "确保当天有完整结论。",
      progressByDate: {[today]: "todo"},
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    },
    {
      id: uid("plan"),
      templateId: templateC.id,
      title: "明日阅读预排",
      startAt: `${tomorrow}T08:30`,
      cycle: "once",
      priority: "low",
      duration: 20,
      color: templateC.color,
      icon: "🔎",
      note: "提前准备明日阅读路线。",
      progressByDate: {},
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    },
  ];
}

function loadState() {
  try {
    const raw = window.localStorage.getItem(TASKS_STORAGE_KEY);
    if (!raw) {
      ensureStateDefaults();
      return;
    }
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object") {
      ensureStateDefaults();
      return;
    }
    state.templates = Array.isArray(parsed.templates) ? parsed.templates : [];
    state.plans = Array.isArray(parsed.plans) ? parsed.plans : [];
    state.selectedDate = safeText(parsed.selectedDate, dateKey(new Date()));
    state.calendarYear = Number(parsed.calendarYear) || parseDateKey(state.selectedDate).getFullYear();
    state.calendarMonth = Number(parsed.calendarMonth);
    if (!Number.isInteger(state.calendarMonth) || state.calendarMonth < 0 || state.calendarMonth > 11) {
      state.calendarMonth = parseDateKey(state.selectedDate).getMonth();
    }
    ensureStateDefaults();
  } catch (_) {
    ensureStateDefaults();
  }
}

function saveState() {
  try {
    window.localStorage.setItem(
      TASKS_STORAGE_KEY,
      JSON.stringify({
        templates: state.templates,
        plans: state.plans,
        selectedDate: state.selectedDate,
        calendarYear: state.calendarYear,
        calendarMonth: state.calendarMonth,
      }),
    );
  } catch (_) {
    // localStorage 不可用时保持内存态，不阻断交互。
  }
}

function switchView(view) {
  state.view = view;
  Object.entries(viewSections).forEach(([name, section]) => {
    const isActive = name === view;
    section.hidden = !isActive;
    section.classList.toggle("is-active", isActive);
  });
  viewButtons.forEach((button) => {
    button.classList.toggle("is-active", button.dataset.view === view);
  });
  if (view === "calendar") {
    openDrawer("calendar");
  } else {
    closeAllDrawers();
  }
}

function closeAllDrawers() {
  state.activeDrawer = "";
  drawerBackdrop.hidden = true;
  [calendarDrawer, templateDrawer, planDrawer].forEach((drawer) => {
    drawer.hidden = true;
  });
}

function openDrawer(name) {
  closeAllDrawers();
  let showBackdrop = false;
  if (name === "calendar") {
    calendarDrawer.hidden = false;
  } else if (name === "template") {
    templateDrawer.hidden = false;
    showBackdrop = true;
  } else if (name === "plan") {
    planDrawer.hidden = false;
    showBackdrop = true;
  }
  state.activeDrawer = name;
  drawerBackdrop.hidden = !showBackdrop;
}

function renderQuickStats() {
  const todaySummary = summarizeDay(dateKey(new Date()));
  quickTemplateCount.textContent = String(state.templates.length);
  quickPlanCount.textContent = String(state.plans.length);
  quickDoneCount.textContent = String(todaySummary.done);
}

function renderTodayView() {
  const today = dateKey(new Date());
  const label = formatDateLabel(today);
  const summary = summarizeDay(today);
  const total = summary.tasks.length;
  const percent = total > 0 ? Math.round((summary.done / total) * 100) : 0;
  const inProgress = summary.inProgress;
  const pending = total - summary.done - inProgress;

  todayDateLabel.textContent = label;
  progressPercent.textContent = `${percent}%`;
  progressRatio.textContent = `${summary.done} / ${total}`;
  plannedMinutes.textContent = `${summary.planned} 分钟`;
  completedMinutes.textContent = `已完成 ${summary.completed} 分钟`;
  inProgressCount.textContent = String(inProgress);
  pendingCount.textContent = `未完成 ${Math.max(pending, 0)} 项`;
  todayCount.textContent = String(total);

  todayList.innerHTML = "";
  if (summary.tasks.length === 0) {
    todayList.innerHTML = '<p class="empty-text">今天还没有任务计划，先去“任务计划”安排一项吧。</p>';
    return;
  }

  const fragment = document.createDocumentFragment();
  summary.tasks.forEach((task) => {
    const item = document.createElement("article");
    item.className = `tasks-item ${statusClass(task.status)}`;
    item.innerHTML = `
      <div class="tasks-item-main">
        <div class="tasks-item-title-row">
          <span class="tasks-dot" style="background:${safeText(task.color, "#7c7b80")}"></span>
          <h5>${safeText(task.icon, "•")} ${safeText(task.title)}</h5>
        </div>
        <p class="tasks-item-meta">${priorityLabel(task.priority)}优先级 · ${safeText(task.tag, "未分类")} · ${task.duration} 分钟 · ${formatDateTime(task.startAt)}</p>
        <p class="tasks-item-note">${safeText(task.note, "暂无备注")}</p>
      </div>
      <div class="tasks-item-side">
        <span class="tasks-status-badge ${statusClass(task.status)}">${statusLabel(task.status)}</span>
        <div class="tasks-status-actions">
          <button type="button" class="secondary-action" data-plan-id="${task.id}" data-status="todo">未完成</button>
          <button type="button" class="secondary-action" data-plan-id="${task.id}" data-status="in_progress">进行中</button>
          <button type="button" class="secondary-action" data-plan-id="${task.id}" data-status="done">已完成</button>
        </div>
      </div>
    `;
    fragment.appendChild(item);
  });
  todayList.appendChild(fragment);
}

function renderCalendar() {
  const monthDate = new Date(state.calendarYear, state.calendarMonth, 1);
  const firstWeekday = monthDate.getDay();
  const days = new Date(state.calendarYear, state.calendarMonth + 1, 0).getDate();
  calendarTitle.textContent = new Intl.DateTimeFormat("zh-CN", {year: "numeric", month: "long"}).format(monthDate);

  calendarGrid.innerHTML = "";
  for (let index = 0; index < firstWeekday; index += 1) {
    const empty = document.createElement("div");
    empty.className = "tasks-calendar-cell is-empty";
    calendarGrid.appendChild(empty);
  }

  const todayKey = dateKey(new Date());
  for (let day = 1; day <= days; day += 1) {
    const key = dateKey(new Date(state.calendarYear, state.calendarMonth, day));
    const summary = summarizeDay(key);
    const done = summary.tasks.filter((item) => item.status === "done").length;
    const progress = summary.tasks.filter((item) => item.status === "in_progress").length;
    const todo = summary.tasks.length - done - progress;

    const cell = document.createElement("button");
    cell.type = "button";
    cell.className = "tasks-calendar-cell";
    if (key === todayKey) cell.classList.add("is-today");
    if (key === state.selectedDate) cell.classList.add("is-selected");
    cell.dataset.day = key;
    cell.innerHTML = `
      <span class="tasks-calendar-day-number">${day}</span>
      <span class="tasks-calendar-day-dots">
        ${todo > 0 ? '<i class="tasks-day-dot is-todo"></i>' : ""}
        ${progress > 0 ? '<i class="tasks-day-dot is-progress"></i>' : ""}
        ${done > 0 ? '<i class="tasks-day-dot is-done"></i>' : ""}
      </span>
    `;
    calendarGrid.appendChild(cell);
  }
}

function renderCalendarDrawer() {
  const summary = summarizeDay(state.selectedDate);
  calendarDrawerTitle.textContent = formatDateLabel(state.selectedDate);
  calendarDrawerSummary.textContent = `共 ${summary.tasks.length} 项，已完成 ${summary.done} 项，进行中 ${summary.inProgress} 项。`;
  calendarDayList.innerHTML = "";
  if (summary.tasks.length === 0) {
    calendarDayList.innerHTML = '<p class="empty-text">这一天没有安排任务。</p>';
    return;
  }
  const fragment = document.createDocumentFragment();
  summary.tasks.forEach((task) => {
    const item = document.createElement("article");
    item.className = `tasks-item ${statusClass(task.status)}`;
    item.innerHTML = `
      <div class="tasks-item-main">
        <h5>${safeText(task.icon, "•")} ${safeText(task.title)}</h5>
        <p class="tasks-item-meta">${formatDateTime(task.startAt)} · ${task.duration} 分钟 · ${priorityLabel(task.priority)}优先级</p>
      </div>
      <div class="tasks-item-side">
        <span class="tasks-status-badge ${statusClass(task.status)}">${statusLabel(task.status)}</span>
      </div>
    `;
    fragment.appendChild(item);
  });
  calendarDayList.appendChild(fragment);
}

function renderTemplateList() {
  templateList.innerHTML = "";
  if (state.templates.length === 0) {
    templateList.innerHTML = '<p class="empty-text">还没有模板，先创建一个。</p>';
    return;
  }
  const fragment = document.createDocumentFragment();
  state.templates.forEach((template) => {
    const item = document.createElement("article");
    item.className = "tasks-template-card";
    item.innerHTML = `
      <div class="tasks-template-head">
        <span class="tasks-dot" style="background:${safeText(template.color, "#7c7b80")}"></span>
        <p class="tasks-template-priority ${priorityClass(template.priority)}">${priorityLabel(template.priority)}优先级</p>
      </div>
      <h5>${safeText(template.icon, "•")} ${safeText(template.title)}</h5>
      <p class="tasks-item-meta">${safeText(template.tag, "未分类")} · ${template.duration} 分钟</p>
      <p class="tasks-item-note">${safeText(template.note, "暂无备注")}</p>
      <div class="tasks-template-actions">
        <button type="button" class="secondary-action" data-template-edit="${template.id}">编辑</button>
      </div>
    `;
    fragment.appendChild(item);
  });
  templateList.appendChild(fragment);
}

function renderTemplateSelectOptions() {
  const previous = planTemplateInput.value;
  planTemplateInput.innerHTML = "";
  state.templates.forEach((template) => {
    const option = document.createElement("option");
    option.value = template.id;
    option.textContent = `${safeText(template.title)}（${template.duration}分钟）`;
    planTemplateInput.appendChild(option);
  });
  if (state.templates.length === 0) {
    const option = document.createElement("option");
    option.value = "";
    option.textContent = "请先创建任务模板";
    planTemplateInput.appendChild(option);
    planTemplateInput.disabled = true;
  } else {
    planTemplateInput.disabled = false;
    planTemplateInput.value = state.templates.some((item) => item.id === previous)
      ? previous
      : state.templates[0].id;
  }
}

function renderPlanList() {
  planList.innerHTML = "";
  if (state.plans.length === 0) {
    planList.innerHTML = '<p class="empty-text">还没有任务计划，点击“安排计划”开始。</p>';
    return;
  }
  const sorted = [...state.plans].sort((left, right) => new Date(left.startAt).getTime() - new Date(right.startAt).getTime());
  const fragment = document.createDocumentFragment();
  sorted.forEach((plan) => {
    const todayStatus = getPlanStatus(plan, dateKey(new Date()));
    const item = document.createElement("article");
    item.className = `tasks-item ${statusClass(todayStatus)}`;
    item.innerHTML = `
      <div class="tasks-item-main">
        <div class="tasks-item-title-row">
          <span class="tasks-dot" style="background:${safeText(plan.color, "#7c7b80")}"></span>
          <h5>${safeText(plan.icon, "•")} ${safeText(plan.title)}</h5>
        </div>
        <p class="tasks-item-meta">${formatDateTime(plan.startAt)} · ${cycleLabel(plan.cycle)} · ${plan.duration} 分钟 · ${priorityLabel(plan.priority)}优先级</p>
        <p class="tasks-item-note">${safeText(plan.note, "暂无备注")}</p>
      </div>
      <div class="tasks-item-side">
        <span class="tasks-status-badge ${statusClass(todayStatus)}">今日${statusLabel(todayStatus)}</span>
        <button type="button" class="secondary-action" data-plan-edit="${plan.id}">查看 / 编辑</button>
      </div>
    `;
    fragment.appendChild(item);
  });
  planList.appendChild(fragment);
}

function cycleLabel(cycle) {
  if (cycle === "daily") return "每天";
  if (cycle === "weekly") return "每周";
  if (cycle === "monthly") return "每月";
  return "仅一次";
}

function renderStats() {
  statsTotalPlans.textContent = String(state.plans.length);
  statsTotalTemplates.textContent = String(state.templates.length);
  const totalMinutes = state.plans.reduce((sum, plan) => sum + Number(plan.duration || 0), 0);
  statsTotalMinutes.textContent = `${totalMinutes} 分钟`;

  const counts = {high: 0, medium: 0, low: 0};
  state.plans.forEach((plan) => {
    if (plan.priority in counts) {
      counts[plan.priority] += 1;
    }
  });
  const max = Math.max(1, counts.high, counts.medium, counts.low);
  priorityBars.innerHTML = "";
  [
    {key: "high", label: "高优先级"},
    {key: "medium", label: "中优先级"},
    {key: "low", label: "低优先级"},
  ].forEach((item) => {
    const count = counts[item.key];
    const percent = Math.round((count / max) * 100);
    const row = document.createElement("div");
    row.className = "tasks-priority-row";
    row.innerHTML = `
      <div class="tasks-priority-row-meta">
        <span>${item.label}</span>
        <strong>${count}</strong>
      </div>
      <div class="tasks-priority-bar-track">
        <div class="tasks-priority-bar-fill ${priorityClass(item.key)}" style="width:${percent}%"></div>
      </div>
    `;
    priorityBars.appendChild(row);
  });
}

function refreshBoard() {
  renderQuickStats();
  renderTodayView();
  renderCalendar();
  renderCalendarDrawer();
  renderTemplateList();
  renderTemplateSelectOptions();
  renderPlanList();
  renderStats();
}

function openTemplateDrawer(templateId = "") {
  state.editingTemplateId = templateId;
  const current = state.templates.find((item) => item.id === templateId) || null;
  if (current) {
    templateDrawerTitle.textContent = "编辑模板";
    templateTitleInput.value = current.title;
    templatePriorityInput.value = current.priority;
    templateDurationInput.value = String(current.duration);
    templateTagInput.value = safeText(current.tag, "");
    templateColorInput.value = safeText(current.color, "#5f79d6");
    templateIconInput.value = safeText(current.icon, "");
    templateNoteInput.value = safeText(current.note, "");
    templateDeleteBtn.hidden = false;
  } else {
    templateDrawerTitle.textContent = "新建模板";
    templateForm.reset();
    templateColorInput.value = "#5f79d6";
    templatePriorityInput.value = "medium";
    templateDurationInput.value = "30";
    templateDeleteBtn.hidden = true;
  }
  openDrawer("template");
}

function openPlanDrawer(planId = "") {
  state.editingPlanId = planId;
  const current = state.plans.find((item) => item.id === planId) || null;
  const selectedTemplateId = current ? current.templateId : planTemplateInput.value;
  if (current) {
    planDrawerTitle.textContent = "编辑计划";
    planTemplateInput.value = current.templateId;
    planTitleInput.value = current.title;
    const date = new Date(current.startAt);
    planDateInput.value = toLocalDateTimeInputValue(date);
    planTimeInput.value = `${String(date.getHours()).padStart(2, "0")}:${String(date.getMinutes()).padStart(2, "0")}`;
    planCycleInput.value = current.cycle;
    planPriorityInput.value = current.priority;
    planDurationInput.value = String(current.duration);
    planColorInput.value = safeText(current.color, "#5f79d6");
    planIconInput.value = safeText(current.icon, "");
    planNoteInput.value = safeText(current.note, "");
    planDeleteBtn.hidden = false;
  } else {
    planDrawerTitle.textContent = "安排计划";
    planForm.reset();
    if (selectedTemplateId) {
      planTemplateInput.value = selectedTemplateId;
    }
    applyTemplateToPlanForm();
    const now = new Date();
    planDateInput.value = toLocalDateTimeInputValue(now);
    planTimeInput.value = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
    planDeleteBtn.hidden = true;
  }
  openDrawer("plan");
}

function applyTemplateToPlanForm() {
  const template = state.templates.find((item) => item.id === planTemplateInput.value);
  if (!template) {
    return;
  }
  if (!planTitleInput.value.trim()) {
    planTitleInput.value = template.title;
  }
  planPriorityInput.value = template.priority;
  planDurationInput.value = String(template.duration);
  planColorInput.value = safeText(template.color, "#5f79d6");
  if (!planIconInput.value.trim()) {
    planIconInput.value = safeText(template.icon, "");
  }
  if (!planNoteInput.value.trim()) {
    planNoteInput.value = safeText(template.note, "");
  }
}

function bindDynamicEvents() {
  todayList.addEventListener("click", (event) => {
    const target = event.target;
    if (!(target instanceof HTMLElement)) {
      return;
    }
    const action = target.closest("[data-status]");
    if (!action) {
      return;
    }
    const planId = action.getAttribute("data-plan-id") || "";
    const status = action.getAttribute("data-status") || "todo";
    setPlanStatus(planId, dateKey(new Date()), status);
    flashStatus("今日状态已更新");
  });

  calendarGrid.addEventListener("click", (event) => {
    const target = event.target;
    if (!(target instanceof HTMLElement)) {
      return;
    }
    const cell = target.closest("[data-day]");
    if (!cell) {
      return;
    }
    const day = cell.getAttribute("data-day");
    if (!day) {
      return;
    }
    state.selectedDate = day;
    saveState();
    renderCalendar();
    renderCalendarDrawer();
    openDrawer("calendar");
  });

  templateList.addEventListener("click", (event) => {
    const target = event.target;
    if (!(target instanceof HTMLElement)) {
      return;
    }
    const editButton = target.closest("[data-template-edit]");
    if (!editButton) {
      return;
    }
    const templateId = editButton.getAttribute("data-template-edit") || "";
    openTemplateDrawer(templateId);
  });

  planList.addEventListener("click", (event) => {
    const target = event.target;
    if (!(target instanceof HTMLElement)) {
      return;
    }
    const editButton = target.closest("[data-plan-edit]");
    if (!editButton) {
      return;
    }
    const planId = editButton.getAttribute("data-plan-edit") || "";
    openPlanDrawer(planId);
  });
}

function loadHelpManualContent(forceReload = false) {
  if (state.helpManualLoaded && !forceReload) {
    return Promise.resolve();
  }
  if (state.helpManualLoadPromise && !forceReload) {
    return state.helpManualLoadPromise;
  }

  helpModalBody.innerHTML = '<p class="help-modal-loading">正在加载说明书...</p>';
  state.helpManualLoadPromise = (async () => {
    try {
      const response = await fetch(HELP_MANUAL_ENDPOINT);
      if (response.status === 401) {
        window.location.href = "/login";
        return;
      }
      if (!response.ok) {
        throw new Error("无法读取用户手册");
      }
      helpModalBody.innerHTML = await response.text();
      state.helpManualLoaded = true;
    } catch (error) {
      state.helpManualLoaded = false;
      helpModalBody.innerHTML = `
        <div class="help-modal-state">
          <p>读取说明书失败：${safeText(error instanceof Error ? error.message : "unknown error")}</p>
          <button type="button" class="secondary-action" data-help-retry="true">重新加载</button>
        </div>
      `;
    } finally {
      state.helpManualLoadPromise = null;
    }
  })();
  return state.helpManualLoadPromise;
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

function wireEvents() {
  viewButtons.forEach((button) => {
    button.addEventListener("click", () => {
      const view = button.dataset.view || "today";
      switchView(view);
      flashStatus(`已切换到${button.textContent?.trim() || "任务视图"}`);
    });
  });

  todayRefreshBtn.addEventListener("click", () => {
    refreshBoard();
    flashStatus("已刷新今日任务");
  });

  calendarPrevBtn.addEventListener("click", () => {
    if (state.calendarMonth === 0) {
      state.calendarMonth = 11;
      state.calendarYear -= 1;
    } else {
      state.calendarMonth -= 1;
    }
    saveState();
    renderCalendar();
  });

  calendarNextBtn.addEventListener("click", () => {
    if (state.calendarMonth === 11) {
      state.calendarMonth = 0;
      state.calendarYear += 1;
    } else {
      state.calendarMonth += 1;
    }
    saveState();
    renderCalendar();
  });

  calendarTodayBtn.addEventListener("click", () => {
    const today = new Date();
    state.calendarYear = today.getFullYear();
    state.calendarMonth = today.getMonth();
    state.selectedDate = dateKey(today);
    saveState();
    renderCalendar();
    renderCalendarDrawer();
    openDrawer("calendar");
  });

  templateCreateBtn.addEventListener("click", () => openTemplateDrawer());
  planCreateBtn.addEventListener("click", () => {
    if (state.templates.length === 0) {
      switchView("templates");
      flashStatus("请先创建任务模板");
      return;
    }
    openPlanDrawer();
  });

  templateForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const now = new Date().toISOString();
    const payload = {
      title: templateTitleInput.value.trim(),
      priority: templatePriorityInput.value,
      duration: Number(templateDurationInput.value || 0),
      tag: templateTagInput.value.trim(),
      color: templateColorInput.value || "#5f79d6",
      icon: templateIconInput.value.trim(),
      note: templateNoteInput.value.trim(),
    };
    if (!payload.title || payload.duration <= 0) {
      flashStatus("请填写完整模板信息");
      return;
    }

    if (state.editingTemplateId) {
      const target = state.templates.find((item) => item.id === state.editingTemplateId);
      if (!target) {
        return;
      }
      Object.assign(target, payload, {updatedAt: now});
      // 同步更新已关联计划的展示字段，避免模板更新后旧计划样式脱节。
      state.plans.forEach((plan) => {
        if (plan.templateId === target.id) {
          if (!plan.icon) {
            plan.icon = payload.icon;
          }
          if (!plan.color) {
            plan.color = payload.color;
          }
        }
      });
      flashStatus("模板已更新");
    } else {
      state.templates.push({
        id: uid("tpl"),
        ...payload,
        createdAt: now,
        updatedAt: now,
      });
      flashStatus("模板已创建");
    }
    saveState();
    refreshBoard();
    closeAllDrawers();
  });

  templateDeleteBtn.addEventListener("click", () => {
    if (!state.editingTemplateId) {
      return;
    }
    const hasPlans = state.plans.some((item) => item.templateId === state.editingTemplateId);
    if (hasPlans && !window.confirm("该模板已被计划使用，删除后将保留计划但不再关联模板。确认删除吗？")) {
      return;
    }
    state.plans = state.plans.map((plan) => {
      if (plan.templateId !== state.editingTemplateId) {
        return plan;
      }
      return {...plan, templateId: ""};
    });
    state.templates = state.templates.filter((item) => item.id !== state.editingTemplateId);
    state.editingTemplateId = "";
    saveState();
    refreshBoard();
    closeAllDrawers();
    flashStatus("模板已删除");
  });

  planTemplateInput.addEventListener("change", () => {
    applyTemplateToPlanForm();
  });

  planForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const selectedTemplate = state.templates.find((item) => item.id === planTemplateInput.value);
    if (!selectedTemplate && state.templates.length > 0) {
      flashStatus("请选择可用模板");
      return;
    }

    const day = planDateInput.value;
    const time = planTimeInput.value;
    if (!day || !time) {
      flashStatus("请填写开始日期和时间");
      return;
    }

    const payload = {
      templateId: planTemplateInput.value,
      title: planTitleInput.value.trim(),
      startAt: `${day}T${time}`,
      cycle: planCycleInput.value,
      priority: planPriorityInput.value,
      duration: Number(planDurationInput.value || 0),
      color: planColorInput.value || selectedTemplate?.color || "#5f79d6",
      icon: planIconInput.value.trim(),
      note: planNoteInput.value.trim(),
    };
    if (!payload.title || payload.duration <= 0) {
      flashStatus("请填写完整计划信息");
      return;
    }

    const now = new Date().toISOString();
    if (state.editingPlanId) {
      const target = state.plans.find((item) => item.id === state.editingPlanId);
      if (!target) {
        return;
      }
      Object.assign(target, payload, {updatedAt: now});
      flashStatus("计划已更新");
    } else {
      state.plans.push({
        id: uid("plan"),
        ...payload,
        progressByDate: {},
        createdAt: now,
        updatedAt: now,
      });
      flashStatus("计划已创建");
    }
    saveState();
    refreshBoard();
    closeAllDrawers();
  });

  planDeleteBtn.addEventListener("click", () => {
    if (!state.editingPlanId) {
      return;
    }
    state.plans = state.plans.filter((item) => item.id !== state.editingPlanId);
    state.editingPlanId = "";
    saveState();
    refreshBoard();
    closeAllDrawers();
    flashStatus("计划已删除");
  });

  calendarDrawerClose.addEventListener("click", closeAllDrawers);
  templateDrawerClose.addEventListener("click", closeAllDrawers);
  planDrawerClose.addEventListener("click", closeAllDrawers);
  drawerBackdrop.addEventListener("click", closeAllDrawers);

  helpBtn.addEventListener("click", openHelpModal);
  helpModalClose.addEventListener("click", closeHelpModal);
  helpModal.addEventListener("click", (event) => {
    const target = event.target;
    if (target instanceof HTMLElement && target.dataset.helpClose === "backdrop") {
      closeHelpModal();
    }
    if (target instanceof HTMLElement && target.closest("[data-help-retry='true']")) {
      void loadHelpManualContent(true);
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      if (!helpModal.hidden) {
        closeHelpModal();
        return;
      }
      if (state.activeDrawer) {
        closeAllDrawers();
      }
    }
  });
}

function initializeThemeAndUserMenu() {
  if (window.__readingTheme) {
    window.__readingTheme.initThemeToggle(themeToggleBtn, {
      onThemeChange: (theme) => {
        flashStatus(theme === "dark" ? "已切换到暗色" : "已切换到浅色");
      },
    });
  }
  if (window.__readingUserMenu) {
    window.__readingUserMenu.initUserMenu({button: userMenuBtn, panel: userMenuPanel});
  }
}

function initialize() {
  loadState();
  switchView(state.view);
  refreshBoard();
  bindDynamicEvents();
  wireEvents();
  initializeThemeAndUserMenu();
  setStatus("就绪");
}

initialize();
