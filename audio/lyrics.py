"""Слова в музыке — Whisper (OpenAI, открытая модель, MIT, локально на процессоре).

Треки в папке Music — песни из TikTok. Каждый трек слушается один раз, целиком: что и где поют, — ответ лежит в кэше
(_autoedit_state/music_cache.json). Кусок без слов в треке есть — берётся он (надписи ролика читаются спокойнее).
Владелец 22.12: «Музыка может быть с матом» — мат не мешает, о нём только строка в отчёте. Обходим лишь строки с
оскорблениями по расе и т. п. (SLURS): за них площадки снимают ролик. Нет Whisper — ролик делается без разбора.

22.12: слушала маленькая модель (base), и часть песен целиком записывалась в «музыку без слов»: тексты она не
разбирала, а то, что разобрала, отбрасывал слишком строгий фильтр. Теперь — turbo: новый трек слушается 1–2 минуты,
зато один раз.
"""
from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

MODEL = "turbo"
V = 2                      # версия разбора в кэше: старые записи (base) слушаем заново
MAX_S = 120.0
SPARSE = 0.3               # слов в секунду: реже — это не пение, а вздохи под бит или выдумка модели
_model = None

# мат и откровенное — для строки в отчёте (английский, русский, романские, немецкий).
# PREFIX — по началу слова (fucking, shitty…); EXACT — слово целиком или с -s (иначе «cumbersome», «cockpit»)
SLURS = ("nigg", "faggot", "kike", "retard")
PREFIX = (*SLURS, "fuck", "motherf", "shit", "bitch", "хуй", "хуе", "хуё", "пизд", "ебат", "ебан", "ебал", "бля", "сука",
          "суки", "шлюх", "caralh", "buceta", "piroca", "foder", "fodid", "putaria", "mierda", "joder", "coño", "putain", "salope",
          "niquer", "enculé", "scheiß", "scheiss", "fotze", "schlampe", "cazzo", "puttan", "vaffan")
EXACT = ("cunt", "pussy", "dick", "cock", "whore", "slut", "hoe", "cum", "porn", "cocaine", "ass", "puta", "porra", "merda",
         "verga", "hure")

# известные «галлюцинации» Whisper на музыке без слов
NOISE = re.compile(r"(thank(s)? (you )?for watching|subtitles by|♪+|\[music\]|\bmusic\b|продолжение следует|субтитры)", re.I)


def available() -> bool:
    try:
        import whisper  # noqa: F401
        return True
    except Exception:                                    # noqa: BLE001
        return False


def explicit_words(text: str) -> list[str]:
    words = re.findall(r"[\w']+", text.lower())
    return sorted({w for w in words if any(w.startswith(r) for r in PREFIX)
                   or w in EXACT or (w.endswith("s") and w[:-1] in EXACT)})


def _load():
    global _model
    import whisper
    if _model is None:
        _model = whisper.load_model(MODEL, device="cpu")
    return _model


def sung(segments: list[dict]) -> list[list]:
    """Куски распознанного → [[с, по, текст]]: только то, что действительно спето.

    «Речи нет» при уверенном тексте — обычное дело для песни (вокал под бит), поэтому кусок выпадает, только когда и
    речи нет, и текст угадан (так решает и сам Whisper), или текст угадан совсем плохо. Пара слов на полминуты —
    «Thank you.» на музыке без слов — тоже не пение; мат остаётся, даже если он такой один."""
    out = []
    for sg in segments:
        sure, none = float(sg.get("avg_logprob", -9)), float(sg.get("no_speech_prob", 0))
        text, dur = NOISE.sub("", str(sg.get("text") or "")).strip(" .,!?…"), float(sg["end"]) - float(sg["start"])
        n = len(re.findall(r"\w{2,}", text))
        if not n or sure <= -1.2 or (none >= 0.6 and sure <= -0.8) or (
                dur > 8 and n / dur < SPARSE and not explicit_words(text)):
            continue
        out.append([round(float(sg["start"]), 2), round(float(sg["end"]), 2), text[:120]])
    return out


def free() -> None:
    """Отпустить модель (3 ГБ памяти): дальше идёт рендер, а новый трек — редкость."""
    global _model
    if _model is not None:
        import gc
        _model = None
        gc.collect()


def listen(path: Path) -> dict | None:
    """Трек целиком (до MAX_S секунд) → {"v", "lang", "words": [[с, по, текст]]}; None — Whisper нет."""
    if not available():
        return None
    model = _load()
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "w.wav"
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-t", f"{MAX_S:.1f}", "-i", str(path), "-ac", "1",
                        "-ar", "16000", str(wav)], check=True)
        r = model.transcribe(str(wav), fp16=False, condition_on_previous_text=False, temperature=0.0)
    words = sung(r.get("segments") or [])
    return {"v": V, "lang": r.get("language") if words else None, "words": words}


def slurs(info: dict | None) -> list[tuple[float, float]]:
    """Куски трека, которые не звучат: строки с оскорблениями по расе и т. п., с запасом 1 с. Остальной трек играет."""
    return [(max(0.0, w[0] - 1.0), w[1] + 1.0) for w in (info or {}).get("words") or []
            if any(x.startswith(SLURS) for x in explicit_words(w[2]))]


def ready(entry: dict | None) -> bool:
    """Запись трека в кэше уже разобрана этой версией."""
    return ((entry or {}).get("lyrics") or {}).get("v") == V


def spans(info: dict | None) -> list[tuple[float, float]] | None:
    """Где поют: [(с, по)] — для music.analyze(avoid=…); None — не слушали."""
    return None if info is None else [(w[0], w[1]) for w in info["words"]]


def piece(info: dict | None, start_s: float, dur_s: float) -> dict:
    """Что спето в куске ролика → {"text", "vocals", "swears", "lang"} или {"skipped": причина}."""
    if info is None:
        return {"skipped": "whisper не установлен"}
    text = " ".join(w[2] for w in info["words"] if w[0] < start_s + dur_s and w[1] > start_s)
    return {"text": text[:300], "vocals": bool(text), "swears": bool(explicit_words(text)), "lang": info["lang"]}
