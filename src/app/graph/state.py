from __future__ import annotations

from typing import Annotated, Any, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class ReadingGraphState(TypedDict, total=False):
    """LangGraph 全局状态定义。"""

    # LangGraph 内置消息聚合字段，用于保留多轮对话消息。
    messages: Annotated[list[BaseMessage], add_messages]
    # 会话线程 ID（checkpointer 分片键）。
    thread_id: str
    # 当前用户原始输入。
    user_input: str
    # 当前待分析正文（可与 user_input 不同）。
    source_text: str
    # 当前识别模式。
    mode: str
    book_title: str | None
    author: str | None
    # 结构化分析对象（AnalysisObject 的 dict 形态）。
    analysis_object: dict[str, Any]
    # 会话内记忆摘要列表。
    session_memory_log: list[str]
    # 当前成长卡片（GrowthCard 的 dict 形态）。
    current_growth_card: dict[str, Any]
    # 最终返回给前端的 markdown 文本。
    final_response: str
    # 统一错误字段，供路由到 error_handler。
    error: str | None
