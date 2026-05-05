# 会话假删除与当前会话归档设计

## 范围

本轮先做最简单实现：

- 会话允许删除，但后端只做假删除。
- 归档只总结当前会话到当前为止的内容。
- 归档是用户级资源，不依赖会话列表展示。
- 归档内容和当时会话上下文摘要保存为 JSON 对象，可写入 MinIO 或本地存储。

暂不做跨会话历史记忆检索、用户切换、归档搜索和恢复会话。

## 数据模型

新增 `UserArchive`：

- `id`
- `user_id`
- `source_session_id`
- `source_session_title`
- `book_title`
- `author`
- `title`
- `content`
- `session_summary`
- `object_name`
- `storage_backend`
- `url`
- `created_at`

`chat_sessions` 增加 `is_deleted` 和 `deleted_at`。列表接口过滤假删除会话，消息仍保留。

## 存储

新增 `ArchiveStorage`，复用项目 `storage` 配置：

- local：写入 `local_dir/<object_name>`
- minio：写入配置的 bucket

对象名：

```text
<object_prefix>/archives/<user_id>/YYYY/MM/DD/<archive_id>.json
```

## API

- `DELETE /threads/{thread_id}`：当前用户会话假删除。
- `POST /threads/{thread_id}/archive`：把当前会话生成一条用户级归档。
- `GET /archives`：读取当前用户全部归档。

`/ws/chat` 和 `/chat` 遇到明确归档触发语时，也会生成当前会话归档。最小触发语只覆盖强意图表达，例如“把这个想法归档一下”“帮我归档”“做个阶段性总结”。

## 前端

主界面侧边栏新增：

- 当前会话归档按钮。
- 读书归档列表。
- 会话删除按钮。

归档列表展示归档内容，并可展开查看生成该归档时的会话上下文摘要。

## 验证

覆盖测试：

- 删除会话后用户列表不可见，但仓储消息仍存在。
- 当前会话归档可生成 JSON 存储对象，并可在 `/archives` 读取。
- WebSocket 归档触发语会生成归档并在 `done.archive` 返回。
- 前端静态契约包含归档列表、删除入口和对应 JS 方法。
