# 后端开发文档

## 1. 总览

读书成长助手后端基于 `FastAPI + LangGraph`，核心职责是：

- 接收阅读输入并识别模式
- 支持 WebSocket 普通多轮聊天，并保留 HTTP 兼容接口
- 提供默认用户系统，为后续用户切换预留
- 将聊天会话和消息持久化到 MySQL
- 提供隐藏后台，按用户/会话查看逐轮 token、耗时和模式统计
- 在用户主动归档时执行状态化分析流程
- 生成结构化分析结果与成长卡片
- 在 `thread_id` 维度保留会话记忆
- 上传文档到本地存储或 MinIO
- 提供登录保护与会话管理

代码主入口：`src/app/main.py`

## 2. 技术栈

- Python 3.11+
- FastAPI
- LangGraph / LangChain
- Pydantic
- SessionMiddleware（基于 cookie 会话）

## 3. 目录与职责

- `src/app/main.py`
  - 应用装配、路由挂载、会话中间件
- `src/app/api/routes.py`
  - HTTP/WebSocket 路由定义、普通认证、后台认证、页面入口
- `src/app/api/schemas.py`
  - API 请求/响应模型
- `src/app/services/reading_service.py`
  - 普通聊天、归档卡片、图调用入口与结果聚合
- `src/app/services/document_storage.py`
  - 文档上传存储，本地/MinIO 后端适配
- `src/app/persistence/chat_repository.py`
  - 默认用户、聊天会话、聊天消息、后台统计读取的内存/MySQL 仓储实现
- `src/app/graph/*`
  - LangGraph 状态、节点、路由与图构建
- `src/app/llm/*`
  - 模型工厂、prompt 渲染、结构化解析
- `src/app/memory/*`
  - 记忆与成长卡片仓储接口和 InMemory 实现
- `src/app/auth/*`
  - 密码哈希、验证、认证配置
- `src/app/config.yaml`
  - LLM 与认证配置

## 4. 请求处理流程

1. 客户端发起 `/ws/chat` WebSocket 消息，或使用兼容的 `POST /chat` 请求。
2. HTTP 请求由 `require_auth` 检查会话认证状态；WebSocket 连接读取同一个 session 进行认证。
3. `ReadingService.stream_chat()` 或 `ReadingService.chat()` 先读取该 `thread_id` 的近期 MySQL 消息作为简单聊天记忆，再调用普通对话 LLM。
4. 普通对话会为后台统计记录一次模式识别、估算 token 和后端耗时；对话完成后写入 `chat_messages`：用户消息的 `user_id` 是默认用户 ID，AI 消息的 `user_id` 是模型名称并携带本轮统计字段。
5. 用户点击生成卡片后调用 `/threads/{thread_id}/cards/generate`。
6. `ReadingService.generate_growth_card()` 取出上次归档后的聊天内容并调用 LangGraph：
   - `normalize_input`
   - `classify_mode`
   - 模式节点（摘抄/章节/整书/历史问答）
   - `build_growth_card_node`
   - `update_memory_node`
   - `render_response_node`
7. 返回归档结果并写入成长卡片仓储和会话记忆。

## 5. API 清单

### 页面与认证

- `GET /`
  - 已登录：返回主页
  - 未登录：重定向到 `/login`
- `GET /login`
  - 返回登录页
- `POST /auth/login`
  - 请求：`{"password": "..."}`
  - 成功后写入 session
- `POST /auth/logout`
  - 清除 session
- `GET /auth/status`
  - 查询当前认证状态
- `GET /__admin`
  - 隐藏后台页面，主界面不展示入口
- `POST /admin/auth/login`
  - 后台独立密码登录
- `POST /admin/auth/logout`
  - 退出后台登录
- `GET /admin/auth/status`
  - 查询后台登录状态
- `GET /users/current`
  - 返回当前默认业务用户

### 业务接口

- `WebSocket /ws/chat`
- `POST /chat`
- `GET /threads`
- `GET /threads/{thread_id}/messages`
- `POST /threads/{thread_id}/cards/generate`
- `POST /documents/upload`
- `GET /threads/{thread_id}/memory`
- `GET /threads/{thread_id}/cards`
- `GET /health`

### 隐藏后台接口

- `GET /admin/users`
- `GET /admin/users/{user_id}/sessions`
- `GET /admin/sessions/{session_id}/turns`

说明：后台接口只认后台密码登录态，普通登录态不能访问。

说明：当认证启用时，以上业务接口需先登录。

## 6. 接口字段逐项说明

### 6.1 `POST /auth/login`

请求体：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---:|---|
| `password` | `string` | 是 | 登录密码明文（仅传输，服务端不落库明文） |

成功响应（200）：

| 字段 | 类型 | 说明 |
|---|---|---|
| `success` | `boolean` | 是否登录成功 |
| `message` | `string` | 结果提示文本 |

### 6.2 `WebSocket /ws/chat`

普通聊天的前端默认通道。连接建立后，客户端发送与 `POST /chat` 相同的 JSON 字段：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---:|---|
| `thread_id` | `string` | 是 | 会话线程 ID，同一 ID 共享历史记忆 |
| `message` | `string` | 是 | 本轮输入（摘抄/章节/追问） |
| `book_title` | `string \| null` | 否 | 书名 |
| `author` | `string \| null` | 否 | 作者 |
| `mode` | `string \| null` | 否 | 当前普通聊天不使用，保留兼容 |

服务端事件：

| `type` | 说明 |
|---|---|
| `accepted` | 后端已收到消息，包含 `thread_id` |
| `chunk` | 助手回复片段，字段为 `content` |
| `done` | 完整回复结束，包含 `thread_id`、`response`、`mode`、`analysis_object`、`growth_card` |
| `error` | 请求失败，包含 `status` 和 `detail` |

认证启用时，未登录连接会收到 `{"type": "error", "status": 401, "detail": "Unauthorized"}`，随后连接关闭。

### 6.3 `GET /users/current`

当前阶段固定返回默认用户：

```json
{
  "user": {
    "id": "default-user",
    "username": "default",
    "display_name": "默认用户"
  }
}
```

### 6.4 `GET /threads`

返回当前默认用户的会话列表，按最近消息时间倒序：

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | `string` | 会话 ID |
| `user_id` | `string` | 当前会话所属用户 |
| `title` | `string` | 默认取首条用户消息前 40 字 |
| `book_title` | `string \| null` | 书名 |
| `author` | `string \| null` | 作者 |
| `created_at` / `updated_at` / `last_message_at` | `string` | ISO 时间 |
| `message_count` | `number` | 消息数量 |

### 6.5 `GET /threads/{thread_id}/messages`

返回指定会话的消息。字段包括：

| 字段 | 类型 | 说明 |
|---|---|---|
| `session_id` | `string` | 会话 ID |
| `user_id` | `string` | 用户消息为默认用户 ID；AI 消息为模型名称 |
| `role` | `string` | `user` 或 `assistant` |
| `content` | `string` | 消息内容 |
| `created_at` | `string` | ISO 时间 |

### 6.6 `POST /chat`

HTTP 兼容接口，适合脚本、测试和不需要流式接收的客户端。

请求体：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---:|---|
| `thread_id` | `string` | 是 | 会话线程 ID，同一 ID 共享历史记忆 |
| `message` | `string` | 是 | 本轮输入（摘抄/章节/追问） |
| `book_title` | `string \| null` | 否 | 书名 |
| `author` | `string \| null` | 否 | 作者 |
| `mode` | `string \| null` | 否 | 当前普通聊天不使用，保留兼容 |

`mode` 可选值：

- `excerpt_reflection`
- `chapter_deep_read`
- `book_review`
- `history_qa`

响应体：

| 字段 | 类型 | 说明 |
|---|---|---|
| `thread_id` | `string` | 当前会话线程 ID |
| `mode` | `string \| null` | 普通聊天为 `null` |
| `analysis_object` | `object \| null` | 普通聊天为 `null` |
| `growth_card` | `object \| null` | 普通聊天为 `null` |
| `response` | `string` | 面向前端展示的回复文本 |

### 6.7 `POST /threads/{thread_id}/cards/generate`

请求体：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---:|---|
| `book_title` | `string \| null` | 否 | 书名 |
| `author` | `string \| null` | 否 | 作者 |
| `mode` | `string \| null` | 否 | 归档模式，空则自动识别 |

响应字段同 `ChatResponse`，但会返回 `analysis_object` 和 `growth_card`。

`analysis_object` 字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `mode` | `string` | 分析模式 |
| `card_title` | `string` | 建卡标题 |
| `card_summary` | `string` | 建卡摘要 |
| `summary` | `string` | 内容摘要 |
| `reason` | `string` | 结论依据（为什么得到该结论） |
| `core_points` | `string[]` | 核心观点 |
| `key_concepts` | `object[]` | 关键概念（`term` / `explanation`） |
| `key_quotes` | `string[]` | 关键引文 |
| `growth_themes` | `string[]` | 成长主题 |
| `reflection_questions` | `string[]` | 反思问题 |
| `micro_action` | `string` | 微行动 |

`growth_card` 字段：

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | `string` | 卡片 ID |
| `thread_id` | `string` | 所属会话 |
| `mode` | `string` | 模式 |
| `book_title` | `string \| null` | 书名 |
| `author` | `string \| null` | 作者 |
| `title` | `string` | 卡片标题 |
| `summary` | `string` | 卡片摘要 |
| `core_points` | `string[]` | 核心观点 |
| `growth_themes` | `string[]` | 成长主题 |
| `reflection_questions` | `string[]` | 反思问题 |
| `micro_action` | `string` | 微行动 |
| `created_at` | `string` | 创建时间（ISO 格式） |

### 6.8 `POST /documents/upload`

`multipart/form-data` 上传字段：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---:|---|
| `file` | `file` | 是 | 待读取文档 |

响应体：

| 字段 | 类型 | 说明 |
|---|---|---|
| `filename` | `string` | 原始文件名 |
| `object_name` | `string` | 存储对象名 |
| `storage_backend` | `string` | `local` 或 `minio` |
| `url` | `string \| null` | 本地路径或公开访问地址 |

### 6.9 `GET /threads/{thread_id}/memory`

响应体：

| 字段 | 类型 | 说明 |
|---|---|---|
| `thread_id` | `string` | 会话 ID |
| `memory` | `string[]` | 会话记忆摘要列表 |

### 6.10 `GET /threads/{thread_id}/cards`

响应体：

| 字段 | 类型 | 说明 |
|---|---|---|
| `thread_id` | `string` | 会话 ID |
| `cards` | `object[]` | 成长卡片数组（结构同 `growth_card`） |

### 6.11 `GET /health`

响应体：

| 字段 | 类型 | 说明 |
|---|---|---|
| `status` | `string` | 健康状态，固定 `ok` |

### 6.12 隐藏后台与统计接口

隐藏后台页面：`GET /__admin`。主页面和主脚本不提供入口。

后台登录：

| 接口 | 说明 |
|---|---|
| `POST /admin/auth/login` | 请求体同普通登录，验证 `admin.password_hash` |
| `POST /admin/auth/logout` | 清除后台登录态 |
| `GET /admin/auth/status` | 返回后台是否已登录 |
| `POST /admin/auth/ticket` | 消费 WebSocket 暗门返回的短期票据并写入后台登录态 |

后台统计：

| 接口 | 说明 |
|---|---|
| `GET /admin/users` | 用户统计摘要：会话数、消息数、轮次数、总 token、平均耗时 |
| `GET /admin/users/{user_id}/sessions` | 指定用户的会话统计 |
| `GET /admin/sessions/{session_id}/turns` | 指定会话的逐轮 user/assistant 对话与 token、耗时、模式 |

普通聊天中输入 `我要进入后台` 会触发后台暗门。服务端会要求输入后台密码；触发语和密码尝试都不会写入聊天记忆或 MySQL。WebSocket 暗门成功后会返回带 `ticket` 的 `/__admin` 链接，后台页会用 HTTP 消费该短期票据，避免 WebSocket 无法可靠写回 cookie 的问题。

## 7. 状态码与错误码语义

### 7.1 常见状态码

| 状态码 | 场景 |
|---:|---|
| `200` | 请求成功 |
| `303` | 页面重定向（未登录访问 `/` 跳到 `/login`） |
| `401` | 未登录访问受保护接口，或登录密码错误 |
| `422` | 请求体字段缺失/类型不匹配 |
| `500` | 服务内部异常 |

### 7.2 常见错误响应

`401` 未登录：

```json
{ "detail": "Unauthorized" }
```

`401` 密码错误：

```json
{ "detail": "密码错误" }
```

`422` 参数校验失败（示例）：

```json
{
  "detail": [
    {
      "loc": ["body", "message"],
      "msg": "Field required",
      "type": "missing"
    }
  ]
}
```

`500` 业务异常（示例）：

```json
{ "detail": "chat failed: ..." }
```

## 8. 认证机制

- 只做单密码认证，不做用户体系。
- 密码不存明文，存 `PBKDF2-SHA256` 哈希。
- 哈希格式：
  - `pbkdf2_sha256$<iterations>$<salt_b64>$<digest_b64>`
- 登录成功后，`SessionMiddleware` 在 cookie 中维护会话签名状态。
- 后台使用独立的 `admin.password_hash` 和独立 session key；普通登录不能访问后台接口。

## 9. 配置说明

配置文件：`src/app/config.yaml`

### LLM

- `llm.provider[]`
  - `type`：`qwen`/`deepseek`/`crrc`
  - `base_url` / `api_key` / `model` / `temperature` 等

### Auth

- `auth.enabled`
  - `true` 时启用登录保护
- `auth.password_hash`
  - 密码哈希
- `auth.session_secret`
  - session 签名密钥

### Admin

- `admin.enabled`
  - `true` 时启用隐藏后台
- `admin.password_hash`
  - 后台独立密码哈希
- `admin.session_key`
  - 后台登录态写入 session 的键名，默认 `admin_authenticated`

### Storage

- `storage.backend`
  - `local`：保存到 `storage.local_dir`
  - `minio`：使用 `storage.minio` 连接对象存储
- `storage.minio`
  - `endpoint` / `console_url` / `access_key` / `secret_key` / `bucket` / `secure` / `public_base_url` / `object_prefix`
  - 对象名格式：`<object_prefix>/documents/YYYY/MM/DD/<uuid>-<filename>`

### MySQL

- `database.backend=mysql` 时使用 MySQL 存储默认用户、聊天会话和聊天消息。
- `database.mysql.host/port/username/password/database/charset` 控制连接。
- `auto_create_database=true` 会自动创建数据库。
- `auto_create_tables=true` 会自动创建 `users`、`chat_sessions`、`chat_messages`。
  - `chat_messages.session_id`：会话 ID
  - `chat_messages.user_id`：用户 ID；AI 消息记录模型名称
  - `chat_messages.created_at`：消息时间
  - `chat_messages.mode`：本轮普通聊天的识别模式，可能为空
  - `chat_messages.prompt_tokens/completion_tokens/total_tokens`：当前为本地估算值，后续可替换为模型 provider usage
  - `chat_messages.duration_ms`：后端生成 AI 回复的耗时

### Trace（调试追踪）

- 环境变量 `TRACE_ENABLED`：是否启用 trace 落盘（默认 `true`）
- 环境变量 `TRACE_OUTPUT_DIR`：trace 输出目录（默认 `runtime/traces/`）
- 环境变量 `TRACE_FILE_PATH`：兼容旧配置，若是文件路径则自动使用其父目录
- 每个 `thread_id`（session）会写入单独的 Markdown 文件：`<TRACE_OUTPUT_DIR>/<thread_id>.md`
- 每条 `/chat` / `/ws/chat` 会以“可读段落”追加到对应 session 文件，包含：
  - `thread_id`、`request_id`、用户输入
  - `steps`（每个步骤的输入、输出、耗时、错误）
  - `final_result`（最终模式、分析对象、成长卡片、返回 markdown）

## 10. 生成新密码哈希

```bash
python -m app.auth.generate_hash "your-new-password"
```

把输出替换到 `config.yaml -> auth.password_hash`。

后台密码替换同理，把输出替换到 `config.yaml -> admin.password_hash`。

## 11. 本地运行

```bash
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

## 12. 测试

```bash
pytest -q
```

重点测试项：

- 图路由与核心流程
- API 基础调用
- 前端资源可访问
- 登录门禁与会话行为

## 13. 扩展建议

- 将 `InMemory` 仓储替换为 SQLite/Postgres。
- 登录从“单密码”升级为“用户 + 角色 + token/refresh”。
- 为 `/chat` 增加限流与审计日志。
- 增加 tracing（LangSmith / OpenTelemetry）和指标监控。
