from __future__ import annotations

from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from fastapi.testclient import TestClient

from app.llm.client import MockReadingCoachLLM
from app.main import create_app
from app.services.document_storage import DocumentStorage
from app.services.reading_service import ReadingService


def _build_pdf_bytes(*, title: str, author: str, pages: list[str]) -> bytes:
    def escape_pdf_text(value: str) -> str:
        return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    def make_text_stream(page_text: str) -> bytes:
        lines = [line for line in page_text.splitlines() if line.strip()] or [page_text.strip() or " "]
        commands = ["BT", "/F1 12 Tf", "36 756 Td", "14 TL"]
        first, *rest = lines
        commands.append(f"({escape_pdf_text(first)}) Tj")
        for line in rest:
            commands.append("T*")
            commands.append(f"({escape_pdf_text(line)}) Tj")
        commands.append("ET")
        return "\n".join(commands).encode("utf-8")

    page_count = len(pages)
    page_ids = [index for index in range(3, 3 + page_count)]
    content_ids = [index for index in range(3 + page_count, 3 + page_count * 2)]
    font_id = 3 + page_count * 2
    info_id = font_id + 1
    max_object_id = info_id

    objects: dict[int, bytes] = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        2: f"<< /Type /Pages /Kids [{' '.join(f'{page_id} 0 R' for page_id in page_ids)}] /Count {page_count} >>".encode(
            "utf-8"
        ),
        font_id: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        info_id: f"<< /Title ({escape_pdf_text(title)}) /Author ({escape_pdf_text(author)}) >>".encode("utf-8"),
    }

    for page_id, content_id, page_text in zip(page_ids, content_ids, pages, strict=True):
        stream = make_text_stream(page_text)
        objects[page_id] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Contents {content_id} 0 R /Resources << /Font << /F1 {font_id} 0 R >> >> >>"
        ).encode("utf-8")
        objects[content_id] = (
            f"<< /Length {len(stream)} >>\nstream\n".encode("utf-8") + stream + b"\nendstream"
        )

    header = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"
    body = bytearray()
    offsets = [0] * (max_object_id + 1)
    for object_id in range(1, max_object_id + 1):
        offsets[object_id] = len(header) + len(body)
        body.extend(f"{object_id} 0 obj\n".encode("utf-8"))
        body.extend(objects[object_id])
        body.extend(b"\nendobj\n")

    xref_offset = len(header) + len(body)
    xref_lines = [f"xref\n0 {max_object_id + 1}\n", "0000000000 65535 f \n"]
    for object_id in range(1, max_object_id + 1):
        xref_lines.append(f"{offsets[object_id]:010d} 00000 n \n")

    trailer = (
        f"trailer\n<< /Size {max_object_id + 1} /Root 1 0 R /Info {info_id} 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n"
    ).encode("utf-8")
    return header + bytes(body) + "".join(xref_lines).encode("utf-8") + trailer


def _build_epub_bytes(*, title: str, author: str, chapters: list[str]) -> bytes:
    buffer = BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("mimetype", "application/epub+zip")
        archive.writestr(
            "META-INF/container.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles>
    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>
  </rootfiles>
</container>
""",
        )
        manifest_items = []
        spine_items = []
        for index, chapter in enumerate(chapters, start=1):
            item_id = f"item-{index}"
            href = f"chapter-{index}.xhtml"
            manifest_items.append(f'<item id="{item_id}" href="{href}" media-type="application/xhtml+xml"/>')
            spine_items.append(f'<itemref idref="{item_id}"/>')
            archive.writestr(
                f"OEBPS/{href}",
                f"""<?xml version="1.0" encoding="UTF-8"?>
<html xmlns="http://www.w3.org/1999/xhtml">
  <head><title>Chapter {index}</title></head>
  <body>
    <h1>Chapter {index}</h1>
    <p>{chapter}</p>
  </body>
</html>
""",
            )

        archive.writestr(
            "OEBPS/content.opf",
            f"""<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="book-id">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:identifier id="book-id">urn:uuid:test-book</dc:identifier>
    <dc:title>{title}</dc:title>
    <dc:creator>{author}</dc:creator>
    <meta property="dcterms:modified">2026-05-10T00:00:00Z</meta>
  </metadata>
  <manifest>
    {''.join(manifest_items)}
  </manifest>
  <spine>
    {''.join(spine_items)}
  </spine>
</package>
""",
        )
    return buffer.getvalue()


def _build_client(tmp_path: Path) -> TestClient:
    app = create_app(
        service=ReadingService(llm=MockReadingCoachLLM()),
        auth_enabled=False,
        document_storage=DocumentStorage({"storage": {"backend": "local", "local_dir": str(tmp_path / "storage")}}),
    )
    return TestClient(app)


def test_library_upload_list_detail_and_delete_flow(tmp_path: Path) -> None:
    client = _build_client(tmp_path)
    pdf_bytes = _build_pdf_bytes(
        title="Deep Work",
        author="Cal Newport",
        pages=["First PDF page", "Second PDF page", "Third PDF page"],
    )
    epub_bytes = _build_epub_bytes(
        title="Original EPUB Title",
        author="Original EPUB Author",
        chapters=["Focus and intent. " * 160, "Practice and review. " * 160],
    )

    pdf_upload = client.post(
        "/library/books/upload",
        files={"file": ("deep-work.pdf", pdf_bytes, "application/pdf")},
    )
    assert pdf_upload.status_code == 200, pdf_upload.text
    pdf_book = pdf_upload.json()
    assert pdf_book["title"] == "Deep Work"
    assert pdf_book["author"] == "Cal Newport"
    assert pdf_book["format"] == "pdf"
    assert pdf_book["supports_font_resize"] is False
    assert pdf_book["total_pages"] == 3
    assert pdf_book["current_page"] == 1
    assert pdf_book["font_scale"] == 1.0
    assert "reading-growth" in pdf_book["object_name"]
    assert "library-books" in pdf_book["object_name"]
    assert pdf_book["url"].startswith("/storage/object/")

    epub_upload = client.post(
        "/library/books/upload",
        data={"title": "Custom EPUB Title", "author": "Custom EPUB Author"},
        files={"file": ("reading.epub", epub_bytes, "application/epub+zip")},
    )
    assert epub_upload.status_code == 200, epub_upload.text
    epub_book = epub_upload.json()
    assert epub_book["title"] == "Custom EPUB Title"
    assert epub_book["author"] == "Custom EPUB Author"
    assert epub_book["format"] == "epub"
    assert epub_book["supports_font_resize"] is True
    assert epub_book["total_pages"] >= 2
    assert epub_book["current_page"] == 1
    assert epub_book["font_scale"] == 1.0
    assert "library-books" in epub_book["object_name"]
    assert epub_book["url"].startswith("/storage/object/")

    listing = client.get("/library/books")
    assert listing.status_code == 200, listing.text
    listed_ids = {book["id"] for book in listing.json()["books"]}
    assert listed_ids == {pdf_book["id"], epub_book["id"]}

    detail = client.get(f"/library/books/{epub_book['id']}")
    assert detail.status_code == 200, detail.text
    assert detail.json()["id"] == epub_book["id"]
    assert detail.json()["format"] == "epub"

    delete_resp = client.delete(f"/library/books/{pdf_book['id']}")
    assert delete_resp.status_code == 200, delete_resp.text
    assert delete_resp.json() == {"success": True, "book_id": pdf_book["id"]}

    after_delete = client.get("/library/books")
    assert after_delete.status_code == 200, after_delete.text
    assert [book["id"] for book in after_delete.json()["books"]] == [epub_book["id"]]


def test_library_batch_delete_books(tmp_path: Path) -> None:
    client = _build_client(tmp_path)
    epub_bytes = _build_epub_bytes(
        title="Batch Delete EPUB",
        author="Tester",
        chapters=["Batch delete sample chapter. " * 120],
    )

    uploaded_ids: list[str] = []
    for name in ("batch-a.epub", "batch-b.epub", "batch-c.epub"):
        upload = client.post(
            "/library/books/upload",
            files={"file": (name, epub_bytes, "application/epub+zip")},
        )
        assert upload.status_code == 200, upload.text
        uploaded_ids.append(upload.json()["id"])

    batch_delete = client.post(
        "/library/books/batch-delete",
        json={"book_ids": [uploaded_ids[0], uploaded_ids[1], "not-exists"]},
    )
    assert batch_delete.status_code == 200, batch_delete.text
    payload = batch_delete.json()
    assert payload["success"] is True
    assert payload["deleted_book_ids"] == [uploaded_ids[0], uploaded_ids[1]]
    assert payload["missing_book_ids"] == ["not-exists"]

    listing = client.get("/library/books")
    assert listing.status_code == 200, listing.text
    assert [book["id"] for book in listing.json()["books"]] == [uploaded_ids[2]]


def test_library_pdf_pages_endpoint_returns_windowed_pages(tmp_path: Path) -> None:
    client = _build_client(tmp_path)
    pdf_bytes = _build_pdf_bytes(
        title="PDF Window Test",
        author="Tester",
        pages=["Alpha page", "Bravo page", "Charlie page", "Delta page"],
    )
    upload = client.post(
        "/library/books/upload",
        files={"file": ("window-test.pdf", pdf_bytes, "application/octet-stream")},
    )
    assert upload.status_code == 200, upload.text
    book = upload.json()

    pages = client.get(f"/library/books/{book['id']}/pages", params={"current_page": 2, "window_size": 1, "font_scale": 2.2})
    assert pages.status_code == 200, pages.text
    payload = pages.json()
    assert payload["book"]["id"] == book["id"]
    assert payload["book"]["format"] == "pdf"
    assert payload["book"]["supports_font_resize"] is False
    assert payload["current_page"] == 2
    assert payload["total_pages"] == 4
    assert payload["book"]["current_page"] == 2
    assert payload["book"]["font_scale"] == 1.8
    assert payload["start_page"] == 1
    assert payload["end_page"] == 3
    assert [page["page_number"] for page in payload["pages"]] == [1, 2, 3]
    assert payload["pages"][1]["content"]


def test_library_epub_font_scale_changes_pagination(tmp_path: Path) -> None:
    client = _build_client(tmp_path)
    epub_bytes = _build_epub_bytes(
        title="EPUB Window Test",
        author="Tester",
        chapters=[
            "Reading creates structure and reflection. " * 280,
            "A slower pace often reveals better questions. " * 280,
        ],
    )
    upload = client.post(
        "/library/books/upload",
        files={"file": ("window-test.epub", epub_bytes, "application/epub+zip")},
    )
    assert upload.status_code == 200, upload.text
    book = upload.json()

    default_window = client.get(
        f"/library/books/{book['id']}/pages",
        params={"current_page": 1, "window_size": 1, "font_scale": 1.0},
    )
    assert default_window.status_code == 200, default_window.text
    default_payload = default_window.json()
    assert default_payload["book"]["supports_font_resize"] is True
    assert default_payload["pages"][0]["content"]

    larger_font_window = client.get(
        f"/library/books/{book['id']}/pages",
        params={"current_page": 1, "window_size": 1, "font_scale": 1.8},
    )
    assert larger_font_window.status_code == 200, larger_font_window.text
    larger_payload = larger_font_window.json()
    assert larger_payload["total_pages"] > default_payload["total_pages"]
    assert larger_payload["pages"][0]["content"] != default_payload["pages"][0]["content"]
    assert larger_payload["book"]["current_page"] == 1
    assert larger_payload["book"]["font_scale"] == 1.8

    detail = client.get(f"/library/books/{book['id']}")
    assert detail.status_code == 200, detail.text
    detail_payload = detail.json()
    assert detail_payload["current_page"] == 1
    assert detail_payload["font_scale"] == 1.8


def test_library_persists_reading_progress_across_requests(tmp_path: Path) -> None:
    client = _build_client(tmp_path)
    epub_bytes = _build_epub_bytes(
        title="Progress EPUB",
        author="Tester",
        chapters=["Persistent reading progress. " * 280, "Second chapter for pagination. " * 280],
    )
    upload = client.post(
        "/library/books/upload",
        files={"file": ("progress.epub", epub_bytes, "application/epub+zip")},
    )
    assert upload.status_code == 200, upload.text
    book = upload.json()

    pages = client.get(
        f"/library/books/{book['id']}/pages",
        params={"current_page": 2, "window_size": 1, "font_scale": 1.4},
    )
    assert pages.status_code == 200, pages.text
    payload = pages.json()
    assert payload["book"]["current_page"] == 2
    assert payload["book"]["font_scale"] == 1.4

    detail = client.get(f"/library/books/{book['id']}")
    assert detail.status_code == 200, detail.text
    detail_payload = detail.json()
    assert detail_payload["current_page"] == 2
    assert detail_payload["font_scale"] == 1.4


def test_library_reading_state_endpoint_updates_cached_page_position(tmp_path: Path) -> None:
    client = _build_client(tmp_path)
    epub_bytes = _build_epub_bytes(
        title="Reading State Endpoint",
        author="Tester",
        chapters=["Cache window page test. " * 1200, "Second long chapter. " * 1200],
    )
    upload = client.post(
        "/library/books/upload",
        files={"file": ("reading-state.epub", epub_bytes, "application/epub+zip")},
    )
    assert upload.status_code == 200, upload.text
    book = upload.json()

    first_window = client.get(
        f"/library/books/{book['id']}/pages",
        params={"current_page": 10, "window_size": 10, "font_scale": 1.0},
    )
    assert first_window.status_code == 200, first_window.text
    assert first_window.json()["book"]["current_page"] == 10

    update = client.put(
        f"/library/books/{book['id']}/reading-state",
        json={"current_page": 13, "font_scale": 1.0},
    )
    assert update.status_code == 200, update.text
    assert update.json()["current_page"] == 13

    detail = client.get(f"/library/books/{book['id']}")
    assert detail.status_code == 200, detail.text
    assert detail.json()["current_page"] == 13


def test_library_rejects_unsupported_format_and_invalid_page(tmp_path: Path) -> None:
    client = _build_client(tmp_path)

    unsupported = client.post(
        "/library/books/upload",
        files={"file": ("note.txt", b"plain text is not supported", "text/plain")},
    )
    assert unsupported.status_code == 400
    assert unsupported.json()["detail"] == "unsupported book format"

    epub_bytes = _build_epub_bytes(
        title="Invalid Page EPUB",
        author="Tester",
        chapters=["Short text for invalid page checks. " * 120],
    )
    upload = client.post(
        "/library/books/upload",
        files={"file": ("invalid-page.epub", epub_bytes, "application/epub+zip")},
    )
    assert upload.status_code == 200, upload.text
    book = upload.json()

    invalid_page = client.get(
        f"/library/books/{book['id']}/pages",
        params={"current_page": 999, "window_size": 10, "font_scale": 1.0},
    )
    assert invalid_page.status_code == 400
    assert invalid_page.json()["detail"] == "page out of range"
