from __future__ import annotations

import html
import re
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DOCS_DIR = PROJECT_ROOT / "docs"
USER_MANUAL_FILE = DOCS_DIR / "user-manual.md"
_INLINE_CODE_RE = re.compile(r"`([^`]+)`")
_IMAGE_RE = re.compile(r"!\[(?P<alt>[^\]]*)\]\((?P<path>[^)]+)\)")
_ORDERED_ITEM_RE = re.compile(r"^\d+\.\s+(.*)$")
_UNORDERED_ITEM_RE = re.compile(r"^-\s+(.*)$")


def resolve_help_asset_path(asset_path: str) -> Path:
    """Resolve one docs asset path and reject traversal outside the docs directory."""
    candidate = (DOCS_DIR / asset_path).resolve()
    docs_root = DOCS_DIR.resolve()
    if docs_root not in candidate.parents and candidate != docs_root:
        raise ValueError("asset path escapes docs directory")
    return candidate


def render_user_manual_html() -> str:
    """Render the user manual markdown into a lightweight HTML fragment for the help modal."""
    if not USER_MANUAL_FILE.exists():
        raise FileNotFoundError(f"user manual not found: {USER_MANUAL_FILE}")

    lines = USER_MANUAL_FILE.read_text(encoding="utf-8").splitlines()
    parts = ['<article class="help-manual-document">']
    index = 0

    while index < len(lines):
        raw_line = lines[index]
        stripped = raw_line.strip()

        if not stripped:
            index += 1
            continue

        if stripped.startswith("# "):
            parts.append(f"<h1>{_render_inline(stripped[2:])}</h1>")
            index += 1
            continue

        if stripped.startswith("## "):
            parts.append(f"<h2>{_render_inline(stripped[3:])}</h2>")
            index += 1
            continue

        if stripped.startswith("### "):
            parts.append(f"<h3>{_render_inline(stripped[4:])}</h3>")
            index += 1
            continue

        image_match = _IMAGE_RE.fullmatch(stripped)
        if image_match:
            alt_text = image_match.group("alt").strip()
            image_path = _to_help_asset_url(image_match.group("path"))
            parts.append(
                '<figure class="help-manual-figure">'
                f'<img src="{html.escape(image_path)}" alt="{html.escape(alt_text)}" loading="lazy" />'
                f'<figcaption>{html.escape(alt_text)}</figcaption>'
                "</figure>"
            )
            index += 1
            continue

        ordered_match = _ORDERED_ITEM_RE.match(stripped)
        if ordered_match:
            items: list[str] = []
            while index < len(lines):
                item_line = lines[index].strip()
                item_match = _ORDERED_ITEM_RE.match(item_line)
                if not item_match:
                    break
                items.append(f"<li>{_render_inline(item_match.group(1))}</li>")
                index += 1
            parts.append(f"<ol>{''.join(items)}</ol>")
            continue

        unordered_match = _UNORDERED_ITEM_RE.match(stripped)
        if unordered_match:
            items = []
            while index < len(lines):
                item_line = lines[index].strip()
                item_match = _UNORDERED_ITEM_RE.match(item_line)
                if not item_match:
                    break
                items.append(f"<li>{_render_inline(item_match.group(1))}</li>")
                index += 1
            parts.append(f"<ul>{''.join(items)}</ul>")
            continue

        paragraph_lines: list[str] = []
        while index < len(lines):
            current = lines[index]
            current_stripped = current.strip()
            if not current_stripped:
                break
            if current_stripped.startswith(("# ", "## ", "### ")):
                break
            if _IMAGE_RE.fullmatch(current_stripped):
                break
            if _ORDERED_ITEM_RE.match(current_stripped) or _UNORDERED_ITEM_RE.match(current_stripped):
                break
            paragraph_lines.append(current_stripped)
            index += 1

        rendered_paragraph = "<br />".join(_render_inline(line) for line in paragraph_lines if line)
        parts.append(f"<p>{rendered_paragraph}</p>")

    parts.append("</article>")
    return "".join(parts)


def _to_help_asset_url(markdown_path: str) -> str:
    relative = markdown_path.strip()
    if relative.startswith("./"):
        relative = relative[2:]
    return f"/help/assets/{relative}"


def _render_inline(text: str) -> str:
    escaped = html.escape(text, quote=False)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    return _INLINE_CODE_RE.sub(lambda match: f"<code>{html.escape(match.group(1))}</code>", escaped)
