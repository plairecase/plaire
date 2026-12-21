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
