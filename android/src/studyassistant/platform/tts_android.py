"""Offline speech playback via Android TextToSpeech (safe no-op outside Android)."""
from __future__ import annotations

from collections.abc import Callable


class StudySpeaker:
    def __init__(self, lang: str = "en", on_state: Callable[[bool], None] | None = None):
        self.lang = "ar" if lang == "ar" else "en"
        self.rate = 1.0  # 0.5 .. 2.0
        self.is_playing = False
        self._last_text = ""
        self._on_state = on_state
        self._tts = None
        self._ready = False
        self._init_android_tts()

    def _init_android_tts(self) -> None:
        try:
            from java import dynamic_proxy, jclass  # type: ignore

            PythonActivity = jclass("org.beeware.android.MainActivity")
            TextToSpeech = jclass("android.speech.tts.TextToSpeech")
            Locale = jclass("java.util.Locale")
            context = PythonActivity.singletonThis

            class _InitListener(dynamic_proxy(TextToSpeech.OnInitListener)):
                def onInit(inner_self, status):  # noqa: N802
                    if status == TextToSpeech.SUCCESS:
                        self._ready = True
                        loc = Locale("ar") if self.lang == "ar" else Locale.US
                        self._tts.setLanguage(loc)
                        self._tts.setSpeechRate(float(self.rate))

            self._tts = TextToSpeech(context, _InitListener())
        except Exception:
            self._tts = None
            self._ready = False

    def _emit(self, playing: bool) -> None:
        self.is_playing = playing
        if self._on_state:
            self._on_state(playing)

    def set_rate(self, rate: float) -> float:
        self.rate = max(0.5, min(2.0, round(float(rate), 2)))
        if self._tts is not None and self._ready:
            try:
                self._tts.setSpeechRate(float(self.rate))
            except Exception:
                pass
        return self.rate

    def speak(self, text: str) -> None:
        clean = (text or "").strip()
        if not clean:
            return
        self._last_text = clean
        if self._tts is not None and self._ready:
            try:
                from java import jclass  # type: ignore

                TextToSpeech = jclass("android.speech.tts.TextToSpeech")
                # Chunk long chapter texts safely under Android TTS max length (~3800 chars)
                chunk_size = 3500
                chunks = [clean[i : i + chunk_size] for i in range(0, len(clean), chunk_size)]
                for idx, chunk in enumerate(chunks):
                    mode = TextToSpeech.QUEUE_FLUSH if idx == 0 else TextToSpeech.QUEUE_ADD
                    self._tts.speak(chunk, mode, None, f"study_{idx}")
                self._emit(True)
                return
            except Exception:
                pass
        self._emit(True)

    def toggle(self, fallback_text: str = "") -> bool:
        if self.is_playing:
            self.stop()
            return False
        target = fallback_text or self._last_text
        if target:
            self.speak(target)
            return True
        return False

    def stop(self) -> None:
        if self._tts is not None and self._ready:
            try:
                self._tts.stop()
            except Exception:
                pass
        self._emit(False)
