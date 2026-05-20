# 代码结构与提示词规范

本规范用于统一本仓库的代码组织方式与提示词管理方式，避免后续出现“提示词散落在代码中”“单文件过大难维护”“前后端职责混杂”等问题。

## 1. 目标

1. 保证提示词可检索、可复用、可审计。
2. 保证目录职责清晰，减少跨层耦合。
3. 保证关键逻辑可测试，改动可追踪。

## 2. 目录职责

1. `src/app/api/` 只负责协议层：参数校验、鉴权、调用服务、返回响应，不承载复杂业务规则。
2. `src/app/services/` 负责业务编排和规则实现，不直接依赖前端 DOM 或页面状态。
3. `src/app/persistence/` 负责仓储协议、ORM/SQL、数据归一化与迁移兜底。
4. `src/app/web/assets/` 只放页面交互和展示逻辑；可复用逻辑优先拆成独立模块，不在超长文件中无限追加。
5. `docs/` 放协作与用户文档，涉及行为变更时必须同步更新。

## 3. 提示词管理规范（强制）

1. 所有模型提示词必须集中放在 `src/app/llm/templates/`。
2. 禁止在 `*.py` 中直接拼接长提示词正文（允许少量 fallback 文案，但不作为主提示词来源）。
3. 模板命名统一为 `<domain>_<purpose>_prompt.txt`，例如：
4. `daily_record_insight_prompt.txt`
5. `task_template_decision_prompt.txt`
6. 模板渲染统一通过 `PromptManager`，禁止每个模块重复实现文件读取逻辑。
7. 模板中的动态数据优先使用结构化字段（例如 JSON 字符串占位）传入，避免拼接散字符串。
8. 修改提示词时，至少更新对应接口或服务的定向测试。

## 4. 代码结构规范（强制）

1. 单个函数职责单一；超过 80 行时应评估拆分。
2. 单个文件超过 1500 行时，必须在本轮或后续计划中给出拆分方案并记录在 `CONTRIBUTING.md`。
3. 公共常量、枚举、正则规则优先集中定义，避免在多处复制。
4. 新增关键逻辑必须补充“目的+边界”的注释，不写无效注释。
5. 后端行为变更必须补测试；纯文档改动可不跑全量，但要写明验证方式。

## 5. 本轮结构检查结论（2026-05-20）

1. 已整改：每日记录见解提示词从 `routes.py` 内联字符串迁移到 `src/app/llm/templates/daily_record_insight_prompt.txt`。
2. 已整改：任务模板决策提示词从 `task_ai_planner.py` 内联字符串迁移到 `src/app/llm/templates/task_template_decision_prompt.txt`。
3. 待持续优化：以下文件体量偏大，建议后续按模块拆分：
4. `src/app/web/assets/tasks.js`（3884 行）
5. `src/app/persistence/chat_repository.py`（2466 行）
6. `src/app/api/routes.py`（2317 行）
