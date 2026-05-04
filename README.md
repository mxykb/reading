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
- 支持密码登录（单密码，无用户体系），登录后才能进入主页和调用核心接口
- 后端已有默认用户系统，当前固定为 `default-user`，为后续用户切换预留
- 普通聊天会话和消息可持久化到 MySQL；AI 消息的 `user_id` 记录模型名称
- 隐藏后台 `/__admin` 可按用户/会话查看逐轮 token、耗时和模式统计，需独立后台密码
- 调试追踪落盘（每次 `/chat` / `/ws/chat` 的 LLM 输入/输出、耗时、最终结果）
- 普通聊天与成长卡片归档已拆分：主界面普通聊天走 `/ws/chat` 实时接收，HTTP `/chat` 保留兼容；成长卡片归档接口仍保留，但不再作为主界面可见入口
- 文档上传支持本地存储/MinIO，MinIO 对象名使用项目/类型/日期前缀，连接配置写在 `src/app/config.yaml`

## 文档导航

- 后端文档：`docs/backend.md`
- 前端文档：`docs/frontend.md`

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
      login.html
      admin.html
      assets/
        styles.css
        app.js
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
      reading_service.py
      render_service.py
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

### 2) 会话记忆

- LangGraph checkpointer 通过 `thread_id` 保证图状态可持续。
- 普通 `/chat` / `/ws/chat` 不写入成长卡片，但会把聊天消息写入会话仓储。
- 当前默认用户为 `default-user`；前端可在侧边栏切换该用户下的历史会话并继续聊。
- MySQL 消息表中，用户消息的 `user_id` 是默认用户 ID，AI 消息的 `user_id` 是模型名称。
- AI 消息会额外记录后台统计字段：识别模式、估算 token、耗时。
- 输入 `我要进入后台` 会触发隐藏后台验证流程，触发语和后台密码尝试不会写入聊天记忆。
- 如通过接口触发成长卡片归档，系统会总结上次归档后的聊天内容。
- `update_memory_node` 将成长卡片摘要写入 `MemoryRepository`。
- `history_qa_node` 会真实读取 `session_memory_log`，基于历史沉淀回答问题。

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

- 追踪目录默认：`runtime/traces/`
- 每个 `thread_id`（session）对应一个独立文件：`runtime/traces/<thread_id>.md`
- 每次 `/chat` / `/ws/chat` 会向该 session 文件追加可读记录，包含：
  - 用户输入与 `thread_id`
  - 每个 LLM 节点输入/输出
  - 每个步骤耗时
  - 最终返回结果（`analysis_object` / `growth_card` / `response`）
- 环境变量：
  - `TRACE_ENABLED=true|false`
  - `TRACE_OUTPUT_DIR=/abs/path/to/trace_dir`
  - `TRACE_FILE_PATH`（兼容旧配置，若填文件路径则自动取其父目录）

### 5) 登录认证

- 认证配置在 `src/app/config.yaml` 的 `auth` 段：
  - `enabled`: 是否启用登录保护
  - `password_hash`: PBKDF2 哈希（不保存明文密码）
  - `session_secret`: 会话签名密钥
- 默认演示密码为 `reading@2026`（对应当前示例 hash，建议上线前立即替换）。
- 生成新密码哈希：

```bash
python -m app.auth.generate_hash "your-new-password"
```

### 6) 文档存储

- 配置位置：`src/app/config.yaml` 的 `storage` 段。
- `storage.backend=local` 时上传到 `runtime/uploads/`。
- `storage.backend=minio` 时使用 `storage.minio` 下的 `endpoint/access_key/secret_key/bucket/secure/public_base_url`。
- 对象名格式：`reading-growth/documents/YYYY/MM/DD/<uuid>-<filename>`，方便迁移和按日期整理。

### 7) 用户与会话存储

- 配置位置：`src/app/config.yaml` 的 `database` 段。
- 当前固定默认用户：`default-user` / `default` / `默认用户`。
- `database.backend=mysql` 时，启动后的首次会话/用户接口访问会自动建库建表。
- 主要表：
  - `users`
  - `chat_sessions`
  - `chat_messages`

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
TRACE_OUTPUT_DIR=runtime/traces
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

### 3) GET `/users/current`

```bash
curl "http://127.0.0.1:8000/users/current"
```

### 4) GET `/threads`

读取当前默认用户的会话列表。

```bash
curl "http://127.0.0.1:8000/threads"
```

### 5) GET `/threads/{thread_id}/messages`

读取指定会话的聊天消息，用于前端切换会话后回放。

```bash
curl "http://127.0.0.1:8000/threads/t-001/messages"
```

### 6) POST `/threads/{thread_id}/cards/generate`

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

### 7) POST `/documents/upload`

```bash
curl -X POST "http://127.0.0.1:8000/documents/upload" \
  -F "file=@./example.pdf"
```

### 8) GET `/threads/{thread_id}/memory`

```bash
curl "http://127.0.0.1:8000/threads/t-001/memory"
```

### 9) GET `/threads/{thread_id}/cards`

```bash
curl "http://127.0.0.1:8000/threads/t-001/cards"
```

### 10) GET `/health`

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
- 登录保护流程（未登录重定向、登录后可访问、退出后失效）

## 后续扩展建议

1. 引入 SQLite/Postgres 持久化 `GrowthCard` 和 `session_memory`。
2. 为 `history_qa` 增加检索排序（时间衰减、主题匹配）。
3. 增加用户维度和鉴权（多用户隔离）。
4. 增加异步任务与可观测性（Tracing / Metrics）。
5. 前端可视化成长卡片时间线与行动跟踪看板。
