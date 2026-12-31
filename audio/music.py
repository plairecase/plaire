"""Музыка: выбор трека из папки Music, ритм (librosa), лучший отрезок, микс с SFX.

Треки в Music — трендовые, скачанные из интернета: для бизнес-аккаунтов есть риск
заглушения звука. Название трека, BPM и секунда начала пишутся в отчёт и подпись,
чтобы этот же звук можно было найти в библиотеке TikTok/Instagram.
"""
from __future__ import annotations

import random
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from audio.mix import run_ff

AUDIO_EXT = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".aif", ".aiff"}
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm"}          # звук из видео (скачанные из TikTok ролики в Music)


@dataclass
class Track:
    file: str
    title: str
    bpm: float
    start_s: float                     # с какой секунды трека начинается ролик
    beats: list[float] = field(default_factory=list)      # доли от начала ролика, с
    downbeats: list[float] = field(default_factory=list)  # сильные доли (каждая 4-я; Beat This! — первые доли тактов)
    grid: str = "librosa"              # кто нашёл доли: librosa или beat_this (Блок 2)
    vocal_free: bool | None = None     # кусок выбран между вокальными партиями (Whisper); None — не проверяли
    looped: bool = False               # трек короче ролика — играл бы по кругу (стык слышен как «музыка тормозит»)
    room_s: float | None = None        # сколько музыки от начала куска до конца трека: ролик длиннее не делаем
    steady: bool | None = None         # в куске ролика ровный темп, без «тормоза» и провала громкости
    rough: bool = False                # доли рваные, и ровной сетки в звуке нет: склейки не попадут в удар
    even: bool = False                 # нейросеть сбилась, доли — ровная сетка по самому звуку (beat_grid.even)
    swell: float | None = None         # на сколько дБ начало куска тише его середины (больше SWELL_DB — песня только нарастает)
    marks: list | None = None          # акценты куска: [(доля от начала ролика, оценка, вид)] — audio/accents
    feel: dict | None = None           # характер куска: темп, атаки в секунду, ударные — audio/pace
    others: list = field(default_factory=list)            # другие годные куски этого же трека (planner/tune выбирает)


def candidates(listing: list[dict], recent: set[str] | None = None) -> list[str]:
    names = [f["Name"] for f in listing if Path(f["Name"]).suffix.lower() in AUDIO_EXT | VIDEO_EXT]
    fresh = [n for n in names if n not in (recent or set())]
    return fresh or names


# ролик открывает звук в полный голос (владелец 24.12: «давай добавим сильный хук вначале ролика»): первые 0.3 с куска не
# тише его середины больше чем на 3 дБ. Замер 27.12 по 14 роликам: у тринадцати не тише чем на 1.9 дБ, а 10 января песня
# шла с самого начала, где она полсекунды только нарастает, — тише на 4.9 дБ
SWELL_S, SWELL_DB = 0.3, 3.0
SHORT_S = 9.0              # трек короче length_s, но хотя бы такой: звучит с первой доли один раз, если ролик не длиннее


def load(path: Path, sr: int = 22050):
    """Звук файла → (моно float32, частота) через ffmpeg — им же ролик и сводится.

    librosa судила о файле по имени: два трека владельца — AAC с расширением .mp3 — у неё не открывались, и эти две
    минуты музыки не прозвучали ни разу (22.12). На остальных 17 треках чтение совпало до миллисекунды."""
    import numpy as np
    if shutil.which("ffmpeg") is None:                    # тесты в CI: там ffmpeg не стоит, а файлы — обычные wav
        import librosa
        return librosa.load(str(path), sr=sr, mono=True)
    r = run_ff(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
               capture_output=True, timeout=120)
    y = np.frombuffer(r.stdout or b"", np.float32)
    if len(y) < sr:
        raise ValueError("звук не читается: " + (r.stderr or b"").decode(errors="replace").strip()[:80])
    return y, sr


def analyze(path: Path, length_s: float, rng: random.Random,
            avoid: list[tuple[float, float]] | None = None, max_s: float | None = None,
            cache: dict | None = None, neural: bool = False, heard: list[float] | None = None,
            once: bool = False, never: list[tuple[float, float]] | None = None, many: int = 0) -> Track:
    """BPM, доли и отрезок трека с наибольшей энергией (обычно припев/дроп), который сразу звучит в полный голос.

    heard — с каких секунд трек уже звучал в роликах: в другой раз берём другой кусок (владелец 22.12), нет его —
    самый яркий, как раньше. once — короткий звук (от SHORT_S) годится, если ролик уместится в него без повтора: длину
    сверяет script_video.build по room_s. never — куски, которые не звучат ни при каком раскладе (lyrics.slurs): другого куска
    нет — ValueError.

    avoid — где поют (lyrics.vocal_spans по первым max_s с): начало берём так, чтобы кусок ролика не задевал вокал
    (запас 0.3 с); нет такого куска — как раньше, самый яркий.
    many — столько годных кусков отдать (кроме выбранного — в Track.others) вместе с картой акцентов (audio/accents, она
    тоже остаётся в cache); 0 — один кусок без карты, как до 31.12.
    neural (Блок 2) — доли и сильные доли от Beat This! (audio/beat_grid): кусок ролика начинается на настоящей
    первой доле такта. cache — запись трека в _autoedit_state/music_cache.json: готовые доли берутся оттуда,
    новые туда пишутся (второй раз трек не разбирается)."""
    import librosa
    import numpy as np

    y, sr = load(path)
    dur = len(y) / sr
    nb = None                                             # (доли, сильные доли) нейросети
    if neural:
        c_ = cache if cache is not None else {}
        if c_.get("engine") == "beat_this" and c_.get("beats"):
            nb = (list(c_["beats"]), list(c_.get("downbeats") or []))
        else:
            from audio import beat_grid
            nb = beat_grid.track(y, sr)
            if nb and cache is not None:
                cache.update(engine="beat_this", beats=nb[0], downbeats=nb[1])
    how = {}
    if nb:
        from audio import beat_grid
        odd = beat_grid.rough(nb[0])                      # на синкопах нейросеть сбивается — ровная сетка по звуку
        *nb, fine = beat_grid.smooth(y, sr, *nb)
        how = {"rough": not fine, "even": odd and fine}
        beats = np.asarray(nb[0], dtype=float)
        downs = np.asarray(nb[1], dtype=float)
        bpm = 60.0 / float(np.median(np.diff(beats)))
    else:
        tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
        beats = librosa.frames_to_time(beat_frames, sr=sr)
        bpm = float(np.atleast_1d(tempo)[0])
        downs = None
    grid = "beat_this" if nb else "librosa"
    chart = None
    if many and len(beats) >= 8:
        from audio import accents
        have = (cache or {}).get("accents")
        chart = have if accents.fits(have, [float(b) for b in beats]) else accents.chart(y, sr, [float(b) for b in beats])
        if chart and chart is not have and cache is not None:
            cache["accents"] = chart

    def known(tr: Track) -> Track:
        """Кусок вместе с тем, что в нём слышно: акценты по долям и характер."""
        if chart:
            from audio import accents, pace
            tr.marks, tr.feel = accents.piece(chart, tr.start_s, need), pace.describe(chart, tr.start_s, min(need, tr.room_s or need))
        return tr
    room = lambda s: min([p for p, q in never or () if q > s] + [dur]) - s     # noqa: E731 — сколько можно играть от s
    rms = librosa.feature.rms(y=y)[0]
    t_rms = librosa.frames_to_time(np.arange(len(rms)), sr=sr)
    need = length_s + 1.0
    ib = float(np.median(np.diff(beats))) if len(beats) > 2 else 60.0 / max(bpm, 60.0)

    def swell(s):
        """На сколько дБ первые мгновения куска тише его середины."""
        head, body = rms[(t_rms >= s) & (t_rms < s + SWELL_S)], rms[(t_rms >= s) & (t_rms < s + need)]
        if not head.size:
            return 0.0
        return round(20 * float(np.log10(max(float(np.median(body)), 1e-6) / max(float(np.sqrt(np.mean(head ** 2))), 1e-6))), 1)
    if once and dur >= SHORT_S and dur < need + 3.0 + 4 * ib:
        # короткий звук, выбирать кусок не из чего: один раз от первой сильной доли до конца. Ролик длиннее — трек не
        # подойдёт, это сверит script_video.build. Песня с неё только нарастает — от первой громкой сильной доли, если
        # музыки после неё хватит на самый длинный ролик
        strong = [float(b) for b in (downs if downs is not None and len(downs) else beats[::4])] or [0.0]
        first = strong[0]
        if swell(first) > SWELL_DB:
            first = next((b for b in strong if room(b) >= length_s and swell(b) <= SWELL_DB), first)
        if room(first) >= SHORT_S - 0.6:
            marks = downs if downs is not None and len(downs) else beats[int(np.searchsorted(beats, first - 0.02))::4]

            def tail(first: float) -> Track:
                rel = [round(max(0.0, float(b) - first), 3) for b in beats if b >= first - 0.02]
                return known(Track(file=path.name, title=Path(path.name).stem, bpm=round(bpm, 1), start_s=round(first, 3), beats=rel,
                                   downbeats=[round(max(0.0, float(d) - first), 3) for d in marks if d >= first - 0.02],
                                   vocal_free=None if avoid is None else not any(b > first for _, b in avoid), grid=grid,
                                   room_s=round(room(first), 2), swell=swell(first), **how))
            got = tail(first)
            # с другого такта удары ложатся на склейки иначе — если до конца хватает на ролик
            got.others = [tail(b) for b in strong if b != first and room(b) >= SHORT_S - 0.6 and swell(b) <= SWELL_DB][:max(0, many - 1)]
            return got
    if dur < need + 0.5:
        # короткий звук (например, из TikTok): играем с начала по кругу, сетку продлеваем ровным шагом
        base = list(beats) or [0.0]
        ext = []
        k = 0
        while (base[-1] if base else 0) + k * ib < need + ib:
            ext.append(base[-1] + k * ib)
            k += 1
        allb = sorted(set([float(b) for b in base] + ext[1:]))
        if room(0.0) < dur:
            raise ValueError("куска нужной длины без оскорблений нет")
        rel = [round(b, 3) for b in allb if b < need]
        first = rel[0] if rel else 0.0
        down = [round(b, 3) for i, b in enumerate(rel) if i % 4 == 0]
        return Track(file=path.name, title=Path(path.name).stem, bpm=round(bpm, 1), start_s=0.0,
                     beats=[round(float(b - first), 3) for b in rel], downbeats=[round(float(b - first), 3) for b in down],
                     looped=True, grid=grid, **how)
    # кандидаты начала: сильные доли, после которых хватает трека (Beat This! — настоящие первые доли тактов)
    if downs is not None and len(downs) > 2:
        starts = [float(d) for d in downs if d + need < dur and d > 3.0] or [0.0]
    else:
        starts = [b for i, b in enumerate(beats) if i % 4 == 0 and b + need < dur and b > 3.0] or [0.0]
    starts = [s for s in starts if room(s) >= need]
    if not starts and once:                               # ролик короче запаса — самый длинный кусок между такими строками
        marks = downs if downs is not None and len(downs) > 2 else beats[::4]
        starts = sorted((float(d) for d in marks if room(float(d)) >= SHORT_S - 0.6), key=room)[-1:]
    if not starts:
        raise ValueError("куска нужной длины без оскорблений нет")
    # владелец 19.12: «в момент музыка тормозит» — в куске ролика темп ровный (нет «тормоза» и пропавших долей) и
    # громкость не проваливается; нет такого куска — как раньше
    def steady(s):
        bb = beats[(beats >= s) & (beats < s + need)]
        if len(bb) < 6:
            return False
        d = np.diff(bb)
        if float(np.max(np.abs(d - ib))) > 0.15 * ib:
            return False
        m = (t_rms >= s) & (t_rms < s + need)
        if not m.any():
            return False
        w = max(1, int(round(max(0.4, ib) * len(rms) / max(dur, 0.1))))   # окно ~доля: удары не считаем провалом
        sm = 20 * np.log10(np.maximum(np.convolve(rms[m], np.ones(w) / w, mode="valid"), 1e-6))
        return bool(sm.size) and float(np.median(sm) - np.min(sm)) < 12.0
    calm = [s for s in starts if steady(s)]
    if calm:
        starts = calm
    vocal_free = None
    if avoid is not None:
        lim = min(dur, max_s) if max_s else dur
        clean = [s for s in starts if s + need <= lim
                 and not any(a < s + need + 0.3 and b > s - 0.3 for a, b in avoid)]
        vocal_free = bool(clean)
        if clean:
            starts = clean
    fresh = [s for s in starts if all(abs(s - h) >= 0.6 * need for h in heard or ())]
    if fresh:
        starts = fresh                                    # этот кусок зрители ещё не слышали
    starts = [s for s in starts if swell(s) <= SWELL_DB] or starts
    def energy(s):
        m = (t_rms >= s) & (t_rms < s + need)
        return float(rms[m].mean()) if m.any() else 0.0
    scored = sorted(starts, key=energy, reverse=True)
    start = scored[min(len(scored) - 1, rng.randrange(0, min(3, len(scored))))]  # одна из 3 самых ярких
    start = float(start)

    def cut(start: float) -> Track:
        if downs is not None and start > 0:
            # начало — ровно на первой доле такта (не округлять до 0.01 с: сетка ролика считается от него)
            rel = [round(float(b) - start, 3) for b in beats if start - 0.02 <= b < start + need]
            rel = [max(0.0, b) for b in rel]
            down = [round(max(0.0, float(d) - start), 3) for d in downs if start - 0.02 <= d < start + need]
            return known(Track(file=path.name, title=Path(path.name).stem, bpm=round(bpm, 1), start_s=round(start, 3),
                               beats=rel, downbeats=down, vocal_free=vocal_free, steady=bool(calm), grid=grid,
                               room_s=round(room(start), 2), swell=swell(start), **how))
        rel = [round(float(b) - start, 3) for b in beats if start <= b < start + need]
        first_idx = int(np.argmin(np.abs(beats - start))) if len(beats) else 0
        down = [round(float(b) - start, 3) for i, b in enumerate(beats) if start <= b < start + need and (i - first_idx) % 4 == 0]
        return known(Track(file=path.name, title=Path(path.name).stem, bpm=round(bpm, 1), start_s=round(start, 2),
                           beats=rel, downbeats=down, vocal_free=vocal_free, steady=bool(calm), grid=grid,
                           room_s=round(room(start), 2), swell=swell(start)))
    got = cut(start)
    got.others = [cut(float(s)) for s in scored[:many] if s != start][:max(0, many - 1)]
    return got


# ролик начинается с сильной доли в полный голос (владелец 24.12: «давай добавим сильный хук вначале ролика»): раньше музыка
# нарастала 0.3 с, и первый удар — главный звук первой секунды — было не слышно (−30 дБ). Столько хватает, чтобы не щёлкнуло
FADE_IN = 0.012


def _write_f32(x, path: Path) -> None:
    """Стерео 48 кГц → wav с плавающей точкой (без обрезания пиков)."""
    import numpy as np
    raw = path.with_suffix(".f32")
    raw.write_bytes(np.asarray(x, np.float32).tobytes())
    run_ff(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", "48000", "-ac", "2", "-i", str(raw),
            "-c:a", "pcm_f32le", str(path)], check=True)
    raw.unlink(missing_ok=True)


def master(src: Path, out: Path, target: float = -14.0, ceil: float = -2.0) -> dict:
    """Готовый звук ролика: ровное усиление до target LUFS, пики щелчков снимает лимитер (миллисекунды).

    Раньше, если щелчок торчал над потолком, loudnorm уходил в динамический режим и менял громкость музыки по ходу
    ролика (владелец 04.12: «музыка волнами»). Потолок −2 dBTP: площадка сжимает звук ещё раз, и щелчок с пиком −1.4 после
    этого вылезал на +1 — хрип (замер 23.12). → замеры {"input_i", "input_tp"} готового файла."""
    from audio import mix
    m = mix._measure(src)
    gain, top, after = target - float(m["input_i"]), 10 ** ((ceil - 0.4) / 20), {}
    for _ in range(5):
        over = float(m["input_tp"]) + gain > ceil
        run_ff(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af", f"volume={gain:.2f}dB" + (
            f",aresample=192000,alimiter=limit={top:.4f}:attack=1:release=60:level=false,aresample=48000" if over else ""),
                "-ar", "48000", str(out)], check=True)
        after = mix._measure(out)
        off, high = target - float(after["input_i"]), float(after["input_tp"]) - ceil
        if abs(off) <= 0.3 and high <= 0:
            break
        gain += off if abs(off) > 0.15 else 0.0
        top = max(0.3, top * 10 ** (-(high + 0.1) / 20)) if high > 0 else top
    return after


def render(track: Track | None, track_path: Path | None, sfx_cues: list[dict], sfx_dir: Path,
           duration: float, out: Path, duck: list[tuple[float, float]] | None = None, voice: dict | None = None) -> dict:
    """Музыка (полный звук с первого кадра — FADE_IN, в конце затихает 0.8 с, дальше ровно) + SFX (громкость из плана), затем
    −14 LUFS / −2 dBTP.
    duck — окна «резкой остановки» (Apple motion §4.3): музыка на −6 дБ.
    voice — {"phrases": [{"t", "x"}], "under_db"}: голос (audio/voice), музыка под ним ровно тише с первого кадра до затухания."""
    from audio import live_click, mix, physics

    if not track or not track_path:
        return mix.render(sfx_cues, sfx_dir, duration, out)
    from audio import voice as voice_mod
    said_at: dict = {}
    out.parent.mkdir(parents=True, exist_ok=True)
    music = out.with_name(out.stem + "_music.wav")
    run_ff(["ffmpeg", "-v", "error", "-y", "-stream_loop", "-1", "-ss", f"{track.start_s:.3f}",
                    "-i", str(track_path),
                    "-t", f"{duration:.3f}", "-af",
                    f"aresample=48000,aformat=channel_layouts=stereo,afade=t=in:d={FADE_IN},"
                    f"afade=t=out:st={max(0.0, duration - 0.8):.3f}:d=0.8" + (
                        # резкая остановка (Apple §4.3): −6 дБ (было −12 — владелец 04.12: «музыка волнами»)
                        ",volume='if(" + "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in duck) + ",0.5,1)':eval=frame"
                        if duck else ""), "-c:a", "pcm_f32le", str(music)], check=True)

    def mixdown(cues: list[dict], bed: Path) -> dict:
        """Звуки поверх музыки (файлом с плавающей точкой) → готовый звук ролика и его замеры."""
        both = bed
        if cues:
            cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(bed)]
            parts = []
            for i, c in enumerate(cues, 1):
                cmd += ["-i", str(sfx_dir / (c.get("wav") or c["file"]))]
                ms, cut = mix.chain(c, sfx_dir)
                parts.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,{cut},"
                             f"volume={c['gain_db']}dB,adelay={ms}|{ms},apad[s{i}]")
            sx = "".join(f"[s{i}]" for i in range(1, len(cues) + 1))
            fc = (";".join(parts) + f";[0:a]{sx}amix=inputs={len(cues) + 1}:normalize=0:duration=first[out]")
            both = out.with_name(out.stem + "_both.wav")
            # с плавающей точкой: трек с пиками у потолка + щелчок в 16 битах обрезались бы
            run_ff(cmd + ["-filter_complex", fc, "-map", "[out]", "-c:a", "pcm_f32le", str(both)], check=True)
        after = master(both, out)
        if voice:
            said_at.update(even=voice_mod.even(physics.load(both), physics.load(out), [c["t"] for c in cues if c.get("shut")]))
        both.unlink(missing_ok=True)
        return after

    # владелец 04.12: SFX «вообще нет» — были на 14–20 дБ тише музыки; громкость теперь из плана (audio/sfx_plan.GAIN).
    # Владелец 04.12 (3): «музыка волнами, то громче, то тише» — приглушение музыки под каждым звуком (sidechain)
    # убрано: музыка ровная, звуки просто ложатся сверху
    plan = [{**c, "gain_db": c.get("gain_db", -6)} for c in sfx_cues]
    # щелчок на закрытии чехла громче музыки на любом треке (владелец 22.12), удар 3D-сцены — вровень с ней:
    # громкость — от музыки в этот миг
    stem = said = None
    if voice:
        stem, said, plan = voice_mod.together(physics.load(music), voice["phrases"], plan, sfx_dir, float(voice["under_db"]))
        _write_f32(stem + said, music)
    try:
        if stem is None and any(c.get("shut") or c.get("accent") is not None for c in sfx_cues):
            stem = physics.load(music)
    except Exception as e:                                # noqa: BLE001
        print(f"  громкость щелчка: музыка не прочитана ({type(e).__name__}: {str(e)[:80]})", flush=True)
    after, clicks, more = None, [], {}
    for take in range(4 if stem is not None else 0):
        try:
            loud, bed = live_click.over_music(plan, stem, sfx_dir, more=more, voice=said, log=print if not take else lambda *_: None)
            dipped = music.with_name(music.stem + "_dip.wav")
            _write_f32(bed, dipped)
            after = mixdown(loud, dipped)
            dipped.unlink(missing_ok=True)
            sfx_cues[:], clicks = loud, live_click.heard(out, loud)
        except Exception as e:                            # noqa: BLE001 — щелчок останется на прежней громкости
            print(f"  громкость щелчка: от музыки не посчитана ({type(e).__name__}: {str(e)[:80]})", flush=True)
            break
        # на готовом звуке видно, сколько у щелчка отнял ограничитель пиков: столько и добавляем
        short = live_click.lacks(clicks)
        if not short:
            break
        more = {t: more.get(t, 0.0) + d for t, d in short.items()} | {t: d for t, d in more.items() if t not in short}
    if after is None:
        after = mixdown(plan, music)
    music.unlink(missing_ok=True)
    return {"silent": False, "lufs": float(after["input_i"]), "true_peak": float(after["input_tp"]), "clicks": clicks,
            **({"voice": {"under_db": float(voice["under_db"]), "even": said_at.get("even", 0.0)}} if voice else {}),
            "music": {"file": track.file, "title": track.title, "bpm": track.bpm, "start_s": track.start_s,
                      "lyrics": getattr(track, "lyrics", None), "why": getattr(track, "why", None)}}
