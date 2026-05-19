from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from uuid import uuid4

from app.domain.models import LibraryBook
from app.services.book_reader import BookPageWindow, build_pdf_page_window
from app.services.document_storage import DocumentStorage
from app.services.reader_parser import (
    BookFormat,
    ParsedEpubBook,
    ParsedPdfBook,
    detect_book_format,
    normalize_font_scale,
    paginate_epub_book,
    parse_epub_book,
    parse_pdf_book,
)


class LibraryBookNotFoundError(FileNotFoundError):
    """Raised when a book metadata file cannot be found for the current user."""


class LibraryService:
    """Persist library book metadata and expose windowed reading helpers."""

    def __init__(self, *, document_storage: DocumentStorage) -> None:
        self.document_storage = document_storage
        self._pdf_cache: dict[str, ParsedPdfBook] = {}
        self._epub_cache: dict[str, ParsedEpubBook] = {}
        self._epub_page_cache: dict[tuple[str, float], list[str]] = {}
        self._lock = RLock()

    def upload_book(
        self,
        *,
        user_id: str,
        filename: str,
        content: bytes,
        content_type: str | None,
        title: str | None = None,
        author: str | None = None,
    ) -> LibraryBook:
        book_format = detect_book_format(filename=filename, content_type=content_type, content=content)
        parsed = self._parse_book(book_format=book_format, content=content)
        clean_title = self._resolve_title(title=title, parsed_title=self._parsed_title(parsed), filename=filename)
        clean_author = self._clean_text(author) or self._parsed_author(parsed)
        stored = self.document_storage.save(
            filename=filename,
            content=content,
            content_type=content_type,
            object_kind="library-books",
            owner_id=user_id,
        )
        created_at = datetime.now(timezone.utc)
        book = LibraryBook(
            id=uuid4().hex,
            user_id=user_id,
            filename=filename,
            title=clean_title,
            author=clean_author,
            format=book_format,
            object_name=stored.object_name,
            url=self.document_storage.build_access_url(stored.object_name),
            total_pages=self._default_total_pages(parsed=parsed, book_format=book_format),
            supports_font_resize=book_format == "epub",
            created_at=created_at,
            updated_at=created_at,
        )
        self._save_metadata(book)
        with self._lock:
            if book_format == "pdf":
                self._pdf_cache[book.id] = parsed
            else:
                self._epub_cache[book.id] = parsed
                self._epub_page_cache[(book.id, 1.0)] = paginate_epub_book(parsed, font_scale=1.0)
        return book

    def list_books(self, *, user_id: str) -> list[LibraryBook]:
        prefix = self._metadata_prefix(user_id=user_id)
        object_names = self.document_storage.list_objects(prefix)
        books = [self._load_metadata_object(object_name) for object_name in object_names if object_name.endswith(".json")]
        return sorted(books, key=lambda item: item.created_at, reverse=True)

    def get_book(self, *, user_id: str, book_id: str) -> LibraryBook:
        metadata_object_name = self._metadata_object_name(user_id=user_id, book_id=book_id)
        try:
            return self._load_metadata_object(metadata_object_name)
        except FileNotFoundError as exc:
            raise LibraryBookNotFoundError(book_id) from exc

    def delete_book(self, *, user_id: str, book_id: str) -> None:
        book = self.get_book(user_id=user_id, book_id=book_id)
        self.document_storage.delete(book.object_name)
        self.document_storage.delete(self._metadata_object_name(user_id=user_id, book_id=book_id))
        with self._lock:
            self._pdf_cache.pop(book_id, None)
            self._epub_cache.pop(book_id, None)
            for cache_key in list(self._epub_page_cache):
                if cache_key[0] == book_id:
                    self._epub_page_cache.pop(cache_key, None)

    def delete_books(self, *, user_id: str, book_ids: list[str]) -> tuple[list[str], list[str]]:
        deleted_book_ids: list[str] = []
        missing_book_ids: list[str] = []
        for book_id in book_ids:
            try:
                self.delete_book(user_id=user_id, book_id=book_id)
            except LibraryBookNotFoundError:
                missing_book_ids.append(book_id)
                continue
            deleted_book_ids.append(book_id)
        return deleted_book_ids, missing_book_ids

    def get_page_window(
        self,
        *,
        user_id: str,
        book_id: str,
        current_page: int,
        window_size: int,
        font_scale: float | None,
    ) -> tuple[LibraryBook, BookPageWindow]:
        book = self.get_book(user_id=user_id, book_id=book_id)
        scale = normalize_font_scale(font_scale)
        if book.format == "pdf":
            parsed_pdf = self._get_or_load_pdf(book=book)
            window = build_pdf_page_window(book=parsed_pdf, current_page=current_page, window_size=window_size)
            updated = self._persist_reading_state(
                book=book,
                current_page=window.current_page,
                font_scale=scale,
                total_pages=window.total_pages,
            )
            return updated, window

        parsed_epub = self._get_or_load_epub(book=book)
        pages = self._get_or_build_epub_pages(book_id=book.id, parsed_book=parsed_epub, font_scale=scale)
        window = self._build_epub_window_from_pages(pages=pages, current_page=current_page, window_size=window_size)
        updated = self._persist_reading_state(
            book=book,
            current_page=window.current_page,
            font_scale=scale,
            total_pages=window.total_pages,
        )
        return updated, window

    def update_reading_state(
        self,
        *,
        user_id: str,
        book_id: str,
        current_page: int,
        font_scale: float | None,
    ) -> LibraryBook:
        book = self.get_book(user_id=user_id, book_id=book_id)
        scale = normalize_font_scale(font_scale)
        if book.format == "pdf":
            parsed_pdf = self._get_or_load_pdf(book=book)
            total_pages = max(1, len(parsed_pdf.pages))
        else:
            parsed_epub = self._get_or_load_epub(book=book)
            pages = self._get_or_build_epub_pages(book_id=book.id, parsed_book=parsed_epub, font_scale=scale)
            total_pages = max(1, len(pages))
        safe_current = max(1, int(current_page))
        if safe_current > total_pages:
            raise ValueError("page out of range")
        return self._persist_reading_state(
            book=book,
            current_page=safe_current,
            font_scale=scale,
            total_pages=total_pages,
        )

    def _persist_reading_state(
        self,
        *,
        book: LibraryBook,
        current_page: int,
        font_scale: float,
        total_pages: int,
    ) -> LibraryBook:
        # 每次取页都把“页码 + 字号 + 总页数”回写，保证下次打开时落点稳定可复现。
        updated = book.model_copy(
            update={
                "current_page": max(1, int(current_page)),
                "font_scale": normalize_font_scale(font_scale),
                "total_pages": max(1, int(total_pages)),
                "updated_at": datetime.now(timezone.utc),
            }
        )
        self._save_metadata(updated)
        return updated

    def _get_or_load_pdf(self, *, book: LibraryBook) -> ParsedPdfBook:
        with self._lock:
            cached = self._pdf_cache.get(book.id)
        if cached is not None:
            return cached
        content = self.document_storage.load(book.object_name).content
        parsed = parse_pdf_book(content)
        with self._lock:
            self._pdf_cache[book.id] = parsed
        return parsed

    def _get_or_load_epub(self, *, book: LibraryBook) -> ParsedEpubBook:
        with self._lock:
            cached = self._epub_cache.get(book.id)
        if cached is not None:
            return cached
        content = self.document_storage.load(book.object_name).content
        parsed = parse_epub_book(content)
        with self._lock:
            self._epub_cache[book.id] = parsed
        return parsed

    def _get_or_build_epub_pages(self, *, book_id: str, parsed_book: ParsedEpubBook, font_scale: float) -> list[str]:
        cache_key = (book_id, font_scale)
        with self._lock:
            cached = self._epub_page_cache.get(cache_key)
        if cached is not None:
            return cached
        pages = self._paginate_epub_pages(parsed_book=parsed_book, font_scale=font_scale)
        with self._lock:
            self._epub_page_cache[cache_key] = pages
        return pages

    def _paginate_epub_pages(self, *, parsed_book: ParsedEpubBook, font_scale: float) -> list[str]:
        return paginate_epub_book(parsed_book, font_scale=font_scale)

    def _build_epub_window_from_pages(self, *, pages: list[str], current_page: int, window_size: int) -> BookPageWindow:
        total_pages = len(pages) or 1
        if current_page < 1 or current_page > total_pages:
            raise ValueError("page out of range")
        safe_window_size = max(0, int(window_size))
        start_page = max(1, current_page - safe_window_size)
        end_page = min(total_pages, current_page + safe_window_size)
        return BookPageWindow.from_text_pages(
            current_page=current_page,
            total_pages=total_pages,
            start_page=start_page,
            end_page=end_page,
            pages=pages[start_page - 1 : end_page],
        )

    def _save_metadata(self, book: LibraryBook) -> None:
        metadata_bytes = json.dumps(book.model_dump(mode="json"), ensure_ascii=False).encode("utf-8")
        self.document_storage.save(
            filename=f"{book.id}.json",
            content=metadata_bytes,
            content_type="application/json",
            object_name_override=self._metadata_object_name(user_id=book.user_id, book_id=book.id),
        )

    def _load_metadata_object(self, object_name: str) -> LibraryBook:
        payload = self.document_storage.load(object_name).content.decode("utf-8")
        return LibraryBook.model_validate_json(payload)

    def _metadata_prefix(self, *, user_id: str) -> str:
        safe_user_id = self._safe_user_id(user_id)
        return f"{self.document_storage.object_prefix}/library/books/{safe_user_id}"

    def _metadata_object_name(self, *, user_id: str, book_id: str) -> str:
        return f"{self._metadata_prefix(user_id=user_id)}/{book_id}.json"

    def _parse_book(self, *, book_format: BookFormat, content: bytes) -> ParsedPdfBook | ParsedEpubBook:
        if book_format == "pdf":
            return parse_pdf_book(content)
        return parse_epub_book(content)

    def _default_total_pages(self, *, parsed: ParsedPdfBook | ParsedEpubBook, book_format: BookFormat) -> int:
        if book_format == "pdf":
            return max(1, len(parsed.pages))  # type: ignore[union-attr]
        return max(1, len(self._paginate_epub_pages(parsed_book=parsed, font_scale=1.0)))  # type: ignore[arg-type]

    @staticmethod
    def _parsed_title(parsed: ParsedPdfBook | ParsedEpubBook) -> str | None:
        return parsed.title

    @staticmethod
    def _parsed_author(parsed: ParsedPdfBook | ParsedEpubBook) -> str | None:
        return parsed.author

    @staticmethod
    def _resolve_title(*, title: str | None, parsed_title: str | None, filename: str) -> str:
        clean_title = LibraryService._clean_text(title)
        if clean_title:
            return clean_title
        if parsed_title:
            return parsed_title
        stem = Path(filename or "book").stem.replace("_", " ").replace("-", " ").strip()
        return stem or "未命名图书"

    @staticmethod
    def _clean_text(value: str | None) -> str | None:
        text = " ".join((value or "").split()).strip()
        return text or None

    @staticmethod
    def _safe_user_id(user_id: str) -> str:
        return "-".join(Path(user_id or "default-user").name.replace("\\", "-").replace("/", "-").split()) or "default-user"
