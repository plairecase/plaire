"""Доли и сильные доли трека нейросетью Beat This! (CPJKU, JKU Linz; код и веса — MIT).

Блок 2 (критик 21.12): librosa.beat_track ошибается с фазой такта (сильная доля = «каждая 4-я от начала») и иногда
с темпом вдвое. Beat This! даёт доли и сильные доли (первые доли тактов) — ролик начинается на настоящей первой
доле, склейки ложатся на сильные доли.

Пакет `beat-this` ставится в workflow (шаг «Beat This!», не встал — как раньше, librosa); веса final0 (~80 МБ)
скачиваются при первом запуске в ~/.cache/torch/hub/checkpoints и лежат в кэше Actions, в репозиторий не попадают.
"""
from __future__ import annotations

ENGINE = "beat_this"
CHECKPOINT = "final0"
_MODEL = None
_FAILED: str | None = None


def available() -> bool:
    try:
        import beat_this.inference  # noqa: F401
        return True
    except Exception:                                     # noqa: BLE001
        return False


def track(y, sr: int) -> tuple[list[float], list[float]] | None:
    """(доли, сильные доли), с, по сигналу моно; None — пакета нет или модель не загрузилась (ролик идёт на librosa)."""
    global _MODEL, _FAILED
    if _FAILED:
        return None
    try:
        import numpy as np
        if _MODEL is None:
            from beat_this.inference import Audio2Beats
            _MODEL = Audio2Beats(checkpoint_path=CHECKPOINT, device="cpu", dbn=False)
        b, d = _MODEL(np.asarray(y, dtype=np.float32), int(sr))
    except Exception as e:                                # noqa: BLE001
        _FAILED = str(e)[:120]
        print(f"  Beat This! не встал ({_FAILED}) — доли по librosa", flush=True)
        return None
    return clean([float(x) for x in b], [float(x) for x in d])


def clean(beats: list[float], downs: list[float]) -> tuple[list[float], list[float]] | None:
    """Проверка ответа: долей хватает, сильные доли — среди долей (±70 мс), их меньше. Иначе None."""
    beats, downs = sorted(beats), sorted(downs)
    if len(downs) > len(beats):                           # порядок ответа перепутан — меняем местами
        beats, downs = downs, beats
    if len(beats) < 8 or len(downs) < 2:
        return None
    near = [d for d in downs if min(abs(d - b) for b in beats) <= 0.07]
    if len(near) < 0.8 * len(downs):
        return None
    return [round(b, 3) for b in beats], [round(d, 3) for d in near]


# ------------------------------------------------------------------ сетка, на которой нейросеть сбилась
ROUGH = 0.12               # доля шагов «не как у всех»: у 15 треков владельца до 0,02, у одного — 0,64; чистые синкопы — 0,2
SURE = 0.6                 # повтор рисунка через такты: у музыки владельца от 0,96, у шума, речи и плывущих ударов до 0,24
BEAT_S = (0.375, 0.857)    # шаг доли: 160 … 70 ударов в минуту
EARLY_S = 0.022            # нарастание звука видно раньше самого удара (сверено с нейросетью на 15 треках, ± 15 мс)
HOP = 256


def rough(beats: list[float]) -> bool:
    """Шаги между долями разные: на синкопах нейросеть принимает за доли сами удары (188 BPM и «такт» в полторы доли)."""
    d = [b - a for a, b in zip(beats, beats[1:])]
    m = sorted(d)[len(d) // 2] if d else 0.0
    return bool(d) and sum(abs(x - m) > 0.15 * m for x in d) > ROUGH * len(d)


def even(y, sr: int, downs: list[float] = ()) -> tuple[list[float], list[float]] | None:
    """Ровная сетка по самому звуку: шаг — по повтору рисунка через такты, фаза — где атак больше, первая доля такта —
    где её чаще слышит нейросеть и где удар сильнее. Рисунок не повторяется — None.

    24.12: у одного трека владельца склейки и щелчок шли мимо удара до 0,2 с. На остальных 15 эта сетка совпала с
    долями нейросети (кроме одного звука на 12 с) — там она и не нужна."""
    import librosa
    import numpy as np
    top = 8000
    db = librosa.power_to_db(librosa.feature.melspectrogram(y=y, sr=sr, hop_length=HOP, n_mels=64, fmax=top))
    low, parts = librosa.mel_frequencies(n_mels=64, fmax=top) < 160, []
    for band in (np.ones(64, bool), low):
        o = np.maximum(0.0, np.diff(db[band], axis=1, prepend=db[band][:, :1])).mean(0)
        parts.append(np.minimum(o / (np.percentile(o, 99) + 1e-9), 1.5))
    hits, fr = parts[0] + parts[1], sr / HOP
    n, x = len(hits), np.arange(len(hits))
    z = hits - hits.mean()
    f = np.fft.rfft(z, 2 * n)
    ac = np.fft.irfft(f * np.conj(f))[:n]
    ac = ac / (ac[0] + 1e-9) / np.maximum(0.25, 1 - x / n)
    step = np.arange(*BEAT_S, 0.0005)
    say = -0.25 * np.abs(np.log2(step / 0.5))                     # при равных — ближе к обычному шагу
    for m, w in ((1, 0.3), (2, 0.5), (4, 1.0), (8, 1.0), (12, 0.6), (16, 0.8)):
        say = say + w * np.where(m * step * fr < 0.75 * n, np.interp(m * step * fr, x, ac), 0.0)
    if say.max() < SURE:
        return None
    p, best = step[int(np.argmax(say))], (-1.0, 0.0, 0.0)
    for q in np.arange(p * 0.99, p * 1.01, 0.0002):               # точный шаг и фаза — гребёнкой по всему треку
        at = np.arange(int(n / fr / q) - 1) * q
        for ph in np.arange(0.0, q, 0.01):
            best = max(best, (float(np.interp((ph + at) * fr, x, hits).mean()), float(q), float(ph)))
    _, q, ph = best
    grid = ph + np.arange(int((n / fr - ph) / q)) * q
    loud = np.interp(grid * fr, x, parts[1]) + 0.5 * np.interp(grid * fr, x, parts[0])
    near = lambda u: abs((u + 2) % 4 - 2)                         # noqa: E731 — долей до той же доли такта
    votes = np.array([sum(near((d - EARLY_S - ph) / q - i) < 0.25 for d in downs) for i in range(4)], float)
    power = np.array([loud[i::4].mean() for i in range(4)])
    one = int(np.argmax(votes / max(1.0, votes.sum()) + power / (power.sum() + 1e-9)))
    grid = [round(float(g) + EARLY_S, 3) for g in grid]
    return grid, grid[one::4]


def smooth(y, sr: int, beats: list[float], downs: list[float]) -> tuple[list[float], list[float], bool]:
    """(доли, первые доли, ровные ли): сбитую сетку нейросети заменяет ровная по звуку; не вышло — остаётся как есть."""
    if not rough(beats):
        return beats, downs, True
    got = even(y, sr, downs)
    return (*got, True) if got else (beats, downs, False)
