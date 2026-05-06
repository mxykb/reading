from __future__ import annotations

from app.graph.memory_pipeline_nodes import MemoryPipelineNodes
from app.graph.memory_pipeline_state import MemoryPipelineState


class MemoryPipeline:
    """轻量异步记忆流水线。"""

    def __init__(self, nodes: MemoryPipelineNodes) -> None:
        self.nodes = nodes

    def invoke(self, state: MemoryPipelineState) -> MemoryPipelineState:
        current = dict(state)
        current = self.nodes.evaluate_turn_memory(current)
        current = self.nodes.persist_turn_evaluation(current)
        current = self.nodes.upsert_long_term_facts(current)
        current = self.nodes.check_phase_window_ready(current)
        current = self.nodes.generate_phase_memory(current)
        current = self.nodes.persist_phase_memory(current)
        return current


def build_memory_pipeline(nodes: MemoryPipelineNodes) -> MemoryPipeline:
    return MemoryPipeline(nodes)
