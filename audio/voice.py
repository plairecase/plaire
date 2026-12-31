"""Голос в ролике: движок, обработка, сведение с музыкой.

Бриф владельца 31.12: «Я хочу чтобы была voice озвучка, но не на всех видео, а на тех, где агенты считают самым логичным».
Кому голос идёт и когда звучит каждая фраза, решает planner/voice; здесь — сам звук:

* speak — единственное место, где есть движок. Kokoro-82M (веса Apache-2.0) считает на процессоре, без ключей. Модель и пакет
  ставятся, только если в запуске есть озвученный ролик (setup), и в репозиторий не попадают: phonemizer и espeak-ng (GPL-3)
  мы только запускаем;
* dress — срез ниже 80 Гц, лёгкая компрессия, без реверберации; три фразы ролика одной громкости;
* bed и join — музыка под голосом сразу тише и ровная до самого затухания. Под каждую фразу она не ныряет (владелец 04.12:
  «музыка волнами, то громче, то тише»).
"""
from __future__ import annotations

import hashlib
import importlib
import importlib.util
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

import numpy as np

from audio import physics

ROOT = Path(__file__).resolve().parent.parent
NAME = "af_heart"            # один голос на бренд: владелец выбрал его по образцам 31.12 («3 голос»), другие не чередуем
HOME = Path(os.environ.get("KOKORO_HOME") or Path.home() / ".cache" / "kokoro")
PACKAGES = ("kokoro-onnx==0.7.0", "phonemizer==3.6.0", "espeakng-loader==0.2.4", "dlinfo==2.0.0")
FROM = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
FILES = {"kokoro-v1.0.onnx": "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
         "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"}
LOW_HZ = 80                  # ниже у голоса только гул
EDGE_DB, EDGE_S = -40.0, 0.012                            # тишина по краям фразы и длина спада на них
RATIO, KNEE_DB = 2.0, 6.0    # лёгкая компрессия: громче обычного уровня фразы — вдвое плотнее
TURN_HZ = (180.0, 320.0)     # поворот фазы: у голоса пики в одну сторону, после него они ниже, а на слух то же самое
CREST = 8.5                  # дБ: пик фразы над её громкостью
PEAK = -2.7                  # дБTP: голос вместе с музыкой в готовом ролике не выше. Иначе общий ограничитель (music.master, потолок
#                              −2 dBTP) прижимал бы под словами и музыку — на 2–4 дБ, те самые «волны» (замер 31.12)
FLOOR, SPARE = 0.25, 0.45    # доля потолка, которая остаётся голосу под пиком музыки / под ударом 3D-сцены
SFX_UNDER = 3.0              # дБ: любой звук, кроме щелчка, тише голоса хотя бы на столько
_engine = None


# ------------------------------------------------------------------ движок
def _sum(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for part in iter(lambda: f.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def ready() -> bool:
    """Пакет стоит и файлы модели на месте (сумму сверяет setup, когда кладёт их туда)."""
    return importlib.util.find_spec("kokoro_onnx") is not None and all((HOME / f).exists() for f in FILES)


def setup(log=print) -> bool:
    """Поставить Kokoro: пакет — под закреплённые версии проекта (requirements.txt их не отдаст), модель — из релиза, с проверкой
    суммы. False — не встал: ролик выходит без голоса."""
    try:
        if importlib.util.find_spec("kokoro_onnx") is None:
            r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", *PACKAGES, "-c", str(ROOT / "requirements.txt")],
                               capture_output=True, text=True, timeout=600)
            if r.returncode:
                raise RuntimeError("pip: " + (r.stderr.strip().splitlines() or ["?"])[-1][:160])
            importlib.invalidate_caches()
        HOME.mkdir(parents=True, exist_ok=True)
        for name, want in FILES.items():
            at = HOME / name
            if at.exists() and _sum(at) == want:
                continue
            part = at.with_suffix(".part")
            with urllib.request.urlopen(FROM + name, timeout=120) as src, part.open("wb") as dst:
                while chunk := src.read(1 << 20):
                    dst.write(chunk)
            if _sum(part) != want:
                part.unlink()
                raise RuntimeError(f"{name}: сумма не совпала")
            part.replace(at)
        return ready()
    except Exception as e:                                   # noqa: BLE001 — голос — дополнение: день из-за него не теряем
        log(f"  голос: движок не встал ({type(e).__name__}: {str(e)[:200]})")
        return False


def clean(text: str, say: dict | None = None) -> str:
    """Надпись → что произносит голос: те же слова без « / », словарь произношения — целыми словами ({"POV": "P O V"})."""
    out = " ".join(text.replace("/", " ").split())
    for word, how in (say or {}).items():
        if not word.startswith("_"):
            out = re.sub(rf"(?<!\w){re.escape(word)}(?!\w)", how, out)
    return out


def speak(text: str, voice: str = NAME, speed: float = 1.0) -> np.ndarray:
    """Одна фраза → моно 48 кГц, без тишины по краям. Другой движок — меняется только эта функция.
    Каждую строку просим отдельно: на пробе 31.12 интонация шире (8,4 полутона против 6,7), чем у трёх строк одним
    запросом, и нарезать по паузам не надо — в «I carry condoms. Judge me.» самая длинная пауза внутри строки."""
    global _engine
    from scipy.signal import resample_poly
    if _engine is None:
        from kokoro_onnx import Kokoro
        _engine = Kokoro(str(HOME / "kokoro-v1.0.onnx"), str(HOME / "voices-v1.0.bin"))
    x, sr = _engine.create(text, voice=voice, speed=float(speed), lang="en-us")
    return trim(resample_poly(np.asarray(x, np.float64).reshape(-1), physics.SR, sr))


# ------------------------------------------------------------------ обработка фразы
def trim(x: np.ndarray) -> np.ndarray:
    """Без тишины по краям, со спадом на концах: длина фразы — это длина слов."""
    n = int(0.01 * physics.SR)
    e = np.sqrt(np.convolve(x ** 2, np.ones(n) / n, "same"))
    on = np.flatnonzero(e > e.max() * 10 ** (EDGE_DB / 20)) if len(x) and e.max() > 0 else []
    if not len(on):
        raise ValueError("голос: пустая фраза")
    m = int(EDGE_S * physics.SR)
    y = x[max(0, on[0] - m):on[-1] + m].copy()
    ramp = np.linspace(0, 1, min(m, len(y) // 2))
    y[:len(ramp)] *= ramp
    y[len(y) - len(ramp):] *= ramp[::-1]
    return y


def _tops(x: np.ndarray) -> np.ndarray:
    """Пик у каждого отсчёта вместе с тем, что между отсчётами (true peak, ×4)."""
    from scipy.signal import resample_poly
    y = np.abs(resample_poly(x, 4, 1, axis=0))
    y = np.pad(y if y.ndim == 1 else y.max(1), (2, 2))[:4 * len(x)]                    # окно вокруг своего отсчёта
    return y.reshape(-1, 4).max(1)


def _limit(x: np.ndarray, top, look_s: float = 0.008) -> np.ndarray:
    """Пики не выше top (число или кривая), без щелчков: усиление убирается заранее и плавно."""
    from scipy.ndimage import minimum_filter1d, uniform_filter1d
    n = 2 * int(look_s * physics.SR) + 1
    need = np.minimum(1.0, top / np.maximum(_tops(x), 1e-9))
    return x * uniform_filter1d(minimum_filter1d(need, n, mode="nearest"), n, mode="nearest")


def loud(x: np.ndarray) -> float:
    """Громкость фразы (моно), LUFS — как её слышно в стерео."""
    n = int(0.45 * physics.SR)
    return physics.lufs(np.repeat((x if len(x) >= n else np.pad(x, (0, n - len(x))))[:, None], 2, 1))


def dress(x: np.ndarray, target: float) -> np.ndarray:
    """Фраза в ролик: срез гула, лёгкая компрессия, громкость target LUFS, пики — не выше CREST над ней. Без реверберации."""
    n = len(x)
    f = np.fft.rfftfreq(n, 1 / physics.SR)
    s = 1j * f
    turn = np.prod([(s ** 2 - h * s + h ** 2) / (s ** 2 + h * s + h ** 2) for h in TURN_HZ], 0)        # меняет только фазу
    y = np.fft.irfft(np.fft.rfft(x) * turn / (1 + (LOW_HZ / np.maximum(f, 1e-6)) ** 6), n)
    w = int(0.02 * physics.SR)
    env = 10 * np.log10(np.convolve(y ** 2, np.hanning(w) / np.hanning(w).sum(), "same") + 1e-12)
    over = env - np.percentile(env[env > env.max() - 30], 50)                                    # над обычным уровнем фразы
    soft = np.where(over <= -KNEE_DB / 2, 0.0, np.where(over >= KNEE_DB / 2, over, (over + KNEE_DB / 2) ** 2 / (2 * KNEE_DB)))
    y = y * 10 ** (-soft * (1 - 1 / RATIO) / 20)
    for _ in range(4):                                       # после пиков громкость чуть меньше — добираем
        y = _limit(y * 10 ** ((target - loud(y)) / 20), 10 ** ((target + CREST) / 20))
        if abs(target - loud(y)) < 0.1:
            break
    return y


# ------------------------------------------------------------------ сведение с музыкой
def join(music: np.ndarray, phrases: list[dict], under_db: float, target: float = -14.0,
         others: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Кусок музыки и фразы [{"t", "x"}] → (музыка под голосом, дорожка голоса), обе стерео. Голос — в громкость самого куска, музыка
    ниже его на under_db целиком: одно число на весь ролик, поэтому «волн» нет. Пикам голоса место оставляем заранее, вместе с
    музыкой и звуками (others) под ними (target — громкость готового ролика): ограничителю в конце прижимать нечего."""
    level, bed = physics.lufs(music), music * 10 ** (under_db / 20)
    got = []
    for p in phrases:
        x, at = dress(p["x"], level), int(round(p["t"] * physics.SR))
        got.append([at, x[:max(0, len(bed) - at)]])

    def track() -> np.ndarray:
        said = np.zeros_like(bed)
        for at, x in got:
            said[at:at + len(x)] += x[:, None]
        return said

    high = _tops(bed if others is None else bed + others)
    for _ in range(8):
        top = 10 ** ((PEAK - (target - physics.lufs(bed + track()))) / 20)
        for g in got:
            at, x = g
            free = np.maximum(top - high[at:at + len(x)], FLOOR * top)
            g[1] = _limit(x * 10 ** ((level - loud(x)) / 20), free)
    return bed, track()


def _strong(x: np.ndarray, share: float) -> float:
    """Сила звука, дБ: окна по 50 мс, share-й процентиль."""
    m, n = (x if x.ndim == 1 else x.mean(1)), int(0.05 * physics.SR)
    m = np.pad(m, (0, -len(m) % n))
    e = 10 * np.log10((m.reshape(-1, n) ** 2).mean(1) + 1e-12)
    return float(np.percentile(e[e > e.max() - 30], share))


def under(cues: list[dict], sfx_dir: Path, said: np.ndarray, under_db: float) -> list[dict]:
    """Звуки, кроме щелчка: тише вместе с музыкой и не громче голоса − SFX_UNDER (most_db — потолок и для удара 3D-сцены, его
    громкость считает live_click.over_music)."""
    top, out = _strong(said, 90) - SFX_UNDER, []
    for c in cues:
        if c.get("shut"):
            out.append(c)
            continue
        g, most = float(c.get("gain_db", -6)) + under_db, 99.0
        try:
            x = physics.load(Path(sfx_dir) / (c.get("wav") or c["file"]))
        except Exception:                                    # noqa: BLE001 — не прочитался: просто тише, как музыка
            x = None
        if x is not None and len(x) and np.abs(x).max() > 0:
            most = round(top - _strong(x, 100), 1)
        out.append({**c, "gain_db": round(min(g, most), 1), "most_db": most})
    return out


def together(music: np.ndarray, phrases: list[dict], cues: list[dict], sfx_dir: Path, under_db: float):
    """Всё, что звучит под голосом, по местам: (музыка, дорожка голоса, звуки с новой громкостью)."""
    from audio import live_click, mix
    _, said = join(music, phrases, under_db)
    cues, others = under(cues, sfx_dir, said, under_db), np.zeros_like(music)
    # громкость удара 3D-сцены — от музыки: место под потолком пиков оставляем уже под неё, иначе удару пришлось бы стать тише
    for c in live_click.over_music(cues, music * 10 ** (under_db / 20), sfx_dir, voice=said, room=1 - SPARE, log=lambda *_: None)[0]:
        x = None if c.get("shut") else physics.load(Path(sfx_dir) / (c.get("wav") or c["file"]))
        if x is None:
            continue
        ms, cut = mix.chain(c, sfx_dir)                      # тот же кусок файла и то же место, что у сведения
        a, b = (int(float(v) * physics.SR) for v in re.search(r"atrim=([\d.]+):([\d.]+)", cut).groups())
        at = int(ms / 1000 * physics.SR)
        x = x[a:b][:max(0, len(others) - at)]
        others[at:at + len(x)] += x * 10 ** (c["gain_db"] / 20)
    return *join(music, phrases, under_db, others=others), cues


def even(before: np.ndarray, after: np.ndarray, skip: list[float], fade_s: float = 0.8) -> float:
    """На сколько дБ гуляет усиление готового звука против сведённого: ограничитель пиков прижимает и музыку. Щелчки (skip) и
    затухание в конце не в счёт."""
    k, n = min(len(before), len(after)), int(0.05 * physics.SR)
    b, a = before[:k].mean(1), after[:k].mean(1)
    f = np.fft.irfft(np.fft.rfft(a, 2 * k) * np.conj(np.fft.rfft(b, 2 * k)))[:n]          # ограничитель отдаёт звук чуть позже
    a = np.roll(a, -int(np.argmax(f)))
    k //= n
    b, a = b[:k * n].reshape(k, n), a[:k * n].reshape(k, n)
    e, t = (b ** 2).sum(1), (np.arange(k) + 0.5) * 0.05
    ok = (e > e.max() * 1e-5) & (t < k * 0.05 - fade_s)
    for x in skip:
        ok &= (t < x - 0.1) | (t > x + 0.25)
    if not ok.any():
        return 0.0
    g = 20 * np.log10(np.maximum((a * b).sum(1)[ok] / e[ok], 1e-6))
    return round(float(g.max() - g.min()), 2)


if __name__ == "__main__":       # python -m audio.voice — поставить движок заранее (workflow: только если голос в запуске нужен)
    raise SystemExit(0 if setup() else 1)
