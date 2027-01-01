"""Study Assistant — Accessible offline Android app built with BeeWare Toga."""
from __future__ import annotations

from pathlib import Path

import toga
from toga.platform import current_platform
from toga.style import Pack
from toga.style.pack import COLUMN, ROW

from studyassistant.core.book_loader import BookData, ChapterData, TableItem, load_book
from studyassistant.core.flashcards import Flashcard, extract_flashcards
from studyassistant.core.i18n import is_arabic, language, tr
from studyassistant.core.search_index import SearchHit, search_book
from studyassistant.core.summarizer import book_overview_text, chapter_key_points
from studyassistant.platform.state import BookmarkStore
from studyassistant.platform.tts_android import StudySpeaker


class StudyAssistantApp(toga.App):
    def startup(self):
        self.book: BookData | None = None
        self.active_chapter_idx = 0
        self.active_page = 1
        self.active_text = ""
        self.active_cards: list[Flashcard] = []
        self.active_card_idx = 0
        self.show_answer = False

        data_dir = Path(self.paths.data)
        self.store = BookmarkStore(data_dir / "bookmarks.json")
        self.speaker = StudySpeaker(lang=language(), on_state=self._on_tts_state)

        self.main_window = toga.MainWindow(title="Study Assistant")
        self._build_home_view()
        self.main_window.show()

    def _on_tts_state(self, playing: bool) -> None:
        btn = getattr(self, "_play_btn", None)
        if btn is not None:
            btn.text = tr("إيقاف مؤقت") if playing else tr("تشغيل")

    def _pad_box(self, direction=COLUMN, padding=12):
        return toga.Box(style=Pack(direction=direction, padding=padding, flex=1))

    def _set_root(self, widget) -> None:
        self._play_btn = None
        self.main_window.content = toga.ScrollContainer(content=widget, horizontal=False)

    def _player_bar(self, text_to_play: str) -> toga.Box:
        self.active_text = text_to_play
        bar = toga.Box(style=Pack(direction=COLUMN, padding_top=8, padding_bottom=8))
        row = toga.Box(style=Pack(direction=ROW, padding_bottom=6))
        self._play_btn = toga.Button(
            tr("إيقاف مؤقت") if self.speaker.is_playing else tr("تشغيل"),
            on_press=lambda _w: self.speaker.toggle(self.active_text),
            style=Pack(flex=1, padding_right=6),
        )
        rate_label = toga.Label(
            tr("سرعة الصوت: {v0:.1f}x", v0=self.speaker.rate),
            style=Pack(padding_left=6, padding_right=6),
        )
        slider = toga.Slider(
            min=0.5,
            max=2.0,
            value=self.speaker.rate,
            on_change=lambda w: self._update_rate(w.value, rate_label),
            style=Pack(flex=2),
        )
        row.add(self._play_btn)
        row.add(slider)
        bar.add(row)
        bar.add(rate_label)
        return bar

    def _update_rate(self, value: float, lbl: toga.Label) -> None:
        new_rate = self.speaker.set_rate(value)
        lbl.text = tr("سرعة الصوت: {v0:.1f}x", v0=new_rate)

    # ------------------------------------------------------------------
    # HOME VIEW
    # ------------------------------------------------------------------
    def _build_home_view(self) -> None:
        root = self._pad_box(COLUMN, padding=14)
        align = "right" if is_arabic() else "left"

        title = toga.Label(
            "Study Assistant",
            style=Pack(font_size=22, font_weight="bold", padding_bottom=8, text_align=align),
        )
        root.add(title)

        open_btn = toga.Button(
            tr("فتح كتاب (PDF / EPUB / DOCX / TXT)"),
            on_press=self._open_book_dialog,
            style=Pack(padding_bottom=10),
        )
        root.add(open_btn)

        if self.book is None:
            root.add(toga.Label(tr("اختر كتاباً لبدء المذاكرة"), style=Pack(text_align=align)))
            self._set_root(root)
            return

        overview = book_overview_text(self.book)
        root.add(toga.Label(tr("نظرة عامة على الكتاب"), style=Pack(font_size=16, font_weight="bold", padding_top=6, text_align=align)))
        root.add(toga.Label(overview, style=Pack(padding_bottom=8, text_align=align)))

        # Go to Page (Ctrl+G equivalent)
        page_row = toga.Box(style=Pack(direction=ROW, padding_bottom=6))
        self._page_input = toga.TextInput(placeholder=tr("أدخل رقم الصفحة"), style=Pack(flex=2, padding_right=6))
        go_btn = toga.Button(tr("الانتقال إلى صفحة"), on_press=self._on_go_page, style=Pack(flex=1))
        page_row.add(self._page_input)
        page_row.add(go_btn)
        root.add(page_row)

        # Full-book Search (Ctrl+F equivalent)
        search_row = toga.Box(style=Pack(direction=ROW, padding_bottom=10))
        self._search_input = toga.TextInput(placeholder=tr("ابحث في الكتاب كله..."), style=Pack(flex=2, padding_right=6))
        search_btn = toga.Button(tr("بحث"), on_press=self._on_search, style=Pack(flex=1))
        search_row.add(self._search_input)
        search_row.add(search_btn)
        root.add(search_row)

        # Chapters List
        root.add(toga.Label(tr("الفصول"), style=Pack(font_size=16, font_weight="bold", padding_bottom=4, text_align=align)))
        for idx, ch in enumerate(self.book.chapters):
            label = f"{ch.title} ({ch.start_page}–{ch.end_page})"
            btn = toga.Button(
                label,
                on_press=lambda _w, i=idx: self._open_chapter(i),
                style=Pack(padding_bottom=4),
            )
            root.add(btn)

        self._set_root(root)

    async def _pick_android_document(self) -> Path | None:
        """Open Android native document picker via ACTION_OPEN_DOCUMENT and copy stream locally."""
        from java import jarray, jbyte, jclass  # type: ignore

        Intent = jclass("android.content.Intent")
        OpenableColumns = jclass("android.provider.OpenableColumns")
        MainActivity = jclass("org.beeware.android.MainActivity")
        context = MainActivity.singletonThis

        intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
        intent.addCategory(Intent.CATEGORY_OPENABLE)
        intent.setType("*/*")
        JString = jclass("java.lang.String")
        mime_arr = jarray(JString)([
            "application/pdf",
            "application/epub+zip",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "text/plain",
        ])
        intent.putExtra(Intent.EXTRA_MIME_TYPES, mime_arr)

        chooser = Intent.createChooser(intent, tr("فتح كتاب (PDF / EPUB / DOCX / TXT)"))
        results = await self._impl.intent_result(chooser)
        if not results:
            return None
        data_intent = results.get("resultData")
        if data_intent is None:
            return None
        uri = data_intent.getData()
        if uri is None:
            return None

        resolver = context.getContentResolver()
        display_name = "book.txt"
        cursor = resolver.query(uri, None, None, None, None)
        if cursor is not None:
            try:
                if cursor.moveToFirst():
                    idx = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                    if idx >= 0:
                        raw_name = str(cursor.getString(idx) or "").strip()
                        if raw_name:
                            display_name = raw_name
            finally:
                cursor.close()

        safe_name = Path(display_name).name or "book.txt"
        dest_dir = Path(self.paths.data) / "books"
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_path = dest_dir / safe_name

        in_stream = resolver.openInputStream(uri)
        if in_stream is None:
            raise OSError("Cannot open selected document stream.")
        buf = jarray(jbyte)(16384)
        try:
            with dest_path.open("wb") as out_f:
                while True:
                    read_count = in_stream.read(buf)
                    if read_count <= 0:
                        break
                    out_f.write(bytes(buf)[:read_count])
        finally:
            in_stream.close()
        return dest_path

    async def _open_book_dialog(self, _widget) -> None:
        selected = None
        try:
            if current_platform == "android":
                selected = await self._pick_android_document()
            else:
                selected = await self.main_window.dialog(
                    toga.OpenFileDialog(
                        title=tr("فتح كتاب (PDF / EPUB / DOCX / TXT)"),
                        file_types=["pdf", "epub", "docx", "txt"],
                    )
                )
        except Exception as exc:
            await self.main_window.dialog(
                toga.ErrorDialog("Study Assistant", tr("تعذّر فتح الكتاب: {v0}", v0=str(exc)))
            )
            return
        if not selected:
            return
        try:
            self.book = load_book(str(selected))
            self.active_page = self.store.get_last_page(self.book.path)
            self._build_home_view()
            self.speaker.speak(tr("الكتاب محمّل: {v0} ({v1} صفحة، {v2} فصل).", v0=self.book.title, v1=self.book.total_pages, v2=self.book.total_chapters))
        except Exception as exc:
            await self.main_window.dialog(toga.ErrorDialog("Study Assistant", tr("تعذّر فتح الكتاب: {v0}", v0=str(exc))))

    # ------------------------------------------------------------------
    # SEARCH VIEW
    # ------------------------------------------------------------------
    def _on_search(self, _widget) -> None:
        if not self.book:
            return
        query = (self._search_input.value or "").strip()
        hits = search_book(self.book, query)
        root = self._pad_box(COLUMN, padding=14)
        align = "right" if is_arabic() else "left"
        root.add(toga.Button(tr("رجوع"), on_press=lambda _w: self._build_home_view(), style=Pack(padding_bottom=8)))
        root.add(toga.Label(tr("نتائج البحث"), style=Pack(font_size=18, font_weight="bold", padding_bottom=6, text_align=align)))
        if not hits:
            root.add(toga.Label(tr("لا توجد نتائج مطابقة."), style=Pack(text_align=align)))
            self._set_root(root)
            return
        for hit in hits:
            loc = tr("فصل {v0} — ص {v1}", v0=hit.chapter_index + 1, v1=hit.page_number)
            btn_txt = f"{loc} | {hit.heading_title}\n{hit.snippet}"
            root.add(toga.Button(btn_txt, on_press=lambda _w, h=hit: self._open_search_hit(h), style=Pack(padding_bottom=4)))
        self._set_root(root)

    def _open_search_hit(self, hit: SearchHit) -> None:
        self.active_chapter_idx = hit.chapter_index
        self._open_page(hit.page_number)

    # ------------------------------------------------------------------
    # CHAPTER VIEW (Exact order: Key Points -> 3 lists -> Read Full Chapter)
    # ------------------------------------------------------------------
    def _open_chapter(self, ch_idx: int) -> None:
        if not self.book:
            return
        self.active_chapter_idx = ch_idx
        ch: ChapterData = self.book.chapters[ch_idx]
        self.active_page = ch.start_page
        self.store.set_last_page(self.book.path, self.active_page)
        align = "right" if is_arabic() else "left"

        root = self._pad_box(COLUMN, padding=14)
        root.add(toga.Button(tr("رجوع"), on_press=lambda _w: (self.speaker.stop(), self._build_home_view()), style=Pack(padding_bottom=6)))
        root.add(toga.Label(ch.title, style=Pack(font_size=18, font_weight="bold", padding_bottom=4, text_align=align)))

        # Flashcards shortcut button
        root.add(toga.Button(tr("بطاقات المراجعة"), on_press=lambda _w: self._open_flashcards(ch), style=Pack(padding_bottom=8)))

        # 1. Key Extracted Points
        kp_text = chapter_key_points(ch)
        root.add(toga.Label(tr("أبرز النقاط المستخلصة"), style=Pack(font_size=15, font_weight="bold", padding_top=6, text_align=align)))
        root.add(toga.Label(kp_text, style=Pack(padding_bottom=8, text_align=align)))

        # 2. Three lists: Headings | Tables | Figures & Captions
        root.add(toga.Label(tr("العناوين"), style=Pack(font_size=15, font_weight="bold", padding_top=6, text_align=align)))
        if ch.headings:
            for h in ch.headings:
                root.add(toga.Button(f"{h.title} (p.{h.page})", on_press=lambda _w, t=h.title, b=h.body: self._open_text_reader(t, b, ch_idx), style=Pack(padding_bottom=3)))
        else:
            root.add(toga.Label(tr("لا توجد عناوين فرعية."), style=Pack(text_align=align)))

        root.add(toga.Label(tr("الجداول"), style=Pack(font_size=15, font_weight="bold", padding_top=8, text_align=align)))
        if ch.tables:
            for tbl in ch.tables:
                root.add(toga.Button(tbl.title, on_press=lambda _w, t=tbl: self._open_table_reader(t, ch_idx), style=Pack(padding_bottom=3)))
        else:
            root.add(toga.Label(tr("لا توجد جداول في هذا الفصل."), style=Pack(text_align=align)))

        root.add(toga.Label(tr("الأشكال والتعليقات"), style=Pack(font_size=15, font_weight="bold", padding_top=8, text_align=align)))
        if ch.figures:
            for fig in ch.figures:
                root.add(toga.Button(fig.caption, on_press=lambda _w, c=fig.caption: self._open_text_reader(tr("الأشكال والتعليقات"), c, ch_idx), style=Pack(padding_bottom=3)))
        else:
            root.add(toga.Label(tr("لا توجد أشكال أو تعليقات في هذا الفصل."), style=Pack(text_align=align)))

        # 3. Directly after the 3 lists: Read Full Chapter + single Play/Pause toggle + speed slider
        root.add(toga.Label(tr("قراءة الفصل كاملاً"), style=Pack(font_size=16, font_weight="bold", padding_top=12, text_align=align)))
        root.add(self._player_bar(ch.text))

        self._set_root(root)

    def _open_text_reader(self, title: str, body: str, ch_idx: int) -> None:
        align = "right" if is_arabic() else "left"
        root = self._pad_box(COLUMN, padding=14)
        root.add(toga.Button(tr("رجوع"), on_press=lambda _w: (self.speaker.stop(), self._open_chapter(ch_idx)), style=Pack(padding_bottom=8)))
        root.add(toga.Label(title, style=Pack(font_size=17, font_weight="bold", padding_bottom=6, text_align=align)))
        root.add(self._player_bar(body))
        root.add(toga.Label(body, style=Pack(padding_top=8, text_align=align)))
        self._set_root(root)

    def _open_table_reader(self, tbl: TableItem, ch_idx: int) -> None:
        spoken_text = ". ".join(tbl.spoken_rows())
        self._open_text_reader(tbl.title, spoken_text, ch_idx)

    # ------------------------------------------------------------------
    # PAGE READER (full page directly — no page summary!)
    # ------------------------------------------------------------------
    def _on_go_page(self, _widget) -> None:
        if not self.book:
            return
        raw = (self._page_input.value or "").strip()
        if not raw.isdigit() or not (1 <= int(raw) <= self.book.total_pages):
            self.speaker.speak(tr("أدخل رقم صفحة صحيح بين 1 و{v0}.", v0=self.book.total_pages))
            return
        self._open_page(int(raw))

    def _open_page(self, page_num: int) -> None:
        if not self.book:
            return
        page_num = max(1, min(self.book.total_pages, page_num))
        self.active_page = page_num
        self.store.set_last_page(self.book.path, page_num)
        pg = self.book.pages[page_num - 1]
        align = "right" if is_arabic() else "left"

        root = self._pad_box(COLUMN, padding=14)
        root.add(toga.Button(tr("رجوع"), on_press=lambda _w: (self.speaker.stop(), self._build_home_view()), style=Pack(padding_bottom=6)))
        root.add(toga.Label(tr("الصفحة {v0} من {v1}", v0=page_num, v1=self.book.total_pages), style=Pack(font_size=17, font_weight="bold", padding_bottom=6, text_align=align)))

        nav = toga.Box(style=Pack(direction=ROW, padding_bottom=6))
        nav.add(toga.Button(tr("الصفحة السابقة"), on_press=lambda _w: self._open_page(page_num - 1), style=Pack(flex=1, padding_right=4)))
        nav.add(toga.Button(tr("الصفحة التالية"), on_press=lambda _w: self._open_page(page_num + 1), style=Pack(flex=1, padding_left=4)))
        root.add(nav)

        is_bm = page_num in self.store.get_bookmarks(self.book.path)
        bm_row = toga.Box(style=Pack(direction=ROW, padding_bottom=6))
        bm_row.add(toga.Button(tr("إزالة العلامة") if is_bm else tr("تعليم"), on_press=lambda _w: self._toggle_bm(page_num), style=Pack(flex=1, padding_right=3)))
        bm_row.add(toga.Button(tr("العلامة السابقة"), on_press=lambda _w: self._jump_bm(-1), style=Pack(flex=1, padding_right=3)))
        bm_row.add(toga.Button(tr("العلامة التالية"), on_press=lambda _w: self._jump_bm(1), style=Pack(flex=1)))
        root.add(bm_row)

        root.add(self._player_bar(pg.text))
        root.add(toga.Label(pg.text, style=Pack(padding_top=8, text_align=align)))
        self._set_root(root)

    def _toggle_bm(self, page_num: int) -> None:
        if not self.book:
            return
        added = self.store.toggle_bookmark(self.book.path, page_num)
        msg = tr("تمت إضافة علامة على الصفحة {v0}.", v0=page_num) if added else tr("تمت إزالة العلامة من الصفحة {v0}.", v0=page_num)
        self.speaker.speak(msg)
        self._open_page(page_num)

    def _jump_bm(self, step: int) -> None:
        if not self.book:
            return
        target = self.store.next_bookmark(self.book.path, self.active_page, step=step)
        if target is None:
            self.speaker.speak(tr("لا توجد صفحات معلّمة بعد."))
            return
        self._open_page(target)

    # ------------------------------------------------------------------
    # FLASHCARDS VIEW
    # ------------------------------------------------------------------
    def _open_flashcards(self, ch: ChapterData) -> None:
        self.active_cards = extract_flashcards(ch)
        self.active_card_idx = 0
        self.show_answer = False
        self._render_flashcard()

    def _render_flashcard(self) -> None:
        align = "right" if is_arabic() else "left"
        root = self._pad_box(COLUMN, padding=14)
        root.add(toga.Button(tr("رجوع"), on_press=lambda _w: (self.speaker.stop(), self._open_chapter(self.active_chapter_idx)), style=Pack(padding_bottom=8)))
        root.add(toga.Label(tr("بطاقات المراجعة"), style=Pack(font_size=18, font_weight="bold", padding_bottom=6, text_align=align)))
        if not self.active_cards:
            root.add(toga.Label(tr("لا توجد بطاقات واضحة في هذا الفصل."), style=Pack(text_align=align)))
            self._set_root(root)
            return
        card = self.active_cards[self.active_card_idx]
        text = card.answer if self.show_answer else card.question
        root.add(toga.Label(f"{self.active_card_idx + 1} / {len(self.active_cards)}", style=Pack(padding_bottom=6, text_align=align)))
        root.add(toga.Label(text, style=Pack(font_size=16, padding_bottom=10, text_align=align)))
        if not self.show_answer:
            root.add(toga.Button(tr("إظهار الإجابة"), on_press=lambda _w: self._flip_card(), style=Pack(padding_bottom=6)))
        nav = toga.Box(style=Pack(direction=ROW))
        nav.add(toga.Button(tr("البطاقة السابقة"), on_press=lambda _w: self._step_card(-1), style=Pack(flex=1, padding_right=4)))
        nav.add(toga.Button(tr("البطاقة التالية"), on_press=lambda _w: self._step_card(1), style=Pack(flex=1, padding_left=4)))
        root.add(nav)
        self._set_root(root)
        self.speaker.speak(text)

    def _flip_card(self) -> None:
        self.show_answer = True
        self._render_flashcard()

    def _step_card(self, delta: int) -> None:
        if not self.active_cards:
            return
        self.active_card_idx = (self.active_card_idx + delta) % len(self.active_cards)
        self.show_answer = False
        self._render_flashcard()


def main():
    return StudyAssistantApp()
