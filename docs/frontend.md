# 前端开发文档

## 1. 总览

当前前端是轻量级静态页面（原生 HTML/CSS/JS），由 FastAPI 托管。

- 登录页：`/login`
- 主页面：`/`
- 归档页：`/archive`
- 图书馆页：`/library`
- 设置页：`/settings`
- 隐藏后台：`/__admin`
- 静态资源：`/assets/*`

目标是快速支撑 MVP 的输入、结果展示与会话回看。

## 2. 页面结构

- `src/app/web/login.html`
  - 登录/注册双面板，包含邮箱验证码注册与邮箱密码登录
- `src/app/web/index.html`
  - 全屏聊天工作台
  - 左侧品牌区、历史会话切换、会话假删除、读书归档列表、文档上传和书籍上下文输入
  - 右侧 AI 聊天流与输入框
- `src/app/web/library.html`
  - 图书馆页面
  - 左侧上传、筛选和书架目录，中间书架，右侧阅读器
- `src/app/web/settings.html`
  - 用户资料、模型配置、偏好与导出/注销
- `src/app/web/admin.html`
  - 隐藏后台页面，主界面不提供入口
  - 左侧用户/会话导航，右侧逐轮 token、耗时、模式统计
- `src/app/web/assets/styles.css`
  - 全局样式与响应式布局
- `src/app/web/assets/login.js`
  - 登录逻辑
- `src/app/web/assets/app.js`
  - 主页面交互逻辑
- `src/app/web/assets/library.js`
  - 图书馆上传、筛选、窗口化阅读与删除逻辑
- `src/app/web/assets/settings.js`
  - 用户设置页面逻辑
- `src/app/web/assets/admin.js`
  - 隐藏后台登录、用户/会话切换和统计渲染

## 3. 页面状态机

### 登录页状态

- `login-idle`：等待输入邮箱和密码
- `register-idle`：等待输入邮箱、验证码和两次密码
- `sending-code`：发送验证码中
- `submitting`：登录或注册请求中
- `error`：显示登录/注册失败原因
- `success`：跳转到 `/`

### 主页状态

- `idle`：等待用户输入
- `loading`：通过 `/ws/chat` 建立 WebSocket 并接收回复
- `ready`：渲染聊天回复或刷新历史会话列表
- `archiving`：把当前会话沉淀成用户级读书归档
- `error`：展示错误信息

### 隐藏后台状态

- `locked`：等待输入后台密码
- `loading`：读取用户、会话或轮次统计
- `ready`：显示用户统计和当前会话逐轮明细
- `error`：后台密码错误或统计接口失败

### 图书馆页状态

- `loading-library`：读取书架列表
- `ready`：书架、筛选和阅读器可交互
- `loading-window`：按当前页前后窗口请求页面内容
- `uploading`：上传 EPUB/PDF 中
- `error`：上传、分页或删除失败

## 4. 登录流程

1. 用户访问 `/`，未登录会被后端重定向到 `/login`。
2. 第一次使用时，注册面板先调用 `POST /auth/register/send-code` 发送邮箱验证码。
3. 用户输入验证码和两次密码后，注册面板调用 `POST /auth/register`。
4. 已有账号时，登录面板调用 `POST /auth/login`。
5. 登录或注册成功后都跳回 `/`。
6. 前端在业务请求遇到 `401` 时自动跳转 `/login`。
7. 点击“退出登录”调用 `POST /auth/logout`。

后台登录不复用普通登录密码；`/__admin` 页面调用 `POST /admin/auth/login`，成功后才能读取 `/admin/*` 统计接口。

## 5. 主页面交互流程

### 5.1 普通聊天

1. 右侧输入框发送内容。
2. 页面立即追加用户气泡，并创建助手占位气泡。
3. 前端连接 `WebSocket /ws/chat`，发送聊天载荷。
4. 后端返回 `accepted`、`chunk`、`done` 或 `error` 事件；前端把 `chunk` 逐段追加到助手气泡。
5. 对话完成后刷新左侧历史会话列表。
6. 如果本轮输入是明确归档触发语，`done.archive` 会带回用户级归档，前端刷新读书归档列表。

### 5.2 历史会话切换

1. 页面初始化时调用 `GET /threads` 读取当前登录用户的会话列表。
2. 点击历史会话后调用 `GET /threads/{thread_id}/messages`。
3. 前端清空当前聊天流并按 `role` 回放消息。
4. 后续发送继续使用该 `thread_id`。

### 5.3 会话删除

1. 点击历史会话旁边的“删除”按钮。
2. 前端调用 `DELETE /threads/{thread_id}`。
3. 后端只做假删除，前端刷新会话列表；原消息仍保留在后端。

### 5.4 读书归档

1. 点击“归档当前想法”调用 `POST /threads/{thread_id}/archive`。
2. 用户也可以在聊天里输入“把这个想法归档一下”等明确触发语，后端会在 WebSocket 链路中生成归档。
3. 前端调用 `GET /archives` 渲染全部用户级归档。
4. 每条归档展示归档内容，并可展开查看当时会话上下文摘要。
5. 当前最小版只总结当前会话，不做跨会话历史记忆检索。

### 5.5 上传文档

上传按钮调用 `POST /documents/upload`。存储后端由 `src/app/config.yaml` 的 `storage` 段控制。

### 5.6 图书馆

1. 页面初始化时调用 `GET /library/books` 读取当前用户书架。
2. 上传表单调用 `POST /library/books/upload`，成功后刷新书架并自动打开新书。
3. 点击书籍时先调用 `GET /library/books/{book_id}` 获取当前书元数据。
4. 阅读器随后调用 `GET /library/books/{book_id}/pages?current_page=...&window_size=10&font_scale=...`。
5. 前端只缓存当前页前后 10 页窗口；翻页接近边界时再请求下一窗口。
6. EPUB 允许 `A- / A+` 调整字号并触发重新分页；PDF 按钮禁用，始终沿用原始分页。
7. 删除调用 `DELETE /library/books/{book_id}`，从书架移除并清空当前阅读上下文。

### 5.7 隐藏后台

1. 用户直接访问 `/__admin`，或在聊天中输入 `我要进入后台` 并通过后台密码验证后获得隐藏链接。
2. 后台页不在主界面展示入口。
3. 输入后台密码后调用 `POST /admin/auth/login`。
4. 登录成功后读取 `GET /admin/users`。
5. 点击用户后读取 `GET /admin/users/{user_id}/sessions`。
6. 点击会话后读取 `GET /admin/sessions/{session_id}/turns`，展示每轮对话的 token、耗时和识别模式。

暗门触发语和后台密码尝试由后端在普通聊天落库前拦截，不保存到聊天记忆。

## 6. 前后端数据契约（字段逐项）

### 6.1 发送验证码接口 `POST /auth/register/send-code`

请求：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---:|---|
| `email` | `string` | 是 | 注册邮箱 |

响应：

| 字段 | 类型 | 说明 |
|---|---|---|
| `success` | `boolean` | 是否成功 |
| `message` | `string` | 提示信息 |

说明：

- 验证码保存在服务端缓存，不会返回给前端。
- 默认有效期约 5 分钟。
- 同一邮箱 60 秒内不可重复发送。
- 同一 IP 每小时发送次数受限。

### 6.2 注册接口 `POST /auth/register`

请求：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---:|---|
| `email` | `string` | 是 | 注册邮箱 |
| `code` | `string` | 是 | 邮箱验证码 |
| `password` | `string` | 是 | 密码 |
| `confirm_password` | `string` | 是 | 再输一次密码 |

### 6.3 登录接口 `POST /auth/login`

请求：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---:|---|
| `email` | `string` | 是 | 已注册邮箱 |
| `password` | `string` | 是 | 用户输入的密码 |

响应：

| 字段 | 类型 | 说明 |
|---|---|---|
| `success` | `boolean` | 是否成功 |
| `message` | `string` | 提示信息 |

### 6.4 对话 WebSocket `/ws/chat`

前端默认普通聊天通道，固定使用当前页面同源地址拼接 `WebSocket /ws/chat`。

客户端发送 JSON：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---:|---|
| `thread_id` | `string` | 是 | 会话 ID，用于记忆绑定 |
| `message` | `string` | 是 | 本轮输入 |
| `book_title` | `string \| null` | 否 | 书名 |
| `author` | `string \| null` | 否 | 作者 |
| `mode` | `string \| null` | 否 | 主界面普通聊天固定传 `null`，为兼容接口保留 |

服务端事件：

| `type` | 字段 | 说明 |
|---|---|---|
| `accepted` | `thread_id` | 后端已收到消息 |
| `chunk` | `content` | 助手回复片段 |
| `done` | `thread_id` / `response` / `analysis_object` / `growth_card` / `archive` | 完整回复结束，普通聊天的分析对象和成长卡片为空；归档触发时 `archive` 不为空 |
| `error` | `status` / `detail` | 认证、参数或服务错误 |

### 6.5 HTTP 兼容接口 `POST /chat`

请求：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---:|---|
| `thread_id` | `string` | 是 | 会话 ID，用于记忆绑定 |
| `message` | `string` | 是 | 本轮输入 |
| `book_title` | `string \| null` | 否 | 书名 |
| `author` | `string \| null` | 否 | 作者 |
| `mode` | `string \| null` | 否 | 普通聊天保留兼容，归档时才使用 |

响应：

| 字段 | 类型 | 说明 |
|---|---|---|
| `thread_id` | `string` | 会话 ID |
| `mode` | `string \| null` | 普通聊天为 `null` |
| `analysis_object` | `object \| null` | 普通聊天为 `null` |
| `growth_card` | `object \| null` | 普通聊天为 `null` |
| `archive` | `object \| null` | 明确归档触发时返回用户级归档 |
| `response` | `string` | 助手回复文本 |

### 6.6 当前用户接口 `GET /users/current`

响应：

| 字段 | 类型 | 说明 |
|---|---|---|
| `user.id` | `string` | 当前登录用户 ID |
| `user.username` | `string` | 当前登录邮箱 |
| `user.display_name` | `string` | 展示名 |

### 6.7 会话列表接口 `GET /threads`

响应：

| 字段 | 类型 | 说明 |
|---|---|---|
| `user` | `object` | 当前登录用户 |
| `threads` | `object[]` | 当前用户的会话列表 |

每个 `thread` 包含：`id/user_id/title/book_title/author/created_at/updated_at/last_message_at/message_count`。

### 6.8 会话消息接口 `GET /threads/{thread_id}/messages`

每条消息包含：`id/session_id/user_id/role/content/created_at`。AI 消息的 `user_id` 是模型名称。

### 6.9 会话删除接口 `DELETE /threads/{thread_id}`

从当前用户侧边栏隐藏会话。后端保留消息，不做物理删除。

### 6.10 用户级归档接口 `POST /threads/{thread_id}/archive`

把当前会话内容沉淀为一条用户级读书归档。

响应中 `archive` 包含：`id/user_id/source_session_id/source_session_title/title/content/session_summary/object_name/storage_backend/url/created_at`。

### 6.11 归档列表接口 `GET /archives`

返回当前用户全部读书归档。归档不依赖会话列表展示，即使原会话被假删除，归档仍会显示。

### 6.12 旧成长卡片接口 `POST /threads/{thread_id}/cards/generate`

主界面当前不展示该入口，但接口仍保留，便于后续重新接入或由其他客户端调用。

请求：

### 6.13 图书馆接口

#### `POST /library/books/upload`

- `multipart/form-data`
- 字段：
  - `file`
  - `title`（可选）
  - `author`（可选）
- 成功后返回单本书元数据。

#### `GET /library/books`

- 返回：
  - `books`：当前用户书架列表

#### `GET /library/books/{book_id}`

- 返回单本书元数据，至少包含：
  - `id`
  - `user_id`
  - `filename`
  - `title`
  - `author`
  - `format`
  - `total_pages`
  - `supports_font_resize`

#### `GET /library/books/{book_id}/pages`

- Query：
  - `current_page`
  - `window_size`
  - `font_scale`
- 返回：
  - `book`
  - `current_page`
  - `total_pages`
  - `start_page`
  - `end_page`
  - `pages`
- 说明：
  - 前端默认请求 `window_size=10`
  - EPUB 变更 `font_scale` 会导致重新分页
  - PDF 固定分页，不支持字号缩放

#### `DELETE /library/books/{book_id}`

- 成功返回：
  - `success`
  - `book_id`

| 字段 | 类型 | 必填 | 说明 |
|---|---|---:|---|
| `book_title` | `string \| null` | 否 | 书名 |
| `author` | `string \| null` | 否 | 作者 |
| `mode` | `string \| null` | 否 | 归档模式，空则自动识别 |

响应：同 `/chat`，但会返回 `analysis_object` 和 `growth_card`。

### 6.11 文档上传接口 `POST /documents/upload`

请求：`multipart/form-data`，字段名 `file`。

响应：

| 字段 | 类型 | 说明 |
|---|---|---|
| `filename` | `string` | 原始文件名 |
| `object_name` | `string` | 存储对象名 |
| `storage_backend` | `string` | 存储后端 |
| `url` | `string \| null` | 文件位置 |

### 6.12 记忆接口 `GET /threads/{thread_id}/memory`

响应：

| 字段 | 类型 | 说明 |
|---|---|---|
| `thread_id` | `string` | 会话 ID |
| `memory` | `string[]` | 记忆摘要列表 |

### 6.13 卡片接口 `GET /threads/{thread_id}/cards`

响应：

| 字段 | 类型 | 说明 |
|---|---|---|
| `thread_id` | `string` | 会话 ID |
| `cards` | `object[]` | 卡片列表 |

### 6.14 隐藏后台接口

后台登录接口：

| 接口 | 前端用途 |
|---|---|
| `GET /admin/auth/status` | 判断是否已进入后台 |
| `POST /admin/auth/login` | 后台密码登录 |
| `POST /admin/auth/logout` | 退出后台 |
| `POST /admin/auth/ticket` | 消费聊天暗门返回的短期票据 |

后台统计接口：

| 接口 | 前端用途 |
|---|---|
| `GET /admin/users` | 渲染左侧用户列表和用户级统计 |
| `GET /admin/users/{user_id}/sessions` | 渲染所选用户的会话列表 |
| `GET /admin/sessions/{session_id}/turns` | 渲染所选会话逐轮明细 |

## 7. 前端错误处理规范

### 7.1 状态码处理

| 状态码 | 前端行为 |
|---:|---|
| `200` | 正常渲染数据 |
| `303` | 浏览器自动重定向（主要是页面路由） |
| `401` | 跳转 `/login` |
| `422` | 显示“参数错误/输入不完整” |
| `500` | 显示“请求失败”，附带后端 detail |

### 7.2 关键错误场景

- 登录密码错误：登录页显示后端错误文本。
- 会话失效：主页调用 API 返回 `401`，自动跳转登录页。
- 网络失败：显示 `fetch` 异常信息。

## 8. 样式与布局说明

- 视觉：简洁、留白、半透明面板，偏文艺和 Apple 风
- 布局：主页面为桌面左侧功能栏 + 右侧全屏聊天；后台为左侧用户/会话导航 + 右侧统计明细，移动端上下排列
- 字体：中文优先，英文 fallback
- 动效：轻量 reveal 动画（首屏展示）

## 9. 本地调试

1. 启动后端服务。
2. 浏览器打开 `http://127.0.0.1:8000/login`。
3. 登录成功后进入主页。
4. 打开开发者工具观察网络请求和返回数据。

## 10. 前端测试

已有测试覆盖：

- 登录页与静态资源可访问：`tests/test_frontend.py`
- 登录门禁与接口访问：`tests/test_auth_login.py`
- 隐藏后台静态资源和主界面不暴露后台入口：`tests/test_frontend.py`

执行：

```bash
pytest -q tests/test_frontend.py tests/test_auth_login.py
```

## 11. 后续前端扩展建议

- 把 markdown 文本改成真正的 markdown 渲染组件。
- 增加用户切换入口与多用户隔离展示。
- 增加卡片筛选/搜索。
- 增加加载态骨架屏和错误提示分级展示。
- 引入前端框架（React/Vue）做状态管理与组件化。
