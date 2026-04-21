from __future__ import annotations

from langgraph.graph import END, StateGraph

from app.graph.nodes import GraphNodes
from app.graph.routing import route_by_mode, route_on_error
from app.graph.state import ReadingGraphState
from app.utils.logging import get_logger

logger = get_logger(__name__)


def build_reading_graph(nodes: GraphNodes, *, checkpointer: object):
    """构建并编译读书助手主图。"""
    logger.info(
        "graph.builder.start nodes=%s checkpointer=%s",
        type(nodes).__name__,
        type(checkpointer).__name__,
    )
    graph = StateGraph(ReadingGraphState)

    # 注册节点：输入、路由、模式分析、沉淀、渲染、错误出口。
    graph.add_node("normalize_input", nodes.normalize_input)
    graph.add_node("classify_mode", nodes.classify_mode)
    graph.add_node("excerpt_reflection_node", nodes.excerpt_reflection_node)
    graph.add_node("chapter_deep_read_node", nodes.chapter_deep_read_node)
    graph.add_node("book_review_node", nodes.book_review_node)
    graph.add_node("history_qa_node", nodes.history_qa_node)
    graph.add_node("build_growth_card_node", nodes.build_growth_card_node)
    graph.add_node("update_memory_node", nodes.update_memory_node)
    graph.add_node("render_response_node", nodes.render_response_node)
    graph.add_node("error_handler_node", nodes.error_handler_node)

    graph.set_entry_point("normalize_input")
    graph.add_edge("normalize_input", "classify_mode")

    # 模式分发：根据 classify_mode 的结果路由到对应分析节点。
    graph.add_conditional_edges(
        "classify_mode",
        route_by_mode,
        {
            "excerpt_reflection": "excerpt_reflection_node",
            "chapter_deep_read": "chapter_deep_read_node",
            "book_review": "book_review_node",
            "history_qa": "history_qa_node",
            "error": "error_handler_node",
        },
    )

    # 所有分析节点统一流向：成功 -> build_growth_card，失败 -> error。
    for node_name in (
        "excerpt_reflection_node",
        "chapter_deep_read_node",
        "book_review_node",
        "history_qa_node",
    ):
        graph.add_conditional_edges(
            node_name,
            route_on_error,
            {"ok": "build_growth_card_node", "error": "error_handler_node"},
        )

    # 后处理链路：建卡 -> 记忆写入 -> 渲染。
    graph.add_conditional_edges(
        "build_growth_card_node",
        route_on_error,
        {"ok": "update_memory_node", "error": "error_handler_node"},
    )
    graph.add_conditional_edges(
        "update_memory_node",
        route_on_error,
        {"ok": "render_response_node", "error": "error_handler_node"},
    )
    graph.add_conditional_edges(
        "render_response_node",
        route_on_error,
        {"ok": END, "error": "error_handler_node"},
    )

    graph.add_edge("error_handler_node", END)

    # 使用 checkpointer 编译，支持 thread_id 维度状态延续。
    compiled = graph.compile(checkpointer=checkpointer)
    logger.info("graph.builder.done")
    return compiled
