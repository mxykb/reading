from __future__ import annotations

from pathlib import Path

from app.domain.enums import ReadingMode


class PromptManager:
    """负责 Prompt 模板的读取与渲染。"""

    def __init__(self, template_dir: Path | None = None) -> None:
        # 模板目录可注入，默认使用 llm/templates。
        self.template_dir = template_dir or Path(__file__).resolve().parent / "templates"

    def _load_template(self, name: str) -> str:
        """按模板名读取原始文本。"""
        file_path = self.template_dir / f"{name}.txt"
        if not file_path.exists():
            raise FileNotFoundError(f"Prompt template not found: {file_path}")
        return file_path.read_text(encoding="utf-8")

    def render(self, name: str, **kwargs: str) -> str:
        """通用渲染：将 None 安全替换为空字符串。"""
        template = self._load_template(name)
        safe_kwargs = {k: (v if v is not None else "") for k, v in kwargs.items()}
        return template.format(**safe_kwargs)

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
        return self.render(
            template_name,
            user_input=user_input,
            source_text=source_text,
            book_title=book_title or "未知书名",
            author=author or "未知作者",
            memory_context=memory_context,
        )
