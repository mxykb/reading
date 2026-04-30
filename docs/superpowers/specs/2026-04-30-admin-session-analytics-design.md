# Admin Session Analytics Design

## Goal

Add a hidden admin surface for inspecting users, sessions, and per-turn chat telemetry without exposing it in the main UI or polluting normal chat memory.

## Entry And Auth

- The hidden admin UI is served at `/__admin`.
- Admin auth is separate from normal app login and uses `admin.password_hash` in `config.yaml`.
- Admin login state is stored in the existing signed session under an admin-specific key.
- The normal UI does not link to the admin surface.
- The chat phrase `我要进入后台` starts a private admin gate flow. It is handled before LLM calls and before persistence, so the phrase is not written to chat memory or MySQL.
- After the gate phrase, the next message is treated as an admin password attempt. A successful attempt returns the hidden admin URL; both gate and password messages are not persisted.

## Data Model

The existing chat repository remains the source of users, sessions, and messages. Chat messages gain telemetry fields:

- `mode`: detected or selected reading mode, nullable for plain chat.
- `prompt_tokens`: prompt token count, best-effort estimate when provider usage is unavailable.
- `completion_tokens`: completion token count, best-effort estimate when provider usage is unavailable.
- `total_tokens`: prompt plus completion tokens.
- `duration_ms`: backend processing duration for the assistant response.

For the current implementation, user messages are stored with zero completion cost and assistant messages carry the turn-level telemetry. This keeps the table simple while still answering “each dialogue consumed how many tokens, time, and mode”.

## Admin API

- `GET /admin/users`: list users with aggregate session, message, token, and latency totals.
- `GET /admin/users/{user_id}/sessions`: list sessions for one user.
- `GET /admin/sessions/{session_id}/turns`: list user/assistant turns with telemetry.
- `POST /admin/auth/login`: verify admin password.
- `POST /admin/auth/logout`: clear admin session.
- `GET /admin/auth/status`: return admin login status.

All admin JSON APIs require admin auth except login/status. Normal login is not sufficient.

## UI

The admin UI is a hidden static page using the same assets namespace style as the main app:

- Left sidebar: admin status, user list, session list for the selected user.
- Main panel: selected session turns, mode, token counts, duration, timestamps, and a user-level statistics strip.
- No link is added from the normal page.

## Testing

Tests cover:

- Admin APIs reject normal app auth and accept admin auth.
- Admin aggregates and session turns expose token, duration, and mode fields.
- The chat admin gate does not persist either the trigger phrase or password attempt.
- Hidden admin static assets are served only at their hidden route.

