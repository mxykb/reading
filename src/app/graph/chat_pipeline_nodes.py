from __future__ import annotations

from app.graph.chat_pipeline_state import ChatPipelineState
from app.llm.client import ReadingCoachLLM
from app.memory.repository import StructuredMemoryRepository
from app.persistence.chat_repository import ChatRepository


class ChatPipelineNodes:
    """同步聊天链路中与工作记忆装配相关的节点。"""

    def __init__(
        self,
        *,
        llm: ReadingCoachLLM,
        structured_memory_repo: StructuredMemoryRepository,
        chat_repository: ChatRepository,
    ) -> None:
        self.llm = llm
        self.structured_memory_repo = structured_memory_repo
        self.chat_repository = chat_repository

    def load_active_segment(self, state: ChatPipelineState) -> ChatPipelineState:
        segment = self.structured_memory_repo.get_or_create_open_segment(
            user_id=state["user_id"],
            thread_id=state["thread_id"],
        )
        state["segment_id"] = segment.id
        return state

    def detect_manual_archive_intent(self, state: ChatPipelineState) -> ChatPipelineState:
        normalized = (state.get("user_input") or "").strip()
        archive_phrases = (
            "归档一下",
            "帮我归档",
            "把这个想法归档",
            "把这个归档",
            "沉淀一下",
            "帮我沉淀",
            "生成阶段性总结",
            "做个阶段性总结",
            "做一个阶段性总结",
            "总结一下这个想法",
            "把这个想法记下来",
        )
        state["manual_archive_requested"] = any(phrase in normalized for phrase in archive_phrases)
        return state

    def load_working_memory(self, state: ChatPipelineState) -> ChatPipelineState:
        segment = self.structured_memory_repo.get_or_create_open_segment(
            user_id=state["user_id"],
            thread_id=state["thread_id"],
        )
        facts = self.structured_memory_repo.list_active_long_term_facts(user_id=state["user_id"])
        phase_memories = self.structured_memory_repo.list_phase_memories(segment_id=segment.id)
        turns = self.chat_repository.list_session_turns(session_id=state["thread_id"])

        last_phase_end = max((item.end_turn_index for item in phase_memories), default=segment.start_turn_index - 1)
        unsummarized_turns = [
            turn
            for turn in turns
            if segment.start_turn_index <= turn.turn_index and turn.turn_index > last_phase_end
        ]

        sections: list[dict[str, str]] = []
        if facts:
            sections.append(
                {
                    "label": "长期事实背景",
                    "content": "\n".join(
                        f"- [{item.fact_type}] {item.content}（置信度 {item.confidence:.2f}）"
                        for item in facts[:8]
                    ),
                }
            )
        else:
            sections.append({"label": "长期事实背景", "content": "暂无长期事实记忆。"})

        if phase_memories:
            sections.append(
                {
                    "label": "当前阶段已沉淀记忆",
                    "content": "\n".join(
                        f"- 第{item.batch_no}批（{item.start_turn_index}-{item.end_turn_index}轮）：{item.summary}"
                        for item in phase_memories
                    ),
                }
            )
        else:
            sections.append({"label": "当前阶段已沉淀记忆", "content": "当前阶段还没有形成阶段性记忆。"})

        if unsummarized_turns:
            sections.append(
                {
                    "label": "当前阶段未沉淀对话",
                    "content": "\n".join(
                        f"user: {turn.user_message.content}\nassistant: {turn.assistant_message.content if turn.assistant_message else ''}".rstrip()
                        for turn in unsummarized_turns[-6:]
                    ),
                }
            )
        else:
            sections.append({"label": "当前阶段未沉淀对话", "content": "暂无未沉淀对话。"})

        state["working_memory_sections"] = sections
        state["working_memory_log"] = [f"{item['label']}：\n{item['content']}" for item in sections]
        state["conversation_log"] = [
            f"{message.role}: {message.content}"
            for message in self.chat_repository.list_recent_messages(session_id=state["thread_id"], limit=12)
        ]
        return state

    def generate_chat_response(self, state: ChatPipelineState) -> ChatPipelineState:
        response = self.llm.chat(
            user_input=state["user_input"],
            book_title=state.get("book_title"),
            author=state.get("author"),
            memory_log=state.get("working_memory_log", []),
            conversation_log=state.get("conversation_log", []),
        )
        state["assistant_response"] = response
        return state

    def persist_turn(self, state: ChatPipelineState) -> ChatPipelineState:
        return state
