"""Звук из физики: удары чехлов друг о друга синтезируются по событиям симуляции (render3d/domino.py).

Время, сила и место каждого удара — из движка, поэтому звук совпадает с картинкой до кадра и ни один удар не повторяет
другой (владелец 16.12: «SFX … повторяются»). Щелчок магнита — настоящий, вырезан из видео владельца, где чехол
закрывают (recorded_click); воздух взлёта — по скорости камеры. Только numpy и ffmpeg.
"""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

import numpy as np

SR = 48000


def _env(n: int, tau: float, attack: float = 0.0006) -> np.ndarray:
    t = np.arange(n) / SR
    return np.exp(-t / tau) * np.minimum(t / attack, 1.0)


def _band(x: np.ndarray, lo: float, hi: float) -> np.ndarray:
    """Полоса мягкими склонами (FFT) — для коротких шумовых всплесков."""
    n = len(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    g = 1 / (1 + (lo / np.maximum(f, 1e-6)) ** 4) * 1 / (1 + (f / hi) ** 4)
    return np.fft.irfft(np.fft.rfft(x) * g, n)


def tap(rng: np.random.Generator, pitch: float = 1.0, hard: float = 1.0) -> np.ndarray:
    """Один удар кожаного чехла: короткий «шлепок» кожи, сухое тело, глухой низ. ~0.16 с, моно, пик ≈ 1."""
    n = int(0.16 * SR)
    t = np.arange(n) / SR
    p = pitch * rng.uniform(0.965, 1.035)
    slap = _band(rng.standard_normal(n), 900 * p, 3600 * p * (0.8 + 0.3 * hard)) * _env(n, 0.0062, 0.0003)
    body = np.zeros(n)
    for f, tau, a in ((392, 0.021, 1.0), (735, 0.012, 0.55), (1310, 0.0075, 0.34), (2480, 0.0042, 0.16)):
        body += a * np.sin(2 * math.pi * f * p * rng.uniform(0.985, 1.015) * t + rng.uniform(0, 0.6)) * _env(n, tau)
    low = np.sin(2 * math.pi * 148 * p ** 0.5 * t * (1 + 0.10 * np.exp(-t / 0.012))) * _env(n, 0.030, 0.0015)
    x = 0.55 * slap / (np.abs(slap).max() + 1e-9) + 0.62 * body / (np.abs(body).max() + 1e-9) + 0.50 * low
    return x / np.abs(x).max()


def snap(rng: np.random.Generator, metal: float = 1.0) -> np.ndarray:
    """Магнит: два металлических диска сходятся под кожей — звонкая точка (metal) и плотный низ створки."""
    n = int(0.32 * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for f, tau, a in ((2950, 0.016, 0.75), (4430, 0.010, 0.55), (6120, 0.006, 0.30), (1180, 0.018, 0.45)):
        x += metal * a * np.sin(2 * math.pi * f * t + rng.uniform(0, 6.3)) * _env(n, tau, 0.0002)
    x += metal * 0.5 * _band(rng.standard_normal(n), 1500, 7000) * _env(n, 0.0035, 0.0001)
    x += 1.15 * np.sin(2 * math.pi * 118 * t * (1 + 0.25 * np.exp(-t / 0.010))) * _env(n, 0.052, 0.0012)
    return x / np.abs(x).max()


def recorded_click(path: Path, at: float, span: float = 0.12) -> np.ndarray | None:
    """Настоящий щелчок магнита из видео владельца: самый резкий звук рядом с секундой at. Без гула и ветра (ниже
    600 Гц), хвост гасится — остаётся только удар. Моно, пик 1; None — если резкого звука там нет."""
    x = load(path)
    if x is None:
        return None
    a, b = int(max(at - span - 0.1, 0) * SR), int((at + span + 0.1) * SR)
    m = x[a:b].mean(1)
    if len(m) < int(0.1 * SR):
        return None
    hi = _band(m, 700, 12000)
    h = 48
    e = np.sqrt((hi[:len(hi) // h * h].reshape(-1, h) ** 2).mean(1))
    lo, up = int((max(at - span, 0) * SR - a) / h), int(((at + span) * SR - a) / h)
    k = lo + int(e[lo:up].argmax())
    if e[k] < 8 * np.median(e):                                     # не щелчок, а фон
        return None
    i = max(k * h - int(0.0022 * SR), 0)
    y = _band(m, 600, 16000)[i:i + int(0.060 * SR)]
    t = np.arange(len(y)) / SR
    y = y * np.minimum(t / 0.0008, 1) * np.where(t < 0.013, 1.0, np.exp(-(t - 0.013) / 0.011))
    return y / np.abs(y).max()


def air(speed: np.ndarray, total: float, seed: int = 5) -> np.ndarray:
    """Воздух от движения камеры: speed — её скорость по времени (любой шаг, ≥ 0). Чем быстрее, тем громче и выше."""
    n = int(round(total * SR))
    v = np.interp(np.linspace(0, len(speed) - 1, n), np.arange(len(speed)), speed)
    v = v / (v.max() + 1e-9)
    rng = np.random.default_rng(seed)
    out = np.zeros((n, 2))
    for ch in (0, 1):
        w = rng.standard_normal(n)
        for lo, hi, p in ((180, 520, 1.3), (450, 1300, 1.8), (1100, 3400, 2.6)):
            b = _band(w, lo, hi)
            out[:, ch] += b / b.std() * v ** p * (1.0 if lo < 1000 else 0.62)
    return out / (np.sqrt((out[v > 0.8] ** 2).mean()) + 1e-9)       # среднеквадратичное 1 на пике скорости


def scrape(speed: np.ndarray, total: float, seed: int = 9) -> np.ndarray:
    """Кожа скользит по камню: шорох громче и ярче, пока чехол едет быстро, и стихает вместе с ним. speed — 0…1 на
    кадр (30 к/с). Стерео, пик ≈ 1."""
    n = int(round(total * SR))
    t = np.arange(n) / SR
    v = np.interp(t, np.arange(len(speed)) / 30, np.asarray(speed, float))
    out = np.zeros((n, 2))
    for c in range(2):
        rng = np.random.default_rng(seed + c)
        x = rng.standard_normal(n)
        low, high = _band(x, 260, 1100), _band(x, 1100, 4200)
        out[:, c] = low * v ** 1.1 + 0.75 * high * v ** 2.0
    grain = np.interp(t, np.arange(0, total + 0.02, 0.011), np.random.default_rng(seed).uniform(
        0.55, 1.0, len(np.arange(0, total + 0.02, 0.011))))           # зерно камня: шорох не ровный
    out *= grain[:, None]
    return out / (np.abs(out).max() + 1e-9)


def _room(x: np.ndarray, rng: np.random.Generator, wet: float = 0.16, tau: float = 0.085) -> np.ndarray:
    """Чуть воздуха вокруг сухих ударов (стерео, открытое место — короткий хвост)."""
    n = int(0.42 * SR)
    t = np.arange(n) / SR
    out = x.copy()
    m = len(x) + n
    for ch in (0, 1):
        ir = _band(rng.standard_normal(n), 250, 5200) * np.exp(-t / tau) * np.minimum(t / 0.004, 1)
        ir /= np.sqrt((ir ** 2).sum())
        w = np.fft.irfft(np.fft.rfft(x[:, ch], m) * np.fft.rfft(ir, m), m)[:len(x)]
        out[:, ch] += wet * w
    return out


def _add(buf: np.ndarray, x: np.ndarray, at: float, gain: float, pan: float = 0.0) -> None:
    i = int(round(at * SR))
    if i >= len(buf) or i + len(x) <= 0:
        return
    a = (pan + 1) * math.pi / 4                                     # равная мощность
    lo, hi = max(i, 0), min(i + len(x), len(buf))
    seg = x[lo - i:hi - i] * gain * math.sqrt(2)
    buf[lo:hi, 0] += seg * math.cos(a)
    buf[lo:hi, 1] += seg * math.sin(a)


def load(path: Path) -> np.ndarray | None:
    """Файл → стерео 48 кГц (ffmpeg)."""
    if path is None or not Path(path).exists():
        return None
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                       capture_output=True, stdin=subprocess.DEVNULL)
    x = np.frombuffer(r.stdout, np.float32).reshape(-1, 2).astype(np.float64)
    return x if len(x) else None


def chain(events: list[dict], click: float, total: float, beat: float, half_w: float = 30.0, seed: int = 11,
          real: np.ndarray | None = None, speed: np.ndarray | None = None) -> np.ndarray:
    """Дорожка фильма: удары (events: t, imp, x), щелчок в click (real — записанный магнит владельца, под ним — вес
    закрывшейся створки), воздух по скорости камеры speed.

    Удары к дропу чуть выше тоном (волна набирает), сильные доли громче, панорама — по месту чехла в сердце."""
    rng = np.random.default_rng(seed)
    buf = np.zeros((int(round(total * SR)) + SR, 2))
    imp = np.array([e["imp"] for e in events])
    ref = np.median(imp)
    t0, t1 = events[0]["t"], events[-1]["t"]
    for k, e in enumerate(events):
        u = (e["t"] - t0) / max(t1 - t0, 1e-6)
        pos = e["t"] / beat
        near = lambda q: abs(pos / q - round(pos / q)) * q * beat < 0.012           # noqa: E731
        accent = 1.0 if near(1.0) else 0.80 if near(0.5) else 0.66 if near(0.25) else 0.52
        hard = float(np.clip((e["imp"] / ref) ** 0.35, 0.8, 1.25))
        g = 0.62 * accent * hard * rng.uniform(0.93, 1.07)
        x = tap(rng, 0.90 + 0.42 * u ** 1.4, hard)
        _add(buf, x, e["t"] - 0.001, g, float(np.clip(e["x"] / half_w, -1, 1)) * 0.62)
        if e["t"] < 3.2 * beat:                                     # медленное начало: слышно, как чехол доложился
            _add(buf, tap(rng, 0.62, 0.7), e["t"] + 0.115, 0.16 * accent, float(np.clip(e["x"] / half_w, -1, 1)) * 0.5)
    buf = _room(buf, rng)
    if real is not None:
        _add(buf, real, click - 0.0022, 0.95)
        _add(buf, snap(rng, metal=0.22), click - 0.0005, 0.62)
    else:
        _add(buf, snap(rng), click - 0.0005, 0.95)
    if speed is not None:
        w = air(speed, total)
        buf[:len(w)] += 0.14 * w                                    # «вжух» отъезда: на 8–9 дБ тише музыки после дропа
    return buf[:int(round(total * SR))]


def lufs(x: np.ndarray) -> float:
    """Громкость по BS.1770 (K-фильтр во частотной области, ворота −70 и −10)."""
    n = len(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    w = 2 * math.pi * np.maximum(f, 1e-3)
    s = 1j * w
    w0, q0, g0 = 2 * math.pi * 1681.97, 0.7072, 10 ** (3.99984 / 20)
    shelf = (g0 * s ** 2 + math.sqrt(g0) * w0 / q0 * s + w0 ** 2) / (s ** 2 + w0 / q0 * s + w0 ** 2)
    w1, q1 = 2 * math.pi * 38.135, 0.5003
    hp = s ** 2 / (s ** 2 + w1 / q1 * s + w1 ** 2)
    y = np.stack([np.fft.irfft(np.fft.rfft(x[:, c]) * shelf * hp, n) for c in range(2)], -1)
    b, h = int(0.4 * SR), int(0.1 * SR)
    if n < b:
        return -99.0
    p = np.array([(y[i:i + b] ** 2).mean(0).sum() for i in range(0, n - b + 1, h)])
    ld = -0.691 + 10 * np.log10(p + 1e-12)
    g = p[ld > -70]
    if not len(g):
        return -99.0
    r = -0.691 + 10 * np.log10(g.mean()) - 10
    return float(-0.691 + 10 * np.log10(p[(ld > -70) & (ld > r)].mean()))


def limit(x: np.ndarray, ceil_db: float = -1.5) -> np.ndarray:
    """Лимитер с упреждением 4 мс: пики не выше ceil_db, без щелчков и «дыхания»."""
    c = 10 ** (ceil_db / 20)
    pk = np.abs(x).max(1)
    need = np.minimum(1.0, c / np.maximum(pk, 1e-9))
    q = int(0.004 * SR)
    pad = np.pad(need, (q, q), mode="edge")
    m = np.lib.stride_tricks.sliding_window_view(pad, 2 * q + 1).min(1)
    k = np.hanning(2 * q + 1)
    g = np.convolve(np.pad(m, (q, q), mode="edge"), k / k.sum(), mode="valid")
    rel = math.exp(-1 / (0.06 * SR))
    out = np.empty_like(g)
    v = 1.0
    for i, a in enumerate(g):                                       # отпускание 60 мс
        v = a if a < v else 1 - (1 - v) * rel if 1 - (1 - v) * rel < a else a
        out[i] = v
    return x * out[:, None]


def mix(music: np.ndarray | None, fx: np.ndarray, start: float, total: float, drop: float, snap: float | None = None,
        lead_gain_db: float = 3.0, target: float = -14.0) -> np.ndarray:
    """Музыка (с секунды start) + удары. Тихое вступление (до дропа) чуть громче; щелчку магнита (snap — чуть раньше
    дропа) музыка уступает 40 мс."""
    n = int(round(total * SR))
    out = fx[:n].copy()
    if music is not None:
        i = int(round(start * SR))
        m = music[i:i + n]
        m = np.pad(m, ((0, n - len(m)), (0, 0)))
        t = np.arange(n) / SR
        g = np.where(t < drop - 0.25, 10 ** (lead_gain_db / 20), 1.0)
        k = np.hanning(int(0.2 * SR))
        g = np.convolve(np.pad(g, len(k) // 2, mode="edge"), k / k.sum(), "same")[len(k) // 2:len(k) // 2 + n]
        snap = drop if snap is None else snap
        duck = 1 - 0.5 * np.exp(-np.maximum(t - snap, 0) / 0.016) * (t >= snap - 0.002)
        m = m * (g * duck)[:, None]
        ref = np.sqrt((m[int(drop * SR):] ** 2).mean()) + 1e-9
        out = out * 1.0 + m * (0.155 / ref)
    fade = int(0.05 * SR)
    out[-fade:] *= np.linspace(1, 0, fade)[:, None]
    out[:96] *= np.linspace(0, 1, 96)[:, None]
    for _ in range(3):
        out = limit(out * 10 ** ((target - lufs(out)) / 20))
    return out


def write(x: np.ndarray, path: Path) -> Path:
    import wave
    path.parent.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(1)
    d = (rng.random(x.shape) - rng.random(x.shape)) / 32768         # дизеринг
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x + d, -1, 1) * 32767).astype("<i2").tobytes())
    return path
