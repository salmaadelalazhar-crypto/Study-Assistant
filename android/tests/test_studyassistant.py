"""Comprehensive unit tests for Study Assistant core & platform modules."""
import json
import os
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from studyassistant.core.book_loader import load_book
from studyassistant.core.flashcards import extract_flashcards
from studyassistant.core.i18n import select_language, tr
from studyassistant.core.search_index import search_book
from studyassistant.core.summarizer import book_overview_text, chapter_key_points, extract_key_points
from studyassistant.platform.state import BookmarkStore


class StudyAssistantTests(unittest.TestCase):
    def test_language_selection(self):
        self.assertEqual(select_language("ar-EG"), "ar")
        self.assertEqual(select_language("ar"), "ar")
        self.assertEqual(select_language("en-US"), "en")
        self.assertEqual(select_language("fr-FR"), "en")
        self.assertEqual(select_language(None), "en")

    def test_txt_chapters_headings_tables_figures_and_summary_priority(self):
        sample = """Chapter 1: Cardiac Physiology
Overview of heart function and blood flow.
Heart failure is defined as the inability of the heart to pump sufficient blood to meet metabolic needs.
Cardiac output depends on stroke volume and heart rate in healthy adults.

Diagnosis
Blood tests and ultrasound are used to evaluate cardiac output and valve function.
Table 1: Key Values
Parameter | Normal
Heart Rate | 60-100 bpm
Figure 1.1: Diagram showing normal blood flow through the four chambers.

Summary
Cardiac output equals heart rate times stroke volume.

Chapter 2: Renal System
The kidneys filter waste from blood and regulate fluid balance.
"""
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "book.txt"
            p.write_text(sample, encoding="utf-8")
            book = load_book(p)

        self.assertEqual(book.total_chapters, 2)
        ch1 = book.chapters[0]
        self.assertTrue(len(ch1.tables) >= 1)
        self.assertIn("Parameter: Heart Rate", ch1.tables[0].spoken_rows()[0])
        self.assertEqual(len(ch1.figures), 1)
        self.assertIn("Cardiac output equals", chapter_key_points(ch1))

        with patch.dict(os.environ, {"STUDY_ASSISTANT_LANG": "en"}):
            ov = book_overview_text(book)
            self.assertIn("Pages:", ov)
            self.assertIn("Chapter 1", ov)

    def test_headings_only_book_becomes_single_chapter(self):
        sample = """Introduction
This book covers essential study topics across multiple subjects clearly.

Main Concepts
Concepts build logically from simple principles to complex applications.
"""
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "notes.txt"
            p.write_text(sample, encoding="utf-8")
            book = load_book(p)
        self.assertEqual(book.total_chapters, 1)

    def test_long_unstructured_book_splits_into_20_page_sections(self):
        pages = [f"Plain narrative paragraph number {i} without headings." for i in range(1, 46)]
        raw = "\f".join(pages)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "long.txt"
            p.write_text(raw, encoding="utf-8")
            book = load_book(p)
        self.assertEqual(book.total_pages, 45)
        self.assertEqual(book.total_chapters, 3)

    def test_docx_reader_without_lxml(self):
        doc_xml = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:body>'
            '<w:p><w:r><w:t>Chapter 1: Cell Biology</w:t></w:r></w:p>'
            '<w:p><w:r><w:t>Mitosis is defined as cell division producing two identical cells.</w:t></w:r></w:p>'
            '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Term</w:t></w:r></w:p></w:tc>'
            '<w:tc><w:p><w:r><w:t>Meaning</w:t></w:r></w:p></w:tc></w:tr>'
            '<w:tr><w:tc><w:p><w:r><w:t>ATP</w:t></w:r></w:p></w:tc>'
            '<w:tc><w:p><w:r><w:t>Energy molecule</w:t></w:r></w:p></w:tc></w:tr></w:tbl>'
            '</w:body></w:document>'
        )
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "lesson.docx"
            with zipfile.ZipFile(p, "w") as zf:
                zf.writestr("word/document.xml", doc_xml)
            book = load_book(p)
        self.assertIn("Mitosis", book.chapters[0].text)
        self.assertEqual(len(book.chapters[0].tables), 1)

    def test_epub_reader_without_external_deps(self):
        container = (
            '<?xml version="1.0"?>'
            '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
            '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles>'
            '</container>'
        )
        opf = (
            '<?xml version="1.0"?>'
            '<package xmlns="http://www.idpf.org/2007/opf">'
            '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>Sample EPUB</dc:title></metadata>'
            '<manifest><item id="c1" href="ch1.xhtml" media-type="application/xhtml+xml"/></manifest>'
            '<spine><itemref idref="c1"/></spine></package>'
        )
        ch1 = '<html><body><h1>Respiratory System</h1><p>Asthma is defined as chronic airway inflammation.</p></body></html>'
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "sample.epub"
            with zipfile.ZipFile(p, "w") as zf:
                zf.writestr("META-INF/container.xml", container)
                zf.writestr("OEBPS/content.opf", opf)
                zf.writestr("OEBPS/ch1.xhtml", ch1)
            book = load_book(p)
        self.assertEqual(book.title, "Sample EPUB")
        self.assertIn("Asthma", book.chapters[0].text)

    def test_textrank_key_points_and_flashcards_and_search(self):
        text = (
            "القلب يضخ الدم إلى جميع أعضاء الجسم بانتظام. "
            "ارتفاع ضغط الدم يسبب إجهاداً على القلب والأوعية الدموية. "
            "يُعرَّف ضغط الدم بأنه قوة دفع الدم ضد جدران الشرايين. "
            "التشخيص المبكر يساعد في تقليل مضاعفات القلب والأوعية الدموية. "
            "لا يُعطى الدواء بدون إشراف طبي لأن الجرعة تعتمد على الحالة."
        )
        pts = extract_key_points(text, max_sentences=3)
        self.assertTrue(1 <= len(pts) <= 3)

        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "ar_book.txt"
            p.write_text("الفصل 1: القلب\n" + text, encoding="utf-8")
            book = load_book(p)
        cards = extract_flashcards(book.chapters[0])
        self.assertGreaterEqual(len(cards), 1)
        # Arabic normalization search (diacritics stripped and alef normalized)
        hits = search_book(book, "اوعيه")
        self.assertGreaterEqual(len(hits), 1)
        self.assertEqual(hits[0].page_number, 1)

    def test_bookmarks_store_circular_navigation(self):
        with tempfile.TemporaryDirectory() as td:
            store = BookmarkStore(Path(td) / "bm.json")
            self.assertTrue(store.toggle_bookmark("b1", 5))
            self.assertTrue(store.toggle_bookmark("b1", 12))
            self.assertTrue(store.toggle_bookmark("b1", 20))
            self.assertEqual(store.next_bookmark("b1", 12, 1), 20)
            self.assertEqual(store.next_bookmark("b1", 20, 1), 5)
            self.assertEqual(store.next_bookmark("b1", 12, -1), 5)
            self.assertEqual(store.next_bookmark("b1", 5, -1), 20)
            self.assertFalse(store.toggle_bookmark("b1", 12))
            self.assertEqual(store.get_bookmarks("b1"), [5, 20])

    def test_translations_parity_and_en_purity(self):
        tr_path = SRC_DIR / "studyassistant" / "core" / "translations.json"
        tr_map = json.loads(tr_path.read_text(encoding="utf-8"))
        ph = re.compile(r"\{v\d+(?::[^{}]+)?\}")
        ar = re.compile(r"[\u0600-\u06FF]")
        for k, v in tr_map.items():
            self.assertEqual(sorted(ph.findall(k)), sorted(ph.findall(v)), f"Placeholder mismatch: {k}")
            self.assertIsNone(ar.search(v), f"Arabic leak in EN value: {v}")
        with patch.dict(os.environ, {"STUDY_ASSISTANT_LANG": "en"}):
            self.assertEqual(tr("قراءة الفصل كاملاً"), "Read Full Chapter")


if __name__ == "__main__":
    unittest.main()
