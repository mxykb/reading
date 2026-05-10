# Library Reader Backend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为图书馆阅读器提供后端上传、书架元数据、分页窗口读取和删除能力，支持 EPUB/PDF，两端前端可直接按页接入。

**Architecture:** 新增独立 `LibraryService` 负责书籍元数据持久化、对象存储复用和阅读窗口编排；新增 `reader_parser` 负责 EPUB/PDF 格式识别与分页抽取；通过 `routes.py` 暴露面向前端的 REST API，并保持用户作用域与现有认证/默认用户机制一致。

**Tech Stack:** FastAPI、Pydantic、现有 `DocumentStorage`、标准库 `zipfile/xml/html.parser`、`pypdf`

---

### Task 1: 补齐 API 契约测试

**Files:**
- Create: `tests/test_library_api.py`
- Reference: `tests/test_api.py`

- [ ] **Step 1: 写失败测试，锁定接口契约**

覆盖：
- `POST /library/books/upload`
- `GET /library/books`
- `GET /library/books/{book_id}`
- `GET /library/books/{book_id}/pages`
- `DELETE /library/books/{book_id}`
- 不支持格式、非法页码

- [ ] **Step 2: 跑单测确认失败**

Run: `uv run pytest -q tests/test_library_api.py`
Expected: FAIL，提示路由或响应模型不存在。

### Task 2: 实现书籍领域模型与解析能力

**Files:**
- Modify: `src/app/domain/models.py`
- Create: `src/app/services/reader_parser.py`
- Modify: `pyproject.toml`

- [ ] **Step 1: 增加图书元数据和分页领域模型**

新增书籍元数据模型，至少包含：
- `id`
- `user_id`
- `title`
- `author`
- `format`
- `object_name`
- `url`
- `total_pages`
- `supports_font_resize`
- `created_at`
- `updated_at`

- [ ] **Step 2: 增加 PDF/EPUB 识别与解析实现**

要求：
- PDF 识别优先基于扩展名和 `%PDF` 文件头
- EPUB 识别优先基于扩展名和 `mimetype=application/epub+zip`
- EPUB 使用标准库解析 OPF、metadata、spine、xhtml 文本
- PDF 使用 `pypdf` 读取元数据和固定页文本

- [ ] **Step 3: 跑测试确认仍为红灯但错误前进到实现层**

Run: `uv run pytest -q tests/test_library_api.py -k upload`
Expected: FAIL，不再是“路由不存在”，而是“服务实现缺失”或字段不匹配。

### Task 3: 实现 LibraryService 与对象持久化

**Files:**
- Modify: `src/app/services/document_storage.py`
- Create: `src/app/services/library_service.py`

- [ ] **Step 1: 扩展对象存储公共能力**

要求：
- 支持写入稳定 object key
- 支持按 prefix 列出对象
- 支持删除对象

- [ ] **Step 2: 实现书架元数据持久化和书籍上传**

要求：
- 复用 `DocumentStorage` 保存原始文件
- 元数据以 JSON 形式按用户持久化
- 列表按 `created_at` 倒序
- 删除时同时删除元数据与原始对象

- [ ] **Step 3: 跑测试验证上传/列表/详情/删除转绿**

Run: `uv run pytest -q tests/test_library_api.py -k "upload or list or delete or detail"`
Expected: PASS

### Task 4: 实现分页窗口与 EPUB 重新分页

**Files:**
- Create: `src/app/services/book_reader.py`
- Modify: `src/app/services/library_service.py`

- [ ] **Step 1: 实现 PDF 固定分页窗口**

要求：
- 返回 `current_page/window_size` 所需窗口
- `total_pages` 固定来自 PDF 原始页数
- `font_scale` 固定视为 `1.0`

- [ ] **Step 2: 实现 EPUB 按字体缩放重新分页**

要求：
- 默认 `font_scale=1.0`
- `font_scale` 变化导致 `total_pages` 和窗口页内容变化
- 仅返回窗口页，不一次性返回整本书内容

- [ ] **Step 3: 跑测试验证分页能力转绿**

Run: `uv run pytest -q tests/test_library_api.py -k "pages or font_scale or invalid"`
Expected: PASS

### Task 5: 接入 FastAPI 路由并完成收尾验证

**Files:**
- Modify: `src/app/api/schemas.py`
- Modify: `src/app/api/routes.py`
- Modify: `CONTRIBUTING.md`

- [ ] **Step 1: 增加响应模型和 5 个图书馆 API**

按以下契约：
- `POST /library/books/upload`
- `GET /library/books`
- `GET /library/books/{book_id}`
- `GET /library/books/{book_id}/pages`
- `DELETE /library/books/{book_id}`

- [ ] **Step 2: 运行目标测试集**

Run: `uv run pytest -q tests/test_library_api.py tests/test_api.py tests/test_storage_config.py`
Expected: PASS

- [ ] **Step 3: 追加协作记录**

在 `CONTRIBUTING.md` 记录：
- 分支
- 请求
- 改动
- 验证
- 后续
