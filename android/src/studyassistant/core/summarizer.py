"""Pure-Python deterministic extractive highlighter (TF-IDF + TextRank)."""
from __future__ import annotations

import math
import re
from collections import Counter

from studyassistant.core.book_loader import BookData, ChapterData, split_sentences
from studyassistant.core.i18n import is_arabic, tr

_TOKEN_RE = re.compile(r"[A-Za-z\u0600-\u06FF][A-Za-z0-9\u0600-\u06FF\-]*")
_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670]")

_STOPWORDS = {
    # English
    "the", "and", "for", "that", "this", "with", "from", "are", "was", "were", "have", "has", "had",
    "not", "but", "you", "your", "can", "will", "into", "than", "then", "them", "they", "their", "there",
    "been", "being", "which", "when", "where", "while", "also", "more", "most", "such", "other", "some",
    "only", "about", "after", "before", "between", "through", "during", "using", "used", "may", "might",
    "figure", "table", "chapter", "page", "section", "example", "patient", "patients",
    # Arabic
    "في", "من", "على", "إلى", "الى", "عن", "مع", "هذا", "هذه", "ذلك", "تلك", "التي", "الذي", "الذين",
    "كان", "كانت", "يكون", "أن", "ان", "إن", "او", "أو", "ثم", "كما", "لكن", "بين", "عند", "بعد",
    "قبل", "حيث", "قد", "لم", "لن", "لا", "ما", "هو", "هي", "هم", "هن", "شكل", "جدول", "صفحة", "فصل",
}

_KEY_TERMS_RE = re.compile(
    r"\b(?:defined|definition|cause|causes|symptom|symptoms|diagnosis|treatment|therapy|management|mechanism|formula|therefore|important|result|results|conclusion|contraindicated|never)\b|"
    r"(?:يعرف|يُعرف|تعريف|يسبب|أسباب|أعراض|تشخيص|علاج|آلية|قانون|النتيجة|الخلاصة|ممنوع|لا يُعطى)",
    re.I,
)

_CRITICAL_RE = re.compile(
    r"\b(?:not|never|avoid|contraindicated|warning|critical|mg|mcg|mmol|ml|kg|hu)\b|(?:لا يُعطى|ممنوع|تحذير|حرج|ملم|ملجم)",
    re.I,
)


def normalize_token(tok: str) -> str:
    t = _DIACRITICS_RE.sub("", tok.lower())
    t = re.sub(r"[أإآ]", "ا", t)
    t = t.replace("ة", "ه").replace("ى", "ي")
    return t


def _tokenize(text: str) -> list[str]:
    out = []
    for raw in _TOKEN_RE.findall(text):
        t = normalize_token(raw)
        if len(t) >= 2 and t not in _STOPWORDS:
            out.append(t)
    return out


def _cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if not a or not b:
        return 0.0
    if len(a) > len(b):
        a, b = b, a
    dot = sum(v * b.get(k, 0.0) for k, v in a.items())
    if dot <= 0.0:
        return 0.0
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na > 0 and nb > 0 else 0.0


def extract_key_points(text: str, max_sentences: int = 8) -> list[str]:
    """Return key sentences verbatim using TF-IDF (min_df>=2) + TextRank centrality."""
    sentences = split_sentences(text)
    if not sentences:
        return []
    if len(sentences) <= max_sentences:
        return sentences

    sent_tokens = [_tokenize(s) for s in sentences]
    n = len(sentences)

    # Document frequency across sentences; ignore single-occurrence typos (min_df >= 2)
    df: Counter[str] = Counter()
    for toks in sent_tokens:
        for t in set(toks):
            df[t] += 1

    valid_vocab = {t for t, cnt in df.items() if cnt >= 2 and cnt <= max(2, int(n * 0.8))}
    if not valid_vocab:
        # Fallback if text is very short/diverse: keep first + last sentence + any critical sentence
        picked = [0]
        for i, s in enumerate(sentences):
            if i != 0 and _CRITICAL_RE.search(s) and len(picked) < max_sentences:
                picked.append(i)
        if n - 1 not in picked and len(picked) < max_sentences:
            picked.append(n - 1)
        return [sentences[i] for i in sorted(picked)]

    tfidf: list[dict[str, float]] = []
    for toks in sent_tokens:
        counts = Counter(t for t in toks if t in valid_vocab)
        total = float(sum(counts.values())) or 1.0
        vec = {
            t: (cnt / total) * (math.log((n + 1.0) / (df[t] + 1.0)) + 1.0)
            for t, cnt in counts.items()
        }
        tfidf.append(vec)

    # Build sparse similarity matrix & run 12 TextRank power iterations
    weights = [[0.0] * n for _ in range(n)]
    out_sum = [0.0] * n
    for i in range(n):
        for j in range(i + 1, n):
            sim = _cosine(tfidf[i], tfidf[j])
            if sim > 0.05:
                weights[i][j] = sim
                weights[j][i] = sim
                out_sum[i] += sim
                out_sum[j] += sim

    d = 0.85
    scores = [1.0 / n] * n
    for _ in range(12):
        nxt = [(1.0 - d) / n] * n
        for i in range(n):
            if out_sum[i] > 0:
                share = d * scores[i] / out_sum[i]
                for j in range(n):
                    if weights[i][j] > 0:
                        nxt[j] += share * weights[i][j]
        scores = nxt

    # Structural & clinical boosts (position + study cue terms + critical warnings)
    boosted: list[tuple[float, int]] = []
    for i, s in enumerate(sentences):
        sc = scores[i]
        if i == 0:
            sc *= 1.20
        elif i == n - 1:
            sc *= 1.10
        if _KEY_TERMS_RE.search(s):
            sc *= 1.22
        if _CRITICAL_RE.search(s):
            sc *= 1.18
        boosted.append((sc, i))

    top_indices = sorted(i for _, i in sorted(boosted, key=lambda x: x[0], reverse=True)[:max_sentences])
    return [sentences[i] for i in top_indices]


def chapter_key_points(chapter: ChapterData, max_sentences: int = 8) -> str:
    """Prefer author's own Summary/Key Points section when present, else TextRank."""
    if chapter.author_summary.strip():
        return chapter.author_summary.strip()
    pts = extract_key_points(chapter.text, max_sentences=max_sentences)
    return " ".join(pts) if pts else chapter.text.strip()


def book_top_terms(book: BookData, limit: int = 6) -> list[str]:
    counts: Counter[str] = Counter()
    for pg in book.pages:
        for raw in _TOKEN_RE.findall(pg.text):
            t = normalize_token(raw)
            if len(t) >= 4 and t not in _STOPWORDS:
                counts[raw.strip()] += 1
    return [term for term, cnt in counts.most_common(limit) if cnt >= 2]


def book_overview_text(book: BookData) -> str:
    sep = "، " if is_arabic() else ", "
    parts = [
        tr("الكتاب: {v0}.", v0=book.title),
        tr("عدد الصفحات: {v0}، عدد الفصول: {v1}.", v0=book.total_pages, v1=book.total_chapters),
    ]
    if book.chapters:
        ch_names = sep.join(ch.title for ch in book.chapters[:8])
        parts.append(tr("الفصول: {v0}.", v0=ch_names))
    terms = book_top_terms(book)
    if terms:
        parts.append(tr("أبرز المصطلحات المتكررة: {v0}.", v0=sep.join(terms)))
    return " ".join(parts)
