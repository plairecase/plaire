"""Живой голос: человек начитывает строки роликов, система находит их в записи и ставит в ролик вместо ИИ-голоса.

Владелец 31.12: «и как сделать так, чтобы не было ai generated метки при голосе?» → «Живой голос, без метки».

* запись — любой звуковой файл в папке Voice на Диске: одна общая на весь список или по одной на ролик, имя не важно. Папку
  система только читает;
* новую запись один раз слушает Whisper (он уже стоит в сборке ради слов в музыке) и находит в ней строки запаса
  (agents/bank.json) — по словам, а не по порядку. Сбились и сказали ещё раз — берётся последний раз. Где какая строка, лежит в
  _autoedit_state/voice/index.json;
* голос в ролике — одного человека: все три строки из одного файла, самого нового, где они есть все;
* звук не меняем: шум комнаты слегка тише, дальше та же обработка, что была у ИИ-голоса (audio/voice.dress). Строка чуть длиннее
  плана — ускоряем не больше чем на speed_max, высота голоса прежняя.
"""
from __future__ import annotations

import difflib
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from audio import physics

NAME = "live"
V = 1                        # версия разбора: старые записи слушаем заново
SOUND = (".m4a", ".mp3", ".wav", ".aac", ".ogg", ".opus", ".flac", ".caf", ".amr", ".mp4", ".mov", ".webm", ".3gp")
MODEL = "base.en"            # речь в микрофон — не песня: маленькой модели хватает, слушает быстрее самой записи
SAME = 0.86                  # насколько услышанное должно совпасть со строкой (по буквам)
PAUSE_S = 0.25               # тишина не короче — граница фразы
INNER_S = 1.0                # пауза внутри одной строки не длиннее
PAD_S = (0.05, 0.08)         # запас до и после фразы: тихие согласные ниже порога
CTA = "Link in bio."         # последняя фраза ролика (config.voice.cta): её ищем в каждой записи вместе со строками запаса
PROMPT = "A condom case. My condom case. Eco-leather. Cognac or black? Link in bio."
MAX_S = 1800.0
CLEAN = "highpass=f=70,afftdn=nr=8:nf=-45:tn=1"          # гул и ровный шум комнаты — слегка
_model = None
_index: dict = {}
_sound: dict[str, np.ndarray] = {}
NUMBERS = {"1": "one", "2": "two", "3": "three", "4": "four", "5": "five"}


def words(text: str) -> list[str]:
    return [NUMBERS.get(w, w) for w in re.findall(r"[a-z0-9']+", str(text).lower().replace("’", "'").replace("-", " "))]


def key(text: str) -> str:
    return " ".join(words(text))


# ------------------------------------------------------------------ запись → где какая строка
def match(heard: list[dict], lines: list[str]) -> dict[str, list[list[float]]]:
    """heard — фразы записи между паузами [{"t": что услышано, "a", "b"}]; lines — строки запаса. → {строка: [[с, по], …]} по порядку
    записи. Строка — одна фраза или несколько подряд («Hear me out:», «Slim. Magnetic.»); кусок длинной строки за короткую не
    считаем: место занимает лучшая и самая длинная."""
    hs, found = [{**x, "k": "".join(words(x["t"]))} for x in heard], []
    for line in dict.fromkeys(map(key, lines)):
        want = line.replace(" ", "")
        for i in range(len(hs)):
            got = ""
            for j in range(i, min(len(hs), i + len(line.split()))):
                if j > i and hs[j]["a"] - hs[j - 1]["b"] > INNER_S:
                    break
                got += hs[j]["k"]
                if len(got) > 1.5 * len(want):
                    break
                r = difflib.SequenceMatcher(None, want, got, autojunk=False).ratio()
                if hs[i]["k"] and hs[j]["k"] and r >= SAME:
                    found.append((r, i, j, line))
    out, busy = {}, set()
    for r, i, j, line in sorted(found, key=lambda x: (-(x[0] >= 0.97), -len(x[3]), -x[0])):
        if not busy & set(range(i, j + 1)):
            busy |= set(range(i, j + 1))
            out.setdefault(line, []).append([hs[i]["a"], hs[j]["b"]])
    return {k: sorted(v) for k, v in out.items()}


def pcm(path: Path, sr: int = physics.SR, tidy: bool = True) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-t", f"{MAX_S:.0f}", "-i", str(path), "-vn", *(["-af", CLEAN] if tidy else []),
                          "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def _levels(x: np.ndarray) -> np.ndarray:
    """Громкость каждых 10 мс, дБ."""
    n = physics.SR // 100
    e = (x[:len(x) // n * n].reshape(-1, n) ** 2).mean(1)
    return 10 * np.log10(np.convolve(e, np.ones(3) / 3, "same") + 1e-12)


def phrases(x: np.ndarray) -> list[list[float]]:
    """Где говорят: [[с, по], …] — между паузами от PAUSE_S. Порог — по самой записи: между её тишиной и её голосом."""
    if len(x) < physics.SR // 5:
        return []
    e = _levels(x)
    quiet, loud = np.percentile(e, 12), np.percentile(e, 92)
    if loud - quiet < 8:                                      # одна тишина или сплошной шум
        return []
    on = np.flatnonzero(e > quiet + max(5.0, 0.3 * (loud - quiet)))
    runs = np.split(on, np.flatnonzero(np.diff(on) > PAUSE_S * 100) + 1)
    runs = [(r[0] / 100, (r[-1] + 1) / 100) for r in runs if len(r) >= 9]                  # короче 0.1 с — стук, а не слово
    out = []
    for k, (a, b) in enumerate(runs):                         # тихие начала и концы слов («h», «t», «s») — в запасе у краёв
        before = a - runs[k - 1][1] if k else a
        after = runs[k + 1][0] - b if k + 1 < len(runs) else len(x) / physics.SR - b
        out.append([round(a - min(PAD_S[0], before / 2), 3), round(b + min(PAD_S[1], after / 2), 3)])
    return out


def quality(x: np.ndarray, spans: list[list[float]]) -> dict:
    """Насколько голос громче тишины вокруг (дБ) и есть ли перегруз — чтобы сказать владельцу, стоит ли перезаписать."""
    e = _levels(x)
    on = np.zeros(len(e), bool)
    for a, b in spans:
        on[int(a * 100):int(b * 100)] = True
    if not on.any() or on.all():
        return {}
    return {"over_noise_db": round(float(np.percentile(e[on], 70) - np.percentile(e[~on], 50)), 1),
            "clipped": bool((np.abs(x) > 0.985).mean() > 2e-4)}


def hear(x: np.ndarray, spans: list[list[float]]) -> list[dict]:
    """Каждая фраза → что сказано. Слушаем по одной: времена слов у Whisper плывут на полсекунды, а паузы видны по самому звуку.
    Whisper в сборке уже стоит (audio/lyrics); здесь — его маленькая английская модель."""
    global _model
    import whisper
    from scipy.signal import resample_poly
    if _model is None:
        _model = whisper.load_model(MODEL, device="cpu")
    out, low = [], resample_poly(x, 1, physics.SR // 16000).astype(np.float32)
    for a, b in spans:
        part = whisper.pad_or_trim(np.pad(low[int(a * 16000):int(b * 16000)], (3200, 0)))
        r = whisper.decode(_model, whisper.log_mel_spectrogram(part, _model.dims.n_mels),
                           whisper.DecodingOptions(language="en", without_timestamps=True, fp16=False, prompt=PROMPT))
        out.append({"t": r.text.strip()[:120], "a": a, "b": b})
    return out


def cta(cfg: dict) -> str:
    return str((cfg.get("voice") or {}).get("cta") or CTA)


def lines_of(items: list[dict]) -> list[str]:
    return [e[k] for e in items for k in ("hook", "inside", "inside_short", "end") if e.get(k)]


def _named(drive, folder: str) -> str | None:
    """Папка, названная чуть иначе: Диск различает «Voice» и «voice», а человек — нет."""
    return next((x for x in drive.list_dirs("") if x != folder and x.strip().lower() in (folder.lower(), "голос")), None)


def sync(drive, cfg: dict, items: list[dict], log=print, listen=hear) -> dict:
    """Прочитать папку Voice: новые записи послушать, строки запомнить. → индекс (он же остаётся в модуле для speak и has).
    Без новых файлов — одно чтение списка. Сломанный файл не мешает остальным."""
    global _index
    folder, at = cfg["drive"].get("voice") or "Voice", f"{cfg['drive']['state']}/voice/index.json"
    old, files = drive.read_json(at, {}) or {}, {}
    try:
        there = drive.list_files(folder, missing_ok=True)
        if not there and (other := _named(drive, folder)):
            folder, there = other, drive.list_files(other, missing_ok=True)
        there = [f for f in there if str(f["Name"]).lower().endswith(SOUND)]
    except Exception as e:                                    # noqa: BLE001 — Диск занят: работаем по тому, что уже знаем
        log(f"  живой голос: папка {folder} не прочиталась ({type(e).__name__})")
        _index = old
        return _index
    known, all_lines = old.get("files") or {}, [*lines_of(items), cta(cfg)]
    for f in sorted(there, key=lambda f: str(f.get("ModTime") or "")):
        was, mark = known.get(f["Name"]) or {}, {"size": f.get("Size"), "time": f.get("ModTime"), "v": V}
        heard = was.get("heard") if all(was.get(k) == x for k, x in mark.items()) else None
        try:
            if heard is None:
                with tempfile.TemporaryDirectory() as td:
                    x = pcm(drive.download(folder, f["Name"], Path(td) / f"voice{Path(f['Name']).suffix.lower()}", file_id=f.get("ID")))
                    heard = listen(x, phrases(x))
                    got = match(heard, all_lines)
                    was = {"quality": quality(x, [[h["a"], h["b"]] for h in heard])}
                    log(f"  живой голос: «{f['Name']}» — строк найдено: {len(got)}" + (f", {was['quality']}" if was["quality"] else ""))
            files[f["Name"]] = {**mark, "heard": heard, "quality": was.get("quality") or {}, "lines": match(heard, all_lines)}
        except Exception as e:                                # noqa: BLE001
            log(f"  живой голос: «{f['Name']}» не разобран ({type(e).__name__}: {str(e)[:120]})")
    _index = {"folder": folder, "files": files}
    if _index != old:
        drive.write_json(at, _index)
    return _index


def load(drive, cfg: dict) -> dict:
    """Что уже записано — без прослушивания (вечером агентам нужен только список)."""
    global _index
    _index = drive.read_json(f"{cfg['drive']['state']}/voice/index.json", {}) or {}
    return _index


def use(index: dict | None) -> None:
    """Подставить готовый индекс (пробы и тесты)."""
    global _index
    _index = index or {}
    _sound.clear()


# ------------------------------------------------------------------ что записано
def source(lines: list[str]) -> str | None:
    """Файл, где есть все эти строки (один голос на ролик); таких несколько — самый новый."""
    ks = [key(t) for t in lines]
    got = [(str(f.get("time") or ""), n) for n, f in (_index.get("files") or {}).items() if all(k in (f.get("lines") or {}) for k in ks)]
    return max(got)[1] if got and ks else None


def recorded(e: dict) -> bool:
    """Шутка запаса начитана: хук, развязка и хотя бы одна из двух строк «внутри»."""
    return any(source([e["hook"], e[k], e["end"]]) for k in ("inside", "inside_short") if e.get(k))


# ------------------------------------------------------------------ звук
def fetch(drive, cfg: dict, name: str) -> np.ndarray:
    if name not in _sound:
        with tempfile.TemporaryDirectory() as td:
            path = drive.download(_index.get("folder") or cfg["drive"].get("voice") or "Voice", name, Path(td) / f"voice{Path(name).suffix.lower()}")
            _sound[name] = pcm(path)
    return _sound[name]


def cut(x: np.ndarray, a: float, b: float) -> np.ndarray:
    """Строка из записи: края — в тишине, со спадом, чтобы шум комнаты не обрывался щелчком."""
    y = x[int(a * physics.SR):int(b * physics.SR)].copy()
    n = min(int(0.03 * physics.SR), len(y) // 4)
    if n < 1:
        raise ValueError("живой голос: строка пустая")
    ramp = np.sin(np.linspace(0, np.pi / 2, n)) ** 2
    y[:n] *= ramp
    y[-n:] *= ramp[::-1]
    return y


def pick(at: dict[str, list[list[float]]], lines: list[str], hooks: set[str]) -> list[list[float]]:
    """Где в записи строки этого ролика (три и, если записан, призыв). Хук — последний раз, как сказан; ответ и развязка — те, что сказаны следом за ним, до
    хука другого ролика (сбились и повторили — последний раз): «A condom case.» звучит в записи много раз и каждый раз по-своему."""
    one, *rest = map(key, lines)
    start = at[one][-1]
    stop = min((a for k, v in at.items() if k in hooks and k != one for a, _ in v if a > start[0]), default=9e9)
    near = lambda k: ([p for p in at[k] if start[0] < p[0] < stop] or [min(at[k], key=lambda p: abs(p[0] - start[0]))])[-1]     # noqa: E731
    return [start, *map(near, rest)]


def faster(x: np.ndarray, speed: float) -> np.ndarray:
    """Чуть быстрее, высота голоса прежняя."""
    if abs(speed - 1) < 0.005:
        return x
    raw = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-f", "f32le", "-ar", str(physics.SR), "-ac", "1", "-i", "-", "-af",
                          f"atempo={speed:.3f}", "-f", "f32le", "-ar", str(physics.SR), "-ac", "1", "-"], input=x.astype(np.float32).tobytes(),
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.float32).astype(np.float64)


def speaker(drive, cfg: dict, lines: list[str]):
    """Чем говорит этот ролик: speak(текст, имя, скорость) — как у движка (audio/voice.speak). ValueError — строки не записаны;
    KeyError у самого speak — призыва в записи нет, ролик обойдётся тремя фразами."""
    from agents import bank
    name = source(lines)
    if not name:
        raise ValueError("живым голосом эти строки ещё не начитаны")
    at = _index["files"][name]["lines"]
    lines = [*lines, *([cta(cfg)] if key(cta(cfg)) in at else [])]
    where = dict(zip(map(key, lines), pick(at, lines, {key(e["hook"]) for e in bank.items()})))
    return lambda text, _voice=None, speed=1.0: faster(cut(fetch(drive, cfg, name), *where[key(text)]), float(speed))
