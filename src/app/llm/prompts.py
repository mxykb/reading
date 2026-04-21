from __future__ import annotations

from pathlib import Path

from app.domain.enums import ReadingMode
from app.utils.logging import get_logger

logger = get_logger(__name__)


class PromptManager:
    """负责 Prompt 模板的读取与渲染。"""

    def __init__(self, template_dir: Path | None = None) -> None:
        # 模板目录可注入，默认使用 llm/templates。
        self.template_dir = template_dir or Path(__file__).resolve().parent / "templates"
        logger.info("prompt.manager.init template_dir=%s", self.template_dir)

    def _load_template(self, name: str) -> str:
        """按模板名读取原始文本。"""
        file_path = self.template_dir / f"{name}.txt"
        if not file_path.exists():
            logger.error("prompt.template.missing name=%s path=%s", name, file_path)
            raise FileNotFoundError(f"Prompt template not found: {file_path}")
        text = file_path.read_text(encoding="utf-8")
        logger.info("prompt.template.loaded name=%s path=%s size=%d", name, file_path, len(text))
        return text

    def render(self, name: str, **kwargs: str) -> str:
        """通用渲染：将 None 安全替换为空字符串。"""
        template = self._load_template(name)
        safe_kwargs = {k: (v if v is not None else "") for k, v in kwargs.items()}
        rendered = template.format(**safe_kwargs)
        logger.info("prompt.rendered name=%s size=%d", name, len(rendered))
        return rendered

    def render_for_mode(
        self,
        mode: ReadingMode,
        *,
        user_input: str,
        source_text: str,
        book_title: str | None,
        author: str | None,
        memory_context: str,
    ) -> str:
        """按业务模式渲染对应模板。"""
        template_name = f"{mode.value}_prompt"
        logger.info("prompt.render_for_mode mode=%s template=%s", mode.value, template_name)
        return self.render(
            template_name,
            user_input=user_input,
            source_text=source_text,
            book_title=book_title or "未知书名",
            author=author or "未知作者",
            memory_context=memory_context,
        )
