"""Build StudyAssistant.exe (onedir folder with bundled Piper TTS voices) on Windows."""
import sys
from pathlib import Path

import PyInstaller.__main__

if sys.platform != "win32":
    raise SystemExit("Windows EXE must be built on Windows (use GitHub Actions).")

root = Path(__file__).resolve().parent
src_dir = root / "src"
tr_file = src_dir / "studyassistant" / "core" / "translations.json"
voices_dir = root / "assets" / "voices"

args = [
    "--noconfirm",
    "--clean",
    "--onedir",
    "--windowed",
    "--name=StudyAssistant",
    f"--paths={src_dir}",
    f"--add-data={tr_file};studyassistant/core",
    "--hidden-import=PySide6.QtMultimedia",
    "--exclude-module=PySide6.QtWebEngineCore",
    "--exclude-module=PySide6.QtWebEngineWidgets",
    "--exclude-module=PySide6.Qt3DCore",
    "--exclude-module=tkinter",
]

if voices_dir.is_dir():
    args.append(f"--add-data={voices_dir};assets/voices")

for pkg in ("piper_tts", "onnxruntime"):
    args.append(f"--collect-all={pkg}")

args.append(str(root / "main.py"))
PyInstaller.__main__.run(args)
