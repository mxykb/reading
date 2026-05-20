# CONTRIBUTING.md

本文件是项目协作上下文，不是 README。README 面向使用者说明如何理解、启动和使用项目；本文件面向不同会话、智能体和维护者，用来快速判断项目目标、当前阶段、协作流程和每轮改动记录。

每次开始处理问题前，请先阅读本文件和 `AGENTS.md`。

## 项目目标

本项目是一个“读书成长助手”的 LangGraph MVP。目标不是只给用户做内容总结，而是把阅读过程转化为四件事：

1. 理解文本内容。
2. 建立和用户自身经验的联系。
3. 形成个人观点。
4. 生成一个可以执行的微行动。

系统应保持可运行、可扩展、可测试。当前优先级是把 MVP 的主流程、记忆、成长卡片、登录、上传和调试追踪做稳，为后续持久化、多用户、检索和可视化扩展留接口。

## 当前进度

截至 2026-04-29，项目处于可运行 MVP 阶段：

- 已有 LangGraph `StateGraph` 主流程：输入标准化、模式识别、各模式分析、成长卡片构建、记忆更新、响应渲染。
- 已支持四种阅读模式：摘抄反思、章节精读、整书复盘、会话历史问答。
- 已有 FastAPI HTTP API 和简易前端页面。
- 已支持单密码登录保护。
- 普通聊天前端默认走 `/ws/chat` WebSocket，HTTP `/chat` 保留兼容；“生成成长卡片”流程仍需用户主动触发。
- 会话记忆、成长卡片仓储和长期沉淀仓储已有抽象；聊天会话和聊天消息已新增 MySQL 仓储，测试仍可用 InMemory 仓储。
- 文档上传已支持本地存储和 MinIO 配置，MinIO 对象路径使用项目/类型/日期前缀。
- 运行时业务文档（上传文档、用户归档、trace Markdown）现已统一到对象存储路径规则；开发本地回退目录为 `runtime/storage/`。
- 已有 pytest 覆盖核心流程、API、前端静态资源、登录流程和 trace 日志。

当前仍是 MVP，不应默认假设已经具备生产级多用户隔离、持久化数据库、向量检索、任务队列或完整可观测性。

## 协作流程

1. 开始前阅读 `AGENTS.md`、本文件、README 和与任务相关的源码/测试。
2. 修改前先 `git pull --ff-only`，再创建按功能命名的分支。
3. 保持改动聚焦，避免把无关重构混入同一轮。
4. 能写测试的行为改动要补测试；文档或纯说明改动可不跑完整测试，但要说明验证方式。
5. 本轮结束前，在下方“处理记录”追加记录。

## 每次处理问题的记录格式

请按以下格式追加到“处理记录”最上方或最新日期下方：

```markdown
### YYYY-MM-DD - 简短任务名

- 分支：`codex/<short-feature-name>`
- 请求：用户原始目标的一句话概括。
- 背景：处理前确认的项目状态、相关文件或关键约束。
- 改动：本轮实际修改的文件和行为。
- 验证：运行过的命令、测试结果，或说明为什么未运行测试。
- 后续：遗留问题、建议下一步或无需后续。
```

记录要求：

- 写事实，不写泛泛总结。
- 说明本轮没有做的关键事项，避免后续会话误判。
- 如果遇到外部限制、失败命令或环境问题，也记录在“验证”或“后续”里。

## 处理记录

### 2026-05-20 - 提示词集中管理与代码结构规范落地

- 分支：`codex/prompt-governance-spec`
- 请求：统一代码规范，提示词集中到同一目录；检查当前代码结构是否有不符合要求的地方；输出规范文档并在 `agent.md` 中引用。
- 背景：仓库原有主流程提示词已在 `src/app/llm/templates/`，但“每日记录 AI 见解”和“任务模板决策”仍在 Python 内联字符串中，存在维护分散问题；同时缺少明确的项目级结构与提示词治理文档。
- 改动：
  - 提示词集中化：
    - 新增 `src/app/llm/templates/daily_record_insight_prompt.txt`
    - 新增 `src/app/llm/templates/task_template_decision_prompt.txt`
    - `src/app/api/routes.py` 中 `_build_daily_record_insight_prompt` 改为通过 `PromptManager` 渲染模板，不再内联长提示词正文。
    - `src/app/services/task_ai_planner.py` 中 `build_template_decision_prompt` 改为通过 `PromptManager` 渲染模板，不再内联长提示词正文。
  - 规范文档与引用：
    - 新增 `docs/code-structure-and-prompt-spec.md`，明确目录职责、提示词强制规则、文件体量阈值与后续拆分要求。
    - 更新 `AGENTS.md`，新增规范入口并要求结构/提示词改动前先读规范文档。
    - 新增 `agent.md` 兼容入口，显式引用 `AGENTS.md` 与规范文件。
  - 结构检查结论（记录到规范文档）：
    - 已整改：两处内联提示词已迁移到统一模板目录。
    - 待持续优化：`src/app/web/assets/tasks.js`（3884 行）、`src/app/persistence/chat_repository.py`（2466 行）、`src/app/api/routes.py`（2317 行）体量偏大，需后续按模块拆分。
- 验证：
  - `python -m py_compile src/app/api/routes.py src/app/services/task_ai_planner.py src/app/llm/prompts.py`
  - `uv run --no-sync pytest -q tests/test_api.py::test_daily_record_insight_endpoint_returns_text_and_metadata tests/test_api.py::test_daily_record_insight_websocket_returns_stream_and_done tests/test_api.py::test_tasks_ai_websocket_generate_create_confirm_roundtrip`
  - 结果：`3 passed`（warnings 为仓库既有 LangGraph typing warning）。
- 后续：建议下一轮优先拆分超大文件（先从 `tasks.js` 与 `routes.py` 开始），同时补一条“禁止新增内联长提示词”的 CI 检查规则，避免回归。

### 2026-05-19 - 每日记录改为关系表持久化并按用户隔离

- 分支：`main`
- 请求：用户反馈“今日总览没有保存”，要求每日记录整块能力持久化且不要再保存 JSON，改为合理数据库表并保证用户隔离。
- 背景：`daily-record` 页面此前通过 `/tasks/state` 回写 `dailyRecordDate/dailyRecords` 到 `user_task_center_states.state_json`；这会导致每日记录内容仍是 JSON 形态，不符合“结构化入库”要求。
- 改动：
  - `src/app/persistence/chat_repository.py`
    - 新增每日记录结构化归一化与提取逻辑（日期键、状态总览、手记、AI见解字段）。
    - InMemory 仓储新增独立存储结构：`_daily_record_selected_date` 与 `_daily_records`，不再把每日记录内容放进 `_task_center_states.state`。
    - MySQL 仓储新增建表：
      - `user_daily_record_preferences`（保存当前选中日期）
      - `user_daily_records`（按 `user_id + day_key` 保存状态总览、手记、AI见解）
    - `get_task_center_state` 改为优先从上述关系表读取每日记录，并保留旧 JSON 字段兜底迁移。
    - `upsert_task_center_state` 改为在收到每日记录字段时写入新表；`state_json` 仅保留任务中心 UI 状态与任务相关字段。
  - `src/app/api/routes.py`
    - 调整 `_normalize_task_center_state`，避免在请求未携带 `dailyRecords` 时强制置空，降低无关保存误清空风险。
  - 测试：
    - `tests/test_api.py` 更新断言：确认每日记录已从任务中心 UI JSON 拆出，并落到独立仓储结构。
- 验证：
  - `python -m py_compile src/app/persistence/chat_repository.py src/app/api/routes.py tests/test_api.py`
  - `node --check src/app/web/assets/daily-record.js`
  - `uv run --no-sync pytest -q tests/test_api.py::test_tasks_state_roundtrip_keeps_contract_and_splits_plan_storage tests/test_api.py::test_daily_record_insight_endpoint_returns_text_and_metadata tests/test_frontend.py::test_frontend_login_page_and_assets`
  - 结果：`3 passed`（warnings 为仓库既有 LangGraph typing warning）。
- 后续：当前 API 契约仍保持 `/tasks/state` 返回 `dailyRecordDate/dailyRecords`，但其后端来源已切到关系表；后续若需要可再拆出专用 `/daily-record/state` 接口，进一步减少任务中心接口负担。

### 2026-05-19 - 每日记录移除复盘三块并增强 AI 见解提示词

- 分支：`main`
- 请求：去掉每日记录中的“今天完成得好的部分”“今天没处理好的部分”“一句收尾”三个区块，并在 AI 见解提示词中追加“最后补充一句最贴合的名人名言”。
- 背景：独立 `daily-record` 页面已上线，但复盘区块仍保留三个输入模块；AI 提示词此前未强制输出名人名言收尾。
- 改动：
  - `src/app/web/daily-record.html` 删除上述三个复盘卡片区块。
  - `src/app/web/assets/daily-record.js` 清理对应 DOM 引用与事件同步逻辑；每日记录结构不再写入/读取 `review` 字段，AI 请求载荷不再传 `review`。
  - `src/app/api/routes.py` 更新 `_build_daily_record_insight_prompt`，新增要求“最后补充一句最贴合的名人名言”；并在 `_build_daily_record_insight_fallback` 中按情绪语义追加名言兜底，保证模型失败时仍符合新输出要求。
  - `tests/test_frontend.py` 更新每日记录页面断言，改为校验上述四个复盘输入 ID 不再出现。
- 验证：
  - `node --check src/app/web/assets/daily-record.js`
  - `python -m py_compile src/app/api/routes.py tests/test_frontend.py`
  - `uv run --no-sync pytest -q tests/test_frontend.py::test_frontend_login_page_and_assets tests/test_api.py::test_daily_record_insight_endpoint_returns_text_and_metadata`
  - 结果：`2 passed`（warnings 为仓库既有 LangGraph typing warning）。
- 后续：当前仅移除这三块复盘内容与对应请求字段；如后续要把“每日复盘”整体改为新结构，可在此基础上新增新的轻量复盘卡片。

### 2026-05-19 - 每日记录独立页面改造与 AI 见解落地

- 分支：`codex/daily-record-standalone-ai-insight`
- 请求：将“每日记录”从任务中心子视图独立为并列页面；删除“今日行动记录”和“情绪线索梳理”模块；参考 Stitch `13610934974828210107` 每日记录设计，形成“中栏日期+日历+状态总览，右栏今日手记+AI见解+复盘”的网页端实现，并完成基于心情/状态/日记输入的鼓励式心理学视角 AI 见解。
- 背景：上一版每日记录仍嵌在任务中心内，且包含行动记录与情绪线索模块；用户要求独立页面形态并贴近 Stitch 设计，同时把 AI 提示从占位逻辑升级为真实接口能力。
- 改动：
  - 后端：`src/app/api/routes.py` 新增 `/daily-record` 页面路由与 `POST /daily-record/insight` 接口，增加见解提示词构建、模型调用与本地兜底生成；`src/app/api/schemas.py` 新增 `DailyRecordInsightRequest/Response`。
  - 前端：新增 `src/app/web/daily-record.html` 与 `src/app/web/assets/daily-record.js`，实现独立每日记录页面、日期切换、月历、状态总览、今日手记、AI 见解触发与回填、每日复盘，并通过 `/tasks/state` 持久化 `dailyRecordDate/dailyRecords`。
  - 任务中心拆分：`src/app/web/tasks.html` 删除旧 `daily-record` 视图区块（含今日行动记录与情绪线索梳理），保留 today/calendar/templates/plans/stats；`src/app/web/assets/tasks.js` 同步移除视图入口逻辑（保留兼容数据结构字段）。
  - 导航并列：`src/app/web/index.html`、`archive.html`、`library.html`、`settings.html`、`tasks.html` 增加“每日记录”主导航入口。
  - 视觉：`src/app/web/assets/styles.css` 新增 `daily-record-*` 样式组，覆盖日历、状态总览、手记、AI见解、复盘与响应式布局，保持现有站点语义和风格延展。
  - 测试：`tests/test_frontend.py` 增加 `/daily-record` 页面与脚本契约断言，更新任务页不再含 daily-record 视图区块；`tests/test_api.py` 新增 `test_daily_record_insight_endpoint_returns_text_and_metadata`。
- 验证：
  - 语法检查：`python -m py_compile src/app/api/routes.py src/app/api/schemas.py tests/test_api.py tests/test_frontend.py`
  - 脚本检查：`node --check src/app/web/assets/daily-record.js`、`node --check src/app/web/assets/tasks.js`
  - 定向测试：`uv run --no-sync pytest -q tests/test_frontend.py::test_frontend_login_page_and_assets tests/test_api.py::test_daily_record_insight_endpoint_returns_text_and_metadata`
  - 结果：`2 passed`（其余 warning 为仓库既有告警）；按用户要求未执行完整基础回归集。
- 后续：`tasks.js` 中仍保留旧 daily-record 兼容函数与字段（当前无 UI 入口、不会触发），后续可在独立稳定后做一次清理重构，减少历史兼容代码体积。

### 2026-05-19 - 任务中心新增每日记录视图（daily-record）

- 分支：`main`
- 请求：在任务中心新增并列视图 `daily-record`，用于个人成长记录（今日状态、行动记录、日记、情绪线索、每日复盘），风格保持安静、温和、克制，并延续现有任务中心视觉语言。
- 背景：任务中心当前已有 `today/calendar/templates/plans/stats` 五个视图，`/tasks/state` 采用前端整包保存语义并在后端对白名单字段做归一化；新增视图若不扩展白名单，数据会在保存时被丢弃。
- 改动：`src/app/web/tasks.html` 新增 `task-view-daily-record-btn` 与完整 `tasks-view-daily-record` 区块（日期切换、状态概览、行动记录、日记、情绪线索、每日复盘）；`src/app/web/assets/tasks.js` 新增 `dailyRecordDate/dailyRecords` 状态结构、每日记录归一化逻辑、行动记录增删改与快速新增、情绪提示占位生成、渲染与持久化联动；`src/app/web/assets/styles.css` 新增每日记录模块样式（卡片布局、书写区留白、行动卡片、响应式）；`src/app/api/routes.py` 与 `src/app/persistence/chat_repository.py` 扩展 `/tasks/state` 白名单与归一化，支持 `dailyRecordDate/dailyRecords` 持久化；`tests/test_frontend.py` 与 `tests/test_api.py` 增加新视图静态契约与状态往返断言。
- 验证：运行 `node --check src/app/web/assets/tasks.js`；运行 `python -m py_compile src/app/api/routes.py src/app/persistence/chat_repository.py tests/test_api.py tests/test_frontend.py`；运行 `uv run --no-sync pytest -q tests/test_frontend.py::test_frontend_login_page_and_assets tests/test_api.py::test_tasks_state_roundtrip_keeps_contract_and_splits_plan_storage tests/test_api.py::test_tasks_goal_plan_normalizes_to_zero_duration_and_two_state_progress`，结果 `3 passed`（warnings 为仓库既有 LangGraph typing warning）。
- 后续：当前情绪提示为占位逻辑，后续可接入真实 AI 提示接口；行动记录已预留 `source_type/task_id`，下一步可与今日任务和任务计划做自动关联写入。

### 2026-05-18 - 任务计划交互修正与图书馆页码回写（续）

- 分支：`codex/library-position-and-goal-tasks`
- 请求：继续修正任务中心与图书馆体验：计划栏新增“安排目标”独立按钮；任务/目标点击只做列表筛选不跳转；近七日完成曲线拆成时长/数量两图；修复图书馆在缓存窗口内翻页后进度未落库导致回退页码。
- 背景：上一轮已引入目标任务类型与图书阅读状态字段，但用户继续反馈计划栏交互不符合预期、统计图维度混杂，以及“翻到第 13 页回来看仍是第 10 页”的缓存窗口场景。
- 改动：`src/app/web/tasks.html` 新增 `tasks-goal-create-btn` 并将统计区改为 `tasks-stats-time-line-chart` + `tasks-stats-count-line-chart`；`src/app/web/assets/tasks.js` 将视图切换按钮选择器收窄为 `.tasks-view-switch[data-view]`（避免任务/目标筛选按钮触发视图跳转），补充目标创建按钮事件（`openPlanDrawer("", "goal")`），并拆分统计绘图函数为时长曲线与数量曲线；`src/app/web/assets/library.js` 新增 `persistReadingState()` 并在缓存命中翻页与 PDF 字号变化路径显式 `PUT /library/books/{id}/reading-state`；后端在 `src/app/api/schemas.py`、`src/app/api/routes.py`、`src/app/services/library_service.py` 新增阅读状态更新请求模型与接口，实现页码/字号显式落库；同步更新 `tests/test_frontend.py` 与 `tests/test_library_api.py` 回归断言。
- 验证：运行 `uv run --no-sync pytest -q tests/test_frontend.py::test_frontend_login_page_and_assets tests/test_library_api.py::test_library_persists_reading_progress_across_requests tests/test_library_api.py::test_library_reading_state_endpoint_updates_cached_page_position tests/test_api.py::test_tasks_state_roundtrip_keeps_contract_and_splits_plan_storage tests/test_api.py::test_tasks_goal_plan_normalizes_to_zero_duration_and_two_state_progress`，结果 `5 passed`（warnings 为仓库既有 LangGraph typing warning）。
- 后续：本轮主要修复交互与缓存内翻页回写，未新增 E2E 浏览器自动化场景；如仍出现个别书籍回页偏差，建议下一步增加“翻页-关闭-重开”前端端到端自动化用例覆盖。

### 2026-05-18 - 图书阅读进度持久化与目标任务类型

- 分支：`codex/library-position-and-goal-tasks`
- 请求：实现图书阅读位置（受字号影响）持久化并在下次打开时自动回到位置；新增“目标”任务类型（无持续时长、仅新建/完成、超时自动未完成），并在任务中心中栏可切换且在今日/日历/计划中展示。
- 背景：图书馆前端已传 `current_page/font_scale` 并尝试从书籍元数据恢复，但后端 `LibraryBook` 与元数据落库未保存阅读状态；任务中心此前仅有普通任务（默认有时长、支持 `in_progress`），计划模型与持久化层缺少类型字段。
- 改动：在 `src/app/domain/models.py` 为 `LibraryBook` 新增 `current_page/font_scale`；在 `src/app/services/library_service.py` 新增阅读状态回写逻辑，`/library/books/{id}/pages` 每次取页后会持久化页码、字号和总页数。任务侧在 `src/app/persistence/chat_repository.py` 增加 `kind=task|goal` 归一化、目标任务时长归零与状态约束（目标不保留 `in_progress`）；MySQL `user_task_plans` 新增 `kind` 字段（含建表与增量补列）；在 `src/app/api/routes.py` 扩展 `planKindFilter` 与 AI 任务列表 `kind` 归一化；在 `src/app/services/task_ai_planner.py` 增加目标关键词识别并让目标草稿走无时长规则。前端在 `src/app/web/tasks.html` 与 `src/app/web/assets/tasks.js` 新增“任务/目标”中栏切换、计划抽屉类型字段、目标模式下模板/时长联动、目标超时 `MISSED` 展示及详情按钮联动；`src/app/web/assets/styles.css` 补充目标超时样式。
- 验证：运行 `python -m py_compile src/app/domain/models.py src/app/services/library_service.py src/app/services/task_ai_planner.py src/app/api/routes.py src/app/api/schemas.py src/app/persistence/chat_repository.py tests/test_api.py tests/test_library_api.py tests/test_frontend.py`；运行 `node --check src/app/web/assets/tasks.js`；运行 `uv run --no-sync pytest -q tests/test_library_api.py`（6 passed）；运行 `uv run --no-sync pytest -q tests/test_api.py::test_tasks_state_roundtrip_keeps_contract_and_splits_plan_storage tests/test_api.py::test_tasks_goal_plan_normalizes_to_zero_duration_and_two_state_progress tests/test_api.py::test_tasks_ai_parse_returns_editable_drafts_without_persistence tests/test_api.py::test_tasks_ai_websocket_generate_create_confirm_roundtrip`（4 passed）；运行 `uv run --no-sync pytest -q tests/test_frontend.py::test_frontend_login_page_and_assets`（1 passed）。warnings 均为仓库既有 LangGraph typing warning。
- 后续：当前“一句话创建”未在抽屉中提供显式“任务/目标”可视切换，仅支持后端对“目标”关键词的自动识别；如需更强控制，可在 AI 抽屉补充可编辑类型字段。

### 2026-05-16 - 修复一句话创建确认后最终时间被 UTC 偏移

- 分支：`codex/fix-ai-confirm-start-time`
- 请求：用户反馈“一句话创建（今天晚上9点吃饭）”在待确认列表时间正确，但确认后最终计划时间不正确。
- 背景：排查真实 MySQL 数据发现 `user_task_plans.start_at` 已是正确墙上时间（如 `2026-05-16 21:00:00`），但任务状态读取链路会把 `startAt` 序列化为带 `Z` 的 UTC 字符串（如 `2026-05-16T21:00:00Z`）；旧前端路径和部分日期逻辑在解析该值时会触发时区换算，导致最终展示/回填偏移。
- 改动：在 `src/app/persistence/chat_repository.py` 新增任务开始时间专用格式化与归一化逻辑（`_format_local_wall_time`、`_ensure_task_start_at`、`MySQLChatRepository._task_start_from_db_datetime`），将计划 `startAt` 统一为不带时区的本地墙上时间字符串（`YYYY-MM-DDTHH:MM:SS`）；保留 `createdAt/updatedAt` 等元信息继续使用 UTC `Z` 格式。同步更新 `tests/test_api.py`，新增断言校验任务 `startAt` 回包不再以 `Z` 结尾，且保留用户确认时间。
- 验证：运行 `python -m py_compile src/app/persistence/chat_repository.py tests/test_api.py`；运行 `uv run --no-sync pytest -q tests/test_api.py::test_tasks_state_roundtrip_keeps_contract_and_splits_plan_storage tests/test_api.py::test_tasks_ai_websocket_generate_create_confirm_roundtrip tests/test_frontend.py::test_frontend_login_page_and_assets`，结果 `3 passed`（warnings 为仓库既有 LangGraph typing warning）；并用项目仓储读取 `default-user` 实际任务状态，确认 `startAt` 已返回 `2026-05-16T21:00:00`（无 `Z`）。
- 后续：若后续引入跨时区用户能力，建议把“墙上时间字段（用于计划）”与“绝对时间戳字段（用于审计）”在契约层继续显式分离，避免再次混用。

### 2026-05-16 - 修复一句话创建确认后开始时间显示错位

- 分支：`codex/fix-ai-confirm-start-time`
- 请求：修复“一句话创建”在确认任务列表后，计划开始时间与待确认列表中所选时间不一致的问题。
- 背景：任务计划 `startAt` 历史数据中存在带 `Z` 的时间串；任务中心部分展示与编辑逻辑直接使用 `new Date(startAt)`，会触发时区换算，导致确认后看到的时间偏移。
- 改动：在 `src/app/web/assets/tasks.js` 将时间展示与关键入口统一改为本地日历时间解析：`formatDateTime` 改用 `parsePlanStartAtLocal`，计划列表排序改为 `planStartTimestamp`，计划编辑抽屉打开时改用 `parsePlanStartAtLocal(current.startAt)` 回填日期和时间；补充注释说明此路径用于兼容带 `Z` 的历史数据并保持用户确认的墙上时间一致。同步更新 `tests/test_frontend.py` 静态契约断言；在 `tests/test_api.py` 回归用例中新增“confirm 采用待确认列表中手动修改的时间”断言。
- 验证：运行 `node --check src/app/web/assets/tasks.js`；运行 `uv run --no-sync pytest -q tests/test_api.py::test_tasks_ai_websocket_generate_create_confirm_roundtrip tests/test_frontend.py::test_frontend_login_page_and_assets`，结果 `2 passed`（warnings 为仓库既有 LangGraph typing warning）。
- 后续：本轮优先修复用户可见错位；如后续需要彻底统一跨时区语义，可再评估在后端持久化层区分“本地墙上时间字段”和“UTC 时间戳字段”的演进方案。

### 2026-05-15 - 修复一句话创建长耗时导致 WebSocket 断连与二次失败

- 分支：main（实现） / codex/windows-local-deployment（同步验证）
- 请求：修复“一句话创建任务”首次成功后第二次使用容易失败的问题，日志显示模型调用耗时后连接被客户端断开。
- 背景：/ws/tasks/ai-create 的 generate 阶段此前同步等待模板决策大模型，等待期间 WebSocket 无持续消息；前端请求超时固定 25 秒，长耗时时会提前关闭连接并导致后续消息无法发送。
- 改动：在 src/app/api/routes.py 为模板决策增加线程化执行、进度心跳（每 8 秒状态消息）与 75 秒超时降级（自动回退规则匹配，不阻塞生成）；在 src/app/web/assets/tasks.js 增加按动作区分超时（generate=150s，create/confirm=45s）并在收到 status 时刷新计时器，避免长处理链路被误判超时；在 tests/test_api.py 新增超时降级回归用例，覆盖 fallback 状态与最终 generated 返回。
- 验证：运行 node --check src/app/web/assets/tasks.js；运行 python -m py_compile src/app/api/routes.py src/app/services/task_ai_planner.py tests/test_api.py；运行 uv run --no-sync pytest -q tests/test_api.py tests/test_frontend.py，结果 9 passed（其余为既有 LangGraph warning）。
- 后续：如线上代理存在更严格的空闲超时，可继续下调后端模板决策超时或提升心跳频率；本轮已保证超时场景可回退并可继续下一次创建。
### 2026-05-15 - 修复一句话创建二次失败、日历仅一次缺失与当日抽屉排序

- 分支：`main`（实现） / `codex/windows-local-deployment`（验证）
- 请求：修复“一句话创建”首次成功后第二次进入 WebSocket 失败、模板复用/新建选择显示不清晰、`once` 任务在计划里存在但日历看不到、日历右侧抽屉任务列表需要支持按时间/优先级排序。
- 背景：任务 AI 流程此前前端每个阶段都会新建并关闭一次 WebSocket；日历日期匹配使用 `new Date(startAt)` 直接解析，遇到不完整或时区敏感时间串会导致当日判定偏移；日历抽屉无独立排序控件；模板候选区无明显选中态。
- 改动：在 `src/app/web/assets/tasks.js` 将任务 AI 通信改为“抽屉会话级单连接 + 分阶段请求复用”，新增 `ensureTaskAiSocket/closeTaskAiSocket` 与 pending 请求管理，降低重复握手导致的连接失败概率；在每次点击“一句话创建”时强制重置草稿状态并生成新线程上下文，确认写入后立即清空本轮草稿；增强模板候选渲染选中态并优化“复用/新建”文案展示；新增本地时间安全解析 `parsePlanStartAtLocal`，统一用于 `planOccursOnDate` 与排序，修复仅一次任务在日历漏显示；新增日历抽屉排序字段与控件（`tasks-calendar-drawer-sort`）并接入状态持久化。同步修改 `src/app/web/tasks.html`、`src/app/web/assets/styles.css`、`src/app/api/routes.py`（允许 `calendarDrawerSort` 透传）和 `src/app/persistence/chat_repository.py`（UI 状态键与排序字段规范化）。
- 验证：运行 `node --check src/app/web/assets/tasks.js`；运行 `python -m py_compile src/app/api/routes.py src/app/persistence/chat_repository.py`；运行 `uv run --no-sync pytest -q tests/test_frontend.py tests/test_api.py`，结果 `8 passed`（warnings 为仓库既有 LangGraph typing warning）；新增 `tests/test_api.py::test_tasks_ai_websocket_supports_reopen_after_first_confirm` 覆盖“首次确认后重新连接再次生成”场景；更新前端静态契约测试覆盖新排序控件与 AI socket 连接函数。
- 后续：本轮已把连接管理从“每步新连”改为“抽屉会话复用”并在确认后重置草稿，但在线上代理层若存在空闲连接超时，仍建议在生产环境观察 WebSocket close code 与重连日志，以便按网关策略进一步调优超时阈值。

### 2026-05-14 - 一句话创建改为 WebSocket 三阶段并接入模板决策大模型

- 分支：`codex/task-ai-natural-create`
- 请求：把“一句话创建任务”从 HTTP 草稿接口改成 WebSocket 三阶段流程，并让大模型判断是否需要新建模板、返回候选模板列表与原因，前端动态展示列表并在确认前保留会话记忆。
- 背景：上一版 MVP 已有 `POST /tasks/ai-parse` 与抽屉草稿预览，但流程仍是单次请求；用户要求改为“点击生成 -> 继续创建任务列表 -> 最终确认写入”的分阶段体验，并要求候选模板列表可见、可选且有解释。
- 改动：在 `src/app/services/task_ai_planner.py` 新增 `TaskAiConversationMemory` 会话记忆结构，增加 `build_task_plan_list` 列表草稿生成能力，新增 `decide_template_strategy_with_llm` 与 `build_template_decision_prompt`（输出 `need_new_template + decision_reason + candidates[]` 的严格 JSON 协议，失败回退规则匹配）；在 `src/app/api/schemas.py` 新增 WebSocket 请求/响应相关模型；在 `src/app/api/routes.py` 新增 `WebSocket /ws/tasks/ai-create`，实现 `generate/create/confirm` 三动作协议、内存会话态缓存与 TTL 清理，且仅在 `confirm` 阶段落库；在 `src/app/web/tasks.html` 增加候选模板区、任务列表区与“继续创建”按钮；在 `src/app/web/assets/tasks.js` 改为 WebSocket 驱动，新增候选模板列表渲染、任务列表动态编辑与选择、三阶段按钮状态控制；在 `src/app/web/assets/styles.css` 增加候选模板卡片和任务列表样式；更新 `tests/test_frontend.py` 与 `tests/test_api.py`（新增 WebSocket 端到端回归用例）。
- 验证：运行 `node --check src/app/web/assets/tasks.js`；运行 `python -m py_compile src/app/api/routes.py src/app/api/schemas.py src/app/services/task_ai_planner.py`；运行 `uv run --no-sync pytest -q tests/test_frontend.py tests/test_api.py`，结果 `7 passed`（warnings 为仓库既有 LangGraph typing warning）。
- 后续：当前任务列表生成仍以单任务为主（列表结构已就绪）；多任务拆分、追问补全与更复杂时间语义（如“每周一三五”拆分为多条）仍需后续增强。

### 2026-05-14 - 任务计划新增“一句话创建”AI 草稿流程 MVP

- 分支：`codex/task-ai-natural-create`
- 请求：在任务中心“任务计划”里新增一句话创建能力，支持自然语言解析 -> 模板草稿/计划草稿预览 -> 用户确认后再写入现有模板与计划。
- 背景：任务中心已具备 `/tasks/state` 持久化、模板/计划抽屉与右侧侧栏交互；计划与模板数据已拆分到关系表，前端仍通过同一状态契约保存。
- 改动：在 `src/app/services/task_ai_planner.py` 新增轻量规则解析与模板匹配服务（提取标题/标签/周期/时间/时长/优先级，生成模板草稿与计划草稿，并标记缺失字段）；在 `src/app/api/schemas.py` 与 `src/app/api/routes.py` 新增 `POST /tasks/ai-parse` 契约与路由，接口只返回草稿不落库；在 `src/app/web/tasks.html` 新增“`一句话创建`”按钮（位于“批量选择”和“安排计划”之间）与 AI 抽屉结构；在 `src/app/web/assets/tasks.js` 新增 AI 抽屉状态、加载阶段提示、解析请求、可编辑草稿、复用模板/新建模板分支和“确认创建”接线，确认后复用现有 `saveState()`/`refreshBoard()` 刷新计划列表、今日任务与日历；在 `src/app/web/assets/styles.css` 补充 AI 抽屉样式；在 `tests/test_frontend.py`、`tests/test_api.py` 增加新入口/新接口静态契约与解析行为测试。
- 验证：运行 `node --check src/app/web/assets/tasks.js`；运行 `python -m py_compile src/app/api/routes.py src/app/api/schemas.py src/app/services/task_ai_planner.py`；运行 `uv run --no-sync pytest -q tests/test_frontend.py tests/test_api.py`，结果 `6 passed`（warnings 为仓库既有 LangGraph typing warning）。
- 后续：当前为 MVP 规则解析，未实现一句话多任务拆分和多轮追问；`每周一三五` 这类多星期几描述会给出风险提示，仍需用户在草稿阶段确认与调整。

### 2026-05-14 - 任务计划存储改为关系表并保留前端契约

- 分支：`codex/task-plans-relational-storage`
- 请求：用户要求把任务中心“计划功能”从 JSON 存储改为真正的数据表，并检查是否仍有同类问题。
- 背景：原实现把 `templates/plans` 连同视图偏好一起写入 `user_task_center_states.state_json`；后端没有任务计划的关系表结构，计划数据依赖整包 JSON 持久化。
- 改动：在 `src/app/persistence/chat_repository.py` 增加任务计划归一化函数，重构 InMemory 存储为“UI 状态 + 模板 + 计划 + 进度”分离结构；MySQL 新增 `user_task_templates`、`user_task_plans`、`user_task_plan_progress` 三张关系表并在 `/tasks/state` 保存时全量覆盖同步；`get_task_center_state` 改为从关系表组装 `templates/plans` 返回，同时兼容读取历史 JSON 中的老数据；`state_json` 仅保留任务中心 UI 偏好字段。
- 验证：运行 `python -m py_compile src/app/persistence/chat_repository.py`；运行 `uv run --no-sync pytest -q tests/test_api.py tests/test_user_sessions.py tests/test_frontend.py`，结果 `8 passed`（警告为仓库既有 LangGraph typing warning）；新增 `tests/test_api.py::test_tasks_state_roundtrip_keeps_contract_and_splits_plan_storage` 验证 `/tasks/state` 契约与内部拆分存储。
- 后续：当前仍保留 `user_task_center_states.state_json` 用于 UI 状态（视图、排序、选中项等），不再承载计划实体；存量历史数据会在读取时回退兼容，用户后续保存后会迁移到新关系表结构。

### 2026-05-13 - 修复任务中心 PDF 乱码与饼图拆分展示

- 分支：`main`
- 请求：修复任务中心导出 PDF 中文乱码；把“任务构成”改为两个独立饼图（完成情况、标签分布）；并将中栏视图标签改为更接近归档页“全部/待行动/已完成”的分布样式，去掉外层框。
- 背景：现有导出使用 jsPDF 默认字体，中文在部分环境会乱码；现有双饼图虽然分开显示，但统计维度是“已完成标签组合”和“未完成标签组合”，不符合用户定义；中栏视图切换区域包在卡片外框中，与归档页标签分布风格不一致。
- 改动：在 `src/app/web/assets/tasks.js` 新增 PDF 中文字体加载与注册流程（运行时加载 Noto Sans SC 字体并应用到表格导出，失败时回退并提示），将任务构成改为两个独立图表实例：`完成情况`（已完成/未完成）与 `任务标签分布`；在 `src/app/web/tasks.html` 将任务构成区域改为两个独立图容器；在 `src/app/web/assets/styles.css` 调整中栏视图切换样式，移除外层边框卡片并改为归档风格分布，同时补充双饼图网格样式；同步更新 `tests/test_frontend.py` 对新图表 DOM id 的断言。
- 验证：运行 `node --check src/app/web/assets/tasks.js` 与 `uv run --no-sync pytest -q tests/test_frontend.py`，结果通过（`1 passed`）。
- 后续：PDF 中文字体当前为运行时网络加载；若部署环境完全离线，需在静态资源中内置字体文件以避免首次导出依赖外网。

### 2026-05-13 - 用户手册改为纯用户语言并补充图示

- 分支：`main`
- 请求：用户要求重新整理用户手册，避免开发性表达，改成普通用户能直接看懂的表述，并增加图示说明。
- 背景：`docs/user-manual.md` 已包含功能说明与截图，但仍有部分偏实现层表达（例如“假删除”“无磨砂遮罩”等），阅读体验不够面向最终用户。
- 改动：重写 `docs/user-manual.md`，统一为“用户操作手册”语气；删除偏开发术语；补充两张流程图示（上手闭环图、页面导航图）；保留并复用现有核心截图（登录、主界面、归档、图书馆、任务计划、设置、账户菜单、帮助）。
- 验证：文档改动，未运行测试；通过全文检查确认语气、术语和图示结构已更新。
- 后续：若后续页面文案继续调整，手册可按同一风格同步维护，优先保持“先看图、再操作步骤、少技术描述”。

### 2026-05-13 - 修复当日“仅一次任务”在今日任务不显示

- 分支：`main`
- 请求：用户反馈“当天仅一次”的任务在任务计划里已创建，但今日任务列表没有出现，要求先定位原因并在主分支修复。
- 背景：任务中心近期改为后端持久化后，计划数据已可落 MySQL；排查数据库可确认计划存在且 `isDeleted=false`，问题出在前端日期匹配逻辑。
- 改动：在 `src/app/web/assets/tasks.js` 修正任务日期键算法：`dateKey()` 从 `toISOString().slice(0, 10)` 改为本地日期拼接，`parseDateKey()` 改为按本地年月日构造 `Date`。该调整避免 UTC+ 时区在“00:00 本地时间”被映射到前一天 UTC，导致 `once` 任务被误判不属于今天。
- 验证：运行 `node --check src/app/web/assets/tasks.js` 与 `uv run --no-sync pytest -q tests/test_frontend.py`，结果通过（`1 passed`）。
- 后续：若后续引入按用户时区配置展示任务日期，建议把时区来源统一到用户设置层，避免前端再次隐式使用系统时区。

### 2026-05-13 - 任务中心收口优化（侧栏布局/假删除/MySQL持久化/统计导出）

- 分支：`codex/windows-local-deployment`
- 请求：继续完成任务中心优化，重点修复侧边栏布局、任务计划假删除、全部任务数据落 MySQL、50+ 标签下拉、统计图升级与 PDF 导出，并更新用户手册任务计划配图。
- 背景：上一轮任务中心功能已具备三栏主结构，但前端仍有未收尾项（局部布局、local 持久化残留、统计展示维度不足、文档未补任务计划截图）。
- 改动：后端在 `src/app/persistence/chat_repository.py` 新增任务中心状态存取（InMemory/MySQL 双实现），在 `src/app/api/routes.py` 与 `src/app/api/schemas.py` 增加 `/tasks/state` 与 `/tasks/tag-options` 契约并补充状态字段规范；前端在 `src/app/web/assets/tasks.js` 改为后端状态持久化、实现计划假删除、今日排序筛选、标签下拉联动、ECharts 多曲线统计、已完成/未完成双构成饼图与按年/月/周 PDF 导出，在 `src/app/web/assets/styles.css` 修复侧边栏表单与抽屉布局并补充新控件样式，在 `src/app/web/tasks.html` 补齐统计导出与标签选择控件；同步更新 `tests/test_frontend.py` 静态契约断言；更新 `docs/user-manual.md` 并新增 `docs/images/user-manual/tasks-plan.png`。
- 验证：运行 `node --check src/app/web/assets/tasks.js`、`python -m py_compile src/app/api/routes.py src/app/api/schemas.py src/app/persistence/chat_repository.py`、`uv run --no-sync pytest -q tests/test_frontend.py`、`uv run --no-sync pytest -q tests/test_api.py tests/test_user_settings.py tests/test_user_sessions.py`，均通过。
- 后续：任务中心统计图和导出能力已落地；若后续需要更细粒度维度（例如跨月同比、模板级燃尽图），建议在现有 `/tasks/state` 数据结构上扩展后端聚合接口而非前端重复计算。

### 2026-05-13 - 任务中心视觉升级与真实数据收口（Stitch 13610934974828210107）

- 分支：`codex/windows-local-deployment`
- 请求：继续按 Stitch 项目 `13610934974828210107` 完成任务中心后续改动：去掉假数据、模板图标扩展、今日任务高级卡片与可点击详情侧栏、日历多彩任务点、计划批量删除、统计可视化增强，并更新用户手册。
- 背景：上一轮已经完成任务中心三栏基础结构，但 `tasks.js` 已切到新交互后，`styles.css` 仍是旧样式，导致视觉与交互细节不匹配；`tests/test_frontend.py` 仍断言旧版 `reading-task-center-v1` 存储键；用户要求本轮界面更贴近 Stitch 的苹果感细节并使用真实用户数据。
- 改动：更新 `src/app/web/assets/styles.css` 的任务中心样式覆盖层，新增/重构今日任务卡片、状态词（HIGH/ACTIVE/DONE）、悬停缩放、模板卡、图标选择器分组、计划卡与批量选择态、日历多色点与 `+N`、统计折线图与饼图容器、任务详情侧栏样式；保留“计划/日历侧栏无磨砂遮罩、模板侧栏可遮罩”的交互规则；同步更新 `tests/test_frontend.py`，将任务中心存储键断言改为 `reading-task-center-v2`，并新增任务详情侧栏、批量删除按钮、图标选择器、统计图容器等结构断言；重写 `docs/user-manual.md` 为最新用户视角版本，补充任务中心五个视图、真实数据说明与当前功能进展。
- 验证：运行 `uv run --no-sync pytest -q tests/test_frontend.py`，结果 `1 passed, 20 warnings`（warnings 为仓库既有 LangGraph typing warning）。
- 后续：任务中心当前仍为前端本地数据（无假数据、仅用户真实创建内容）；如需跨端同步与多人协同，需要后续补充后端任务模板/计划/统计持久化接口。

### 2026-05-13 - 新增任务中心三栏页面（按 Stitch 布局）

- 分支：`codex/task-center-three-pane`
- 请求：新增“任务中心”功能入口与三栏页面，包含今日任务、日历、任务模板、任务计划、任务统计，并尽量贴合 Stitch 项目 `13610934974828210107`。
- 背景：本轮开始时仓库已新增 `/tasks` 页面骨架、`tasks.html` 与 `tasks.js` 初稿，但任务中心样式尚未落地，前端测试也未覆盖新页面与脚本。
- 改动：补全 `src/app/web/assets/styles.css` 的任务中心整套样式（左中右三栏一致、状态卡片、日历网格、模板卡片、统计条、右侧滑出抽屉、表单与响应式规则）；完善 `src/app/web/assets/tasks.js` 抽屉交互逻辑（切视图时关闭无关抽屉，日历详情抽屉不再启用遮罩，模板/计划抽屉保留遮罩）；扩展 `tests/test_frontend.py`，新增 `/tasks` 登录拦截与页面结构断言、`/assets/tasks.js` 关键逻辑断言，并同步检查主界面/归档/图书馆/设置页的“任务中心”导航文案。
- 验证：运行 `uv run --no-sync pytest -q tests/test_frontend.py`，结果 `1 passed`（其余为仓库既有 LangGraph warnings）。
- 后续：当前任务中心数据仍是前端 localStorage 方案，后续如需多端同步和持久化，需要补后端任务模板/任务计划接口及数据库表设计。

### 2026-05-11 - 更新用户手册截图并补充页面配图

- 分支：`codex/library-layout-and-reader-fixes`
- 请求：更新用户手册截图，尽量补充更多用户可见页面。
- 背景：手册文案已改为用户视角，但配图仍是旧版本，且缺少图书馆、账户菜单、帮助弹窗等截图。
- 改动：重拍并覆盖 `docs/images/user-manual/login.png`、`chat.png`、`archive.png`、`settings.png`、`admin.png`，新增 `library.png`、`account-menu.png`、`help-modal.png`；同步更新 `docs/user-manual.md`，在图书馆、账户菜单、主题与帮助章节补充新截图引用。
- 验证：运行 `uv run --no-sync pytest -q tests/test_frontend.py::test_frontend_login_page_and_assets`，结果 `1 passed`（warnings 为仓库既有 LangGraph typing warning）。
- 后续：如后续 UI 再有视觉调整，优先保持同名截图覆盖，避免文档引用路径频繁变化。

### 2026-05-11 - 用户手册改写为用户视角

- 分支：`codex/library-layout-and-reader-fixes`
- 请求：更新用户手册，尽量站在用户角度，减少技术描述。
- 背景：原手册信息完整，但存在较多实现细节和技术词，普通用户阅读负担偏高。
- 改动：重写 `docs/user-manual.md`，保留页面结构与截图入口，改为“上手流程 + 日常操作 + 常见问题”的表达方式；弱化接口、存储、内部结构等实现性叙述，突出用户可以直接执行的操作步骤。
- 验证：运行 `uv run --no-sync pytest -q tests/test_frontend.py::test_frontend_login_page_and_assets`，结果 `1 passed`（warnings 为仓库既有 LangGraph typing warning）。
- 后续：如果后续界面再调整，可继续按“先操作再说明”的风格增补手册截图与步骤。

### 2026-05-11 - 图书馆书架视觉改为分层书架

- 分支：`codex/library-layout-and-reader-fixes`
- 请求：把图书馆书架区域改得更像“真实书架”，参考 Stitch 项目 `13610934974828210107` 的整体风格。
- 背景：当前书架是平铺网格书脊，虽然功能可用，但缺少层板与空间层次，视觉上不够“书架化”。
- 改动：在 `src/app/web/assets/library.js` 将书架渲染改为“按行分层”的结构（`library-shelf-row` + `library-shelf-deck`），并增加窗口尺寸变化时的书架重排；在 `src/app/web/assets/styles.css` 重做书架区域样式，加入层板底座、层内光影、固定书脊宽高、选中抬升和加号书脊样式，保留原有交互逻辑不变。
- 验证：运行 `uv run --no-sync pytest -q tests/test_frontend.py tests/test_library_api.py`，结果 `6 passed`（其余为仓库已有 LangGraph warnings）。
- 后续：如需继续对齐 Stitch 的细节，可基于同一结构继续微调层板颜色、书脊纹理强度和每层容纳数量。

### 2026-05-11 - 图书馆布局与阅读器交互微调

- 分支：`codex/library-layout-and-reader-fixes`
- 请求：按用户反馈微调图书馆页面，要求默认只显示书架、点书后右侧全宽显示内容、修正宽度与滚动、补翻页与字号、移除中栏书架目录/上传、支持多选批量删除，并确保图书上传存储在 MinIO 路径。
- 背景：现有 `/library` 页面同时在中栏和右栏放了书架相关功能，交互重复且阅读区宽度受 `.reading-column` 固定宽度限制；阅读内容溢出时会被整页滚动影响；现有删除接口只有单本删除；图书上传链路已使用 `LibraryService -> DocumentStorage.save(object_kind="library-books")`。
- 改动：重构 `src/app/web/library.html` 与 `src/app/web/assets/library.js`，将中栏改为说明/状态，右栏改为“书架视图 + 阅读视图”切换；默认仅展示书架，点击书脊后切到全宽阅读区并提供“返回书架”；书架末尾新增统一尺寸“+”书脊上传入口；新增多选模式与批量删除交互；新增页脚翻页按钮并保留跳页；字号按钮改为 EPUB 触发重分页、PDF 前端即时缩放；追加 `styles.css` 的 Library V2 覆盖样式，修正分栏宽度、右侧对齐和内容区内部滚动；后端新增 `BatchDeleteLibraryBooksRequest/DeleteLibraryBooksResponse`，在 `LibraryService` 新增 `delete_books`，并增加 `/library/books/batch-delete` 接口。
- 验证：先运行 `uv run --no-sync pytest -q tests/test_library_api.py tests/test_frontend.py`，修复后通过为 `6 passed`；再运行 `uv run --no-sync pytest -q tests/test_api.py tests/test_auth_login.py tests/test_user_sessions.py tests/test_frontend.py tests/test_library_api.py`，结果 `14 passed, 160 warnings`（warnings 为仓库既有的 LangGraph typing warning）。
- 后续：本轮在本地补装了运行测试所需的 `pypdf` 包（环境依赖，不改仓库文件）；若要在 Windows 部署分支做真实页面验收，按约定需要先将该功能分支合并回 `main`，再同步到 `codex/windows-local-deployment` 验证。

### 2026-05-11 - 刷新真实用户手册

- 分支：`main`
- 请求：查看当前用户手册，并补充成一版和真实项目界面一致的用户手册。
- 背景：现有 `docs/user-manual.md` 虽然覆盖了登录、聊天、归档、设置和后台，但仍停留在旧状态，缺少图书馆完整说明，并且错误地把右上角用户入口写成“待完善”；当前实际页面已经包含 `/library`、右上角用户菜单、设置中心和后台结构化记忆查看能力。
- 改动：重写 `docs/user-manual.md`，按真实用户使用路径组织内容，补充“页面总览、第一次使用、主界面、归档页、图书馆、设置中心、顶部用户菜单、主题与帮助、管理员后台、推荐使用顺序、常见问题”等章节；移除过时的“用户图标入口待完善”描述，并把后台可查看的长期事实、结构化记忆明细写入手册。
- 验证：人工对照 `src/app/web/index.html`、`archive.html`、`library.html`、`settings.html`、`admin.html` 以及 `tests/test_frontend.py` 校对手册内容与当前页面能力是否一致；本轮仅修改文档，未运行 pytest。
- 后续：当前手册仍沿用现有截图资源，尚未新增图书馆页截图；如果后续需要做面向外部用户的正式发布版本，建议补拍 `library` 页截图并同步更新手册配图。

### 2026-05-10 - 图书馆阅读器后端与页面契约打通

- 分支：`codex/library-reader`
- 请求：实现图书馆阅读器的后端上传/分页能力，并把 `/library` 页面入口、前端契约测试和必要文档一起补齐。
- 背景：仓库里已有并行中的 `library.html`、`library.js` 和相关前端样式改动，但后端最初还没有图书馆接口；中途出现过 `reader_parser` 与 `library_service` 接口不一致、`LibraryBook.filename` 必填字段未写入、`/library` 页面路由未接入，以及 `pypdf` 顶层导入会在依赖不全时导致应用导入失败的问题。本轮按现状兼容处理，没有回退并行前端改动。
- 改动：补齐并收口 `src/app/services/reader_parser.py`、`src/app/services/library_service.py`、`src/app/services/book_reader.py`、`src/app/domain/models.py`、`src/app/api/schemas.py`、`src/app/api/routes.py` 的图书馆契约；新增/完善 `tests/test_library_api.py`，覆盖上传、书架列表、详情、分页窗口、字号缩放和错误场景；补上 `/library` 页面路由，并更新 `tests/test_frontend.py` 对 `/library` 页面和 `/assets/library.js` 的断言；审查现有 `src/app/web/library.html` 与 `src/app/web/assets/library.js` 后确认它们已和后端 API 契约对齐，因此本轮没有无意义重写前端文件；同步更新 `README.md`、`docs/backend.md`、`docs/frontend.md`，把图书馆阅读器能力写入项目说明。
- 验证：优先用 Docker 方式规避 `uv run` 触发 `egg-info` 刷新和本机 `tiktoken`/Rust 编译问题。执行 `docker run --rm -v /root/reading:/app -w /app reading:latest /bin/sh -lc "python -m pip install -q pytest pypdf -i https://pypi.tuna.tsinghua.edu.cn/simple --trusted-host pypi.tuna.tsinghua.edu.cn && python -m pytest -q tests/test_library_api.py"`，结果 `4 passed`；再执行 `docker run --rm -v /root/reading:/app -w /app reading:latest /bin/sh -lc "python -m pip install -q pytest pypdf -i https://pypi.tuna.tsinghua.edu.cn/simple --trusted-host pypi.tuna.tsinghua.edu.cn && python -m pytest -q tests/test_frontend.py::test_frontend_login_page_and_assets tests/test_library_api.py"`，结果 `5 passed`；最后执行 `docker run --rm -v /root/reading:/app -w /app reading:latest /bin/sh -lc "python -m pip install -q pytest pypdf -i https://pypi.tuna.tsinghua.edu.cn/simple --trusted-host pypi.tuna.tsinghua.edu.cn && python -m pytest -q tests/test_library_api.py tests/test_frontend.py tests/test_api.py tests/test_storage_config.py"`，结果 `12 passed, 91 warnings`。warnings 仍为仓库既有的 LangGraph typing warning。当前工作区中现存的 `uv.lock` 与 `src/reading_growth_assistant.egg-info/requires.txt` 是这轮新增 `pypdf` 依赖后的必要元数据变更；`src/reading_growth_assistant.egg-info/PKG-INFO` 与 `src/reading_growth_assistant.egg-info/SOURCES.txt` 是更早一次构建/打包触发的元数据刷新副作用，以上 Docker 测试没有新增这些 `egg-info` 变化。
- 后续：当前图书馆前端能对接后端 API，但还没有做真实浏览器联调，也没有补用户手册里的图书馆截图与操作说明；如果下一轮要做验收，建议直接在 `/library` 页面走一遍真实上传、翻页和 EPUB 字号缩放交互。

### 2026-05-10 - 将 library-reader 合并到 main

- 分支：`codex/library-reader` → `main`
- 请求：把 reading 代码中的 library-reader 分支合并到主分支。
- 背景：`codex/library-reader` 分支已完成开发，包含图书馆阅读器的后端上传/分页能力、前端 `/library` 页面入口、前端契约测试和文档更新。工作区有 19 个修改文件和 6 个新文件待提交。
- 改动：先提交该分支所有改动（Commit: `06a2069`，25 files changed, 3318 insertions(+), 42 deletions(-)）；切回 `main` 后 `git pull --ff-only` 确认已更新；执行 `git merge codex/library-reader`，结果为 Fast-forward 合并成功。
- 验证：合并前已在 codex/library-reader 分支上通过 docker 运行测试：`tests/test_library_api.py` 4 passed、`tests/test_frontend.py::test_frontend_login_page_and_assets + tests/test_library_api.py` 5 passed、完整 `tests/test_library_api.py + test_frontend.py + test_api.py + test_storage_config.py` 12 passed。合并后 `git log --oneline -1` 显示 `06a2069` 为 main 的最新提交。
- 后续：Windows 部署分支 (`codex/windows-local-deployment`) 按用户要求本轮不同步。当前 main 已包含图书馆阅读器完整能力。

### 2026-05-09 - 修复头像私有存储访问与 MySQL 注册异常

- 分支：`codex/fix-avatar-access-and-auth-regression`
- 请求：先定位 Windows 部署分支里“上传头像后 MinIO 无显示、页面头像不展示、右上角账户菜单信息异常”的原因；确认后按规范回到 `main` 切新分支修复。
- 背景：排查发现头像上传链路本身能把对象写入 MinIO，也会把 `avatar_url` 写回数据库，但旧实现直接把私有 MinIO 的公开直链存入用户表，浏览器匿名访问该地址会返回 `403 AccessDenied`；另外，MySQL 仓储的用户注册路径里 `create_user_account()` 有一处缩进错误，会在非重复邮箱分支触发 `UnboundLocalError`。
- 改动：在 `src/app/services/document_storage.py` 中补充对象读取与受控访问 URL 生成能力，在 `src/app/api/routes.py` 新增 `/storage/object/{object_name}` 代理路由，并让头像上传后写入用户表的是应用内受控地址而非 MinIO 直链；在 `src/app/services/user_settings_service.py` 中加入旧头像 URL 兼容改写逻辑，读用户资料时把历史的 MinIO 直链转换为新的受控访问地址；在 `src/app/main.py` 中把 `DocumentStorage` 实例注入 `UserSettingsService`，确保设置服务和真实存储后端共用同一份对象路径规则；在 `src/app/persistence/chat_repository.py` 修正 `MySQLChatRepository.create_user_account()` 的缩进错误；补充 `tests/test_user_settings.py` 与新增 `tests/test_mysql_chat_repository.py`，覆盖新头像访问、旧头像 URL 兼容和 MySQL 注册回归。
- 验证：先执行 `uv run --no-sync pytest -q tests/test_user_settings.py::test_legacy_avatar_urls_are_rewritten_to_authenticated_storage_proxy tests/test_user_settings.py::test_user_settings_can_be_saved_exported_and_account_can_be_deactivated tests/test_mysql_chat_repository.py::test_mysql_repository_can_create_user_account_without_unbound_local_error`，结果 `3 passed`；再执行 `uv run --no-sync pytest -q tests/test_auth_login.py tests/test_admin_analytics.py tests/test_user_sessions.py tests/test_websocket_chat.py tests/test_api.py tests/test_frontend.py tests/test_user_settings.py tests/test_storage_config.py tests/test_mysql_chat_repository.py`，结果 `26 passed, 230 warnings`，warnings 仍为仓库既有的 LangGraph typing warning。
- 后续：这轮修的是主分支上的通用实现，若要在本机 Windows 真实环境验证，需要按仓库约定把该分支合并回 `main` 后，再同步到 `codex/windows-local-deployment` 分支重启服务检查；右上角账户菜单如果仍只显示“设置 / 退出登录”，更可能是旧进程或旧静态资源缓存，需要在部署分支重新启动服务后再验。

### 2026-05-09 - 按 Stitch 收口右上角账户菜单

- 分支：`codex/user-avatar-popover`
- 请求：用户新增了 Stitch 项目 `13610934974828210107` 里的“账户菜单”页面，要求按该布局实现右上角账户菜单，并把原来左下角的“设置 / 退出登录”收进菜单里，左下角只保留“帮助”。
- 背景：上一轮已经补齐了右上角头像、当前用户信息和头像同步能力，但菜单结构还是“顶部信息 + 简单动作区”，同时主界面、归档页、设置页左下角仍保留了单独的账户操作按钮，没有完全贴合 Stitch 的最新账户菜单稿。
- 改动：先按 TDD 更新 `tests/test_frontend.py`，明确主界面、归档页、设置页都不再保留左下角 `settings/logout` 按钮，并统一要求页面包含 `data-user-card-settings` 与 `data-user-card-logout`；随后更新 `src/app/web/index.html`、`src/app/web/archive.html`、`src/app/web/settings.html`，把左下角收成仅保留帮助入口，并把右上角菜单重组为“头像与身份信息 / 账户设置 / 退出登录”三段；同步更新 `src/app/web/assets/app.js`、`archive.js`、`settings.js`，删除原有页面级设置/退出监听，统一交给共享账户菜单处理；重写 `src/app/web/assets/user-menu.js`，清理兜底文案与状态同步逻辑；调整 `src/app/web/assets/styles.css`，把菜单弹层改为更接近 Stitch 的大圆角磨砂面板、居中身份区、单行设置入口与底部主按钮布局。
- 验证：先运行 `uv run --no-sync pytest -q tests/test_frontend.py::test_frontend_login_page_and_assets`，确认新的前端契约在实现后通过；再运行 `uv run --no-sync pytest -q tests/test_frontend.py tests/test_user_settings.py tests/test_storage_config.py`，结果为 `7 passed, 40 warnings`；最后运行 `uv run --no-sync pytest -q tests/test_auth_login.py tests/test_admin_analytics.py tests/test_user_sessions.py tests/test_websocket_chat.py tests/test_api.py tests/test_frontend.py tests/test_user_settings.py tests/test_storage_config.py`，结果为 `24 passed, 220 warnings`。另外尝试用 Node 版 Playwright 做静态预览截图，但当前工具环境里缺少 `playwright` 包，因此没有保留浏览器截图。
- 后续：当前账户菜单已经收口成统一入口；如果后续继续扩展“管理账户 / 切换账户 / 修改密码”等能力，建议继续沿用 `user-menu.js` 与这一套菜单骨架，不要再把账户动作拆回页面底部。

### 2026-05-09 - 完善右上角用户面板与头像同步

- 分支：`codex/user-avatar-popover`
- 请求：用户要求完善右上角用户信息按钮，按 Stitch 项目 `13610934974828210107` 的风格补一个简洁的用户面板，并让设置页上传的头像写入 MinIO 后在设置页和右上角按钮两处同步显示。
- 背景：仓库上一轮已经完成设置页、头像上传接口和用户模型配置，但右上角用户按钮仍是占位交互；同时头像上传虽然已经落库 `avatar_url`，但没有统一的前端用户面板脚本去驱动首页、归档页和设置页的显示。
- 改动：新增 `src/app/web/assets/user-menu.js`，统一处理 `/users/current` 拉取、顶部头像/姓名/邮箱渲染、面板开合、退出登录和 `reading-user-profile-updated` 事件；更新 `src/app/web/assets/app.js`、`archive.js`、`settings.js` 接入同一套用户面板逻辑；更新 `src/app/web/assets/styles.css` 补齐顶部头像按钮和弹出卡片样式；扩展 `src/app/services/document_storage.py` 支持按 `object_kind/owner_id` 生成对象路径，并在 `src/app/api/routes.py` 的 `/users/settings/avatar` 中以 `reading-growth/avatars/<user_id>/...` 的规则保存头像；补充 `src/app/api/schemas.py` 与 `src/app/services/user_settings_service.py`，让 `/users/current` 返回邮箱并作为共享用户卡片数据源；同步更新 `tests/test_frontend.py`、`tests/test_user_settings.py`、`tests/test_storage_config.py` 覆盖新的前端契约、当前用户接口和头像对象路径。
- 验证：运行 `uv run --no-sync pytest -q tests/test_frontend.py tests/test_user_settings.py tests/test_storage_config.py`，结果 `7 passed, 40 warnings`；随后运行 `uv run --no-sync pytest -q tests/test_auth_login.py tests/test_admin_analytics.py tests/test_user_sessions.py tests/test_websocket_chat.py tests/test_api.py tests/test_frontend.py tests/test_user_settings.py tests/test_storage_config.py`，结果 `24 passed, 220 warnings`；额外在本机启动 `http://127.0.0.1:8021` 做了真实健康检查，确认预览服务可启动。
- 后续：本轮主要打通了用户面板和头像同步，尚未继续扩展右上角面板里的更多账户动作；如果后续希望在页面内直接进入“修改密码 / 安全中心 / 找回密码”等能力，建议继续沿用 `user-menu.js` 作为统一入口，而不是再为每个页面单独写一套按钮逻辑。

### 2026-05-08 - 补充分支与 Windows 测试环境约定

- 分支：`codex/user-settings-stitch`
- 请求：用户要求在 `AGENTS.md` 中补充一条协作规则，明确如果需要本机 Windows 测试环境，应先把代码合并进 `main`，再同步到 `codex/windows-local-deployment` 上做实际验证，因为直接在 `main` 上跑本地环境成本太高。
- 背景：仓库原有约定已经明确“功能开发从 `main` 切分支，完成后合并到 `main`，再同步到 Windows 部署分支”，但没有把“本机真实运行验证优先放在 Windows 部署分支上完成”这层经验写死，容易让后续会话在 `main` 上硬做本地联调。
- 改动：更新 `AGENTS.md` 的“分支与合并约定”，新增 Windows 测试环境使用说明：需要本机运行、联调或界面验收时，仍先按标准流程开发并合并到 `main`，再把 `main` 合并到 `codex/windows-local-deployment` 后进行验证；同时明确不要反过来直接从部署分支开始开发。
- 验证：本轮为协作规则文档更新，仅人工复核 `AGENTS.md` 与 `CONTRIBUTING.md` 内容一致性，未运行 pytest，也未改动业务代码。
- 后续：后续如果再细化 Linux 部署分支或测试分支策略，也建议继续写回 `AGENTS.md`，避免流程只停留在口头约定。

### 2026-05-08 - 按 Stitch 落地用户设置中心

- 分支：`codex/user-settings-stitch`
- 请求：用户要求在左下角 `帮助` 和 `退出登录` 之间新增 `设置` 按钮，并按 Stitch 项目 `13610934974828210107` 落地一套可用的用户设置中心，覆盖头像、显示名称、大模型配置、主题偏好、存储隐私、数据导出和注销账号。
- 背景：项目刚完成邮箱注册/登录链路，主界面与归档页已经统一为同一套工作台骨架，但还没有独立的用户设置入口；用户明确要求 API Key 由用户自行填写，并且必须在数据库中加密保存，同时在前端给出明确提示；本轮继续遵守仓库约定，从 `main` 切分支开发，不直接在 Windows 部署分支上改功能。
- 改动：新增 `src/app/web/settings.html` 与 `src/app/web/assets/settings.js`，并更新 `index.html`、`archive.html`、`app.js`、`archive.js`、`styles.css`，把左下角入口统一成 `帮助 / 设置 / 退出登录`，同时落地 Stitch 风格的设置页；后端新增 `src/app/services/user_settings_service.py`，在 `src/app/api/routes.py`、`src/app/api/schemas.py`、`src/app/main.py`、`src/app/services/reading_service.py`、`src/app/persistence/chat_repository.py` 中补齐设置读取、头像上传、模型配置、偏好保存、导出数据、注销账号和按用户选择模型执行对话的链路；为新功能补充 `tests/test_user_settings.py`，并更新 `tests/test_frontend.py` 覆盖设置入口与设置页静态契约；同步更新 `docs/user-manual.md` 并新增 `docs/images/user-manual/settings.png`，把设置页写进用户手册。
- 验证：运行 `uv run --no-sync pytest -q tests/test_frontend.py tests/test_user_settings.py`，结果 `3 passed, 40 warnings`；随后运行 `uv run --no-sync pytest -q tests/test_auth_login.py tests/test_admin_analytics.py tests/test_user_sessions.py tests/test_websocket_chat.py tests/test_api.py tests/test_frontend.py tests/test_user_settings.py`，结果 `20 passed, 220 warnings`，warnings 均为仓库既有的 LangGraph typing warning；另外启动临时无登录预览实例 `http://127.0.0.1:8020`，实际打开 `/`、`/archive`、`/settings`，并生成 `output/playwright/home-settings-check.png`、`archive-settings-check.png`、`settings-settings-check.png` 复核主壳层一致性和设置页布局。
- 后续：当前右上角用户图标仍是预留入口，尚未接入更多账户操作；如果后续需要在本地存储模式下稳定展示上传后的头像，可以再补一层本地文件访问路由，避免浏览器直接拿到不可访问的本地路径。

### 2026-05-07 - 刷新用户手册与最新界面截图

- 分支：`codex/stitch-theme-toggle`
- 请求：用户要求把用户说明更新到当前最新界面状态。
- 背景：现有 `docs/user-manual.md` 仍停留在 2026-05-06 版本，内容里还把旧的占位标签写成开发中，没有反映已经独立出来的归档页、主题切换和帮助弹窗入口；配套截图也缺少新的归档页画面。
- 改动：重写 `docs/user-manual.md`，将手册更新为当前用户视角说明，重点补充主界面三栏结构、独立归档页、主题切换、帮助按钮、管理员后台，以及当前仅剩的“用户图标入口待完善”说明；刷新 `docs/images/user-manual/login.png`、`chat.png`、`admin.png` 三张截图，并新增 `docs/images/user-manual/archive.png` 展示独立归档页。
- 验证：使用本机现有预览服务 `http://127.0.0.1:8018`，通过 Playwright 重新拍摄登录页、主界面、归档页和后台截图；随后使用登录态请求 `/help/user-manual` 与 `/help/assets/images/user-manual/archive.png`，确认帮助弹窗实际读取到的是新版手册正文，且新增归档截图资源可正常访问。文档改动未运行 pytest。
- 后续：如果后续继续调整主界面、归档页或后台布局，需要同步刷新用户手册中的截图和“当前还在完善中的入口”一节，避免文档再次落后于界面。

### 2026-05-07 - 主题切换改为独立 token 配置层

- 分支：`codex/stitch-theme-toggle`
- 请求：用户希望明暗切换采用主流方案，不再让主题实现看起来像“写两套界面代码”，而是把主题做成两套配置，切换时只变更配置状态。
- 背景：上一轮已经根据 Stitch 项目 `13610934974828210107` 接通了明暗切换，但 light/dark token 仍直接写在 `styles.css` 顶部，虽然没有复制界面结构，主题层和组件层还没有彻底分离。用户明确希望后续新界面沿用一套代码，只靠主题配置切换。
- 改动：先调研并对照 MDN 的 `prefers-color-scheme`、`color-scheme`、CSS custom properties，以及 Tailwind 官方 dark mode 文档所采用的根选择器 + 持久化偏好模式，确认当前项目最适合继续走“根节点主题属性 + 语义 token”路线；随后按 TDD 更新 `tests/test_frontend.py`，要求四个页面统一加载独立的 `theme-tokens.css`、声明 `meta color-scheme`，并把暗色 token 断言从 `styles.css` 移出；新增 `src/app/web/assets/theme-tokens.css`，把 Stitch 浅色/暗色配色抽成独立主题配置层，保留 `:root / :root[data-theme="light"] / :root[data-theme="dark"]` 三段结构，并补一个 `prefers-color-scheme` 的脚本失效兜底；收缩 `src/app/web/assets/styles.css`，只保留布局和组件样式以及非主题尺寸变量；更新 `src/app/web/assets/theme.js`，补充系统主题识别、显式主题偏好持久化、`matchMedia` 监听和 `setThemePreference` 能力；同步更新 `login.html`、`index.html`、`archive.html`、`admin.html`，全部改为先加载 `theme.js`，再加载 `theme-tokens.css` 与 `styles.css`。
- 验证：先运行 `uv run --no-sync pytest -q tests/test_frontend.py::test_frontend_login_page_and_assets`，确认新增 `theme-tokens.css` 断言在改动前失败；完成实现后重跑同一测试通过，再运行 `uv run --no-sync pytest -q tests/test_frontend.py tests/test_auth_login.py tests/test_admin_analytics.py`，结果为 `7 passed, 80 warnings`。额外使用本机已有的 `http://127.0.0.1:8018` 预览服务，通过 Playwright 实际验证“无持久化偏好时默认浅色、点击主题按钮后切到暗色、归档页和后续登录页继承已保存主题”，并新增 `output/playwright/theme-home-token-dark.png` 作为本轮重构后的界面复核图。
- 后续：现在页面代码已经和主题配置彻底分层；如果后续继续吃 Stitch 新稿，优先只更新 `theme-tokens.css` 中的语义值，不要把颜色重新写回组件样式文件。

### 2026-05-07 - 按 Stitch 稿落地主界面明暗主题切换

- 分支：`codex/stitch-theme-toggle`
- 请求：用户回到 `main` 后，提供 Stitch 项目 `13610934974828210107`，要求按其中最新的明暗切换图标和配色说明，为现有前端写一套可持久化的浅色/暗色主题切换功能。
- 背景：当前主界面和归档页顶部只有明暗切换占位按钮，没有真正切换配色；登录页和后台虽然与主界面共用 `styles.css`，但没有统一的主题状态管理。开始改动前按约定执行 `git pull --ff-only`，但本地 `main` 的远端跟踪配置指向 `refs/heads/main`，而当前远端未返回该引用，因此拉取失败；本轮功能分支基于当前本地 `main` 切出继续开发。
- 改动：先按 TDD 更新 `tests/test_frontend.py`，要求 `login/home/archive/admin` 全部引入共享主题脚本，主界面和归档页的顶部按钮改成真实 `data-theme-toggle`，并校验新增暗色 token；新增 `src/app/web/assets/theme.js`，统一管理主题读取、系统偏好兜底、`localStorage` 持久化、`reading-theme-change` 事件派发，以及 Stitch 风格的太阳/月亮图标切换；更新 `src/app/web/index.html`、`archive.html`、`login.html`、`admin.html`，在样式表前注入主题脚本，避免首屏明暗闪烁；更新 `src/app/web/assets/app.js` 与 `archive.js`，把顶部主题按钮从“功能正在实现中”占位改成真实切换逻辑，并通过状态位反馈“已切换到暗色/已切换到浅色”；重构 `src/app/web/assets/styles.css` 的颜色系统，补齐浅色/暗色语义变量，把工作台、归档页、登录页、帮助弹窗和后台统计页的主要面板、按钮、输入框、边线、阴影全部挂到同一组 token 上，暗色值以 Stitch 暗色稿中的 `#131313 / #1c1b1b / #d5c69d / #3c4e3a` 等为核心。
- 验证：先运行 `uv run --no-sync pytest -q tests/test_frontend.py::test_frontend_login_page_and_assets`，确认主题脚本缺失时断言如预期失败；实现后运行 `uv run --no-sync pytest -q tests/test_frontend.py tests/test_auth_login.py tests/test_admin_analytics.py`，结果为 `7 passed, 80 warnings`，warnings 均为仓库既有的 LangGraph typing warning。额外使用本机已有的 `http://127.0.0.1:8018` 预览服务，以 Playwright 实际登录、切换主题、访问 `/archive` 与 `/__admin`，确认 `login -> home -> archive -> admin` 的主题状态可持续同步，并生成 `output/playwright/theme-login-light.png`、`theme-home-dark.png`、`theme-archive-dark.png`、`theme-admin-login-dark.png`、`theme-admin-dark.png`、`theme-login-dark-persisted.png` 供人工复核。
- 后续：本轮没有继续调整布局结构，只补齐了 Stitch 指定配色下的主题状态流转；如果后续 Stitch 再细化暗色稿中的 hover、focus 或移动端主题表现，优先继续沿用 `theme.js + styles.css token` 这一套集中式方案收口。

### 2026-05-07 - 归档页按主界面统一骨架并改为分栏详情

- 分支：`codex/archive-screen-from-stitch`
- 请求：用户要求归档页和主界面保持同一套主框架与左侧标签尺寸，只保留左侧 `主界面/归档`、左下 `帮助/退出登录`，移除顶部重复标签，补成太阳/月亮风格的明暗切换图标，并把归档页改成与 Stitch 项目 `13610934974828210107` 一致的“中间列表、右侧详情”分栏布局，右侧详情拆成“阶段性总结”和“来源会话聊天记录”两部分。
- 背景：上一轮虽然已经把 `/archive` 做成独立页面，也统一了部分中文标签，但整体骨架和主界面还不完全一致；同时归档内容仍然偏“整页展开”，没有按 Stitch 稿中的 master-detail 结构展示。
- 改动：先按 TDD 更新 `tests/test_frontend.py`，把归档页静态契约改成与主界面共用 `workspace-shell / app-rail / context-panel / stage-panel` 骨架，并新增对主题图标按钮、列表区、右侧详情区、来源会话消息区的断言；随后重写 `src/app/web/index.html` 的顶部图标按钮，把原本文字占位改成太阳/月亮和用户图标，同时保留 `就绪` 状态位；重写 `src/app/web/archive.html`，让它与主界面使用同一套左侧标签栏和顶部结构，中间栏承载归档搜索、筛选、排序和列表，右侧承载详情；重写 `src/app/web/assets/archive.js`，把交互从“整体归档视图/弹窗详情”改成“点左中栏列表，右侧即时更新详情”，并新增按 `source_session_id` 拉取真实聊天记录、缓存消息和防止旧请求覆盖当前详情的逻辑；补齐 `src/app/web/assets/styles.css`，让归档页中栏和右栏的留白、字号、卡片边距、激活态、消息气泡样式与主界面尽量对齐，同时移除旧 `archive-shell / archive-topbar / archive-detail-modal` 等结构性样式依赖。
- 验证：运行 `uv run --no-sync pytest -q tests/test_frontend.py tests/test_auth_login.py tests/test_admin_analytics.py`，结果为 `7 passed, 80 warnings`，warnings 均为仓库既有的 LangGraph typing warning；另外使用本地预览服务配合 Edge 无头模式生成 `output/playwright/home-unified-layout.png` 与 `output/playwright/archive-unified-layout.png`，人工比对主界面和归档页的左侧栏宽度、按钮层级和分栏结构。
- 后续：本轮没有修改数据库代码；Windows 本地数据库连不上仍然是既有配置问题，根因保持不变：默认配置指向 `mysql-latest:3306`，该 Docker 网络别名在当前本机环境不可解析、也没有本地 MySQL 监听可接管。

### 2026-05-07 - 统一主界面与归档页框架并排查 Windows 本地数据库连接失败

- 分支：`codex/archive-screen-from-stitch`
- 请求：用户要求把主界面和归档页收回同一套主框架，左侧仅保留“主界面/归档”，左下仅保留“帮助/退出登录”，顶部删除重复页签，统一改成中文，并保留状态提示“就绪”；同时排查 Windows 本地启动时数据库连不上的原因，但先不要改数据库相关代码。
- 背景：上一轮独立归档页已经按 Stitch 稿拆出了 `/archive`，但归档页仍保留了额外的左侧入口、顶部重复页签和英文标签，导致与主界面框架不一致；当前默认配置 `src/app/config.yaml` 仍把数据库指向 `mysql-latest:3306`，需要确认在 Windows 本地环境里到底是配置问题、主机名解析问题还是服务未启动。
- 改动：先按 TDD 更新 `tests/test_frontend.py`，新增对主界面和归档页统一框架的静态断言，要求页面不再显示 `Main Workspace`、`Archive`、`Reading`、`Insights`、`History`、`Admin`、`Settings`、`Start New Session` 等旧入口，且新增顶部 `theme-toggle/user` 占位和状态位“就绪”；随后重写 `src/app/web/index.html` 与 `src/app/web/archive.html`，统一左侧导航、左下角入口和顶部结构，并把页面里剩余可见标签改成中文；同步调整 `src/app/web/assets/archive.js`，移除旧归档页中已删除的顶部和侧栏按钮引用，改为让“明暗切换/用户功能”占位使用顶部状态位反馈“功能正在实现中”；补充 `src/app/web/assets/styles.css`，为两页共用的顶部按钮和状态区新增样式，并移除/替换掉与旧归档页标签区相关的布局规则。
- 验证：先运行 `uv run --no-sync pytest -q tests/test_frontend.py::test_frontend_login_page_and_assets`，观察到旧英文导航和旧顶部标签导致的预期失败；完成页面与样式修改后重新运行同一测试通过；随后运行 `uv run --no-sync pytest -q tests/test_frontend.py tests/test_auth_login.py tests/test_admin_analytics.py`，结果为 `7 passed`、`80 warnings`（均为既有 LangGraph typing warning）。数据库排查方面，读取 `src/app/config.yaml` 与 `src/app/config.docker.yaml` 后确认默认数据库目标为 `mysql-latest:3306`；本机环境中 `docker` 命令不可用，且 `Get-NetTCPConnection` 未发现 `3306/3307` 监听；使用 `socket.getaddrinfo('mysql-latest', 3306)` 直接复现主机名解析失败；再通过 `TestClient` 登录后请求 `/users/current`，实际拿到 `pymysql.err.OperationalError: (2003, "Can't connect to MySQL server on 'mysql-latest' ([Errno 11001] getaddrinfo failed)")`，确认真正失败点是 Windows 本机无法解析并连接 Docker 网络别名 `mysql-latest`。
- 后续：前端结构这轮已经按用户要求统一；数据库问题暂未改代码，当前结论是默认配置依赖 Docker 网络中的 `mysql-latest` 主机名，而 Windows 本地环境既没有可解析该别名的网络，也没有本机可用的 MySQL 监听，因此任何首次访问用户/会话接口时都会报同样的连接错误。若后续要让 Windows 本地可直接运行，需要在“运行方式/配置”层面选择具体方案后再动手。

### 2026-05-07 - 按指定 Stitch 项目重构独立归档页

- 分支：`codex/archive-screen-from-stitch`
- 请求：用户提供已有的 Stitch 项目 `13610934974828210107`，要求按其中现成的“归档中心”页面实现新的前端归档界面，并与主工作台中的会话历史彻底分开。
- 背景：主工作台前一轮已经把 `Archive` 入口从会话侧栏独立出来，并新增了 `/archive` 路由；但最初参考的是误建的临时 Stitch 项目，布局是三栏 master-detail 方案，不符合用户已有 Stitch 项目里真正的归档页。用户随后提供了正确的 Stitch 项目 ID 和 screen ID `9361eade74ce4abb8a37cf298d0499b9`，因此本轮需要把归档页改回与现有 Stitch 稿一致的“左侧固定导航 + 顶部工具栏 + 书籍筛选栏 + 右侧归档卡片网格”结构。
- 改动：保留并继续使用 `src/app/api/routes.py` 中新增的 `/archive` 页面路由；保留 `src/app/web/index.html` 中通往独立归档页的入口，以及 `src/app/web/assets/app.js` 里通过 `thread_id` 查询参数回到原会话的逻辑；重写 `src/app/web/archive.html`，改成与用户 Stitch 稿一致的独立归档页骨架；重写 `src/app/web/assets/archive.js`，把归档列表改成按状态、书籍、搜索词和排序方式驱动的卡片网格，并把“查看详情”改为弹窗；重写 `src/app/web/assets/styles.css` 中归档页的大段样式，移除旧版 `archive-browser`、`archive-detail-panel` 等遗留布局，补齐新版固定边栏、顶栏、筛选列、卡片网格和详情弹窗的响应式规则；补充卡片标题、摘要和引文的行数裁切，避免长归档把卡片高度撑爆；同步更新 `tests/test_frontend.py`，把静态断言从旧归档布局切换到新的 Stitch 归档页契约。
- 验证：先按 TDD 思路更新 `tests/test_frontend.py`，让它断言新的归档页结构和旧类名已移除；运行 `uv run --no-sync pytest -q tests/test_frontend.py::test_frontend_login_page_and_assets`，先看到因旧样式残留导致失败，再清理 `styles.css` 响应式遗留后重新通过；随后运行 `uv run --no-sync pytest -q tests/test_frontend.py tests/test_auth_login.py tests/test_admin_analytics.py`，结果为 `7 passed`、`80 warnings`（均为既有 LangGraph typing warning）；另外临时使用 `runtime/archive-preview-config.yaml` 以 `auth=false + LLM_BACKEND=mock` 在本机启动预览服务，并用本机 Edge 无头模式生成 `output/playwright/archive-stitch-implementation.png`，人工确认归档页已经接近 Stitch 稿的整体布局与层级。
- 后续：本轮只处理了用户指定的归档页，不同步 Linux 部署分支；如后续需要继续按 Stitch 细化归档页，优先收口空状态、多归档时的卡片组合节奏，以及与真实数据规模对应的筛选/导出体验。

### 2026-05-07 - 修复帮助弹窗读取说明书失败（镜像缺失 docs）

- 分支：`codex/linux-local-deployment`
- 请求：排查并修复前端点击“帮助”后提示“读取说明书失败”的问题。
- 背景：帮助接口 `/help/user-manual` 在后端会读取 `docs/user-manual.md`；但镜像构建时 `.dockerignore` 排除了 `docs`，导致容器内 `/app/docs` 缺失。
- 改动：修改 `.dockerignore`，移除对 `docs` 的排除，确保用户手册和手册截图资源进入镜像；重建并重启 `reading-app` 容器。
- 验证：容器内已存在 `/app/docs/user-manual.md`；登录后访问 `/help/user-manual` 返回 `200` 且正确输出手册 HTML；访问 `/help/assets/images/user-manual/login.png` 返回 `200`，图片可读。
- 后续：如需继续减小镜像体积，可后续改为保留 `docs` 的同时只显式包含 `user-manual.md` 与 `docs/images/user-manual/`。

### 2026-05-07 - 规范代码分支合并流程并同步 Windows 部署分支

- 分支：`codex/help-manual-modal`
- 请求：用户要求把“代码改动从 main 切分支、开发完成后先同步最新 main 再合并、然后再把 main 合回 Windows 本机部署分支、最后回到 main”的流程写进 `AGENTS.md`，并按该规则完成本轮帮助弹窗分支的合并。
- 背景：当前帮助弹窗功能已经在 `codex/help-manual-modal` 提交；仓库中还保留了本机 Windows 部署分支 `codex/windows-local-deployment`，用户明确表示 Linux 部署分支本轮先不用处理，因此需要把“只同步 Windows 部署分支”写成项目协作规则。
- 改动：更新 `AGENTS.md`，新增“分支与合并约定”，明确代码改动默认从最新 `main` 切分支、提交说明要带详细正文、合并时先回 `main` 拉最新代码，再合并功能分支，然后切到 `codex/windows-local-deployment` 合并 `main`，最后回到 `main`；随后按这套规则把 `codex/help-manual-modal` 合并进 `main`，再把更新后的 `main` 合并进 `codex/windows-local-deployment`，最后切回 `main`。
- 验证：沿用帮助弹窗分支上已通过的 `uv run --no-sync pytest -q tests/test_frontend.py tests/test_auth_login.py tests/test_admin_analytics.py` 作为功能验证；分支合并前后分别执行 `git status --short --branch`、`git pull --ff-only` 和分支切换/合并命令，确认工作区干净、主分支最新、Windows 部署分支已同步。
- 后续：Linux 部署分支本轮未处理；如果后续 Linux 也要跟随主分支同步，建议在用户确认后再把 Linux 分支同步步骤写入 `AGENTS.md`。

### 2026-05-07 - 主界面增加帮助按钮与用户手册弹窗

- 分支：`codex/windows-local-deployment`
- 请求：用户要求按 Stitch 的底部帮助位，在主工作台增加一个 `Help/帮助` 按钮，点击后以弹窗形式直接展示 `docs/user-manual.md`，并支持关闭弹窗，整体风格保持与现有 UI 接近。
- 背景：当前主界面左下只保留了 `退出登录`，没有帮助入口；`docs/user-manual.md` 已经是最新的用户说明，但前端没有内置查看能力，也没有对 `docs/images/user-manual/` 下截图做可访问路由。
- 改动：在 `src/app/web/index.html` 新增左下 `帮助` 按钮和帮助弹窗结构；在 `src/app/web/assets/app.js` 增加手册加载、首次懒加载缓存、关闭按钮、点击遮罩关闭、`Esc` 关闭和失败重试逻辑；在 `src/app/web/assets/styles.css` 新增帮助弹窗与手册阅读样式；新增 `src/app/services/help_manual.py`，以轻量 Markdown 渲染器把 `docs/user-manual.md` 转成 HTML 片段，并在 `src/app/api/routes.py` 增加 `/help/user-manual` 和 `/help/assets/{asset_path}` 两个受登录保护的接口；同步更新 `tests/test_frontend.py`，覆盖帮助按钮、弹窗骨架、手册 HTML 接口和截图资源访问。
- 验证：先按 TDD 方式补充 `tests/test_frontend.py` 并运行 `uv run --no-sync pytest -q tests/test_frontend.py::test_frontend_login_page_and_assets`，确认新断言先失败；实现后重跑该测试通过。随后运行 `uv run --no-sync pytest -q tests/test_frontend.py tests/test_auth_login.py tests/test_admin_analytics.py`，结果为 7 passed、80 warnings。额外使用临时 `runtime/manual-help-config.yaml` 以 `memory/local + LLM_BACKEND=mock` 启动本地服务 `http://127.0.0.1:8017`，通过 Playwright 实际登录、点击 `帮助`、确认手册正文与截图加载、再点击 `关闭` 验证弹窗行为，并保存 `output/playwright/help-button-page.png`、`help-modal-open.png` 供人工复核。
- 后续：当前帮助弹窗使用的是项目内轻量 Markdown 渲染器，已覆盖现有用户手册的标题、列表、段落、行内代码和图片；如果后续手册格式明显扩展为表格、引用块或更复杂嵌套结构，可再考虑引入更完整的 Markdown 渲染方案。

### 2026-05-06 - 更新用户手册并重拍最新界面截图

- 分支：`codex/update-user-manual-new-screenshots`
- 请求：用户要求按当前前端和功能状态重写一版面向最终用户的说明书，并换成最新截图，同时明确哪些功能已经可用、哪些还在开发中。
- 背景：现有 `docs/user-manual.md` 和 `docs/images/user-manual/` 仍沿用上一版截图与说明，没有反映最新 Stitch 风格界面，也没有明确标出 `Archive`、`Insights`、`History` 这些占位入口的当前状态。
- 改动：重写 `docs/user-manual.md`，按“这是什么工具、当前可用功能、主工作台布局、推荐使用方式、管理员后台、正在开发中的功能、常见问题”重新组织内容；刷新 `docs/images/user-manual/login.png`、`chat.png`、`admin.png` 三张截图，截图内容改为当前登录页、三栏工作台以及带长期事实/结构化记忆的后台页面。
- 验证：为避免依赖 MySQL/MinIO，临时使用 `runtime/manual-config.yaml` 以 `memory/local + LLM_BACKEND=mock` 启动本地服务 `http://127.0.0.1:8016`；用 Playwright CLI 重新登录、发送示例消息、执行一次归档、进入后台后拍摄新图；人工复核三张截图与当前界面一致。文档改动未运行 pytest。
- 后续：若后续继续调整界面文案、布局或将 `Archive/Insights/History` 接通真实功能，需要同步刷新用户手册截图和“正在开发中”一节，避免图文不一致。

### 2026-05-06 - 切换到本机 Docker MySQL/MinIO 同网配置

- 分支：`main`
- 请求：把应用配置改为使用本机 Docker 内的 `mysql`、`minio` 容器，并尽量保证与应用容器在同一网络。
- 背景：仓库原配置的数据库和对象存储指向 `101.43.92.199`；本机已存在 `latest-test-net` 网络以及 `mysql-latest`、`minio-latest` 容器。
- 改动：更新 `src/app/config.yaml` 与 `src/app/config.docker.yaml`，将 MySQL 主机改为 `mysql-latest:3306`，MinIO endpoint 改为 `http://minio-latest:9000`，并保留用户提供的 LLM/Auth/Admin 配置；更新 `.workflow/gitee-go.yml`，新增 `APP_NETWORK/MYSQL_CONTAINER/MINIO_CONTAINER` 变量，部署阶段自动校验并连接网络后以 `--network` 启动 `reading-app`；同步更新 `README.md` 的流水线变量说明。
- 验证：重建镜像并以 `--network latest-test-net` 启动容器；日志确认读取 `config.docker.yaml` 且启用 `mysql/minio` 后端；执行 `docker exec reading-app python -c ...` 验证 `mysql_ok (1,)`、`minio_ok True`；`curl http://127.0.0.1:8000/` 返回 `303`（登录跳转）。
- 后续：流水线中 `DOCKER_REGISTRY_PASSWORD` 与 `HOST_GROUP_ID` 仍需在 Gitee Go 控制台填写真实值；若服务器对外访问 MinIO 不是本机，请按实际域名/IP 调整 `public_base_url`。

### 2026-05-06 - 容器化部署并本机启动验证

- 分支：`main`
- 请求：用户提供 Gitee 仓库地址与凭据，要求拉取代码、打包镜像并在 Docker 中运行。
- 背景：当前运行环境宿主机无 `git`，`yum install git` 受镜像源 502/超时影响失败；仓库中无现成 `Dockerfile`；项目为 Python/FastAPI，默认配置会走 MySQL/MinIO 与登录保护。
- 改动：通过 `alpine/git` 容器完成仓库拉取；新增 `Dockerfile`、`.dockerignore`、`src/app/config.docker.yaml`；首次镜像构建因 `files.pythonhosted.org` 超时失败后，将 Docker 构建改为清华 PyPI 源；修复容器启动路径（新增 `PYTHONPATH=/app/src`）；补齐 `APP_CONFIG_PATH` 在主配置加载中的生效逻辑（`src/app/config_utils.py`），并以 `APP_CONFIG_PATH=/app/src/app/config.docker.yaml` 成功启动 `reading-app`（`0.0.0.0:8000->8000`）；新增 `.workflow/gitee-go.yml`（镜像构建 + 主机部署模板）并在 `README.md` 增补 Gitee Go 使用说明。
- 验证：执行 `docker build -t reading:latest /root/reading` 成功；执行 `docker run -d --name reading-app -p 8000:8000 -e LLM_BACKEND=mock -e APP_CONFIG_PATH=/app/src/app/config.docker.yaml reading:latest` 成功；`curl http://127.0.0.1:8000/` 返回 `200`；容器日志确认读取 `config.docker.yaml`，并使用 `auth=false`、`database=memory`、`storage=local`。
- 后续：若要在生产环境启用登录保护和持久化存储，需要按环境再提供生产配置文件并通过 `APP_CONFIG_PATH` 指定。

### 2026-05-06 - 占位标签补“功能正在实现中”提示

- 分支：`codex/show-coming-soon-on-placeholder-tabs`
- 请求：用户忘记当前密码，同时希望前端那些暂时点了没反应的标签在点击时明确提示“功能正在实现中”。
- 背景：当前主工作台保留了 `Archive`、`Insights`、`History` 等占位标签，但页面里还没有给这些入口接业务逻辑或点击反馈，容易让用户误以为界面失效；本轮只改前端占位交互，不改聊天、归档或后台接口。
- 改动：在 `src/app/web/index.html` 为未接功能的工作台标签补充 `data-coming-soon` 标记，并把顶部视图标签改为可点击按钮；在 `src/app/web/assets/app.js` 增加统一的占位功能提示逻辑，点击这些入口时会在状态位短暂显示“功能正在实现中”，同时保留原有聊天状态恢复；在 `src/app/web/assets/styles.css` 补充占位标签按钮样式；同步更新 `tests/test_frontend.py`，约束这些标签必须带有实现中反馈。
- 验证：先运行 `uv run --no-sync pytest -q tests/test_frontend.py::test_frontend_login_page_and_assets` 观察新增断言失败，再完成实现后重跑通过；随后运行 `uv run --no-sync pytest -q tests/test_frontend.py tests/test_auth_login.py tests/test_admin_analytics.py`，结果为 7 passed、80 warnings。
- 后续：本轮仅覆盖主工作台中现有的占位标签，若后续后台或其他页面继续保留未接通的按钮，可以复用同一套 `data-coming-soon` 机制补齐点击反馈。

### 2026-05-06 - 收口 Stitch 字体层级并移除界面图标

- 分支：`codex/rebuild-frontend-from-stitch`
- 请求：用户要求界面内不再显示品牌图标，只保留浏览器标签页 favicon，并继续把登录页、主工作台、后台的字体、字号和显示层级尽量对齐 `stitch_/` 的设计稿。
- 背景：上一轮已按 Stitch 稿完成三页前端重构，但登录卡片、主工作台标题、后台标题和侧边栏等位置的字号仍偏大，且品牌图标和若干消息/工具图标仍出现在界面上，和用户想要的“只在 tab 保留图标”的要求不一致。
- 改动：移除 `login.html`、`index.html`、`admin.html` 中所有可见品牌图标；删除 `app.js` 中聊天消息标签的 SVG 注入；按 `stitch_/quiet_reading_companion/DESIGN.md` 的 token 收紧 `styles.css` 中的标题字号、输入区字号、卡片圆角、侧栏宽度与标签字距，让 `login`、`main workspace`、`admin` 的视觉层级更接近 Stitch 原稿；同步更新 `tests/test_frontend.py` 对无图标界面和新布局尺寸的断言。
- 验证：运行 `uv run --no-sync pytest -q tests/test_frontend.py tests/test_auth_login.py tests/test_admin_analytics.py` 通过；本地启动 `uv run uvicorn app.main:app --app-dir src --host 127.0.0.1 --port 8014`（`LLM_BACKEND=mock`），用 Playwright 打开 `/login`、`/`、`/__admin` 复查，并保存 `output/playwright/login-refined.png`、`home-refined.png`、`admin-refined.png` 截图确认无界面图标残留且字号层级已收口。
- 后续：这一轮只做了桌面端视觉收口，移动端细节、空状态插画和更细的动态反馈仍可继续贴近 Stitch 稿。

### 2026-05-06 - 按 Stitch 稿重构前端布局

- 分支：`codex/rebuild-frontend-from-stitch`
- 请求：读取 `stitch_/` 中的 Stitch 设计输出，按该布局重构登录页、主工作台和管理员后台前端。
- 背景：当前产品已具备登录、聊天、会话切换、归档、上传文档和后台统计能力，但前端仍是较早期的轻量原生页面，布局与最新 Stitch 苹果感方案不一致；本轮只改前端展现和静态测试，不改后端接口契约。
- 改动：重写 `src/app/web/login.html`、`index.html`、`admin.html`，将主界面改为品牌导轨 + 阅读上下文栏 + 对话舞台的三栏结构；重写 `src/app/web/assets/styles.css`，建立基于 Stitch 设计稿的暖白、浅灰、石墨黑配色与 Newsreader/Inter/Manrope 排版系统；更新 `src/app/web/assets/app.js` 和 `admin.js` 的渲染结构，使会话、归档、消息流、长期事实和结构化记忆在新布局中正常呈现；同步更新 `tests/test_frontend.py` 的前端契约断言。
- 验证：运行 `uv run --no-sync pytest -q tests/test_frontend.py tests/test_auth_login.py tests/test_admin_analytics.py` 通过；本地启动 `uv run uvicorn app.main:app --app-dir src --host 127.0.0.1 --port 8014`（`LLM_BACKEND=mock`），用 Playwright 打开 `/login`、`/`、`/__admin` 做视觉检查，并实际发送一条消息验证聊天流在新布局下可用；修复了 `hidden` 属性被样式覆盖和底部输入区遮挡最新回复的问题后再次复验。
- 后续：本轮未接入 Stitch 生成的示例插图与假数据模块，只保留真实业务数据渲染；如后续需要进一步贴近 Stitch 成品，可继续补充空状态插画、移动端细节和更精细的动画。

### 2026-05-06 - 重写面向用户的说明书并补充截图

- 分支：`codex/user-facing-manual-with-screenshots`
- 请求：基于当前已更新功能，重写一份面向最终用户的使用说明，并尽量配截图。
- 背景：现有文档以开发说明为主，用户上手路径和新版功能（会话管理、归档、后台结构化记忆查看）缺少集中说明。
- 改动：新增 `docs/user-manual.md`，以用户视角整理“快速开始、主界面流程、归档说明、管理员后台与常见问题”；新增截图目录 `docs/images/user-manual/` 并写入 `login.png`、`chat.png`、`admin.png`；更新 `README.md` 文档导航，加入用户说明书入口。
- 验证：启动本地服务并通过 Playwright CLI 实际访问 `/login`、`/`、`/__admin` 采集截图；人工检查截图内容与说明文案一致。文档改动未运行 pytest。
- 后续：后续若主界面布局或交互文案变化，需要同步刷新 `docs/images/user-manual/` 截图，避免图文不一致。

### 2026-05-06 - 后台增加结构化记忆查看入口

- 分支：`codex/redesign-memory-system-design`
- 请求：继续补一个后台功能，用来直接查看 `memory_segments`、`phase_memories`、`long_term_facts`、`turn_memory_evaluations` 的实际内容。
- 背景：本分支已完成三层记忆系统实现，但隐藏后台仍只支持用户统计、会话统计和逐轮 turn 观测，尚不能直接查看结构化记忆表里的实际沉淀内容。
- 改动：新增后台接口 `GET /admin/users/{user_id}/long-term-facts` 与 `GET /admin/sessions/{session_id}/memory-records`；`ReadingService` 新增对应读取方法；后台页面 `admin.html`、`admin.js`、`styles.css` 新增“长期事实”和“结构化记忆”面板，直接展示长期事实内容，以及 `memory_segments`、`phase_memories`、`turn_memory_evaluations` 的原始 JSON；补充后台测试，验证生成 20 轮对话后可读到阶段性记忆、长期事实和单轮评估。
- 验证：运行 `uv run --no-sync pytest -q tests/test_admin_analytics.py tests/test_frontend.py` 通过。
- 后续：当前后台只提供只读查看，尚未支持按状态筛选长期事实、手动失效事实或按 segment 批量重算阶段性记忆。

### 2026-05-06 - 记忆系统三层重构实现

- 分支：`codex/redesign-memory-system-design`
- 请求：直接按设计和 implementation plan 落地三层记忆系统，包括阶段性记忆、工作记忆、长期事实记忆，以及每轮固定格式的记忆评估输出。
- 背景：本分支已完成设计文档与实现计划；现有普通聊天仍主要依赖 `chat_messages` 最近上下文和轻量 `MemoryRepository`，尚未具备 segment、20 轮阶段总结、长期事实版本化和异步记忆沉淀主链路。
- 改动：扩展 `domain.models` 增加 `MemorySegment`、`PhaseMemory`、`LongTermFact`、单轮评估结果与记录、归档 segment 边界字段；新增 `StructuredMemoryRepository` 及其 InMemory/MySQL 实现；新增同步聊天图与异步记忆图、后台任务执行器；扩展 `ReadingCoachLLM` 与 prompt 模板，支持单轮记忆评估、阶段总结和手动归档总结；`ReadingService` 改为先装配工作记忆再回答，并在回复后异步沉淀单轮评估/长期事实/阶段性记忆，手动归档时关闭当前 segment；新增 `tests/test_memory_repository.py`、`tests/test_llm_memory_eval.py`、`tests/test_chat_pipeline.py`、`tests/test_memory_pipeline.py`，并更新现有归档相关测试与文档。
- 验证：运行 `uv run --no-sync pytest -q tests/test_memory_repository.py tests/test_llm_memory_eval.py tests/test_chat_pipeline.py tests/test_memory_pipeline.py tests/test_api.py tests/test_websocket_chat.py tests/test_user_sessions.py` 通过；随后运行 `uv run --no-sync pytest -q` 做完整回归。
- 后续：当前异步沉淀仍使用进程内线程池，尚未接入外部任务队列；旧 `MemoryRepository` 和成长卡片流程仍保留兼容，后续如要彻底收敛可再统一到新结构化记忆模型。

### 2026-05-06 - 记忆系统实现计划

- 分支：`codex/redesign-memory-system-design`
- 请求：在记忆系统重构设计确认后，继续输出可执行 implementation plan，明确文件边界、任务拆分和验证路径。
- 背景：本分支已提交三层记忆系统设计 spec，约束已经明确为“20 个完整 turn 自动阶段总结、手动归档优先截断 segment、长期事实采用候选事实 + confidence/evidence + 可失效版本化”。
- 改动：新增 `docs/superpowers/plans/2026-05-06-memory-system-redesign.md`，把实现拆成结构化记忆模型、MySQL 仓储、记忆评估 prompt、同步聊天图、异步记忆图、手动归档闭环和最终验证 7 个任务，并为每个任务补充测试入口、实现骨架和中文提交建议。
- 验证：本轮为计划文档改动，未运行 pytest；通过对照 spec 检查任务覆盖面，确认已经覆盖 segment、阶段性记忆、工作记忆拼装、长期事实版本化、归档截断和 HTTP/WS 主链路。
- 后续：待用户选择执行方式后，再按该计划进入实现；本轮未开始代码功能开发，也未创建新的数据库表或 LangGraph 节点。

### 2026-05-06 - 记忆系统三层重构设计

- 分支：`codex/redesign-memory-system-design`
- 请求：重新设计记忆系统，拆分阶段性记忆、工作记忆和长期事实记忆，并明确每轮对话的结构化记忆评估与提示词调整方向。
- 背景：当前系统的普通聊天主要依赖 `chat_messages` 最近上下文和轻量 `MemoryRepository` 摘要；已有手动归档 `UserArchive`，但还没有以 20 轮为边界的自动阶段性记忆、segment 概念或长期事实记忆版本化模型。
- 改动：新增记忆系统重构设计文档 `docs/superpowers/specs/2026-05-06-memory-system-redesign-design.md`，明确 segment 边界、同步图与异步图拆分、阶段性记忆/工作记忆/长期事实记忆的数据模型、固定 JSON 评估结构、提示词拆分、手动归档与自动阶段总结关系，以及对 `ReadingService`、`ChatRepository` 和 LLM prompt 的重构方向；在 `CONTRIBUTING.md` 追加本轮设计记录。
- 验证：本轮为设计文档改动，未运行 pytest；通过人工复核文档结构、字段命名、边界条件和与现有仓库模块的映射关系确认内容一致。
- 后续：待用户审阅并确认该 spec 后，再进入 implementation plan 阶段；本轮未开始代码实现，也未落地数据库表、LangGraph 节点或提示词模板。

### 2026-05-05 - 运行时业务文档统一进对象存储

- 分支：`codex/store-runtime-artifacts-in-minio`
- 请求：把本地生成保存的业务文档尽量统一放进 MinIO，重点处理 `runtime` 目录中的可迁移文件，并设计易于查找和迁移的对象路径。
- 背景：当前分支上仍带有上一轮尚未提交的会话假删除与当前会话归档改动；已有文档上传和用户归档支持 MinIO，但 trace 仍按 `thread_id` 追加写入 `runtime/traces/*.md`，本地回退目录也仍混用 `runtime/uploads`。
- 改动：新增 `TraceStorage`，把每次 HTTP/WS 聊天生成的 trace 改为单独 Markdown 对象，路径为 `<object_prefix>/traces/<thread_id>/YYYY/MM/DD/<timestamp>-<request_id>-<trace_id>.md`；`create_app()` 默认装配时显式注入基于项目 `storage` 配置的 `ArchiveStorage` 与 `TraceStorage`，让生产默认直接走 MinIO；把文档上传、用户归档和 trace 的本地回退根目录统一为 `runtime/storage`，保持与对象存储同构；更新 README 和后端文档，明确开发时手工重定向出的 `runtime/*.log` 不属于业务对象存储范围。
- 验证：先写失败测试确认缺少 `TraceStorage` 导致 `ModuleNotFoundError`；实现后运行 `uv run pytest -q tests/test_trace_logging.py tests/test_storage_config.py`，结果 4 passed、10 warnings。
- 后续：如后续要把后台统计导出、归档附件或其他生成物也迁入对象存储，可继续沿用 `reading-growth/<type>/...` 前缀规则；历史 `runtime/traces/` 旧文件若要补迁移，可再增加一次性迁移脚本。

### 2026-05-04 - 会话假删除与当前会话读书归档

- 分支：`codex/archive-memory-and-soft-delete-sessions`
- 请求：用户要求会话可删除但后端假删除，并重新设计读书归档为当前会话阶段性总结，前端可查看全部用户级归档。
- 背景：已按 `AGENTS.md` 读取协作约定；当前主界面此前去掉了旧成长卡片入口，本轮先按用户确认的“方案 1”实现最小版，只归档当前会话，不做跨会话历史记忆检索。
- 改动：新增 `UserArchive` 模型和 `ArchiveStorage`，按 `<object_prefix>/archives/<user_id>/YYYY/MM/DD/<archive_id>.json` 保存归档 JSON；`chat_sessions` 增加 `is_deleted/deleted_at` 并在列表和后台统计中默认过滤；新增 `DELETE /threads/{thread_id}`、`POST /threads/{thread_id}/archive`、`GET /archives`；`/chat` 和 `/ws/chat` 遇到明确归档触发语时生成当前会话归档；主界面新增“归档当前想法”、读书归档列表和会话删除按钮；更新 README、后端/前端文档和设计说明。
- 验证：先写失败测试确认缺失接口为 404，随后实现并运行目标测试通过：`uv run pytest -q tests/test_user_sessions.py::test_delete_thread_soft_deletes_session_but_keeps_messages_for_backend tests/test_api.py::test_archive_current_thread_persists_user_archive_payload tests/test_frontend.py::test_frontend_login_page_and_assets`，结果 3 passed；新增 WebSocket 归档触发测试 `uv run pytest -q tests/test_websocket_chat.py::test_websocket_chat_archive_intent_creates_user_archive`，结果 1 passed。
- 后续：后续可把归档从“当前会话总结”升级为“当前会话 + 相关历史记忆”的综合沉淀，并增加归档搜索、恢复会话和用户切换后的隔离展示。

### 2026-05-04 - 优化浏览器标签页 favicon

- 分支：`codex/improve-tab-favicon`
- 请求：用户澄清需要的是网页标签页上固定显示的 icon，而不是页面里的品牌图案，需要重新设计。
- 背景：当前 `main` 已包含 `favicon.svg` 引用，但原图标细节偏多，更适合页面展示，不适合浏览器标签页的 16x16/32x32 小尺寸显示。
- 改动：重绘 `src/app/web/assets/favicon.svg`，改为高对比深色底、粗线开书轮廓和右上角对话点，降低细节密度；补充前端测试，断言 favicon 文件包含标签图标标题和说明。
- 验证：本轮后续运行前端静态测试和空白检查。
- 后续：如需兼容极旧浏览器，可后续再导出 `.ico` 版本。

### 2026-05-04 - 改为使用现有 PNG favicon 并补根路径兼容

- 分支：`codex/improve-tab-favicon`
- 请求：用户反馈标签页图标仍未显示，要求直接改为使用 `src/app/web/assets` 目录中的 `favicon.png`。
- 背景：当前分支已重绘过 `favicon.svg`，但浏览器标签页实际显示受缓存、浏览器兼容性和根路径 favicon 请求行为影响；仓库目录中已有一个可直接使用的 `favicon.png`。
- 改动：把主页、登录页和后台页的 `<link rel="icon">` 全部改为 `type=\"image/png\"` 指向 `/assets/favicon.png`；新增后端 `/favicon.ico` 兼容路由，直接返回同一 PNG 文件；更新前端测试，改为校验 `/assets/favicon.png` 和 `/favicon.ico` 都可返回 `image/png`。
- 验证：本轮后续运行前端静态测试和空白检查。
- 后续：如浏览器仍显示旧图标，需清理标签页缓存或强制刷新后再次验证。

### 2026-05-04 - 增加注释约定并补齐前端关键注释

- 分支：`codex/add-site-icon-simplify-ui`
- 请求：在 `AGENTS.md` 中加入“每次完成代码后都应加注释”的要求，并给当前代码中缺少注释的部分补上详细注释，随后合并到主分支。
- 背景：本轮继续在同一工作分支上处理，分支中已包含尚未提交的主界面图标和设置区精简改动；用户本次要求和当前分支的前端改动直接相关，因此不再拆新分支。
- 改动：在 `AGENTS.md` 的“开发约定”中新增代码完成后补充关键逻辑注释的规则；为 `src/app/web/assets/app.js` 的会话状态、超时请求、WebSocket 流式处理、发送流程、上传流程和输入框自适应逻辑补充说明性注释；为 `src/app/web/assets/styles.css` 增加样式区块级注释；为 `tests/test_frontend.py` 增加测试意图注释；同步更新登录保护测试，使其断言主界面不再展示归档按钮。
- 验证：先运行目标前端测试通过；随后运行完整 `uv run pytest -q` 时发现 `tests/test_auth_login.py` 仍断言旧的 `generate-card-btn`，已更新为新的主界面契约。本轮后续会重新运行完整测试，并在合并前后分别校验。
- 后续：需要把当前分支全部改动一并提交、合并到 `main`，再做一次合并后验证。

### 2026-05-04 - 主界面增加图标并精简设置区

- 分支：`codex/add-site-icon-simplify-ui`
- 请求：为网站设计并接入一个可显示的图标，同时去掉主界面的会话、后端地址和归档模式设置。
- 背景：已按约定读取 `AGENTS.md` 和本文件；当前分支上有上一轮未提交的文档约定改动，因此直接将工作分支改名为本轮任务分支继续处理，避免丢失协作规则更新。现有主页侧边栏包含会话 ID、后端地址、归档模式和成长卡片列表，前端同源访问已足够，不再需要把后端地址暴露给用户。
- 改动：新增 `src/app/web/assets/favicon.svg`，用“书本 + 对话心形”符号作为站点 favicon，并在主页、登录页、后台页的品牌区复用；移除主页中的会话输入框、后端地址输入框、归档模式下拉框、生成成长卡片按钮、刷新卡片按钮和成长卡片列表；前端 `app.js` 改为内部维护 `thread_id`、固定使用同源 HTTP/WebSocket 地址，并删掉成长卡片刷新/生成逻辑；同步精简主页样式、前端测试断言、README 和前端开发文档。
- 验证：先运行 `uv run pytest -q tests/test_frontend.py::test_frontend_login_page_and_assets`，第一次因旧 `uvicorn` 进程占用 `.venv` 中 `xxhash` 扩展导致环境写入失败，已停止本项目 `127.0.0.1:8012` 的旧进程后重试；第二次测试暴露为测试中伪造 session cookie 无法通过真实认证，随后改为先请求 `/auth/login` 获取合法登录态；最终同一前端测试通过，结果为 1 passed、20 warnings；`git diff --check` 无空白错误，仅提示 Windows 换行转换。
- 后续：本轮仅移除了主界面的归档入口，未删除后端成长卡片接口和后台统计能力；如后续希望彻底下线归档能力，需要再做接口和服务层收敛。

### 2026-04-30 - 增加中文提交描述约定

- 分支：`codex/add-chinese-commit-message-rule`
- 请求：用户要求在 `AGENTS.md` 中补充每次 git 提交描述都用中文书写。
- 背景：已按约定读取 `AGENTS.md` 和本文件，确认当前 `main` 与 `origin/main` 同步，并从最新代码创建本轮文档分支。
- 改动：在 `AGENTS.md` 的“开发约定”中新增 git 提交描述规则，要求提交标题和正文都使用中文；同时保留命令、路径、分支名或英文错误信息的原文引用空间。
- 验证：文档约定改动，未运行 pytest；通过文件内容检查确认规则和本处理记录已写入。
- 后续：后续提交应遵守中文提交描述约定。

### 2026-04-30 - 修复前端发送框被裁剪

- 分支：`codex/fix-chat-connection-error`
- 请求：用户反馈主界面的发送框不见了，前端看不到输入区域。
- 背景：本轮继续在当前修复分支上处理；通过 Playwright 复现发现 `textarea` 和“发送”按钮仍在 DOM 中，但 `.chat-panel` 被浏览器按内容撑到约 995px，高于 720px 视口；外层 `.app-shell` 设置了 `overflow: hidden`，导致底部 composer 被裁掉。第一轮只给 `.chat-panel` 和 `.chat-stream` 加收缩约束后仍未解决，进一步确认根因是 `.app-shell` 的隐式 grid 行仍按内容高度计算。
- 改动：给 `.app-shell` 明确设置 `grid-template-rows: minmax(0, 1fr)`；给 `.chat-panel` 增加 `min-height: 0`、`height: 100%` 和 `overflow: hidden`；给 `.chat-stream` 增加 `min-height: 0`，让聊天流成为可滚动区域并把发送框保留在视口内；前端静态测试增加对应布局契约；`.gitignore` 忽略 Playwright 截图输出目录 `output/`。
- 验证：先运行 `uv run pytest -q tests/test_frontend.py::test_frontend_login_page_and_assets`，观察到缺少布局约束的预期失败；实现后同一测试通过。使用 Playwright 在 `1280x720` 视口复现并验证，修复后 `.chat-panel` 高度为 720px，`.composer` 位于 y=627、bottom=696，输入框和“发送”按钮均可见。完整 `uv run pytest -q` 通过，结果为 23 passed、170 warnings；`git diff --check` 无空白错误，仅提示 Windows 换行转换。
- 后续：若后续调整移动端布局，需要额外做窄屏视觉验证。

### 2026-04-30 - 修复聊天模型连接瞬断失败

- 分支：`codex/fix-chat-connection-error`
- 请求：用户发送“你读过马伯庸的《太白金星有点烦》吗”后，前端显示“请求失败：chat failed: Connection error.”，需要避免普通聊天因为模型连接瞬断直接失败。
- 背景：已按约定读取 `AGENTS.md` 和本文件；`git pull --ff-only` 因上一轮本地任务分支没有 upstream 失败，随后执行 `git fetch origin` 并切到本轮分支。trace 显示请求已经进入 `/ws/chat` 并通过参数校验，失败点是模型流式普通对话阶段的 `Connection error.`；同一 DashScope 端点的 TCP/HTTP 探测和后续真实模型调用可成功，判断为上游模型连接瞬时失败而非前端未发送或中文书名解析错误。
- 改动：在 `RegistryReadingCoachLLM` 中增加仅针对连接/超时类瞬时错误的有限重试；流式输出尚未产生任何 chunk 时允许重试，已输出内容后不重试，避免重复内容；新增 WebSocket 回归测试，覆盖第一次模型 stream 抛出 `Connection error.`、第二次恢复后前端收到正常 `done` 响应。
- 验证：先运行 `uv run pytest -q tests/test_websocket_chat.py::test_websocket_chat_retries_transient_model_connection_error`，观察到旧行为只调用一次模型并返回 error 的预期失败；实现后同一测试通过。随后运行 `uv run pytest -q tests/test_websocket_chat.py tests/test_admin_analytics.py tests/test_frontend.py`，结果为 8 passed、90 warnings；完整 `uv run pytest -q` 通过，结果为 23 passed、170 warnings。`git diff --check` 无空白错误，仅提示 Windows 换行转换。使用当前真实 DashScope 配置直接调用用户原句，确认可返回“你好。马伯庸的《太白金星有点...”开头的模型响应。测试前发现旧 uvicorn 进程占用 `.venv` 导致 `xxhash` 半卸载，已停止本项目旧进程并通过 `uv sync` 修复环境；最后用当前分支重启 `127.0.0.1:8011` 并确认 `/health` 返回 200。
- 后续：如果模型服务持续不可达，重试后仍会返回错误；后续可增加多 provider 自动降级或更友好的模型不可用提示。

### 2026-04-30 - 修复后台暗门 WebSocket 密码丢失

- 分支：`codex/fix-admin-gate-websocket-password`
- 请求：用户在主界面输入“我要进入后台”后，第二次输入后台密码却被大模型处理，需要修复。
- 背景：当前 `main` 已包含隐藏后台功能；主前端每次发送都会新建 WebSocket。第一次 WebSocket 里写入的 `admin_gate_pending` 不会通过 HTTP 响应写回 cookie，因此第二次新 WebSocket 不知道该拦截后台密码。
- 改动：新增复现测试，覆盖两次独立 WebSocket 连接的暗门流程；后端新增按登录 session cookie 绑定的短期后台暗门 pending store，第一次触发后 5 分钟内同一 session 的新 WebSocket 会把下一条消息当后台密码处理，成功后清理 pending 并返回带 ticket 的 `/__admin` 链接。
- 验证：先运行 `uv run pytest -q tests/test_admin_analytics.py::test_websocket_admin_gate_survives_frontend_per_message_connections` 观察到密码被 Mock LLM 回复的预期失败；实现后同一测试通过。
- 后续：完整测试在本轮最终验证中执行；如后续改为前端复用单个 WebSocket，本后端保护仍可保留作为兜底。

### 2026-04-30 - 隐藏后台与会话统计

- 分支：`codex/add-admin-session-analytics`
- 请求：增加一个隐藏后台，按用户和会话查看每轮对话的 token、耗时、识别模式等统计；后台需要独立复杂密码，主界面不可见，并支持通过“我要进入后台”暗门验证后返回跳转链接，暗门内容不进入记忆。
- 背景：本轮从已合并本地 `main` 创建功能分支；已按约定读取 `AGENTS.md` 和本文件，并执行 `git pull --ff-only`。当前仍只有默认业务用户，但后台接口按多用户列表设计。
- 改动：新增后台设计和计划文档；扩展 `chat_messages` 仓储记录 `mode`、`prompt_tokens`、`completion_tokens`、`total_tokens`、`duration_ms`；新增后台用户/会话/逐轮统计读取；新增独立后台认证配置、`/__admin` 隐藏页面、`/admin/auth/*` 和 `/admin/*` 统计接口；新增 `admin.html`、`admin.js` 和后台样式；普通 HTTP/WS 聊天在落库前拦截“我要进入后台”和随后的后台密码尝试，不写入 MySQL 或聊天记忆；补充 README、前后端文档和测试。
- 验证：先运行 `uv run pytest -q tests/test_admin_analytics.py` 观察到 `create_app()` 不支持 `admin_password_hash` 的预期失败；实现后同一测试通过，结果为 2 passed；补充 WebSocket 暗门测试时观察到 WebSocket session 不能可靠写回 cookie，随后改为短期 ticket 链接并验证通过；`uv run pytest -q tests/test_admin_analytics.py tests/test_frontend.py` 通过，结果为 4 passed、50 warnings（既有 LangGraph config 类型提示）。完整测试在本轮最终验证中执行。
- 后续：当前 token 为本地估算值，后续可接入模型 provider 返回的真实 usage；后台只做查看，不做用户管理、会话删除或权限分级。

### 2026-04-30 - 默认用户与 MySQL 会话持久化

- 分支：`codex/add-mysql-users-sessions`
- 请求：后端先建立默认用户系统，把聊天会话和消息存入 MySQL；AI 消息的用户 ID 记录模型名称；侧边栏支持切换当前用户的会话并继续聊；MySQL 和 MinIO 配置写入配置文件，MinIO 对象存放规整可迁移。
- 背景：`main` 尚未包含上一轮 WebSocket 改动，因此本分支从 `codex/fix-chat-websocket` 派生；已按约定先 `git pull --ff-only`。当前仍不做前端用户切换，只固定默认用户 `default-user`。
- 改动：新增 `app.persistence.chat_repository`，包含内存仓储和 MySQL 仓储；新增 `users`、`chat_sessions`、`chat_messages` 的自动建表逻辑；`ReadingService` 改为从会话消息读取简单聊天记忆并在 HTTP/WS 对话完成后持久化 user/assistant 消息；新增 `/users/current`、`/threads`、`/threads/{thread_id}/messages`；前端侧边栏新增历史会话列表、新建会话和消息回放；`config.yaml` 写入 MySQL 与 MinIO 配置，MinIO 对象名改为 `reading-growth/documents/YYYY/MM/DD/<uuid>-<filename>`；补充 README、前后端文档、`.env.example` 与测试。
- 验证：先运行目标测试观察到 `app.persistence` 不存在的预期失败；实现后 `pytest -q tests/test_user_sessions.py tests/test_storage_config.py tests/test_frontend.py` 通过，结果为 5 passed；`uv run pytest -q` 通过，结果为 18 passed、120 warnings（既有 LangGraph config 类型提示）。`Test-NetConnection` 确认 `101.43.92.199:3307`、`:9100`、`:9101` 均可达。同步依赖后，用配置中的 MySQL 执行默认用户/建表验证，返回 `default_user=default-user,default,默认用户` 和 `sessions=0`；本地 mock LLM 服务带登录态请求 `/users/current` 和 `/threads` 成功。
- 后续：安装/同步依赖后可连远程 MySQL 触发自动建库建表；后续用户切换需要在前端增加用户选择，并把认证态和业务用户绑定起来。

### 2026-04-29 - 普通聊天改为 WebSocket

- 分支：`codex/fix-chat-websocket`
- 请求：修复前端点击发送后无反应、后端无日志的问题，并把普通聊天改成 WebSocket；发送后要先把用户消息显示在对话框里。
- 背景：当前分支带有上一轮新增但未提交的 `AGENTS.md` 和 `CONTRIBUTING.md`；`git pull --ff-only` 因当前分支没有 upstream 失败，随后已 `git fetch origin` 并切到本任务分支。原前端普通聊天使用相对路径 `fetch("/chat")`，非同源打开页面时可能打不到后端；普通聊天也没有 WebSocket 流式事件。
- 改动：新增 `WebSocket /ws/chat` 后端路由；为 `ReadingService` 和 LLM 客户端增加流式普通聊天入口；前端发送时立即追加用户气泡，再通过 WebSocket 接收 `accepted`、`chunk`、`done`、`error` 事件；恢复“后端地址”输入并持久化到 localStorage；补充 WebSocket 和前端契约测试；更新 README 与前后端开发文档；将 Playwright 临时目录加入 `.gitignore`。
- 验证：先运行 `pytest -q tests/test_websocket_chat.py tests/test_frontend.py` 观察到预期失败；实现后同一命令通过，结果为 3 passed；完整 `pytest -q` 通过，结果为 14 passed、100 warnings（均为既有 LangGraph config 类型提示）。
- 后续：如果要做到模型 token 级实时流式，需确认当前模型提供方的 LangChain `stream()` 行为；本轮已支持 WebSocket chunk 事件和前端实时更新。

### 2026-04-29 - 增加智能体协作约定

- 分支：`codex/add-agent-contributing-guidelines`
- 请求：新增项目级 `AGENTS.md`，要求改动前先拉代码、建功能分支，并新增用于跨会话判断项目目标和进度的 `CONTRIBUTING.md`。
- 背景：仓库原先只有 README 和 docs，没有项目级 `AGENTS.md` 或 `CONTRIBUTING.md`；当前 `main` 已与 `origin/main` 同步。
- 改动：新增 `AGENTS.md`，写明每次运行前要读 `AGENTS.md` 和 `CONTRIBUTING.md`、改动前拉取远端并创建按功能命名的分支；新增 `CONTRIBUTING.md`，记录项目目标、当前 MVP 进度、协作流程、处理记录格式和本轮记录。
- 验证：文档类改动，未运行 pytest；通过文件检查确认新增文档内容。
- 后续：后续每轮任务都应按本文件格式追加处理记录。

### 2026-05-08 - 增加邮箱注册登录用户系统

- 分支：`codex/user-email-auth`
- 请求：把现有单密码登录改成真实用户系统，支持邮箱验证码注册、密码登录、服务端缓存验证码、发送限流和异步邮件发送。
- 背景：处理前仓库仍以单密码登录和 `default-user` 作为主路径，登录页只有密码输入框，后台统计测试也仍假设所有业务数据都挂在 `default-user` 下；同时 Windows 部署相关地址不应再被测试硬编码进主分支默认配置校验。
- 改动：新增 `src/app/services/verification_codes.py`、`src/app/services/user_auth_service.py`、`src/app/services/email_sender.py`，实现验证码签发/校验、邮箱注册、密码哈希验证和 SMTP/日志邮件发送；扩展 `src/app/persistence/chat_repository.py` 及其导出，新增真实用户账号表与按邮箱/用户 ID 读取能力；更新 `src/app/services/reading_service.py`、`src/app/main.py`、`src/app/api/routes.py`、`src/app/api/schemas.py`、`src/app/auth/security.py`，把登录态从单密码切到“注册用户 + session”；重写 `src/app/web/login.html` 与 `src/app/web/assets/login.js` 为登录/注册双面板；在 `src/app/config.yaml` 和 `src/app/config.docker.yaml` 中补充 `auth.registration` 与 `email` 配置；同步更新 `README.md`、`docs/frontend.md`、`docs/user-manual.md`；补充 `tests/auth_helpers.py`、`tests/test_auth_login.py` 并更新 `tests/test_frontend.py`、`tests/test_websocket_chat.py`、`tests/test_admin_analytics.py`、`tests/test_history_qa_flow.py`、`tests/test_storage_config.py` 等测试，使其改为真实注册用户视角。
- 验证：先后运行 `uv run --no-sync pytest -q tests/test_admin_analytics.py`、`uv run --no-sync pytest -q tests/test_auth_login.py tests/test_frontend.py tests/test_websocket_chat.py tests/test_admin_analytics.py tests/test_user_sessions.py tests/test_api.py tests/test_example_run.py`，最后运行完整 `uv run --no-sync pytest -q`，结果为 `38 passed, 250 warnings`；warnings 均为仓库既有的 LangGraph typing warning。
- 后续：当前验证码缓存仍是单进程内存实现，适合单实例 MVP；如果后续部署成多实例，需要把验证码缓存和发送频控迁移到 Redis 等共享存储，并继续补“找回密码 / 修改邮箱 / 安全通知”等用户安全能力。

### 2026-05-08 - 接入 163 邮箱 SMTP 发信配置

- 分支：`codex/user-email-auth`
- 请求：用户提供 163 邮箱地址与授权码，希望直接用免费 163 邮箱发送注册验证码。
- 背景：上一轮已经完成邮箱注册登录链路与 SMTP 发信能力，但默认仍是 `email.backend=log` 的开发模式，只能记日志，不能真正发信。
- 改动：更新 `src/app/config.yaml` 与 `src/app/config.docker.yaml` 的 `email` 段，启用 `smtp` 后端并写入 163 邮箱常用配置：`smtp.163.com:465`、`use_ssl=true`、`use_tls=false`，同时填入当前发信账号；保留 README 中已有的 163 配置说明。
- 验证：先用 `load_project_config('src/app/config.yaml')` 读取配置，确认 YAML 结构有效；再用 `smtplib.SMTP_SSL` 实际连接 `smtp.163.com:465` 并调用 `login(...)`，返回 `SMTP_LOGIN_OK`；最后运行完整 `uv run --no-sync pytest -q`，结果为 `38 passed, 250 warnings`。
- 后续：当前已经通过 SMTP 登录校验，下一步可以直接走真实的 `/auth/register/send-code` 流程验证收件；如需避免把敏感凭证长期留在仓库文件中，后续建议再把邮箱账号和授权码迁移到环境变量或独立密钥管理。


### 2026-05-15 - 用户手册 Mermaid 改图并补任务中心新截图

- 分支：`codex/user-manual-mermaid-fix`
- 请求：修复帮助文档里 Mermaid 无法渲染的问题，并把用户手册改成可直接展示的图文内容。
- 背景：`/help/user-manual` 由 `src/app/services/help_manual.py` 的轻量 Markdown 渲染器负责，当前不支持 Mermaid 语法块，因此手册里 Mermaid 只能显示为代码。
- 改动：更新 `docs/user-manual.md`，移除 Mermaid 代码块并改为图片引用；新增/更新 `docs/images/user-manual/manual-flow-overview.png`、`manual-navigation-map.png`、`tasks-today.png`、`tasks-calendar.png`、`tasks-templates.png`、`tasks-stats.png` 等用户手册截图；同步更新 `tests/test_frontend.py`，校验帮助页图片资源引用且不再包含 Mermaid 代码块。
- 验证：运行 `node --check src/app/web/assets/tasks.js` 与 `uv run --no-sync pytest -q tests/test_frontend.py`，结果 `1 passed`（warnings 为仓库既有 LangGraph typing warning）。
- 后续：若后续仍需在帮助页展示“可维护的流程图源码”，需要为 `help_manual.py` 增加 Mermaid runtime 或在构建阶段把 Mermaid 预渲染为静态图片。

### 2026-05-15 - 修复手册问号图并补一句话创建截图

- 分支：`codex/windows-local-deployment`
- 请求：修复用户手册里“图显示问号”的问题，并更新任务计划截图，明确包含“一句话创建”功能。
- 背景：原先补的两张流程图在生成时出现字符渲染异常，任务计划页截图仍是旧版本，未展示“一句话创建”入口和抽屉。
- 改动：重生成 `docs/images/user-manual/manual-flow-overview.png` 与 `manual-navigation-map.png`（替换掉问号图）；重拍 `docs/images/user-manual/tasks-plan.png` 并新增 `tasks-plan-ai-create.png`，展示“一句话创建”抽屉；更新 `docs/user-manual.md` 的“7.4 任务计划”段落，补充“一句话创建”说明和新截图。
- 验证：通过本地浏览器自动化截图后人工核对图片内容；运行 `uv run --no-sync pytest -q tests/test_frontend.py`，结果通过。
- 后续：当前两张流程图已改为静态图方案，若后续需要中文矢量流程图，可追加离线字体和固定渲染脚本，避免环境编码差异导致再次出现乱码。


### 2026-05-19 - 用户手册补充每日记录截图

- 分支：`main`
- 请求：将“每日记录”功能补充到用户手册，并在手册中加入对应截图展示。
- 背景：`docs/user-manual.md` 已新增“8. 每日记录”章节并引用 `./images/user-manual/daily-record.png`，但图片文件与帮助页资源断言尚未补齐。
- 改动：复制 `runtime/daily-record-stitch.png` 到 `docs/images/user-manual/daily-record.png`；更新 `tests/test_frontend.py`，新增帮助页 HTML 对 `/help/assets/images/user-manual/daily-record.png` 的断言，并新增该图片资源可访问断言。
- 验证：执行 `uv run --no-sync pytest -q tests/test_frontend.py::test_frontend_login_page_and_assets`，结果 `1 passed`（warnings 为仓库既有 LangGraph typing warning）。
- 后续：若后续替换为新的每日记录设计截图，仅需替换 `docs/images/user-manual/daily-record.png` 并保留同一路径即可。

### 2026-05-19 - 每日记录与任务中心接口彻底解耦

- 分支：`main`
- 请求：用户要求“日常记录要彻底和任务中心接口解耦”。
- 背景：`daily-record` 页面此前通过 `/tasks/state` 持久化，`/tasks/state` 也会返回 `dailyRecordDate/dailyRecords`，导致接口层面仍耦合。
- 改动：
  - `src/app/api/schemas.py` 新增 `DailyRecordStateResponse` 与 `DailyRecordStateUpdateRequest`。
  - `src/app/api/routes.py`：
    - `/_normalize_task_center_state` 移除 `dailyRecordDate/dailyRecords` 白名单；
    - 新增 `/_normalize_daily_record_state`；
    - 新增 `GET /daily-record/state` 与 `PUT /daily-record/state`；
    - 保留 `POST /daily-record/insight` 不变。
  - `src/app/persistence/chat_repository.py`：
    - 新增 `DailyRecordStateRecord`、仓储协议方法 `get_daily_record_state/upsert_daily_record_state`；
    - InMemory 与 MySQL 仓储分别实现每日记录专用读写；
    - `get_task_center_state/upsert_task_center_state` 去除每日记录读写路径，任务中心状态只保留任务相关字段。
  - `src/app/web/assets/daily-record.js` 改为仅调用 `DAILY_RECORD_STATE_ENDPOINT=/daily-record/state`，不再访问 `/tasks/state`。
  - `src/app/web/assets/tasks.js` 保存任务中心状态时不再携带 `dailyRecordDate/dailyRecords`。
  - `tests/test_api.py`：
    - 更新任务状态回归断言，确认 `/tasks/state` 不再返回每日记录字段；
    - 新增 `test_daily_record_state_roundtrip_is_decoupled_from_tasks_state` 覆盖新接口和隔离行为。
  - `tests/test_frontend.py` 更新每日记录脚本契约断言为 `/daily-record/state`。
- 验证：
  - `python -m py_compile src/app/persistence/chat_repository.py src/app/api/routes.py src/app/api/schemas.py tests/test_api.py tests/test_frontend.py`
  - `node --check src/app/web/assets/daily-record.js`
  - `node --check src/app/web/assets/tasks.js`
  - `uv run --no-sync pytest -q tests/test_api.py::test_tasks_state_roundtrip_keeps_contract_and_splits_plan_storage tests/test_api.py::test_daily_record_state_roundtrip_is_decoupled_from_tasks_state tests/test_api.py::test_daily_record_insight_endpoint_returns_text_and_metadata tests/test_frontend.py::test_frontend_login_page_and_assets`
  - 结果：`4 passed`（warnings 为仓库既有 LangGraph typing warning）。
- 后续：`tasks.js` 中仍保留了历史每日记录渲染函数（当前无 UI 入口、也不再参与任务中心接口持久化）；后续可独立清理这批遗留函数以进一步减小前端体积。

### 2026-05-20 - 每日记录见解改为 WebSocket并修复日历默认与手册截图

- 分支：`main`
- 请求：
  - 每日记录“生成见解”第二次点击前端看不到变化，要求改为 WebSocket；
  - 状态总览新增明确保存按钮；
  - 日历默认不要停留缓存旧日期，进入时应默认当天；
  - 用户手册每日记录截图不能再用 Stitch 图，要换真实页面截图。
- 背景：每日记录此前通过 `POST /daily-record/insight` 单次 HTTP 返回；状态总览仅自动保存无显式按钮；`daily-record` 与 `tasks` 日历初始日期会受持久化状态影响；手册 `docs/images/user-manual/daily-record.png` 为 Stitch 输出。
- 改动：
  - 后端：
    - `src/app/api/schemas.py` 新增 `DailyRecordInsightWebsocketRequest`。
    - `src/app/api/routes.py` 新增 `GET/PUT /daily-record/state`（已存在保持）基础上，新增 `@router.websocket("/ws/daily-record/insight")`；抽取 `_generate_daily_record_insight_content` 与 `_chunk_text_for_websocket`，HTTP 与 WebSocket 共用同一见解生成逻辑。
  - 前端：
    - `src/app/web/assets/daily-record.js` 新增 `DAILY_RECORD_INSIGHT_WS_ENDPOINT`，`generateAiInsight()` 改为 WebSocket 流式接收（accepted/chunk/done/error）；
    - 生成时增加可见中间态（“正在生成中”）并将见解更新时间显示精度提升到秒，避免短时间重复点击看不出变化；
    - 新增 `flushStateSaveQueue` 与 `saveStatusOverviewNow`，支持显式保存状态总览；
    - `applyPersistedState` 改为每次进入默认定位“今天”。
    - `src/app/web/daily-record.html` 在状态总览卡片头部新增 `daily-record-status-save-btn`。
    - `src/app/web/assets/tasks.js` 的 `applyPersistedState` 改为日历默认回到当天，避免旧缓存日期。
  - 测试：
    - `tests/test_api.py` 新增 `test_daily_record_insight_websocket_returns_stream_and_done`；
    - `tests/test_frontend.py` 增加状态保存按钮与 WebSocket 常量断言。
  - 文档截图：
    - 用真实页面重拍并替换 `docs/images/user-manual/daily-record.png`（不再使用 Stitch 图）。
- 验证：
  - `python -m py_compile src/app/api/routes.py src/app/api/schemas.py tests/test_api.py tests/test_frontend.py`
  - `node --check src/app/web/assets/daily-record.js`
  - `node --check src/app/web/assets/tasks.js`
  - `uv run --no-sync pytest -q tests/test_api.py::test_daily_record_insight_endpoint_returns_text_and_metadata tests/test_api.py::test_daily_record_insight_websocket_returns_stream_and_done tests/test_api.py::test_daily_record_state_roundtrip_is_decoupled_from_tasks_state tests/test_frontend.py::test_frontend_login_page_and_assets`
  - 结果：`4 passed`（warnings 为仓库既有 LangGraph typing warning）。
- 后续：若要进一步减少“重复生成内容很接近”的体感，可在 WebSocket 见解请求中增加“风格变化偏好/聚焦维度”入参用于控制重生成差异。
