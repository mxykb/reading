from __future__ import annotations

from dataclasses import dataclass

from app.domain.models import LibraryBookPage
from app.services.reader_parser import ParsedEpubBook, ParsedPdfBook, paginate_epub_book


@dataclass(frozen=True)
class BookPageWindow:
    current_page: int
    total_pages: int
    start_page: int
    end_page: int
    pages: list[LibraryBookPage]

    @classmethod
    def from_text_pages(
        cls,
        *,
        current_page: int,
        total_pages: int,
        start_page: int,
        end_page: int,
        pages: list[str],
    ) -> BookPageWindow:
        return cls(
            current_page=current_page,
            total_pages=total_pages,
            start_page=start_page,
            end_page=end_page,
            pages=[
                LibraryBookPage(page_number=start_page + index, content=content, kind="text")
                for index, content in enumerate(pages)
            ],
        )

    def pages_to_text(self) -> list[str]:
        return [page.content for page in self.pages]


def build_pdf_page_window(*, book: ParsedPdfBook, current_page: int, window_size: int) -> BookPageWindow:
    return _build_page_window(page_texts=list(book.pages), current_page=current_page, window_size=window_size)


def build_epub_page_window(
    *,
    book: ParsedEpubBook,
    current_page: int,
    window_size: int,
    font_scale: float,
) -> BookPageWindow:
    return _build_page_window(
        page_texts=paginate_epub_book(book, font_scale=font_scale),
        current_page=current_page,
        window_size=window_size,
    )


def _build_page_window(*, page_texts: list[str], current_page: int, window_size: int) -> BookPageWindow:
    total_pages = len(page_texts)
    if total_pages <= 0:
        total_pages = 1
        page_texts = [""]
    if current_page < 1 or current_page > total_pages:
        raise ValueError("page out of range")

    safe_window_size = max(0, int(window_size))
    start_page = max(1, current_page - safe_window_size)
    end_page = min(total_pages, current_page + safe_window_size)
    pages = [
        LibraryBookPage(page_number=page_number, content=page_texts[page_number - 1], kind="text")
        for page_number in range(start_page, end_page + 1)
    ]
    return BookPageWindow(
        current_page=current_page,
        total_pages=total_pages,
        start_page=start_page,
        end_page=end_page,
        pages=pages,
    )
