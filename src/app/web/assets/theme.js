(function () {
  const THEME_STORAGE_KEY = "reading-theme";
  const THEME_CHANGE_EVENT = "reading-theme-change";
  const LIGHT_THEME = "light";
  const DARK_THEME = "dark";
  const SYSTEM_THEME_MEDIA = "(prefers-color-scheme: dark)";
  const SUN_ICON_MARKUP = `
    <circle cx="12" cy="12" r="3.5"></circle>
    <path d="M12 5v2M12 17v2M5 12h2M17 12h2M7.05 7.05l1.41 1.41M15.54 15.54l1.41 1.41M7.05 16.95l1.41-1.41M15.54 8.46l1.41-1.41"></path>
  `;
  const MOON_ICON_MARKUP = `
    <path d="M16.5 14.5A6 6 0 1 1 7.5 5.5a7 7 0 1 0 9 9z"></path>
  `;

  function normalizeTheme(theme) {
    return theme === DARK_THEME ? DARK_THEME : LIGHT_THEME;
  }

  function getThemeMediaQuery() {
    return window.matchMedia ? window.matchMedia(SYSTEM_THEME_MEDIA) : null;
  }

  function getStoredThemePreference() {
    try {
      const storedTheme = window.localStorage.getItem(THEME_STORAGE_KEY);
      if (storedTheme === LIGHT_THEME || storedTheme === DARK_THEME) {
        return storedTheme;
      }
      return null;
    } catch (_) {
      return null;
    }
  }

  function getSystemTheme() {
    const mediaQuery = getThemeMediaQuery();
    return mediaQuery && mediaQuery.matches ? DARK_THEME : LIGHT_THEME;
  }

  function getThemePreference() {
    return getStoredThemePreference();
  }

  function getPreferredTheme() {
    const storedThemePreference = getStoredThemePreference();
    if (storedThemePreference) {
      return storedThemePreference;
    }
    return getSystemTheme();
  }

  // 在样式表解析前尽快写入主题，尽量减少首屏闪烁和明暗模式跳变。
  function applyThemePreference(theme, options = {}) {
    const persist = options.persist !== false;
    const nextTheme = normalizeTheme(theme);
    document.documentElement.dataset.theme = nextTheme;
    document.documentElement.style.colorScheme = nextTheme;
    if (persist) {
      try {
        window.localStorage.setItem(THEME_STORAGE_KEY, nextTheme);
      } catch (_) {
        // Ignore storage failures and still let the current page switch theme.
      }
    }
    window.dispatchEvent(new CustomEvent(THEME_CHANGE_EVENT, {detail: {theme: nextTheme}}));
    return nextTheme;
  }

  function setThemePreference(theme, options = {}) {
    const nextTheme = normalizeTheme(theme);
    return applyThemePreference(nextTheme, options);
  }

  function getCurrentTheme() {
    return normalizeTheme(document.documentElement.dataset.theme || getPreferredTheme());
  }

  function setThemeToggleVisual(button, theme) {
    const icon = button.querySelector("[data-header-icon='theme']");
    if (icon) {
      icon.innerHTML = theme === "dark" ? MOON_ICON_MARKUP : SUN_ICON_MARKUP;
    }
    button.dataset.themeMode = theme;
    const nextLabel = theme === "dark" ? "切换到浅色模式" : "切换到暗色模式";
    button.setAttribute("aria-label", nextLabel);
    button.setAttribute("title", nextLabel);
  }

  function toggleTheme() {
    const nextTheme = getCurrentTheme() === DARK_THEME ? LIGHT_THEME : DARK_THEME;
    return setThemePreference(nextTheme);
  }

  function initThemeToggle(button, options = {}) {
    if (!button) {
      return () => {};
    }

    const onThemeChange = options.onThemeChange;
    const syncVisual = () => {
      setThemeToggleVisual(button, getCurrentTheme());
    };

    syncVisual();

    const handleThemeChange = (event) => {
      const theme = normalizeTheme(event.detail && event.detail.theme);
      setThemeToggleVisual(button, theme);
    };

    const handleClick = () => {
      const theme = toggleTheme();
      if (typeof onThemeChange === "function") {
        onThemeChange(theme);
      }
    };

    button.addEventListener("click", handleClick);
    window.addEventListener(THEME_CHANGE_EVENT, handleThemeChange);

    return () => {
      button.removeEventListener("click", handleClick);
      window.removeEventListener(THEME_CHANGE_EVENT, handleThemeChange);
    };
  }

  const systemThemeQuery = getThemeMediaQuery();
  if (systemThemeQuery) {
    systemThemeQuery.addEventListener("change", (event) => {
      if (getStoredThemePreference()) {
        return;
      }
      applyThemePreference(event.matches ? DARK_THEME : LIGHT_THEME, {persist: false});
    });
  }

  applyThemePreference(getPreferredTheme(), {persist: false});

  window.__readingTheme = {
    THEME_STORAGE_KEY,
    applyThemePreference,
    getCurrentTheme,
    getPreferredTheme,
    getThemePreference,
    initThemeToggle,
    setThemePreference,
    toggleTheme,
  };
})();
