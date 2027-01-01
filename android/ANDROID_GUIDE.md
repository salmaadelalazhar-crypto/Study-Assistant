# دليل بناء تطبيق أندرويد (APK) عبر GitHub Actions

1. ارفع محتويات مجلد **`study-assistant`** (بما فيها مجلد **`.github`** وملف **`pyproject.toml`**) إلى جذر مستودع جديد على GitHub.
2. افتح تبويب **Actions** ← اختر **`Build Study Assistant Android APK`** ← اضغط **Run workflow**.
3. انتظر حتى ينتهي البناء (أول مرة عادةً تأخذ وقتاً أطول لتحميل Android SDK وGradle).
4. نزّل الملف **`StudyAssistant-Android-APK`** من قسم **Artifacts**، وفك ضغطه لتحصل على ملف **`.apk`**.
5. انقل ملف الـ **`.apk`** إلى هاتف أندرويد وثبّته (مع السماح بتثبيت التطبيقات من مصدر الملف).

*ملاحظة:* تم بناء النسخة الأولى باستخدام **مكتبات Python الخفيفة فقط** (`toga-android` و`pypdf`) وصوت أندرويد المدمج (`TextToSpeech`) لضمان نجاح أول بناء `APK` بسلاسة على GitHub Actions بدون أخطاء تجميع C++.

## English

1. Upload the contents of **`study-assistant`** (including **`.github`** and **`pyproject.toml`**) to the root of a new GitHub repository.
2. Open **Actions → Build Study Assistant Android APK → Run workflow**.
3. Wait for the build to complete (the first run takes longer while downloading the Android SDK and Gradle).
4. Download **`StudyAssistant-Android-APK`** from **Artifacts** and extract the **`.apk`** file.
5. Copy the **`.apk`** to your Android device and install it.
