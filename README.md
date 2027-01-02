# Study Assistant (Desktop)

تطبيق ويندوز خفيف وميسّر للمذاكرة مبني بـ **PySide6 (Qt)** يعمل **محلياً بالكامل بدون إنترنت** بصوت **`Piper TTS`** مباشرة في الذاكرة (بدون حفظ ملفات MP3 أو WAV)، ويتبع لغة ويندوز تلقائياً (العربية `RTL` أو الإنجليزية `LTR`).

## المميزات الرئيسية
- **يدعم صيغ الكتب الشائعة:** `PDF`, `EPUB`, `DOCX`, `TXT`.
- **تنظيم الكتاب:** الفهرس الداخلي (`TOC`) ← عناوين الفصول ← كتاب بعناوين فقط (≤ 60 صفحة، فصل واحد) ← نص طويل بلا تقسيم (أقسام كل `20` صفحة).
- **داخل كل فصل:** ثلاث قوائم (`العناوين`، `الجداول`، `الأشكال والتعليقات`) ← **`قراءة الفصل كاملاً`** بأزرار `الفقرة السابقة` / `تشغيل ↔ إيقاف مؤقت` / `الفقرة التالية` وشريط سرعة الصوت (`0.5x – 2.0x`) مع تحضير مسبق للفقرة التالية في الخلفية وتخطي أرقام الصفحات وسطور الحقوق و`ISBN`.
- **قارئ الصفحة (`Ctrl+G`):** ينقلك مباشرة إلى أي صفحة مع أزرار `الصفحة السابقة` / `الصفحة التالية` والعلامات المرجعية ونفس مشغّل الصوت بالفقرات.
- **المعالجة في الخلفية:** تحميل الكتاب، البحث الفوري في الكتاب كله (`Ctrl+F`)، استخراج بطاقات التعريفات الصريحة (`F`)، وتوليد الصوت.
- **الاختصارات:** `Ctrl+O` (فتح كتاب)، `Ctrl+G` (الانتقال إلى صفحة)، `Ctrl+F` (بحث في الكتاب كله)، `P` (تشغيل/إيقاف مؤقت)، `F` (بطاقات المراجعة)، `B` (تعليم/إزالة علامة)، `N`/`Shift+N` (العلامة التالية/السابقة)، `Esc` (إيقاف الصوت)، `Enter`/`Space` (تفعيل الأزرار والقوائم).

## English
Accessible, 100% offline **PySide6 (Qt)** desktop study app with background **Piper TTS** played directly from memory (no MP3 or WAV files written to disk). Automatically follows the Windows display language (Arabic `RTL` or English `LTR`). Supports `PDF`, `EPUB`, `DOCX`, and `TXT`, automatic chapter splitting (20-page sections for large unstructured books over 60 pages), headings/tables/figure captions lists, paragraph-by-paragraph playback with lookahead prefetching and boilerplate skipping, direct page jump (`Ctrl+G`) with Previous/Next page navigation, background full-book search (`Ctrl+F`), persistent bookmarks (`B`/`N`/`Shift+N`), and strict explicit-definition flashcards (`F`).
