const libraryStatus = document.getElementById("library-request-status");
const libraryThemeToggleBtn = document.getElementById("library-theme-toggle-btn");
const libraryUserMenuBtn = document.getElementById("library-user-menu-btn");
const libraryUserMenuPanel = document.getElementById("library-user-menu-panel");

const libraryHelpBtn = document.getElementById("library-help-btn");
const libraryHelpModal = document.getElementById("library-help-modal");
const libraryHelpModalBody = document.getElementById("library-help-modal-body");
const libraryHelpModalClose = document.getElementById("library-help-modal-close");

const libraryUploadForm = document.getElementById("library-upload-form");
const libraryUploadFileInput = document.getElementById("library-upload-file");
const libraryUploadTitleInput = document.getElementById("library-upload-title");
const libraryUploadAuthorInput = document.getElementById("library-upload-author");
const libraryUploadSubmitBtn = document.getElementById("library-upload-submit");

const librarySearchInput = document.getElementById("library-search");
const libraryFormatFilters = document.getElementById("library-format-filters");
const libraryTotalCount = document.getElementById("library-total-count");
const libraryEpubCount = document.getElementById("library-epub-count");
const libraryPdfCount = document.getElementById("library-pdf-count");
const libraryBookCount = document.getElementById("library-book-count");
const libraryActiveFilter = document.getElementById("library-active-filter");
const libraryBookList = document.getElementById("library-book-list");

const libraryShelf = document.getElementById("library-shelf");
const libraryWindowSummary = document.getElementById("library-window-summary");
const libraryReaderEmpty = document.getElementById("library-reader-empty");
const libraryReaderShell = document.getElementById("library-reader-shell");
const libraryReaderFormat = document.getElementById("library-reader-format");
const libraryReaderTitle = document.getElementById("library-reader-title");
const libraryReaderMeta = document.getElementById("library-reader-meta");
const libraryCurrentPage = document.getElementById("library-current-page");
const libraryPageCounter = document.getElementById("library-page-counter");
const libraryReaderHint = document.getElementById("library-reader-hint");
const libraryReaderWindowRange = document.getElementById("library-reader-window-range");
const libraryPrevPageBtn = document.getElementById("library-prev-page-btn");
const libraryNextPageBtn = document.getElementById("library-next-page-btn");
const libraryFontDecreaseBtn = document.getElementById("library-font-decrease-btn");
const libraryFontIncreaseBtn = document.getElementById("library-font-increase-btn");
const libraryFontScaleLabel = document.getElementById("library-font-scale-label");
const libraryDeleteBookBtn = document.getElementById("library-delete-book-btn");
const libraryPageJumpInput = document.getElementById("library-page-jump-input");
const libraryPageJumpBtn = document.getElementById("library-page-jump-btn");

const HELP_MANUAL_ENDPOINT = "/help/user-manual";
const LIBRARY_BOOKS_ENDPOINT = "/library/books";
const LIBRARY_WINDOW_SIZE = 10;
const DEFAULT_TIMEOUT_MS = 30000;
const STATUS_NOTICE_MS = 2200;
const EPUB_FONT_STEP = 0.1;
const EPUB_FONT_MIN = 0.8;
const EPUB_FONT_MAX = 1.8;

const libraryState = {
  books: [],
  selectedBookId: "",
  selectedBook: null,
  search: "",
  formatFilter: "all",
  currentPage: 1,
  fontScale: 1,
  cachedStartPage: 0,
  cachedEndPage: 0,
  pagesByNumber: new Map(),
  helpLoaded: false,
  helpPromise: null,
  activeWindowRequestId: 0,
};

let persistedStatusText = libraryStatus.textContent || "就绪";
let statusTimer = null;

function clearTemporaryStatusNotice() {
  if (statusTimer) {
    window.clearTimeout(statusTimer);
    statusTimer = null;
  }
}

function setStatus(text, persist = true) {
  clearTemporaryStatusNotice();
  libraryStatus.textContent = text;
  if (persist) {
    persistedStatusText = text;
  }
}

function showTemporaryStatus(text) {
  clearTemporaryStatusNotice();
  libraryStatus.textContent = text;
  statusTimer = window.setTimeout(() => {
    libraryStatus.textContent = persistedStatusText;
    statusTimer = null;
  }, STATUS_NOTICE_MS);
}

function announceThemeChange(theme) {
  showTemporaryStatus(theme === "dark" ? "已切换到暗色" : "已切换到浅色");
}

function safeText(value, fallback = "-") {
  if (value === null || value === undefined) {
    return fallback;
  }
  const text = String(value).trim();
  return text || fallback;
}

function normalizeFormat(value) {
  const normalized = safeText(value, "").toLowerCase();
  if (normalized === "application/pdf" || normalized.endsWith("/pdf")) {
    return "pdf";
  }
  if (normalized === "application/epub+zip" || normalized.endsWith("epub")) {
    return "epub";
  }
  return normalized || "unknown";
}

function formatLabel(value) {
  const normalized = normalizeFormat(value);
  if (normalized === "epub") {
    return "EPUB";
  }
  if (normalized === "pdf") {
    return "PDF";
  }
  return safeText(value, "未知格式").toUpperCase();
}

function formatDateTime(value) {
  if (!value) {
    return "最近刚整理";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "最近刚整理";
  }
  return new Intl.DateTimeFormat("zh-CN", {
    month: "numeric",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

async function fetchWithTimeout(path, options = {}, timeoutMs = DEFAULT_TIMEOUT_MS) {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(path, {...options, signal: controller.signal});
    return response;
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new Error(`请求超时（${Math.floor(timeoutMs / 1000)}s）`);
    }
    throw error;
  } finally {
    window.clearTimeout(timer);
  }
}

function showHelpModalLoading() {
  libraryHelpModalBody.innerHTML = '<p class="help-modal-loading">正在加载说明书...</p>';
}

function showHelpModalError(detail) {
  libraryHelpModalBody.innerHTML = `
    <div class="help-modal-state">
      <p>读取说明书失败：${safeText(detail)}</p>
      <button type="button" class="secondary-action help-modal-retry" data-help-retry="true">重新加载</button>
    </div>
  `;
}

async function loadHelpManualContent(forceReload = false) {
  if (libraryState.helpLoaded && !forceReload) {
    return;
  }
  if (libraryState.helpPromise && !forceReload) {
    return libraryState.helpPromise;
  }

  showHelpModalLoading();
  libraryState.helpPromise = (async () => {
    try {
      const response = await fetchWithTimeout(HELP_MANUAL_ENDPOINT, {}, 30000);
      if (response.status === 401) {
        window.location.href = "/login";
        return;
      }
      if (!response.ok) {
        throw new Error("无法读取用户手册");
      }
      libraryHelpModalBody.innerHTML = await response.text();
      libraryState.helpLoaded = true;
    } catch (error) {
      libraryState.helpLoaded = false;
      showHelpModalError(error instanceof Error ? error.message : "unknown error");
      throw error;
    } finally {
      libraryState.helpPromise = null;
    }
  })();
  return libraryState.helpPromise;
}

function openHelpModal() {
  libraryHelpModal.hidden = false;
  document.body.classList.add("modal-open");
  libraryHelpModalClose.focus({preventScroll: true});
  void loadHelpManualContent();
}

function closeHelpModal() {
  if (libraryHelpModal.hidden) {
    return;
  }
  libraryHelpModal.hidden = true;
  document.body.classList.remove("modal-open");
  libraryHelpBtn.focus({preventScroll: true});
}

function getFilteredBooks() {
  const query = safeText(libraryState.search, "").toLowerCase();
  return libraryState.books.filter((book) => {
    const format = normalizeFormat(book.format);
    if (libraryState.formatFilter !== "all" && format !== libraryState.formatFilter) {
      return false;
    }
    if (!query) {
      return true;
    }
    const haystack = [
      book.title,
      book.author,
      book.filename,
      book.format,
    ]
      .map((item) => safeText(item, "").toLowerCase())
      .join("\n");
    return haystack.includes(query);
  });
}

function getSelectedBook() {
  if (libraryState.selectedBook) {
    return libraryState.selectedBook;
  }
  return libraryState.books.find((book) => book.id === libraryState.selectedBookId) || null;
}

function mergeSelectedBook(nextBook) {
  if (!nextBook) {
    return null;
  }
  const merged = {...(getSelectedBook() || {}), ...nextBook};
  libraryState.selectedBook = merged;
  libraryState.selectedBookId = merged.id || libraryState.selectedBookId;
  return merged;
}

function setSelectedBook(book) {
  const nextBook = mergeSelectedBook(book);
  if (!nextBook) {
    libraryState.selectedBook = null;
    libraryState.selectedBookId = "";
    return;
  }
  libraryState.fontScale = nextBook.supports_font_resize ? Number(nextBook.font_scale || 1) || 1 : 1;
}

function resetPageWindow() {
  libraryState.pagesByNumber = new Map();
  libraryState.cachedStartPage = 0;
  libraryState.cachedEndPage = 0;
}

function updateLibraryMetrics() {
  const epubCount = libraryState.books.filter((book) => normalizeFormat(book.format) === "epub").length;
  const pdfCount = libraryState.books.filter((book) => normalizeFormat(book.format) === "pdf").length;
  libraryTotalCount.textContent = String(libraryState.books.length);
  libraryEpubCount.textContent = String(epubCount);
  libraryPdfCount.textContent = String(pdfCount);
}

function renderFormatFilters() {
  const counts = {
    all: libraryState.books.length,
    epub: libraryState.books.filter((book) => normalizeFormat(book.format) === "epub").length,
    pdf: libraryState.books.filter((book) => normalizeFormat(book.format) === "pdf").length,
  };
  const items = [
    {key: "all", label: "全部", count: counts.all},
    {key: "epub", label: "EPUB", count: counts.epub},
    {key: "pdf", label: "PDF", count: counts.pdf},
  ];

  libraryFormatFilters.innerHTML = "";
  items.forEach((item) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `library-filter-pill${libraryState.formatFilter === item.key ? " is-active" : ""}`;
    button.dataset.format = item.key;

    const label = document.createElement("span");
    label.textContent = item.label;

    const count = document.createElement("strong");
    count.textContent = String(item.count);

    button.append(label, count);
    button.addEventListener("click", () => {
      libraryState.formatFilter = item.key;
      renderLibraryBoard();
    });
    libraryFormatFilters.appendChild(button);
  });
}

function ensureSelectedBookIsVisible(filteredBooks) {
  if (filteredBooks.length === 0) {
    return;
  }
  if (filteredBooks.some((book) => book.id === libraryState.selectedBookId)) {
    return;
  }
  libraryState.selectedBookId = filteredBooks[0].id;
  libraryState.selectedBook = filteredBooks[0];
}

function buildBookCardTitle(book) {
  return safeText(book.title, safeText(book.filename, "未命名图书"));
}

function buildBookMeta(book) {
  const meta = [];
  if (book.author) {
    meta.push(book.author);
  }
  meta.push(formatLabel(book.format));
  if (book.total_pages) {
    meta.push(`${book.total_pages} 页`);
  }
  return meta.join(" · ");
}

function renderBookList(filteredBooks) {
  libraryBookList.innerHTML = "";
  libraryBookCount.textContent = String(filteredBooks.length);
  libraryActiveFilter.textContent = `${libraryState.formatFilter === "all" ? "全部格式" : formatLabel(libraryState.formatFilter)} · 共 ${filteredBooks.length} 本`;

  if (filteredBooks.length === 0) {
    libraryBookList.innerHTML = '<p class="empty-text">还没有匹配的书。先上传一本，或者换一个筛选条件。</p>';
    return;
  }

  filteredBooks.forEach((book) => {
    const item = document.createElement("article");
    item.className = `library-book-item${book.id === libraryState.selectedBookId ? " is-active" : ""}`;

    const openButton = document.createElement("button");
    openButton.type = "button";
    openButton.className = "library-book-open";

    const title = document.createElement("h3");
    title.textContent = buildBookCardTitle(book);

    const meta = document.createElement("p");
    meta.className = "library-book-meta";
    meta.textContent = buildBookMeta(book);

    const footer = document.createElement("div");
    footer.className = "library-book-footer";

    const updated = document.createElement("span");
    updated.textContent = formatDateTime(book.updated_at || book.created_at);

    const formatChip = document.createElement("span");
    formatChip.className = "library-book-chip";
    formatChip.textContent = formatLabel(book.format);

    footer.append(updated, formatChip);
    openButton.append(title, meta, footer);
    openButton.addEventListener("click", () => {
      void openBook(book.id);
    });

    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "library-book-remove";
    deleteButton.textContent = "移出";
    deleteButton.addEventListener("click", (event) => {
      event.stopPropagation();
      void deleteBook(book.id);
    });

    item.append(openButton, deleteButton);
    libraryBookList.appendChild(item);
  });
}

function renderShelf(filteredBooks) {
  libraryShelf.innerHTML = "";
  if (filteredBooks.length === 0) {
    libraryShelf.innerHTML = '<p class="empty-text">书架还是空的。上传一本 EPUB 或 PDF，我们就能把它展开成阅读器。</p>';
    return;
  }

  const rowSize = 6;
  for (let index = 0; index < filteredBooks.length; index += rowSize) {
    const rowBooks = filteredBooks.slice(index, index + rowSize);
    const row = document.createElement("section");
    row.className = "library-shelf-row";

    const deck = document.createElement("div");
    deck.className = "library-shelf-deck";
    row.appendChild(deck);

    rowBooks.forEach((book, rowIndex) => {
      const spineButton = document.createElement("button");
      spineButton.type = "button";
      spineButton.className = `library-book-spine${book.id === libraryState.selectedBookId ? " is-selected" : ""}`;
      spineButton.style.setProperty("--book-tone", rowIndex % 3 === 0 ? "var(--accent)" : rowIndex % 3 === 1 ? "var(--panel)" : "color-mix(in srgb, var(--accent) 14%, var(--panel))");
      spineButton.style.setProperty("--book-height", `${168 + ((index + rowIndex) % 4) * 18}px`);

      const title = document.createElement("span");
      title.className = "library-book-spine-title";
      title.textContent = buildBookCardTitle(book);

      const progress = document.createElement("span");
      progress.className = "library-book-progress";
      progress.textContent = safeText(book.total_pages ? `${Math.min(libraryState.currentPage, Number(book.total_pages))}/${book.total_pages}` : formatLabel(book.format), "");

      spineButton.append(title, progress);
      spineButton.addEventListener("click", () => {
        void openBook(book.id);
      });
      deck.appendChild(spineButton);
    });

    libraryShelf.appendChild(row);
  }
}

function renderReaderChrome(book) {
  if (!book) {
    libraryReaderShell.hidden = true;
    libraryReaderEmpty.hidden = false;
    return;
  }
  libraryReaderShell.hidden = false;
  libraryReaderEmpty.hidden = true;
  libraryReaderFormat.textContent = book.supports_font_resize ? "EPUB · 可调字号" : `${formatLabel(book.format)} · 固定排版`;
  libraryReaderTitle.textContent = buildBookCardTitle(book);
  libraryReaderMeta.textContent = buildBookMeta(book);
  libraryFontScaleLabel.textContent = `${Math.round(libraryState.fontScale * 100)}%`;

  const totalPages = Math.max(Number(book.total_pages) || 1, 1);
  libraryPageCounter.textContent = `第 ${libraryState.currentPage} 页 / 共 ${totalPages} 页`;
  libraryPageJumpInput.max = String(totalPages);
  libraryPageJumpInput.value = String(libraryState.currentPage);
  libraryPrevPageBtn.disabled = libraryState.currentPage <= 1;
  libraryNextPageBtn.disabled = libraryState.currentPage >= totalPages;
  const supportsFontResize = Boolean(book.supports_font_resize);
  libraryFontDecreaseBtn.disabled = !supportsFontResize || libraryState.fontScale <= EPUB_FONT_MIN;
  libraryFontIncreaseBtn.disabled = !supportsFontResize || libraryState.fontScale >= EPUB_FONT_MAX;
}

function renderCurrentPageContent(pageRecord) {
  libraryCurrentPage.innerHTML = "";
  if (!pageRecord) {
    libraryCurrentPage.innerHTML = '<p class="library-page-state">正在加载当前页...</p>';
    return;
  }

  const content = safeText(pageRecord.content, "");
  if (!content) {
    libraryCurrentPage.innerHTML = '<p class="library-page-state">这一页没有可展示的文本内容。</p>';
    return;
  }

  const blocks = content
    .split(/\n{2,}/)
    .map((item) => item.trim())
    .filter(Boolean);

  const fragments = blocks.length > 0 ? blocks : [content];
  fragments.forEach((fragment) => {
    const paragraph = document.createElement("p");
    paragraph.textContent = fragment;
    libraryCurrentPage.appendChild(paragraph);
  });
}

function renderReaderWindowMeta(book) {
  if (!book) {
    return;
  }
  libraryReaderWindowRange.textContent = `已缓存第 ${libraryState.cachedStartPage}-${libraryState.cachedEndPage} 页`;
  libraryWindowSummary.textContent = `${formatLabel(book.format)} · 当前只保留第 ${libraryState.cachedStartPage}-${libraryState.cachedEndPage} 页窗口`;
  libraryReaderHint.textContent = book.supports_font_resize
    ? `字号 ${Math.round(libraryState.fontScale * 100)}% · 当前页前后各 ${LIBRARY_WINDOW_SIZE} 页`
    : `固定排版 · 当前页前后各 ${LIBRARY_WINDOW_SIZE} 页`;
}

function renderReader() {
  const book = getSelectedBook();
  renderReaderChrome(book);
  if (!book) {
    return;
  }
  renderReaderWindowMeta(book);
  renderCurrentPageContent(libraryState.pagesByNumber.get(libraryState.currentPage) || null);
}

async function loadBooks() {
  setStatus("正在读取书架...", false);
  const response = await fetchWithTimeout(LIBRARY_BOOKS_ENDPOINT);
  if (response.status === 401) {
    window.location.href = "/login";
    return;
  }
  if (!response.ok) {
    throw new Error("无法读取图书馆列表");
  }
  const payload = await response.json();
  libraryState.books = payload.books || [];
  updateLibraryMetrics();
  renderLibraryBoard();
  setStatus("就绪");
}

function mergeBookIntoState(book) {
  const existingIndex = libraryState.books.findIndex((item) => item.id === book.id);
  if (existingIndex >= 0) {
    libraryState.books.splice(existingIndex, 1, {...libraryState.books[existingIndex], ...book});
  } else {
    libraryState.books.unshift(book);
  }
  updateLibraryMetrics();
}

async function loadBookMetadata(bookId) {
  const response = await fetchWithTimeout(`${LIBRARY_BOOKS_ENDPOINT}/${encodeURIComponent(bookId)}`);
  if (response.status === 401) {
    window.location.href = "/login";
    return null;
  }
  if (!response.ok) {
    throw new Error("无法读取图书信息");
  }
  const payload = await response.json();
  const book = payload.book || payload;
  mergeBookIntoState(book);
  return mergeSelectedBook(book);
}

function shouldRefreshWindow(page) {
  if (!libraryState.pagesByNumber.has(page)) {
    return true;
  }
  if (page <= libraryState.cachedStartPage + 1) {
    return true;
  }
  if (page >= libraryState.cachedEndPage - 1) {
    return true;
  }
  return false;
}

// 阅读器只保留“当前页前后窗口”，避免一次性把整本书内容都塞到浏览器里。
async function loadPageWindow(page, {force = false} = {}) {
  const book = getSelectedBook();
  if (!book) {
    return;
  }
  if (!force && !shouldRefreshWindow(page)) {
    renderReader();
    return;
  }

  const requestId = libraryState.activeWindowRequestId + 1;
  libraryState.activeWindowRequestId = requestId;
  libraryReaderHint.textContent = "正在按窗口加载当前页附近内容...";
  renderCurrentPageContent(null);

  const query = new URLSearchParams({
    current_page: String(page),
    window_size: String(LIBRARY_WINDOW_SIZE),
    font_scale: String(libraryState.fontScale),
  });
  const response = await fetchWithTimeout(`${LIBRARY_BOOKS_ENDPOINT}/${encodeURIComponent(book.id)}/pages?${query.toString()}`);
  if (response.status === 401) {
    window.location.href = "/login";
    return;
  }
  if (!response.ok) {
    throw new Error("无法读取图书页面");
  }

  const payload = await response.json();
  if (requestId !== libraryState.activeWindowRequestId) {
    return;
  }

  mergeBookIntoState(payload.book || {});
  const mergedBook = mergeSelectedBook({
    ...(payload.book || {}),
    total_pages: payload.total_pages ?? book.total_pages,
    supports_font_resize: payload.supports_font_resize ?? book.supports_font_resize,
  });
  libraryState.currentPage = Number(payload.current_page || page);
  libraryState.cachedStartPage = Number(payload.start_page || libraryState.currentPage);
  libraryState.cachedEndPage = Number(payload.end_page || libraryState.currentPage);
  libraryState.pagesByNumber = new Map();

  (payload.pages || []).forEach((item) => {
    libraryState.pagesByNumber.set(Number(item.page_number), item);
  });

  if (mergedBook && payload.total_pages) {
    mergedBook.total_pages = Number(payload.total_pages);
  }

  renderLibraryBoard();
  renderReader();
}

async function openBook(bookId) {
  const localBook = libraryState.books.find((item) => item.id === bookId);
  libraryState.selectedBookId = bookId;
  libraryState.selectedBook = localBook || null;
  libraryState.currentPage = 1;
  resetPageWindow();
  renderLibraryBoard();

  const book = await loadBookMetadata(bookId);
  if (!book) {
    return;
  }
  libraryState.currentPage = Math.max(Number(book.current_page) || 1, 1);
  libraryState.fontScale = book.supports_font_resize ? Number(book.font_scale || libraryState.fontScale || 1) || 1 : 1;
  renderReader();
  await loadPageWindow(libraryState.currentPage, {force: true});
}

function renderLibraryBoard() {
  const filteredBooks = getFilteredBooks();
  ensureSelectedBookIsVisible(filteredBooks);
  updateLibraryMetrics();
  renderFormatFilters();
  renderBookList(filteredBooks);
  renderShelf(filteredBooks);
  renderReader();
}

async function uploadBook(event) {
  event.preventDefault();
  const file = libraryUploadFileInput.files && libraryUploadFileInput.files[0];
  if (!file) {
    showTemporaryStatus("请先选择一个 EPUB 或 PDF 文件");
    return;
  }

  const formData = new FormData();
  formData.append("file", file);
  if (libraryUploadTitleInput.value.trim()) {
    formData.append("title", libraryUploadTitleInput.value.trim());
  }
  if (libraryUploadAuthorInput.value.trim()) {
    formData.append("author", libraryUploadAuthorInput.value.trim());
  }

  setStatus("正在上传图书...", false);
  libraryUploadSubmitBtn.disabled = true;
  try {
    const response = await fetchWithTimeout(`${LIBRARY_BOOKS_ENDPOINT}/upload`, {
      method: "POST",
      body: formData,
    });
    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }
    if (!response.ok) {
      throw new Error(await response.text());
    }
    const payload = await response.json();
    const book = payload.book || payload;
    mergeBookIntoState(book);
    libraryUploadForm.reset();
    showTemporaryStatus(`已加入书架：${buildBookCardTitle(book)}`);
    await openBook(book.id);
    setStatus("就绪");
  } catch (error) {
    showTemporaryStatus(error instanceof Error ? error.message : "上传失败");
    setStatus("就绪");
  } finally {
    libraryUploadSubmitBtn.disabled = false;
  }
}

async function deleteBook(bookId) {
  const book = libraryState.books.find((item) => item.id === bookId);
  const confirmed = window.confirm(`要把《${buildBookCardTitle(book || {})}》移出书架吗？`);
  if (!confirmed) {
    return;
  }

  setStatus("正在移出书架...", false);
  try {
    const response = await fetchWithTimeout(`${LIBRARY_BOOKS_ENDPOINT}/${encodeURIComponent(bookId)}`, {
      method: "DELETE",
    });
    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }
    if (!response.ok) {
      throw new Error(await response.text());
    }

    libraryState.books = libraryState.books.filter((item) => item.id !== bookId);
    if (libraryState.selectedBookId === bookId) {
      libraryState.selectedBookId = "";
      libraryState.selectedBook = null;
      resetPageWindow();
    }
    renderLibraryBoard();
    setStatus("就绪");
    showTemporaryStatus("已移出书架");
  } catch (error) {
    showTemporaryStatus(error instanceof Error ? error.message : "删除失败");
    setStatus("就绪");
  }
}

async function jumpToPage(nextPage) {
  const book = getSelectedBook();
  if (!book) {
    return;
  }
  const totalPages = Math.max(Number(book.total_pages) || 1, 1);
  const page = Math.min(Math.max(Number(nextPage) || 1, 1), totalPages);
  libraryState.currentPage = page;
  renderReader();
  await loadPageWindow(page);
}

async function changeFontScale(nextScale) {
  const book = getSelectedBook();
  if (!book || !book.supports_font_resize) {
    return;
  }
  const clamped = Math.min(Math.max(Number(nextScale.toFixed(2)), EPUB_FONT_MIN), EPUB_FONT_MAX);
  if (Math.abs(clamped - libraryState.fontScale) < 0.001) {
    return;
  }
  libraryState.fontScale = clamped;
  resetPageWindow();
  renderReader();
  await loadPageWindow(libraryState.currentPage, {force: true});
}

libraryUploadForm.addEventListener("submit", uploadBook);
librarySearchInput.addEventListener("input", () => {
  libraryState.search = librarySearchInput.value || "";
  renderLibraryBoard();
});
libraryPrevPageBtn.addEventListener("click", () => {
  void jumpToPage(libraryState.currentPage - 1);
});
libraryNextPageBtn.addEventListener("click", () => {
  void jumpToPage(libraryState.currentPage + 1);
});
libraryFontDecreaseBtn.addEventListener("click", () => {
  void changeFontScale(libraryState.fontScale - EPUB_FONT_STEP);
});
libraryFontIncreaseBtn.addEventListener("click", () => {
  void changeFontScale(libraryState.fontScale + EPUB_FONT_STEP);
});
libraryDeleteBookBtn.addEventListener("click", () => {
  if (libraryState.selectedBookId) {
    void deleteBook(libraryState.selectedBookId);
  }
});
libraryPageJumpBtn.addEventListener("click", () => {
  void jumpToPage(Number(libraryPageJumpInput.value || libraryState.currentPage));
});
libraryPageJumpInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    void jumpToPage(Number(libraryPageJumpInput.value || libraryState.currentPage));
  }
});

if (window.__readingTheme) {
  window.__readingTheme.initThemeToggle(libraryThemeToggleBtn, {onThemeChange: announceThemeChange});
}
if (window.__readingUserMenu) {
  window.__readingUserMenu.initUserMenu({button: libraryUserMenuBtn, panel: libraryUserMenuPanel});
}

libraryHelpBtn.addEventListener("click", openHelpModal);
libraryHelpModalClose.addEventListener("click", closeHelpModal);
libraryHelpModal.addEventListener("click", (event) => {
  const target = event.target;
  if (target instanceof HTMLElement && target.dataset.helpClose === "backdrop") {
    closeHelpModal();
  }
});
libraryHelpModalBody.addEventListener("click", (event) => {
  const target = event.target;
  if (target instanceof HTMLElement && target.closest("[data-help-retry='true']")) {
    void loadHelpManualContent(true);
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && !libraryHelpModal.hidden) {
    closeHelpModal();
    return;
  }
  if (event.key === "ArrowLeft" && !libraryReaderShell.hidden) {
    void jumpToPage(libraryState.currentPage - 1);
    return;
  }
  if (event.key === "ArrowRight" && !libraryReaderShell.hidden) {
    void jumpToPage(libraryState.currentPage + 1);
  }
});

loadBooks().catch((error) => {
  setStatus(error instanceof Error ? error.message : "图书馆加载失败");
  libraryBookList.innerHTML = `<p class="empty-text">${safeText(error instanceof Error ? error.message : "unknown error")}</p>`;
  libraryShelf.innerHTML = '<p class="empty-text">图书馆暂时不可用。</p>';
});
