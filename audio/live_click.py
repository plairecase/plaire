"""Настоящий щелчок магнита: звук — из видео владельца, момент — из звука самого кадра.

В папке SFX звука магнита нет — на закрытии чехла звучал чужой «click», и стоял он на глаз (55 % плана). Теперь:
• звук вырезается при запуске из ролика владельца, где чехол закрывают (config.json → real_click), под ним — вес
  створки (audio.physics.snap); в репозиторий и в папку SFX ничего не пишем;
• если в звуке самого плана слышно закрытие, щелчок ставится ровно на этот кадр.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from audio import physics

NAME = "real_magnet_click.wav"
HOP = 48                                                  # 1 мс
FLOOR = 10.0                                              # щелчок громче обычного фона плана во столько раз
SECOND = 1.6                                              # и громче любого другого резкого звука плана
EDGE = 0.10                                               # с, ближе к краям плана не ищем: удар склейки, начало записи


def find(path: Path, a: float, b: float) -> float | None:
    """Момент щелчка в звуке видео между секундами a и b. None — тишина, музыка, голос или щелчков несколько."""
    x = physics.load(path)
    if x is None:
        return None
    m = x[int(max(a, 0) * physics.SR):int(b * physics.SR)].mean(1)
    if len(m) < int(0.4 * physics.SR):
        return None
    hi = physics._band(m, 1500, 12000)
    e = np.sqrt((hi[:len(hi) // HOP * HOP].reshape(-1, HOP) ** 2).mean(1))
    edge = int(EDGE * 1000)
    w = e[edge:len(e) - edge]
    if len(w) < 100 or w.max() < 1e-4:
        return None
    k = int(w.argmax())
    rest = np.concatenate([w[:max(k - 90, 0)], w[k + 90:]])
    if w[k] < FLOOR * np.median(w) or (len(rest) and w[k] < SECOND * rest.max()):
        return None
    # начало удара — первая миллисекунда, где звук уже в половину пика
    while k > 0 and w[k - 1] > 0.5 * w[k]:
        k -= 1
    return round(max(a, 0) + (k + edge) / 1000, 3)


def build(src: Path, at: float, out: Path) -> bool:
    """Щелчок из видео src у секунды at + вес створки под ним → wav. False — резкого звука там нет."""
    real = physics.recorded_click(src, at)
    if real is None:
        return False
    low = physics.snap(np.random.default_rng(7), metal=0.0)
    n = max(len(real), len(low))
    y = np.zeros(n)
    y[:len(low)] += 0.42 * low
    y[:len(real)] += 0.80 * real
    y = np.tanh(1.7 * y / np.abs(y).max())                 # плотнее при том же пике: щелчок слышно поверх музыки
    y = 0.89 * y / np.abs(y).max()
    physics.write(np.stack([y, y], 1), Path(out))
    return True


def sync(cues: list[dict], clips: list[dict], segments: list, fps: int, path_of, log=print) -> int:
    """Магнит на закрытии — в тот кадр, где чехол щёлкнул на самом деле. path_of(имя) → файл исходника.
    Сколько звуков сдвинуто."""
    n = 0
    for c in cues:
        if c["kind"] != "magnet" or c.get("t3d"):
            continue
        for sg, cl in zip(segments, clips):
            t0, t1 = cl["from"] / fps, (cl["from"] + cl["durationInFrames"]) / fps
            if not t0 <= c["t"] < t1 or getattr(sg, "reverse", False) or cl.get("lib3d"):
                continue
            slow = getattr(sg, "slow", 1.0) or 1.0
            if slow < 0.999:                              # слоумо берёт середину куска
                from render import slowmo
                a, part = slowmo.window(sg.src_start, sg.src_dur, slow)
            else:
                a, part = sg.src_start, sg.src_dur
            try:
                at = find(path_of(sg.name), a, a + part)
            except Exception as e:                        # noqa: BLE001 — без звука исходника щелчок остаётся на месте
                log(f"  щелчок магнита: звук {sg.name} не прочитан ({type(e).__name__})")
                break
            if at is None:
                log(f"  щелчок магнита: в звуке {sg.name} закрытия не слышно — остаётся на {c['t']:.2f} с")
                break
            new = round(t0 + (at - a) / slow, 3)
            if t0 + 0.05 <= new <= t1 - 0.05:
                log(f"  щелчок магнита: {c['t']:.2f} → {new:.2f} с — по звуку закрытия в {sg.name}")
                c["t"], c["live"] = new, True
                n += 1
            break
    return n
