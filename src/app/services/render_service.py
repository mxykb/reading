from __future__ import annotations

from app.domain.models import AnalysisObject, GrowthCard


class RenderService:
    """将结构化分析结果渲染为前端可展示的 markdown。"""

    def render_markdown(self, analysis: AnalysisObject, card: GrowthCard | None = None) -> str:
        # 优先使用成长卡片标题；无卡片时回退到分析标题。
        title = card.title if card else analysis.card_title
        lines: list[str] = [
            f"## {title}",
            "",
            "### 内容摘要",
            analysis.summary,
            "",
            "### 核心观点",
        ]

        # 关键步骤：按固定 section 顺序输出，保证前端展示结构稳定。
        if analysis.core_points:
            lines.extend([f"- {point}" for point in analysis.core_points])
        else:
            lines.append("- 暂无")

        lines.extend(["", "### 关键概念"])
        if analysis.key_concepts:
            lines.extend([f"- **{item.term}**：{item.explanation}" for item in analysis.key_concepts])
        else:
            lines.append("- 暂无")

        lines.extend(["", "### 成长主题"])
        if analysis.growth_themes:
            lines.extend([f"- {theme}" for theme in analysis.growth_themes])
        else:
            lines.append("- 暂无")

        lines.extend(["", "### 继续思考的问题"])
        if analysis.reflection_questions:
            lines.extend([f"- {question}" for question in analysis.reflection_questions])
        else:
            lines.append("- 暂无")

        lines.extend(["", "### 一个微行动", analysis.micro_action])
        return "\n".join(lines)
