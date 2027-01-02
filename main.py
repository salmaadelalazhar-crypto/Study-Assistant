"""Desktop entrypoint for Study Assistant (PySide6, offline Windows app)."""
from __future__ import annotations

import os
import sys
import traceback
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def _state_dir() -> Path:
    path = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "StudyAssistant"
    path.mkdir(parents=True, exist_ok=True)
    return path


def main() -> int:
    try:
        from PySide6.QtWidgets import QApplication
        from studyassistant.core.i18n import device_locale, select_language

        os.environ.setdefault("STUDY_ASSISTANT_LANG", select_language(device_locale()))
        app = QApplication.instance() or QApplication(sys.argv)
        app.setApplicationName("StudyAssistant")

        from studyassistant.gui.main_window import MainWindow

        win = MainWindow()
        win.show()
        return app.exec()
    except Exception:
        details = traceback.format_exc()
        try:
            (_state_dir() / "startup.log").write_text(details, encoding="utf-8")
        except OSError:
            pass
        print(details, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
