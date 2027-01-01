"""Rule-based definition flashcard extractor (zero invented questions)."""
from __future__ import annotations

import re
from dataclasses import dataclass

from studyassistant.core.book_loader import ChapterData, split_sentences
from studyassistant.core.i18n import tr

_EN_DEF_RE = re.compile(
    r"^([A-Za-z][A-Za-z0-9\s\-]{2,45}?)\s+(?:is\s+defined\s+as|refers\s+to|is\s+a\s+|is\s+an\s+|is\s+the\s+)(.{15,})$",
    re.I,
)
_AR_DEF_RE = re.compile(
    r"^(?:يُعرَّف|يعرف|يُعرف)\s+(.{2,45}?)\s+(?:بأنه|بأنها|على\s+أنه|على\s+أنها)\s+(.{10,})$"
)


@dataclass
class Flashcard:
    question: str
    answer: str
    page: int


def extract_flashcards(chapter: ChapterData, max_cards: int = 20) -> list[Flashcard]:
    cards: list[Flashcard] = []
    seen: set[str] = set()
    raw_sents = [s for ln in chapter.text.splitlines() for s in split_sentences(ln)]
    for sent in raw_sents:
        m_en = _EN_DEF_RE.match(sent)
        if m_en:
            term = m_en.group(1).strip(" :-–—")
            key = term.lower()
            if key not in seen and len(term.split()) <= 6:
                seen.add(key)
                cards.append(Flashcard(
                    question=tr("ما المقصود بـ {v0}؟", v0=term),
                    answer=sent,
                    page=chapter.start_page,
                ))
        else:
            m_ar = _AR_DEF_RE.match(sent)
            if m_ar:
                term = m_ar.group(1).strip(" :-–—")
                if term not in seen and len(term.split()) <= 6:
                    seen.add(term)
                    cards.append(Flashcard(
                        question=tr("ما المقصود بـ {v0}؟", v0=term),
                        answer=sent,
                        page=chapter.start_page,
                    ))
        if len(cards) >= max_cards:
            break
    return cards
