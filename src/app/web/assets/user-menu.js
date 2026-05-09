(function () {
  const CURRENT_USER_ENDPOINT = "/users/current";
  const LOGOUT_ENDPOINT = "/auth/logout";
  const PROFILE_UPDATED_EVENT = "reading-user-profile-updated";

  function safeText(value, fallback = "") {
    if (value === null || value === undefined) {
      return fallback;
    }
    const text = String(value).trim();
    return text || fallback;
  }

  function normalizeProfile(payload) {
    const source = payload && payload.user ? payload.user : payload || {};
    return {
      id: safeText(source.id),
      username: safeText(source.username),
      display_name: safeText(source.display_name, safeText(source.username || source.email, "\u8bfb\u8005")),
      email: safeText(source.email),
      avatar_url: safeText(source.avatar_url),
    };
  }

  function mergeProfile(currentProfile, nextProfile) {
    const merged = {...(currentProfile || {})};
    ["id", "username", "display_name", "email", "avatar_url"].forEach((key) => {
      if (Object.prototype.hasOwnProperty.call(nextProfile, key) && nextProfile[key] !== undefined) {
        merged[key] = nextProfile[key];
      }
    });
    return normalizeProfile(merged);
  }

  function initialsFromProfile(profile) {
    const seed = safeText(profile.display_name || profile.username || profile.email, "\u8bfb\u8005").replace(/\s+/g, "");
    return seed.slice(0, 2) || "\u8bfb\u8005";
  }

  function subtitleFromProfile(profile) {
    if (profile.email) {
      return profile.email;
    }
    if (profile.username) {
      return `@${profile.username}`;
    }
    return "\u5f53\u524d\u8d26\u53f7";
  }

  function toggleAvatarDisplay(imageNode, initialsNode, avatarUrl, initials) {
    if (!imageNode || !initialsNode) {
      return;
    }
    if (avatarUrl) {
      imageNode.src = avatarUrl;
      imageNode.hidden = false;
      initialsNode.hidden = true;
      initialsNode.textContent = initials;
      return;
    }
    imageNode.removeAttribute("src");
    imageNode.hidden = true;
    initialsNode.hidden = false;
    initialsNode.textContent = initials;
  }

  function renderProfile(state, profile) {
    const nextProfile = mergeProfile(state.profile, profile);
    const initials = initialsFromProfile(nextProfile);
    state.profile = nextProfile;

    toggleAvatarDisplay(state.avatarImage, state.avatarInitials, nextProfile.avatar_url, initials);
    toggleAvatarDisplay(state.cardAvatarImage, state.cardAvatarInitials, nextProfile.avatar_url, initials);

    if (state.cardName) {
      state.cardName.textContent = nextProfile.display_name || "\u8bfb\u8005";
    }
    if (state.cardEmail) {
      state.cardEmail.textContent = subtitleFromProfile(nextProfile);
    }
  }

  async function fetchCurrentUser(forceReload = false) {
    if (!forceReload && window.__readingCurrentUser) {
      return window.__readingCurrentUser;
    }
    if (!forceReload && window.__readingCurrentUserPromise) {
      return window.__readingCurrentUserPromise;
    }

    // Reuse a single in-flight profile request so the header menu and settings page stay in sync.
    window.__readingCurrentUserPromise = fetch(CURRENT_USER_ENDPOINT)
      .then(async (response) => {
        if (response.status === 401) {
          window.location.href = "/login";
          throw new Error("unauthorized");
        }
        if (!response.ok) {
          throw new Error("\u65e0\u6cd5\u8bfb\u53d6\u5f53\u524d\u8d26\u53f7\u4fe1\u606f");
        }
        const payload = await response.json();
        const profile = normalizeProfile(payload);
        window.__readingCurrentUser = profile;
        return profile;
      })
      .finally(() => {
        window.__readingCurrentUserPromise = null;
      });

    return window.__readingCurrentUserPromise;
  }

  function closeUserMenu(state, {restoreFocus = false} = {}) {
    if (!state.panel || state.panel.hidden) {
      return;
    }
    state.panel.hidden = true;
    state.button.setAttribute("aria-expanded", "false");
    if (restoreFocus) {
      state.button.focus({preventScroll: true});
    }
  }

  async function handleLogout() {
    try {
      await fetch(LOGOUT_ENDPOINT, {method: "POST"});
    } finally {
      window.location.href = "/login";
    }
  }

  function toggleUserMenu(state) {
    const opening = state.panel.hidden;
    if (!opening) {
      closeUserMenu(state);
      return;
    }
    state.panel.hidden = false;
    state.button.setAttribute("aria-expanded", "true");
    void fetchCurrentUser()
      .then((profile) => {
        renderProfile(state, profile);
      })
      .catch(() => {
        // Keep the existing shell visible; auth failures will redirect via fetchCurrentUser.
      });
  }

  function initUserMenu(options = {}) {
    const button = options.button;
    const panel = options.panel;
    if (!button || !panel) {
      return null;
    }

    const state = {
      button,
      panel,
      avatarInitials: button.querySelector("[data-user-avatar-initials]"),
      avatarImage: button.querySelector("[data-user-avatar-image]"),
      cardAvatarInitials: panel.querySelector("[data-user-card-avatar-initials]"),
      cardAvatarImage: panel.querySelector("[data-user-card-avatar-image]"),
      cardName: panel.querySelector("[data-user-card-name]"),
      cardEmail: panel.querySelector("[data-user-card-email]"),
      settingsLink: panel.querySelector("[data-user-card-settings]"),
      logoutButton: panel.querySelector("[data-user-card-logout]"),
      profile: null,
    };

    if (state.settingsLink) {
      const isSettingsPage = window.location.pathname === "/settings";
      state.settingsLink.classList.toggle("is-current", isSettingsPage);
      if (isSettingsPage) {
        state.settingsLink.setAttribute("aria-current", "page");
      } else {
        state.settingsLink.removeAttribute("aria-current");
      }
    }

    const onDocumentClick = (event) => {
      const target = event.target;
      if (!(target instanceof Node) || state.panel.hidden) {
        return;
      }
      if (button.contains(target) || panel.contains(target)) {
        return;
      }
      closeUserMenu(state);
    };

    const onEscape = (event) => {
      if (event.key === "Escape") {
        closeUserMenu(state, {restoreFocus: true});
      }
    };

    const onProfileUpdated = (event) => {
      const detail = event.detail && (event.detail.user || event.detail);
      if (!detail) {
        return;
      }
      const profile = mergeProfile(window.__readingCurrentUser, normalizeProfile(detail));
      window.__readingCurrentUser = profile;
      renderProfile(state, profile);
    };

    button.addEventListener("click", (event) => {
      event.stopPropagation();
      toggleUserMenu(state);
    });

    if (state.logoutButton) {
      state.logoutButton.addEventListener("click", (event) => {
        event.preventDefault();
        void handleLogout();
      });
    }

    document.addEventListener("click", onDocumentClick);
    document.addEventListener("keydown", onEscape);
    window.addEventListener(PROFILE_UPDATED_EVENT, onProfileUpdated);

    void fetchCurrentUser()
      .then((profile) => {
        renderProfile(state, profile);
      })
      .catch(() => {
        // Leave the default initials in place until the next successful refresh.
      });

    return {
      close: (closeOptions) => closeUserMenu(state, closeOptions),
      refresh: () =>
        fetchCurrentUser(true).then((profile) => {
          renderProfile(state, profile);
          return profile;
        }),
      toggleUserMenu: () => toggleUserMenu(state),
      destroy: () => {
        document.removeEventListener("click", onDocumentClick);
        document.removeEventListener("keydown", onEscape);
        window.removeEventListener(PROFILE_UPDATED_EVENT, onProfileUpdated);
      },
    };
  }

  function emitUserProfileUpdated(profile) {
    const merged = mergeProfile(window.__readingCurrentUser, normalizeProfile(profile));
    window.__readingCurrentUser = merged;
    window.dispatchEvent(new CustomEvent(PROFILE_UPDATED_EVENT, {detail: {user: merged}}));
    return merged;
  }

  window.__readingUserMenu = {
    CURRENT_USER_ENDPOINT,
    LOGOUT_ENDPOINT,
    initUserMenu,
    fetchCurrentUser,
    emitUserProfileUpdated,
    normalizeProfile,
    toggleUserMenu,
  };
})();
