"""Звук версии clean: только SFX из папки SFX. Громкость −14 LUFS, true peak ≤ −1 dBTP (loudnorm, 2 прохода)."""
from __future__ import annotations

import json
import random
import re
import shutil
import subprocess
from pathlib import Path


def run_ff(cmd: list, timeout: float = 300, **kw):
    """ffmpeg/ffprobe без чтения stdin, со сроком и в своей группе процессов.
    16.12: сведение SFX на ffmpeg 8.1 в Actions дважды не завершилось (75 мин до снятия задачи) —
    теперь через timeout секунд процесс гасится, и вызывающий решает, что делать дальше."""
    import os
    import signal
    if cmd and cmd[0] == "ffmpeg" and "-nostdin" not in cmd:
        cmd = [cmd[0], "-nostdin", *cmd[1:]]
    check = kw.pop("check", False)
    cap = kw.pop("capture_output", False)
    text = kw.pop("text", False)
    pr = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE if cap else None,
                          stderr=subprocess.PIPE if cap else None, text=text, start_new_session=True, **kw)
    try:
        so, se = pr.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(pr.pid, signal.SIGKILL)
        except OSError:
            pass
        pr.communicate()
        raise
    res = subprocess.CompletedProcess(cmd, pr.returncode, so, se)
    if check:
        res.check_returncode()
    return res

# классификация по имени файла (раздел 9 инструкции)
KINDS = {
    "shutter": ("shutter",),                       # раньше «click»: затвор — для склеек-«щелчков» и вспышек
    "whoosh": ("whoosh", "swoosh", "swish", "air", "wind", "swipe", "slide", "sweep"),
    "pop": ("pop",),                               # появление надписи
    "click": ("click", "tap", "tick", "button"),
    "magnet": ("magnet", "snap", "clasp", "lock"),
    "rise": ("rise", "riser", "charge", "build"),
    "hit": ("hit", "impact"),                      # удар на акценте/приземлении 3D — редко
    "flicker": ("flicker", "flash", "digital"),    # блик, свет
}
# запасные виды, если своего нет в библиотеке
FALLBACK = {"magnet": "click", "rise": "whoosh", "pop": "click", "tick": "click", "shutter": "click",
            "hit": "click", "flicker": "shutter"}
AUDIO_EXT = {".wav", ".mp3", ".m4a", ".aiff", ".aif", ".flac", ".ogg"}


ES_PREFIX = re.compile(r"^es_([a-z]+)_")              # звуки earshot (бриф 20.12, часть C): es_<вид>_<id>_<n>.wav


def classify(name: str) -> str | None:
    low = name.lower()
    m = ES_PREFIX.match(low)
    if m and m.group(1) in KINDS:                       # вид задан в имени явно: id earshot («shine/air») его не путает
        return m.group(1)
    for kind, words in KINDS.items():
        if any(w in low for w in words):
            return kind
    return None


def library(listing: list[dict]) -> dict[str, list[str]]:
    lib: dict[str, list[str]] = {}
    for f in listing:
        if Path(f["Name"]).suffix.lower() in AUDIO_EXT:
            k = classify(f["Name"])
            if k:
                lib.setdefault(k, []).append(f["Name"])
    return lib


# приоритет при тесноте: действие и склейка важнее надписи, надпись важнее мелкого акцента
FORCED_GAP = 0.5                                       # с, обязательные звуки разных событий
TEXT_GAP = 0.3                                         # с, тихий звук надписи / выноски до соседнего звука
SHUT_GAP = 0.25                                        # с, «вжух» до щелчка на закрытии чехла
PRIORITY = {"magnet": 0, "click": 0, "hit": 0, "whoosh": 1, "shutter": 1, "rise": 1, "flicker": 2, "pop": 2, "tick": 3}


def pick(lib: dict, cues: list[dict], rng: random.Random, min_gap: float = 0.6, duration: float | None = None,
         per_s: float = 1.0, recent: set | None = None) -> list[dict]:
    """SFX на склейки, закрытие и 3D-переходы (владелец 04.12: «много, но уместных»; 04.12 (2): «перебор» —
    в меру; 05.12: «больше SFX в тему» — 0.6 → 0.3 с, мелкие звуки тише): не чаще 1 на min_gap с; в тесноте остаётся более важный звук; внутри 3D-перехода — только его
    слои. Магнит = короткий щелчок + тихий низкий удар под ним (в библиотеке нет «магнита» — так он весомее).
    Один и тот же файл два раза подряд не ставим.
    Владелец 16.12: «SFX очень перегружен и повторяются — разные и уместные»: не чаще 1 на 1 с, всего не больше
    1 на per_s секунд ролика (14 с → 4), удар (hit) на склейке — один на ролик, файл в ролике не повторяется
    (пока есть другие), файлы последних роликов (recent) — в конце очереди.
    Владелец 17.12 (вечер): «мало SFX» — свой звук у каждой надписи, выноски и логотипа (обязательные, тихие,
    не ближе 0.3 с к другим), остальные мелкие — до 1 звука на секунду ролика и не теснее 0.6 с."""
    # звук сцены с физикой (audio/scene_sound.py) длится весь её бит и уже привязан к своему файлу: не событие-точка,
    # соседним звукам места не занимает и сам им не уступает
    beds = [c for c in cues if c["kind"] == "scene" and c.get("file")]
    cues = [c for c in cues if c["kind"] != "scene"]
    # действие (магнит на закрытии) звучит всегда — тихий звук надписи рядом уступает ему (17.12 вечер)
    forced = [c for c in cues if c.get("force") or c["kind"] == "magnet"]
    hits = [c for c in forced if c["kind"] == "hit"]
    forced = [c for c in forced if c["kind"] != "hit"] + hits[:1]
    cap = max(3, int((duration or 0) / per_s)) if duration else None
    forced = sorted(forced, key=lambda c: (not c.get("t3d"), c.get("cut") is None, PRIORITY.get(c["kind"], 2), c["t"]))
    # 17.12 (владелец): «больше SFX при переходах» — звук склейки (cut) обязателен и не режется лимитом; обязательные
    # звуки не теснее FORCED_GAP, кроме слоёв одного перехода (3D-переход; разгон + удар наезда одной склейки)
    # щелчок на закрытии чехла (shut, audio/live_click) звучит всегда (владелец 22.12): раньше «вжух» склейки или
    # 3D-пролёт ближе 0.5 с его вытеснял; теперь уступает сосед — и только если он совсем рядом
    fk: list[dict] = [c for c in forced if c.get("shut")]
    for c in (c for c in forced if not c.get("shut")):
        if all(abs(c["t"] - k["t"]) >= (TEXT_GAP if c.get("text") or k.get("text") else
                                        SHUT_GAP if k.get("shut") else FORCED_GAP)
               or (c.get("t3d") and k.get("t3d"))
               or (c.get("cut") is not None and c.get("cut") == k.get("cut")) for k in fk):
            fk.append(c)
    forced = fk
    # лимит per_s — только для необязательных мелких звуков (надписи): склейки, магнит, 3D-переходы звучат все
    rest = sorted((c for c in cues if not c.get("force") and c["kind"] != "magnet"
                   and not any(abs(c["t"] - f["t"]) < 0.4 for f in forced)),
                  key=lambda c: (PRIORITY.get(c["kind"], 2), c["t"]))
    keep: list[dict] = []
    for c in rest:                                        # сначала важные, потом мелкие — в свободные места
        if cap is not None and len(forced) + len(keep) >= cap:
            break
        if all(abs(c["t"] - k["t"]) >= min_gap or (c["t"] <= 0.3 and k["t"] <= 0.3) for k in keep + forced):
            keep.append(c)
    out = []
    prev_file = None
    used: set = set()
    recent = recent or set()
    for c in sorted(forced + keep, key=lambda c: c["t"]):
        kind = "click" if c["kind"] == "tick" else c["kind"]
        names = lib.get(kind) or lib.get(FALLBACK.get(c["kind"], ""), None)
        if c["kind"] == "tick" and names:                 # мелкий акцент — самые короткие щелчки
            names = [n for n in names if any(w in n.lower() for w in ("tap", "click"))
                     and "gear" not in n.lower() and "keyboard" not in n.lower()] or names
        if names and c["kind"] != "rise":
            # щелчок и звуки перехода — одиночные и короткие: без «нарастаний» и серий (charge…, x2, x3);
            # нарастание к финалу (rise) — наоборот, именно оно
            names = [n for n in names if not any(w in n.lower() for w in ("charge", "riser", "build", "keyboard",
                                                                          "crash", "swell"))
                     and not re.search(r"x\s?\d", n.lower())] or names
        if names:
            pref = [n for n in names if c.get("prefer") and any(w in n.lower() for w in c["prefer"])]
            pool = sorted(pref or names)
            pool = [n for n in pool if n != prev_file] or pool
            if c["kind"] == "magnet" and not lib.get("magnet"):
                pool = [n for n in pool if n.lower().startswith(("click", "gear click", "tap"))
                        and n != prev_file] or pool
            # в ролике файл не повторяется: сначала свободные из «prefer», потом любые свободные этого вида
            pool = [n for n in pool if n not in used] or [n for n in sorted(names) if n not in used and n != prev_file] or pool
            pool = [n for n in pool if n not in recent] or pool        # и не тот, что в последних роликах
            f = rng.choice(pool)
            out.append({**c, "file": f})
            prev_file = f
            used.add(f)
            low = [n for n in lib.get("hit", []) if any(w in n.lower() for w in ("808", "end hit"))
                   and "crash" not in n.lower()]
            if c["kind"] == "magnet" and not lib.get("magnet") and low:
                out.append({**c, "kind": "hit", "file": sorted(low)[0], "gain_db": c.get("gain_db", -5) - 12,
                            "layer": True})
    return sorted(out + beds, key=lambda c: c["t"]) if beds else out


_PEAKS: dict[str, float] = {}


def peak_s(path: Path) -> float:
    """Момент самого громкого места файла, с (у «riser into hit» — удар). Не прочитали — 0."""
    key = str(path)
    if key not in _PEAKS:
        try:
            import numpy as np
            r = run_ff(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "8000", "-f", "f32le", "-"],
                       capture_output=True, timeout=60)
            a = np.abs(np.frombuffer(r.stdout, dtype=np.float32))
            win = 80                                      # 10 мс
            env = a[: len(a) // win * win].reshape(-1, win).max(axis=1)
            _PEAKS[key] = float(np.argmax(env) * win / 8000) if len(env) else 0.0
        except Exception:                                 # noqa: BLE001 — без замера звук просто с начала
            _PEAKS[key] = 0.0
    return _PEAKS[key]


def chain(c: dict, sfx_dir: Path) -> tuple[int, str]:
    """Кусок звука для сведения: (задержка, мс; atrim/afade). Обычно — первые 1.6 с с t.
    align=peak (нарастание с ударом к финалу, 17.12 вечер): самое громкое место файла — ровно на t, перед ним —
    не больше lead секунд нарастания, после — 0.8 с хвоста."""
    if c.get("align") == "peak":
        pk = peak_s(sfx_dir / c["file"])
        a = max(0.0, pk - min(c["t"], c.get("lead", 1.6)))
        ms = int(max(0.0, c["t"] - (pk - a)) * 1000)
        end = pk + 0.8
        return ms, f"atrim={a:.3f}:{end:.3f},asetpts=PTS-STARTPTS,afade=t=out:st={max(0.0, end - a - 0.4):.3f}:d=0.4"
    if c.get("len"):                                        # звук сцены: ровно на её бит, концы сведены в файле
        return int(c["t"] * 1000), f"atrim=0:{c['len']:.3f}"
    return int(c["t"] * 1000), "atrim=0:1.6,afade=t=out:st=1.2:d=0.4"


def _measure(src: Path) -> dict:
    res = run_ff(["ffmpeg", "-hide_banner", "-i", str(src), "-af",
                          "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f", "null", "-"],
                         capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", res.stderr, re.S)
    return json.loads(m.group(0)) if m else {}


def render(cues: list[dict], sfx_dir: Path, duration: float, out: Path) -> dict:
    """Собирает дорожку: SFX по времени, громкость, нормализация. Возвращает замеры."""
    out.parent.mkdir(parents=True, exist_ok=True)
    raw = out.with_name(out.stem + "_raw.wav")
    if not cues:
        run_ff(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                        "anullsrc=channel_layout=stereo:sample_rate=48000", "-t", f"{duration:.3f}", str(out)],
                       check=True)
        return {"silent": True, "lufs": None, "true_peak": None}
    cmd = ["ffmpeg", "-v", "error", "-y"]
    parts = []
    for i, c in enumerate(cues):
        cmd += ["-i", str(sfx_dir / c["file"])]
        ms, cut = chain(c, sfx_dir)
        parts.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,{cut},"
                     f"volume={c.get('gain_db', -6)}dB,adelay={ms}|{ms}[a{i}]")
    mix = "".join(f"[a{i}]" for i in range(len(cues)))
    fc = ";".join(parts) + f";{mix}amix=inputs={len(cues)}:normalize=0,apad=whole_dur={duration:.3f},atrim=0:{duration:.3f}[out]"
    run_ff(cmd + ["-filter_complex", fc, "-map", "[out]", "-ar", "48000", str(raw)], check=True)
    return normalize(raw, out)


def render_clean(cues: list[dict], sfx_dir: Path, duration: float, out: Path, source: list[dict]) -> dict:
    """Версия clean (праздники, docs/xmas-2026.md): SFX + живой звук исходника под каждым планом.

    source — [{"path", "start", "dur", "at"}]: кусок звука исходника, как у плана на таймлайне (мягкие края 40 мс).
    Почти тишина в исходниках (< −50 LUFS) не поднимается до −14 — тогда только SFX (шум не усиливаем)."""
    out.parent.mkdir(parents=True, exist_ok=True)
    src = out.with_name(out.stem + "_src.wav")
    parts, cmd, k = [], ["ffmpeg", "-v", "error", "-y"], 0
    for x in source:
        has_a = run_ff(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                                "-of", "csv=p=0", str(x["path"])], capture_output=True, text=True).stdout.strip()
        if not has_a or x["dur"] <= 0.1:
            continue
        cmd += ["-ss", f"{x['start']:.3f}", "-t", f"{x['dur']:.3f}", "-i", str(x["path"])]
        ms = max(0, int(x["at"] * 1000))
        fo = max(0.0, x["dur"] - 0.04)
        parts.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,afade=t=in:d=0.04,"
                     f"afade=t=out:st={fo:.3f}:d=0.04,adelay={ms}|{ms}[s{k}]")
        k += 1
    src_ok = False
    if k:
        fc = ";".join(parts) + ";" + "".join(f"[s{i}]" for i in range(k)) + \
            f"amix=inputs={k}:normalize=0,apad=whole_dur={duration:.3f},atrim=0:{duration:.3f}[out]"
        res = run_ff(cmd + ["-filter_complex", fc, "-map", "[out]", "-ar", "48000", str(src)],
                             capture_output=True, text=True)
        try:
            src_ok = res.returncode == 0 and float(_measure(src).get("input_i", "-99")) > -50
        except ValueError:
            src_ok = False
    if not src_ok:
        src.unlink(missing_ok=True)
        r = render(cues, sfx_dir, duration, out)
        return {**r, "source": False}
    raw = out.with_name(out.stem + "_raw.wav")
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(src)]
    parts = ["[0:a]volume=-4dB[a0]"]
    for i, c in enumerate(cues, 1):
        cmd += ["-i", str(sfx_dir / c["file"])]
        ms, cut = chain(c, sfx_dir)
        parts.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,{cut},"
                     f"volume={c.get('gain_db', -6)}dB,adelay={ms}|{ms}[a{i}]")
    n = len(cues) + 1
    fc = ";".join(parts) + ";" + "".join(f"[a{i}]" for i in range(n)) + \
        f"amix=inputs={n}:normalize=0,apad=whole_dur={duration:.3f},atrim=0:{duration:.3f}[out]"
    run_ff(cmd + ["-filter_complex", fc, "-map", "[out]", "-ar", "48000", str(raw)], check=True)
    src.unlink(missing_ok=True)
    return {**normalize(raw, out), "source": True}


def normalize(raw: Path, out: Path) -> dict:
    """−14 LUFS / −1 dBTP для редкой дорожки (SFX, живой звук): усиление по замеру + лимитер.

    Живой звук исходника (щелчки на тишине) — огромный пик-фактор: громкость считается по блокам со щелчками,
    и лимитер срезает ровно то, что добавляет усиление. Поэтому сначала один раз — компрессор с порогом от
    замера (сколько нужно, чтобы пик-фактор стал ≤ 12 дБ), потом до 6 шагов «усиление + лимитер»
    (лимитер на 192 кГц — ловит межсэмпловые пики, true peak)."""
    m0 = _measure(raw)
    cur = raw
    try:
        crest = float(m0["input_tp"]) - float(m0["input_i"])
    except (KeyError, ValueError):
        crest = 0.0
    if crest > 12:
        thr = max(-60.0, float(m0["input_i"]) - 8)
        ratio = min(20.0, max(2.0, crest / 2))
        pre = out.with_name(f"{out.stem}_cmp.wav")
        run_ff(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af",
                        f"aresample=192000,acompressor=threshold={thr:.1f}dB:ratio={ratio:.1f}:attack=0.2:release=60:"
                        f"knee=4,aresample=48000", "-ar", "48000", str(pre)], check=True)
        cur = pre
    base = cur
    tmp = out.with_name(f"{out.stem}_try.wav")

    def apply(g: float) -> tuple[float, float]:
        run_ff(["ffmpeg", "-v", "error", "-y", "-i", str(base), "-af",
                        f"volume={g:.2f}dB,aresample=192000,alimiter=limit=0.7:attack=1:release=60:level=false,"
                        f"aresample=48000", "-ar", "48000", str(tmp)], check=True)
        m_ = _measure(tmp)
        return float(m_["input_i"]), float(m_["input_tp"])

    # поиск усиления: громкость после лимитера растёт с усилением монотонно, но медленнее — ищем от базы,
    # без накопления (каждый шаг — заново из исходной дорожки), сначала шагами, потом делением пополам
    try:
        i_b = float(_measure(base)["input_i"])
    except (KeyError, ValueError):
        i_b = None
    best = None
    if i_b is not None and i_b > -70:
        lo, hi = None, None
        g = -14.0 - i_b
        for _ in range(14):
            i_, tp_ = apply(g)
            if best is None or abs(i_ + 14) < abs(best[1] + 14):
                best = (g, i_)
                shutil.copy2(tmp, out)
            if abs(i_ + 14) <= 0.4:
                break
            if i_ < -14:
                lo = g
                g = (g + hi) / 2 if hi is not None else g + max(1.0, (-14 - i_) * 2.5)
            else:
                hi = g
                g = (g + lo) / 2 if lo is not None else g - max(1.0, (i_ + 14) * 1.5)
            if g > 60:
                break
        tmp.unlink(missing_ok=True)
    if best is None:
        shutil.copy2(base, out)
    if base != raw:
        base.unlink(missing_ok=True)
    after = _measure(out)
    raw.unlink(missing_ok=True)
    return {"silent": False, "lufs": float(after.get("input_i", "nan")), "true_peak": float(after.get("input_tp", "nan"))}


MUX_BPS = 256_000            # меньше — брак (make_videos.audio_ok, release.bad_file)


def mux(video: Path, audio: Path, out: Path) -> Path:
    """Картинка + звук → ролик. Длина — по видео: короткий звук добиваем тишиной, длинный обрезаем.

    Кодировщик AAC просим о 320 кбит/с, но на мягкой музыке он останавливается раньше: 2 января ролик вышел с 252 при пороге 256,
    и в папку своего дня его бы не пустили. Второй режим (fast) доводит до 280–330 и на таких треках ближе к исходному звуку
    (на 4–12 дБ), а на плотных обычно дальше (на 10–18 дБ), поэтому он — только когда первому битов не понадобилось."""
    dur = run_ff(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                         capture_output=True, text=True).stdout.strip()
    for how in ((), ("-aac_coder", "fast")):
        run_ff(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-i", str(audio), "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-af", "apad", "-c:a", "aac", "-b:a", "320k", *how, "-ar", "48000", "-t", dur,
                        "-movflags", "+faststart", str(out)], check=True)
        got = run_ff(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=bit_rate", "-of", "csv=p=0", str(out)],
                     capture_output=True, text=True).stdout.strip()
        if not got.isdigit() or int(got) >= MUX_BPS:
            break
    return out
