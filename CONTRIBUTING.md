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
- 会话记忆、成长卡片仓储和长期沉淀仓储已有抽象，当前主要实现仍是 InMemory。
- 文档上传已支持本地存储和 MinIO 配置。
- 调试 trace 可按 `thread_id` 落盘到 `runtime/traces/`。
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
