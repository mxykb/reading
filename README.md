# 读书成长助手（LangGraph MVP）

一个可运行、可扩展、可测试的读书成长助手最小版本。目标不是只做总结，而是把阅读转化为：

1. 理解
2. 自我联系
3. 个人观点
4. 一个微行动

## 功能概览

- LangGraph `StateGraph` 工作流
- 四种模式：
  - `excerpt_reflection`（摘抄反思）
  - `chapter_deep_read`（章节精读）
  - `book_review`（整书复盘）
  - `history_qa`（会话历史问答）
- 基于 `thread_id` 的多轮会话记忆（LangGraph checkpointer + InMemory 仓储）
- 统一结构化输出：`AnalysisObject` + `GrowthCard`
- `AnalysisObject.reason`：解释“为什么得出该结论”
- FastAPI HTTP API
- pytest 核心流程测试
- LLM 可替换（`registry` / `mock`）
- 使用 `registry` + `config.yaml` 管理模型提供方，默认 `qwen`
- 支持邮箱注册/登录，注册验证码服务端缓存 5 分钟，同邮箱 60 秒内不可重复发送，并限制同 IP 每小时发送次数
- 用户密码使用 PBKDF2 哈希存储，前端和接口都不会保存或返回明文密码
- 登录后按真实用户隔离会话、归档和后台统计视角
- 普通聊天会话和消息可持久化到 MySQL；AI 消息的 `user_id` 记录模型名称
- 隐藏后台 `/__admin` 可按用户/会话查看逐轮 token、耗时和模式统计，需独立后台密码
- 调试追踪落盘（每次 `/chat` / `/ws/chat` 的 LLM 输入/输出、耗时、最终结果）
- 普通聊天走 `/ws/chat` 实时接收，HTTP `/chat` 保留兼容；主界面支持把当前会话沉淀成用户级读书归档
- 会话删除采用假删除：用户侧列表隐藏该会话，后端消息仍保留，便于审计、恢复和后续归档策略升级
- 读书归档保存为 JSON 对象，当前最小版只总结当前会话，到 MinIO/本地存储后可按用户和日期迁移
- 图书馆页面支持上传 EPUB/PDF、书架列表、按页窗口化加载、EPUB 字号缩放与 PDF 固定分页
- 三层记忆系统：阶段性记忆、工作记忆、长期事实记忆
- 每 20 个完整 turn 自动生成一次阶段性记忆，且不会跨手动归档边界
- 普通聊天先同步装配工作记忆，再异步评估单轮质量、沉淀长期事实和阶段性记忆
- 文档上传支持本地存储/MinIO，MinIO 对象名使用项目/类型/日期前缀，连接配置写在 `src/app/config.yaml`
- 运行时生成的业务文档（上传文档、读书归档、trace Markdown）统一走同一套对象存储路径规则；默认部署配置直接写入 MinIO

## 文档导航

- 用户说明书：`docs/user-manual.md`
- 后端文档：`docs/backend.md`
- 前端文档：`docs/frontend.md`

## Gitee Go CI/CD

仓库已提供流水线模板：`.workflow/gitee-go.yml`，默认会在 `main` 分支 push 后自动执行“构建镜像 + 主机部署”。

首次使用前请在 Gitee Go 流水线变量中修改：

- `DOCKER_REPOSITORY`
- `DOCKER_IMAGE_NAME`
- `DOCKER_REGISTRY_USERNAME`
- `DOCKER_REGISTRY_PASSWORD`
- `HOST_GROUP_ID`
- `APP_NETWORK`
- `MYSQL_CONTAINER`
- `MINIO_CONTAINER`
- `APP_PORT`

并确保主机组已安装 Agent、已授权当前仓库，目标机器具备 `docker` 运行环境，且 `mysql-latest`/`minio-latest` 与应用容器处于同一 Docker 网络。

## 项目结构

```text
src/
  app/
    main.py
    config_utils.py
    auth/
      __init__.py
      security.py
      generate_hash.py
    web/
      index.html
      archive.html
      library.html
      settings.html
      login.html
      admin.html
      assets/
        styles.css
        app.js
        archive.js
        library.js
        login.js
        admin.js
    registry/
      __init__.py
      registrable.py
      functor.py
      lazy.py
      utils.py
    api/
      routes.py
      schemas.py
    graph/
      state.py
      builder.py
      nodes.py
      routing.py
    domain/
      models.py
      enums.py
    llm/
      client.py
      factory.py
      prompts.py
      parser.py
      templates/
        classify_mode_prompt.txt
        excerpt_reflection_prompt.txt
        chapter_deep_read_prompt.txt
        book_review_prompt.txt
        history_qa_prompt.txt
    memory/
      repository.py
      inmemory.py
    persistence/
      chat_repository.py
    services/
      book_reader.py
      archive_storage.py
      document_storage.py
      library_service.py
      reading_service.py
      reader_parser.py
      render_service.py
      trace_storage.py
    utils/
      logging.py
      ids.py
      time.py
      tracing.py
tests/
  test_graph_routing.py
  test_excerpt_flow.py
  test_history_qa_flow.py
  test_api.py
  test_frontend.py
  test_library_api.py
  test_auth_login.py
  test_trace_logging.py
docs/
  backend.md
  frontend.md
.env.example
pyproject.toml
README.md
```

## 架构说明

### 1) 主图流程（LangGraph）

`输入 -> normalize_input -> classify_mode -> 各模式分析节点 -> build_growth_card -> update_memory -> render_response`

异常分支统一进入 `error_handler_node`。

```mermaid
flowchart TD
    START["输入（State）"] --> N1["normalize_input"]
    N1 --> N2["classify_mode"]

    N2 -->|"excerpt_reflection"| M1["excerpt_reflection_node"]
    N2 -->|"chapter_deep_read"| M2["chapter_deep_read_node"]
    N2 -->|"book_review"| M3["book_review_node"]
    N2 -->|"history_qa"| M4["history_qa_node"]
    N2 -->|"error"| E["error_handler_node"]

    M1 -->|"ok"| G1["build_growth_card_node"]
    M2 -->|"ok"| G1
    M3 -->|"ok"| G1
    M4 -->|"ok"| G1
    M1 -->|"error"| E
    M2 -->|"error"| E
    M3 -->|"error"| E
    M4 -->|"error"| E

    G1 -->|"ok"| G2["update_memory_node"]
    G1 -->|"error"| E
    G2 -->|"ok"| G3["render_response_node"]
    G2 -->|"error"| E
    G3 -->|"ok"| END["END"]
    G3 -->|"error"| E
    E --> END
```

### 2) 三层记忆

- LangGraph checkpointer 通过 `thread_id` 保证图状态可持续。
- 阶段性记忆：每 20 个完整 turn 自动生成一次 `PhaseMemory`，并严格绑定当前 `segment`，不会跨手动归档点。
- 工作记忆：普通聊天先装配“长期事实背景 + 当前阶段已沉淀记忆 + 当前阶段未沉淀对话”，再生成回答。
- 长期事实记忆：保存用户偏好、背景、角色设定、稳定约束等，可跨任务复用；状态采用 `active / superseded / invalidated`。
- 普通 `/chat` / `/ws/chat` 会把聊天消息写入会话仓储，并在回复后异步写入单轮记忆评估。
- 认证启用时，聊天、归档和后台统计都会绑定到当前登录用户；认证关闭或纯服务测试场景下仍会回退到内置 `default-user`。
- MySQL 消息表中，用户消息的 `user_id` 是当前业务用户 ID，AI 消息的 `user_id` 是模型名称。
- AI 消息会额外记录后台统计字段：识别模式、估算 token、耗时。
- 输入 `我要进入后台` 会触发隐藏后台验证流程，触发语和后台密码尝试不会写入聊天记忆。
- 手动归档会关闭当前 `segment`，归档内容只总结当前阶段，不会跨归档点。

### 3) 长期沉淀扩展

- 通过接口抽象预留扩展点：
  - `MemoryRepository`
  - `GrowthCardRepository`
  - `LongTermRepository`
- 当前实现为 InMemory，后续可无缝替换 SQLite/Postgres/向量库。

### 4) LLM 设计

- 统一封装在 `llm/client.py`，节点不直接依赖具体模型。
- 模型实例由 `llm/factory.py`（`LLMFactory`）+ `config_utils.py` 通过 `registry` 机制构建。
- 使用结构化输出 `AnalysisObject`（包含 `reason` 字段）。
- Prompt 模板独立文件存放于 `llm/templates/`。
- 默认走 `config.yaml` 中的 `qwen` 配置；测试使用 `mock` 注入避免真实调用。

### 6) 调试追踪（Trace）

- 每次 `/chat` / `/ws/chat` 都会生成一个独立的 Markdown 追踪对象
- 默认部署配置下，trace 与其他运行时业务文档一样写入 MinIO；本地回退时写到 `runtime/storage/`
- trace 对象名格式：`<object_prefix>/traces/<thread_id>/YYYY/MM/DD/<timestamp>-<request_id>-<trace_id>.md`
- 每条 trace 记录包含：
  - 用户输入与 `thread_id`
  - 每个 LLM 节点输入/输出
  - 每个步骤耗时
  - 最终返回结果（`analysis_object` / `growth_card` / `response`）
- 环境变量：
  - `TRACE_ENABLED=true|false`
  - `TRACE_OUTPUT_DIR=/abs/path/to/trace_dir`
  - `TRACE_FILE_PATH`（兼容旧配置，若填文件路径则自动取其父目录）
- 说明：开发时手工重定向出来的 `runtime/*.log` 属于进程控制台输出，不作为业务文档对象写入 MinIO

### 5) 登录认证

- 普通用户认证已升级为“邮箱验证码注册 + 邮箱密码登录”。
- 认证配置在 `src/app/config.yaml` 的 `auth` 段：
  - `enabled`: 是否启用登录保护
  - `session_secret`: 会话签名密钥
  - `registration.code_ttl_seconds`: 验证码有效期，默认 300 秒
  - `registration.resend_cooldown_seconds`: 同邮箱重发冷却，默认 60 秒
  - `registration.ip_hourly_limit`: 同 IP 每小时发送次数上限，默认 20
- 邮件发送配置在 `src/app/config.yaml` 的 `email` 段：
  - `backend=log`：开发环境只写日志，不真正发信
  - `backend=smtp`：通过 `email.smtp.*` 连接真实 SMTP 服务器发送验证码
- 如果你想直接用免费邮箱，当前模板已经按 163 邮箱的常见 SMTP 参数预置：
  - `host=smtp.163.com`
  - `port=465`
  - `use_ssl=true`
  - `use_tls=false`
  - `username` / `password` 需要填写你自己的 163 邮箱账号和“客户端授权码”
- `auth.password_hash` 仍保留在配置中，仅用于兼容历史单密码流程；当前普通登录不再直接使用它。
- 如需为后台或兼容场景生成新的 PBKDF2 哈希：

```bash
python -m app.auth.generate_hash "your-new-password"
```

### 6) 文档存储

- 配置位置：`src/app/config.yaml` 的 `storage` 段。
- `storage.backend=local` 时写到 `runtime/storage/`，并保留与 MinIO 相同的对象前缀层级。
- `storage.backend=minio` 时使用 `storage.minio` 下的 `endpoint/access_key/secret_key/bucket/secure/public_base_url`。
- 对象名格式：`reading-growth/documents/YYYY/MM/DD/<uuid>-<filename>`，方便迁移和按日期整理。
- 归档对象名格式：`reading-growth/archives/<user_id>/YYYY/MM/DD/<archive_id>.json`。
- trace 对象名格式：`reading-growth/traces/<thread_id>/YYYY/MM/DD/<timestamp>-<request_id>-<trace_id>.md`。

### 7) 用户与会话存储

- 配置位置：`src/app/config.yaml` 的 `database` 段。
- 系统保留一个内置默认用户：`default-user` / `default` / `默认用户`，用于认证关闭、纯服务测试或历史兼容场景。
- 正常登录流程下，会按注册出来的真实用户写入 `users`、`chat_sessions` 和 `chat_messages`。
- `database.backend=mysql` 时，启动后的首次会话/用户接口访问会自动建库建表。
- 主要表：
  - `users`
  - `chat_sessions`（包含 `is_deleted/deleted_at`，用户侧删除只做假删除）
  - `chat_messages`
  - `memory_segments`
  - `turn_memory_evaluations`
  - `phase_memories`
  - `long_term_facts`

## 快速开始

### 1) 安装依赖

使用 uv：

```bash
uv sync --extra dev
```

或使用 pip：

```bash
pip install -e .[dev]
```

### 2) 配置环境变量

```bash
cp .env.example .env
```

默认 `LLM_BACKEND=registry` + `LLM_PROVIDER=qwen`。

如果只想本地演示不调用真实模型，可在 `.env` 中设置：

```bash
LLM_BACKEND=mock
```

可选开启/关闭追踪：

```bash
TRACE_ENABLED=true
TRACE_OUTPUT_DIR=runtime/storage
```

### 3) 启动服务

```bash
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 4) 打开前端页面

服务启动后直接访问：

```text
http://127.0.0.1:8000/
```

未登录时会自动跳转到 `/login`。第一次使用请先注册账号并完成邮箱验证码校验。

## API 示例

### 1) WebSocket `/ws/chat`

前端普通聊天默认使用 WebSocket。点击发送后会先渲染用户消息，再通过 WebSocket 接收：

- `accepted`：后端已收到本轮消息。
- `chunk`：助手回复片段。
- `done`：完整回复结束。
- `error`：认证、参数或服务错误。

发送载荷与 `POST /chat` 相同。

### 2) POST `/chat`

HTTP 兼容聊天接口，只返回助手回复，不生成成长卡片。

```bash
curl -X POST "http://127.0.0.1:8000/chat" \
  -H "Content-Type: application/json" \
  -d '{
    "thread_id": "t-001",
    "message": "摘抄：真正的自由来自自律。",
    "book_title": "自控力",
    "author": "凯利",
    "mode": null
  }'
```

### 1) POST `/auth/register/send-code`

```bash
curl -X POST "http://127.0.0.1:8000/auth/register/send-code" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "reader@example.com"
  }'
```

### 2) POST `/auth/register`

```bash
curl -X POST "http://127.0.0.1:8000/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "reader@example.com",
    "code": "123456",
    "password": "ReaderPass_2026!",
    "confirm_password": "ReaderPass_2026!"
  }'
```

### 3) POST `/auth/login`

```bash
curl -X POST "http://127.0.0.1:8000/auth/login" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "reader@example.com",
    "password": "ReaderPass_2026!"
  }'
```

### 4) GET `/users/current`

```bash
curl "http://127.0.0.1:8000/users/current"
```

### 5) GET `/threads`

读取当前登录用户的会话列表。

```bash
curl "http://127.0.0.1:8000/threads"
```

### 6) GET `/threads/{thread_id}/messages`

读取指定会话的聊天消息，用于前端切换会话后回放。

```bash
curl "http://127.0.0.1:8000/threads/t-001/messages"
```

### 7) DELETE `/threads/{thread_id}`

从当前用户的会话列表中隐藏该会话。后端不会物理删除消息。

```bash
curl -X DELETE "http://127.0.0.1:8000/threads/t-001"
```

### 8) POST `/threads/{thread_id}/archive`

把当前会话到此刻的内容总结成一条用户级读书归档，并写入存储对象。

```bash
curl -X POST "http://127.0.0.1:8000/threads/t-001/archive" \
  -H "Content-Type: application/json" \
  -d '{
    "book_title": "自控力",
    "author": "凯利"
  }'
```

### 9) GET `/archives`

读取当前用户的全部读书归档，归档不依附于某个会话列表展示，但会记录生成它的会话 ID 和当时上下文摘要。

```bash
curl "http://127.0.0.1:8000/archives"
```

### 10) POST `/threads/{thread_id}/cards/generate`

把上次归档后的聊天内容总结为成长卡片并写入会话记忆。

```bash
curl -X POST "http://127.0.0.1:8000/threads/t-001/cards/generate" \
  -H "Content-Type: application/json" \
  -d '{
    "book_title": "自控力",
    "author": "凯利",
    "mode": null
  }'
```

### 11) POST `/documents/upload`

```bash
curl -X POST "http://127.0.0.1:8000/documents/upload" \
  -F "file=@./example.pdf"
```

### 12) GET `/threads/{thread_id}/memory`

```bash
curl "http://127.0.0.1:8000/threads/t-001/memory"
```

### 13) GET `/threads/{thread_id}/cards`

```bash
curl "http://127.0.0.1:8000/threads/t-001/cards"
```

### 14) GET `/health`

```bash
curl "http://127.0.0.1:8000/health"
```

## 测试

```bash
pytest -q
```

覆盖内容：

- 模式路由
- 摘抄反思流程
- 历史问答读取会话记忆
- API 基础调用
- 前端静态页面与资源可访问
- 注册/登录流程（验证码、邮箱密码登录、退出后失效）

## 后续扩展建议

1. 引入 SQLite/Postgres 持久化 `GrowthCard` 和 `session_memory`。
2. 为 `history_qa` 增加检索排序（时间衰减、主题匹配）。
3. 增加找回密码、邮箱变更与安全设备通知。
4. 增加异步任务与可观测性（Tracing / Metrics）。
5. 前端可视化成长卡片时间线与行动跟踪看板。
