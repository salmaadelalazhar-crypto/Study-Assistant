# Study Assistant

تطبيق أندرويد ميسّر للمذاكرة مبني بلغة **Python** و**BeeWare Toga**، يعمل **محلياً بالكامل بدون إنترنت** وبصوت عربي وإنجليزي تلقائي حسب لغة الجهاز.

## المميزات الرئيسية
- **يدعم صيغ الكتب الشائعة:** `PDF`, `EPUB`, `DOCX`, `TXT`.
- **تنظيم ذكي للكتاب:** يستخرج الفصول من الفهرس الداخلي (`TOC`) أو عناوين الفصول (`Chapter`/`الفصل`)؛ وإذا كان الكتاب منظماً بعناوين فقط يعامله كفصل واحد، وإذا كان نصاً طويلاً بلا تقسيم يجزّئه إلى أقسام متساوية (كل `20` صفحة).
- **داخل كل فصل (بالترتيب):**
  1. **`أبرز النقاط المستخلصة`** (قسم الخلاصة الأصلي من المؤلف أولاً، وإلا أعلى الجمل المحورية عبر `TF-IDF` + `TextRank` مع حماية الجمل التي تحتوي على نفي أو وحدات قياس).
  2. **ثلاث قوائم:** `العناوين`، `الجداول` (قراءة صفاً بصف مع اسم العمود)، `الأشكال والتعليقات`.
  3. **`قراءة الفصل كاملاً`** بمشغّل صوتي بزر واحد للتبديل (`تشغيل` ↔ `إيقاف مؤقت`) وشريط سرعة الصوت.
- **الانتقال السريع إلى صفحة:** يفتح الصفحة كاملة مباشرة مع أزرار التنقل بين الصفحات والعلامات المرجعية (`تعليم`، `العلامة السابقة`، `العلامة التالية`).
- **البحث الفوري في الكتاب كله:** مع توحيد الحروف العربية وتجاهل التشكيل، وإرجاع الفصل والصفحة والعنوان والمقتطف.
- **بطاقات المراجعة (`Flashcards`):** استخراج التعريفات الواضحة فقط (سؤال ← إظهار الإجابة).

## English
Accessible, 100% offline Android study app built with **Python** and **BeeWare Toga**, automatically following the device language (Arabic `RTL` or English `LTR`). Supports `PDF`, `EPUB`, `DOCX`, and `TXT` books, smart chapter splitting, author-first `TF-IDF` + `TextRank` key extracted points, structured headings/tables/figure captions, full-chapter reading with a single Play/Pause toggle and speech-rate slider, direct page navigation, full-book search with Arabic normalization, persistent bookmarks, and rule-based definition flashcards.
