const libraryStatus = document.getElementById("library-request-status");
const libraryStagePanel = document.getElementById("library-stage-panel");
const libraryThemeToggleBtn = document.getElementById("library-theme-toggle-btn");
const libraryUserMenuBtn = document.getElementById("library-user-menu-btn");
const libraryUserMenuPanel = document.getElementById("library-user-menu-panel");

const libraryHelpBtn = document.getElementById("library-help-btn");
const libraryHelpModal = document.getElementById("library-help-modal");
const libraryHelpModalBody = document.getElementById("library-help-modal-body");
const libraryHelpModalClose = document.getElementById("library-help-modal-close");

const libraryTotalCount = document.getElementById("library-total-count");
const libraryEpubCount = document.getElementById("library-epub-count");
const libraryPdfCount = document.getElementById("library-pdf-count");
const libraryActiveFilter = document.getElementById("library-active-filter");
const librarySelectedSummary = document.getElementById("library-selected-summary");

const libraryShelfView = document.getElementById("library-shelf-view");
const librarySelectionToggleBtn = document.getElementById("library-selection-toggle-btn");
const libraryBatchDeleteBtn = document.getElementById("library-batch-delete-btn");
const libraryWindowSummary = document.getElementById("library-window-summary");
const libraryShelf = document.getElementById("library-shelf");
const libraryUploadFileInput = document.getElementById("library-upload-file");

const libraryReaderShell = document.getElementById("library-reader-shell");
const libraryBackToShelfBtn = document.getElementById("library-back-to-shelf-btn");
const libraryReaderFormat = document.getElementById("library-reader-format");
const libraryReaderTitle = document.getElementById("library-reader-title");
const libraryReaderMeta = document.getElementById("library-reader-meta");
const libraryCurrentPage = document.getElementById("library-current-page");
const libraryPageCounter = document.getElementById("library-page-counter");
const libraryReaderHint = document.getElementById("library-reader-hint");
const libraryReaderWindowRange = document.getElementById("library-reader-window-range");
const libraryPrevPageBtn = document.getElementById("library-prev-page-btn");
const libraryNextPageBtn = document.getElementById("library-next-page-btn");
const libraryPrevPageFooterBtn = document.getElementById("library-prev-page-footer-btn");
const libraryNextPageFooterBtn = document.getElementById("library-next-page-footer-btn");
const libraryFontDecreaseBtn = document.getElementById("library-font-decrease-btn");
const libraryFontIncreaseBtn = document.getElementById("library-font-increase-btn");
const libraryFontScaleLabel = document.getElementById("library-font-scale-label");
const libraryDeleteBookBtn = document.getElementById("library-delete-book-btn");
const libraryPageJumpInput = document.getElementById("library-page-jump-input");
const libraryPageJumpBtn = document.getElementById("library-page-jump-btn");

const HELP_MANUAL_ENDPOINT = "/help/user-manual";
const LIBRARY_BOOKS_ENDPOINT = "/library/books";
const LIBRARY_READING_STATE_ENDPOINT_SUFFIX = "/reading-state";
const LIBRARY_BATCH_DELETE_ENDPOINT = "/library/books/batch-delete";
const LIBRARY_WINDOW_SIZE = 10;
const DEFAULT_TIMEOUT_MS = 30000;
const STATUS_NOTICE_MS = 2400;
const FONT_STEP = 0.1;
const FONT_MIN = 0.8;
const FONT_MAX = 1.8;
const PAGE_BASE_FONT_SIZE = 22;

const libraryState = {
  books: [],
  selectedBookId: "",
  selectedBook: null,
  currentPage: 1,
  fontScale: 1,
  cachedStartPage: 0,
  cachedEndPage: 0,
  pagesByNumber: new Map(),
  isSelectionMode: false,
  selectedBookIds: new Set(),
  helpLoaded: false,
  helpPromise: null,
  activeWindowRequestId: 0,
};

let persistedStatusText = libraryStatus.textContent || "就绪";
let statusTimer = null;
let shelfResizeRafId = 0;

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

function clampFontScale(value) {
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) {
    return 1;
  }
  return Math.min(Math.max(Number(numeric.toFixed(2)), FONT_MIN), FONT_MAX);
}

function getBookTitle(book) {
  return safeText(book?.title, safeText(book?.filename, "未命名图书"));
}

function getBookMeta(book) {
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

function getSelectedBook() {
  if (libraryState.selectedBook) {
    return libraryState.selectedBook;
  }
  return libraryState.books.find((book) => book.id === libraryState.selectedBookId) || null;
}

function mergeBookIntoState(book) {
  if (!book || !book.id) {
    return null;
  }
  const existingIndex = libraryState.books.findIndex((item) => item.id === book.id);
  if (existingIndex >= 0) {
    libraryState.books.splice(existingIndex, 1, {...libraryState.books[existingIndex], ...book});
  } else {
    libraryState.books.unshift(book);
  }
  if (libraryState.selectedBookId === book.id) {
    libraryState.selectedBook = {...(libraryState.selectedBook || {}), ...book};
  }
  return libraryState.books.find((item) => item.id === book.id) || null;
}

function setSelectedBook(book) {
  if (!book) {
    libraryState.selectedBookId = "";
    libraryState.selectedBook = null;
    return;
  }
  libraryState.selectedBookId = book.id;
  libraryState.selectedBook = {...book};
}

function resetPageWindow() {
  libraryState.pagesByNumber = new Map();
  libraryState.cachedStartPage = 0;
  libraryState.cachedEndPage = 0;
}

async function fetchWithTimeout(path, options = {}, timeoutMs = DEFAULT_TIMEOUT_MS) {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(path, {...options, signal: controller.signal});
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new Error(`请求超时（${Math.floor(timeoutMs / 1000)} 秒）`);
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

function updateSidebarMetrics() {
  const epubCount = libraryState.books.filter((book) => normalizeFormat(book.format) === "epub").length;
  const pdfCount = libraryState.books.filter((book) => normalizeFormat(book.format) === "pdf").length;
  libraryTotalCount.textContent = String(libraryState.books.length);
  libraryEpubCount.textContent = String(epubCount);
  libraryPdfCount.textContent = String(pdfCount);
}

function updateSelectionControls() {
  const count = libraryState.selectedBookIds.size;
  librarySelectionToggleBtn.textContent = libraryState.isSelectionMode ? "退出多选" : "多选删除";
  libraryBatchDeleteBtn.hidden = !libraryState.isSelectionMode;
  libraryBatchDeleteBtn.disabled = count === 0;
  libraryBatchDeleteBtn.textContent = `删除已选（${count}）`;
}

function updateModeVisibility() {
  const isReading = Boolean(libraryState.selectedBookId && getSelectedBook());
  libraryShelfView.hidden = isReading;
  libraryReaderShell.hidden = !isReading;
  libraryStagePanel.classList.toggle("is-reading", isReading);
  librarySelectedSummary.textContent = isReading
    ? `正在阅读：${getBookTitle(getSelectedBook())}`
    : libraryState.isSelectionMode
      ? `已选择 ${libraryState.selectedBookIds.size} 本图书`
      : "尚未打开图书";
}

function getShelfRowCapacity() {
  // 统一固定书脊宽度，按容器宽度动态计算“每层可放几本”，保持书架层次稳定。
  const shelfWidth = Math.max(
    Number(libraryShelf.clientWidth) || 0,
    Number(libraryShelf.parentElement?.clientWidth) || 0,
    Number(window.innerWidth) || 0,
  );
  const minPerRow = shelfWidth >= 700 ? 4 : 3;
  const maxPerRow = 9;
  const estimated = Math.floor((Math.max(shelfWidth - 28, 0) + 12) / 104);
  if (!Number.isFinite(estimated) || estimated <= 0) {
    return minPerRow;
  }
  return Math.max(minPerRow, Math.min(maxPerRow, estimated));
}

function createBookSpineButton(book) {
  const spineButton = document.createElement("button");
  spineButton.type = "button";
  spineButton.className = "library-book-spine";
  if (libraryState.isSelectionMode) {
    spineButton.classList.add("is-selecting");
  }
  if (libraryState.selectedBookIds.has(book.id)) {
    spineButton.classList.add("is-selected");
  }
  if (libraryState.selectedBookId === book.id && !libraryState.isSelectionMode) {
    spineButton.classList.add("is-reading-now");
  }

  const title = document.createElement("span");
  title.className = "library-book-spine-title";
  title.textContent = getBookTitle(book);

  const meta = document.createElement("span");
  meta.className = "library-book-progress";
  meta.textContent = formatLabel(book.format);

  spineButton.append(title, meta);
  spineButton.addEventListener("click", () => {
    if (libraryState.isSelectionMode) {
      if (libraryState.selectedBookIds.has(book.id)) {
        libraryState.selectedBookIds.delete(book.id);
      } else {
        libraryState.selectedBookIds.add(book.id);
      }
      updateSelectionControls();
      renderShelf();
      return;
    }
    void openBook(book.id);
  });
  return spineButton;
}

function createAddBookSpineButton() {
  const addBookSpine = document.createElement("button");
  addBookSpine.type = "button";
  addBookSpine.className = "library-book-spine library-book-spine-add";
  addBookSpine.setAttribute("aria-label", "添加图书");

  const plus = document.createElement("span");
  plus.className = "library-book-spine-plus";
  plus.textContent = "+";

  const label = document.createElement("span");
  label.className = "library-book-progress";
  label.textContent = "添加";

  addBookSpine.append(plus, label);
  addBookSpine.addEventListener("click", () => {
    libraryUploadFileInput.click();
  });
  return addBookSpine;
}

function renderShelfRows(spineButtons) {
  const rowCapacity = Math.max(getShelfRowCapacity(), 1);
  for (let index = 0; index < spineButtons.length; index += rowCapacity) {
    const row = document.createElement("div");
    row.className = "library-shelf-row";
    const deck = document.createElement("div");
    deck.className = "library-shelf-deck";
    spineButtons.slice(index, index + rowCapacity).forEach((button) => {
      deck.appendChild(button);
    });
    row.appendChild(deck);
    libraryShelf.appendChild(row);
  }
}

function renderShelf() {
  libraryShelf.innerHTML = "";
  if (libraryState.books.length === 0) {
    const emptyText = document.createElement("p");
    emptyText.className = "empty-text library-shelf-empty-text";
    emptyText.textContent = "书架还是空的。先添加一本图书开始阅读。";
    libraryShelf.appendChild(emptyText);
  }

  const spineButtons = libraryState.books.map((book) => createBookSpineButton(book));
  spineButtons.push(createAddBookSpineButton());
  renderShelfRows(spineButtons);
}

function applyReaderFontScale() {
  libraryCurrentPage.style.fontSize = `${(PAGE_BASE_FONT_SIZE * libraryState.fontScale).toFixed(2)}px`;
}

function renderReaderContent(pageRecord) {
  libraryCurrentPage.innerHTML = "";
  if (!pageRecord) {
    libraryCurrentPage.innerHTML = '<p class="library-page-state">正在加载当前页...</p>';
    return;
  }
  const content = safeText(pageRecord.content, "");
  if (!content) {
    libraryCurrentPage.innerHTML = '<p class="library-page-state">这一页没有可显示的文本内容。</p>';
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
  applyReaderFontScale();
}

function renderReaderChrome(book) {
  if (!book) {
    return;
  }
  const totalPages = Math.max(Number(book.total_pages) || 1, 1);
  libraryReaderFormat.textContent = book.supports_font_resize
    ? "EPUB · 支持重排"
    : `${formatLabel(book.format)} · 固定分页`;
  libraryReaderTitle.textContent = getBookTitle(book);
  libraryReaderMeta.textContent = getBookMeta(book);
  libraryPageCounter.textContent = `第 ${libraryState.currentPage} 页 / 共 ${totalPages} 页`;
  libraryPageJumpInput.max = String(totalPages);
  libraryPageJumpInput.value = String(libraryState.currentPage);
  libraryPrevPageBtn.disabled = libraryState.currentPage <= 1;
  libraryNextPageBtn.disabled = libraryState.currentPage >= totalPages;
  libraryPrevPageFooterBtn.disabled = libraryPrevPageBtn.disabled;
  libraryNextPageFooterBtn.disabled = libraryNextPageBtn.disabled;
  libraryFontScaleLabel.textContent = `${Math.round(libraryState.fontScale * 100)}%`;
  libraryFontDecreaseBtn.disabled = libraryState.fontScale <= FONT_MIN;
  libraryFontIncreaseBtn.disabled = libraryState.fontScale >= FONT_MAX;
}

function renderReaderWindowMeta(book) {
  libraryReaderWindowRange.textContent = `已缓存第 ${libraryState.cachedStartPage}-${libraryState.cachedEndPage} 页`;
  libraryWindowSummary.textContent = `${formatLabel(book.format)} · 当前窗口 ${libraryState.cachedStartPage}-${libraryState.cachedEndPage} 页`;
  libraryReaderHint.textContent = book.supports_font_resize
    ? `字号 ${Math.round(libraryState.fontScale * 100)}% · 按窗口取页`
    : "固定分页 · 按窗口取页";
}

function renderReader() {
  const book = getSelectedBook();
  if (!book) {
    return;
  }
  renderReaderChrome(book);
  renderReaderWindowMeta(book);
  renderReaderContent(libraryState.pagesByNumber.get(libraryState.currentPage) || null);
}

function renderAll() {
  updateSidebarMetrics();
  updateSelectionControls();
  updateModeVisibility();
  renderShelf();
  renderReader();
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
  if (libraryState.selectedBookId && !libraryState.books.some((book) => book.id === libraryState.selectedBookId)) {
    libraryState.selectedBookId = "";
    libraryState.selectedBook = null;
    resetPageWindow();
  }
  libraryActiveFilter.textContent = `已加载 ${libraryState.books.length} 本图书`;
  renderAll();
  setStatus("就绪");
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
  return mergeBookIntoState(book);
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

async function loadPageWindow(page, {force = false} = {}) {
  const book = getSelectedBook();
  if (!book) {
    return;
  }
  if (!force && !shouldRefreshWindow(page)) {
    renderReader();
    await persistReadingState(page);
    return;
  }

  const requestId = libraryState.activeWindowRequestId + 1;
  libraryState.activeWindowRequestId = requestId;
  libraryReaderHint.textContent = "正在按窗口读取页内容...";
  renderReaderContent(null);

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

  const mergedBook = mergeBookIntoState({
    ...(payload.book || {}),
    total_pages: payload.total_pages,
  });
  if (mergedBook) {
    setSelectedBook(mergedBook);
  }

  libraryState.currentPage = Number(payload.current_page || page);
  libraryState.cachedStartPage = Number(payload.start_page || libraryState.currentPage);
  libraryState.cachedEndPage = Number(payload.end_page || libraryState.currentPage);
  libraryState.pagesByNumber = new Map();
  (payload.pages || []).forEach((item) => {
    libraryState.pagesByNumber.set(Number(item.page_number), item);
  });
  renderAll();
}

async function persistReadingState(page) {
  const book = getSelectedBook();
  if (!book) {
    return;
  }
  try {
    const response = await fetchWithTimeout(
      `${LIBRARY_BOOKS_ENDPOINT}/${encodeURIComponent(book.id)}${LIBRARY_READING_STATE_ENDPOINT_SUFFIX}`,
      {
        method: "PUT",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({
          current_page: page,
          font_scale: libraryState.fontScale,
        }),
      },
      15000,
    );
    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }
    if (!response.ok) {
      throw new Error("保存阅读进度失败");
    }
    const payload = await response.json();
    const merged = mergeBookIntoState(payload.book || payload);
    if (merged && libraryState.selectedBookId === merged.id) {
      setSelectedBook(merged);
    }
  } catch (error) {
    console.warn("persist reading state failed:", error);
  }
}

async function openBook(bookId) {
  libraryState.isSelectionMode = false;
  libraryState.selectedBookIds.clear();
  const localBook = libraryState.books.find((item) => item.id === bookId) || null;
  libraryState.selectedBookId = bookId;
  libraryState.selectedBook = localBook ? {...localBook} : null;
  libraryState.currentPage = Math.max(Number(localBook?.current_page) || 1, 1);
  libraryState.fontScale = clampFontScale(Number(localBook?.font_scale || 1));
  resetPageWindow();
  renderAll();

  setStatus("正在打开图书...", false);
  const book = await loadBookMetadata(bookId);
  if (!book) {
    return;
  }
  setSelectedBook(book);
  libraryState.currentPage = Math.max(Number(book.current_page) || libraryState.currentPage, 1);
  libraryState.fontScale = clampFontScale(Number(book.font_scale || libraryState.fontScale || 1));
  await loadPageWindow(libraryState.currentPage, {force: true});
  setStatus("就绪");
}

function closeReader() {
  libraryState.selectedBookId = "";
  libraryState.selectedBook = null;
  libraryState.currentPage = 1;
  resetPageWindow();
  renderAll();
}

async function uploadBook(file) {
  if (!file) {
    showTemporaryStatus("请先选择 EPUB 或 PDF 文件");
    return;
  }
  const formData = new FormData();
  formData.append("file", file);
  setStatus("正在上传图书...", false);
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
    const savedBook = mergeBookIntoState(payload.book || payload);
    libraryActiveFilter.textContent = `已加载 ${libraryState.books.length} 本图书`;
    renderAll();
    showTemporaryStatus(`已添加图书：${getBookTitle(savedBook)}`);
    setStatus("就绪");
  } catch (error) {
    showTemporaryStatus(error instanceof Error ? error.message : "上传失败");
    setStatus("就绪");
  }
}

async function deleteBooksByIds(bookIds) {
  const deduplicated = Array.from(new Set(bookIds.map((item) => String(item || "").trim()).filter(Boolean)));
  if (deduplicated.length === 0) {
    return;
  }
  setStatus("正在删除图书...", false);
  try {
    const response = await fetchWithTimeout(LIBRARY_BATCH_DELETE_ENDPOINT, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({book_ids: deduplicated}),
    });
    if (response.status === 401) {
      window.location.href = "/login";
      return;
    }
    if (!response.ok) {
      throw new Error(await response.text());
    }
    const payload = await response.json();
    const deletedBookIds = Array.isArray(payload.deleted_book_ids) ? payload.deleted_book_ids : [];
    if (deletedBookIds.length === 0) {
      showTemporaryStatus("没有可删除的图书");
      setStatus("就绪");
      return;
    }
    libraryState.books = libraryState.books.filter((book) => !deletedBookIds.includes(book.id));
    deletedBookIds.forEach((bookId) => libraryState.selectedBookIds.delete(bookId));
    if (libraryState.selectedBookId && deletedBookIds.includes(libraryState.selectedBookId)) {
      libraryState.selectedBookId = "";
      libraryState.selectedBook = null;
      resetPageWindow();
    }
    if (libraryState.isSelectionMode && libraryState.selectedBookIds.size === 0) {
      libraryState.isSelectionMode = false;
    }
    libraryActiveFilter.textContent = `已加载 ${libraryState.books.length} 本图书`;
    renderAll();
    showTemporaryStatus(`已删除 ${deletedBookIds.length} 本图书`);
    setStatus("就绪");
  } catch (error) {
    showTemporaryStatus(error instanceof Error ? error.message : "删除失败");
    setStatus("就绪");
  }
}

async function deleteCurrentBook() {
  const book = getSelectedBook();
  if (!book) {
    return;
  }
  if (!window.confirm(`要从书架删除《${getBookTitle(book)}》吗？`)) {
    return;
  }
  await deleteBooksByIds([book.id]);
}

async function deleteSelectedBooks() {
  const selectedIds = Array.from(libraryState.selectedBookIds);
  if (selectedIds.length === 0) {
    return;
  }
  if (!window.confirm(`要删除已选的 ${selectedIds.length} 本图书吗？`)) {
    return;
  }
  await deleteBooksByIds(selectedIds);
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

async function changeFontScale(delta) {
  const book = getSelectedBook();
  if (!book) {
    return;
  }
  const next = clampFontScale(libraryState.fontScale + delta);
  if (Math.abs(next - libraryState.fontScale) < 0.001) {
    return;
  }
  libraryState.fontScale = next;
  if (book.supports_font_resize) {
    resetPageWindow();
    renderReader();
    await loadPageWindow(libraryState.currentPage, {force: true});
    return;
  }
  renderReader();
  await persistReadingState(libraryState.currentPage);
}

function toggleSelectionMode() {
  libraryState.isSelectionMode = !libraryState.isSelectionMode;
  if (!libraryState.isSelectionMode) {
    libraryState.selectedBookIds.clear();
  }
  renderAll();
}

librarySelectionToggleBtn.addEventListener("click", toggleSelectionMode);
libraryBatchDeleteBtn.addEventListener("click", () => {
  void deleteSelectedBooks();
});
libraryUploadFileInput.addEventListener("change", () => {
  const file = libraryUploadFileInput.files && libraryUploadFileInput.files[0];
  void uploadBook(file);
  libraryUploadFileInput.value = "";
});

libraryBackToShelfBtn.addEventListener("click", closeReader);
libraryPrevPageBtn.addEventListener("click", () => {
  void jumpToPage(libraryState.currentPage - 1);
});
libraryNextPageBtn.addEventListener("click", () => {
  void jumpToPage(libraryState.currentPage + 1);
});
libraryPrevPageFooterBtn.addEventListener("click", () => {
  void jumpToPage(libraryState.currentPage - 1);
});
libraryNextPageFooterBtn.addEventListener("click", () => {
  void jumpToPage(libraryState.currentPage + 1);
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
libraryFontDecreaseBtn.addEventListener("click", () => {
  void changeFontScale(-FONT_STEP);
});
libraryFontIncreaseBtn.addEventListener("click", () => {
  void changeFontScale(FONT_STEP);
});
libraryDeleteBookBtn.addEventListener("click", () => {
  void deleteCurrentBook();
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
  if (libraryReaderShell.hidden) {
    return;
  }
  if (event.key === "ArrowLeft") {
    void jumpToPage(libraryState.currentPage - 1);
  } else if (event.key === "ArrowRight") {
    void jumpToPage(libraryState.currentPage + 1);
  }
});

window.addEventListener("resize", () => {
  if (libraryShelfView.hidden) {
    return;
  }
  // 使用 rAF 合并高频 resize，避免拖拽窗口时反复重排。
  if (shelfResizeRafId) {
    window.cancelAnimationFrame(shelfResizeRafId);
  }
  shelfResizeRafId = window.requestAnimationFrame(() => {
    shelfResizeRafId = 0;
    renderShelf();
  });
});

loadBooks().catch((error) => {
  setStatus(error instanceof Error ? error.message : "图书馆加载失败");
  libraryShelf.innerHTML = `<p class="empty-text">${safeText(error instanceof Error ? error.message : "unknown error")}</p>`;
});
