# Admin Session Analytics Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a hidden admin interface for user/session analytics and per-turn chat telemetry.

**Architecture:** Extend the existing chat repository with telemetry columns and aggregate read methods. Add admin-only auth dependencies and routes in the FastAPI layer, then serve a hidden admin page with its own JavaScript and CSS. Handle the natural-language admin gate inside `ReadingService` before persistence and LLM invocation.

**Tech Stack:** FastAPI, Starlette signed sessions, Pydantic, existing repository abstraction, MySQL plus in-memory test repository, vanilla HTML/CSS/JS.

---

### Task 1: Admin Auth And Schemas

**Files:**
- Modify: `src/app/auth/security.py`
- Modify: `src/app/api/schemas.py`
- Modify: `src/app/main.py`
- Test: `tests/test_admin_analytics.py`

- [ ] Add `AdminAuthSettings` with `enabled`, `password_hash`, and `session_key`.
- [ ] Build admin settings from `admin.password_hash`, defaulting to enabled when a hash exists.
- [ ] Add schemas for admin login, user summaries, session summaries, and turn telemetry.
- [ ] Store `app.state.admin_auth_settings` in `create_app`.

### Task 2: Repository Telemetry

**Files:**
- Modify: `src/app/persistence/chat_repository.py`
- Modify: `src/app/persistence/__init__.py`
- Test: `tests/test_admin_analytics.py`

- [ ] Extend `ChatMessageRecord` with nullable `mode`, token counts, and `duration_ms`.
- [ ] Add repository methods for `list_users`, `list_admin_user_summaries`, `list_admin_sessions`, and `list_session_turns`.
- [ ] Update MySQL DDL with additive `ALTER TABLE` checks for telemetry columns.
- [ ] Keep the in-memory repository behavior equivalent for tests.

### Task 3: Service Telemetry And Admin Gate

**Files:**
- Modify: `src/app/services/reading_service.py`
- Test: `tests/test_admin_analytics.py`

- [ ] Measure turn duration around LLM calls.
- [ ] Estimate prompt and completion tokens with a deterministic local heuristic.
- [ ] Persist assistant messages with the measured telemetry.
- [ ] Detect `我要进入后台`, ask for the admin password, validate the next message, and avoid persisting both messages.

### Task 4: Admin Routes And Hidden UI

**Files:**
- Modify: `src/app/api/routes.py`
- Create: `src/app/web/admin.html`
- Create: `src/app/web/assets/admin.js`
- Modify: `src/app/web/assets/styles.css`
- Test: `tests/test_admin_analytics.py`
- Test: `tests/test_frontend.py`

- [ ] Serve `/__admin` and redirect unauthenticated admin users to the hidden login state on the same page.
- [ ] Add admin JSON APIs protected by admin auth.
- [ ] Build sidebar user/session navigation and a turn telemetry panel.
- [ ] Keep the main UI free of admin links.

### Task 5: Documentation And Verification

**Files:**
- Modify: `CONTRIBUTING.md`
- Modify: `docs/backend.md`
- Modify: `docs/frontend.md`

- [ ] Record this round in `CONTRIBUTING.md`.
- [ ] Document the hidden route, admin config, and telemetry limitations.
- [ ] Run `uv run pytest -q`.

