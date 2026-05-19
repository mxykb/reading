const HELP_MANUAL_ENDPOINT = "/help/user-manual";
const TASKS_STATE_ENDPOINT = "/tasks/state";
const TASK_TAG_OPTIONS_ENDPOINT = "/tasks/tag-options";
const TASK_AI_WEBSOCKET_ENDPOINT = "/ws/tasks/ai-create";
const STATUS_RESET_MS = 2200;
const MAX_CALENDAR_DOTS = 4;
const RECENT_STATS_DAYS = 14;
const PDF_CJK_FONT_NAME = "NotoSansSC";
const PDF_CJK_FONT_FILE = "NotoSansSC-wght.ttf";
const PDF_CJK_FONT_URL = "https://raw.githubusercontent.com/google/fonts/main/ofl/notosanssc/NotoSansSC%5Bwght%5D.ttf";
const TASK_AI_LOADING_STEPS = ["正在理解你的任务描述...", "正在匹配模板...", "正在生成计划草稿..."];

const TASK_AI_ACTION_TIMEOUT_MS = {generate: 150000, create: 45000, confirm: 45000};
const TASK_AI_DEFAULT_TIMEOUT_MS = 45000;

const requestStatus = document.getElementById("tasks-request-status");
const themeToggleBtn = document.getElementById("tasks-theme-toggle-btn");
const userMenuBtn = document.getElementById("tasks-user-menu-btn");
const userMenuPanel = document.getElementById("tasks-user-menu-panel");

const helpBtn = document.getElementById("tasks-help-btn");
const helpModal = document.getElementById("tasks-help-modal");
const helpModalBody = document.getElementById("tasks-help-modal-body");
const helpModalClose = document.getElementById("tasks-help-modal-close");

const viewButtons = Array.from(document.querySelectorAll(".tasks-view-switch[data-view]"));
const viewSections = {
  today: document.getElementById("tasks-view-today"),
  calendar: document.getElementById("tasks-view-calendar"),
  templates: document.getElementById("tasks-view-templates"),
  plans: document.getElementById("tasks-view-plans"),
  "daily-record": document.getElementById("tasks-view-daily-record"),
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
const todaySortInput = document.getElementById("tasks-today-sort");

const calendarTitle = document.getElementById("tasks-calendar-title");
const calendarGrid = document.getElementById("tasks-calendar-grid");
const calendarPrevBtn = document.getElementById("tasks-calendar-prev-btn");
const calendarNextBtn = document.getElementById("tasks-calendar-next-btn");
const calendarTodayBtn = document.getElementById("tasks-calendar-today-btn");

const templateCreateBtn = document.getElementById("tasks-template-create-btn");
const templateList = document.getElementById("tasks-template-list");
const planCreateBtn = document.getElementById("tasks-plan-create-btn");
const goalCreateBtn = document.getElementById("tasks-goal-create-btn");
const planAiCreateBtn = document.getElementById("tasks-plan-ai-create-btn");
const planList = document.getElementById("tasks-plan-list");
const planKindTaskBtn = document.getElementById("tasks-plan-kind-task-btn");
const planKindGoalBtn = document.getElementById("tasks-plan-kind-goal-btn");
const planSelectionBtn = document.getElementById("tasks-plan-selection-btn");
const planBatchDeleteBtn = document.getElementById("tasks-plan-batch-delete-btn");

const dailyDateLabel = document.getElementById("tasks-daily-date-label");
const dailyDatePickerInput = document.getElementById("tasks-daily-date-picker");
const dailyPrevDateBtn = document.getElementById("tasks-daily-prev-date-btn");
const dailyNextDateBtn = document.getElementById("tasks-daily-next-date-btn");
const dailyMoodInput = document.getElementById("tasks-daily-mood");
const dailyEnergyInput = document.getElementById("tasks-daily-energy");
const dailyFocusInput = document.getElementById("tasks-daily-focus");
const dailyCompletionInput = document.getElementById("tasks-daily-completion");
const dailySummaryInput = document.getElementById("tasks-daily-summary");
const dailyQuickActionInput = document.getElementById("tasks-daily-quick-action-input");
const dailyQuickActionBtn = document.getElementById("tasks-daily-quick-action-btn");
const dailyActionForm = document.getElementById("tasks-daily-action-form");
const dailyActionIdInput = document.getElementById("tasks-daily-action-id");
const dailyActionTitleInput = document.getElementById("tasks-daily-action-title");
const dailyActionCategoryInput = document.getElementById("tasks-daily-action-category");
const dailyActionTimeInput = document.getElementById("tasks-daily-action-time");
const dailyActionStatusInput = document.getElementById("tasks-daily-action-status");
const dailyActionSourceTypeInput = document.getElementById("tasks-daily-action-source-type");
const dailyActionTaskIdInput = document.getElementById("tasks-daily-action-task-id");
const dailyActionNoteInput = document.getElementById("tasks-daily-action-note");
const dailyActionResetBtn = document.getElementById("tasks-daily-action-reset-btn");
const dailyActionList = document.getElementById("tasks-daily-action-list");
const dailyEventsInput = document.getElementById("tasks-daily-events-text");
const dailyThoughtsInput = document.getElementById("tasks-daily-thoughts-text");
const dailyMainEmotionInput = document.getElementById("tasks-daily-main-emotion");
const dailyEmotionTriggerInput = document.getElementById("tasks-daily-emotion-trigger");
const dailyEmotionBehaviorInput = document.getElementById("tasks-daily-emotion-behavior");
const dailyEmotionThoughtInput = document.getElementById("tasks-daily-emotion-thought");
const dailyEmotionAiHintInput = document.getElementById("tasks-daily-emotion-ai-hint");
const dailyEmotionAiBtn = document.getElementById("tasks-daily-emotion-ai-btn");
const dailyReviewGoodInput = document.getElementById("tasks-daily-review-good");
const dailyReviewImproveInput = document.getElementById("tasks-daily-review-improve");
const dailyReviewQuoteInput = document.getElementById("tasks-daily-review-quote");
const dailyReviewTomorrowInput = document.getElementById("tasks-daily-review-tomorrow");

const statsTotalPlans = document.getElementById("tasks-stats-total-plans");
const statsTotalTemplates = document.getElementById("tasks-stats-total-templates");
const statsTotalMinutes = document.getElementById("tasks-stats-total-minutes");
const priorityBars = document.getElementById("tasks-priority-bars");
const statsTimeLineChart = document.getElementById("tasks-stats-time-line-chart");
const statsCountLineChart = document.getElementById("tasks-stats-count-line-chart");
const statsCompletionPieChart = document.getElementById("tasks-stats-completion-pie-chart");
const statsTagPieChart = document.getElementById("tasks-stats-tag-pie-chart");
const statsExportRangeInput = document.getElementById("tasks-stats-export-range");
const statsExportYearInput = document.getElementById("tasks-stats-export-year");
const statsExportMonthInput = document.getElementById("tasks-stats-export-month");
const statsExportWeekInput = document.getElementById("tasks-stats-export-week");
const statsExportPdfBtn = document.getElementById("tasks-stats-export-pdf-btn");

const drawerBackdrop = document.getElementById("tasks-drawer-backdrop");
const calendarDrawer = document.getElementById("tasks-calendar-drawer");
const calendarDrawerClose = document.getElementById("tasks-calendar-drawer-close");
const calendarDrawerTitle = document.getElementById("tasks-calendar-drawer-title");
const calendarDrawerSummary = document.getElementById("tasks-calendar-drawer-summary");
const calendarDrawerSortInput = document.getElementById("tasks-calendar-drawer-sort");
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
const templateTagSelectInput = document.getElementById("tasks-template-tag-select");
const templateColorInput = document.getElementById("tasks-template-color");
const templateIconInput = document.getElementById("tasks-template-icon");
const templateIconPicker = document.getElementById("tasks-template-icon-picker");
const templateNoteInput = document.getElementById("tasks-template-note");
const templateDeleteBtn = document.getElementById("tasks-template-delete-btn");

const planDrawer = document.getElementById("tasks-plan-drawer");
const planDrawerTitle = document.getElementById("tasks-plan-drawer-title");
const planDrawerClose = document.getElementById("tasks-plan-drawer-close");
const planForm = document.getElementById("tasks-plan-form");
const planKindInput = document.getElementById("tasks-plan-kind");
const planTemplateRow = document.getElementById("tasks-plan-template-row");
const planTemplateInput = document.getElementById("tasks-plan-template");
const planTitleInput = document.getElementById("tasks-plan-title");
const planDateInput = document.getElementById("tasks-plan-date");
const planTimeInput = document.getElementById("tasks-plan-time");
const planCycleInput = document.getElementById("tasks-plan-cycle");
const planPriorityInput = document.getElementById("tasks-plan-priority");
const planDurationRow = document.getElementById("tasks-plan-duration-row");
const planDurationInput = document.getElementById("tasks-plan-duration");
const planColorInput = document.getElementById("tasks-plan-color");
const planIconInput = document.getElementById("tasks-plan-icon");
const planTagSelectInput = document.getElementById("tasks-plan-tag-select");
const planNoteInput = document.getElementById("tasks-plan-note");
const planDeleteBtn = document.getElementById("tasks-plan-delete-btn");

const aiDrawer = document.getElementById("tasks-ai-drawer");
const aiDrawerClose = document.getElementById("tasks-ai-drawer-close");
const aiInput = document.getElementById("tasks-ai-input");
const aiGenerateBtn = document.getElementById("tasks-ai-generate-btn");
const aiLoading = document.getElementById("tasks-ai-loading");
const aiLoadingText = document.getElementById("tasks-ai-loading-text");
const aiResult = document.getElementById("tasks-ai-result");
const aiParsedTitleInput = document.getElementById("tasks-ai-parsed-title");
const aiParsedTagInput = document.getElementById("tasks-ai-parsed-tag");
const aiParsedCycleInput = document.getElementById("tasks-ai-parsed-cycle");
const aiParsedTimeInput = document.getElementById("tasks-ai-parsed-time");
const aiParsedDurationInput = document.getElementById("tasks-ai-parsed-duration");
const aiParsedPriorityInput = document.getElementById("tasks-ai-parsed-priority");
const aiMissingHint = document.getElementById("tasks-ai-missing-hint");
const aiWarningHint = document.getElementById("tasks-ai-warning-hint");
const aiTemplateMatch = document.getElementById("tasks-ai-template-match");
const aiTemplateCandidates = document.getElementById("tasks-ai-template-candidates");
const aiTemplateStrategyWrap = document.getElementById("tasks-ai-template-strategy-wrap");
const aiTemplateStrategyReuse = document.getElementById("tasks-ai-template-strategy-reuse");
const aiTemplateStrategyNew = document.getElementById("tasks-ai-template-strategy-new");
const aiMatchedTemplateName = document.getElementById("tasks-ai-matched-template-name");
const aiTemplateTitleInput = document.getElementById("tasks-ai-template-title");
const aiTemplateTagInput = document.getElementById("tasks-ai-template-tag");
const aiTemplateDurationInput = document.getElementById("tasks-ai-template-duration");
const aiTemplatePriorityInput = document.getElementById("tasks-ai-template-priority");
const aiTemplateIconInput = document.getElementById("tasks-ai-template-icon");
const aiTemplateNoteInput = document.getElementById("tasks-ai-template-note");
const aiPlanTitleInput = document.getElementById("tasks-ai-plan-title");
const aiPlanStartDateInput = document.getElementById("tasks-ai-plan-start-date");
const aiPlanTimeInput = document.getElementById("tasks-ai-plan-time");
const aiPlanCycleInput = document.getElementById("tasks-ai-plan-cycle");
const aiPlanDurationInput = document.getElementById("tasks-ai-plan-duration");
const aiPlanPriorityInput = document.getElementById("tasks-ai-plan-priority");
const aiPlanTagInput = document.getElementById("tasks-ai-plan-tag");
const aiPlanNoteInput = document.getElementById("tasks-ai-plan-note");
const aiTaskList = document.getElementById("tasks-ai-task-list");
const aiRegenerateBtn = document.getElementById("tasks-ai-regenerate-btn");
const aiContinueBtn = document.getElementById("tasks-ai-continue-btn");
const aiConfirmBtn = document.getElementById("tasks-ai-confirm-btn");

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

const TAG_FALLBACK_OPTIONS = [
  "读书",
  "精读",
  "泛读",
  "写作",
  "复盘",
  "总结",
  "思考",
  "笔记",
  "摘录",
  "背诵",
  "练字",
  "学习",
  "课程",
  "考试",
  "项目",
  "工作",
  "会议",
  "沟通",
  "计划",
  "整理",
  "收纳",
  "家务",
  "做饭",
  "采购",
  "财务",
  "记账",
  "理财",
  "运动",
  "跑步",
  "散步",
  "骑行",
  "力量训练",
  "拉伸",
  "瑜伽",
  "冥想",
  "呼吸训练",
  "休息",
  "午休",
  "睡眠",
  "早起",
  "早睡",
  "健康",
  "体检",
  "饮食",
  "喝水",
  "社交",
  "亲子",
  "家庭",
  "旅行",
  "兴趣",
  "音乐",
  "绘画",
  "摄影",
  "园艺",
  "清洁",
  "断舍离",
  "灵感",
  "创作",
  "自我成长",
  "情绪管理",
];

const DAILY_ACTION_CATEGORY_OPTIONS = ["读书", "学习", "工作", "运动", "社交", "生活", "反思", "自定义"];
const DAILY_ACTION_STATUS_OPTIONS = ["done", "partial", "todo", "skipped"];
const DAILY_ACTION_SOURCE_TYPE_OPTIONS = ["manual", "task-plan", "today-task", "other"];
const DAILY_ACTION_STATUS_LABELS = {
  done: "已完成",
  partial: "部分完成",
  todo: "未完成",
  skipped: "跳过",
};
const DAILY_ACTION_SOURCE_TYPE_LABELS = {
  manual: "手动记录",
  "task-plan": "任务计划",
  "today-task": "今日任务",
  other: "其他来源",
};

const state = {
  view: "today",
  todaySort: "time-asc",
  calendarDrawerSort: "time-asc",
  planKindFilter: "task",
  dailyRecordDate: dateKey(new Date()),
  dailyRecords: {},
  selectedDate: dateKey(new Date()),
  calendarYear: new Date().getFullYear(),
  calendarMonth: new Date().getMonth(),
  templates: [],
  plans: [],
  tagOptions: [],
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
  savePromise: null,
  isLoaded: false,
  timeLineChart: null,
  countLineChart: null,
  completionPieChart: null,
  tagPieChart: null,
  aiDraft: null,
  aiThreadId: "",
  aiTemplateDecision: null,
  aiGeneratedTasks: [],
  aiSelectedTemplateId: "",
  aiTemplateStrategy: "new",
  aiLoadingTimer: null,
  aiLoadingStepIndex: 0,
  aiSocket: null,
  aiSocketReadyPromise: null,
  aiSocketPending: null,
  dailyRecordSaveTimer: null,
};

let pdfCjkFontBase64 = "";
let pdfCjkFontLoadPromise = null;

function uid(prefix) {
  return `${prefix}-${Math.random().toString(36).slice(2, 10)}`;
}

function dateKey(date) {
  // Use local calendar day instead of UTC day to avoid same-day tasks drifting to previous date in UTC+ timezones.
  const pad = (value) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function parseDateKey(key) {
  const matched = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(key || ""));
  if (!matched) {
    return new Date(Number.NaN);
  }
  const year = Number(matched[1]);
  const month = Number(matched[2]) - 1;
  const day = Number(matched[3]);
  return new Date(year, month, day, 0, 0, 0, 0);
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
  // Parse task plan start time as local wall-clock to keep displayed time aligned
  // with the user's confirmed value, even when legacy payloads carry a trailing "Z".
  const date = parsePlanStartAtLocal(isoText);
  if (!date || Number.isNaN(date.getTime())) {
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

function toNumberOr(value, fallback) {
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) {
    return fallback;
  }
  return numeric;
}

function normalizeTemplateRecord(rawTemplate) {
  const template = rawTemplate && typeof rawTemplate === "object" ? rawTemplate : {};
  const now = new Date().toISOString();
  return {
    id: safeText(template.id, uid("tpl")),
    title: safeText(template.title, "未命名模板"),
    priority: ["high", "medium", "low"].includes(template.priority) ? template.priority : "medium",
    duration: Math.max(5, toNumberOr(template.duration, 30)),
    tag: safeText(template.tag, "未分类"),
    color: safeColor(template.color, "#5f79d6"),
    icon: safeText(template.icon, "menu_book"),
    note: safeText(template.note, ""),
    createdAt: safeText(template.createdAt, now),
    updatedAt: safeText(template.updatedAt, now),
  };
}

function normalizePlanKind(value, fallback = "task") {
  const kind = safeText(value, fallback).toLowerCase();
  return ["task", "goal"].includes(kind) ? kind : fallback;
}

function normalizeTaskProgressStatus(status, kind = "task") {
  const normalized = safeText(status, "todo");
  if (kind === "goal") {
    return normalized === "done" ? "done" : "todo";
  }
  if (["todo", "in_progress", "done"].includes(normalized)) {
    return normalized;
  }
  return "todo";
}

function normalizePlanDuration(value, kind, fallback = 30) {
  if (kind === "goal") {
    return 0;
  }
  return Math.max(5, toNumberOr(value, fallback));
}

function normalizePlanRecord(rawPlan) {
  const plan = rawPlan && typeof rawPlan === "object" ? rawPlan : {};
  const now = new Date().toISOString();
  const startAt = safeText(plan.startAt, now);
  const kind = normalizePlanKind(plan.kind, "task");
  const normalizedProgressByDate = {};
  if (plan.progressByDate && typeof plan.progressByDate === "object") {
    Object.entries(plan.progressByDate).forEach(([dayKey, status]) => {
      const day = safeText(dayKey, "");
      if (!day) {
        return;
      }
      normalizedProgressByDate[day] = normalizeTaskProgressStatus(status, kind);
    });
  }
  return {
    id: safeText(plan.id, uid("plan")),
    templateId: safeText(plan.templateId, ""),
    title: safeText(plan.title, "未命名任务"),
    startAt,
    kind,
    cycle: ["once", "daily", "weekly", "monthly"].includes(plan.cycle) ? plan.cycle : "once",
    priority: ["high", "medium", "low"].includes(plan.priority) ? plan.priority : "medium",
    duration: normalizePlanDuration(plan.duration, kind, 30),
    color: safeColor(plan.color, "#5f79d6"),
    icon: safeText(plan.icon, "menu_book"),
    note: safeText(plan.note, ""),
    tag: safeText(plan.tag, "未分类"),
    progressByDate: normalizedProgressByDate,
    createdAt: safeText(plan.createdAt, now),
    updatedAt: safeText(plan.updatedAt, now),
    isDeleted: Boolean(plan.isDeleted),
    deletedAt: plan.deletedAt ? safeText(plan.deletedAt, now) : null,
  };
}

function normalizeDailyActionCategory(value) {
  const text = safeText(value, "生活");
  return DAILY_ACTION_CATEGORY_OPTIONS.includes(text) ? text : "自定义";
}

function normalizeDailyActionStatus(value) {
  const text = safeText(value, "todo");
  return DAILY_ACTION_STATUS_OPTIONS.includes(text) ? text : "todo";
}

function normalizeDailyActionSourceType(value) {
  const text = safeText(value, "manual");
  return DAILY_ACTION_SOURCE_TYPE_OPTIONS.includes(text) ? text : "manual";
}

function createDefaultDailyAction() {
  return {
    id: uid("daily-action"),
    title: "",
    category: "生活",
    time: toTimeInputValue(new Date()),
    status: "todo",
    note: "",
    source_type: "manual",
    task_id: "",
  };
}

function createDefaultDailyRecord(dayKey) {
  return {
    date: dayKey,
    status: {
      mood: "",
      energy: "",
      focus: "",
      completion: "",
      summary: "",
    },
    actions: [],
    journal: {
      happened: "",
      thoughts: "",
    },
    emotion: {
      main: "",
      trigger: "",
      behavior: "",
      thought: "",
      ai_hint: "",
    },
    review: {
      good: "",
      improve: "",
      quote: "",
      tomorrow: "",
    },
  };
}

function normalizeDailyActionRecord(rawAction) {
  const action = rawAction && typeof rawAction === "object" ? rawAction : {};
  const title = safeText(action.title, "");
  if (!title) {
    return null;
  }
  return {
    id: safeText(action.id, uid("daily-action")),
    title,
    category: normalizeDailyActionCategory(action.category),
    time: safeText(action.time, toTimeInputValue(new Date())),
    status: normalizeDailyActionStatus(action.status),
    note: safeText(action.note, ""),
    source_type: normalizeDailyActionSourceType(action.source_type || action.sourceType),
    task_id: safeText(action.task_id || action.taskId, ""),
  };
}

function normalizeDailyRecord(rawRecord, dayKey) {
  const record = rawRecord && typeof rawRecord === "object" ? rawRecord : {};
  const rawStatus = record.status && typeof record.status === "object" ? record.status : {};
  const rawJournal = record.journal && typeof record.journal === "object" ? record.journal : {};
  const rawEmotion = record.emotion && typeof record.emotion === "object" ? record.emotion : {};
  const rawReview = record.review && typeof record.review === "object" ? record.review : {};
  const actions = Array.isArray(record.actions)
    ? record.actions.map((item) => normalizeDailyActionRecord(item)).filter((item) => item !== null)
    : [];
  return {
    date: dayKey,
    status: {
      mood: safeText(rawStatus.mood, ""),
      energy: safeText(rawStatus.energy, ""),
      focus: safeText(rawStatus.focus, ""),
      completion: safeText(rawStatus.completion, ""),
      summary: safeText(rawStatus.summary, ""),
    },
    actions,
    journal: {
      happened: safeText(rawJournal.happened, ""),
      thoughts: safeText(rawJournal.thoughts, ""),
    },
    emotion: {
      main: safeText(rawEmotion.main, ""),
      trigger: safeText(rawEmotion.trigger, ""),
      behavior: safeText(rawEmotion.behavior, ""),
      thought: safeText(rawEmotion.thought, ""),
      ai_hint: safeText(rawEmotion.ai_hint || rawEmotion.aiHint, ""),
    },
    review: {
      good: safeText(rawReview.good, ""),
      improve: safeText(rawReview.improve, ""),
      quote: safeText(rawReview.quote, ""),
      tomorrow: safeText(rawReview.tomorrow, ""),
    },
  };
}

function normalizeDailyRecordsMap(rawMap) {
  const records = rawMap && typeof rawMap === "object" ? rawMap : {};
  const normalized = {};
  Object.entries(records).forEach(([dayKey, record]) => {
    const day = safeText(dayKey, "");
    if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) {
      return;
    }
    normalized[day] = normalizeDailyRecord(record, day);
  });
  return normalized;
}

function ensureDailyRecord(dayKey) {
  const day = safeText(dayKey, dateKey(new Date()));
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) {
    return createDefaultDailyRecord(dateKey(new Date()));
  }
  if (!state.dailyRecords[day]) {
    state.dailyRecords[day] = createDefaultDailyRecord(day);
  }
  return state.dailyRecords[day];
}

function dailyActionStatusLabel(status) {
  return DAILY_ACTION_STATUS_LABELS[normalizeDailyActionStatus(status)] || DAILY_ACTION_STATUS_LABELS.todo;
}

function dailyActionSourceTypeLabel(sourceType) {
  return DAILY_ACTION_SOURCE_TYPE_LABELS[normalizeDailyActionSourceType(sourceType)] || DAILY_ACTION_SOURCE_TYPE_LABELS.manual;
}

function buildMockEmotionHint(record) {
  const mainEmotion = safeText(record?.emotion?.main, "");
  const trigger = safeText(record?.emotion?.trigger, "");
  if (!mainEmotion && !trigger) {
    return "先记录一个最明显的感受和触发点，再慢慢看见今天的情绪路径。";
  }
  if (mainEmotion && trigger) {
    return `你已经捕捉到“${mainEmotion}”和触发事件，今晚可以先照顾好自己，再决定是否马上解决问题。`;
  }
  return "你已经开始描述情绪线索，这是理解自己状态的重要一步。";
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
  if (status === "missed") return "MISSED";
  if (status === "in_progress") return "ACTIVE";
  return "TODO";
}

function statusDisplay(status) {
  if (status === "done") return "已完成";
  if (status === "missed") return "已超时未完成";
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
  if (status === "missed") return "is-missed";
  if (status === "in_progress") return "is-progress";
  return "is-todo";
}

function kindLabel(kind) {
  return kind === "goal" ? "目标" : "任务";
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

function isPlanActive(plan) {
  return !plan?.isDeleted;
}

function listVisiblePlans() {
  return state.plans.filter((plan) => isPlanActive(plan));
}

function getTaskStatus(plan, dayKey) {
  const kind = normalizePlanKind(plan?.kind, "task");
  if (!plan.progressByDate) {
    return normalizeTaskProgressStatus("todo", kind);
  }
  return normalizeTaskProgressStatus(plan.progressByDate[dayKey] || "todo", kind);
}

function setTaskStatus(planId, dayKey, status) {
  const plan = getPlanById(planId);
  if (!plan) {
    return;
  }
  if (!plan.progressByDate) {
    plan.progressByDate = {};
  }
  plan.progressByDate[dayKey] = normalizeTaskProgressStatus(status, normalizePlanKind(plan.kind, "task"));
  plan.updatedAt = new Date().toISOString();
  saveState();
  refreshBoard();
}

function markPlansDeleted(planIds) {
  const idSet = new Set((Array.isArray(planIds) ? planIds : []).map((item) => String(item)));
  if (idSet.size === 0) {
    return 0;
  }
  const now = new Date().toISOString();
  let changed = 0;
  state.plans = state.plans.map((plan) => {
    if (!idSet.has(plan.id) || plan.isDeleted) {
      return plan;
    }
    changed += 1;
    return {
      ...plan,
      isDeleted: true,
      deletedAt: now,
      updatedAt: now,
    };
  });
  return changed;
}

function parsePlanStartAtLocal(startAtText) {
  const text = safeText(startAtText, "");
  if (!text) {
    return null;
  }
  // Always parse the calendar date part as local time to avoid UTC offset shifting once tasks to a different day.
  const isoLike = /^(\d{4})-(\d{2})-(\d{2})(?:[T\s](\d{2}):(\d{2}))?/.exec(text);
  if (isoLike) {
    const year = Number(isoLike[1]);
    const month = Number(isoLike[2]) - 1;
    const day = Number(isoLike[3]);
    const hour = Number(isoLike[4] || "0");
    const minute = Number(isoLike[5] || "0");
    const date = new Date(year, month, day, hour, minute, 0, 0);
    if (!Number.isNaN(date.getTime())) {
      return date;
    }
  }
  const fallback = new Date(text);
  if (Number.isNaN(fallback.getTime())) {
    return null;
  }
  return fallback;
}

function planStartTimestamp(plan) {
  const start = parsePlanStartAtLocal(plan?.startAt);
  if (!start) {
    return Number.MAX_SAFE_INTEGER;
  }
  return start.getTime();
}

function buildOccurrenceDateTime(plan, dayKey) {
  const targetDay = parseDateKey(dayKey);
  const baseStart = parsePlanStartAtLocal(plan?.startAt);
  if (!baseStart || Number.isNaN(baseStart.getTime()) || Number.isNaN(targetDay.getTime())) {
    return null;
  }
  return new Date(
    targetDay.getFullYear(),
    targetDay.getMonth(),
    targetDay.getDate(),
    baseStart.getHours(),
    baseStart.getMinutes(),
    0,
    0,
  );
}

function isGoalOverdue(plan, dayKey, currentStatus) {
  if (normalizePlanKind(plan?.kind, "task") !== "goal" || currentStatus === "done") {
    return false;
  }
  const occurrence = buildOccurrenceDateTime(plan, dayKey);
  if (!occurrence) {
    return false;
  }
  const now = new Date();
  const todayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate(), 0, 0, 0, 0);
  const occurrenceDayStart = new Date(occurrence.getFullYear(), occurrence.getMonth(), occurrence.getDate(), 0, 0, 0, 0);
  if (occurrenceDayStart < todayStart) {
    return true;
  }
  if (occurrenceDayStart > todayStart) {
    return false;
  }
  return now.getTime() >= occurrence.getTime();
}

function getTaskDisplayStatus(plan, dayKey) {
  const status = getTaskStatus(plan, dayKey);
  if (isGoalOverdue(plan, dayKey, status)) {
    return "missed";
  }
  return status;
}

function planOccursOnDate(plan, dayKey) {
  const target = parseDateKey(dayKey);
  const start = parsePlanStartAtLocal(plan.startAt);
  if (Number.isNaN(target.getTime())) {
    return false;
  }
  if (!start) {
    return false;
  }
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
  return listVisiblePlans()
    .filter((plan) => planOccursOnDate(plan, dayKey))
    .map((plan) => {
      const template = getTemplateById(plan.templateId);
      const status = getTaskDisplayStatus(plan, dayKey);
      return {
        ...plan,
        tag: safeText(plan.tag, template?.tag || "未分类"),
        color: safeColor(plan.color, template?.color || "#7c7b80"),
        icon: safeText(plan.icon, template?.icon || "menu_book"),
        status,
      };
    })
    .sort((left, right) => planStartTimestamp(left) - planStartTimestamp(right));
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

function priorityWeight(priority) {
  if (priority === "high") return 3;
  if (priority === "low") return 1;
  return 2;
}

function sortTasksForToday(tasks) {
  const rows = [...tasks];
  if (state.todaySort === "priority-desc") {
    rows.sort((left, right) => {
      const diff = priorityWeight(right.priority) - priorityWeight(left.priority);
      if (diff !== 0) return diff;
        return planStartTimestamp(left) - planStartTimestamp(right);
      });
    return rows;
  }
  if (state.todaySort === "priority-asc") {
    rows.sort((left, right) => {
      const diff = priorityWeight(left.priority) - priorityWeight(right.priority);
      if (diff !== 0) return diff;
        return planStartTimestamp(left) - planStartTimestamp(right);
      });
    return rows;
  }
  if (state.todaySort === "time-desc") {
    rows.sort((left, right) => planStartTimestamp(right) - planStartTimestamp(left));
    return rows;
  }
  rows.sort((left, right) => planStartTimestamp(left) - planStartTimestamp(right));
  return rows;
}

function sortTasksForCalendarDrawer(tasks) {
  const rows = [...tasks];
  if (state.calendarDrawerSort === "priority-desc") {
    rows.sort((left, right) => {
      const diff = priorityWeight(right.priority) - priorityWeight(left.priority);
      if (diff !== 0) return diff;
      return planStartTimestamp(left) - planStartTimestamp(right);
    });
    return rows;
  }
  if (state.calendarDrawerSort === "priority-asc") {
    rows.sort((left, right) => {
      const diff = priorityWeight(left.priority) - priorityWeight(right.priority);
      if (diff !== 0) return diff;
      return planStartTimestamp(left) - planStartTimestamp(right);
    });
    return rows;
  }
  if (state.calendarDrawerSort === "time-desc") {
    rows.sort((left, right) => planStartTimestamp(right) - planStartTimestamp(left));
    return rows;
  }
  rows.sort((left, right) => planStartTimestamp(left) - planStartTimestamp(right));
  return rows;
}

function toPersistedState() {
  return {
    view: state.view,
    todaySort: state.todaySort,
    calendarDrawerSort: state.calendarDrawerSort,
    planKindFilter: state.planKindFilter,
    dailyRecordDate: state.dailyRecordDate,
    dailyRecords: state.dailyRecords,
    selectedDate: state.selectedDate,
    calendarYear: state.calendarYear,
    calendarMonth: state.calendarMonth,
    templates: state.templates,
    plans: state.plans,
    planSelectionMode: state.planSelectionMode,
    selectedPlanIds: Array.from(state.selectedPlanIds),
  };
}

function applyPersistedState(parsed) {
  const payload = parsed && typeof parsed === "object" ? parsed : {};
  state.templates = Array.isArray(payload.templates) ? payload.templates.map((item) => normalizeTemplateRecord(item)) : [];
  state.plans = Array.isArray(payload.plans) ? payload.plans.map((item) => normalizePlanRecord(item)) : [];
  state.selectedDate = safeText(payload.selectedDate, dateKey(new Date()));
  state.calendarYear = Number(payload.calendarYear) || parseDateKey(state.selectedDate).getFullYear();
  state.calendarMonth = Number(payload.calendarMonth);
  state.view = safeText(payload.view, "today");
  state.todaySort = safeText(payload.todaySort, "time-asc");
  state.calendarDrawerSort = safeText(payload.calendarDrawerSort, "time-asc");
  state.planKindFilter = normalizePlanKind(payload.planKindFilter, "task");
  state.dailyRecordDate = safeText(payload.dailyRecordDate, dateKey(new Date()));
  state.dailyRecords = normalizeDailyRecordsMap(payload.dailyRecords);
  state.planSelectionMode = Boolean(payload.planSelectionMode);
  if (!Number.isInteger(state.calendarMonth) || state.calendarMonth < 0 || state.calendarMonth > 11) {
    state.calendarMonth = parseDateKey(state.selectedDate).getMonth();
  }
  if (!["today", "calendar", "templates", "plans", "daily-record", "stats"].includes(state.view)) {
    state.view = "today";
  }
  if (!["time-asc", "time-desc", "priority-desc", "priority-asc"].includes(state.todaySort)) {
    state.todaySort = "time-asc";
  }
  if (!["time-asc", "time-desc", "priority-desc", "priority-asc"].includes(state.calendarDrawerSort)) {
    state.calendarDrawerSort = "time-asc";
  }
  const selected = new Set(
    (Array.isArray(payload.selectedPlanIds) ? payload.selectedPlanIds : []).map((item) => String(item)),
  );
  const visibleIds = new Set(listVisiblePlans().map((plan) => plan.id));
  state.selectedPlanIds = new Set(Array.from(selected).filter((planId) => visibleIds.has(planId)));
}

async function loadState() {
  try {
    const response = await fetch(TASKS_STATE_ENDPOINT, {credentials: "same-origin"});
    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }
    if (!response.ok) {
      throw new Error(`load state failed: ${response.status}`);
    }
    const payload = await response.json();
    applyPersistedState(payload.state);
  } catch (error) {
    console.warn("Failed to load tasks state from backend:", error);
    applyPersistedState({});
  }
}

function renderTagSelectOptions() {
  const nodes = [templateTagSelectInput, planTagSelectInput];
  nodes.forEach((node) => {
    if (!node) {
      return;
    }
    const previous = node.value;
    node.innerHTML = "";
    const placeholder = document.createElement("option");
    placeholder.value = "";
    placeholder.textContent = "请选择常用标签";
    node.appendChild(placeholder);
    state.tagOptions.forEach((tag) => {
      const option = document.createElement("option");
      option.value = tag;
      option.textContent = tag;
      node.appendChild(option);
    });
    node.value = state.tagOptions.includes(previous) ? previous : "";
  });
}

async function loadTagOptions() {
  try {
    const response = await fetch(TASK_TAG_OPTIONS_ENDPOINT, {credentials: "same-origin"});
    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }
    if (!response.ok) {
      throw new Error(`load tags failed: ${response.status}`);
    }
    const payload = await response.json();
    const tags = Array.isArray(payload.tags) ? payload.tags.map((item) => safeText(item, "")).filter(Boolean) : [];
    state.tagOptions = tags.length > 0 ? tags : [...TAG_FALLBACK_OPTIONS];
  } catch (error) {
    console.warn("Failed to load task tag options:", error);
    state.tagOptions = [...TAG_FALLBACK_OPTIONS];
  }
  renderTagSelectOptions();
}

async function persistState() {
  const response = await fetch(TASKS_STATE_ENDPOINT, {
    method: "PUT",
    credentials: "same-origin",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify({state: toPersistedState()}),
  });
  if (response.status === 401) {
    window.location.href = "/login";
    return;
  }
  if (!response.ok) {
    throw new Error(`save state failed: ${response.status}`);
  }
}

function saveState() {
  if (!state.isLoaded) {
    return;
  }
  const run = async () => {
    try {
      await persistState();
    } catch (error) {
      console.warn("Failed to persist tasks state:", error);
      flashStatus("保存失败，请稍后重试");
    }
  };
  state.savePromise = (state.savePromise || Promise.resolve()).then(run, run);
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
  refreshBoard();
  saveState();
}

function closeAllDrawers() {
  const wasAiDrawerActive = state.activeDrawer === "ai";
  state.activeDrawer = "";
  drawerBackdrop.hidden = true;
  [calendarDrawer, templateDrawer, planDrawer, detailDrawer, aiDrawer].forEach((drawer) => {
    drawer.hidden = true;
  });
  stopAiLoadingAnimation();
  if (wasAiDrawerActive) {
    closeTaskAiSocket();
  }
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
  } else if (name === "ai") {
    aiDrawer.hidden = false;
  }
  state.activeDrawer = name;
  drawerBackdrop.hidden = !showBackdrop;
}

function renderQuickStats() {
  const todaySummary = summarizeDay(dateKey(new Date()));
  quickTemplateCount.textContent = String(state.templates.length);
  quickPlanCount.textContent = String(listVisiblePlans().length);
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
  if (todaySortInput) {
    todaySortInput.value = state.todaySort;
  }

  todayList.innerHTML = "";
  if (summary.tasks.length === 0) {
    todayList.innerHTML = '<p class="empty-text">今天还没有计划，给自己安排一个专注时刻吧。</p>';
    return;
  }

  const fragment = document.createDocumentFragment();
  sortTasksForToday(summary.tasks).forEach((task) => {
    const item = document.createElement("article");
    item.className = `tasks-task-card ${statusClass(task.status)}`;
    item.dataset.taskOpen = task.id;
    item.dataset.taskDay = today;
    item.innerHTML = `
      <div class="tasks-task-leading">
        <button type="button" class="tasks-task-check" data-task-open="${task.id}" data-task-day="${today}">
          ${task.status === "done" ? '<span class="material-symbols-outlined">check</span>' : ""}
          ${task.status === "in_progress" ? '<span class="tasks-task-pulse"></span>' : ""}
          ${task.status === "missed" ? '<span class="material-symbols-outlined">schedule</span>' : ""}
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
        <p class="tasks-item-meta">${
          normalizePlanKind(task.kind, "task") === "goal" ? "无时长" : `${task.duration} 分钟`
        } · ${kindLabel(normalizePlanKind(task.kind, "task"))} · ${formatDateTime(task.startAt)}</p>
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
  const orderedTasks = sortTasksForCalendarDrawer(summary.tasks);
  calendarDrawerTitle.textContent = formatDateLabel(state.selectedDate);
  calendarDrawerSummary.textContent = `共 ${summary.tasks.length} 项 · 已完成 ${summary.done} 项 · 进行中 ${summary.inProgress} 项`;
  if (calendarDrawerSortInput) {
    calendarDrawerSortInput.value = state.calendarDrawerSort;
  }
  calendarDayList.innerHTML = "";
  if (orderedTasks.length === 0) {
    calendarDayList.innerHTML = '<p class="empty-text">这一天留给了休息与酝酿。</p>';
    return;
  }
  const fragment = document.createDocumentFragment();
  orderedTasks.forEach((task) => {
    const item = document.createElement("article");
    item.className = `tasks-mini-card ${statusClass(task.status)}`;
    item.innerHTML = `
      <button type="button" class="tasks-mini-open" data-task-open="${task.id}" data-task-day="${state.selectedDate}">
        <div class="tasks-mini-copy">
          <h5>${iconMarkup(task.icon)} <span>${safeText(task.title)}</span></h5>
          <p>${formatDateTime(task.startAt)} · ${
            normalizePlanKind(task.kind, "task") === "goal" ? "无时长" : `${task.duration} 分钟`
          } · ${kindLabel(normalizePlanKind(task.kind, "task"))} · ${priorityLabel(task.priority)}</p>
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
    const usedCount = listVisiblePlans().filter((plan) => plan.templateId === template.id).length;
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

function listPlansByKindFilter() {
  return listVisiblePlans().filter((plan) => normalizePlanKind(plan.kind, "task") === state.planKindFilter);
}

function renderPlanKindSwitch() {
  const taskCount = listVisiblePlans().filter((plan) => normalizePlanKind(plan.kind, "task") === "task").length;
  const goalCount = listVisiblePlans().filter((plan) => normalizePlanKind(plan.kind, "task") === "goal").length;
  if (planKindTaskBtn) {
    planKindTaskBtn.classList.toggle("is-active", state.planKindFilter === "task");
    planKindTaskBtn.innerHTML = `<span>任务</span><strong>${taskCount}</strong>`;
  }
  if (planKindGoalBtn) {
    planKindGoalBtn.classList.toggle("is-active", state.planKindFilter === "goal");
    planKindGoalBtn.innerHTML = `<span>目标</span><strong>${goalCount}</strong>`;
  }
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
  const visibleIdSet = new Set(listPlansByKindFilter().map((plan) => plan.id));
  state.selectedPlanIds = new Set(Array.from(state.selectedPlanIds).filter((planId) => visibleIdSet.has(planId)));
  planList.innerHTML = "";
  const filteredPlans = listPlansByKindFilter();
  if (filteredPlans.length === 0) {
    planList.innerHTML =
      state.planKindFilter === "goal"
        ? '<p class="empty-text">还没有目标计划，先写下一个想达成的目标。</p>'
        : '<p class="empty-text">还没有任务计划，先为自己安排一次深度投入。</p>';
    renderPlanSelectionControls();
    return;
  }
  const sorted = [...filteredPlans].sort((left, right) => planStartTimestamp(left) - planStartTimestamp(right));
  const fragment = document.createDocumentFragment();
  const todayKey = dateKey(new Date());
  sorted.forEach((plan) => {
    const template = getTemplateById(plan.templateId);
    const currentStatus = getTaskDisplayStatus(plan, todayKey);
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
          ${formatDateTime(plan.startAt)} · ${kindLabel(normalizePlanKind(plan.kind, "task"))} · ${cycleLabel(plan.cycle)} · ${
            normalizePlanKind(plan.kind, "task") === "goal" ? "无时长" : `${plan.duration} 分钟`
          } · ${safeText(plan.tag, template?.tag || "未分类")}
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

function queueDailyRecordSave() {
  if (state.dailyRecordSaveTimer) {
    window.clearTimeout(state.dailyRecordSaveTimer);
  }
  state.dailyRecordSaveTimer = window.setTimeout(() => {
    state.dailyRecordSaveTimer = null;
    saveState();
  }, 220);
}

function resetDailyActionForm() {
  if (!dailyActionForm) {
    return;
  }
  dailyActionIdInput.value = "";
  dailyActionTitleInput.value = "";
  dailyActionCategoryInput.value = "生活";
  dailyActionTimeInput.value = toTimeInputValue(new Date());
  dailyActionStatusInput.value = "todo";
  dailyActionSourceTypeInput.value = "manual";
  dailyActionTaskIdInput.value = "";
  dailyActionNoteInput.value = "";
}

function renderDailyActionList(record) {
  if (!dailyActionList) {
    return;
  }
  dailyActionList.innerHTML = "";
  const rows = Array.isArray(record.actions) ? record.actions : [];
  if (rows.length === 0) {
    dailyActionList.innerHTML = '<p class="empty-text">今天的行动还没写下，先记录第一件小事吧。</p>';
    return;
  }
  const sorted = [...rows].sort((left, right) => safeText(left.time, "").localeCompare(safeText(right.time, "")));
  const fragment = document.createDocumentFragment();
  sorted.forEach((action) => {
    const item = document.createElement("article");
    item.className = "tasks-daily-action-card";
    item.innerHTML = `
      <div class="tasks-daily-action-card-main">
        <div class="tasks-daily-action-card-topline">
          <span class="tasks-priority-chip">${safeText(action.category, "生活")}</span>
          <span class="tasks-status-word">${dailyActionStatusLabel(action.status)}</span>
        </div>
        <h5>${safeText(action.title, "未命名行动")}</h5>
        <p class="tasks-item-meta">${safeText(action.time, "--:--")} · ${dailyActionSourceTypeLabel(action.source_type)}${
          action.task_id ? ` · 任务ID: ${action.task_id}` : ""
        }</p>
        ${action.note ? `<p class="tasks-item-note">${safeText(action.note, "")}</p>` : ""}
      </div>
      <div class="tasks-daily-action-card-actions">
        <button type="button" class="secondary-action" data-daily-action-edit="${action.id}">编辑</button>
        <button type="button" class="danger-action" data-daily-action-delete="${action.id}">删除</button>
      </div>
    `;
    fragment.appendChild(item);
  });
  dailyActionList.appendChild(fragment);
}

function renderDailyRecordView() {
  if (!viewSections["daily-record"]) {
    return;
  }
  const targetDate = /^\d{4}-\d{2}-\d{2}$/.test(state.dailyRecordDate) ? state.dailyRecordDate : dateKey(new Date());
  state.dailyRecordDate = targetDate;
  const record = ensureDailyRecord(targetDate);
  if (dailyDateLabel) {
    dailyDateLabel.textContent = formatDateLabel(targetDate);
  }
  if (dailyDatePickerInput) {
    dailyDatePickerInput.value = targetDate;
  }
  if (dailyMoodInput) dailyMoodInput.value = safeText(record.status.mood, "");
  if (dailyEnergyInput) dailyEnergyInput.value = safeText(record.status.energy, "");
  if (dailyFocusInput) dailyFocusInput.value = safeText(record.status.focus, "");
  if (dailyCompletionInput) dailyCompletionInput.value = safeText(record.status.completion, "");
  if (dailySummaryInput) dailySummaryInput.value = safeText(record.status.summary, "");
  if (dailyEventsInput) dailyEventsInput.value = safeText(record.journal.happened, "");
  if (dailyThoughtsInput) dailyThoughtsInput.value = safeText(record.journal.thoughts, "");
  if (dailyMainEmotionInput) dailyMainEmotionInput.value = safeText(record.emotion.main, "");
  if (dailyEmotionTriggerInput) dailyEmotionTriggerInput.value = safeText(record.emotion.trigger, "");
  if (dailyEmotionBehaviorInput) dailyEmotionBehaviorInput.value = safeText(record.emotion.behavior, "");
  if (dailyEmotionThoughtInput) dailyEmotionThoughtInput.value = safeText(record.emotion.thought, "");
  if (dailyEmotionAiHintInput) dailyEmotionAiHintInput.value = safeText(record.emotion.ai_hint, "");
  if (dailyReviewGoodInput) dailyReviewGoodInput.value = safeText(record.review.good, "");
  if (dailyReviewImproveInput) dailyReviewImproveInput.value = safeText(record.review.improve, "");
  if (dailyReviewQuoteInput) dailyReviewQuoteInput.value = safeText(record.review.quote, "");
  if (dailyReviewTomorrowInput) dailyReviewTomorrowInput.value = safeText(record.review.tomorrow, "");
  if (dailyActionIdInput && dailyActionIdInput.value) {
    const editing = record.actions.find((item) => item.id === dailyActionIdInput.value);
    if (!editing) {
      resetDailyActionForm();
    }
  }
  renderDailyActionList(record);
}

function renderPriorityBars() {
  const counts = {high: 0, medium: 0, low: 0};
  listVisiblePlans().forEach((plan) => {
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

function collectRecentStats(days = RECENT_STATS_DAYS) {
  const rows = [];
  for (let index = days - 1; index >= 0; index -= 1) {
    const day = new Date();
    day.setDate(day.getDate() - index);
    const key = dateKey(day);
    const summary = summarizeDay(key);
    const total = summary.tasks.length;
    const ratio = total === 0 ? 0 : Math.round((summary.done / total) * 100);
    rows.push({
      key,
      label: `${day.getMonth() + 1}/${day.getDate()}`,
      plannedMinutes: summary.planned,
      completedMinutes: summary.completed,
      totalTasks: total,
      doneTasks: summary.done,
      completionRatio: ratio,
    });
  }
  return rows;
}

function chartPalette() {
  const style = window.getComputedStyle(document.documentElement);
  const read = (name, fallback) => {
    const value = style.getPropertyValue(name).trim();
    return value || fallback;
  };
  return {
    text: read("--ink", "#16171a"),
    muted: read("--muted", "#7b7f89"),
    line: read("--line", "#d9dbe2"),
    surface: read("--surface-container-low", "#f8f8fa"),
    primary: read("--primary-bg", "#5f79d6"),
    success: "#2f8d46",
    warning: "#f39c3d",
    danger: "#d76666",
    purple: "#8668d6",
  };
}

function ensureChartContainerReady(node) {
  if (!node) {
    return false;
  }
  const rect = node.getBoundingClientRect();
  if (rect.width <= 0 || rect.height <= 0) {
    return false;
  }
  return true;
}

function renderStatsTimeLineChart() {
  if (!statsTimeLineChart) {
    return;
  }
  if (typeof window.echarts === "undefined") {
    statsTimeLineChart.innerHTML = '<p class="empty-text">图表组件未加载，暂时无法展示时长曲线。</p>';
    return;
  }
  if (!ensureChartContainerReady(statsTimeLineChart)) {
    return;
  }
  const rows = collectRecentStats();
  const palette = chartPalette();
  if (!state.timeLineChart) {
    state.timeLineChart = window.echarts.init(statsTimeLineChart);
  }

  state.timeLineChart.setOption(
    {
      animationDuration: 420,
      backgroundColor: "transparent",
      color: [palette.primary, palette.success],
      grid: {left: 52, right: 28, top: 42, bottom: 36},
      tooltip: {
        trigger: "axis",
        backgroundColor: "rgba(18, 19, 23, 0.88)",
        borderWidth: 0,
        textStyle: {color: "#f9fafb"},
      },
      legend: {
        top: 6,
        itemWidth: 10,
        itemHeight: 10,
        textStyle: {color: palette.muted, fontSize: 11},
      },
      xAxis: {
        type: "category",
        data: rows.map((item) => item.label),
        axisTick: {show: false},
        axisLine: {lineStyle: {color: palette.line}},
        axisLabel: {color: palette.muted, fontSize: 11},
      },
      yAxis: {
        type: "value",
        name: "分钟",
        nameTextStyle: {color: palette.muted, fontSize: 11},
        axisLabel: {color: palette.muted, fontSize: 11},
        splitLine: {lineStyle: {color: palette.line, type: "dashed"}},
      },
      series: [
        {
          name: "计划总时长",
          type: "line",
          smooth: true,
          symbol: "circle",
          symbolSize: 7,
          data: rows.map((item) => item.plannedMinutes),
          areaStyle: {opacity: 0.1},
        },
        {
          name: "已完成时长",
          type: "line",
          smooth: true,
          symbol: "circle",
          symbolSize: 7,
          data: rows.map((item) => item.completedMinutes),
          areaStyle: {opacity: 0.12},
        },
      ],
    },
    true,
  );
  state.timeLineChart.resize();
}

function renderStatsCountLineChart() {
  if (!statsCountLineChart) {
    return;
  }
  if (typeof window.echarts === "undefined") {
    statsCountLineChart.innerHTML = '<p class="empty-text">图表组件未加载，暂时无法展示数量曲线。</p>';
    return;
  }
  if (!ensureChartContainerReady(statsCountLineChart)) {
    return;
  }
  const rows = collectRecentStats();
  const palette = chartPalette();
  if (!state.countLineChart) {
    state.countLineChart = window.echarts.init(statsCountLineChart);
  }

  state.countLineChart.setOption(
    {
      animationDuration: 420,
      backgroundColor: "transparent",
      color: [palette.warning, palette.purple],
      grid: {left: 52, right: 28, top: 42, bottom: 36},
      tooltip: {
        trigger: "axis",
        backgroundColor: "rgba(18, 19, 23, 0.88)",
        borderWidth: 0,
        textStyle: {color: "#f9fafb"},
      },
      legend: {
        top: 6,
        itemWidth: 10,
        itemHeight: 10,
        textStyle: {color: palette.muted, fontSize: 11},
      },
      xAxis: {
        type: "category",
        data: rows.map((item) => item.label),
        axisTick: {show: false},
        axisLine: {lineStyle: {color: palette.line}},
        axisLabel: {color: palette.muted, fontSize: 11},
      },
      yAxis: {
        type: "value",
        name: "任务数",
        minInterval: 1,
        nameTextStyle: {color: palette.muted, fontSize: 11},
        axisLabel: {color: palette.muted, fontSize: 11},
        splitLine: {lineStyle: {color: palette.line, type: "dashed"}},
      },
      series: [
        {
          name: "任务总数",
          type: "line",
          smooth: true,
          symbol: "roundRect",
          symbolSize: 6,
          data: rows.map((item) => item.totalTasks),
        },
        {
          name: "完成任务数",
          type: "line",
          smooth: true,
          symbol: "roundRect",
          symbolSize: 6,
          data: rows.map((item) => item.doneTasks),
        },
      ],
    },
    true,
  );
  state.countLineChart.resize();
}

function countByField(plans, fieldName) {
  const map = new Map();
  plans.forEach((plan) => {
    const key = safeText(plan[fieldName], "未分类");
    map.set(key, (map.get(key) || 0) + 1);
  });
  return Array.from(map.entries())
    .map(([name, value]) => ({name, value}))
    .sort((left, right) => right.value - left.value)
    .slice(0, 6);
}

function safePieData(rows, fallbackName = "无数据") {
  if (!Array.isArray(rows) || rows.length === 0) {
    return [{name: fallbackName, value: 1}];
  }
  return rows;
}

function renderStatsPieChart() {
  if (!statsCompletionPieChart || !statsTagPieChart) {
    return;
  }
  if (typeof window.echarts === "undefined") {
    statsCompletionPieChart.innerHTML = '<p class="empty-text">图表组件未加载，暂时无法展示完成情况。</p>';
    statsTagPieChart.innerHTML = '<p class="empty-text">图表组件未加载，暂时无法展示标签分布。</p>';
    return;
  }
  if (!ensureChartContainerReady(statsCompletionPieChart) || !ensureChartContainerReady(statsTagPieChart)) {
    return;
  }

  const today = dateKey(new Date());
  let doneCount = 0;
  let undoneCount = 0;
  const visiblePlans = listVisiblePlans();
  visiblePlans.forEach((plan) => {
    const status = getTaskStatus(plan, today);
    if (status === "done") {
      doneCount += 1;
      return;
    }
    undoneCount += 1;
  });

  const completionData = [
    {name: "已完成", value: doneCount},
    {name: "未完成", value: undoneCount},
  ];
  const tagData = safePieData(countByField(visiblePlans, "tag"), "暂无任务标签");
  const palette = chartPalette();

  if (!state.completionPieChart) {
    state.completionPieChart = window.echarts.init(statsCompletionPieChart);
  }
  if (!state.tagPieChart) {
    state.tagPieChart = window.echarts.init(statsTagPieChart);
  }

  state.completionPieChart.setOption(
    {
      animationDuration: 360,
      backgroundColor: "transparent",
      color: [palette.success, palette.line],
      tooltip: {trigger: "item", formatter: "{b}: {c}"},
      series: [
        {
          name: "完成情况",
          type: "pie",
          radius: ["42%", "66%"],
          center: ["50%", "52%"],
          stillShowZeroSum: true,
          minAngle: 8,
          label: {
            show: true,
            color: palette.muted,
            fontSize: 11,
            formatter: "{b}\n{c}",
          },
          labelLine: {length: 8, length2: 6},
          data: completionData,
          emphasis: {scale: true, scaleSize: 6},
          itemStyle: {borderColor: palette.surface, borderWidth: 2},
        },
      ],
    },
    true,
  );
  state.completionPieChart.resize();

  state.tagPieChart.setOption(
    {
      animationDuration: 360,
      backgroundColor: "transparent",
      color: [palette.primary, palette.success, palette.warning, palette.purple, palette.danger, "#6c93d6", "#8ebf70"],
      tooltip: {trigger: "item", formatter: "{b}: {c}"},
      series: [
        {
          name: "标签分布",
          type: "pie",
          radius: ["42%", "66%"],
          center: ["50%", "52%"],
          minAngle: 8,
          label: {
            show: true,
            color: palette.muted,
            fontSize: 11,
            formatter: "{b}\n{c}",
          },
          labelLine: {length: 8, length2: 6},
          data: tagData,
          emphasis: {scale: true, scaleSize: 6},
          itemStyle: {borderColor: palette.surface, borderWidth: 2},
        },
      ],
    },
    true,
  );
  state.tagPieChart.resize();
}

function renderStats() {
  statsTotalPlans.textContent = String(listVisiblePlans().length);
  statsTotalTemplates.textContent = String(state.templates.length);
  const totalMinutes = listVisiblePlans().reduce((sum, plan) => sum + Number(plan.duration || 0), 0);
  statsTotalMinutes.textContent = `${totalMinutes} 分钟`;
  renderPriorityBars();
  renderStatsTimeLineChart();
  renderStatsCountLineChart();
  renderStatsPieChart();
}

function startOfDay(date) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate(), 0, 0, 0, 0);
}

function endOfDay(date) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate(), 23, 59, 59, 999);
}

function dateRangeFromExportInput() {
  const now = new Date();
  const year = Math.max(2000, Math.min(2100, toNumberOr(statsExportYearInput?.value, now.getFullYear())));
  const month = Math.max(1, Math.min(12, toNumberOr(statsExportMonthInput?.value, now.getMonth() + 1)));
  const week = Math.max(1, Math.min(53, toNumberOr(statsExportWeekInput?.value, 1)));
  const rangeType = statsExportRangeInput?.value || "year";

  if (rangeType === "month") {
    const start = startOfDay(new Date(year, month - 1, 1));
    const end = endOfDay(new Date(year, month, 0));
    return {type: "month", label: `${year} 年 ${month} 月`, start, end};
  }
  if (rangeType === "week") {
    const jan4 = new Date(year, 0, 4);
    const jan4Weekday = jan4.getDay() === 0 ? 7 : jan4.getDay();
    const week1Monday = new Date(jan4);
    week1Monday.setDate(jan4.getDate() - jan4Weekday + 1);
    const start = startOfDay(new Date(week1Monday));
    start.setDate(week1Monday.getDate() + (week - 1) * 7);
    const end = endOfDay(new Date(start));
    end.setDate(start.getDate() + 6);
    return {type: "week", label: `${year} 年第 ${week} 周`, start, end};
  }
  const start = startOfDay(new Date(year, 0, 1));
  const end = endOfDay(new Date(year, 11, 31));
  return {type: "year", label: `${year} 年`, start, end};
}

function listDatesInRange(startDate, endDate) {
  const rows = [];
  const cursor = startOfDay(startDate);
  const end = startOfDay(endDate);
  while (cursor <= end) {
    rows.push(dateKey(cursor));
    cursor.setDate(cursor.getDate() + 1);
  }
  return rows;
}

function collectTasksForDateRange(startDate, endDate) {
  const dayKeys = listDatesInRange(startDate, endDate);
  const rows = [];
  dayKeys.forEach((dayKey) => {
    const tasks = getTasksByDate(dayKey);
    tasks.forEach((task) => {
      rows.push({
        dayKey,
        timeLabel: formatDateTime(task.startAt),
        title: safeText(task.title),
        tag: safeText(task.tag, "未分类"),
        priority: priorityDisplay(task.priority),
        duration: `${toNumberOr(task.duration, 0)} 分钟`,
        status: statusDisplay(task.status),
      });
    });
    if (tasks.length === 0) {
      rows.push({
        dayKey,
        timeLabel: "-",
        title: "（无任务）",
        tag: "-",
        priority: "-",
        duration: "-",
        status: "-",
      });
    }
  });
  return rows;
}

function uint8ArrayToBase64(bytes) {
  const chunkSize = 0x8000;
  let binary = "";
  for (let index = 0; index < bytes.length; index += chunkSize) {
    const chunk = bytes.subarray(index, index + chunkSize);
    binary += String.fromCharCode(...chunk);
  }
  return window.btoa(binary);
}

async function loadPdfCjkFontBase64() {
  if (pdfCjkFontBase64) {
    return pdfCjkFontBase64;
  }
  if (!pdfCjkFontLoadPromise) {
    pdfCjkFontLoadPromise = (async () => {
      const response = await fetch(PDF_CJK_FONT_URL, {cache: "force-cache"});
      if (!response.ok) {
        throw new Error(`font fetch failed: ${response.status}`);
      }
      const buffer = await response.arrayBuffer();
      pdfCjkFontBase64 = uint8ArrayToBase64(new Uint8Array(buffer));
      return pdfCjkFontBase64;
    })().catch((error) => {
      pdfCjkFontLoadPromise = null;
      throw error;
    });
  }
  return pdfCjkFontLoadPromise;
}

async function applyPdfCjkFont(doc) {
  if (!doc || typeof doc.addFileToVFS !== "function" || typeof doc.addFont !== "function") {
    return false;
  }
  const existsFileInVfs =
    typeof doc.existsFileInVFS === "function" ? doc.existsFileInVFS.bind(doc) : () => false;
  const hasFontFile = existsFileInVfs(PDF_CJK_FONT_FILE);
  if (!hasFontFile) {
    const base64 = await loadPdfCjkFontBase64();
    doc.addFileToVFS(PDF_CJK_FONT_FILE, base64);
  }
  doc.addFont(PDF_CJK_FONT_FILE, PDF_CJK_FONT_NAME, "normal");
  doc.setFont(PDF_CJK_FONT_NAME, "normal");
  return true;
}

async function exportStatsPdf() {
  const jspdfApi = window.jspdf;
  if (!jspdfApi || typeof jspdfApi.jsPDF !== "function") {
    flashStatus("PDF 导出组件未加载");
    return;
  }

  const range = dateRangeFromExportInput();
  const rows = collectTasksForDateRange(range.start, range.end);
  const doc = new jspdfApi.jsPDF("p", "mm", "a4");
  const hasAutoTable = typeof doc.autoTable === "function";
  if (!hasAutoTable) {
    flashStatus("PDF 表格组件未加载");
    return;
  }

  flashStatus("正在导出 PDF...");
  let tableFont = "helvetica";

  try {
    const applied = await applyPdfCjkFont(doc);
    if (applied) {
      tableFont = PDF_CJK_FONT_NAME;
    }
  } catch (error) {
    console.warn("apply pdf cjk font failed:", error);
    doc.setFont("helvetica", "normal");
    flashStatus("中文字体加载失败，PDF 可能出现乱码");
  }
  doc.setFont(tableFont, "normal");

  doc.setFontSize(16);
  doc.text("任务计划导出", 14, 16);
  doc.setFontSize(11);
  doc.text(`范围：${range.label}`, 14, 24);
  doc.text(`导出时间：${new Date().toLocaleString("zh-CN")}`, 14, 30);

  const body = rows.map((row) => [
    formatDateLabel(row.dayKey),
    row.timeLabel,
    row.title,
    row.tag,
    row.priority,
    row.duration,
    row.status,
    "□",
  ]);

  doc.autoTable({
    startY: 36,
    head: [["日期", "时间", "任务", "标签", "优先级", "时长", "状态", "打印勾选"]],
    body,
    styles: {font: tableFont, fontStyle: "normal", fontSize: 9, cellPadding: 2.5},
    headStyles: {
      font: tableFont,
      fontStyle: "normal",
      fillColor: [94, 106, 140],
      textColor: [255, 255, 255],
    },
    alternateRowStyles: {fillColor: [246, 248, 252]},
    columnStyles: {
      0: {cellWidth: 30},
      1: {cellWidth: 22},
      2: {cellWidth: 44},
      3: {cellWidth: 20},
      4: {cellWidth: 18},
      5: {cellWidth: 18},
      6: {cellWidth: 18},
      7: {cellWidth: 16, halign: "center"},
    },
  });

  const dateStamp = dateKey(new Date()).replaceAll("-", "");
  const fileName = `任务计划-${range.type}-${dateStamp}.pdf`;
  doc.save(fileName);
  flashStatus("PDF 已导出");
}

function syncExportInputVisibility() {
  if (!statsExportRangeInput || !statsExportMonthInput || !statsExportWeekInput) {
    return;
  }
  const mode = statsExportRangeInput.value || "year";
  const monthRow = statsExportMonthInput.closest("label");
  const weekRow = statsExportWeekInput.closest("label");
  if (monthRow) {
    monthRow.hidden = mode !== "month";
  }
  if (weekRow) {
    weekRow.hidden = mode !== "week";
  }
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

function renderAiTemplateIconOptions(selectedIcon = "menu_book") {
  if (!aiTemplateIconInput) {
    return;
  }
  const seen = new Set();
  aiTemplateIconInput.innerHTML = "";
  ICON_LIBRARY.forEach((group) => {
    group.icons.forEach((iconName) => {
      if (seen.has(iconName)) {
        return;
      }
      seen.add(iconName);
      const option = document.createElement("option");
      option.value = iconName;
      option.textContent = `${group.group} · ${iconName}`;
      aiTemplateIconInput.appendChild(option);
    });
  });
  if (aiTemplateIconInput.options.length === 0) {
    const fallbackOption = document.createElement("option");
    fallbackOption.value = "menu_book";
    fallbackOption.textContent = "阅读 · menu_book";
    aiTemplateIconInput.appendChild(fallbackOption);
  }
  aiTemplateIconInput.value = seen.has(selectedIcon) ? selectedIcon : "menu_book";
}

function stopAiLoadingAnimation() {
  if (state.aiLoadingTimer) {
    window.clearInterval(state.aiLoadingTimer);
    state.aiLoadingTimer = null;
  }
}

function startAiLoadingAnimation() {
  stopAiLoadingAnimation();
  state.aiLoadingStepIndex = 0;
  if (aiLoadingText) {
    aiLoadingText.textContent = TASK_AI_LOADING_STEPS[0];
  }
  if (aiLoading) {
    aiLoading.hidden = false;
  }
  state.aiLoadingTimer = window.setInterval(() => {
    state.aiLoadingStepIndex = (state.aiLoadingStepIndex + 1) % TASK_AI_LOADING_STEPS.length;
    if (aiLoadingText) {
      aiLoadingText.textContent = TASK_AI_LOADING_STEPS[state.aiLoadingStepIndex];
    }
  }, 760);
}

function normalizeAiPriority(value, fallback = "medium") {
  return ["high", "medium", "low"].includes(value) ? value : fallback;
}

function normalizeAiCycle(value, fallback = "once") {
  return ["once", "daily", "weekly", "monthly"].includes(value) ? value : fallback;
}

function normalizeAiDuration(value, fallback = 30) {
  const parsed = Number(value);
  if (!Number.isFinite(parsed) || parsed <= 0) {
    return fallback;
  }
  return Math.max(5, Math.round(parsed));
}

function aiMissingFieldLabels(missingFields) {
  const labels = {
    title: "任务标题",
    time: "时间",
    duration: "时长",
  };
  return missingFields.map((field) => labels[field] || field);
}

function collectAiMissingFields() {
  const parsedKind = normalizePlanKind(state.aiDraft?.parsed?.kind, "task");
  const fields = [];
  if (!safeText(aiParsedTitleInput?.value, "")) {
    fields.push("title");
  }
  if (!safeText(aiParsedTimeInput?.value, "")) {
    fields.push("time");
  }
  if (parsedKind !== "goal" && normalizeAiDuration(aiParsedDurationInput?.value, 0) <= 0) {
    fields.push("duration");
  }
  return fields;
}

function renderAiMissingHint(missingFields, warnings) {
  if (aiMissingHint) {
    if (missingFields.length === 0) {
      aiMissingHint.textContent = "字段已补全，可确认创建。";
    } else {
      aiMissingHint.textContent = `待确认：${aiMissingFieldLabels(missingFields).join("、")}`;
    }
  }
  if (aiWarningHint) {
    if (warnings.length > 0) {
      aiWarningHint.hidden = false;
      aiWarningHint.textContent = warnings.join("；");
    } else {
      aiWarningHint.hidden = true;
      aiWarningHint.textContent = "";
    }
  }
}

function currentAiTemplateStrategy() {
  const hasCandidates = Array.isArray(state.aiTemplateDecision?.candidates) && state.aiTemplateDecision.candidates.length > 0;
  if (!hasCandidates) {
    return "new";
  }
  if (aiTemplateStrategyReuse?.checked) {
    return "reuse";
  }
  if (aiTemplateStrategyNew?.checked) {
    return "new";
  }
  return state.aiTemplateStrategy || "reuse";
}

function updateAiTemplateStrategyUi() {
  const hasCandidates = Array.isArray(state.aiTemplateDecision?.candidates) && state.aiTemplateDecision.candidates.length > 0;
  if (aiTemplateStrategyWrap) {
    aiTemplateStrategyWrap.hidden = !hasCandidates;
  }
  if (aiTemplateStrategyReuse) {
    aiTemplateStrategyReuse.checked = hasCandidates && currentAiTemplateStrategy() === "reuse";
  }
  if (aiTemplateStrategyNew) {
    aiTemplateStrategyNew.checked = !hasCandidates || currentAiTemplateStrategy() === "new";
  }
  if (aiMatchedTemplateName && !hasCandidates) {
    aiMatchedTemplateName.textContent = "-";
  }

  const disabled = hasCandidates && currentAiTemplateStrategy() === "reuse";
  [
    aiTemplateTitleInput,
    aiTemplateTagInput,
    aiTemplateDurationInput,
    aiTemplatePriorityInput,
    aiTemplateIconInput,
    aiTemplateNoteInput,
  ].forEach((node) => {
    if (!node) {
      return;
    }
    node.disabled = disabled;
  });
}

function createAiThreadId() {
  return `task-ai-${Date.now()}`;
}

function buildWebSocketUrl(path) {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}${path}`;
}

function setAiStageMessage(text) {
  if (aiLoadingText) {
    aiLoadingText.textContent = text;
  }
}

function resetAiTaskList() {
  state.aiGeneratedTasks = [];
  if (aiTaskList) {
    aiTaskList.innerHTML = '<p class="empty-text">尚未生成任务列表。</p>';
  }
}

function renderAiTemplateCandidateList(candidates) {
  if (!aiTemplateCandidates) {
    return;
  }
  aiTemplateCandidates.innerHTML = "";
  if (!Array.isArray(candidates) || candidates.length === 0) {
    aiTemplateCandidates.innerHTML = '<p class="empty-text">当前没有可复用模板候选。</p>';
    state.aiSelectedTemplateId = "";
    return;
  }
  const fragment = document.createDocumentFragment();
  const refreshSelectedState = () => {
    const cards = Array.from(aiTemplateCandidates.querySelectorAll(".tasks-ai-candidate-card"));
    cards.forEach((row) => {
      const input = row.querySelector("input[type='radio']");
      row.classList.toggle("is-selected", input instanceof HTMLInputElement && input.checked);
    });
  };
  candidates.forEach((item, index) => {
    const card = document.createElement("label");
    card.className = "tasks-ai-candidate-card";
    const input = document.createElement("input");
    input.type = "radio";
    input.name = "tasks-ai-template-candidate";
    input.value = safeText(item.template_id, "");
    input.checked = state.aiSelectedTemplateId ? state.aiSelectedTemplateId === input.value : index === 0;
    card.classList.toggle("is-selected", input.checked);
    input.addEventListener("change", () => {
      state.aiSelectedTemplateId = input.value;
      refreshSelectedState();
      if (aiMatchedTemplateName) {
        aiMatchedTemplateName.textContent = safeText(item.template_title, "未命名模板");
      }
      if (aiConfirmBtn) {
        aiConfirmBtn.disabled = !canConfirmAiCreation();
      }
    });
    const info = document.createElement("div");
    info.className = "tasks-ai-candidate-info";
    info.innerHTML = `
      <strong>${safeText(item.template_title, "未命名模板")}</strong>
      <p>匹配度：${Math.round(Number(item.match_score || 0) * 100)}%</p>
      <p>${safeText(item.reason, "模型未返回详细原因")}</p>
    `;
    card.append(input, info);
    fragment.appendChild(card);
  });
  aiTemplateCandidates.appendChild(fragment);
  const firstSelected = aiTemplateCandidates.querySelector("input[name='tasks-ai-template-candidate']:checked");
  state.aiSelectedTemplateId = firstSelected instanceof HTMLInputElement ? firstSelected.value : safeText(candidates[0].template_id, "");
  refreshSelectedState();
}

function renderAiTaskList(tasks) {
  if (!aiTaskList) {
    return;
  }
  aiTaskList.innerHTML = "";
  if (!Array.isArray(tasks) || tasks.length === 0) {
    aiTaskList.innerHTML = '<p class="empty-text">尚未生成任务列表。</p>';
    return;
  }
  const fragment = document.createDocumentFragment();
  tasks.forEach((task, index) => {
    const taskKind = normalizePlanKind(task.kind, "task");
    const durationValue = taskKind === "goal" ? 0 : normalizeAiDuration(task.duration, 30);
    const row = document.createElement("article");
    row.className = "tasks-ai-task-card";
    row.dataset.aiTaskIndex = String(index);
    row.innerHTML = `
      <label class="tasks-ai-task-select">
        <input type="checkbox" data-ai-task-field="selected" ${task.selected ? "checked" : ""} />
        <span>纳入创建</span>
      </label>
      <div class="tasks-form-grid">
        <label><span>任务标题</span><input type="text" data-ai-task-field="title" value="${safeText(task.title, "")}" maxlength="80" /></label>
        <label><span>开始日期</span><input type="date" data-ai-task-field="startDate" value="${safeText(task.startDate, "")}" /></label>
        <label><span>执行时间</span><input type="time" data-ai-task-field="time" value="${safeText(task.time, "")}" /></label>
        <label>
          <span>周期</span>
          <select data-ai-task-field="cycle">
            <option value="once" ${task.cycle === "once" ? "selected" : ""}>仅一次</option>
            <option value="daily" ${task.cycle === "daily" ? "selected" : ""}>每天</option>
            <option value="weekly" ${task.cycle === "weekly" ? "selected" : ""}>每周</option>
            <option value="monthly" ${task.cycle === "monthly" ? "selected" : ""}>每月</option>
          </select>
        </label>
        <label><span>时长（分钟）</span><input type="number" min="0" step="5" data-ai-task-field="duration" value="${durationValue}" ${taskKind === "goal" ? "disabled" : ""} /></label>
        <label>
          <span>优先级</span>
          <select data-ai-task-field="priority">
            <option value="high" ${task.priority === "high" ? "selected" : ""}>高</option>
            <option value="medium" ${task.priority === "medium" ? "selected" : ""}>中</option>
            <option value="low" ${task.priority === "low" ? "selected" : ""}>低</option>
          </select>
        </label>
      </div>
    `;
    fragment.appendChild(row);
  });
  aiTaskList.appendChild(fragment);
}

function collectAiTaskListFromUi() {
  if (!aiTaskList) {
    return [];
  }
  const cards = Array.from(aiTaskList.querySelectorAll("[data-ai-task-index]"));
  return cards.map((card) => {
    const read = (name) => {
      const node = card.querySelector(`[data-ai-task-field='${name}']`);
      if (node instanceof HTMLInputElement && node.type === "checkbox") {
        return node.checked;
      }
      return node instanceof HTMLInputElement || node instanceof HTMLSelectElement ? node.value : "";
    };
    const index = Number(card.getAttribute("data-ai-task-index") || "0");
    const base = state.aiGeneratedTasks[index] || {};
    const kind = normalizePlanKind(base.kind, "task");
    return {
      ...base,
      selected: Boolean(read("selected")),
      title: safeText(read("title"), ""),
      startDate: safeText(read("startDate"), ""),
      time: safeText(read("time"), ""),
      kind,
      cycle: normalizeAiCycle(read("cycle"), "once"),
      duration: kind === "goal" ? 0 : normalizeAiDuration(read("duration"), 30),
      priority: normalizeAiPriority(read("priority"), "medium"),
    };
  });
}

function canContinueAiCreation() {
  return Boolean(state.aiDraft) && collectAiMissingFields().length === 0;
}

function canConfirmAiCreation() {
  if (!Array.isArray(state.aiGeneratedTasks) || state.aiGeneratedTasks.length === 0) {
    return false;
  }
  const rows = collectAiTaskListFromUi();
  const selected = rows.filter((item) => item.selected);
  if (selected.length === 0) {
    return false;
  }
  if (
    selected.some(
      (item) =>
        !item.title ||
        !item.startDate ||
        !item.time ||
        (normalizePlanKind(item.kind, "task") !== "goal" && normalizeAiDuration(item.duration, 0) <= 0),
    )
  ) {
    return false;
  }
  const strategy = currentAiTemplateStrategy();
  if (strategy === "reuse") {
    return Boolean(state.aiSelectedTemplateId);
  }
  const parsedKind = normalizePlanKind(state.aiDraft?.parsed?.kind, "task");
  if (parsedKind === "goal") {
    return Boolean(safeText(aiTemplateTitleInput.value, ""));
  }
  return Boolean(safeText(aiTemplateTitleInput.value, "") && normalizeAiDuration(aiTemplateDurationInput.value, 0) > 0);
}

function clearAiSocketPending() {
  if (!state.aiSocketPending) {
    return null;
  }
  const pending = state.aiSocketPending;
  state.aiSocketPending = null;
  window.clearTimeout(pending.timer);
  return pending;
}

function resolveTaskAiTimeoutMs(action) {
  const key = safeText(action, "").toLowerCase();
  if (Object.prototype.hasOwnProperty.call(TASK_AI_ACTION_TIMEOUT_MS, key)) {
    return TASK_AI_ACTION_TIMEOUT_MS[key];
  }
  return TASK_AI_DEFAULT_TIMEOUT_MS;
}

function refreshAiSocketPendingTimer() {
  if (!state.aiSocketPending) {
    return;
  }
  const timeoutMs = resolveTaskAiTimeoutMs(state.aiSocketPending.action);
  window.clearTimeout(state.aiSocketPending.timer);
  state.aiSocketPending.timer = window.setTimeout(() => {
    const actionLabel = safeText(state.aiSocketPending?.action, "request");
    rejectAiSocketPending(`任务 AI ${actionLabel} 请求超时，请重试`);
    closeTaskAiSocket();
  }, timeoutMs);
}

function rejectAiSocketPending(message) {
  const pending = clearAiSocketPending();
  if (!pending) {
    return;
  }
  pending.reject(new Error(message));
}

function resolveAiSocketPending(data) {
  const pending = clearAiSocketPending();
  if (!pending) {
    return;
  }
  pending.resolve({data, stages: pending.stages});
}

function closeTaskAiSocket() {
  rejectAiSocketPending("任务 AI 连接已关闭，请重新生成");
  const socket = state.aiSocket;
  state.aiSocket = null;
  state.aiSocketReadyPromise = null;
  if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) {
    try {
      socket.close(1000, "client-close");
    } catch (_) {
      // ignore
    }
  }
}

function handleTaskAiSocketMessage(event) {
  if (!state.aiSocketPending) {
    return;
  }
  let data;
  try {
    data = JSON.parse(event.data);
  } catch (_) {
    rejectAiSocketPending("WebSocket 响应不是合法 JSON");
    closeTaskAiSocket();
    return;
  }
  if (data.type === "accepted") {
    return;
  }
  if (data.type === "status") {
    state.aiSocketPending.stages.push(data);
    setAiStageMessage(safeText(data.message, "处理中..."));
    refreshAiSocketPendingTimer();
    return;
  }
  if (data.type === "error") {
    rejectAiSocketPending(safeText(data.detail, "请求失败"));
    return;
  }
  if (["generated", "created", "confirmed"].includes(safeText(data.type, ""))) {
    resolveAiSocketPending(data);
    return;
  }
  rejectAiSocketPending(`未知任务 AI 事件：${safeText(data.type, "unknown")}`);
}

function handleTaskAiSocketClose() {
  state.aiSocket = null;
  state.aiSocketReadyPromise = null;
  if (state.aiSocketPending) {
    rejectAiSocketPending("任务 AI WebSocket 已断开，请重试");
  }
}

function ensureTaskAiSocket() {
  if (state.aiSocket && state.aiSocket.readyState === WebSocket.OPEN) {
    return Promise.resolve(state.aiSocket);
  }
  if (state.aiSocket && state.aiSocket.readyState === WebSocket.CONNECTING && state.aiSocketReadyPromise) {
    return state.aiSocketReadyPromise;
  }
  closeTaskAiSocket();

  const socket = new WebSocket(buildWebSocketUrl(TASK_AI_WEBSOCKET_ENDPOINT));
  state.aiSocket = socket;
  state.aiSocketReadyPromise = new Promise((resolve, reject) => {
    const handleOpen = () => {
      cleanup();
      resolve(socket);
    };
    const handleError = () => {
      cleanup();
      reject(new Error("任务 AI WebSocket 连接失败"));
    };
    const handleClose = () => {
      cleanup();
      reject(new Error("任务 AI WebSocket 已断开"));
    };
    const cleanup = () => {
      socket.removeEventListener("open", handleOpen);
      socket.removeEventListener("error", handleError);
      socket.removeEventListener("close", handleClose);
    };
    socket.addEventListener("open", handleOpen);
    socket.addEventListener("error", handleError);
    socket.addEventListener("close", handleClose);
  });
  state.aiSocketReadyPromise.catch(() => {
    if (state.aiSocket === socket) {
      state.aiSocket = null;
      state.aiSocketReadyPromise = null;
    }
  });
  socket.addEventListener("message", handleTaskAiSocketMessage);
  socket.addEventListener("close", handleTaskAiSocketClose);
  return state.aiSocketReadyPromise;
}

async function sendTaskAiWebSocket(payload) {
  // Keep one socket per AI drawer session, and multiplex generate/create/confirm on it
  // to avoid repeated connect/disconnect failures under proxied Windows deployment.
  if (state.aiSocketPending) {
    throw new Error("上一条任务 AI 请求还在处理中，请稍候");
  }
  const socket = await ensureTaskAiSocket();
  const action = safeText(payload?.action, "request").toLowerCase();
  return new Promise((resolve, reject) => {
    const pending = {
      resolve,
      reject,
      stages: [],
      action,
      timer: 0,
    };
    state.aiSocketPending = pending;
    refreshAiSocketPendingTimer();
    try {
      socket.send(JSON.stringify(payload));
    } catch (_) {
      rejectAiSocketPending("任务 AI WebSocket 发送失败");
      closeTaskAiSocket();
    }
  });
}

function resetAiDraftUi() {
  stopAiLoadingAnimation();
  state.aiThreadId = createAiThreadId();
  state.aiDraft = null;
  state.aiTemplateDecision = null;
  state.aiTemplateStrategy = "new";
  state.aiSelectedTemplateId = "";
  if (aiLoading) {
    aiLoading.hidden = true;
  }
  if (aiResult) {
    aiResult.hidden = true;
  }
  if (aiTemplateMatch) {
    aiTemplateMatch.textContent = "未找到合适模板，将新建模板。";
  }
  if (aiMatchedTemplateName) {
    aiMatchedTemplateName.textContent = "-";
  }
  if (aiTemplateCandidates) {
    aiTemplateCandidates.innerHTML = "";
  }
  renderAiMissingHint([], []);
  updateAiTemplateStrategyUi();
  resetAiTaskList();
  if (aiContinueBtn) {
    aiContinueBtn.disabled = true;
  }
  if (aiConfirmBtn) {
    aiConfirmBtn.disabled = true;
  }
}

function openAiDrawer(forceReset = false) {
  renderAiTemplateIconOptions(aiTemplateIconInput?.value || "menu_book");
  if (forceReset || !state.aiDraft) {
    resetAiDraftUi();
  } else {
    updateAiTemplateStrategyUi();
  }
  openDrawer("ai");
  void ensureTaskAiSocket().catch((error) => {
    console.warn("task ai websocket warmup failed:", error);
  });
}

function fillAiDraftForm(payload) {
  const parsed = payload?.parsed && typeof payload.parsed === "object" ? payload.parsed : {};
  const parsedKind = normalizePlanKind(parsed.kind, "task");
  const templateDecision =
    payload?.template_decision && typeof payload.template_decision === "object"
      ? payload.template_decision
      : {need_new_template: true, decision_reason: "未返回模型判断", candidates: []};
  const templateDraft = payload?.template_draft && typeof payload.template_draft === "object" ? payload.template_draft : {};

  state.aiDraft = {
    parsed,
    templateDraft,
  };
  state.aiTemplateDecision = templateDecision;
  state.aiTemplateStrategy = templateDecision.need_new_template ? "new" : "reuse";
  state.aiSelectedTemplateId = "";

  aiParsedTitleInput.value = safeText(parsed.title, "");
  aiParsedTagInput.value = safeText(parsed.tag, "");
  aiParsedCycleInput.value = normalizeAiCycle(parsed.cycle, "once");
  aiParsedTimeInput.value = safeText(parsed.time, "");
  aiParsedDurationInput.value = parsedKind === "goal" ? "0" : parsed.duration ? String(parsed.duration) : "";
  aiParsedPriorityInput.value = normalizeAiPriority(parsed.priority, "medium");

  if (aiTemplateMatch) {
    aiTemplateMatch.textContent = safeText(templateDecision.decision_reason, "模型未给出判断原因");
  }
  renderAiTemplateCandidateList(Array.isArray(templateDecision.candidates) ? templateDecision.candidates : []);
  if (aiMatchedTemplateName) {
    const candidate = Array.isArray(templateDecision.candidates) ? templateDecision.candidates[0] : null;
    aiMatchedTemplateName.textContent = safeText(candidate?.template_title, "未命名模板");
  }

  aiTemplateTitleInput.value = safeText(templateDraft.title, safeText(parsed.title, ""));
  aiTemplateTagInput.value = safeText(templateDraft.tag, safeText(parsed.tag, ""));
  aiTemplateDurationInput.value = String(
    parsedKind === "goal" ? 0 : normalizeAiDuration(templateDraft.duration, normalizeAiDuration(parsed.duration, 30)),
  );
  aiTemplatePriorityInput.value = normalizeAiPriority(templateDraft.priority, normalizeAiPriority(parsed.priority, "medium"));
  renderAiTemplateIconOptions(safeText(templateDraft.icon, "menu_book"));
  aiTemplateNoteInput.value = safeText(templateDraft.note, "");

  aiPlanTitleInput.value = safeText(parsed.title, "");
  aiPlanStartDateInput.value = safeText(parsed.startDate, dateKey(new Date()));
  aiPlanTimeInput.value = safeText(parsed.time, "");
  aiPlanCycleInput.value = normalizeAiCycle(parsed.cycle, "once");
  aiPlanDurationInput.value = String(parsedKind === "goal" ? 0 : normalizeAiDuration(parsed.duration, 30));
  aiPlanPriorityInput.value = normalizeAiPriority(parsed.priority, "medium");
  aiPlanTagInput.value = safeText(parsed.tag, "未分类");
  aiPlanNoteInput.value = safeText(parsed.note, "");

  updateAiTemplateStrategyUi();
  renderAiMissingHint(collectAiMissingFields(), Array.isArray(parsed.warnings) ? parsed.warnings : []);
  if (aiResult) {
    aiResult.hidden = false;
  }
  resetAiTaskList();
  if (aiContinueBtn) {
    aiContinueBtn.disabled = !canContinueAiCreation();
  }
  if (aiConfirmBtn) {
    aiConfirmBtn.disabled = true;
  }
}

async function handleAiGenerate() {
  const text = safeText(aiInput?.value, "");
  if (!text) {
    flashStatus("请先输入任务描述");
    return;
  }
  if (!state.aiThreadId) {
    state.aiThreadId = createAiThreadId();
  }
  if (aiResult) {
    aiResult.hidden = true;
  }
  startAiLoadingAnimation();
  if (aiGenerateBtn) {
    aiGenerateBtn.disabled = true;
  }
  if (aiContinueBtn) {
    aiContinueBtn.disabled = true;
  }
  if (aiConfirmBtn) {
    aiConfirmBtn.disabled = true;
  }
  try {
    const result = await sendTaskAiWebSocket({
      action: "generate",
      thread_id: state.aiThreadId,
      text,
    });
    fillAiDraftForm(result.data);
    flashStatus("已生成解析结果，请继续创建任务列表");
  } catch (error) {
    console.error("task ai generate failed:", error);
    flashStatus(error instanceof Error ? error.message : "AI 解析失败，请稍后重试");
  } finally {
    stopAiLoadingAnimation();
    if (aiLoading) {
      aiLoading.hidden = true;
    }
    if (aiGenerateBtn) {
      aiGenerateBtn.disabled = false;
    }
  }
}

function collectAiCreatePayload() {
  const parsedKind = normalizePlanKind(state.aiDraft?.parsed?.kind, "task");
  return {
    action: "create",
    thread_id: state.aiThreadId || createAiThreadId(),
    parsed: {
      title: safeText(aiParsedTitleInput.value, ""),
      tag: safeText(aiParsedTagInput.value, "未分类"),
      kind: parsedKind,
      cycle: normalizeAiCycle(aiParsedCycleInput.value, "once"),
      time: safeText(aiParsedTimeInput.value, ""),
      duration: parsedKind === "goal" ? 0 : normalizeAiDuration(aiParsedDurationInput.value, 30),
      priority: normalizeAiPriority(aiParsedPriorityInput.value, "medium"),
      startDate: safeText(aiPlanStartDateInput.value, dateKey(new Date())),
      note: safeText(aiPlanNoteInput.value, ""),
    },
    template_strategy: currentAiTemplateStrategy(),
    selected_template_id: state.aiSelectedTemplateId,
    template_draft: {
      title: safeText(aiTemplateTitleInput.value, ""),
      tag: safeText(aiTemplateTagInput.value, "未分类"),
      duration: parsedKind === "goal" ? 0 : normalizeAiDuration(aiTemplateDurationInput.value, 30),
      priority: normalizeAiPriority(aiTemplatePriorityInput.value, "medium"),
      icon: safeText(aiTemplateIconInput.value, "menu_book"),
      note: safeText(aiTemplateNoteInput.value, ""),
      color: safeColor(state.aiDraft?.templateDraft?.color, "#5f79d6"),
    },
  };
}

async function handleAiContinueCreate() {
  if (!canContinueAiCreation()) {
    flashStatus("请先补全解析字段后再继续创建");
    return;
  }
  startAiLoadingAnimation();
  setAiStageMessage("正在生成待确认任务列表...");
  if (aiContinueBtn) {
    aiContinueBtn.disabled = true;
  }
  if (aiConfirmBtn) {
    aiConfirmBtn.disabled = true;
  }
  try {
    const payload = collectAiCreatePayload();
    state.aiThreadId = payload.thread_id;
    const result = await sendTaskAiWebSocket(payload);
    const taskList = Array.isArray(result.data?.task_list) ? result.data.task_list : [];
    state.aiGeneratedTasks = taskList;
    renderAiTaskList(taskList);
    flashStatus("任务列表已生成，请确认后创建");
    if (aiConfirmBtn) {
      aiConfirmBtn.disabled = !canConfirmAiCreation();
    }
  } catch (error) {
    console.error("task ai create failed:", error);
    flashStatus(error instanceof Error ? error.message : "生成任务列表失败，请稍后重试");
  } finally {
    stopAiLoadingAnimation();
    if (aiLoading) {
      aiLoading.hidden = true;
    }
    if (aiContinueBtn) {
      aiContinueBtn.disabled = !canContinueAiCreation();
    }
  }
}

async function handleAiConfirmCreate() {
  const taskList = collectAiTaskListFromUi();
  state.aiGeneratedTasks = taskList;
  if (!canConfirmAiCreation()) {
    flashStatus("请先确认并补全任务列表，再执行创建");
    return;
  }
  startAiLoadingAnimation();
  setAiStageMessage("正在确认并写入任务列表...");
  if (aiConfirmBtn) {
    aiConfirmBtn.disabled = true;
  }
  try {
    const result = await sendTaskAiWebSocket({
      action: "confirm",
      thread_id: state.aiThreadId || createAiThreadId(),
      template_strategy: currentAiTemplateStrategy(),
      selected_template_id: state.aiSelectedTemplateId,
      template_draft: {
        title: safeText(aiTemplateTitleInput.value, ""),
        tag: safeText(aiTemplateTagInput.value, "未分类"),
        duration:
          normalizePlanKind(state.aiDraft?.parsed?.kind, "task") === "goal"
            ? 0
            : normalizeAiDuration(aiTemplateDurationInput.value, 30),
        priority: normalizeAiPriority(aiTemplatePriorityInput.value, "medium"),
        icon: safeText(aiTemplateIconInput.value, "menu_book"),
        note: safeText(aiTemplateNoteInput.value, ""),
        color: safeColor(state.aiDraft?.templateDraft?.color, "#5f79d6"),
      },
      task_list: taskList,
    });
    if (result.data?.state && typeof result.data.state === "object") {
      applyPersistedState(result.data.state);
    } else {
      await loadState();
    }
    resetAiDraftUi();
    refreshBoard();
    closeAllDrawers();
    switchView("plans");
    const templateTitle = safeText(result.data?.template?.title, "模板");
    if (result.data?.created_template) {
      flashStatus(`已创建模板“${templateTitle}”，并写入任务列表`);
    } else {
      flashStatus(`已复用模板“${templateTitle}”，并写入任务列表`);
    }
  } catch (error) {
    console.error("task ai confirm failed:", error);
    flashStatus(error instanceof Error ? error.message : "确认任务列表失败，请稍后重试");
  } finally {
    stopAiLoadingAnimation();
    if (aiLoading) {
      aiLoading.hidden = true;
    }
    if (aiConfirmBtn) {
      aiConfirmBtn.disabled = !canConfirmAiCreation();
    }
  }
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
  renderPlanKindSwitch();
  renderPlanList();
  renderDailyRecordView();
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
    if (templateTagSelectInput) {
      templateTagSelectInput.value = state.tagOptions.includes(current.tag) ? current.tag : "";
    }
    templateColorInput.value = safeColor(current.color, "#5f79d6");
    templateIconInput.value = safeText(current.icon, "menu_book");
    templateNoteInput.value = safeText(current.note, "");
    templateDeleteBtn.hidden = false;
  } else {
    templateDrawerTitle.textContent = "新建模板";
    templateForm.reset();
    templatePriorityInput.value = "medium";
    templateDurationInput.value = "30";
    templateTagInput.value = "";
    if (templateTagSelectInput) {
      templateTagSelectInput.value = "";
    }
    templateColorInput.value = "#5f79d6";
    templateIconInput.value = "menu_book";
    templateDeleteBtn.hidden = true;
  }
  renderTemplateIconPicker(templateIconInput.value || "menu_book");
  openDrawer("template");
}

function applyTemplateToPlanForm() {
  if (normalizePlanKind(planKindInput?.value, "task") !== "task") {
    return;
  }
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
  if (planTagSelectInput && state.tagOptions.includes(template.tag)) {
    planTagSelectInput.value = template.tag;
  }
}

function syncPlanDrawerByKind(kindValue) {
  const kind = normalizePlanKind(kindValue, "task");
  const isGoal = kind === "goal";
  if (planKindInput) {
    planKindInput.value = kind;
  }
  if (planTemplateRow) {
    planTemplateRow.hidden = isGoal;
  }
  if (planDurationRow) {
    planDurationRow.hidden = isGoal;
  }
  if (planTemplateInput) {
    planTemplateInput.disabled = isGoal || state.templates.length === 0;
  }
  if (planDurationInput) {
    planDurationInput.disabled = isGoal;
    planDurationInput.required = !isGoal;
    if (isGoal) {
      planDurationInput.value = "0";
    } else if (Number(planDurationInput.value || 0) <= 0) {
      planDurationInput.value = "30";
    }
  }
  if (isGoal) {
    planDrawerTitle.textContent = state.editingPlanId ? "编辑目标" : "新建目标";
  } else if (state.editingPlanId) {
    planDrawerTitle.textContent = "编辑计划";
  } else {
    planDrawerTitle.textContent = "安排计划";
  }
}

function openPlanDrawer(planId = "", preferredKind = "") {
  state.editingPlanId = planId;
  const current = getPlanById(planId);
  if (current) {
    const currentKind = normalizePlanKind(current.kind, "task");
    planDrawerTitle.textContent = currentKind === "goal" ? "编辑目标" : "编辑计划";
    if (planKindInput) {
      planKindInput.value = currentKind;
    }
    planTemplateInput.value = current.templateId;
    planTitleInput.value = current.title;
    const date = parsePlanStartAtLocal(current.startAt) || new Date();
    planDateInput.value = toLocalDateInputValue(date);
    planTimeInput.value = toTimeInputValue(date);
    planCycleInput.value = current.cycle;
    planPriorityInput.value = current.priority;
    planDurationInput.value = String(normalizePlanDuration(current.duration, currentKind, 30));
    planColorInput.value = safeColor(current.color, "#5f79d6");
    planIconInput.value = safeText(current.icon, "menu_book");
    if (planTagSelectInput) {
      planTagSelectInput.value = state.tagOptions.includes(current.tag) ? current.tag : "";
    }
    planNoteInput.value = safeText(current.note, "");
    planDeleteBtn.hidden = false;
    syncPlanDrawerByKind(currentKind);
  } else {
    const defaultKind = normalizePlanKind(preferredKind || state.planKindFilter, "task");
    planDrawerTitle.textContent = defaultKind === "goal" ? "新建目标" : "安排计划";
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
    if (planKindInput) {
      planKindInput.value = defaultKind;
    }
    if (planTagSelectInput) {
      planTagSelectInput.value = "";
    }
    planDeleteBtn.hidden = true;
    syncPlanDrawerByKind(defaultKind);
    if (defaultKind === "task") {
      applyTemplateToPlanForm();
    }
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
  const status = getTaskDisplayStatus(plan, dayKey);
  const isGoal = normalizePlanKind(plan.kind, "task") === "goal";
  state.detailTask = {planId, dayKey};

  detailTitle.innerHTML = `${iconMarkup(icon)} <span>${safeText(plan.title)}</span>`;
  detailMeta.textContent = `${formatDateLabel(dayKey)} · ${formatDateTime(plan.startAt)} · ${kindLabel(
    normalizePlanKind(plan.kind, "task"),
  )} · ${cycleLabel(plan.cycle)} · ${isGoal ? "无时长" : `${plan.duration} 分钟`} · ${priorityDisplay(plan.priority)}`;
  detailNote.textContent = safeText(plan.note, "把注意力放在下一步，成长自然发生。");
  detailStatusPill.className = `tasks-status-badge ${statusClass(status)}`;
  detailStatusPill.textContent = statusLabel(status);
  detailSetProgressBtn.hidden = isGoal;
  detailSetTodoBtn.textContent = isGoal ? "新建" : "未开始";
  detailSetDoneBtn.textContent = isGoal ? "完成目标" : "已完成";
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

  if (dailyActionList) {
    dailyActionList.addEventListener("click", (event) => {
      const target = event.target;
      if (!(target instanceof HTMLElement)) {
        return;
      }
      const editButton = target.closest("[data-daily-action-edit]");
      if (editButton) {
        const actionId = editButton.getAttribute("data-daily-action-edit") || "";
        const record = ensureDailyRecord(state.dailyRecordDate);
        const action = record.actions.find((item) => item.id === actionId);
        if (!action) {
          return;
        }
        dailyActionIdInput.value = action.id;
        dailyActionTitleInput.value = safeText(action.title, "");
        dailyActionCategoryInput.value = normalizeDailyActionCategory(action.category);
        dailyActionTimeInput.value = safeText(action.time, toTimeInputValue(new Date()));
        dailyActionStatusInput.value = normalizeDailyActionStatus(action.status);
        dailyActionSourceTypeInput.value = normalizeDailyActionSourceType(action.source_type);
        dailyActionTaskIdInput.value = safeText(action.task_id, "");
        dailyActionNoteInput.value = safeText(action.note, "");
        dailyActionTitleInput.focus({preventScroll: true});
        return;
      }

      const deleteButton = target.closest("[data-daily-action-delete]");
      if (deleteButton) {
        const actionId = deleteButton.getAttribute("data-daily-action-delete") || "";
        const record = ensureDailyRecord(state.dailyRecordDate);
        const nextActions = record.actions.filter((item) => item.id !== actionId);
        if (nextActions.length === record.actions.length) {
          return;
        }
        record.actions = nextActions;
        queueDailyRecordSave();
        renderDailyRecordView();
        flashStatus("已删除一条行动记录");
      }
    });
  }
}

function wireEvents() {
  viewButtons.forEach((button) => {
    button.addEventListener("click", () => {
      const view = button.dataset.view || "today";
      switchView(view);
      flashStatus(`已切换到${button.textContent?.trim() || "任务视图"}`);
    });
  });

  if (dailyPrevDateBtn) {
    dailyPrevDateBtn.addEventListener("click", () => {
      const current = parseDateKey(state.dailyRecordDate);
      const next = Number.isNaN(current.getTime()) ? new Date() : current;
      next.setDate(next.getDate() - 1);
      state.dailyRecordDate = dateKey(next);
      ensureDailyRecord(state.dailyRecordDate);
      queueDailyRecordSave();
      renderDailyRecordView();
    });
  }

  if (dailyNextDateBtn) {
    dailyNextDateBtn.addEventListener("click", () => {
      const current = parseDateKey(state.dailyRecordDate);
      const next = Number.isNaN(current.getTime()) ? new Date() : current;
      next.setDate(next.getDate() + 1);
      state.dailyRecordDate = dateKey(next);
      ensureDailyRecord(state.dailyRecordDate);
      queueDailyRecordSave();
      renderDailyRecordView();
    });
  }

  if (dailyDatePickerInput) {
    dailyDatePickerInput.addEventListener("change", () => {
      const selected = safeText(dailyDatePickerInput.value, "");
      if (!/^\d{4}-\d{2}-\d{2}$/.test(selected)) {
        return;
      }
      state.dailyRecordDate = selected;
      ensureDailyRecord(selected);
      queueDailyRecordSave();
      renderDailyRecordView();
    });
  }

  const syncDailyStatus = () => {
    const record = ensureDailyRecord(state.dailyRecordDate);
    record.status.mood = safeText(dailyMoodInput?.value, "");
    record.status.energy = safeText(dailyEnergyInput?.value, "");
    record.status.focus = safeText(dailyFocusInput?.value, "");
    record.status.completion = safeText(dailyCompletionInput?.value, "");
    record.status.summary = safeText(dailySummaryInput?.value, "");
    queueDailyRecordSave();
  };
  [dailyMoodInput, dailyEnergyInput, dailyFocusInput, dailyCompletionInput].forEach((node) => {
    if (!node) {
      return;
    }
    node.addEventListener("change", syncDailyStatus);
  });
  if (dailySummaryInput) {
    dailySummaryInput.addEventListener("input", syncDailyStatus);
  }

  const syncDailyJournal = () => {
    const record = ensureDailyRecord(state.dailyRecordDate);
    record.journal.happened = safeText(dailyEventsInput?.value, "");
    record.journal.thoughts = safeText(dailyThoughtsInput?.value, "");
    queueDailyRecordSave();
  };
  [dailyEventsInput, dailyThoughtsInput].forEach((node) => {
    if (!node) {
      return;
    }
    node.addEventListener("input", syncDailyJournal);
  });

  const syncDailyEmotion = () => {
    const record = ensureDailyRecord(state.dailyRecordDate);
    record.emotion.main = safeText(dailyMainEmotionInput?.value, "");
    record.emotion.trigger = safeText(dailyEmotionTriggerInput?.value, "");
    record.emotion.behavior = safeText(dailyEmotionBehaviorInput?.value, "");
    record.emotion.thought = safeText(dailyEmotionThoughtInput?.value, "");
    record.emotion.ai_hint = safeText(dailyEmotionAiHintInput?.value, "");
    queueDailyRecordSave();
  };
  [dailyMainEmotionInput, dailyEmotionTriggerInput, dailyEmotionBehaviorInput, dailyEmotionThoughtInput, dailyEmotionAiHintInput].forEach(
    (node) => {
      if (!node) {
        return;
      }
      node.addEventListener("input", syncDailyEmotion);
    },
  );
  if (dailyEmotionAiBtn) {
    dailyEmotionAiBtn.addEventListener("click", () => {
      const record = ensureDailyRecord(state.dailyRecordDate);
      const hint = buildMockEmotionHint(record);
      record.emotion.ai_hint = hint;
      if (dailyEmotionAiHintInput) {
        dailyEmotionAiHintInput.value = hint;
      }
      queueDailyRecordSave();
      flashStatus("已生成温和提示（占位逻辑）");
    });
  }

  const syncDailyReview = () => {
    const record = ensureDailyRecord(state.dailyRecordDate);
    record.review.good = safeText(dailyReviewGoodInput?.value, "");
    record.review.improve = safeText(dailyReviewImproveInput?.value, "");
    record.review.quote = safeText(dailyReviewQuoteInput?.value, "");
    record.review.tomorrow = safeText(dailyReviewTomorrowInput?.value, "");
    queueDailyRecordSave();
  };
  [dailyReviewGoodInput, dailyReviewImproveInput, dailyReviewQuoteInput, dailyReviewTomorrowInput].forEach((node) => {
    if (!node) {
      return;
    }
    node.addEventListener("input", syncDailyReview);
  });

  if (dailyQuickActionBtn) {
    dailyQuickActionBtn.addEventListener("click", () => {
      const text = safeText(dailyQuickActionInput?.value, "");
      if (!text) {
        flashStatus("请先输入一条行动名称");
        return;
      }
      const record = ensureDailyRecord(state.dailyRecordDate);
      const action = createDefaultDailyAction();
      action.title = text;
      action.status = "done";
      action.category = "生活";
      record.actions.push(action);
      if (dailyQuickActionInput) {
        dailyQuickActionInput.value = "";
      }
      queueDailyRecordSave();
      renderDailyRecordView();
      flashStatus("已新增行动记录");
    });
  }

  if (dailyActionForm) {
    dailyActionForm.addEventListener("submit", (event) => {
      event.preventDefault();
      const title = safeText(dailyActionTitleInput?.value, "");
      if (!title) {
        flashStatus("请填写行动名称");
        return;
      }
      const record = ensureDailyRecord(state.dailyRecordDate);
      const payload = {
        id: safeText(dailyActionIdInput?.value, uid("daily-action")),
        title,
        category: normalizeDailyActionCategory(dailyActionCategoryInput?.value),
        time: safeText(dailyActionTimeInput?.value, toTimeInputValue(new Date())),
        status: normalizeDailyActionStatus(dailyActionStatusInput?.value),
        note: safeText(dailyActionNoteInput?.value, ""),
        source_type: normalizeDailyActionSourceType(dailyActionSourceTypeInput?.value),
        task_id: safeText(dailyActionTaskIdInput?.value, ""),
      };
      const existsIndex = record.actions.findIndex((item) => item.id === payload.id);
      if (existsIndex >= 0) {
        record.actions.splice(existsIndex, 1, payload);
        flashStatus("已更新行动记录");
      } else {
        record.actions.push(payload);
        flashStatus("已保存行动记录");
      }
      queueDailyRecordSave();
      renderDailyRecordView();
      resetDailyActionForm();
    });
  }

  if (dailyActionResetBtn) {
    dailyActionResetBtn.addEventListener("click", () => {
      resetDailyActionForm();
    });
  }

  todayRefreshBtn.addEventListener("click", () => {
    refreshBoard();
    flashStatus("已刷新今日任务");
  });

  if (todaySortInput) {
    todaySortInput.addEventListener("change", () => {
      state.todaySort = todaySortInput.value || "time-asc";
      saveState();
      renderTodayView();
      flashStatus("已更新排序方式");
    });
  }

  if (calendarDrawerSortInput) {
    calendarDrawerSortInput.addEventListener("change", () => {
      state.calendarDrawerSort = calendarDrawerSortInput.value || "time-asc";
      saveState();
      renderCalendarDrawer();
      flashStatus("已更新当日任务排序");
    });
  }

  if (statsExportRangeInput) {
    statsExportRangeInput.addEventListener("change", () => {
      syncExportInputVisibility();
    });
  }

  if (statsExportPdfBtn) {
    statsExportPdfBtn.addEventListener("click", () => {
      void exportStatsPdf().catch((error) => {
        console.error("export stats pdf failed:", error);
        flashStatus("PDF 导出失败，请稍后重试");
      });
    });
  }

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
    openPlanDrawer("", "task");
  });

  if (goalCreateBtn) {
    goalCreateBtn.addEventListener("click", () => {
      openPlanDrawer("", "goal");
    });
  }

  [planKindTaskBtn, planKindGoalBtn].forEach((button) => {
    if (!button) {
      return;
    }
    button.addEventListener("click", () => {
      const nextKind = normalizePlanKind(button.dataset.planKind, "task");
      if (state.planKindFilter === nextKind) {
        return;
      }
      state.planKindFilter = nextKind;
      state.selectedPlanIds.clear();
      saveState();
      renderPlanKindSwitch();
      renderPlanList();
      flashStatus(nextKind === "goal" ? "已切换到目标模式" : "已切换到任务模式");
    });
  });

  if (planAiCreateBtn) {
    planAiCreateBtn.addEventListener("click", () => {
      openAiDrawer(true);
    });
  }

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
      if (!window.confirm(`确认删除选中的 ${selected.length} 个计划吗？删除后可在数据库中保留记录。`)) {
        return;
      }
      const deletedCount = markPlansDeleted(selected);
      state.selectedPlanIds.clear();
      state.planSelectionMode = false;
      saveState();
      refreshBoard();
      flashStatus(deletedCount > 0 ? "已移除选中计划" : "未找到可删除计划");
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

  if (templateTagSelectInput) {
    templateTagSelectInput.addEventListener("change", () => {
      if (!templateTagSelectInput.value) {
        return;
      }
      templateTagInput.value = templateTagSelectInput.value;
    });
  }

  templateForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const now = new Date().toISOString();
    const payload = {
      title: templateTitleInput.value.trim(),
      priority: templatePriorityInput.value,
      duration: Number(templateDurationInput.value || 0),
      tag: safeText(templateTagInput.value.trim() || templateTagSelectInput?.value, "未分类"),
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

  if (planKindInput) {
    planKindInput.addEventListener("change", () => {
      const kind = normalizePlanKind(planKindInput.value, "task");
      syncPlanDrawerByKind(kind);
      if (kind === "task") {
        applyTemplateToPlanForm();
      }
    });
  }

  if (planTagSelectInput) {
    planTagSelectInput.addEventListener("change", () => {
      if (!planTagSelectInput.value) {
        return;
      }
      flashStatus(`已选择标签：${planTagSelectInput.value}`);
    });
  }

  planForm.addEventListener("submit", (event) => {
    event.preventDefault();
    const kind = normalizePlanKind(planKindInput?.value, "task");
    const selectedTemplate = getTemplateById(planTemplateInput.value);
    if (kind === "task" && !selectedTemplate && state.templates.length > 0) {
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
      kind,
      templateId: kind === "goal" ? "" : planTemplateInput.value,
      title: planTitleInput.value.trim(),
      startAt: `${day}T${time}`,
      cycle: planCycleInput.value,
      priority: planPriorityInput.value,
      duration: kind === "goal" ? 0 : Number(planDurationInput.value || 0),
      color: safeColor(planColorInput.value, selectedTemplate?.color || "#5f79d6"),
      icon: safeText(planIconInput.value, selectedTemplate?.icon || "menu_book"),
      note: planNoteInput.value.trim(),
      tag: safeText(planTagSelectInput?.value || selectedTemplate?.tag, kind === "goal" ? "目标" : "未分类"),
    };
    if (!payload.title || (kind !== "goal" && payload.duration <= 0)) {
      flashStatus("请填写完整计划信息");
      return;
    }

    const now = new Date().toISOString();
    if (state.editingPlanId) {
      const target = getPlanById(state.editingPlanId);
      if (!target) {
        return;
      }
      Object.assign(target, payload, {updatedAt: now, isDeleted: false, deletedAt: null});
      flashStatus("计划已更新");
    } else {
      state.plans.push({
        id: uid("plan"),
        ...payload,
        progressByDate: {},
        isDeleted: false,
        deletedAt: null,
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
    const deletedCount = markPlansDeleted([state.editingPlanId]);
    state.editingPlanId = "";
    saveState();
    refreshBoard();
    closeAllDrawers();
    flashStatus(deletedCount > 0 ? "计划已移除" : "计划不存在");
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

  if (aiGenerateBtn) {
    aiGenerateBtn.addEventListener("click", () => {
      void handleAiGenerate();
    });
  }

  if (aiRegenerateBtn) {
    aiRegenerateBtn.addEventListener("click", () => {
      void handleAiGenerate();
    });
  }

  if (aiContinueBtn) {
    aiContinueBtn.addEventListener("click", () => {
      void handleAiContinueCreate();
    });
  }

  if (aiConfirmBtn) {
    aiConfirmBtn.addEventListener("click", () => {
      handleAiConfirmCreate();
    });
  }

  if (aiTemplateStrategyReuse) {
    aiTemplateStrategyReuse.addEventListener("change", () => {
      state.aiTemplateStrategy = "reuse";
      updateAiTemplateStrategyUi();
      if (aiContinueBtn) {
        aiContinueBtn.disabled = !canContinueAiCreation();
      }
      if (aiConfirmBtn) {
        aiConfirmBtn.disabled = !canConfirmAiCreation();
      }
    });
  }

  if (aiTemplateStrategyNew) {
    aiTemplateStrategyNew.addEventListener("change", () => {
      state.aiTemplateStrategy = "new";
      updateAiTemplateStrategyUi();
      if (aiContinueBtn) {
        aiContinueBtn.disabled = !canContinueAiCreation();
      }
      if (aiConfirmBtn) {
        aiConfirmBtn.disabled = !canConfirmAiCreation();
      }
    });
  }

  const aiParsedSyncHandler = () => {
    if (!state.aiDraft) {
      return;
    }
    aiTemplateTitleInput.value = safeText(aiParsedTitleInput.value, aiTemplateTitleInput.value);
    aiPlanTitleInput.value = safeText(aiParsedTitleInput.value, aiPlanTitleInput.value);
    aiTemplateTagInput.value = safeText(aiParsedTagInput.value, aiTemplateTagInput.value);
    aiPlanTagInput.value = safeText(aiParsedTagInput.value, aiPlanTagInput.value);
    aiPlanCycleInput.value = normalizeAiCycle(aiParsedCycleInput.value, aiPlanCycleInput.value || "once");
    aiPlanTimeInput.value = safeText(aiParsedTimeInput.value, aiPlanTimeInput.value);
    const parsedKind = normalizePlanKind(state.aiDraft?.parsed?.kind, "task");
    if (parsedKind === "goal") {
      aiTemplateDurationInput.value = "0";
      aiPlanDurationInput.value = "0";
    } else {
      const normalizedDuration = normalizeAiDuration(
        aiParsedDurationInput.value,
        normalizeAiDuration(aiPlanDurationInput.value, 30),
      );
      if (normalizedDuration > 0) {
        aiTemplateDurationInput.value = String(normalizedDuration);
        aiPlanDurationInput.value = String(normalizedDuration);
      }
    }
    const normalizedPriority = normalizeAiPriority(aiParsedPriorityInput.value, aiPlanPriorityInput.value || "medium");
    aiTemplatePriorityInput.value = normalizedPriority;
    aiPlanPriorityInput.value = normalizedPriority;
    const currentWarnings = Array.isArray(state.aiDraft?.parsed?.warnings) ? state.aiDraft.parsed.warnings : [];
    renderAiMissingHint(collectAiMissingFields(), currentWarnings);
    if (aiContinueBtn) {
      aiContinueBtn.disabled = !canContinueAiCreation();
    }
    if (aiConfirmBtn) {
      aiConfirmBtn.disabled = !canConfirmAiCreation();
    }
  };

  [aiParsedTitleInput, aiParsedTagInput, aiParsedCycleInput, aiParsedTimeInput, aiParsedDurationInput, aiParsedPriorityInput].forEach(
    (node) => {
      if (!node) {
        return;
      }
      node.addEventListener("input", aiParsedSyncHandler);
      node.addEventListener("change", aiParsedSyncHandler);
    },
  );

  [
    aiTemplateTitleInput,
    aiTemplateTagInput,
    aiTemplateDurationInput,
    aiTemplatePriorityInput,
    aiTemplateIconInput,
    aiTemplateNoteInput,
    aiPlanTitleInput,
    aiPlanStartDateInput,
    aiPlanTimeInput,
    aiPlanCycleInput,
    aiPlanDurationInput,
    aiPlanPriorityInput,
    aiPlanTagInput,
    aiPlanNoteInput,
  ].forEach((node) => {
    if (!node) {
      return;
    }
    node.addEventListener("input", () => {
      if (aiContinueBtn) {
        aiContinueBtn.disabled = !canContinueAiCreation();
      }
      if (aiConfirmBtn) {
        aiConfirmBtn.disabled = !canConfirmAiCreation();
      }
    });
    node.addEventListener("change", () => {
      if (aiContinueBtn) {
        aiContinueBtn.disabled = !canContinueAiCreation();
      }
      if (aiConfirmBtn) {
        aiConfirmBtn.disabled = !canConfirmAiCreation();
      }
    });
  });

  if (aiTaskList) {
    aiTaskList.addEventListener("input", () => {
      state.aiGeneratedTasks = collectAiTaskListFromUi();
      if (aiConfirmBtn) {
        aiConfirmBtn.disabled = !canConfirmAiCreation();
      }
    });
    aiTaskList.addEventListener("change", () => {
      state.aiGeneratedTasks = collectAiTaskListFromUi();
      if (aiConfirmBtn) {
        aiConfirmBtn.disabled = !canConfirmAiCreation();
      }
    });
  }

  calendarDrawerClose.addEventListener("click", closeAllDrawers);
  detailDrawerClose.addEventListener("click", closeAllDrawers);
  templateDrawerClose.addEventListener("click", closeAllDrawers);
  planDrawerClose.addEventListener("click", closeAllDrawers);
  if (aiDrawerClose) {
    aiDrawerClose.addEventListener("click", closeAllDrawers);
  }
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
        renderStats();
      },
    });
  }
  if (window.__readingUserMenu) {
    window.__readingUserMenu.initUserMenu({button: userMenuBtn, panel: userMenuPanel});
  }
  window.addEventListener("reading-theme-change", () => {
    renderStats();
  });
  window.addEventListener("resize", () => {
    state.timeLineChart?.resize();
    state.countLineChart?.resize();
    state.completionPieChart?.resize();
    state.tagPieChart?.resize();
  });
  window.addEventListener("beforeunload", () => {
    closeTaskAiSocket();
  });
}

async function initialize() {
  await loadState();
  await loadTagOptions();

  const now = new Date();
  if (statsExportYearInput) {
    statsExportYearInput.value = String(now.getFullYear());
  }
  if (statsExportMonthInput) {
    statsExportMonthInput.value = String(now.getMonth() + 1);
  }
  if (statsExportWeekInput) {
    statsExportWeekInput.value = "1";
  }
  syncExportInputVisibility();
  renderTagSelectOptions();
  resetAiDraftUi();
  resetDailyActionForm();

  bindDynamicEvents();
  wireEvents();
  initializeThemeAndUserMenu();
  switchView(state.view);
  state.isLoaded = true;
  setStatus("就绪");
}

void initialize().catch((error) => {
  console.error("tasks initialize failed:", error);
  setStatus("初始化失败", false);
});
