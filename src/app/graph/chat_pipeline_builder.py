from __future__ import annotations

from app.graph.chat_pipeline_nodes import ChatPipelineNodes
from app.graph.chat_pipeline_state import ChatPipelineState


class ChatPipeline:
    """轻量同步聊天流水线，负责工作记忆装配与回复生成。"""

    def __init__(self, nodes: ChatPipelineNodes) -> None:
        self.nodes = nodes

    def invoke(self, state: ChatPipelineState) -> ChatPipelineState:
        current = dict(state)
        current = self.nodes.load_active_segment(current)
        current = self.nodes.detect_manual_archive_intent(current)
        current = self.nodes.load_working_memory(current)
        current = self.nodes.generate_chat_response(current)
        current = self.nodes.persist_turn(current)
        return current

    def prepare(self, state: ChatPipelineState) -> ChatPipelineState:
        current = dict(state)
        current = self.nodes.load_active_segment(current)
        current = self.nodes.detect_manual_archive_intent(current)
        current = self.nodes.load_working_memory(current)
        return current


def build_chat_pipeline(nodes: ChatPipelineNodes) -> ChatPipeline:
    return ChatPipeline(nodes)
