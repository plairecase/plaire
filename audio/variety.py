"""Разнообразие музыки (владелец 22.12: «Используй более разнообразную музыку»).

Очередь была одна — «какой трек дольше не звучал»: похожие треки шли подряд, а трек 3D-фильма в тот же день попал в
ролик дня. Теперь у каждого трека есть описание звука (темп, бас, яркость, ударные, тембр), и из отдохнувших берётся
самый непохожий на последние. Музыка фильмов считается прозвучавшей, а вернувшийся трек звучит другим куском.
Без случайности: репетиция ролика и сам ролик берут один и тот же трек.
"""
from __future__ import annotations

import datetime
import json
import math
from pathlib import Path

from audio.lyrics import slurs

WINDOW_S = 12.0            # описание — по самым громким секундам: их и берёт ролик
LAST = 4                   # с несколькими последними треками сравниваем новый; чем давнее, тем меньше это важно
FADE = 0.35                # на столько за каждый шаг назад сходство простительнее
AGE = 0.15                 # плюс за каждый ролик, пока трек ждёт: по кругу проходят все, а не только самые непохожие
NEVER = 0.6                # и ещё плюс треку, который не звучал ни разу
WISH = 0.2                 # и треку того характера, который просит сценарий (audio/pace): меньше полутора роликов ожидания —
#                            непохожий отдохнувший трек из-за темпа не проигрывает (бриф 31.12: «Разнообразие важнее»)
MIN_S = 9.0                # короче ролик не бывает
FILMS = "film/heard.json"  # в _autoedit_state: музыка фильмов, пишет сборка фильма
# разброс признаков у 19 треков владельца — расстояние в этих единицах
SCALE = {"tempo": 0.24, "low": 0.21, "bright": 0.80, "perc": 0.12, "onsets": 1.2}
TIMBRE = 47.0
V = 2                      # версия описания: поменялась — считаем заново (2 — темп по ровной сетке, 24.12)


def describe(y, sr: int, bpm: float | None = None) -> dict:
    """Как звучит трек: темп (октавы от 120), доля баса, яркость, доля ударных, атак в секунду, тембр."""
    import librosa
    import numpy as np
    hop = 512
    rms = librosa.feature.rms(y=y, hop_length=hop)[0]
    n = min(len(rms), int(WINDOW_S * sr / hop))
    run = np.convolve(rms ** 2, np.ones(n), mode="valid")
    a = int(run.argmax()) * hop if len(run) else 0
    x = y[a:a + n * hop]
    S = np.abs(librosa.stft(x, hop_length=hop))
    P, fr = (S ** 2).sum(1) + 1e-12, librosa.fft_frequencies(sr=sr)
    harm, hit = librosa.decompose.hpss(S)
    bpm = float(bpm or np.atleast_1d(librosa.feature.tempo(y=x, sr=sr))[0])
    while bpm < 75:                                      # 81 и 162 — один и тот же неспешный бит
        bpm *= 2
    while bpm >= 150:
        bpm /= 2
    hits = librosa.onset.onset_detect(y=x, sr=sr, hop_length=hop)
    mel = librosa.feature.mfcc(S=librosa.power_to_db(librosa.feature.melspectrogram(S=S ** 2, sr=sr)), n_mfcc=9).mean(1)
    return {"v": V, "tempo": round(math.log2(bpm / 120.0), 3), "low": round(float(P[fr < 150].sum() / P.sum()), 3),
            "bright": round(float(np.log2((P * fr).sum() / P.sum() / 500.0)), 3),
            "perc": round(float((hit ** 2).sum() / ((hit ** 2).sum() + (harm ** 2).sum() + 1e-12)), 3),
            "onsets": round(len(hits) / max(len(x) / sr, 0.1), 2), "timbre": [round(float(v), 1) for v in mel[1:]]}


def distance(a: dict | None, b: dict | None) -> float:
    """Насколько непохожи два описания: 0 — одно и то же, 1–1.5 — обычные разные треки. Нет описания — 1.2."""
    if not a or not b:
        return 1.2
    d = [((a[k] - b[k]) / s) ** 2 for k, s in SCALE.items()]
    d.append(sum((p - q) ** 2 for p, q in zip(a["timbre"], b["timbre"])) / TIMBRE ** 2)
    return math.sqrt(sum(d) / len(d))


def history(days: list[dict], films: list[dict] | None = None) -> list[dict]:
    """Что уже звучало, по порядку: [{"date", "track", "start"}] — ролики дня (used.json) и фильмы."""
    out = []
    for d in days or []:
        at = {m.get("track"): m.get("start") for m in d.get("music") or []}
        out += [{"date": str(d.get("date") or ""), "track": t, "start": at.get(t)} for t in d.get("tracks") or []]
    out += [{"date": str(f.get("date") or ""), "track": f.get("track"), "start": f.get("start")} for f in films or []
            if f.get("track")]
    return sorted(out, key=lambda h: h["date"])


def starts(heard: list[dict], name: str) -> list[float]:
    """С каких секунд трек уже звучал."""
    return [float(h["start"]) for h in heard if h["track"] == name and h.get("start") is not None]


def _gap(dur: float, busy: list) -> float:
    """Самый длинный кусок трека, свободный от busy, с."""
    at, best = 0.0, 0.0
    for a, b, *_ in sorted(busy):
        best, at = max(best, a - at), max(at, b)
    return max(best, dur - at)


def usable(entry: dict, words: bool = True) -> bool:
    """Годится ли трек по записи кэша: есть кусок не короче ролика (MIN_S) без оскорблений (lyrics.slurs), а при
    words=False — и без слов вообще. О треке ничего не известно — годится: разберём перед монтажом."""
    info, dur = entry.get("lyrics"), entry.get("dur")
    if not dur:
        return True
    busy = [] if info is None else slurs(info) if words else info["words"]
    return _gap(dur, busy) >= MIN_S - 1e-6


def order(names: list[str], heard: list[dict], entries: dict[str, dict], words: bool = True, wish: str | None = None,
          kinds: dict[str, str | None] | None = None) -> tuple[list[str], dict[str, str]]:
    """Очередь треков — первый лучше всех — и пояснение к каждому, кто готов: {имя: текст} для отчёта.

    Половина треков, звучавших последними, отдыхает. Из остальных первым идёт самый непохожий на последние (LAST), и чем
    дольше трек ждёт, тем он выше. Дальше — отдыхающие, начиная с самого давнего; в конце — негодные (usable).
    wish — какой характер музыки просит сценарий, kinds — характер каждого трека (audio/pace.of_track): небольшая прибавка WISH."""
    last: dict[str, int] = {}
    for i, h in enumerate(heard):
        last[h["track"]] = i
    good = [n for n in names if usable(entries.get(n) or {}, words)]
    recent = sorted(last, key=lambda n: -last[n])
    resting = set([n for n in recent if n in good][:len(good) // 2])
    sound = lambda n: (entries.get(n) or {}).get("sound")        # noqa: E731

    def fresh(n: str) -> float:
        far = min((distance(sound(n), sound(h)) + FADE * i for i, h in enumerate(recent[:LAST])), default=1.0)
        return far + (AGE * recent.index(n) if n in last else AGE * max(len(good), len(recent)) + NEVER) \
            + (WISH if wish and (kinds or {}).get(n) == wish else 0.0)
    ready = sorted((n for n in good if n not in resting), key=lambda n: (-fresh(n), n))
    waits = sorted(resting, key=lambda n: last[n])
    rest = sorted((n for n in names if n not in good), key=lambda n: (last.get(n, -1), n))
    note = {n: ("ещё не звучал" if n not in last else f"последний раз звучал {heard[last[n]]['date'] or 'давно'}") + (
        f", непохожесть на прошлый {distance(sound(n), sound(recent[0])):.1f}" if recent else "") for n in ready}
    return ready + waits + rest, note


def film(at: Path, name: str, track: str, start: float, date: str | None = None) -> list[dict]:
    """Музыка собранного фильма → файл FILMS: у каждого фильма одна запись, последняя. В роликах дня трек отдыхает."""
    old = json.loads(at.read_text(encoding="utf-8")) if at.exists() and at.stat().st_size else []
    day = date or datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    out = [e for e in old if e.get("film") != name] + [{"date": day, "film": name, "track": track, "start": round(float(start), 2)}]
    at.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out
