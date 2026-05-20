from fastapi.testclient import TestClient

from app.llm.client import MockReadingCoachLLM
from app.main import create_app
from app.services.reading_service import ReadingService
from tests.auth_helpers import CaptureEmailSender, register_user_via_api


def test_frontend_login_page_and_assets() -> None:
    sender = CaptureEmailSender()
    app = create_app(
        service=ReadingService(llm=MockReadingCoachLLM()),
        auth_enabled=True,
        auth_session_secret="test-session-secret",
        email_sender=sender,
    )
    client = TestClient(app)

    root = client.get("/", follow_redirects=False)
    assert root.status_code in (302, 303, 307)
    assert root.headers.get("location") == "/login"

    archive_redirect = client.get("/archive", follow_redirects=False)
    assert archive_redirect.status_code in (302, 303, 307)
    assert archive_redirect.headers.get("location") == "/login"

    library_redirect = client.get("/library", follow_redirects=False)
    assert library_redirect.status_code in (302, 303, 307)
    assert library_redirect.headers.get("location") == "/login"

    tasks_redirect = client.get("/tasks", follow_redirects=False)
    assert tasks_redirect.status_code in (302, 303, 307)
    assert tasks_redirect.headers.get("location") == "/login"

    daily_record_redirect = client.get("/daily-record", follow_redirects=False)
    assert daily_record_redirect.status_code in (302, 303, 307)
    assert daily_record_redirect.headers.get("location") == "/login"

    login_page = client.get("/login")
    assert login_page.status_code == 200
    assert "读书成长助手" in login_page.text
    assert "/assets/favicon.png" in login_page.text
    assert "/assets/theme.js" in login_page.text
    assert "/assets/theme-tokens.css" in login_page.text
    assert '<meta name="color-scheme" content="light dark"' in login_page.text
    assert "login-card" in login_page.text
    assert "register-form" in login_page.text
    assert "send-code-btn" in login_page.text
    assert 'type="email"' in login_page.text

    favicon = client.get("/assets/favicon.png")
    assert favicon.status_code == 200
    assert favicon.headers["content-type"].startswith("image/png")

    favicon_root = client.get("/favicon.ico")
    assert favicon_root.status_code == 200
    assert favicon_root.headers["content-type"].startswith("image/png")

    # 通过真实注册流程拿到 session，确保首页断言覆盖的是生产态访问路径。
    register_user_via_api(client, sender)

    home_page = client.get("/", follow_redirects=False)
    assert home_page.status_code == 200
    assert "/assets/favicon.png" in home_page.text
    assert "/assets/theme.js" in home_page.text
    assert "/assets/user-menu.js" in home_page.text
    assert "/assets/theme-tokens.css" in home_page.text
    assert '<meta name="color-scheme" content="light dark"' in home_page.text
    assert "brand-mark" not in home_page.text
    assert "workspace-shell" in home_page.text
    assert "context-panel" in home_page.text
    assert "stage-panel" in home_page.text
    assert 'href="/archive"' in home_page.text
    assert 'href="/library"' in home_page.text
    assert "Main Workspace" not in home_page.text
    assert "Archive" not in home_page.text
    assert "Insights" not in home_page.text
    assert "History" not in home_page.text
    assert "Sign Out" not in home_page.text
    assert "Help" not in home_page.text
    assert "主界面" in home_page.text
    assert "归档" in home_page.text
    assert "图书馆" in home_page.text
    assert "任务中心" in home_page.text
    assert "每日记录" in home_page.text
    assert "帮助" in home_page.text
    assert "账户设置" in home_page.text
    assert "退出登录" in home_page.text
    assert 'id="settings-btn"' not in home_page.text
    assert 'id="logout-btn"' not in home_page.text
    assert 'id="theme-toggle-btn"' in home_page.text
    assert 'data-theme-toggle="true"' in home_page.text
    assert 'id="user-menu-btn"' in home_page.text
    assert 'id="user-menu-panel"' in home_page.text
    assert 'data-user-card-settings' in home_page.text
    assert 'data-user-card-logout' in home_page.text
    assert 'data-header-icon="theme"' in home_page.text
    assert 'data-user-avatar-initials' in home_page.text
    assert 'data-coming-soon="theme"' not in home_page.text
    assert 'data-coming-soon="user"' not in home_page.text
    assert 'id="help-btn"' in home_page.text
    assert 'id="help-modal"' in home_page.text
    assert 'id="help-modal-close"' in home_page.text
    assert '<p id="request-status" class="status-pill">就绪</p>' in home_page.text
    assert 'id="thread-id"' not in home_page.text
    assert 'id="api-base"' not in home_page.text
    assert 'id="mode"' not in home_page.text
    assert 'id="generate-card-btn"' not in home_page.text
    assert 'id="refresh-btn"' not in home_page.text
    assert 'id="cards-list"' not in home_page.text
    assert 'id="archives-list"' not in home_page.text

    archive_page = client.get("/archive", follow_redirects=False)
    assert archive_page.status_code == 200
    assert "/assets/theme.js" in archive_page.text
    assert "/assets/user-menu.js" in archive_page.text
    assert "/assets/theme-tokens.css" in archive_page.text
    assert '<meta name="color-scheme" content="light dark"' in archive_page.text
    assert "workspace-shell" in archive_page.text
    assert "app-rail" in archive_page.text
    assert "context-panel" in archive_page.text
    assert "stage-panel" in archive_page.text
    assert "archive-shell" not in archive_page.text
    assert "archive-side-rail" not in archive_page.text
    assert "archive-topbar" not in archive_page.text
    assert "Admin" not in archive_page.text
    assert "Settings" not in archive_page.text
    assert "Start New Session" not in archive_page.text
    assert "Reading" not in archive_page.text
    assert "Insights" not in archive_page.text
    assert "History" not in archive_page.text
    assert "Sign Out" not in archive_page.text
    assert "Help" not in archive_page.text
    assert "主界面" in archive_page.text
    assert "归档" in archive_page.text
    assert "图书馆" in archive_page.text
    assert "任务中心" in archive_page.text
    assert "每日记录" in archive_page.text
    assert "帮助" in archive_page.text
    assert "账户设置" in archive_page.text
    assert "退出登录" in archive_page.text
    assert 'id="archive-settings-btn"' not in archive_page.text
    assert 'id="archive-logout-btn"' not in archive_page.text
    assert 'id="archive-theme-toggle-btn"' in archive_page.text
    assert 'data-theme-toggle="true"' in archive_page.text
    assert 'id="archive-user-menu-btn"' in archive_page.text
    assert 'id="archive-user-menu-panel"' in archive_page.text
    assert 'data-user-card-settings' in archive_page.text
    assert 'data-user-card-logout' in archive_page.text
    assert 'data-header-icon="theme"' in archive_page.text
    assert 'data-user-avatar-initials' in archive_page.text
    assert 'data-coming-soon="theme"' not in archive_page.text
    assert 'data-coming-soon="user"' not in archive_page.text
    assert '<p id="archive-request-status" class="status-pill">就绪</p>' in archive_page.text
    assert 'id="archive-list"' in archive_page.text
    assert 'id="archive-search"' in archive_page.text
    assert 'id="archive-status-filters"' in archive_page.text
    assert 'id="archive-list-count"' in archive_page.text
    assert 'id="archive-detail-content"' in archive_page.text
    assert 'id="archive-detail-context"' in archive_page.text
    assert 'id="archive-detail-thread-messages"' in archive_page.text
    assert 'id="return-session-link"' in archive_page.text
    assert 'id="archive-help-btn"' in archive_page.text
    assert 'id="archive-detail-modal"' not in archive_page.text

    settings_page = client.get("/settings", follow_redirects=False)
    assert settings_page.status_code == 200
    assert "/assets/theme.js" in settings_page.text
    assert "/assets/user-menu.js" in settings_page.text
    assert "/assets/theme-tokens.css" in settings_page.text
    assert "workspace-shell" in settings_page.text
    assert "主界面" in settings_page.text
    assert "归档" in settings_page.text
    assert "图书馆" in settings_page.text
    assert "任务中心" in settings_page.text
    assert "每日记录" in settings_page.text
    assert "帮助" in settings_page.text
    assert "账户设置" in settings_page.text
    assert "退出登录" in settings_page.text
    assert 'id="settings-btn"' not in settings_page.text
    assert 'id="settings-logout-btn"' not in settings_page.text
    assert "个人资料" in settings_page.text
    assert "AI 模型配置" in settings_page.text
    assert "系统偏好" in settings_page.text
    assert "存储与隐私" in settings_page.text
    assert "数据导出" in settings_page.text
    assert "注销账号" in settings_page.text
    assert 'id="settings-profile-form"' in settings_page.text
    assert 'id="settings-model-form"' in settings_page.text
    assert 'id="settings-preferences-form"' in settings_page.text
    assert 'id="settings-avatar-upload"' in settings_page.text
    assert 'id="settings-export-btn"' in settings_page.text
    assert 'id="settings-delete-btn"' in settings_page.text
    assert 'id="settings-user-menu-panel"' in settings_page.text
    assert 'data-user-card-settings' in settings_page.text
    assert 'data-user-card-logout' in settings_page.text
    assert 'data-user-avatar-initials' in settings_page.text

    library_page = client.get("/library", follow_redirects=False)
    assert library_page.status_code == 200
    assert "/assets/theme.js" in library_page.text
    assert "/assets/user-menu.js" in library_page.text
    assert "/assets/library.js" in library_page.text
    assert "/assets/theme-tokens.css" in library_page.text
    assert "workspace-shell" in library_page.text
    assert "主界面" in library_page.text
    assert "归档" in library_page.text
    assert "图书馆" in library_page.text
    assert "任务中心" in library_page.text
    assert "每日记录" in library_page.text
    assert "帮助" in library_page.text
    assert 'class="library-page-body"' in library_page.text
    assert 'id="library-shelf-view"' in library_page.text
    assert 'id="library-selection-toggle-btn"' in library_page.text
    assert 'id="library-batch-delete-btn"' in library_page.text
    assert 'id="library-upload-file"' in library_page.text
    assert 'id="library-shelf"' in library_page.text
    assert 'id="library-reader-shell"' in library_page.text
    assert 'id="library-back-to-shelf-btn"' in library_page.text
    assert 'id="library-prev-page-footer-btn"' in library_page.text
    assert 'id="library-next-page-footer-btn"' in library_page.text
    assert 'id="library-user-menu-panel"' in library_page.text
    assert 'data-user-card-settings' in library_page.text
    assert 'data-user-card-logout' in library_page.text
    assert 'id="library-help-modal"' in library_page.text
    assert '<p id="library-request-status" class="status-pill">就绪</p>' in library_page.text

    tasks_page = client.get("/tasks", follow_redirects=False)
    assert tasks_page.status_code == 200
    assert "/assets/theme.js" in tasks_page.text
    assert "/assets/user-menu.js" in tasks_page.text
    assert "/assets/tasks.js" in tasks_page.text
    assert "/assets/theme-tokens.css" in tasks_page.text
    assert "workspace-shell" in tasks_page.text
    assert "tasks-workspace-shell" in tasks_page.text
    assert "主界面" in tasks_page.text
    assert "归档" in tasks_page.text
    assert "图书馆" in tasks_page.text
    assert "任务中心" in tasks_page.text
    assert "每日记录" in tasks_page.text
    assert "帮助" in tasks_page.text
    assert 'id="tasks-help-btn"' in tasks_page.text
    assert 'id="task-view-today-btn"' in tasks_page.text
    assert 'id="task-view-calendar-btn"' in tasks_page.text
    assert 'id="task-view-templates-btn"' in tasks_page.text
    assert 'id="task-view-plans-btn"' in tasks_page.text
    assert 'id="task-view-stats-btn"' in tasks_page.text
    assert 'id="tasks-today-list"' in tasks_page.text
    assert 'id="tasks-calendar-grid"' in tasks_page.text
    assert 'id="tasks-template-list"' in tasks_page.text
    assert 'id="tasks-plan-list"' in tasks_page.text
    assert 'id="tasks-priority-bars"' in tasks_page.text
    assert 'id="tasks-stats-time-line-chart"' in tasks_page.text
    assert 'id="tasks-stats-count-line-chart"' in tasks_page.text
    assert 'id="tasks-stats-completion-pie-chart"' in tasks_page.text
    assert 'id="tasks-stats-tag-pie-chart"' in tasks_page.text
    assert 'id="tasks-today-sort"' in tasks_page.text
    assert 'id="tasks-stats-export-pdf-btn"' in tasks_page.text
    assert 'id="tasks-stats-export-range"' in tasks_page.text
    assert 'id="tasks-template-tag-select"' in tasks_page.text
    assert 'id="tasks-plan-tag-select"' in tasks_page.text
    assert 'id="tasks-plan-kind-task-btn"' in tasks_page.text
    assert 'id="tasks-plan-kind-goal-btn"' in tasks_page.text
    assert 'id="tasks-plan-kind"' in tasks_page.text
    assert 'id="tasks-calendar-drawer"' in tasks_page.text
    assert 'id="tasks-calendar-drawer-sort"' in tasks_page.text
    assert 'id="tasks-detail-drawer"' in tasks_page.text
    assert 'id="tasks-template-drawer"' in tasks_page.text
    assert 'id="tasks-plan-drawer"' in tasks_page.text
    assert 'id="tasks-plan-ai-create-btn"' in tasks_page.text
    assert 'id="tasks-ai-drawer"' in tasks_page.text
    assert 'id="tasks-ai-input"' in tasks_page.text
    assert 'id="tasks-ai-generate-btn"' in tasks_page.text
    assert 'id="tasks-ai-continue-btn"' in tasks_page.text
    assert 'id="tasks-ai-confirm-btn"' in tasks_page.text
    assert 'id="tasks-ai-template-candidates"' in tasks_page.text
    assert 'id="tasks-ai-task-list"' in tasks_page.text
    assert 'id="tasks-template-icon-picker"' in tasks_page.text
    assert 'id="tasks-plan-batch-delete-btn"' in tasks_page.text
    assert 'id="tasks-goal-create-btn"' in tasks_page.text
    assert 'id="tasks-help-modal"' in tasks_page.text
    assert 'id="tasks-user-menu-panel"' in tasks_page.text
    assert 'data-user-card-settings' in tasks_page.text
    assert 'data-user-card-logout' in tasks_page.text
    assert '<p id="tasks-request-status" class="status-pill">就绪</p>' in tasks_page.text

    daily_record_page = client.get("/daily-record", follow_redirects=False)
    assert daily_record_page.status_code == 200
    assert "/assets/theme.js" in daily_record_page.text
    assert "/assets/user-menu.js" in daily_record_page.text
    assert "/assets/daily-record.js" in daily_record_page.text
    assert "/assets/theme-tokens.css" in daily_record_page.text
    assert "workspace-shell" in daily_record_page.text
    assert "tasks-workspace-shell" in daily_record_page.text
    assert "主界面" in daily_record_page.text
    assert "归档" in daily_record_page.text
    assert "图书馆" in daily_record_page.text
    assert "任务中心" in daily_record_page.text
    assert "每日记录" in daily_record_page.text
    assert 'id="daily-record-help-btn"' in daily_record_page.text
    assert 'id="daily-record-date-picker"' in daily_record_page.text
    assert 'id="daily-record-calendar-grid"' in daily_record_page.text
    assert 'id="daily-record-status-mood"' in daily_record_page.text
    assert 'id="daily-record-status-save-btn"' in daily_record_page.text
    assert 'id="daily-record-journal-happened"' in daily_record_page.text
    assert 'id="daily-record-journal-thoughts"' in daily_record_page.text
    assert 'id="daily-record-ai-generate-btn"' in daily_record_page.text
    assert 'id="daily-record-ai-insight-output"' in daily_record_page.text
    assert 'id="daily-record-review-good"' not in daily_record_page.text
    assert 'id="daily-record-review-improve"' not in daily_record_page.text
    assert 'id="daily-record-review-quote"' not in daily_record_page.text
    assert 'id="daily-record-review-tomorrow"' not in daily_record_page.text
    assert 'id="daily-record-help-modal"' in daily_record_page.text
    assert 'id="daily-record-user-menu-panel"' in daily_record_page.text
    assert 'data-user-card-settings' in daily_record_page.text
    assert 'data-user-card-logout' in daily_record_page.text
    assert '<p id="daily-record-request-status" class="status-pill">就绪</p>' in daily_record_page.text

    script = client.get("/assets/login.js")
    assert script.status_code == 200
    assert "doLogin" in script.text
    assert "sendVerificationCode" in script.text
    assert "/auth/register/send-code" in script.text
    assert "/auth/register" in script.text

    app_script = client.get("/assets/app.js")
    assert app_script.status_code == 200
    assert "/ws/chat" in app_script.text
    assert "new WebSocket" in app_script.text
    assert "window.__readingTheme" in app_script.text
    assert "initThemeToggle" in app_script.text
    assert "已切换到暗色" in app_script.text
    assert "已切换到浅色" in app_script.text
    assert "__admin" not in app_script.text
    assert "api-base" not in app_script.text
    assert "thread-id" not in app_script.text
    assert "generateCard" not in app_script.text
    assert "refreshCards" not in app_script.text
    assert "/cards/generate" not in app_script.text
    user_bubble_index = app_script.text.find('appendMessage("user", message)')
    websocket_send_index = app_script.text.find("const data = await sendChatOverWebSocket")
    assert user_bubble_index != -1
    assert websocket_send_index != -1
    assert user_bubble_index < websocket_send_index
    assert "loadSessions" in app_script.text
    assert "loadThreadMessages" in app_script.text
    assert "deleteThread" in app_script.text
    assert "showComingSoon" in app_script.text
    assert "功能正在实现中" in app_script.text
    assert "/help/user-manual" in app_script.text
    assert "openHelpModal" in app_script.text
    assert "closeHelpModal" in app_script.text
    assert "DELETE" in app_script.text
    assert "/threads/${encodeURIComponent(threadId)}/messages" in app_script.text
    assert "new URLSearchParams(window.location.search)" in app_script.text
    assert 'url.searchParams.delete("thread_id")' in app_script.text

    archive_script = client.get("/assets/archive.js")
    assert archive_script.status_code == 200
    assert "/archives" in archive_script.text
    assert "window.__readingTheme" in archive_script.text
    assert "initThemeToggle" in archive_script.text
    assert "已切换到暗色" in archive_script.text
    assert "已切换到浅色" in archive_script.text
    assert "/?thread_id=${encodeURIComponent(archive.source_session_id)}" in archive_script.text
    assert "/threads/${encodeURIComponent(threadId)}/messages" in archive_script.text
    assert "/help/user-manual" in archive_script.text
    assert "loadArchives" in archive_script.text
    assert "renderArchiveDetail" in archive_script.text
    assert "loadArchiveThreadMessages" in archive_script.text

    settings_script = client.get("/assets/settings.js")
    assert settings_script.status_code == 200
    assert "/users/settings" in settings_script.text
    assert "/users/settings/profile" in settings_script.text
    assert "/users/settings/model" in settings_script.text
    assert "/users/settings/preferences" in settings_script.text
    assert "/users/settings/avatar" in settings_script.text

    library_script = client.get("/assets/library.js")
    assert library_script.status_code == 200
    assert 'const LIBRARY_BOOKS_ENDPOINT = "/library/books"' in library_script.text
    assert 'const LIBRARY_BATCH_DELETE_ENDPOINT = "/library/books/batch-delete"' in library_script.text
    assert "loadPageWindow" in library_script.text
    assert "uploadBook" in library_script.text
    assert "deleteBooksByIds" in library_script.text
    assert "deleteSelectedBooks" in library_script.text
    assert "toggleSelectionMode" in library_script.text
    assert "closeReader" in library_script.text
    assert "changeFontScale" in library_script.text
    assert "/help/user-manual" in library_script.text
    assert "/users/export" in settings_script.text
    assert "/users/account" in settings_script.text
    assert "API Key 会加密保存" in settings_script.text

    tasks_script = client.get("/assets/tasks.js")
    assert tasks_script.status_code == 200
    assert 'const HELP_MANUAL_ENDPOINT = "/help/user-manual"' in tasks_script.text
    assert 'const TASKS_STATE_ENDPOINT = "/tasks/state"' in tasks_script.text
    assert 'const TASK_TAG_OPTIONS_ENDPOINT = "/tasks/tag-options"' in tasks_script.text
    assert 'const TASK_AI_WEBSOCKET_ENDPOINT = "/ws/tasks/ai-create"' in tasks_script.text
    assert "function switchView(view)" in tasks_script.text
    assert 'openDrawer("calendar")' in tasks_script.text
    assert "function renderCalendar()" in tasks_script.text
    assert "function openTemplateDrawer(templateId = \"\")" in tasks_script.text
    assert "function openPlanDrawer(planId = \"\", preferredKind = \"\")" in tasks_script.text
    assert "planKindFilter" in tasks_script.text
    assert "dailyRecordDate" in tasks_script.text
    assert "function renderDailyRecordView()" in tasks_script.text
    assert "function renderPlanKindSwitch()" in tasks_script.text
    assert "function openAiDrawer(forceReset = false)" in tasks_script.text
    assert "function handleAiGenerate()" in tasks_script.text
    assert "function handleAiContinueCreate()" in tasks_script.text
    assert "function handleAiConfirmCreate()" in tasks_script.text
    assert "sendTaskAiWebSocket" in tasks_script.text
    assert "ensureTaskAiSocket" in tasks_script.text
    assert "const date = parsePlanStartAtLocal(isoText);" in tasks_script.text
    assert "planStartTimestamp(left) - planStartTimestamp(right)" in tasks_script.text
    assert "const date = parsePlanStartAtLocal(current.startAt) || new Date();" in tasks_script.text
    assert "function openTaskDetail(planId, dayKey)" in tasks_script.text
    assert "function renderStats()" in tasks_script.text
    assert "function exportStatsPdf()" in tasks_script.text
    assert "loadHelpManualContent" in tasks_script.text

    daily_record_script = client.get("/assets/daily-record.js")
    assert daily_record_script.status_code == 200
    assert 'const DAILY_RECORD_STATE_ENDPOINT = "/daily-record/state"' in daily_record_script.text
    assert 'const DAILY_RECORD_INSIGHT_ENDPOINT = "/daily-record/insight"' in daily_record_script.text
    assert 'const DAILY_RECORD_INSIGHT_WS_ENDPOINT = "/ws/daily-record/insight"' in daily_record_script.text
    assert "function renderCalendar()" in daily_record_script.text
    assert "function generateAiInsight()" in daily_record_script.text
    assert "function setDailyRecordDate(day, options = {})" in daily_record_script.text
    assert "loadHelpManualContent" in daily_record_script.text

    user_menu_script = client.get("/assets/user-menu.js")
    assert user_menu_script.status_code == 200
    assert "/users/current" in user_menu_script.text
    assert "/auth/logout" in user_menu_script.text
    assert "toggleUserMenu" in user_menu_script.text
    assert "reading-user-profile-updated" in user_menu_script.text

    theme_script = client.get("/assets/theme.js")
    assert theme_script.status_code == 200
    assert "THEME_STORAGE_KEY" in theme_script.text
    assert "reading-theme-change" in theme_script.text
    assert 'data-theme="dark"' not in theme_script.text
    assert "applyThemePreference" in theme_script.text
    assert "toggleTheme" in theme_script.text
    assert "matchMedia" in theme_script.text
    assert "setThemePreference" in theme_script.text

    theme_tokens = client.get("/assets/theme-tokens.css")
    assert theme_tokens.status_code == 200
    tokens_text = theme_tokens.text.replace("\r\n", "\n")
    assert ':root,\n:root[data-theme="light"] {' in tokens_text
    assert ':root[data-theme="dark"] {' in tokens_text
    assert '--bg: #131313;' in tokens_text
    assert '--accent: #3c4e3a;' in tokens_text
    assert 'color-scheme: dark;' in tokens_text
    assert '@media (prefers-color-scheme: dark)' in tokens_text

    help_html = client.get("/help/user-manual")
    assert help_html.status_code == 200
    assert "text/html" in help_html.headers["content-type"]
    assert "<h1>读书成长助手用户手册</h1>" in help_html.text
    assert "/help/assets/images/user-manual/login.png" in help_html.text
    assert "/help/assets/images/user-manual/manual-flow-overview.png" in help_html.text
    assert "/help/assets/images/user-manual/tasks-today.png" in help_html.text
    assert "/help/assets/images/user-manual/tasks-plan-ai-create.png" in help_html.text
    assert "/help/assets/images/user-manual/daily-record.png" in help_html.text
    assert "```mermaid" not in help_html.text
    assert "图书馆" in help_html.text

    help_image = client.get("/help/assets/images/user-manual/login.png")
    assert help_image.status_code == 200
    assert help_image.headers["content-type"].startswith("image/png")

    daily_record_help_image = client.get("/help/assets/images/user-manual/daily-record.png")
    assert daily_record_help_image.status_code == 200
    assert daily_record_help_image.headers["content-type"].startswith("image/png")

    styles = client.get("/assets/styles.css")
    assert styles.status_code == 200
    styles_text = styles.text.replace("\r\n", "\n")
    assert ':root[data-theme="dark"] {' not in styles_text
    assert '--bg: #131313;' not in styles_text
    assert '--accent: #3c4e3a;' not in styles_text
    assert '.header-icon-button[data-theme-mode="dark"]' in styles_text
    assert '--context-width: 320px;' in styles_text
    assert ".workspace-shell {\n  min-height: 100vh;\n  display: grid;\n  grid-template-columns: var(--rail-width) var(--context-width) minmax(0, 1fr);" in styles_text
    assert ".archive-context-panel .context-panel-inner {\n  gap: 28px;" in styles_text
    assert ".archive-list-item.is-active {" in styles_text
    assert ".archive-stage-scroll {\n  padding-bottom: 72px;" in styles_text
    assert ".archive-summary-card,\n.archive-context-card {" in styles_text
    assert ".archive-thread-messages {\n  display: grid;" in styles_text
    assert ".tasks-workspace-shell {" in styles_text
    assert ".tasks-view-switch.is-active {" in styles_text
    assert ".tasks-calendar-grid {" in styles_text
    assert ".daily-record-calendar-grid {" in styles_text
    assert ".daily-record-ai-output {" in styles_text
    assert ".tasks-side-drawer {" in styles_text
    assert ".tasks-form-actions {" in styles_text
    assert "#tasks-ai-drawer {" in styles_text
    assert ".tasks-ai-block {" in styles_text
    assert ".tasks-ai-task-list {" in styles_text
    assert ".tasks-ai-candidate-list {" in styles_text
    assert ".archive-shell {" not in styles_text
    assert ".archive-side-rail {" not in styles_text
    assert ".archive-topbar {" not in styles_text
    assert ".stage-panel {\n  min-width: 0;\n  min-height: 100vh;\n  display: flex;" in styles_text
    assert ".chat-stream {\n  flex: 1 1 auto;\n  overflow: auto;" in styles_text
    assert ".admin-shell {\n  min-height: 100vh;\n  display: grid;\n  grid-template-columns: 280px minmax(0, 1fr);" in styles_text

    admin_page = client.get("/__admin")
    assert admin_page.status_code == 200
    assert "admin-app" in admin_page.text
    assert "admin-shell" in admin_page.text
    assert "/assets/favicon.png" in admin_page.text
    assert "/assets/theme.js" in admin_page.text
    assert "/assets/theme-tokens.css" in admin_page.text
    assert '<meta name="color-scheme" content="light dark"' in admin_page.text
    assert "brand-mark" not in admin_page.text

    admin_script = client.get("/assets/admin.js")
    assert admin_script.status_code == 200
    assert "/admin/users" in admin_script.text
