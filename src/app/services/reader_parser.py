from __future__ import annotations

from dataclasses import dataclass
from html.parser import HTMLParser
from io import BytesIO
from pathlib import PurePosixPath
import re
from typing import Literal
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile


BookFormat = Literal["pdf", "epub"]

EPUB_NAMESPACE = {
    "container": "urn:oasis:names:tc:opendocument:xmlns:container",
    "opf": "http://www.idpf.org/2007/opf",
    "dc": "http://purl.org/dc/elements/1.1/",
}


@dataclass(frozen=True)
class ParsedPdfBook:
    title: str | None
    author: str | None
    pages: tuple[str, ...]


@dataclass(frozen=True)
class ParsedEpubBook:
    title: str | None
    author: str | None
    sections: tuple[str, ...]


class _XHTMLTextExtractor(HTMLParser):
    """Convert EPUB XHTML into paragraph-like text blocks without external HTML dependencies."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:  # noqa: ANN001 - HTMLParser signature
        if tag in {"br", "hr"}:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"p", "div", "section", "article", "h1", "h2", "h3", "h4", "li", "blockquote"}:
            self._parts.append("\n\n")

    def handle_data(self, data: str) -> None:
        text = data.strip()
        if text:
            self._parts.append(text)
            self._parts.append(" ")

    def get_blocks(self) -> list[str]:
        joined = "".join(self._parts)
        return [block.strip() for block in joined.split("\n\n") if block.strip()]


def detect_book_format(*, filename: str | None, content_type: str | None, content: bytes) -> BookFormat:
    normalized_name = (filename or "").lower().strip()
    normalized_type = (content_type or "").lower().strip()

    if content.startswith(b"%PDF") or normalized_name.endswith(".pdf") or normalized_type == "application/pdf":
        return "pdf"

    if normalized_name.endswith(".epub") or normalized_type == "application/epub+zip":
        if _looks_like_epub(content):
            return "epub"

    raise ValueError("unsupported book format")


def parse_pdf_book(content: bytes) -> ParsedPdfBook:
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(content))
    metadata = reader.metadata or {}
    title = (getattr(metadata, "title", None) or metadata.get("/Title") if hasattr(metadata, "get") else None) or None
    author = (getattr(metadata, "author", None) or metadata.get("/Author") if hasattr(metadata, "get") else None) or None
    pages = tuple((page.extract_text() or "").strip() or "这一页没有可提取的文本内容。" for page in reader.pages)
    if not pages:
        pages = ("PDF 中没有可提取的文本内容。",)
    return ParsedPdfBook(
        title=title.strip() if isinstance(title, str) and title.strip() else None,
        author=author.strip() if isinstance(author, str) and author.strip() else None,
        pages=pages,
    )


def parse_epub_book(content: bytes) -> ParsedEpubBook:
    try:
        with ZipFile(BytesIO(content)) as archive:
            opf_path = _resolve_epub_opf_path(archive)
            opf_root = ElementTree.fromstring(archive.read(opf_path))
            title = _first_text(opf_root.findall(".//dc:title", EPUB_NAMESPACE))
            author = _first_text(opf_root.findall(".//dc:creator", EPUB_NAMESPACE))
            spine_blocks = _extract_epub_spine_blocks(archive, opf_root, opf_path)
    except (BadZipFile, KeyError, ElementTree.ParseError) as exc:
        raise ValueError("unsupported book format") from exc

    sections = tuple(block for block in spine_blocks if block)
    if not sections:
        sections = ("这本 EPUB 暂时没有提取出可展示的正文。",)
    return ParsedEpubBook(title=title, author=author, sections=sections)


def paginate_epub_book(book: ParsedEpubBook, *, font_scale: float) -> list[str]:
    clamped_scale = normalize_font_scale(font_scale)
    target_chars = max(int(1800 / clamped_scale), 280)
    fragments: list[str] = []
    for block in book.sections:
        block_text = _normalize_text(block)
        if not block_text:
            continue
        fragments.extend(_split_text_for_pagination(block_text, target_chars))

    pages: list[str] = []
    current_blocks: list[str] = []
    current_length = 0

    # EPUB 重新分页保留自然语义边界，但会在超长段落内继续切分，确保字号变化时页数真实变化。
    for fragment in fragments:
        fragment_length = len(fragment)
        if current_blocks and current_length + fragment_length > target_chars:
            pages.append("\n\n".join(current_blocks))
            current_blocks = [fragment]
            current_length = fragment_length
            continue
        current_blocks.append(fragment)
        current_length += fragment_length

    if current_blocks:
        pages.append("\n\n".join(current_blocks))
    return pages or ["这本 EPUB 暂时没有提取出可展示的正文。"]


def normalize_font_scale(font_scale: float | None) -> float:
    if font_scale is None:
        return 1.0
    if font_scale <= 0:
        raise ValueError("font_scale must be positive")
    return min(max(round(float(font_scale), 2), 0.8), 1.8)


def _looks_like_epub(content: bytes) -> bool:
    try:
        with ZipFile(BytesIO(content)) as archive:
            mimetype = archive.read("mimetype").decode("utf-8", errors="ignore").strip()
            return mimetype == "application/epub+zip"
    except (BadZipFile, KeyError):
        return False


def _resolve_epub_opf_path(archive: ZipFile) -> str:
    container_root = ElementTree.fromstring(archive.read("META-INF/container.xml"))
    rootfile = container_root.find(".//container:rootfile", EPUB_NAMESPACE)
    if rootfile is None:
        raise KeyError("missing rootfile")
    full_path = rootfile.attrib.get("full-path", "").strip()
    if not full_path:
        raise KeyError("missing full-path")
    return full_path


def _extract_epub_spine_blocks(archive: ZipFile, opf_root: ElementTree.Element, opf_path: str) -> list[str]:
    opf_dir = PurePosixPath(opf_path).parent
    manifest_items = {
        item.attrib.get("id", ""): item.attrib.get("href", "").strip()
        for item in opf_root.findall(".//opf:manifest/opf:item", EPUB_NAMESPACE)
        if item.attrib.get("id") and item.attrib.get("href")
    }
    spine_blocks: list[str] = []
    for itemref in opf_root.findall(".//opf:spine/opf:itemref", EPUB_NAMESPACE):
        item_id = itemref.attrib.get("idref", "").strip()
        href = manifest_items.get(item_id)
        if not href:
            continue
        content_path = str((opf_dir / href).as_posix())
        try:
            raw_html = archive.read(content_path).decode("utf-8", errors="ignore")
        except KeyError:
            continue
        extractor = _XHTMLTextExtractor()
        extractor.feed(raw_html)
        spine_blocks.extend(extractor.get_blocks())
    return spine_blocks


def _first_text(elements: list[ElementTree.Element]) -> str | None:
    for element in elements:
        if element.text and element.text.strip():
            return element.text.strip()
    return None


def _normalize_text(value: str) -> str:
    text = re.sub(r"[ \t\r\f\v]+", " ", value or "")
    text = re.sub(r"\n\s*\n+", "\n\n", text.replace("\xa0", " "))
    return text.strip()


def _split_text_for_pagination(text: str, target_chars: int) -> list[str]:
    normalized = _normalize_text(text)
    if not normalized:
        return []
    if len(normalized) <= target_chars:
        return [normalized]

    sentences = [part.strip() for part in re.split(r"(?<=[。！？.!?])\s+", normalized) if part.strip()]
    if len(sentences) <= 1:
        return [normalized[index : index + target_chars].strip() for index in range(0, len(normalized), target_chars)]

    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        candidate = f"{current} {sentence}".strip()
        if current and len(candidate) > target_chars:
            chunks.append(current)
            current = sentence
            continue
        if len(sentence) > target_chars:
            if current:
                chunks.append(current)
                current = ""
            chunks.extend(sentence[index : index + target_chars].strip() for index in range(0, len(sentence), target_chars))
            continue
        current = candidate
    if current:
        chunks.append(current)
    return chunks
