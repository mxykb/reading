const settingsStatus = document.getElementById("settings-request-status");
const settingsThemeToggleBtn = document.getElementById("settings-theme-toggle-btn");
const settingsUserMenuBtn = document.getElementById("settings-user-menu-btn");
const settingsUserMenuPanel = document.getElementById("settings-user-menu-panel");

const settingsHelpBtn = document.getElementById("settings-help-btn");
const settingsHelpModal = document.getElementById("settings-help-modal");
const settingsHelpModalBody = document.getElementById("settings-help-modal-body");
const settingsHelpModalClose = document.getElementById("settings-help-modal-close");

const settingsProfileForm = document.getElementById("settings-profile-form");
const settingsDisplayNameInput = document.getElementById("settings-display-name");
const settingsEmailInput = document.getElementById("settings-email");
const settingsAvatarUploadInput = document.getElementById("settings-avatar-upload");
const settingsAvatarPreview = document.getElementById("settings-avatar-preview");
const settingsAvatarImage = document.getElementById("settings-avatar-image");
const settingsAvatarInitials = document.getElementById("settings-avatar-initials");

const settingsModelForm = document.getElementById("settings-model-form");
const settingsProviderSelect = document.getElementById("settings-model-provider");
const settingsModelNameInput = document.getElementById("settings-model-name");
const settingsModelApiKeyInput = document.getElementById("settings-model-api-key");
const settingsModelBaseUrlInput = document.getElementById("settings-model-base-url");
const settingsModelTemperatureInput = document.getElementById("settings-model-temperature");
const settingsModelMaxTokensInput = document.getElementById("settings-model-max-tokens");

const settingsPreferencesForm = document.getElementById("settings-preferences-form");
const settingsLanguageSelect = document.getElementById("settings-language-preference");
const settingsThemePills = Array.from(document.querySelectorAll("[data-theme-choice]"));
const settingsNotificationsInput = document.getElementById("settings-notifications-enabled");
const settingsDailyReminderInput = document.getElementById("settings-daily-reminder-enabled");

const settingsSideTheme = document.getElementById("settings-side-theme");
const settingsSideModel = document.getElementById("settings-side-model");
const settingsSideStorage = document.getElementById("settings-side-storage");
const settingsStorageBackend = document.getElementById("settings-storage-backend");
const settingsExportBtn = document.getElementById("settings-export-btn");
const settingsDeleteBtn = document.getElementById("settings-delete-btn");

const HELP_MANUAL_ENDPOINT = "/help/user-manual";
const SETTINGS_ENDPOINT = "/users/settings";
const SETTINGS_PROFILE_ENDPOINT = "/users/settings/profile";
const SETTINGS_MODEL_ENDPOINT = "/users/settings/model";
const SETTINGS_PREFERENCES_ENDPOINT = "/users/settings/preferences";
const SETTINGS_AVATAR_ENDPOINT = "/users/settings/avatar";
const SETTINGS_EXPORT_ENDPOINT = "/users/export";
const SETTINGS_ACCOUNT_ENDPOINT = "/users/account";
const DEFAULT_TIMEOUT_MS = 30000;
const STATUS_NOTICE_MS = 2200;

const settingsState = {
  providerOptions: [],
  themePreference: "system",
  helpLoaded: false,
  helpPromise: null,
};

let persistedStatusText = settingsStatus.textContent || "就绪";
let statusTimer = null;

function clearTemporaryStatusNotice() {
  if (statusTimer) {
    window.clearTimeout(statusTimer);
    statusTimer = null;
  }
}

function setStatus(text) {
  clearTemporaryStatusNotice();
  persistedStatusText = text;
  settingsStatus.textContent = text;
}

function showTemporaryStatus(text) {
  clearTemporaryStatusNotice();
  settingsStatus.textContent = text;
  statusTimer = window.setTimeout(() => {
    settingsStatus.textContent = persistedStatusText;
    statusTimer = null;
  }, STATUS_NOTICE_MS);
}

function showComingSoon() {
  showTemporaryStatus("功能正在实现中");
}

function announceThemeChange(theme) {
  showTemporaryStatus(theme === "dark" ? "已切换到暗色" : "已切换到浅色");
}

function safeText(value, fallback = "-") {
  if (value === null || value === undefined) {
    return fallback;
  }
  const text = String(value).trim();
  return text || fallback;
}

function initialsFromName(value) {
  const clean = safeText(value, "读者").replace(/\s+/g, "");
  return clean.slice(0, 2);
}

async function fetchWithTimeout(path, options = {}, timeoutMs = DEFAULT_TIMEOUT_MS) {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(path, {...options, signal: controller.signal});
    return response;
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new Error(`请求超时（${Math.floor(timeoutMs / 1000)}s）`);
    }
    throw error;
  } finally {
    window.clearTimeout(timer);
  }
}

function showHelpModalLoading() {
  settingsHelpModalBody.innerHTML = '<p class="help-modal-loading">正在加载说明书...</p>';
}

function showHelpModalError(detail) {
  settingsHelpModalBody.innerHTML = `
    <div class="help-modal-state">
      <p>读取说明书失败：${safeText(detail)}</p>
      <button type="button" class="secondary-action help-modal-retry" data-help-retry="true">重新加载</button>
    </div>
  `;
}

async function loadHelpManualContent(forceReload = false) {
  if (settingsState.helpLoaded && !forceReload) {
    return;
  }
  if (settingsState.helpPromise && !forceReload) {
    return settingsState.helpPromise;
  }

  showHelpModalLoading();
  settingsState.helpPromise = (async () => {
    try {
      const response = await fetchWithTimeout(HELP_MANUAL_ENDPOINT, {}, 30000);
      if (response.status === 401) {
        window.location.href = "/login";
        return;
      }
      if (!response.ok) {
        throw new Error("无法读取用户手册");
      }
      settingsHelpModalBody.innerHTML = await response.text();
      settingsState.helpLoaded = true;
    } catch (error) {
      settingsState.helpLoaded = false;
      showHelpModalError(error instanceof Error ? error.message : "unknown error");
      throw error;
    } finally {
      settingsState.helpPromise = null;
    }
  })();
  return settingsState.helpPromise;
}

function openHelpModal() {
  settingsHelpModal.hidden = false;
  document.body.classList.add("modal-open");
  settingsHelpModalClose.focus({preventScroll: true});
  void loadHelpManualContent();
}

function closeHelpModal() {
  if (settingsHelpModal.hidden) {
    return;
  }
  settingsHelpModal.hidden = true;
  document.body.classList.remove("modal-open");
  settingsHelpBtn.focus({preventScroll: true});
}

function renderProviderOptions(options) {
  settingsProviderSelect.innerHTML = "";
  options.forEach((option) => {
    const node = document.createElement("option");
    node.value = option.value;
    node.textContent = option.label;
    node.dataset.defaultModel = option.default_model || "";
    node.dataset.defaultBaseUrl = option.default_base_url || "";
    node.dataset.defaultTemperature = option.default_temperature ?? "";
    node.dataset.defaultMaxTokens = option.default_max_tokens ?? "";
    settingsProviderSelect.appendChild(node);
  });
}

function syncThemePillState(themePreference) {
  settingsState.themePreference = themePreference || "system";
  settingsThemePills.forEach((button) => {
    button.classList.toggle("is-active", button.dataset.themeChoice === settingsState.themePreference);
  });
  settingsSideTheme.textContent = settingsState.themePreference;
}

function renderAvatar(user) {
  const avatarUrl = user.avatar_url || "";
  settingsAvatarInitials.textContent = initialsFromName(user.display_name);
  if (avatarUrl) {
    settingsAvatarImage.src = avatarUrl;
    settingsAvatarImage.hidden = false;
    settingsAvatarPreview.classList.add("has-image");
  } else {
    settingsAvatarImage.removeAttribute("src");
    settingsAvatarImage.hidden = true;
    settingsAvatarPreview.classList.remove("has-image");
  }
}

function notifyUserProfileUpdated(user) {
  if (window.__readingUserMenu) {
    window.__readingUserMenu.emitUserProfileUpdated(user);
  }
}

function renderSettings(payload) {
  settingsState.providerOptions = payload.provider_options || [];
  renderProviderOptions(settingsState.providerOptions);

  settingsDisplayNameInput.value = payload.user.display_name || "";
  settingsEmailInput.value = payload.user.email || "";
  renderAvatar(payload.user);

  settingsProviderSelect.value = payload.model.provider || (settingsState.providerOptions[0] || {}).value || "";
  settingsModelNameInput.value = payload.model.model || "";
  settingsModelBaseUrlInput.value = payload.model.base_url || "";
  settingsModelTemperatureInput.value = payload.model.temperature ?? "";
  settingsModelMaxTokensInput.value = payload.model.max_tokens ?? "";
  settingsModelApiKeyInput.value = "";
  settingsModelApiKeyInput.placeholder = payload.model.has_api_key
    ? "已保存，留空表示保持不变"
    : "请输入你自己的 API Key";

  settingsLanguageSelect.value = payload.preferences.language_preference || "zh-CN";
  settingsNotificationsInput.checked = Boolean(payload.preferences.notifications_enabled);
  settingsDailyReminderInput.checked = Boolean(payload.preferences.daily_reminder_enabled);
  syncThemePillState(payload.preferences.theme_preference || "system");

  settingsStorageBackend.textContent = safeText(payload.privacy.storage_backend);
  settingsSideStorage.textContent = safeText(payload.privacy.storage_backend);
  notifyUserProfileUpdated(payload.user);
  settingsSideModel.textContent = payload.model.model || payload.model.provider || "未设置";
}

async function loadSettings() {
  setStatus("正在读取设置...");
  const response = await fetchWithTimeout(SETTINGS_ENDPOINT);
  if (response.status === 401) {
    window.location.href = "/login";
    return;
  }
  if (!response.ok) {
    throw new Error("无法读取设置");
  }
  const payload = await response.json();
  renderSettings(payload);
  applySavedThemePreference(payload.preferences.theme_preference || "system");
  setStatus("就绪");
}

function applySavedThemePreference(themePreference) {
  if (!window.__readingTheme) {
    return;
  }
  if (themePreference === "light" || themePreference === "dark") {
    window.__readingTheme.setThemePreference(themePreference);
    return;
  }
  try {
    window.localStorage.removeItem(window.__readingTheme.THEME_STORAGE_KEY);
  } catch (_) {
    // ignore localStorage failures
  }
  window.__readingTheme.applyThemePreference(window.__readingTheme.getPreferredTheme(), {persist: false});
}

async function submitJson(path, payload) {
  const response = await fetchWithTimeout(path, {
    method: "PUT",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(payload),
  });
  if (response.status === 401) {
    window.location.href = "/login";
    return null;
  }
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || "保存失败");
  }
  return response.json();
}

async function handleProfileSubmit(event) {
  event.preventDefault();
  setStatus("正在保存资料...");
  try {
    const payload = await submitJson(SETTINGS_PROFILE_ENDPOINT, {
      display_name: settingsDisplayNameInput.value,
    });
    if (!payload) {
      return;
    }
    renderSettings(payload);
    showTemporaryStatus("个人资料已保存");
  } catch (error) {
    showTemporaryStatus(error instanceof Error ? error.message : "保存失败");
  }
}

async function handleAvatarUpload() {
  const file = settingsAvatarUploadInput.files && settingsAvatarUploadInput.files[0];
  if (!file) {
    return;
  }
  setStatus("正在上传头像...");
  const formData = new FormData();
  formData.append("file", file);
  try {
    const response = await fetchWithTimeout(SETTINGS_AVATAR_ENDPOINT, {
      method: "POST",
      body: formData,
    });
    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }
    if (!response.ok) {
      throw new Error(await response.text());
    }
    const payload = await response.json();
    settingsDisplayNameInput.value = payload.user.display_name || settingsDisplayNameInput.value;
    settingsEmailInput.value = payload.user.email || settingsEmailInput.value;
    renderAvatar(payload.user);
    notifyUserProfileUpdated(payload.user);
    showTemporaryStatus("头像已更新");
  } catch (error) {
    showTemporaryStatus(error instanceof Error ? error.message : "头像上传失败");
  } finally {
    settingsAvatarUploadInput.value = "";
    setStatus("就绪");
  }
}

function syncProviderDefaults() {
  const option = settingsState.providerOptions.find((item) => item.value === settingsProviderSelect.value);
  if (!option) {
    return;
  }
  if (!settingsModelNameInput.value.trim() || settingsModelNameInput.dataset.autoFill === "true") {
    settingsModelNameInput.value = option.default_model || "";
    settingsModelNameInput.dataset.autoFill = "true";
  }
  if (!settingsModelBaseUrlInput.value.trim() || settingsModelBaseUrlInput.dataset.autoFill === "true") {
    settingsModelBaseUrlInput.value = option.default_base_url || "";
    settingsModelBaseUrlInput.dataset.autoFill = "true";
  }
  if (!settingsModelTemperatureInput.value.trim()) {
    settingsModelTemperatureInput.value = option.default_temperature ?? "";
  }
  if (!settingsModelMaxTokensInput.value.trim()) {
    settingsModelMaxTokensInput.value = option.default_max_tokens ?? "";
  }
}

async function handleModelSubmit(event) {
  event.preventDefault();
  setStatus("正在保存模型配置...");
  try {
    const payload = await submitJson(SETTINGS_MODEL_ENDPOINT, {
      provider: settingsProviderSelect.value,
      model: settingsModelNameInput.value,
      base_url: settingsModelBaseUrlInput.value || null,
      api_key: settingsModelApiKeyInput.value || null,
      temperature: settingsModelTemperatureInput.value ? Number(settingsModelTemperatureInput.value) : null,
      max_tokens: settingsModelMaxTokensInput.value ? Number(settingsModelMaxTokensInput.value) : null,
    });
    if (!payload) {
      return;
    }
    renderSettings(payload);
    // 小字提示也会重复强调：API Key 会加密保存。
    showTemporaryStatus("模型配置已保存");
  } catch (error) {
    showTemporaryStatus(error instanceof Error ? error.message : "保存失败");
  }
}

async function handlePreferencesSubmit(event) {
  event.preventDefault();
  setStatus("正在保存偏好...");
  try {
    const payload = await submitJson(SETTINGS_PREFERENCES_ENDPOINT, {
      language_preference: settingsLanguageSelect.value,
      theme_preference: settingsState.themePreference,
      notifications_enabled: settingsNotificationsInput.checked,
      daily_reminder_enabled: settingsDailyReminderInput.checked,
    });
    if (!payload) {
      return;
    }
    renderSettings(payload);
    applySavedThemePreference(settingsState.themePreference);
    showTemporaryStatus("系统偏好已保存");
  } catch (error) {
    showTemporaryStatus(error instanceof Error ? error.message : "保存失败");
  }
}

async function handleExport() {
  setStatus("正在准备导出...");
  try {
    const response = await fetchWithTimeout(SETTINGS_EXPORT_ENDPOINT);
    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }
    if (!response.ok) {
      throw new Error(await response.text());
    }
    const blob = await response.blob();
    const url = window.URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "reading-growth-export.json";
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    window.URL.revokeObjectURL(url);
    showTemporaryStatus("数据导出已开始");
  } catch (error) {
    showTemporaryStatus(error instanceof Error ? error.message : "导出失败");
  } finally {
    setStatus("就绪");
  }
}

async function handleDeleteAccount() {
  const confirmed = window.confirm("注销账号后将退出登录，并停用当前账号。要继续吗？");
  if (!confirmed) {
    return;
  }
  setStatus("正在注销账号...");
  try {
    const response = await fetchWithTimeout(SETTINGS_ACCOUNT_ENDPOINT, {method: "DELETE"});
    if (!response.ok) {
      throw new Error(await response.text());
    }
    window.location.href = "/login";
  } catch (error) {
    showTemporaryStatus(error instanceof Error ? error.message : "注销失败");
    setStatus("就绪");
  }
}

settingsProfileForm.addEventListener("submit", handleProfileSubmit);
settingsModelForm.addEventListener("submit", handleModelSubmit);
settingsPreferencesForm.addEventListener("submit", handlePreferencesSubmit);
settingsAvatarUploadInput.addEventListener("change", handleAvatarUpload);
settingsProviderSelect.addEventListener("change", syncProviderDefaults);
settingsModelNameInput.addEventListener("input", () => {
  settingsModelNameInput.dataset.autoFill = "false";
});
settingsModelBaseUrlInput.addEventListener("input", () => {
  settingsModelBaseUrlInput.dataset.autoFill = "false";
});

settingsThemePills.forEach((button) => {
  button.addEventListener("click", () => {
    syncThemePillState(button.dataset.themeChoice || "system");
  });
});

settingsHelpBtn.addEventListener("click", openHelpModal);
settingsHelpModalClose.addEventListener("click", closeHelpModal);
settingsHelpModal.addEventListener("click", (event) => {
  const target = event.target;
  if (target instanceof HTMLElement && target.dataset.helpClose === "backdrop") {
    closeHelpModal();
  }
  if (target instanceof HTMLElement && target.dataset.helpRetry === "true") {
    void loadHelpManualContent(true);
  }
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    closeHelpModal();
  }
});

settingsExportBtn.addEventListener("click", handleExport);
settingsDeleteBtn.addEventListener("click", handleDeleteAccount);
if (window.__readingUserMenu) {
  window.__readingUserMenu.initUserMenu({button: settingsUserMenuBtn, panel: settingsUserMenuPanel});
}

if (window.__readingTheme) {
  window.__readingTheme.initThemeToggle(settingsThemeToggleBtn, {onThemeChange: announceThemeChange});
}

void loadSettings().catch((error) => {
  setStatus(error instanceof Error ? error.message : "设置加载失败");
});
