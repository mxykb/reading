const HELP_MANUAL_ENDPOINT = "/help/user-manual";
const DAILY_RECORD_STATE_ENDPOINT = "/daily-record/state";
const DAILY_RECORD_INSIGHT_ENDPOINT = "/daily-record/insight";
const DAILY_RECORD_INSIGHT_WS_ENDPOINT = "/ws/daily-record/insight";
const DEFAULT_TIMEOUT_MS = 30000;
const STATUS_NOTICE_MS = 2200;
const STATE_SAVE_DEBOUNCE_MS = 240;

const requestStatus = document.getElementById("daily-record-request-status");
const themeToggleBtn = document.getElementById("daily-record-theme-toggle-btn");
const userMenuBtn = document.getElementById("daily-record-user-menu-btn");
const userMenuPanel = document.getElementById("daily-record-user-menu-panel");

const helpBtn = document.getElementById("daily-record-help-btn");
const helpModal = document.getElementById("daily-record-help-modal");
const helpModalBody = document.getElementById("daily-record-help-modal-body");
const helpModalClose = document.getElementById("daily-record-help-modal-close");

const dateLabel = document.getElementById("daily-record-date-label");
const weekdayBadge = document.getElementById("daily-record-weekday-badge");
const datePickerInput = document.getElementById("daily-record-date-picker");
const prevDateBtn = document.getElementById("daily-record-prev-date-btn");
const nextDateBtn = document.getElementById("daily-record-next-date-btn");

const calendarMonthLabel = document.getElementById("daily-record-calendar-month-label");
const calendarPrevMonthBtn = document.getElementById("daily-record-calendar-prev-month-btn");
const calendarNextMonthBtn = document.getElementById("daily-record-calendar-next-month-btn");
const calendarTodayBtn = document.getElementById("daily-record-calendar-today-btn");
const calendarGrid = document.getElementById("daily-record-calendar-grid");

const moodInput = document.getElementById("daily-record-status-mood");
const energyInput = document.getElementById("daily-record-status-energy");
const focusInput = document.getElementById("daily-record-status-focus");
const completionInput = document.getElementById("daily-record-status-completion");
const summaryInput = document.getElementById("daily-record-status-summary");
const statusSaveBtn = document.getElementById("daily-record-status-save-btn");

const happenedInput = document.getElementById("daily-record-journal-happened");
const thoughtsInput = document.getElementById("daily-record-journal-thoughts");

const aiGenerateBtn = document.getElementById("daily-record-ai-generate-btn");
const aiInsightOutput = document.getElementById("daily-record-ai-insight-output");
const aiInsightMeta = document.getElementById("daily-record-ai-insight-meta");

const state = {
  dailyRecordDate: dateKey(new Date()),
  dailyRecords: {},
  calendarYear: new Date().getFullYear(),
  calendarMonth: new Date().getMonth(),
  rawPersistedState: {},
  isLoaded: false,
  savePromise: null,
  saveDebounceTimer: null,
  helpLoaded: false,
  helpPromise: null,
  statusText: requestStatus?.textContent || "就绪",
  statusTimer: null,
  isGeneratingInsight: false,
};

function safeText(value, fallback = "") {
  if (value === null || value === undefined) {
    return fallback;
  }
  const text = String(value).trim();
  return text || fallback;
}

function dateKey(date) {
  const pad = (value) => String(value).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function parseDateKey(key) {
  const matched = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(key || ""));
  if (!matched) {
    return new Date(Number.NaN);
  }
  return new Date(Number(matched[1]), Number(matched[2]) - 1, Number(matched[3]), 0, 0, 0, 0);
}

function isValidDateKey(key) {
  return /^\d{4}-\d{2}-\d{2}$/.test(String(key || ""));
}

function formatDateLabel(key) {
  return new Intl.DateTimeFormat("zh-CN", {
    year: "numeric",
    month: "long",
    day: "numeric",
  }).format(parseDateKey(key));
}

function formatWeekdayLabel(key) {
  return new Intl.DateTimeFormat("zh-CN", {weekday: "long"}).format(parseDateKey(key));
}

function formatInsightTime(value) {
  const text = safeText(value, "");
  if (!text) {
    return "";
  }
  const parsed = new Date(text);
  if (Number.isNaN(parsed.getTime())) {
    return "";
  }
  return new Intl.DateTimeFormat("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  }).format(parsed);
}

function setStatus(text, persist = true) {
  if (state.statusTimer) {
    window.clearTimeout(state.statusTimer);
    state.statusTimer = null;
  }
  if (requestStatus) {
    requestStatus.textContent = text;
  }
  if (persist) {
    state.statusText = text;
  }
}

function flashStatus(text) {
  setStatus(text, false);
  state.statusTimer = window.setTimeout(() => {
    if (requestStatus) {
      requestStatus.textContent = state.statusText;
    }
    state.statusTimer = null;
  }, STATUS_NOTICE_MS);
}

function createDefaultDailyRecord(day) {
  return {
    date: day,
    status: {
      mood: "",
      energy: "",
      focus: "",
      completion: "",
      summary: "",
    },
    journal: {
      happened: "",
      thoughts: "",
    },
    insight: {
      content: "",
      updated_at: "",
      prompt_version: "",
    },
  };
}

function normalizeDailyRecord(rawRecord, day) {
  const record = rawRecord && typeof rawRecord === "object" ? rawRecord : {};
  const status = record.status && typeof record.status === "object" ? record.status : {};
  const journal = record.journal && typeof record.journal === "object" ? record.journal : {};
  const insight = record.insight && typeof record.insight === "object" ? record.insight : {};
  const emotion = record.emotion && typeof record.emotion === "object" ? record.emotion : {};
  return {
    date: day,
    status: {
      mood: safeText(status.mood, ""),
      energy: safeText(status.energy, ""),
      focus: safeText(status.focus, ""),
      completion: safeText(status.completion, ""),
      summary: safeText(status.summary, ""),
    },
    journal: {
      happened: safeText(journal.happened, ""),
      thoughts: safeText(journal.thoughts, ""),
    },
    insight: {
      content: safeText(insight.content || insight.text || emotion.ai_hint || emotion.aiHint, ""),
      updated_at: safeText(insight.updated_at || insight.updatedAt, ""),
      prompt_version: safeText(insight.prompt_version || insight.promptVersion, ""),
    },
  };
}

function normalizeDailyRecordsMap(rawMap) {
  const map = rawMap && typeof rawMap === "object" ? rawMap : {};
  const normalized = {};
  Object.entries(map).forEach(([dayKey, record]) => {
    const day = safeText(dayKey, "");
    if (!isValidDateKey(day)) {
      return;
    }
    normalized[day] = normalizeDailyRecord(record, day);
  });
  return normalized;
}

function ensureDailyRecord(day) {
  const target = isValidDateKey(day) ? day : dateKey(new Date());
  if (!state.dailyRecords[target]) {
    state.dailyRecords[target] = createDefaultDailyRecord(target);
  }
  return state.dailyRecords[target];
}

function recordHasContent(record) {
  if (!record) {
    return false;
  }
  const status = record.status || {};
  const journal = record.journal || {};
  const insight = record.insight || {};
  return (
    [status.mood, status.energy, status.focus, status.completion, status.summary].some((value) => safeText(value, "")) ||
    [journal.happened, journal.thoughts].some((value) => safeText(value, "")) ||
    Boolean(safeText(insight.content, ""))
  );
}

function renderCalendar() {
  if (!calendarGrid) {
    return;
  }
  const year = state.calendarYear;
  const month = state.calendarMonth;
  if (calendarMonthLabel) {
    calendarMonthLabel.textContent = `${year} 年 ${month + 1} 月`;
  }
  calendarGrid.innerHTML = "";
  const firstDay = new Date(year, month, 1);
  const startOffset = firstDay.getDay();
  const startDate = new Date(year, month, 1 - startOffset);
  const fragment = document.createDocumentFragment();
  for (let index = 0; index < 42; index += 1) {
    const current = new Date(startDate);
    current.setDate(startDate.getDate() + index);
    const day = dateKey(current);
    const cell = document.createElement("button");
    cell.type = "button";
    cell.className = "daily-record-calendar-cell";
    cell.dataset.calendarDay = day;
    cell.textContent = String(current.getDate());
    cell.classList.toggle("is-outside", current.getMonth() !== month);
    cell.classList.toggle("is-selected", day === state.dailyRecordDate);
    cell.classList.toggle("has-record", recordHasContent(state.dailyRecords[day]));
    cell.setAttribute("aria-label", formatDateLabel(day));
    fragment.appendChild(cell);
  }
  calendarGrid.appendChild(fragment);
}

function renderDateSection() {
  if (dateLabel) {
    dateLabel.textContent = formatDateLabel(state.dailyRecordDate);
  }
  if (weekdayBadge) {
    weekdayBadge.textContent = formatWeekdayLabel(state.dailyRecordDate);
  }
  if (datePickerInput) {
    datePickerInput.value = state.dailyRecordDate;
  }
  renderCalendar();
}

function renderInsight(record) {
  const content = safeText(record?.insight?.content, "");
  if (aiInsightOutput) {
    aiInsightOutput.textContent = content || "写下今天的状态后，点击“生成见解”。";
  }
  if (aiInsightMeta) {
    const at = formatInsightTime(record?.insight?.updated_at);
    const version = safeText(record?.insight?.prompt_version, "");
    if (!at && !version) {
      aiInsightMeta.textContent = "";
      return;
    }
    if (at && version) {
      aiInsightMeta.textContent = `更新于 ${at} · ${version}`;
      return;
    }
    aiInsightMeta.textContent = at ? `更新于 ${at}` : version;
  }
}

function renderRecordFields() {
  const record = ensureDailyRecord(state.dailyRecordDate);
  if (moodInput) moodInput.value = safeText(record.status.mood, "");
  if (energyInput) energyInput.value = safeText(record.status.energy, "");
  if (focusInput) focusInput.value = safeText(record.status.focus, "");
  if (completionInput) completionInput.value = safeText(record.status.completion, "");
  if (summaryInput) summaryInput.value = safeText(record.status.summary, "");

  if (happenedInput) happenedInput.value = safeText(record.journal.happened, "");
  if (thoughtsInput) thoughtsInput.value = safeText(record.journal.thoughts, "");

  renderInsight(record);
}

function renderAll() {
  renderDateSection();
  renderRecordFields();
}

function setDailyRecordDate(day, options = {}) {
  const {syncCalendar = true, persist = true} = options;
  if (!isValidDateKey(day)) {
    return;
  }
  state.dailyRecordDate = day;
  ensureDailyRecord(day);
  if (syncCalendar) {
    const parsed = parseDateKey(day);
    if (!Number.isNaN(parsed.getTime())) {
      state.calendarYear = parsed.getFullYear();
      state.calendarMonth = parsed.getMonth();
    }
  }
  renderAll();
  if (persist) {
    queueStateSave();
  }
}

function applyPersistedState(rawState) {
  const payload = rawState && typeof rawState === "object" ? rawState : {};
  state.rawPersistedState = {...payload};
  const todayKey = dateKey(new Date());
  state.dailyRecords = normalizeDailyRecordsMap(payload.dailyRecords);
  // 每次进入页面都默认回到“今天”，避免沿用旧缓存日期造成日历停留在历史时间。
  state.dailyRecordDate = todayKey;
  ensureDailyRecord(state.dailyRecordDate);
  const parsed = parseDateKey(todayKey);
  state.calendarYear = Number.isNaN(parsed.getTime()) ? new Date().getFullYear() : parsed.getFullYear();
  state.calendarMonth = Number.isNaN(parsed.getTime()) ? new Date().getMonth() : parsed.getMonth();
}

function toPersistedState() {
  const nextState = {...state.rawPersistedState};
  nextState.dailyRecordDate = state.dailyRecordDate;
  nextState.dailyRecords = state.dailyRecords;
  return nextState;
}

async function fetchWithTimeout(path, options = {}, timeoutMs = DEFAULT_TIMEOUT_MS) {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(path, {...options, signal: controller.signal});
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new Error(`请求超时（${Math.floor(timeoutMs / 1000)} 秒）`);
    }
    throw error;
  } finally {
    window.clearTimeout(timer);
  }
}

function buildWebSocketUrl(path) {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}${path}`;
}

async function loadState() {
  try {
    const response = await fetchWithTimeout(DAILY_RECORD_STATE_ENDPOINT, {credentials: "same-origin"});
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
    console.warn("Failed to load daily record state:", error);
    applyPersistedState({});
  }
}

async function persistState() {
  const response = await fetchWithTimeout(
    DAILY_RECORD_STATE_ENDPOINT,
    {
      method: "PUT",
      credentials: "same-origin",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({state: toPersistedState()}),
    },
    30000,
  );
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
    return Promise.resolve();
  }
  const run = async () => {
    try {
      await persistState();
    } catch (error) {
      console.warn("Failed to persist daily record state:", error);
      flashStatus("保存失败，请稍后重试");
    }
  };
  state.savePromise = (state.savePromise || Promise.resolve()).then(run, run);
  return state.savePromise;
}

function queueStateSave() {
  if (state.saveDebounceTimer) {
    window.clearTimeout(state.saveDebounceTimer);
  }
  state.saveDebounceTimer = window.setTimeout(() => {
    state.saveDebounceTimer = null;
    void saveState();
  }, STATE_SAVE_DEBOUNCE_MS);
}

async function flushStateSaveQueue() {
  if (state.saveDebounceTimer) {
    window.clearTimeout(state.saveDebounceTimer);
    state.saveDebounceTimer = null;
  }
  await saveState();
}

function syncStatusFields() {
  const record = ensureDailyRecord(state.dailyRecordDate);
  record.status.mood = safeText(moodInput?.value, "");
  record.status.energy = safeText(energyInput?.value, "");
  record.status.focus = safeText(focusInput?.value, "");
  record.status.completion = safeText(completionInput?.value, "");
  record.status.summary = safeText(summaryInput?.value, "");
  queueStateSave();
  renderCalendar();
}

async function saveStatusOverviewNow() {
  syncStatusFields();
  await flushStateSaveQueue();
  flashStatus("状态总览已保存");
}

function syncJournalFields() {
  const record = ensureDailyRecord(state.dailyRecordDate);
  record.journal.happened = safeText(happenedInput?.value, "");
  record.journal.thoughts = safeText(thoughtsInput?.value, "");
  queueStateSave();
  renderCalendar();
}

function collectInsightPayload(record) {
  return {
    action: "generate",
    date: state.dailyRecordDate,
    status: {
      mood: safeText(record.status.mood, ""),
      energy: safeText(record.status.energy, ""),
      focus: safeText(record.status.focus, ""),
      completion: safeText(record.status.completion, ""),
      summary: safeText(record.status.summary, ""),
    },
    journal: {
      happened: safeText(record.journal.happened, ""),
      thoughts: safeText(record.journal.thoughts, ""),
    },
  };
}

function streamInsightChunk(chunkText) {
  if (!aiInsightOutput) {
    return;
  }
  const current = safeText(aiInsightOutput.textContent, "");
  aiInsightOutput.textContent = current + chunkText;
}

function requestDailyRecordInsightByWebSocket(payload) {
  return new Promise((resolve, reject) => {
    const wsUrl = buildWebSocketUrl(DAILY_RECORD_INSIGHT_WS_ENDPOINT);
    const socket = new WebSocket(wsUrl);
    let settled = false;
    let chunkBuffer = "";

    const finalize = (callback) => {
      if (settled) {
        return;
      }
      settled = true;
      callback();
      try {
        socket.close(1000, "done");
      } catch (error) {
        // ignore close errors
      }
    };

    socket.addEventListener("open", () => {
      socket.send(JSON.stringify(payload));
    });

    socket.addEventListener("message", (event) => {
      let message;
      try {
        message = JSON.parse(String(event.data || "{}"));
      } catch (error) {
        finalize(() => reject(new Error("见解流解析失败")));
        return;
      }
      const type = safeText(message.type, "");
      if (type === "accepted") {
        if (aiInsightOutput) {
          aiInsightOutput.textContent = "";
        }
        return;
      }
      if (type === "chunk") {
        const chunk = safeText(message.content, "");
        chunkBuffer += chunk;
        streamInsightChunk(chunk);
        return;
      }
      if (type === "done") {
        finalize(() =>
          resolve({
            insight: safeText(message.insight, chunkBuffer),
            generated_at: safeText(message.generated_at, new Date().toISOString()),
            prompt_version: safeText(message.prompt_version, ""),
          }),
        );
        return;
      }
      if (type === "error") {
        if (Number(message.status) === 401) {
          finalize(() => {
            window.location.href = "/login";
            reject(new Error("Unauthorized"));
          });
          return;
        }
        finalize(() => reject(new Error(safeText(message.detail, "生成失败，请稍后重试"))));
      }
    });

    socket.addEventListener("error", () => {
      finalize(() => reject(new Error("见解连接失败，请稍后重试")));
    });

    socket.addEventListener("close", () => {
      if (!settled) {
        finalize(() => reject(new Error("见解连接已断开，请重试")));
      }
    });
  });
}

async function generateAiInsight() {
  const record = ensureDailyRecord(state.dailyRecordDate);
  if (state.isGeneratingInsight) {
    return;
  }
  state.isGeneratingInsight = true;
  if (aiGenerateBtn) {
    aiGenerateBtn.disabled = true;
  }
  setStatus("正在生成 AI 见解...", false);
  if (aiInsightMeta) {
    aiInsightMeta.textContent = "正在生成中...";
  }
  if (aiInsightOutput) {
    aiInsightOutput.textContent = "正在生成中，请稍候...";
  }
  try {
    const payload = await requestDailyRecordInsightByWebSocket(collectInsightPayload(record));
    record.insight.content = safeText(payload.insight, "");
    record.insight.updated_at = safeText(payload.generated_at, new Date().toISOString());
    record.insight.prompt_version = safeText(payload.prompt_version, "");
    renderInsight(record);
    await flushStateSaveQueue();
    renderCalendar();
    flashStatus("已生成 AI 见解");
  } catch (error) {
    console.warn("Failed to generate daily insight:", error);
    flashStatus(error instanceof Error ? error.message : "生成失败，请稍后重试");
  } finally {
    state.isGeneratingInsight = false;
    if (aiGenerateBtn) {
      aiGenerateBtn.disabled = false;
    }
  }
}

function showHelpModalLoading() {
  if (helpModalBody) {
    helpModalBody.innerHTML = '<p class="help-modal-loading">正在加载说明书...</p>';
  }
}

function showHelpModalError(detail) {
  if (helpModalBody) {
    helpModalBody.innerHTML = `
      <div class="help-modal-state">
        <p>读取说明书失败：${safeText(detail, "unknown error")}</p>
        <button type="button" class="secondary-action help-modal-retry" data-help-retry="true">重新加载</button>
      </div>
    `;
  }
}

async function loadHelpManualContent(forceReload = false) {
  if (state.helpLoaded && !forceReload) {
    return;
  }
  if (state.helpPromise && !forceReload) {
    return state.helpPromise;
  }
  showHelpModalLoading();
  state.helpPromise = (async () => {
    try {
      const response = await fetchWithTimeout(HELP_MANUAL_ENDPOINT, {credentials: "same-origin"}, 30000);
      if (response.status === 401) {
        window.location.href = "/login";
        return;
      }
      if (!response.ok) {
        throw new Error("无法读取用户手册");
      }
      if (helpModalBody) {
        helpModalBody.innerHTML = await response.text();
      }
      state.helpLoaded = true;
    } catch (error) {
      state.helpLoaded = false;
      showHelpModalError(error instanceof Error ? error.message : "unknown error");
      throw error;
    } finally {
      state.helpPromise = null;
    }
  })();
  return state.helpPromise;
}

function openHelpModal() {
  if (!helpModal) {
    return;
  }
  helpModal.hidden = false;
  document.body.classList.add("modal-open");
  helpModalClose?.focus({preventScroll: true});
  void loadHelpManualContent();
}

function closeHelpModal() {
  if (!helpModal || helpModal.hidden) {
    return;
  }
  helpModal.hidden = true;
  document.body.classList.remove("modal-open");
  helpBtn?.focus({preventScroll: true});
}

function wireEvents() {
  if (prevDateBtn) {
    prevDateBtn.addEventListener("click", () => {
      const current = parseDateKey(state.dailyRecordDate);
      const target = Number.isNaN(current.getTime()) ? new Date() : current;
      target.setDate(target.getDate() - 1);
      setDailyRecordDate(dateKey(target));
    });
  }
  if (nextDateBtn) {
    nextDateBtn.addEventListener("click", () => {
      const current = parseDateKey(state.dailyRecordDate);
      const target = Number.isNaN(current.getTime()) ? new Date() : current;
      target.setDate(target.getDate() + 1);
      setDailyRecordDate(dateKey(target));
    });
  }
  if (datePickerInput) {
    datePickerInput.addEventListener("change", () => {
      const selected = safeText(datePickerInput.value, "");
      if (!isValidDateKey(selected)) {
        return;
      }
      setDailyRecordDate(selected);
    });
  }

  if (calendarPrevMonthBtn) {
    calendarPrevMonthBtn.addEventListener("click", () => {
      if (state.calendarMonth === 0) {
        state.calendarMonth = 11;
        state.calendarYear -= 1;
      } else {
        state.calendarMonth -= 1;
      }
      renderCalendar();
    });
  }
  if (calendarNextMonthBtn) {
    calendarNextMonthBtn.addEventListener("click", () => {
      if (state.calendarMonth === 11) {
        state.calendarMonth = 0;
        state.calendarYear += 1;
      } else {
        state.calendarMonth += 1;
      }
      renderCalendar();
    });
  }
  if (calendarTodayBtn) {
    calendarTodayBtn.addEventListener("click", () => {
      setDailyRecordDate(dateKey(new Date()));
    });
  }
  if (calendarGrid) {
    calendarGrid.addEventListener("click", (event) => {
      const target = event.target;
      if (!(target instanceof HTMLElement)) {
        return;
      }
      const button = target.closest("[data-calendar-day]");
      if (!(button instanceof HTMLElement)) {
        return;
      }
      const day = button.dataset.calendarDay || "";
      if (!isValidDateKey(day)) {
        return;
      }
      setDailyRecordDate(day, {syncCalendar: true, persist: true});
    });
  }

  [moodInput, energyInput, focusInput, completionInput].forEach((node) => {
    if (!node) {
      return;
    }
    node.addEventListener("change", syncStatusFields);
  });
  if (summaryInput) {
    summaryInput.addEventListener("input", syncStatusFields);
  }
  if (statusSaveBtn) {
    statusSaveBtn.addEventListener("click", () => {
      void saveStatusOverviewNow();
    });
  }

  [happenedInput, thoughtsInput].forEach((node) => {
    if (!node) {
      return;
    }
    node.addEventListener("input", syncJournalFields);
  });

  if (aiGenerateBtn) {
    aiGenerateBtn.addEventListener("click", () => {
      void generateAiInsight();
    });
  }

  if (helpBtn) {
    helpBtn.addEventListener("click", openHelpModal);
  }
  if (helpModalClose) {
    helpModalClose.addEventListener("click", closeHelpModal);
  }
  if (helpModal) {
    helpModal.addEventListener("click", (event) => {
      const target = event.target;
      if (target instanceof HTMLElement && target.dataset.helpClose === "backdrop") {
        closeHelpModal();
      }
      if (target instanceof HTMLElement && target.closest("[data-help-retry='true']")) {
        void loadHelpManualContent(true);
      }
    });
  }

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && helpModal && !helpModal.hidden) {
      closeHelpModal();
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

async function initialize() {
  await loadState();
  wireEvents();
  initializeThemeAndUserMenu();
  renderAll();
  state.isLoaded = true;
  setStatus("就绪");
}

void initialize().catch((error) => {
  console.error("daily record initialize failed:", error);
  setStatus("初始化失败", false);
});
