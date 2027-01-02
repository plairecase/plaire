"""Карта акцентов трека: на какой доле в музыке «что-то случилось».

Бриф владельца 31.12: «Также я хочу чтобы музыка попадала под переходы». Склейки и раньше стояли на долях, но доля доле
рознь: на одной вступает бас, на другой ничего. Здесь каждой доле — оценка 0…1 и вид:

  D drop  — энергия резко выросла;  L lift — добавился слой;  H hit — одиночный сильный удар;  B break — энергия упала.

Сила удара (вся полоса и отдельно бас) и перелом (громкость, бас, яркость: такт до против такта после), всё — внутри
трека. Тут же, по долям, — то, из чего audio/pace складывает характер куска. Только librosa и numpy. Карта лежит рядом с долями
в _autoedit_state/music_cache.json и считается один раз на трек; сетка долей — та же, на которой стоит монтаж
(beat_grid.smooth).
"""
from __future__ import annotations

V = 1                      # версия карты: поменялась — считаем заново
HOP = 256
LOW_HZ = 160
NEAR_S = 0.05              # удар ищем так близко к доле
EDGE_S = 0.08              # окно спектра захватывает удар ещё до доли — «до» кончается раньше, иначе дроп «виден» на долю раньше
FRAME_S = 1 / 30 + 0.001   # склейка «в доле» — не дальше кадра
STRONG = 0.5               # с такой оценки доля — акцент
SHARE, FLOOR = 0.62, 0.25  # акцент — доля, которая сильнее 62 % долей трека и не тише этого порога
CHANGE = {"db": 5.0, "low": 7.0, "bright": 0.9}      # перелом в столько дБ (яркость — октав) — уже событие на всю шкалу
NAME = {"D": "drop", "L": "lift", "H": "hit", "B": "break"}


def chart(y, sr: int, beats: list[float]) -> dict | None:
    """Звук и доли трека → {"v", "beats", "score", "kind", и по долям: "db", "low", "perc", "hits"}; None — долей мало."""
    import librosa
    import numpy as np
    beats = [float(b) for b in beats]
    if len(beats) < 8:
        return None
    S = np.abs(librosa.stft(y, n_fft=2048, hop_length=HOP))
    P, fr = S ** 2, librosa.fft_frequencies(sr=sr, n_fft=2048)
    low = fr < LOW_HZ
    full, bass = P.sum(0) + 1e-9, P[low].sum(0) + 1e-9
    centre = (P * fr[:, None]).sum(0) / full
    harm, hit = librosa.decompose.hpss(S)
    hard, soft = (hit ** 2).sum(0), (harm ** 2).sum(0)
    db = librosa.power_to_db(librosa.feature.melspectrogram(S=P, sr=sr, n_mels=64, fmax=8000))
    lows = librosa.mel_frequencies(n_mels=64, fmax=8000) < LOW_HZ
    rise = np.maximum(0.0, np.diff(db, axis=1, prepend=db[:, :1]))
    flux = [_unit(rise.mean(0)), _unit(rise[lows].mean(0))]
    onsets = librosa.onset.onset_detect(onset_envelope=rise.mean(0), sr=sr, hop_length=HOP, units="time")
    n, at = S.shape[1], lambda t: int(round(t * sr / HOP))                                            # noqa: E731
    ib = float(np.median(np.diff(beats)))

    def mean(x, a, b):
        a, b = max(0, at(a)), min(n, max(at(a) + 1, at(b)))
        return float(np.mean(x[a:b])) if b > a else None

    def peak(x, t):
        a, b = max(0, at(t - NEAR_S)), min(n, at(t + NEAR_S) + 1)
        return float(np.max(x[a:b])) if b > a else 0.0
    turn, kinds = [], []
    for t in beats:
        was, now = [[mean(x, a, b) for x in (full, bass, centre)] for a, b in ((t - 4 * ib, t - EDGE_S), (t, t + 4 * ib))]
        if t < 2 * ib or t + 2 * ib > n * HOP / sr or None in was + now:
            turn.append(0.0)
            kinds.append((0.0, 0.0, 0.0))
            continue
        d = (10 * np.log10(now[0] / was[0]), 10 * np.log10(now[1] / was[1]), float(np.log2(now[2] / was[2])))
        kinds.append(tuple(float(v) for v in d))
        turn.append(max(abs(d[0]) / CHANGE["db"], 0.8 * abs(d[1]) / CHANGE["low"], 0.7 * abs(d[2]) / CHANGE["bright"]))
    # перелом виден на несколько долей вокруг себя — событие там, где он больше всего. Сравниваем до потолка: сильный дроп
    # упирается в него и на соседних долях, и склейка вставала бы на долю раньше него
    top = [min(1.0, v) if v >= max(turn[max(0, i - 3):i + 4]) - 1e-9 else 0.1 * min(1.0, v) for i, v in enumerate(turn)]
    punch = [0.55 * peak(flux[0], t) + 0.45 * peak(flux[1], t) for t in beats]
    raw = np.asarray([0.6 * p + 0.6 * c for p, c in zip(punch, top)])
    # в ровном бите сильна каждая доля, и акцентом стала бы половина трека: 0.5 — это сильнее, чем SHARE долей этого трека
    lo, mid, hi = (float(v) for v in np.percentile(raw, (15, 100 * SHARE, 97)))
    mid = max(mid, FLOOR)
    score = np.interp(raw, [min(lo, mid - 0.05), mid, max(hi, mid + 0.25)], [0.0, STRONG, 1.0])
    out = {"v": V, "beats": [round(b, 3) for b in beats], "score": [round(float(s), 2) for s in score],
           "kind": "".join(_kind(round(float(s), 2), c, d) for s, c, d in zip(score, top, kinds))}
    ends = beats[1:] + [beats[-1] + ib]
    out["db"] = [round(10 * float(np.log10(mean(full, a, b) or 1e-9)), 1) for a, b in zip(beats, ends)]
    out["low"] = [round((mean(bass, a, b) or 0.0) / (mean(full, a, b) or 1.0), 2) for a, b in zip(beats, ends)]
    out["perc"] = [round((h := mean(hard, a, b) or 0.0) / (h + (mean(soft, a, b) or 0.0) + 1e-9), 2) for a, b in zip(beats, ends)]
    out["hits"] = [int(((onsets >= a - 0.03) & (onsets < b - 0.03)).sum()) for a, b in zip(beats, ends)]
    return out


def _unit(x):
    """Удары внутри трека: обычный шум — 0, самые сильные — 1."""
    import numpy as np
    lo, hi = np.percentile(x, 50), np.percentile(x, 99)
    return np.clip((x - lo) / max(float(hi - lo), 1e-6), 0.0, 1.0)


def _kind(score: float, change: float, d: tuple[float, float, float]) -> str:
    if score < STRONG:
        return "."
    loud, bass, bright = d
    if change >= 0.5:
        if loud <= -2.5 or (bass <= -5.0 and loud < 0.5):
            return "B"
        if loud >= 3.5 or (bass >= 5.0 and loud >= 1.5):
            return "D"
        if loud >= 1.0 or bass >= 3.0 or bright >= 0.4:
            return "L"
    return "H"


def fits(c: dict | None, beats: list[float]) -> bool:
    """Карта — от этой сетки долей и этой версии кода."""
    return bool(c) and c.get("v") == V and len(c["beats"]) == len(beats) and abs(c["beats"][-1] - beats[-1]) < 0.01 \
        and abs(c["beats"][0] - beats[0]) < 0.01


def piece(c: dict, start: float, need: float) -> list[tuple[float, float, str]]:
    """Кусок трека с секунды start: [(доля от начала ролика, оценка, вид)]. У доли на самой границе (0,498) оценка в карте
    округлилась до «удара», а вид остался «.» — строка отчёта на ней падала, и ролик не собирался (проба 2.01)."""
    return [(round(b - start, 3), s, "H" if k == "." and s >= STRONG else k)
            for b, s, k in zip(c["beats"], c["score"], c["kind"]) if -0.02 <= b - start < need]


def at(marks: list[tuple[float, float, str]] | None, t: float, tol: float = FRAME_S) -> tuple[float, str]:
    """Акцент в момент t ролика: (оценка, вид); мимо доли — (0, «.»)."""
    near = min(marks or (), key=lambda m: abs(m[0] - t), default=None)
    return (near[1], near[2]) if near and abs(near[0] - t) <= tol else (0.0, ".")


def lag(final, source_y, sr: int, start: float, dur: float, most: float = 0.25) -> float | None:
    """Насколько музыка в готовом ролике звучит позже плана, с (сведение и AAC могут сдвинуть звук): атаки звука файла final
    против того же куска трека. None — не сошлось."""
    import subprocess
    import numpy as np
    from audio.music import run_ff
    hop = max(1, int(round(sr * 0.002)))
    try:
        raw = run_ff(["ffmpeg", "-v", "error", "-i", str(final), "-vn", "-af", "aresample=async=1:first_pts=0", "-ac", "1", "-ar", str(sr),
                      "-f", "f32le", "-"], check=True, capture_output=True).stdout
    except (subprocess.SubprocessError, OSError):
        return None
    got, want = np.frombuffer(raw, np.float32), np.asarray(source_y[int(start * sr):int((start + dur) * sr)], np.float32)

    def attacks(x):
        n = len(x) // hop
        e = np.log(np.sqrt(np.mean(x[:n * hop].reshape(n, hop) ** 2, axis=1)) + 1e-4)
        e = np.convolve(e, np.ones(5) / 5, "same")
        return np.maximum(0.0, np.diff(e, prepend=e[:1]))
    a, b = attacks(got), attacks(want)
    n, k = min(len(a), len(b)), int(most * sr / hop)
    if n < 4 * k:
        return None
    a, b = a[:n] - a[:n].mean(), b[:n] - b[:n].mean()
    corr = [float(np.dot(a[max(0, i):n + min(0, i)], b[max(0, -i):n - max(0, i)])) for i in range(-k, k + 1)]
    i = int(np.argmax(corr))
    if corr[i] < 0.2 * float(np.sqrt(np.dot(a, a) * np.dot(b, b)) + 1e-9):
        return None
    return round((i - k) * hop / sr, 3)
