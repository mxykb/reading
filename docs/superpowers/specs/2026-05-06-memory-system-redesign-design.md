# 记忆系统重构设计

## 目标

把当前“会话记忆 + 成长卡片 + 用户归档”的松散实现，重构为三类核心记忆协同工作的系统：

- 阶段性记忆：每 20 轮完整对话自动总结一次，且不能跨手动归档点。
- 工作记忆：服务当前回答，由长期事实、当前阶段已沉淀记忆和当前阶段未沉淀对话组成。
- 长期事实记忆：沉淀用户偏好、背景、稳定约束、角色设定等可跨任务复用的信息。

本轮设计目标是统一数据边界、图流程、提示词职责和异步沉淀链路，为后续实现提供稳定约束。

## 范围

本设计覆盖：

- 普通聊天从轻量 service 流程升级为基于 LangGraph 的同步图 + 异步图。
- 三类记忆的数据模型、边界和拼装方式。
- 每轮对话的结构化记忆评估结果。
- 手动归档与自动阶段总结的协作关系。
- 提示词拆分方式和后端仓储方向。

本设计暂不覆盖：

- 向量检索。
- 多用户切换 UI。
- 记忆可视化管理页面。
- 后台人工审核长期事实。
- 分布式任务队列或跨进程调度实现细节。

## 核心概念

### 1. Turn

一轮对话固定定义为：

- 1 条用户消息。
- 1 条助手回复。

只有同时存在 user message 和 assistant message，才计为一个完整 turn。阶段性记忆按 turn 计数，不按单条 message 计数。

### 2. Segment

`segment` 是新的记忆边界，表示“从上一个手动归档点之后，到下一个手动归档点之前”的连续会话窗口。

约束：

- 一个 thread 在任意时刻最多只有一个 open segment。
- 自动阶段性记忆只能在单个 segment 内生成。
- 手动归档一旦发生，当前 open segment 必须立即关闭。
- 新一轮普通聊天会在该 thread 上开启新的 segment。

### 3. 阶段性记忆

阶段性记忆是系统给模型复用的压缩记忆，不直接等同于用户可见归档。

约束：

- 每满 20 个完整 turn 自动生成 1 条。
- 只能总结当前 segment 内连续的 20 个 turn。
- 不能跨 segment，也就不能跨手动归档点。
- 对不足 20 轮的尾部 turn，不自动生成阶段性记忆；若遇到手动归档，则进入归档整理范围。

### 4. 工作记忆

工作记忆不是独立持久化对象，而是在每次回答前动态装配的上下文。

建议顺序：

1. `active long_term_facts`
2. 当前 segment 已生成的 `phase_memories`
3. 当前 segment 尚未被阶段性记忆覆盖的最近 raw turns

### 5. 长期事实记忆

长期事实记忆是用户级资源，不绑定单个 segment。

采用“平衡模式”：

- 模型可写入候选长期事实。
- 每条事实必须带 `confidence` 和 `evidence`。
- 后续允许 supersede、invalidate 或忽略。

## 总体架构

普通聊天流程拆为两个子图：

- 同步聊天图：负责尽快回答用户。
- 异步记忆图：负责沉淀、评估、阶段总结和长期事实更新。

### 同步聊天图

建议节点：

1. `load_active_segment`
2. `load_working_memory`
3. `generate_chat_response`
4. `persist_turn`
5. `detect_manual_archive_intent`
6. `dispatch_memory_pipeline`

职责：

- 装载当前 open segment。
- 在回答前拼装工作记忆。
- 生成用户可见回复。
- 落库 user/assistant turn。
- 标记本轮是否含手动归档意图。
- 异步派发记忆沉淀任务。

### 异步记忆图

建议节点：

1. `evaluate_turn_memory`
2. `persist_turn_evaluation`
3. `upsert_long_term_facts`
4. `check_phase_window_ready`
5. `generate_phase_memory`
6. `persist_phase_memory`
7. `handle_manual_archive`

职责：

- 评估本轮对话质量和记忆价值。
- 落库结构化评估结果。
- 更新长期事实。
- 判断当前 segment 是否达到新的 20 turn 边界。
- 必要时生成阶段性记忆。
- 必要时处理手动归档并关闭 segment。

## 数据模型

### 1. `memory_segments`

代表 thread 内的阶段窗口。

建议字段：

- `id`
- `user_id`
- `thread_id`
- `segment_index`
- `start_message_id`
- `end_message_id`
- `start_turn_index`
- `end_turn_index`
- `status`：`open | closed`
- `closed_by`：`manual_archive | auto_rollover | system`
- `created_at`
- `closed_at`

约束：

- `(thread_id, status='open')` 只能存在一条。
- `segment_index` 在同一 thread 内递增。

### 2. `turn_memory_evaluations`

代表某个完整 turn 的记忆评估结果。

建议字段：

- `id`
- `segment_id`
- `thread_id`
- `turn_index`
- `user_message_id`
- `assistant_message_id`
- `conversation_quality_score`
- `quality_reason`
- `is_phase_memory_worthy`
- `phase_memory_reason`
- `long_term_fact_signal`
- `raw_model_output`
- `status`：`success | failed`
- `created_at`

用途：

- 作为阶段性记忆素材筛选依据。
- 为后台排查和重放保留原始 JSON。

### 3. `phase_memories`

代表某个 segment 内每 20 turn 一组的阶段性记忆。

建议字段：

- `id`
- `segment_id`
- `thread_id`
- `user_id`
- `batch_no`
- `start_turn_index`
- `end_turn_index`
- `summary`
- `themes`
- `open_questions`
- `next_actions`
- `source_turn_count`
- `created_at`

约束：

- 同一 `segment_id + batch_no` 唯一。
- `source_turn_count` 固定为 20，除非未来显式支持其他批次大小。

### 4. `long_term_facts`

代表用户级长期事实。

建议字段：

- `id`
- `user_id`
- `fact_type`：`preference | background | constraint | persona | goal`
- `content`
- `confidence`
- `evidence`
- `source_thread_id`
- `source_segment_id`
- `source_turn_index`
- `status`：`active | superseded | invalidated`
- `valid_from`
- `valid_to`
- `updated_at`

约束：

- 不直接覆盖旧记录，采用版本化追加。
- 工作记忆只加载 `active` 事实。

### 5. 归档检查点

当前 `UserArchive` 保留为用户可见归档产物。

需要补齐的归档边界信息：

- `source_segment_id`
- `segment_end_turn_index`
- `archive_kind`：当前设计仅需 `manual`

如果不希望新增单独表，可把这些检查点字段直接并入 `UserArchive`。

## 工作记忆拼装规则

每次普通聊天前，后端从数据库构造 3 段上下文：

### 1. 长期事实背景

仅加载 `active long_term_facts`，按 `updated_at` 倒序取最近且可信度较高的若干条。

用途：

- 提供稳定偏好和人格一致性。
- 作为当前回答的长期背景。

### 2. 当前阶段已沉淀记忆

读取当前 open segment 下已生成的 `phase_memories`。

用途：

- 让模型快速掌握当前阶段已经形成的主题、问题和行动线索。

### 3. 当前阶段未沉淀对话

读取当前 open segment 中尚未被 `phase_memories` 覆盖的 raw turns。

用途：

- 保留最新语境，避免阶段总结滞后导致回答脱离当前话题。

工作记忆最终应以分区文本传给 prompt，而不是把全部历史简单拼接。

## 提示词设计

### 1. `chat_response_prompt`

职责：

- 只负责回答用户。
- 输入工作记忆和本轮用户问题。
- 输出自然语言。

约束：

- 不输出 JSON。
- 不输出内部记忆判断。
- 不声明“已归档”或“已写入长期记忆”。

### 2. `turn_memory_evaluator_prompt`

职责：

- 评估本轮 turn 是否值得沉淀。
- 判断是否存在长期事实候选。

输入建议：

- 当前 turn 的 user/assistant 内容。
- 当前 segment 的简短上下文。
- 当前 active long-term facts。

输出必须为固定 JSON。

建议结构：

```json
{
  "conversation_quality_score": 82,
  "quality_reason": "用户表达清晰，助手回应形成了稳定洞见。",
  "is_phase_memory_worthy": true,
  "phase_memory_reason": "本轮形成了可复用的阶段主题。",
  "long_term_fact_signal": true,
  "long_term_facts": [
    {
      "fact_type": "preference",
      "content": "用户偏好把阅读讨论落到可执行的小行动。",
      "confidence": 0.86,
      "evidence": "用户连续要求输出可执行下一步。"
    }
  ]
}
```

约束：

- `conversation_quality_score` 取值 `0-100`。
- `long_term_facts` 可为空数组。
- 每条长期事实必须带 `confidence` 和 `evidence`。

### 3. `phase_memory_summarizer_prompt`

职责：

- 将单个 segment 中连续 20 turn 总结成阶段性记忆。

输出建议固定为结构化对象，包含：

- `summary`
- `themes`
- `open_questions`
- `next_actions`

### 4. `manual_archive_prompt`

职责：

- 在用户显式归档时，把当前 segment 中尚未结束的整段对话整理成用户可读归档。

约束：

- 输出偏用户可读内容。
- 可以吸收当前 segment 已存在的阶段性记忆，但不能遗漏未满 20 turn 的尾部原始对话。

## 手动归档与自动阶段总结

### 自动阶段总结规则

- 只在 open segment 内运行。
- 每满 20 个完整 turn 触发一次。
- 只总结这一批 20 turn。

### 手动归档规则

- 手动归档优先级高于自动阶段总结。
- 触发后，当前 segment 必须关闭。
- 已生成的 `phase_memories` 保留。
- 未满 20 turn 的尾部内容不能丢失，应进入本次 archive 的整理范围。
- 归档完成后，当前 thread 不立即自动创建新 segment；下一次普通聊天到来时再创建。

## 对现有实现的影响

### 1. `ReadingService`

[`src/app/services/reading_service.py`](D:/pythonProject/reading/src/app/services/reading_service.py)

现状：

- 同时承担普通聊天、会话状态、归档、内存 conversation log 和部分记忆逻辑。

调整方向：

- 去掉以进程内字典为真相源的 `conversation_logs` 和 `last_card_offsets`。
- 将“加载工作记忆”“segment 管理”“异步记忆派发”“归档关闭阶段”拆为独立 orchestration 能力。

### 2. `ChatRepository`

[`src/app/persistence/chat_repository.py`](D:/pythonProject/reading/src/app/persistence/chat_repository.py)

现状：

- 只覆盖 users、chat_sessions、chat_messages 和后台统计。

调整方向：

- 增加 segment、turn evaluation、phase memory、long-term fact 的仓储接口和 MySQL 实现。

### 3. `LLM Client`

[`src/app/llm/client.py`](D:/pythonProject/reading/src/app/llm/client.py)

现状：

- 主要覆盖普通聊天、分类和分析。

调整方向：

- 增加结构化 turn memory evaluation 调用。
- 增加 phase memory summarization 调用。
- 增加 manual archive summarization 调用。

### 4. Prompt Templates

[`src/app/llm/templates/`](D:/pythonProject/reading/src/app/llm/templates)

现状：

- `general_chat_prompt.txt` 同时承载工作记忆说明和普通对话约束。

调整方向：

- 保留或重写聊天 prompt。
- 新增 `turn_memory_evaluator_prompt.txt`
- 新增 `phase_memory_summarizer_prompt.txt`
- 新增 `manual_archive_prompt.txt`

## 迁移原则

- `chat_messages` 继续作为原始对话真相源。
- 新记忆结构建立后，工作记忆优先从新表读取。
- 老的 `MemoryRepository` 可先保留兼容层，但应逐步退场，不再作为核心真相源。
- 已有 `UserArchive` 不删除，但补充 segment 边界字段。

## 测试要求

后续实现至少覆盖：

- open segment 创建、关闭和归档截断行为。
- 20 turn 自动生成阶段性记忆。
- 自动阶段性记忆不跨手动归档点。
- 工作记忆按“长期事实 + 阶段记忆 + 未沉淀 turn”顺序装配。
- turn memory evaluation 结构化 JSON 的解析与落库。
- 长期事实的新增、supersede 和 invalidate。
- WebSocket 与 HTTP 普通聊天都能触发同一套同步图和异步记忆图。

## 非目标与后续

本设计暂不要求：

- 对长期事实做人工审核 UI。
- 接入向量检索或 rerank。
- 将阶段性记忆导出给前端独立浏览。

后续可以继续扩展：

- 后台记忆调试页面。
- 长期事实冲突处理策略。
- 归档检索与恢复会话。
- 多用户下的用户级长期事实隔离。
