"""Pure-Python book loader for PDF, EPUB, DOCX, and TXT files."""
from __future__ import annotations

import html
import re
import zipfile
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET

from studyassistant.core.i18n import tr

SUPPORTED_EXTENSIONS = {".pdf", ".epub", ".docx", ".txt"}

_CHAPTER_RE = re.compile(
    r"^\s*(?:chapter|unit|part|section|الفصل|الوحدة|الباب|الجزء)\s+[\divxlcdmIVXLCDM\u0660-\u0669]+(?:\s*[:.\-–—]\s*.*)?$",
    re.I,
)
_FIGURE_RE = re.compile(
    r"^\s*(?:fig(?:ure)?|chart|diagram|image|شكل|رسم|صورة)\s*[\d.\u0660-\u0669]+\s*[:.\-–—]\s*.+$",
    re.I,
)
_TABLE_CAPTION_RE = re.compile(
    r"^\s*(?:table|جدول)\s*[\d.\u0660-\u0669]+\s*[:.\-–—]\s*.+$",
    re.I,
)
_SUMMARY_HEAD_RE = re.compile(
    r"\b(?:summary|key\s+points|key\s+takeaways|takeaways|clinical\s+pearls|overview)\b|(?:الخلاصة|ملخص|أهم\s+النقاط|النقاط\s+الرئيسية)",
    re.I,
)
_SENT_SPLIT_RE = re.compile(r"(?<=[.!?؟])\s+")


@dataclass
class PageData:
    number: int  # 1-based page number
    text: str


@dataclass
class HeadingItem:
    title: str
    page: int
    body: str


@dataclass
class TableItem:
    title: str
    page: int
    headers: list[str]
    rows: list[list[str]]

    def spoken_rows(self) -> list[str]:
        out: list[str] = []
        for idx, row in enumerate(self.rows, start=1):
            parts = []
            for col_idx, cell in enumerate(row):
                val = cell.strip()
                if not val:
                    continue
                if col_idx < len(self.headers) and self.headers[col_idx].strip():
                    parts.append(f"{self.headers[col_idx].strip()}: {val}")
                else:
                    parts.append(val)
            if parts:
                out.append(tr("الصف {v0}: {v1}", v0=idx, v1="، ".join(parts)))
        return out


@dataclass
class FigureItem:
    caption: str
    page: int


@dataclass
class ChapterData:
    index: int  # 1-based
    title: str
    start_page: int
    end_page: int
    text: str
    headings: list[HeadingItem] = field(default_factory=list)
    tables: list[TableItem] = field(default_factory=list)
    figures: list[FigureItem] = field(default_factory=list)
    author_summary: str = ""


@dataclass
class BookData:
    title: str
    path: str
    file_type: str
    pages: list[PageData]
    chapters: list[ChapterData]

    @property
    def total_pages(self) -> int:
        return len(self.pages)

    @property
    def total_chapters(self) -> int:
        return len(self.chapters)


class _TextExtractorHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self._skip = False
        self._parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        if t in ("script", "style", "head"):
            self._skip = True
        elif t in ("p", "div", "br", "li", "h1", "h2", "h3", "h4", "tr"):
            self._parts.append("\n")
        elif t in ("td", "th"):
            self._parts.append(" | ")

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in ("script", "style", "head"):
            self._skip = False
        elif t in ("p", "div", "li", "h1", "h2", "h3", "h4", "tr"):
            self._parts.append("\n")

    def handle_data(self, data):
        if not self._skip:
            self._parts.append(data)

    def get_text(self) -> str:
        raw = html.unescape("".join(self._parts))
        lines = [re.sub(r"\s+", " ", ln).strip() for ln in raw.splitlines()]
        return "\n".join(ln for ln in lines if ln)


def _html_to_text(raw_html: str) -> str:
    parser = _TextExtractorHTML()
    parser.feed(raw_html)
    return parser.get_text()


def _looks_like_heading(line: str) -> bool:
    s = line.strip()
    if not s or len(s) > 85 or len(s) < 3:
        return False
    if _FIGURE_RE.match(s) or _TABLE_CAPTION_RE.match(s):
        return False
    if s.endswith((".", "،", ";", "؟", "?")):
        return False
    words = s.split()
    if len(words) > 10:
        return False
    if _CHAPTER_RE.match(s) or _SUMMARY_HEAD_RE.search(s):
        return True
    if re.match(r"^\d+(?:\.\d+)*\s+[A-Za-z\u0600-\u06FF]", s):
        return True
    if s.isupper() and any(ch.isalpha() for ch in s):
        return True
    return False


def _extract_tables_from_text(lines: list[tuple[int, str]]) -> list[TableItem]:
    tables: list[TableItem] = []
    i = 0
    while i < len(lines):
        page_num, ln = lines[i]
        if "|" in ln and ln.count("|") >= 1:
            block_rows: list[list[str]] = []
            start_page = page_num
            caption = tr("جدول صفحة {v0}", v0=start_page)
            if i > 0 and _TABLE_CAPTION_RE.match(lines[i - 1][1]):
                caption = lines[i - 1][1].strip()
            while i < len(lines) and "|" in lines[i][1]:
                cells = [c.strip() for c in lines[i][1].split("|")]
                while cells and not cells[0]:
                    cells.pop(0)
                while cells and not cells[-1]:
                    cells.pop()
                if cells:
                    block_rows.append(cells)
                i += 1
            if len(block_rows) >= 2:
                tables.append(TableItem(
                    title=caption,
                    page=start_page,
                    headers=block_rows[0],
                    rows=block_rows[1:],
                ))
            continue
        i += 1
    return tables


def _build_chapter(index: int, title: str, pages: list[PageData]) -> ChapterData:
    start_p = pages[0].number if pages else 1
    end_p = pages[-1].number if pages else start_p
    all_lines: list[tuple[int, str]] = []
    for pg in pages:
        for ln in pg.text.splitlines():
            clean = ln.strip()
            if clean:
                all_lines.append((pg.number, clean))

    figures: list[FigureItem] = []
    headings: list[HeadingItem] = []
    author_summary_parts: list[str] = []

    cur_head: str | None = None
    cur_head_page = start_p
    cur_body: list[str] = []
    in_summary = False

    def flush_heading():
        nonlocal cur_head, cur_body, in_summary
        if cur_head is not None:
            body_text = "\n".join(cur_body).strip()
            if body_text:
                headings.append(HeadingItem(title=cur_head, page=cur_head_page, body=body_text))
                if in_summary:
                    author_summary_parts.append(body_text)
        cur_head = None
        cur_body = []
        in_summary = False

    for page_num, ln in all_lines:
        if _FIGURE_RE.match(ln):
            figures.append(FigureItem(caption=ln, page=page_num))
            continue
        if _looks_like_heading(ln) and not _CHAPTER_RE.match(ln):
            flush_heading()
            cur_head = ln
            cur_head_page = page_num
            in_summary = bool(_SUMMARY_HEAD_RE.search(ln))
            continue
        if cur_head is None:
            cur_head = title
            cur_head_page = page_num
        cur_body.append(ln)
    flush_heading()

    tables = _extract_tables_from_text(all_lines)
    full_text = "\n\n".join(pg.text.strip() for pg in pages if pg.text.strip())
    return ChapterData(
        index=index,
        title=title,
        start_page=start_p,
        end_page=end_p,
        text=full_text,
        headings=headings,
        tables=tables,
        figures=figures,
        author_summary="\n".join(author_summary_parts).strip(),
    )


def _split_pages_into_chapters(pages: list[PageData], toc: list[tuple[str, int]] | None = None) -> list[ChapterData]:
    if not pages:
        return []
    total = len(pages)

    # 1. Explicit TOC from PDF / EPUB
    if toc:
        cleaned = []
        seen_pages: set[int] = set()
        for t, pnum in toc:
            if 1 <= pnum <= total and pnum not in seen_pages and t.strip():
                seen_pages.add(pnum)
                cleaned.append((t.strip(), pnum))
        cleaned.sort(key=lambda item: item[1])
        if cleaned:
            chapters: list[ChapterData] = []
            for idx, (t, start_p) in enumerate(cleaned):
                end_p = cleaned[idx + 1][1] - 1 if idx + 1 < len(cleaned) else total
                end_p = max(start_p, end_p)
                slice_pages = pages[start_p - 1 : end_p]
                chapters.append(_build_chapter(idx + 1, t, slice_pages))
            return chapters

    # 2. Explicit Chapter / Unit headings inside text (works even when 2 chapters share a page)
    sections: list[tuple[str, list[PageData]]] = []
    cur_title: str | None = None
    cur_pages: dict[int, list[str]] = {}
    found_any_ch = False
    for pg in pages:
        for ln in pg.text.splitlines():
            clean = ln.strip()
            if _CHAPTER_RE.match(clean):
                found_any_ch = True
                if cur_title is not None:
                    sections.append((
                        cur_title,
                        [PageData(number=pn, text="\n".join(lns)) for pn, lns in sorted(cur_pages.items())],
                    ))
                cur_title = clean
                cur_pages = {pg.number: [clean]}
                continue
            if cur_title is not None:
                cur_pages.setdefault(pg.number, []).append(ln)
    if cur_title is not None:
        sections.append((
            cur_title,
            [PageData(number=pn, text="\n".join(lns)) for pn, lns in sorted(cur_pages.items())],
        ))
    if found_any_ch and sections:
        return [_build_chapter(idx + 1, t, sp) for idx, (t, sp) in enumerate(sections)]

    # 3. Organized with headings only (no chapters) -> treat whole book as 1 chapter
    has_headings = any(
        _looks_like_heading(ln)
        for pg in pages
        for ln in pg.text.splitlines()
        if not _CHAPTER_RE.match(ln.strip())
    )
    if has_headings or total <= 25:
        return [_build_chapter(1, tr("الكتاب كاملاً"), pages)]

    # 4. Raw unstructured long text -> clean 20-page sections
    chunk = 20
    chapters = []
    for idx, start in enumerate(range(0, total, chunk), start=1):
        sub = pages[start : start + chunk]
        title = tr("القسم {v0} (ص {v1} إلى {v2})", v0=idx, v1=sub[0].number, v2=sub[-1].number)
        chapters.append(_build_chapter(idx, title, sub))
    return chapters


def _read_txt(path: Path) -> tuple[str, list[PageData], list[tuple[str, int]]]:
    text = ""
    for enc in ("utf-8-sig", "utf-8", "cp1256", "cp1252", "latin-1"):
        try:
            text = path.read_text(encoding=enc)
            break
        except UnicodeDecodeError:
            continue
    if "\f" in text:
        raw_pages = text.split("\f")
    else:
        paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        raw_pages = []
        buf: list[str] = []
        char_count = 0
        for p in paras:
            buf.append(p)
            char_count += len(p)
            if char_count >= 1800:
                raw_pages.append("\n\n".join(buf))
                buf = []
                char_count = 0
        if buf:
            raw_pages.append("\n\n".join(buf))
    pages = [PageData(number=i + 1, text=t.strip()) for i, t in enumerate(raw_pages) if t.strip()]
    if not pages:
        pages = [PageData(number=1, text=text.strip())]
    return path.stem, pages, []


def _read_docx(path: Path) -> tuple[str, list[PageData], list[tuple[str, int]]]:
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    lines: list[str] = []
    with zipfile.ZipFile(path, "r") as zf:
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    body = root.find("w:body", ns)
    if body is not None:
        for child in body:
            tag = child.tag.split("}")[-1]
            if tag == "p":
                txt = "".join(t.text or "" for t in child.findall(".//w:t", ns)).strip()
                if txt:
                    lines.append(txt)
            elif tag == "tbl":
                for tr_el in child.findall("w:tr", ns):
                    cells = []
                    for tc_el in tr_el.findall("w:tc", ns):
                        c_txt = " ".join(
                            "".join(t.text or "" for t in p.findall(".//w:t", ns)).strip()
                            for p in tc_el.findall("w:p", ns)
                        ).strip()
                        cells.append(c_txt)
                    if any(cells):
                        lines.append(" | ".join(cells))
    joined = "\n\n".join(lines)
    pages = [PageData(number=1, text=joined)] if len(joined) <= 2400 else _read_text_into_pages(joined)
    return path.stem, pages, []


def _read_text_into_pages(text: str, page_chars: int = 2000) -> list[PageData]:
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    pages: list[PageData] = []
    buf: list[str] = []
    size = 0
    for p in paras:
        buf.append(p)
        size += len(p)
        if size >= page_chars:
            pages.append(PageData(number=len(pages) + 1, text="\n\n".join(buf)))
            buf = []
            size = 0
    if buf:
        pages.append(PageData(number=len(pages) + 1, text="\n\n".join(buf)))
    return pages or [PageData(number=1, text=text.strip())]


def _read_epub(path: Path) -> tuple[str, list[PageData], list[tuple[str, int]]]:
    pages: list[PageData] = []
    toc: list[tuple[str, int]] = []
    title = path.stem
    with zipfile.ZipFile(path, "r") as zf:
        names = set(zf.namelist())
        opf_path = ""
        if "META-INF/container.xml" in names:
            c_root = ET.fromstring(zf.read("META-INF/container.xml"))
            rf = c_root.find(".//{*}rootfile")
            if rf is not None:
                opf_path = rf.attrib.get("full-path", "")
        html_files: list[str] = []
        if opf_path and opf_path in names:
            opf_dir = str(Path(opf_path).parent)
            if opf_dir == ".":
                opf_dir = ""
            opf_root = ET.fromstring(zf.read(opf_path))
            title_el = opf_root.find(".//{*}title")
            if title_el is not None and title_el.text:
                title = title_el.text.strip()
            manifest: dict[str, str] = {}
            for item in opf_root.findall(".//{*}manifest/{*}item"):
                item_id = item.attrib.get("id", "")
                href = item.attrib.get("href", "")
                full = f"{opf_dir}/{href}".lstrip("/") if opf_dir else href
                manifest[item_id] = full
            for ref in opf_root.findall(".//{*}spine/{*}itemref"):
                target = manifest.get(ref.attrib.get("idref", ""), "")
                if target in names:
                    html_files.append(target)
        if not html_files:
            html_files = sorted(n for n in names if n.lower().endswith((".xhtml", ".html", ".htm")))

        for file_name in html_files:
            raw = zf.read(file_name).decode("utf-8", errors="replace")
            txt = _html_to_text(raw)
            if len(txt) < 10:
                continue
            page_num = len(pages) + 1
            first_line = txt.splitlines()[0].strip() if txt.splitlines() else f"Section {page_num}"
            toc.append((first_line[:75], page_num))
            pages.append(PageData(number=page_num, text=txt))
    return title, pages or [PageData(number=1, text="")], toc


def _read_pdf(path: Path) -> tuple[str, list[PageData], list[tuple[str, int]]]:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    title = path.stem
    if reader.metadata and reader.metadata.title:
        meta_t = str(reader.metadata.title).strip()
        if meta_t:
            title = meta_t
    pages = [
        PageData(number=i + 1, text=(pg.extract_text() or "").strip())
        for i, pg in enumerate(reader.pages)
    ]
    toc: list[tuple[str, int]] = []
    try:
        outline = reader.outline
        for item in outline or []:
            if isinstance(item, list):
                continue
            it_title = str(getattr(item, "title", "") or "").strip()
            if it_title:
                pnum = reader.get_destination_page_number(item) + 1
                toc.append((it_title, pnum))
    except Exception:
        toc = []
    return title, pages, toc


def load_book(file_path: str | Path) -> BookData:
    path = Path(file_path)
    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(tr("صيغة الملف غير مدعومة. الصيغ المدعومة: PDF, EPUB, DOCX, TXT."))
    if not path.is_file():
        raise FileNotFoundError(tr("تعذّر العثور على الملف المحدد."))

    if ext == ".pdf":
        title, pages, toc = _read_pdf(path)
    elif ext == ".epub":
        title, pages, toc = _read_epub(path)
    elif ext == ".docx":
        title, pages, toc = _read_docx(path)
    else:
        title, pages, toc = _read_txt(path)

    chapters = _split_pages_into_chapters(pages, toc=toc or None)
    return BookData(
        title=title,
        path=str(path),
        file_type=ext.lstrip(".").upper(),
        pages=pages,
        chapters=chapters,
    )


def split_sentences(text: str) -> list[str]:
    clean = re.sub(r"\s+", " ", text or "").strip()
    if not clean:
        return []
    return [s.strip() for s in _SENT_SPLIT_RE.split(clean) if len(s.strip()) >= 12]
