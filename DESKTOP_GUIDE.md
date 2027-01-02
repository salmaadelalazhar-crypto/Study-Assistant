# دليل البناء والتشغيل على ويندوز

1. ارفع المستودع إلى GitHub (مع إبقاء `.github/workflows/build-windows.yml` في جذر المستودع ومجلد `desktop/`).
2. افتح **Actions → Build Study Assistant Windows EXE → Run workflow**.
3. نزّل **`StudyAssistant-Windows-x64`** من **Artifacts** وفك ضغطه بالكامل، ثم شغّل `StudyAssistant.exe` (مع إبقاء مجلد `_internal` بجانبه).
4. **للبناء المحلي على Windows (للمطورين):** داخل مجلد `desktop/` شغّل `python -m pip install -r requirements-desktop.txt` ثم `python build_windows.py`.

## English

1. Upload the repository to GitHub (keeping `.github/workflows/build-windows.yml` at the repo root and the `desktop/` folder).
2. Open **Actions → Build Study Assistant Windows EXE → Run workflow**.
3. Download and fully extract **`StudyAssistant-Windows-x64`** from **Artifacts**, then run `StudyAssistant.exe` (keep `_internal` beside it).
4. **Local Windows build (developers):** Inside `desktop/`, run `python -m pip install -r requirements-desktop.txt` followed by `python build_windows.py`.
