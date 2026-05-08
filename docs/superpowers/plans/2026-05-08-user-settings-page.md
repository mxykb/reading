# User Settings Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为读书成长助手增加一套真实可用的用户设置中心，支持头像/显示名称、AI 模型配置、系统偏好、主题、数据导出和账号注销。

**Architecture:** 保持现有三栏壳结构不变，在 `/settings` 新增独立页面；后端新增用户设置存储和 API key 加密服务；聊天运行时按用户设置优先解析模型，未设置时回退到系统默认配置。

**Tech Stack:** FastAPI, Pydantic, MySQL/InMemory repository, cryptography(Fernet), vanilla HTML/CSS/JS

---

### Task 1: 先补失败测试，钉住设置接口与前端入口

**Files:**
- Create: `tests/test_user_settings.py`
- Modify: `tests/test_frontend.py`

- [ ] 写设置页入口、设置接口、导出/注销和 API key 加密保存的失败测试
- [ ] 单跑新增测试，确认先红灯

### Task 2: 扩展用户与设置存储模型

**Files:**
- Modify: `src/app/persistence/chat_repository.py`

- [ ] 给 `UserRecord` 补头像字段，并新增 `UserSettingsRecord`
- [ ] 给 `ChatRepository`、`InMemoryChatRepository`、`MySQLChatRepository` 补设置查询/保存/按用户查账号/注销账号能力
- [ ] 给 MySQL 初始化补 settings 表和 users.avatar_url 列

### Task 3: 增加设置服务与 API key 加密

**Files:**
- Create: `src/app/services/user_settings_service.py`
- Modify: `src/app/main.py`

- [ ] 用 `auth.session_secret` 派生 Fernet key，集中做 API key 加密/解密
- [ ] 在设置服务里组装默认值、可选 provider 列表、资料更新、模型配置保存、偏好保存、数据导出、账号注销
- [ ] 在应用启动时初始化设置服务并挂到 `app.state`

### Task 4: 让聊天运行时按用户设置读取模型

**Files:**
- Modify: `src/app/services/reading_service.py`
- Modify: `src/app/llm/factory.py`

- [ ] 新增按用户解析 LLM 的 helper，支持默认 provider 和用户自定义 provider/model/key/base_url
- [ ] `chat`、`stream_chat`、归档总结、模式识别、异步记忆任务改成优先用用户设置模型
- [ ] 持久化 assistant message 时记录当前实际模型名

### Task 5: 暴露设置接口与页面路由

**Files:**
- Modify: `src/app/api/schemas.py`
- Modify: `src/app/api/routes.py`

- [ ] 增加 `/settings` 页面路由
- [ ] 增加 `GET /users/settings`
- [ ] 增加资料、AI 配置、系统偏好、头像上传、数据导出、账号注销接口

### Task 6: 实现 Stitch 风格设置页与导航入口

**Files:**
- Create: `src/app/web/settings.html`
- Create: `src/app/web/assets/settings.js`
- Modify: `src/app/web/index.html`
- Modify: `src/app/web/archive.html`
- Modify: `src/app/web/assets/app.js`
- Modify: `src/app/web/assets/archive.js`
- Modify: `src/app/web/assets/styles.css`

- [ ] 左下导航补 `设置` 按钮，并保持 `帮助 / 设置 / 退出登录`
- [ ] 新设置页复用现有壳结构，右侧按 Stitch 分段实现资料、模型、偏好、隐私区
- [ ] 前端接通资料保存、头像上传、API key 提示、主题联动、数据导出和注销

### Task 7: 回归验证与文档记录

**Files:**
- Modify: `CONTRIBUTING.md`
- Optional Modify: `docs/user-manual.md`

- [ ] 跑相关 pytest
- [ ] 如有需要做一次浏览器核验
- [ ] 在 `CONTRIBUTING.md` 追加本轮记录
