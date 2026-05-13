const HELP_MANUAL_ENDPOINT = "/help/user-manual";
const TASKS_STORAGE_KEY = "reading-task-center-v2";
const STATUS_RESET_MS = 2200;
const MAX_CALENDAR_DOTS = 4;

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
const planSelectionBtn = document.getElementById("tasks-plan-selection-btn");
const planBatchDeleteBtn = document.getElementById("tasks-plan-batch-delete-btn");

const statsTotalPlans = document.getElementById("tasks-stats-total-plans");
const statsTotalTemplates = document.getElementById("tasks-stats-total-templates");
const statsTotalMinutes = document.getElementById("tasks-stats-total-minutes");
const priorityBars = document.getElementById("tasks-priority-bars");
const statsLineChart = document.getElementById("tasks-stats-line-chart");
const statsPieChart = document.getElementById("tasks-stats-pie-chart");

const drawerBackdrop = document.getElementById("tasks-drawer-backdrop");
const calendarDrawer = document.getElementById("tasks-calendar-drawer");
const calendarDrawerClose = document.getElementById("tasks-calendar-drawer-close");
const calendarDrawerTitle = document.getElementById("tasks-calendar-drawer-title");
const calendarDrawerSummary = document.getElementById("tasks-calendar-drawer-summary");
const calendarDayList = document.getElementById("tasks-calendar-day-list");

const detailDrawer = document.getElementById("tasks-detail-drawer");
const detailDrawerClose = document.getElementById("tasks-detail-drawer-close");
const detailTitle = document.getElementById("tasks-detail-title");
const detailMeta = document.getElementById("tasks-detail-meta");
const detailNote = document.getElementById("tasks-detail-note");
const detailStatusPill = document.getElementById("tasks-detail-status-pill");
const detailSetTodoBtn = document.getElementById("tasks-detail-set-todo");
const detailSetProgressBtn = document.getElementById("tasks-detail-set-progress");
const detailSetDoneBtn = document.getElementById("tasks-detail-set-done");
const detailOpenPlanBtn = document.getElementById("tasks-detail-open-plan");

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
const templateIconPicker = document.getElementById("tasks-template-icon-picker");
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

const ICON_LIBRARY = [
  {
    group: "阅读",
    icons: ["menu_book", "auto_stories", "library_books", "bookmark", "book_5"],
  },
  {
    group: "写作",
    icons: ["edit_note", "history_edu", "stylus_note", "description", "draw"],
  },
  {
    group: "复盘",
    icons: ["analytics", "fact_check", "find_in_page", "summarize", "checklist_rtl"],
  },
  {
    group: "计划",
    icons: ["calendar_month", "event", "schedule", "alarm", "task_alt"],
  },
  {
    group: "专注",
    icons: ["mindfulness", "bolt", "rocket_launch", "self_improvement", "timer"],
  },
];

const PRIORITY_META = {
  high: {label: "HIGH", display: "高优先级"},
  medium: {label: "MEDIUM", display: "中优先级"},
  low: {label: "LOW", display: "低优先级"},
};

const state = {
  view: "today",
  selectedDate: dateKey(new Date()),
  calendarYear: new Date().getFullYear(),
  calendarMonth: new Date().getMonth(),
  templates: [],
  plans: [],
  editingTemplateId: "",
  editingPlanId: "",
  planSelectionMode: false,
  selectedPlanIds: new Set(),
  detailTask: null,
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

function toLocalDateInputValue(date) {
  const pad = (value) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function toTimeInputValue(date) {
  const pad = (value) => String(value).padStart(2, "0");
  return `${pad(date.getHours())}:${pad(date.getMinutes())}`;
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

function safeColor(value, fallback = "#7c7b80") {
  const text = safeText(value, fallback);
  if (/^#[0-9a-fA-F]{6}$/.test(text)) {
    return text;
  }
  return fallback;
}

function priorityLabel(priority) {
  if (priority === "high") return PRIORITY_META.high.label;
  if (priority === "low") return PRIORITY_META.low.label;
  return PRIORITY_META.medium.label;
}

function priorityDisplay(priority) {
  if (priority === "high") return PRIORITY_META.high.display;
  if (priority === "low") return PRIORITY_META.low.display;
  return PRIORITY_META.medium.display;
}

function statusLabel(status) {
  if (status === "done") return "DONE";
  if (status === "in_progress") return "ACTIVE";
  return "TODO";
}

function statusDisplay(status) {
  if (status === "done") return "已完成";
  if (status === "in_progress") return "进行中";
  return "未开始";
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

function cycleLabel(cycle) {
  if (cycle === "daily") return "每天";
  if (cycle === "weekly") return "每周";
  if (cycle === "monthly") return "每月";
  return "仅一次";
}

function iconMarkup(iconName, ariaLabel = "任务图标") {
  const name = safeText(iconName, "menu_book");
  return `<span class="material-symbols-outlined tasks-ms-icon" aria-label="${ariaLabel}">${name}</span>`;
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

function getTemplateById(templateId) {
  return state.templates.find((item) => item.id === templateId) || null;
}

function getPlanById(planId) {
  return state.plans.find((item) => item.id === planId) || null;
}

function getTaskStatus(plan, dayKey) {
  if (!plan.progressByDate) {
    return "todo";
  }
  return plan.progressByDate[dayKey] || "todo";
}

function setTaskStatus(planId, dayKey, status) {
  const plan = getPlanById(planId);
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
  if (Number.isNaN(start.getTime())) {
    return false;
  }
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
    .map((plan) => {
      const template = getTemplateById(plan.templateId);
      return {
        ...plan,
        tag: safeText(plan.tag, template?.tag || "未分类"),
        color: safeColor(plan.color, template?.color || "#7c7b80"),
        icon: safeText(plan.icon, template?.icon || "menu_book"),
        status: getTaskStatus(plan, dayKey),
      };
    })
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

function loadState() {
  try {
    const raw = window.localStorage.getItem(TASKS_STORAGE_KEY);
    if (!raw) {
      return;
    }
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object") {
      return;
    }
    state.templates = Array.isArray(parsed.templates) ? parsed.templates : [];
    state.plans = Array.isArray(parsed.plans) ? parsed.plans : [];
    state.selectedDate = safeText(parsed.selectedDate, dateKey(new Date()));
    state.calendarYear = Number(parsed.calendarYear) || parseDateKey(state.selectedDate).getFullYear();
    state.calendarMonth = Number(parsed.calendarMonth);
    state.view = safeText(parsed.view, "today");
    if (!Number.isInteger(state.calendarMonth) || state.calendarMonth < 0 || state.calendarMonth > 11) {
      state.calendarMonth = parseDateKey(state.selectedDate).getMonth();
    }
    if (!["today", "calendar", "templates", "plans", "stats"].includes(state.view)) {
      state.view = "today";
    }
    const selectedPlanIds = Array.isArray(parsed.selectedPlanIds) ? parsed.selectedPlanIds : [];
    state.selectedPlanIds = new Set(selectedPlanIds.map((item) => String(item)));
  } catch (_) {
    // ignore bad local data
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
        view: state.view,
        selectedPlanIds: Array.from(state.selectedPlanIds),
      }),
    );
  } catch (_) {
    // localStorage unavailable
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
  saveState();
}

function closeAllDrawers() {
  state.activeDrawer = "";
  drawerBackdrop.hidden = true;
  [calendarDrawer, templateDrawer, planDrawer, detailDrawer].forEach((drawer) => {
    drawer.hidden = true;
  });
}

function openDrawer(name) {
  closeAllDrawers();
  const showBackdrop = name === "template";
  if (name === "calendar") {
    calendarDrawer.hidden = false;
  } else if (name === "template") {
    templateDrawer.hidden = false;
  } else if (name === "plan") {
    planDrawer.hidden = false;
  } else if (name === "detail") {
    detailDrawer.hidden = false;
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
    todayList.innerHTML = '<p class="empty-text">今天还没有计划，给自己安排一个专注时刻吧。</p>';
    return;
  }

  const fragment = document.createDocumentFragment();
  summary.tasks.forEach((task) => {
    const item = document.createElement("article");
    item.className = `tasks-task-card ${statusClass(task.status)}`;
    item.dataset.taskOpen = task.id;
    item.dataset.taskDay = today;
    item.innerHTML = `
      <div class="tasks-task-leading">
        <button type="button" class="tasks-task-check" data-task-open="${task.id}" data-task-day="${today}">
          ${task.status === "done" ? '<span class="material-symbols-outlined">check</span>' : ""}
          ${task.status === "in_progress" ? '<span class="tasks-task-pulse"></span>' : ""}
        </button>
      </div>
      <div class="tasks-task-main">
        <div class="tasks-task-topline">
          <span class="tasks-priority-chip ${priorityClass(task.priority)}">${priorityLabel(task.priority)}</span>
          <span class="tasks-task-tag">${safeText(task.tag, "阅读")}</span>
        </div>
        <h5 class="${task.status === "done" ? "is-strike" : ""}">
          ${iconMarkup(task.icon)}
          <span>${safeText(task.title)}</span>
        </h5>
        <p class="tasks-item-meta">${task.duration} 分钟 · ${formatDateTime(task.startAt)}</p>
      </div>
      <div class="tasks-task-side">
        <span class="tasks-status-word ${statusClass(task.status)}">${statusLabel(task.status)}</span>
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
    const tasks = getTasksByDate(key);
    const dots = tasks
      .slice(0, MAX_CALENDAR_DOTS)
      .map((task) => `<i class="tasks-day-dot" style="background:${safeColor(task.color)}"></i>`)
      .join("");
    const more = tasks.length > MAX_CALENDAR_DOTS ? `<span class="tasks-day-more">+${tasks.length - MAX_CALENDAR_DOTS}</span>` : "";

    const cell = document.createElement("button");
    cell.type = "button";
    cell.className = "tasks-calendar-cell";
    if (key === todayKey) cell.classList.add("is-today");
    if (key === state.selectedDate) cell.classList.add("is-selected");
    cell.dataset.day = key;
    cell.innerHTML = `
      <span class="tasks-calendar-day-number">${day}</span>
      <span class="tasks-calendar-day-dots">${dots}${more}</span>
    `;
    calendarGrid.appendChild(cell);
  }
}

function renderCalendarDrawer() {
  const summary = summarizeDay(state.selectedDate);
  calendarDrawerTitle.textContent = formatDateLabel(state.selectedDate);
  calendarDrawerSummary.textContent = `共 ${summary.tasks.length} 项 · 已完成 ${summary.done} 项 · 进行中 ${summary.inProgress} 项`;
  calendarDayList.innerHTML = "";
  if (summary.tasks.length === 0) {
    calendarDayList.innerHTML = '<p class="empty-text">这一天留给了休息与酝酿。</p>';
    return;
  }
  const fragment = document.createDocumentFragment();
  summary.tasks.forEach((task) => {
    const item = document.createElement("article");
    item.className = `tasks-mini-card ${statusClass(task.status)}`;
    item.innerHTML = `
      <button type="button" class="tasks-mini-open" data-task-open="${task.id}" data-task-day="${state.selectedDate}">
        <div class="tasks-mini-copy">
          <h5>${iconMarkup(task.icon)} <span>${safeText(task.title)}</span></h5>
          <p>${formatDateTime(task.startAt)} · ${task.duration} 分钟 · ${priorityLabel(task.priority)}</p>
        </div>
        <span class="tasks-status-word ${statusClass(task.status)}">${statusLabel(task.status)}</span>
      </button>
    `;
    fragment.appendChild(item);
  });
  calendarDayList.appendChild(fragment);
}

function renderTemplateList() {
  templateList.innerHTML = "";
  if (state.templates.length === 0) {
    templateList.innerHTML = '<p class="empty-text">还没有模板，先把你的第一条习惯写下来。</p>';
    return;
  }
  const fragment = document.createDocumentFragment();
  state.templates.forEach((template) => {
    const usedCount = state.plans.filter((plan) => plan.templateId === template.id).length;
    const item = document.createElement("article");
    item.className = "tasks-template-card";
    item.innerHTML = `
      <div class="tasks-template-head">
        <div class="tasks-template-icon" style="color:${safeColor(template.color)}">
          ${iconMarkup(template.icon)}
        </div>
        <span class="tasks-priority-chip ${priorityClass(template.priority)}">${priorityLabel(template.priority)}</span>
      </div>
      <h5>${safeText(template.title)}</h5>
      <p class="tasks-item-meta">${safeText(template.tag, "未分类")} · ${template.duration} 分钟 · 已使用 ${usedCount} 次</p>
      <p class="tasks-item-note">${safeText(template.note, "每一次复用，都是对目标的靠近。")}</p>
      <div class="tasks-template-actions">
        <button type="button" class="secondary-action" data-template-edit="${template.id}">编辑模板</button>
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

function renderPlanIconOptions() {
  const current = safeText(planIconInput.value, "menu_book");
  planIconInput.innerHTML = "";
  const seen = new Set();
  ICON_LIBRARY.forEach((group) => {
    group.icons.forEach((iconName) => {
      if (seen.has(iconName)) {
        return;
      }
      seen.add(iconName);
      const option = document.createElement("option");
      option.value = iconName;
      option.textContent = `${group.group} · ${iconName}`;
      planIconInput.appendChild(option);
    });
  });
  if (planIconInput.options.length === 0) {
    const option = document.createElement("option");
    option.value = "menu_book";
    option.textContent = "阅读 · menu_book";
    planIconInput.appendChild(option);
  }
  planIconInput.value = seen.has(current) ? current : "menu_book";
}

function renderPlanSelectionControls() {
  if (!planSelectionBtn || !planBatchDeleteBtn) {
    return;
  }
  planSelectionBtn.textContent = state.planSelectionMode ? "退出选择" : "批量选择";
  const selectedCount = state.selectedPlanIds.size;
  planBatchDeleteBtn.hidden = !state.planSelectionMode || selectedCount === 0;
  if (!planBatchDeleteBtn.hidden) {
    planBatchDeleteBtn.textContent = `删除选中（${selectedCount}）`;
  }
}

function renderPlanList() {
  planList.innerHTML = "";
  if (state.plans.length === 0) {
    planList.innerHTML = '<p class="empty-text">还没有任务计划，先为自己安排一次深度投入。</p>';
    renderPlanSelectionControls();
    return;
  }
  const sorted = [...state.plans].sort((left, right) => new Date(left.startAt).getTime() - new Date(right.startAt).getTime());
  const fragment = document.createDocumentFragment();
  const todayKey = dateKey(new Date());
  sorted.forEach((plan) => {
    const template = getTemplateById(plan.templateId);
    const currentStatus = getTaskStatus(plan, todayKey);
    const isSelected = state.selectedPlanIds.has(plan.id);
    const item = document.createElement("article");
    item.className = `tasks-plan-card ${statusClass(currentStatus)} ${isSelected ? "is-selected" : ""}`;
    item.dataset.planCard = plan.id;
    item.innerHTML = `
      <button type="button" class="tasks-plan-card-main" data-plan-card="${plan.id}">
        <div class="tasks-plan-card-topline">
          <span class="tasks-priority-chip ${priorityClass(plan.priority)}">${priorityLabel(plan.priority)}</span>
          <span class="tasks-status-word ${statusClass(currentStatus)}">${statusLabel(currentStatus)}</span>
        </div>
        <h5>${iconMarkup(safeText(plan.icon, template?.icon || "menu_book"))} <span>${safeText(plan.title)}</span></h5>
        <p class="tasks-item-meta">
          ${formatDateTime(plan.startAt)} · ${cycleLabel(plan.cycle)} · ${plan.duration} 分钟 · ${safeText(plan.tag, template?.tag || "未分类")}
        </p>
      </button>
      <div class="tasks-plan-card-actions">
        ${
          state.planSelectionMode
            ? `<button type="button" class="secondary-action tasks-plan-select-btn" data-plan-select="${plan.id}">${isSelected ? "已选中" : "选择"}</button>`
            : '<button type="button" class="secondary-action" data-plan-edit="' + plan.id + '">查看 / 编辑</button>'
        }
      </div>
    `;
    fragment.appendChild(item);
  });
  planList.appendChild(fragment);
  renderPlanSelectionControls();
}

function renderPriorityBars() {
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

function renderStatsLineChart() {
  const dayKeys = [];
  const values = [];
  for (let index = 6; index >= 0; index -= 1) {
    const date = new Date();
    date.setDate(date.getDate() - index);
    const key = dateKey(date);
    dayKeys.push(key);
    const summary = summarizeDay(key);
    const total = summary.tasks.length;
    const ratio = total === 0 ? 0 : Math.round((summary.done / total) * 100);
    values.push(ratio);
  }
  const width = 520;
  const height = 180;
  const padding = 24;
  const stepX = (width - padding * 2) / 6;
  const points = values.map((value, index) => {
    const x = padding + index * stepX;
    const y = height - padding - (value / 100) * (height - padding * 2);
    return {x, y, value};
  });
  const polyline = points.map((point) => `${point.x},${point.y}`).join(" ");
  const markers = points
    .map(
      (point) => `
      <circle cx="${point.x}" cy="${point.y}" r="4" class="tasks-line-dot"></circle>
      <text x="${point.x}" y="${point.y - 10}" text-anchor="middle" class="tasks-line-value">${point.value}%</text>
    `,
    )
    .join("");
  const labels = dayKeys
    .map((key, index) => {
      const date = parseDateKey(key);
      const label = `${date.getMonth() + 1}/${date.getDate()}`;
      const x = padding + index * stepX;
      return `<text x="${x}" y="${height - 4}" text-anchor="middle" class="tasks-line-label">${label}</text>`;
    })
    .join("");

  statsLineChart.innerHTML = `
    <svg viewBox="0 0 ${width} ${height}" role="img" aria-label="近七日任务完成率折线图">
      <line x1="${padding}" y1="${height - padding}" x2="${width - padding}" y2="${height - padding}" class="tasks-line-axis"></line>
      <line x1="${padding}" y1="${padding}" x2="${padding}" y2="${height - padding}" class="tasks-line-axis"></line>
      <polyline points="${polyline}" class="tasks-line-path"></polyline>
      ${markers}
      ${labels}
    </svg>
  `;
}

function renderStatsPieChart() {
  const counts = {todo: 0, in_progress: 0, done: 0};
  const today = dateKey(new Date());
  state.plans.forEach((plan) => {
    const status = getTaskStatus(plan, today);
    if (status in counts) {
      counts[status] += 1;
    }
  });
  const total = Math.max(1, counts.todo + counts.in_progress + counts.done);
  const doneDeg = Math.round((counts.done / total) * 360);
  const progressDeg = Math.round((counts.in_progress / total) * 360);
  const todoDeg = Math.max(0, 360 - doneDeg - progressDeg);

  const conic = `conic-gradient(
    #2f8d46 0deg ${doneDeg}deg,
    #5f79d6 ${doneDeg}deg ${doneDeg + progressDeg}deg,
    #9a9ba1 ${doneDeg + progressDeg}deg ${doneDeg + progressDeg + todoDeg}deg
  )`;

  statsPieChart.innerHTML = `
    <div class="tasks-pie-wrap">
      <div class="tasks-pie-ring" style="background:${conic}"></div>
      <div class="tasks-pie-legend">
        <div><i class="done"></i><span>DONE</span><strong>${counts.done}</strong></div>
        <div><i class="progress"></i><span>ACTIVE</span><strong>${counts.in_progress}</strong></div>
        <div><i class="todo"></i><span>TODO</span><strong>${counts.todo}</strong></div>
      </div>
    </div>
  `;
}

function renderStats() {
  statsTotalPlans.textContent = String(state.plans.length);
  statsTotalTemplates.textContent = String(state.templates.length);
  const totalMinutes = state.plans.reduce((sum, plan) => sum + Number(plan.duration || 0), 0);
  statsTotalMinutes.textContent = `${totalMinutes} 分钟`;
  renderPriorityBars();
  renderStatsLineChart();
  renderStatsPieChart();
}

function renderTemplateIconPicker(selectedIcon = "menu_book") {
  templateIconPicker.innerHTML = "";
  ICON_LIBRARY.forEach((group) => {
    const groupNode = document.createElement("section");
    groupNode.className = "tasks-icon-group";
    const title = document.createElement("h6");
    title.textContent = group.group;
    groupNode.appendChild(title);

    const grid = document.createElement("div");
    grid.className = "tasks-icon-grid";
    group.icons.forEach((iconName) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "tasks-icon-option";
      if (iconName === selectedIcon) {
        button.classList.add("is-active");
      }
      button.dataset.templateIconOption = iconName;
      button.innerHTML = iconMarkup(iconName, `${group.group}图标`);
      grid.appendChild(button);
    });
    groupNode.appendChild(grid);
    templateIconPicker.appendChild(groupNode);
  });
}

function refreshBoard() {
  if (!state.planSelectionMode) {
    state.selectedPlanIds.clear();
  }
  renderQuickStats();
  renderTodayView();
  renderCalendar();
  renderCalendarDrawer();
  renderTemplateList();
  renderTemplateSelectOptions();
  renderPlanIconOptions();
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
    templateColorInput.value = safeColor(current.color, "#5f79d6");
    templateIconInput.value = safeText(current.icon, "menu_book");
    templateNoteInput.value = safeText(current.note, "");
    templateDeleteBtn.hidden = false;
  } else {
    templateDrawerTitle.textContent = "新建模板";
    templateForm.reset();
    templatePriorityInput.value = "medium";
    templateDurationInput.value = "30";
    templateColorInput.value = "#5f79d6";
    templateIconInput.value = "menu_book";
    templateDeleteBtn.hidden = true;
  }
  renderTemplateIconPicker(templateIconInput.value || "menu_book");
  openDrawer("template");
}

function applyTemplateToPlanForm() {
  const template = getTemplateById(planTemplateInput.value);
  if (!template) {
    return;
  }
  if (!planTitleInput.value.trim()) {
    planTitleInput.value = template.title;
  }
  planPriorityInput.value = template.priority;
  planDurationInput.value = String(template.duration);
  planColorInput.value = safeColor(template.color, "#5f79d6");
  if (!planIconInput.value || planIconInput.value === "menu_book") {
    planIconInput.value = safeText(template.icon, "menu_book");
  }
  if (!planNoteInput.value.trim()) {
    planNoteInput.value = safeText(template.note, "");
  }
}

function openPlanDrawer(planId = "") {
  state.editingPlanId = planId;
  const current = getPlanById(planId);
  if (current) {
    planDrawerTitle.textContent = "编辑计划";
    planTemplateInput.value = current.templateId;
    planTitleInput.value = current.title;
    const date = new Date(current.startAt);
    planDateInput.value = toLocalDateInputValue(date);
    planTimeInput.value = toTimeInputValue(date);
    planCycleInput.value = current.cycle;
    planPriorityInput.value = current.priority;
    planDurationInput.value = String(current.duration);
    planColorInput.value = safeColor(current.color, "#5f79d6");
    planIconInput.value = safeText(current.icon, "menu_book");
    planNoteInput.value = safeText(current.note, "");
    planDeleteBtn.hidden = false;
  } else {
    planDrawerTitle.textContent = "安排计划";
    planForm.reset();
    if (state.templates.length > 0) {
      planTemplateInput.value = state.templates[0].id;
    }
    const now = new Date();
    planDateInput.value = toLocalDateInputValue(now);
    planTimeInput.value = toTimeInputValue(now);
    planCycleInput.value = "once";
    planPriorityInput.value = "medium";
    planDurationInput.value = "30";
    planColorInput.value = "#5f79d6";
    planIconInput.value = "menu_book";
    planDeleteBtn.hidden = true;
    applyTemplateToPlanForm();
  }
  renderPlanIconOptions();
  openDrawer("plan");
}

function openTaskDetail(planId, dayKey) {
  const plan = getPlanById(planId);
  if (!plan) {
    return;
  }
  const template = getTemplateById(plan.templateId);
  const icon = safeText(plan.icon, template?.icon || "menu_book");
  const status = getTaskStatus(plan, dayKey);
  state.detailTask = {planId, dayKey};

  detailTitle.innerHTML = `${iconMarkup(icon)} <span>${safeText(plan.title)}</span>`;
  detailMeta.textContent = `${formatDateLabel(dayKey)} · ${formatDateTime(plan.startAt)} · ${cycleLabel(plan.cycle)} · ${plan.duration} 分钟 · ${priorityDisplay(plan.priority)}`;
  detailNote.textContent = safeText(plan.note, "把注意力放在下一步，成长自然发生。");
  detailStatusPill.className = `tasks-status-badge ${statusClass(status)}`;
  detailStatusPill.textContent = statusLabel(status);
  openDrawer("detail");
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

function bindDynamicEvents() {
  todayList.addEventListener("click", (event) => {
    const target = event.target;
    if (!(target instanceof HTMLElement)) {
      return;
    }
    const openNode = target.closest("[data-task-open]");
    if (!openNode) {
      return;
    }
    const planId = openNode.getAttribute("data-task-open") || "";
    const day = openNode.getAttribute("data-task-day") || dateKey(new Date());
    openTaskDetail(planId, day);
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

  calendarDayList.addEventListener("click", (event) => {
    const target = event.target;
    if (!(target instanceof HTMLElement)) {
      return;
    }
    const openNode = target.closest("[data-task-open]");
    if (!openNode) {
      return;
    }
    const planId = openNode.getAttribute("data-task-open") || "";
    const day = openNode.getAttribute("data-task-day") || state.selectedDate;
    openTaskDetail(planId, day);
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
    const selectButton = target.closest("[data-plan-select]");
    if (selectButton) {
      const planId = selectButton.getAttribute("data-plan-select") || "";
      if (planId) {
        if (state.selectedPlanIds.has(planId)) {
          state.selectedPlanIds.delete(planId);
        } else {
          state.selectedPlanIds.add(planId);
        }
        saveState();
        renderPlanList();
      }
      return;
    }

    const editButton = target.closest("[data-plan-edit]");
    if (editButton) {
      const planId = editButton.getAttribute("data-plan-edit") || "";
      openPlanDrawer(planId);
      return;
    }

    const card = target.closest("[data-plan-card]");
    if (!card) {
      return;
    }
    const planId = card.getAttribute("data-plan-card") || "";
    if (!planId) {
      return;
    }
    if (state.planSelectionMode) {
      if (state.selectedPlanIds.has(planId)) {
        state.selectedPlanIds.delete(planId);
      } else {
        state.selectedPlanIds.add(planId);
      }
      saveState();
      renderPlanList();
      return;
    }
    openPlanDrawer(planId);
  });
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

  if (planSelectionBtn) {
    planSelectionBtn.addEventListener("click", () => {
      state.planSelectionMode = !state.planSelectionMode;
      if (!state.planSelectionMode) {
        state.selectedPlanIds.clear();
      }
      saveState();
      renderPlanList();
    });
  }

  if (planBatchDeleteBtn) {
    planBatchDeleteBtn.addEventListener("click", () => {
      const selected = Array.from(state.selectedPlanIds);
      if (selected.length === 0) {
        return;
      }
      if (!window.confirm(`确认删除选中的 ${selected.length} 个计划吗？`)) {
        return;
      }
      state.plans = state.plans.filter((plan) => !state.selectedPlanIds.has(plan.id));
      state.selectedPlanIds.clear();
      state.planSelectionMode = false;
      saveState();
      refreshBoard();
      flashStatus("已删除选中计划");
    });
  }

  templateIconPicker.addEventListener("click", (event) => {
    const target = event.target;
    if (!(target instanceof HTMLElement)) {
      return;
    }
    const option = target.closest("[data-template-icon-option]");
    if (!option) {
      return;
    }
    const iconName = option.getAttribute("data-template-icon-option") || "menu_book";
    templateIconInput.value = iconName;
    renderTemplateIconPicker(iconName);
  });

  templateForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const now = new Date().toISOString();
    const payload = {
      title: templateTitleInput.value.trim(),
      priority: templatePriorityInput.value,
      duration: Number(templateDurationInput.value || 0),
      tag: templateTagInput.value.trim(),
      color: safeColor(templateColorInput.value, "#5f79d6"),
      icon: safeText(templateIconInput.value, "menu_book"),
      note: templateNoteInput.value.trim(),
    };

    if (!payload.title || payload.duration <= 0) {
      flashStatus("请填写完整模板信息");
      return;
    }

    if (state.editingTemplateId) {
      const target = getTemplateById(state.editingTemplateId);
      if (!target) {
        return;
      }
      Object.assign(target, payload, {updatedAt: now});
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
    if (hasPlans && !window.confirm("该模板仍被计划使用，删除后计划会保留但解除模板关联。确认删除吗？")) {
      return;
    }
    state.plans = state.plans.map((plan) => (plan.templateId === state.editingTemplateId ? {...plan, templateId: ""} : plan));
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
    const selectedTemplate = getTemplateById(planTemplateInput.value);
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
      color: safeColor(planColorInput.value, selectedTemplate?.color || "#5f79d6"),
      icon: safeText(planIconInput.value, selectedTemplate?.icon || "menu_book"),
      note: planNoteInput.value.trim(),
      tag: safeText(selectedTemplate?.tag, "未分类"),
    };
    if (!payload.title || payload.duration <= 0) {
      flashStatus("请填写完整计划信息");
      return;
    }

    const now = new Date().toISOString();
    if (state.editingPlanId) {
      const target = getPlanById(state.editingPlanId);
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

  detailSetTodoBtn.addEventListener("click", () => {
    if (!state.detailTask) return;
    setTaskStatus(state.detailTask.planId, state.detailTask.dayKey, "todo");
    openTaskDetail(state.detailTask.planId, state.detailTask.dayKey);
  });
  detailSetProgressBtn.addEventListener("click", () => {
    if (!state.detailTask) return;
    setTaskStatus(state.detailTask.planId, state.detailTask.dayKey, "in_progress");
    openTaskDetail(state.detailTask.planId, state.detailTask.dayKey);
  });
  detailSetDoneBtn.addEventListener("click", () => {
    if (!state.detailTask) return;
    setTaskStatus(state.detailTask.planId, state.detailTask.dayKey, "done");
    openTaskDetail(state.detailTask.planId, state.detailTask.dayKey);
  });
  detailOpenPlanBtn.addEventListener("click", () => {
    if (!state.detailTask) return;
    openPlanDrawer(state.detailTask.planId);
  });

  calendarDrawerClose.addEventListener("click", closeAllDrawers);
  detailDrawerClose.addEventListener("click", closeAllDrawers);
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
