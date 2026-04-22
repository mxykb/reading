from __future__ import annotations

from app.domain.models import AnalysisObject, GrowthCard
from app.utils.logging import get_logger

logger = get_logger(__name__)


class RenderService:
    """Render structured analysis into frontend-friendly markdown."""

    def render_markdown(self, analysis: AnalysisObject, card: GrowthCard | None = None) -> str:
        logger.info(
            "render.markdown.start mode=%s has_card=%s",
            analysis.mode.value,
            card is not None,
        )

        title = card.title if card else analysis.card_title
        lines: list[str] = [
            f"## {title}",
            "",
            "### 内容摘要",
            analysis.summary,
            "",
            "### 结论依据",
            analysis.reason,
            "",
            "### 核心观点",
        ]

        if analysis.core_points:
            lines.extend([f"- {point}" for point in analysis.core_points])
        else:
            lines.append("- 暂无")

        lines.extend(["", "### 关键概念"])
        if analysis.key_concepts:
            lines.extend(
                [f"- **{item.term}**：{item.explanation}" for item in analysis.key_concepts]
            )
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
        result = "\n".join(lines)

        logger.info("render.markdown.done mode=%s response_len=%d", analysis.mode.value, len(result))
        return result

