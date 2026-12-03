"""Слова в музыке — Whisper (OpenAI, открытая модель, локально на процессоре).

Треки в папке Music часто взяты из TikTok, в них бывает вокал. Перед монтажом слушаем тот кусок трека,
который пойдёт в ролик: если в нём мат, оскорбления или откровенные слова — трек не берём (бренд, правила
площадок). Что спето — пишем в отчёт. Нет Whisper — проверка пропускается, ролик делается как раньше.
"""
from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path

MODEL = "base"
_model = None
_cache: dict[tuple[str, float], dict] = {}

# мат, оскорбления, откровенное: такие слова под роликом бренда не нужны.
# PREFIX — по началу слова (fucking, shitty…); EXACT — слово целиком или с -s (иначе «cumbersome», «cockpit»)
PREFIX = ("fuck", "motherf", "shit", "bitch", "nigg", "faggot", "хуй", "пизд", "ебат", "ебан", "бля", "сука")
EXACT = ("cunt", "pussy", "dick", "cock", "whore", "slut", "hoe", "cum", "porn", "retard", "cocaine", "ass")

# известные «галлюцинации» Whisper на музыке без слов
NOISE = re.compile(r"(thank(s)? (you )?for watching|subtitles by|♪+|\[music\]|music)", re.I)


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


def check(path: Path, start_s: float, dur_s: float) -> dict:
    """→ {"text": спето, "vocals": bool, "explicit": [...], "lang": код} или {"skipped": причина}."""
    key = (str(path), round(start_s, 1))
    if key in _cache:
        return _cache[key]
    if not available():
        return {"skipped": "whisper не установлен"}
    global _model
    import whisper
    if _model is None:
        _model = whisper.load_model(MODEL, device="cpu")
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td) / "w.wav"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", f"{max(0.0, start_s):.2f}", "-t", f"{dur_s:.2f}",
                        "-i", str(path), "-ac", "1", "-ar", "16000", str(wav)], check=True)
        r = _model.transcribe(str(wav), fp16=False, condition_on_previous_text=False, temperature=0.0)
    segs = [s for s in r.get("segments", []) if s.get("no_speech_prob", 0) < 0.6 and s.get("avg_logprob", -9) > -1.2]
    text = " ".join(s["text"].strip() for s in segs)
    text = NOISE.sub("", text).strip(" .,!?")
    out = {"text": text[:300], "vocals": bool(re.search(r"\w{2,}", text)), "explicit": explicit_words(text),
           "lang": r.get("language")}
    _cache[key] = out
    return out
