# 前端开发文档

## 1. 总览

当前前端是轻量级静态页面（原生 HTML/CSS/JS），由 FastAPI 托管。

- 登录页：`/login`
- 主页面：`/`
- 静态资源：`/assets/*`

目标是快速支撑 MVP 的输入、结果展示与会话回看。

## 2. 页面结构

- `src/app/web/login.html`
  - 密码输入与登录提交
- `src/app/web/index.html`
  - 输入表单
  - markdown 结果区
  - 成长卡片区
  - 会话记忆区
  - 卡片沉淀区
- `src/app/web/assets/styles.css`
  - 全局样式与响应式布局
- `src/app/web/assets/login.js`
  - 登录逻辑
- `src/app/web/assets/app.js`
  - 主页面交互逻辑

## 3. 页面状态机

### 登录页状态

- `idle`：等待输入密码
- `submitting`：登录请求中
- `error`：显示登录失败原因
- `success`：跳转到 `/`

### 主页状态

- `idle`：等待用户输入
- `loading`：调用 `/chat`
- `ready`：渲染 response + analysis + card + memory + cards
- `error`：展示错误信息

## 4. 登录流程

1. 用户访问 `/`，未登录会被后端重定向到 `/login`。
2. 登录页调用 `POST /auth/login`。
3. 登录成功后跳回 `/`。
4. 前端在业务请求遇到 `401` 时自动跳转 `/login`。
5. 点击“退出登录”调用 `POST /auth/logout`。

## 5. 主页面交互流程

### 5.1 生成成长卡片

1. 填写表单（`thread_id`、书名、作者、message、可选 mode）。
2. 提交后调用 `POST /chat`。
3. 成功后渲染：
   - `response`（markdown文本）
   - `analysis_object`（JSON）
   - `growth_card`（摘要视图）
4. 随后自动拉取：
   - `GET /threads/{thread_id}/memory`
   - `GET /threads/{thread_id}/cards`

### 5.2 刷新记忆

“刷新记忆”按钮只触发 memory/cards 两个查询，不触发新分析。

### 5.3 示例填充

“填入示例”按钮会预置一条摘抄输入，便于快速体验。

## 6. 前后端数据契约（字段逐项）

### 6.1 登录接口 `POST /auth/login`

请求：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---:|---|
| `password` | `string` | 是 | 用户输入的密码 |

响应：

| 字段 | 类型 | 说明 |
|---|---|---|
| `success` | `boolean` | 是否成功 |
| `message` | `string` | 提示信息 |

### 6.2 对话接口 `POST /chat`

请求：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---:|---|
| `thread_id` | `string` | 是 | 会话 ID，用于记忆绑定 |
| `message` | `string` | 是 | 本轮输入 |
| `book_title` | `string \| null` | 否 | 书名 |
| `author` | `string \| null` | 否 | 作者 |
| `mode` | `string \| null` | 否 | 模式，空则后端自动识别 |

响应：

| 字段 | 类型 | 说明 |
|---|---|---|
| `thread_id` | `string` | 会话 ID |
| `mode` | `string \| null` | 后端识别或指定模式 |
| `analysis_object` | `object \| null` | 结构化分析结果 |
| `growth_card` | `object \| null` | 成长卡片 |
| `response` | `string` | markdown 文本 |

### 6.3 记忆接口 `GET /threads/{thread_id}/memory`

响应：

| 字段 | 类型 | 说明 |
|---|---|---|
| `thread_id` | `string` | 会话 ID |
| `memory` | `string[]` | 记忆摘要列表 |

### 6.4 卡片接口 `GET /threads/{thread_id}/cards`

响应：

| 字段 | 类型 | 说明 |
|---|---|---|
| `thread_id` | `string` | 会话 ID |
| `cards` | `object[]` | 卡片列表 |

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

- 视觉：暖色渐变背景 + 毛玻璃卡片
- 布局：桌面双列、移动端单列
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

执行：

```bash
pytest -q tests/test_frontend.py tests/test_auth_login.py
```

## 11. 后续前端扩展建议

- 把 markdown 文本改成真正的 markdown 渲染组件。
- 增加“历史会话切换”与“卡片筛选/搜索”。
- 增加加载态骨架屏和错误提示分级展示。
- 引入前端框架（React/Vue）做状态管理与组件化。
