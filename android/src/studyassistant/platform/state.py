"""Local JSON storage for book bookmarks and last opened page."""
from __future__ import annotations

import json
from pathlib import Path


class BookmarkStore:
    def __init__(self, state_path: str | Path):
        self.path = Path(state_path)
        self._data: dict[str, dict] = {}
        self._load()

    def _load(self) -> None:
        if self.path.is_file():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    self._data = raw
            except Exception:
                self._data = {}

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def get_bookmarks(self, book_key: str) -> list[int]:
        entry = self._data.get(book_key, {})
        vals = entry.get("bookmarks", [])
        return sorted({int(v) for v in vals if isinstance(v, int) or str(v).isdigit()})

    def toggle_bookmark(self, book_key: str, page_num: int) -> bool:
        bms = set(self.get_bookmarks(book_key))
        added = page_num not in bms
        if added:
            bms.add(page_num)
        else:
            bms.discard(page_num)
        entry = self._data.setdefault(book_key, {})
        entry["bookmarks"] = sorted(bms)
        self._save()
        return added

    def next_bookmark(self, book_key: str, current_page: int, step: int = 1) -> int | None:
        ordered = self.get_bookmarks(book_key)
        if not ordered:
            return None
        if step > 0:
            return next((p for p in ordered if p > current_page), ordered[0])
        return next((p for p in reversed(ordered) if p < current_page), ordered[-1])

    def set_last_page(self, book_key: str, page_num: int) -> None:
        entry = self._data.setdefault(book_key, {})
        entry["last_page"] = int(page_num)
        self._save()

    def get_last_page(self, book_key: str) -> int:
        entry = self._data.get(book_key, {})
        val = entry.get("last_page", 1)
        return int(val) if isinstance(val, int) else 1
