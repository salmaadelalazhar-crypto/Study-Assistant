"""Instant full-book keyword search with Arabic normalization."""
from __future__ import annotations

from dataclasses import dataclass

from studyassistant.core.book_loader import BookData
from studyassistant.core.summarizer import normalize_token


@dataclass
class SearchHit:
    chapter_index: int  # 0-based
    chapter_title: str
    page_number: int  # 1-based
    heading_title: str
    snippet: str


def search_book(book: BookData, query: str, max_hits: int = 40) -> list[SearchHit]:
    q_raw = (query or "").strip()
    if not q_raw:
        return []
    q_norm = normalize_token(q_raw)
    hits: list[SearchHit] = []

    for ch_idx, ch in enumerate(book.chapters):
        for pg in book.pages[ch.start_page - 1 : ch.end_page]:
            heading_for_page = ""
            for h in ch.headings:
                if h.page <= pg.number:
                    heading_for_page = h.title
                else:
                    break
            for ln in pg.text.splitlines():
                clean = ln.strip()
                if not clean:
                    continue
                if q_norm in normalize_token(clean):
                    snippet = clean if len(clean) <= 140 else clean[:137] + "..."
                    hits.append(SearchHit(
                        chapter_index=ch_idx,
                        chapter_title=ch.title,
                        page_number=pg.number,
                        heading_title=heading_for_page or ch.title,
                        snippet=snippet,
                    ))
                    if len(hits) >= max_hits:
                        return hits
    return hits
