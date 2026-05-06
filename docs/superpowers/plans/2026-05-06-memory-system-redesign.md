# Memory System Redesign Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rebuild chat memory around segments, phase memories, working-memory assembly, and long-term facts while keeping the existing HTTP and WebSocket chat APIs stable.

**Architecture:** Introduce a new structured memory repository alongside the existing chat repository. Route normal chat through a new synchronous LangGraph flow that loads working memory before answering, then dispatch a best-effort asynchronous memory pipeline that evaluates turns, updates long-term facts, creates phase memories every 20 turns, and closes segments on manual archive.

**Tech Stack:** FastAPI, LangGraph, Pydantic, existing chat repository abstraction, new structured memory repository, MySQL plus in-memory implementations, vanilla HTML/JS, pytest.

---

### Task 1: Structured Memory Domain Models And In-Memory Repository

**Files:**
- Modify: `src/app/domain/models.py`
- Modify: `src/app/memory/repository.py`
- Modify: `src/app/memory/inmemory.py`
- Test: `tests/test_memory_repository.py`

- [ ] **Step 1: Write the failing tests for segment, phase memory, and long-term fact storage**

```python
from app.domain.models import LongTermFact, MemorySegment, PhaseMemory
from app.memory.inmemory import InMemoryStructuredMemoryRepository


def test_inmemory_memory_repository_creates_and_closes_segment():
    repo = InMemoryStructuredMemoryRepository()

    segment = repo.get_or_create_open_segment(user_id="u1", thread_id="t1")
    closed = repo.close_segment(
        segment_id=segment.id,
        end_message_id="m20",
        end_turn_index=20,
        closed_by="manual_archive",
    )

    assert segment.status == "open"
    assert closed.status == "closed"
    assert closed.closed_by == "manual_archive"


def test_inmemory_memory_repository_stores_phase_memory_and_active_facts():
    repo = InMemoryStructuredMemoryRepository()
    segment = repo.get_or_create_open_segment(user_id="u1", thread_id="t1")

    repo.save_phase_memory(
        PhaseMemory(
            id="pm1",
            segment_id=segment.id,
            thread_id="t1",
            user_id="u1",
            batch_no=1,
            start_turn_index=1,
            end_turn_index=20,
            summary="阶段总结",
            themes=["主题A"],
            open_questions=["问题A"],
            next_actions=["行动A"],
            source_turn_count=20,
            created_at=segment.created_at,
        )
    )
    repo.upsert_long_term_fact(
        LongTermFact(
            id="lf1",
            user_id="u1",
            fact_type="preference",
            content="用户偏好把讨论落到行动",
            confidence=0.88,
            evidence="多次要求给出下一步",
            source_thread_id="t1",
            source_segment_id=segment.id,
            source_turn_index=6,
            status="active",
            valid_from=segment.created_at,
            valid_to=None,
            updated_at=segment.created_at,
        )
    )

    assert len(repo.list_phase_memories(segment_id=segment.id)) == 1
    assert len(repo.list_active_long_term_facts(user_id="u1")) == 1
```

- [ ] **Step 2: Run the repository tests to verify they fail**

Run: `uv run --no-sync pytest -q tests/test_memory_repository.py`
Expected: FAIL with `ImportError` or missing `InMemoryStructuredMemoryRepository`, `MemorySegment`, `PhaseMemory`, `LongTermFact`.

- [ ] **Step 3: Add the new domain models and repository protocol**

```python
class MemorySegment(BaseModel):
    id: str
    user_id: str
    thread_id: str
    segment_index: int
    start_message_id: str | None = None
    end_message_id: str | None = None
    start_turn_index: int = 1
    end_turn_index: int | None = None
    status: Literal["open", "closed"]
    closed_by: Literal["manual_archive", "auto_rollover", "system"] | None = None
    created_at: datetime
    closed_at: datetime | None = None


class StructuredMemoryRepository(ABC):
    @abstractmethod
    def get_or_create_open_segment(self, *, user_id: str, thread_id: str) -> MemorySegment: ...

    @abstractmethod
    def close_segment(
        self,
        *,
        segment_id: str,
        end_message_id: str | None,
        end_turn_index: int,
        closed_by: str,
    ) -> MemorySegment: ...

    @abstractmethod
    def save_phase_memory(self, memory: PhaseMemory) -> None: ...

    @abstractmethod
    def list_phase_memories(self, *, segment_id: str) -> list[PhaseMemory]: ...

    @abstractmethod
    def upsert_long_term_fact(self, fact: LongTermFact) -> LongTermFact: ...

    @abstractmethod
    def list_active_long_term_facts(self, *, user_id: str) -> list[LongTermFact]: ...
```

- [ ] **Step 4: Implement the in-memory repository behavior**

```python
class InMemoryStructuredMemoryRepository(StructuredMemoryRepository):
    def __init__(self) -> None:
        self._segments_by_thread: dict[str, list[MemorySegment]] = defaultdict(list)
        self._phase_memories_by_segment: dict[str, list[PhaseMemory]] = defaultdict(list)
        self._facts_by_user: dict[str, list[LongTermFact]] = defaultdict(list)
        self._lock = RLock()

    def get_or_create_open_segment(self, *, user_id: str, thread_id: str) -> MemorySegment:
        with self._lock:
            for segment in reversed(self._segments_by_thread[thread_id]):
                if segment.status == "open":
                    return segment
            segment = MemorySegment(
                id=uuid4().hex,
                user_id=user_id,
                thread_id=thread_id,
                segment_index=len(self._segments_by_thread[thread_id]) + 1,
                status="open",
                created_at=utc_now(),
            )
            self._segments_by_thread[thread_id].append(segment)
            return segment

    def upsert_long_term_fact(self, fact: LongTermFact) -> LongTermFact:
        with self._lock:
            active_rows = [
                row for row in self._facts_by_user[fact.user_id]
                if row.status == "active" and row.fact_type == fact.fact_type and row.content != fact.content
            ]
            for row in active_rows:
                row.status = "superseded"
            self._facts_by_user[fact.user_id].append(fact)
        return fact
```

- [ ] **Step 5: Run the in-memory repository tests and commit**

Run: `uv run --no-sync pytest -q tests/test_memory_repository.py`
Expected: PASS

```bash
git add tests/test_memory_repository.py src/app/domain/models.py src/app/memory/repository.py src/app/memory/inmemory.py
git commit -m "实现结构化记忆领域模型与内存仓储"
```

### Task 2: MySQL Structured Memory Repository And App Wiring

**Files:**
- Create: `src/app/persistence/memory_repository.py`
- Modify: `src/app/persistence/__init__.py`
- Modify: `src/app/main.py`
- Modify: `src/app/config.yaml`
- Test: `tests/test_memory_repository.py`

- [ ] **Step 1: Write the failing tests for MySQL repository factory wiring**

```python
from app.persistence.memory_repository import build_structured_memory_repository


def test_build_structured_memory_repository_defaults_to_inmemory():
    repo = build_structured_memory_repository({"database": {"backend": "memory"}})
    assert repo.__class__.__name__ == "InMemoryStructuredMemoryRepository"


def test_build_structured_memory_repository_uses_mysql_backend():
    repo = build_structured_memory_repository({"database": {"backend": "mysql"}, "mysql": {}})
    assert repo.__class__.__name__ == "MySQLStructuredMemoryRepository"
```

- [ ] **Step 2: Run the repository factory tests to verify they fail**

Run: `uv run --no-sync pytest -q tests/test_memory_repository.py -k structured_memory_repository`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.persistence.memory_repository'`.

- [ ] **Step 3: Add the dedicated MySQL structured memory repository file**

```python
class MySQLStructuredMemoryRepository(StructuredMemoryRepository):
    def __init__(self, config: dict[str, Any]) -> None:
        self.host = str(config.get("host") or "127.0.0.1")
        self.port = int(config.get("port") or 3306)
        self.username = str(config.get("username") or "root")
        self.password = str(config.get("password") or "")
        self.database = str(config.get("database") or "reading_growth")

    def _initialize(self) -> None:
        self._create_segments_table()
        self._create_turn_evaluations_table()
        self._create_phase_memories_table()
        self._create_long_term_facts_table()


def build_structured_memory_repository(config: dict[str, Any]) -> StructuredMemoryRepository:
    database = config.get("database", {})
    if str(database.get("backend") or "memory").lower() == "mysql":
        return MySQLStructuredMemoryRepository(database)
    return InMemoryStructuredMemoryRepository()
```

- [ ] **Step 4: Wire the repository into app startup**

```python
from app.persistence.memory_repository import build_structured_memory_repository


structured_memory_repo = build_structured_memory_repository(config)
service = ReadingService(
    ...,
    structured_memory_repo=structured_memory_repo,
)
app.state.structured_memory_repository = structured_memory_repo
```

- [ ] **Step 5: Run the repository factory tests and commit**

Run: `uv run --no-sync pytest -q tests/test_memory_repository.py -k structured_memory_repository`
Expected: PASS

```bash
git add tests/test_memory_repository.py src/app/persistence/memory_repository.py src/app/persistence/__init__.py src/app/main.py src/app/config.yaml
git commit -m "接入结构化记忆 MySQL 仓储"
```

### Task 3: Prompt Templates And LLM Structured Memory Evaluators

**Files:**
- Modify: `src/app/llm/client.py`
- Modify: `src/app/llm/prompts.py`
- Create: `src/app/llm/templates/turn_memory_evaluator_prompt.txt`
- Create: `src/app/llm/templates/phase_memory_summarizer_prompt.txt`
- Create: `src/app/llm/templates/manual_archive_prompt.txt`
- Test: `tests/test_llm_memory_eval.py`

- [ ] **Step 1: Write the failing tests for structured memory evaluator outputs**

```python
from app.llm.client import MockReadingCoachLLM


def test_mock_llm_returns_turn_memory_evaluation_payload():
    llm = MockReadingCoachLLM()

    payload = llm.evaluate_turn_memory(
        user_input="我希望以后给我更具体的行动建议",
        assistant_response="我会把建议收敛成一两个可执行动作",
        segment_context=["user: 最近我总想把阅读和行动连起来"],
        long_term_facts=[],
    )

    assert 0 <= payload.conversation_quality_score <= 100
    assert isinstance(payload.long_term_facts, list)


def test_mock_llm_returns_phase_memory_summary():
    llm = MockReadingCoachLLM()
    payload = llm.summarize_phase_memory(turns=["user: A", "assistant: B"] * 10)
    assert payload.source_turn_count == 20
```

- [ ] **Step 2: Run the LLM evaluator tests to verify they fail**

Run: `uv run --no-sync pytest -q tests/test_llm_memory_eval.py`
Expected: FAIL with missing `evaluate_turn_memory` and `summarize_phase_memory`.

- [ ] **Step 3: Add Pydantic result models and prompt rendering methods**

```python
class TurnMemoryEvaluationResult(BaseModel):
    conversation_quality_score: int
    quality_reason: str
    is_phase_memory_worthy: bool
    phase_memory_reason: str
    long_term_fact_signal: bool
    long_term_facts: list[LongTermFactCandidate] = Field(default_factory=list)


class PhaseMemorySummaryResult(BaseModel):
    summary: str
    themes: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    next_actions: list[str] = Field(default_factory=list)
    source_turn_count: int
```

- [ ] **Step 4: Implement real and mock LLM helper methods**

```python
class ReadingCoachLLM(Protocol):
    def evaluate_turn_memory(...) -> TurnMemoryEvaluationResult: ...
    def summarize_phase_memory(...) -> PhaseMemorySummaryResult: ...
    def summarize_manual_archive(...) -> str: ...


class RegistryReadingCoachLLM:
    def evaluate_turn_memory(...):
        prompt = self.prompt_manager.render("turn_memory_evaluator_prompt", ...)
        raw = self.model.invoke(self._ensure_json_keyword(prompt))
        return TurnMemoryEvaluationResult.model_validate_json(str(getattr(raw, "content", raw)))


class MockReadingCoachLLM:
    def evaluate_turn_memory(...):
        return TurnMemoryEvaluationResult(
            conversation_quality_score=78,
            quality_reason="Mock evaluator output",
            is_phase_memory_worthy=True,
            phase_memory_reason="Mock says this turn is reusable",
            long_term_fact_signal=True,
            long_term_facts=[...],
        )
```

- [ ] **Step 5: Run the LLM evaluator tests and commit**

Run: `uv run --no-sync pytest -q tests/test_llm_memory_eval.py`
Expected: PASS

```bash
git add tests/test_llm_memory_eval.py src/app/llm/client.py src/app/llm/prompts.py src/app/llm/templates/turn_memory_evaluator_prompt.txt src/app/llm/templates/phase_memory_summarizer_prompt.txt src/app/llm/templates/manual_archive_prompt.txt
git commit -m "补充记忆评估与阶段总结提示词"
```

### Task 4: Working Memory Loader And Synchronous Chat Graph

**Files:**
- Create: `src/app/graph/chat_pipeline_state.py`
- Create: `src/app/graph/chat_pipeline_nodes.py`
- Create: `src/app/graph/chat_pipeline_builder.py`
- Modify: `src/app/services/reading_service.py`
- Test: `tests/test_chat_pipeline.py`

- [ ] **Step 1: Write the failing tests for working-memory assembly order**

```python
from app.graph.chat_pipeline_nodes import ChatPipelineNodes


def test_working_memory_assembly_orders_facts_then_phase_memories_then_recent_turns():
    nodes = ChatPipelineNodes(...)
    state = nodes.load_working_memory(
        {
            "user_id": "u1",
            "thread_id": "t1",
            "segment_id": "seg1",
        }
    )

    assert state["working_memory_sections"][0]["label"] == "长期事实背景"
    assert state["working_memory_sections"][1]["label"] == "当前阶段已沉淀记忆"
    assert state["working_memory_sections"][2]["label"] == "当前阶段未沉淀对话"
```

- [ ] **Step 2: Run the chat-pipeline tests to verify they fail**

Run: `uv run --no-sync pytest -q tests/test_chat_pipeline.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.graph.chat_pipeline_nodes'`.

- [ ] **Step 3: Add the synchronous chat graph state and nodes**

```python
class ChatPipelineState(TypedDict, total=False):
    user_id: str
    thread_id: str
    segment_id: str
    user_input: str
    assistant_response: str
    working_memory_sections: list[dict[str, str]]
    manual_archive_requested: bool
    persisted_user_message_id: str
    persisted_assistant_message_id: str


class ChatPipelineNodes:
    def load_active_segment(self, state: ChatPipelineState) -> ChatPipelineState: ...
    def load_working_memory(self, state: ChatPipelineState) -> ChatPipelineState: ...
    def generate_chat_response(self, state: ChatPipelineState) -> ChatPipelineState: ...
    def persist_turn(self, state: ChatPipelineState) -> ChatPipelineState: ...
    def detect_manual_archive_intent(self, state: ChatPipelineState) -> ChatPipelineState: ...
```

- [ ] **Step 4: Replace direct `llm.chat(...)` calls in `ReadingService.chat` and `stream_chat`**

```python
chat_result = self.chat_graph.invoke(
    {
        "user_id": user.id,
        "thread_id": thread_id,
        "user_input": message,
        "book_title": book_title,
        "author": author,
    }
)
response = chat_result["assistant_response"]
```

- [ ] **Step 5: Run the chat-pipeline tests and commit**

Run: `uv run --no-sync pytest -q tests/test_chat_pipeline.py`
Expected: PASS

```bash
git add tests/test_chat_pipeline.py src/app/graph/chat_pipeline_state.py src/app/graph/chat_pipeline_nodes.py src/app/graph/chat_pipeline_builder.py src/app/services/reading_service.py
git commit -m "接入同步聊天图与工作记忆装配"
```

### Task 5: Background Dispatcher And Asynchronous Memory Graph

**Files:**
- Create: `src/app/services/memory_job_runner.py`
- Create: `src/app/graph/memory_pipeline_state.py`
- Create: `src/app/graph/memory_pipeline_nodes.py`
- Create: `src/app/graph/memory_pipeline_builder.py`
- Modify: `src/app/services/reading_service.py`
- Test: `tests/test_memory_pipeline.py`

- [ ] **Step 1: Write the failing tests for asynchronous memory dispatch**

```python
from app.services.memory_job_runner import InlineMemoryJobRunner


def test_memory_pipeline_persists_turn_evaluation_and_phase_memory():
    runner = InlineMemoryJobRunner()
    service = build_service_with_inline_memory_runner(runner)

    service.chat(thread_id="t1", message="第1轮消息", request_id="req-1")
    # ... seed 20 complete turns ...
    evaluation_rows = service.structured_memory_repo.list_turn_evaluations(thread_id="t1")
    phase_rows = service.structured_memory_repo.list_phase_memories_for_thread(thread_id="t1")

    assert len(evaluation_rows) == 20
    assert len(phase_rows) == 1
```

- [ ] **Step 2: Run the memory-pipeline tests to verify they fail**

Run: `uv run --no-sync pytest -q tests/test_memory_pipeline.py`
Expected: FAIL with missing `InlineMemoryJobRunner`, missing async pipeline wiring, or zero evaluation rows.

- [ ] **Step 3: Add a best-effort local background runner**

```python
class MemoryJobRunner(Protocol):
    def submit(self, fn: Callable[[], None]) -> None: ...


class ThreadPoolMemoryJobRunner:
    def __init__(self, max_workers: int = 2) -> None:
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="memory-pipeline")

    def submit(self, fn: Callable[[], None]) -> None:
        self._executor.submit(fn)


class InlineMemoryJobRunner:
    def submit(self, fn: Callable[[], None]) -> None:
        fn()
```

- [ ] **Step 4: Implement the asynchronous memory graph and dispatch hook**

```python
class MemoryPipelineNodes:
    def evaluate_turn_memory(self, state: MemoryPipelineState) -> MemoryPipelineState: ...
    def persist_turn_evaluation(self, state: MemoryPipelineState) -> MemoryPipelineState: ...
    def upsert_long_term_facts(self, state: MemoryPipelineState) -> MemoryPipelineState: ...
    def check_phase_window_ready(self, state: MemoryPipelineState) -> MemoryPipelineState: ...
    def generate_phase_memory(self, state: MemoryPipelineState) -> MemoryPipelineState: ...
    def persist_phase_memory(self, state: MemoryPipelineState) -> MemoryPipelineState: ...


self.memory_job_runner.submit(
    lambda: self.memory_graph.invoke(
        {
            "user_id": user.id,
            "thread_id": thread_id,
            "segment_id": segment_id,
            "turn_index": turn_index,
            "user_message_id": user_message_id,
            "assistant_message_id": assistant_message_id,
            "user_input": message,
            "assistant_response": response,
        }
    )
)
```

- [ ] **Step 5: Run the memory-pipeline tests and commit**

Run: `uv run --no-sync pytest -q tests/test_memory_pipeline.py`
Expected: PASS

```bash
git add tests/test_memory_pipeline.py src/app/services/memory_job_runner.py src/app/graph/memory_pipeline_state.py src/app/graph/memory_pipeline_nodes.py src/app/graph/memory_pipeline_builder.py src/app/services/reading_service.py
git commit -m "接入异步记忆图与后台任务调度"
```

### Task 6: Manual Archive Integration And Segment Lifecycle

**Files:**
- Modify: `src/app/domain/models.py`
- Modify: `src/app/services/reading_service.py`
- Modify: `src/app/api/routes.py`
- Test: `tests/test_user_sessions.py`
- Test: `tests/test_websocket_chat.py`

- [ ] **Step 1: Write the failing tests for manual archive closing the segment**

```python
def test_archive_current_thread_closes_open_segment_and_starts_next_segment_later():
    service = build_service_with_inline_memory_runner()
    service.chat(thread_id="t1", message="先聊一会", request_id="r1")

    archive = service.archive_current_thread(thread_id="t1", request_id="r2")
    segments = service.structured_memory_repo.list_segments(thread_id="t1")

    assert archive.source_segment_id == segments[0].id
    assert segments[0].status == "closed"
    assert segments[0].closed_by == "manual_archive"
```

- [ ] **Step 2: Run the archive lifecycle tests to verify they fail**

Run: `uv run --no-sync pytest -q tests/test_user_sessions.py::test_archive_current_thread_closes_open_segment_and_starts_next_segment_later tests/test_websocket_chat.py::test_websocket_chat_archive_intent_creates_user_archive`
Expected: FAIL because `UserArchive` lacks `source_segment_id` or the segment remains open.

- [ ] **Step 3: Extend `UserArchive` with segment-boundary fields**

```python
class UserArchive(BaseModel):
    ...
    source_segment_id: str
    segment_end_turn_index: int
    archive_kind: Literal["manual"] = "manual"
```

- [ ] **Step 4: Close the segment during manual archive and preserve tail turns**

```python
segment = self.structured_memory_repo.get_or_create_open_segment(user_id=user.id, thread_id=thread_id)
closed_segment = self.structured_memory_repo.close_segment(
    segment_id=segment.id,
    end_message_id=messages[-1].id,
    end_turn_index=self.chat_repository.get_last_turn_index(session_id=thread_id),
    closed_by="manual_archive",
)
archive = UserArchive(
    ...,
    source_segment_id=closed_segment.id,
    segment_end_turn_index=closed_segment.end_turn_index or 0,
)
```

- [ ] **Step 5: Run the archive lifecycle tests and commit**

Run: `uv run --no-sync pytest -q tests/test_user_sessions.py::test_archive_current_thread_closes_open_segment_and_starts_next_segment_later tests/test_websocket_chat.py::test_websocket_chat_archive_intent_creates_user_archive`
Expected: PASS

```bash
git add tests/test_user_sessions.py tests/test_websocket_chat.py src/app/domain/models.py src/app/services/reading_service.py src/app/api/routes.py
git commit -m "打通手动归档与阶段窗口关闭逻辑"
```

### Task 7: End-To-End Verification, Docs, And Cleanup

**Files:**
- Modify: `README.md`
- Modify: `docs/backend.md`
- Modify: `CONTRIBUTING.md`
- Test: `tests/test_memory_repository.py`
- Test: `tests/test_llm_memory_eval.py`
- Test: `tests/test_chat_pipeline.py`
- Test: `tests/test_memory_pipeline.py`
- Test: `tests/test_user_sessions.py`
- Test: `tests/test_websocket_chat.py`

- [ ] **Step 1: Update documentation for the new memory stack**

```markdown
- 普通聊天通过同步聊天图装配工作记忆后回答用户。
- 每轮 user/assistant 完整 turn 会异步生成结构化记忆评估。
- 阶段性记忆按 20 个完整 turn 自动生成，且不跨手动归档点。
- 长期事实采用 `active / superseded / invalidated` 版本化状态。
```

- [ ] **Step 2: Record the implementation round in `CONTRIBUTING.md`**

```markdown
### 2026-05-06 - 记忆系统三层重构实现

- 分支：`codex/redesign-memory-system-design`
- 请求：按设计文档落地三层记忆系统、同步聊天图和异步记忆图。
- 改动：...
- 验证：...
```

- [ ] **Step 3: Run the targeted regression suite**

Run: `uv run --no-sync pytest -q tests/test_memory_repository.py tests/test_llm_memory_eval.py tests/test_chat_pipeline.py tests/test_memory_pipeline.py tests/test_user_sessions.py tests/test_websocket_chat.py`
Expected: PASS

- [ ] **Step 4: Run the full suite**

Run: `uv run --no-sync pytest -q`
Expected: PASS

- [ ] **Step 5: Stage, inspect, and commit the completed implementation**

```bash
git add README.md docs/backend.md CONTRIBUTING.md src/app tests
git diff --cached --stat
git commit -m "实现三层记忆系统与异步沉淀流程"
```
