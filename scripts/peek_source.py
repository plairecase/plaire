"""Раскадровка одного исходника с отметками времени → _autoedit_state/peek/<имя>.jpg (только Диск).

Зачем: владелец показывает момент в дубле словами («7027, тут хороший момент доставания из кармана»), а дубль
больше 10 МБ — посмотреть кадры можно только здесь. Кадры исходников в репозиторий не попадают (репозиторий
публичный): лист только на Диске, в папке состояния. Исходник только читается.

    python scripts/peek_source.py "IMG_7027.MOV" [--fps 4] [--from 0] [--to 0]
    python scripts/peek_source.py "Done/2026-12-21" --fps 2      # готовые ролики дня (все .mp4 папки)
    python scripts/peek_source.py Done                           # лёгкая копия и кадр новых роликов последних дней — для CRM
    python scripts/peek_source.py "*" --fps 4                    # все исходники базы → peek/eye_<имя>_<n>.jpg
    python scripts/peek_source.py "IMG_1948.MOV,IMG_8801.MOV"    # несколько исходников — так же
    python scripts/peek_source.py "IMG_1955.mov@1.5+2.9,IMG_8801.MOV@2.6"   # отдельные кадры 1080 px → peek/full_<имя>_<с>.jpg
    python scripts/peek_source.py "IMG_1955.mov@0.3-3.3"         # кусок дубля, лёгкая копия 540 px → peek/cut_<имя>_<с>.mp4

«*» и список — для разметки глазами (qc/seen.json, 22.12): карту кадров размечала дешёвая модель, и в дубле
6796620381629818176.MP4 она приняла раскрытый чехол за закрытый — под него встала бы «Shuts with a click».

Готовые ролики (имя — папка в Done): владелец 21.12 «пересмотри всю систему монтажа как критик» — ролик больше
10 МБ через коннектор Диска не открыть, а критику нужны кадры того, что вышло. Ролик только читается.

«Done» целиком — владелец 24.12 «пусть ролики загружаются каждый день с нашей системы монтажа»: страница «CRM Plaire»
сама показывает ролик дня, но файл больше 10 МБ ей не отдают. После каждого монтажа (peek.yml, workflow_run) рядом с
листами появляются Done__<день>__<номер>__video_music_small.mp4 (720 px) и …_poster.jpg (кадр). В Done ничего не пишется:
картинку в папке ролика «Plaire — публикации» приняла бы за обложку. Время копии = время ролика: заменили ролик —
времена разошлись, страница старую копию не покажет, а следующий запуск сделает новую.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from analyze import drive                      # noqa: E402
from planner import media                      # noqa: E402

FONT = str(ROOT / "remotion/public/fonts/TikTokSans-600-normal.ttf")      # свой шрифт — без установки пакетов
LIGHT_MAX = 9_500_000      # коннектор Диска отдаёт странице файлы до 10 МБ
COPY_DAYS = 14             # за сколько последних дней делать копии
COPY_BUDGET_S = 20 * 60    # потом новых не начинаем: Диск бывает медленным (24.12 — 2 мин на ролик), остальные — в следующий раз
POSTER_AT = 0.8            # кадр для ленты, с: хук уже стоит, картинка ещё от первого плана


def sheet_filter(fps: float, hdr: bool, tonemap: str, cols: int, rows: int, font: str | None) -> str:
    tm = media.TONEMAP[tonemap] + "," if hdr else ""
    stamp = (f",drawtext=fontfile={font}:text='%{{pts\\:hms}}':x=6:y=6:fontsize=22:fontcolor=white:"
             "box=1:boxcolor=black@0.6:boxborderw=4") if font else ""
    return f"{tm}fps={fps},scale=270:-2{stamp},tile={cols}x{rows}:padding=4:color=white"


def many(names: list[str] | None, a, cfg: dict) -> int:
    """Несколько исходников (None — все из базы) → листы по 40 кадров: peek/eye_<имя>_<n>.jpg."""
    dcfg = cfg["drive"]
    index = drive.read_json(f"{dcfg['state']}/clips_index.json", {})
    fs = sorted((x for x in (index.get("files") or {}).values() if not x.get("deleted")
                 and x["name"] not in set(cfg.get("exclude_sources", {})) and (names is None or x["name"] in names)),
                key=lambda x: x["name"])
    work = ROOT / "work" / "peek"
    font = FONT if Path(FONT).exists() else None
    done, seen = 0, set()
    for f in fs:
        if f["name"] in seen:                                # копия того же дубля в другой папке
            continue
        seen.add(f["name"])
        src = drive.download(dcfg["sources"], f.get("path") or f["name"], work / "src" / f["name"], f.get("size"), f.get("id"))
        hdr = bool((f.get("probe") or {}).get("hdr"))
        T = a.t1 or float((f.get("probe") or {}).get("duration") or 0) or _duration(src)
        k, t = 1, a.t0
        while t < T - 0.05:
            out = work / f"eye_{f['name']}_{k}.jpg"
            vf = sheet_filter(a.fps, hdr, cfg["render"]["hdr_tonemap"], 8, 5, font).replace("scale=270", "scale=200")
            r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-copyts", "-ss", f"{t:.2f}", "-to",
                                f"{min(T, t + 40 / a.fps):.2f}", "-i", str(src), "-vf", vf, "-frames:v", "1", "-q:v", "3",
                                str(out)], capture_output=True, text=True)
            if r.returncode != 0 or not out.exists():
                print(f"{f['name']}: ffmpeg: " + (r.stderr or "")[-300:])
                break
            drive.upload(out, f"{dcfg['state']}/peek/{out.name}")
            done += 1
            k, t = k + 1, t + 40 / a.fps
        print(f"{f['name']}: {T:.1f} с, листов {k - 1}")
        src.unlink(missing_ok=True)
    return 0 if done else 1


def moments(text: str) -> list[tuple[str, list[float], list[tuple[float, float]]]]:
    """«A.mov@1.5+2.9,B.MOV@0.3-3.3» → [(имя, [кадры, с], [(с, по)])]. Имя исходника может начинаться с «-»."""
    out = []
    for x in (x.strip() for x in text.split(",")):
        name, _, when = x.rpartition("@")
        stills, cuts = [], []
        for w in when.split("+"):
            a, dash, b = w.partition("-")
            cuts.append((float(a), float(b))) if dash else stills.append(float(a))
        out.append((name, stills, cuts))
    return out


def pieces(text: str, cfg: dict) -> int:
    """Отдельные кадры во всю ширину и лёгкие куски дублей: рассмотреть материал (фольга, 22.12) и примерить монтаж."""
    dcfg = cfg["drive"]
    index = drive.read_json(f"{dcfg['state']}/clips_index.json", {})
    work, done = ROOT / "work" / "peek", 0
    for name, stills, cuts in moments(text):
        f = next((x for x in (index.get("files") or {}).values() if x.get("name") == name and not x.get("deleted")), None)
        if not f:
            print(f"нет такого исходника в индексе: {name}")
            continue
        src = drive.download(dcfg["sources"], f.get("path") or name, work / "src" / name, f.get("size"), f.get("id"))
        tm = media.TONEMAP[cfg["render"]["hdr_tonemap"]] + "," if (f.get("probe") or {}).get("hdr") else ""
        jobs = [(work / f"full_{name}_{t:.2f}.jpg", ["-ss", f"{t:.3f}", "-i", str(src), "-vf", f"{tm}scale=1080:-2",
                                                     "-frames:v", "1", "-q:v", "2"]) for t in stills]
        jobs += [(work / f"cut_{name}_{a:.2f}.mp4", ["-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", str(src), "-vf",
                                                     f"{tm}scale=540:-2,fps=30,format=yuv420p", "-c:v", "libx264", "-crf", "23",
                                                     "-preset", "medium", "-c:a", "aac", "-b:a", "96k"]) for a, b in cuts]
        for out, args in jobs:
            r = subprocess.run(["ffmpeg", "-v", "error", "-y", *args, str(out)], capture_output=True, text=True)
            if r.returncode != 0 or not out.exists():
                print(f"{name}: ffmpeg: " + (r.stderr or "")[-300:])
                continue
            drive.upload(out, f"{dcfg['state']}/peek/{out.name}")
            done += 1
        print(f"{name}: кадров {len(stills)}, кусков {len(cuts)}")
        src.unlink(missing_ok=True)
    return 0 if done else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--fps", type=float, default=4.0)
    ap.add_argument("--from", dest="t0", type=float, default=0.0)
    ap.add_argument("--to", dest="t1", type=float, default=0.0)
    a = ap.parse_args(argv)
    cfg = json.loads((ROOT / "config.json").read_text())
    dcfg = cfg["drive"]
    if a.name.rstrip("/") == dcfg["done"]:
        return copies(cfg)
    if a.name.split("/")[0] == dcfg["done"]:
        return done_sheets(a, cfg)
    if "@" in a.name:
        return pieces(a.name, cfg)
    if a.name == "*" or "," in a.name:
        return many(None if a.name == "*" else [x.strip() for x in a.name.split(",") if x.strip()], a, cfg)
    index = drive.read_json(f"{dcfg['state']}/clips_index.json", {})
    f = next((x for x in (index.get("files") or {}).values() if x.get("name") == a.name and not x.get("deleted")), None)
    if not f:
        print(f"нет такого исходника в индексе: {a.name}")
        return 1
    work = ROOT / "work" / "peek"
    src = drive.download(dcfg["sources"], f.get("path") or f["name"], work / "src" / f["name"], f.get("size"), f.get("id"))
    hdr = bool((f.get("probe") or {}).get("hdr"))
    font = FONT if Path(FONT).exists() else None
    t1 = a.t1 or float((f.get("probe") or {}).get("duration") or 0)
    n = max(1, int((t1 - a.t0) * a.fps + 0.999))
    cols = 8
    rows = max(1, (n + cols - 1) // cols)
    out = work / f"{f['name']}.jpg"
    vf = sheet_filter(a.fps, hdr, cfg["render"]["hdr_tonemap"], cols, rows, font)
    cmd = ["ffmpeg", "-v", "error", "-y", "-copyts", "-ss", f"{a.t0:.2f}"] + (["-to", f"{t1:.2f}"] if a.t1 else []) + \
          ["-i", str(src), "-vf", vf, "-frames:v", "1", "-q:v", "3", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not out.exists():
        print("ffmpeg: " + (r.stderr or "")[-600:])
        return 1
    drive.upload(out, f"{dcfg['state']}/peek/{out.name}")
    print(f"лист {out.name}: {n} кадров ({a.fps:g} к/с, {a.t0:.1f}–{t1:.1f} с), {out.stat().st_size // 1024} КБ → "
          f"{dcfg['state']}/peek/")
    return 0


def _duration(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def _ffmpeg(args: list[str], out: Path) -> str:
    """→ "" или причина, почему файл не получился."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", *args, str(out)], capture_output=True, text=True)
    return "" if r.returncode == 0 and out.exists() else (r.stderr or "нет файла").strip()[-400:]


def light(src: Path, out: Path) -> str:
    """Лёгкая копия со звуком, 720 px, всегда меньше LIGHT_MAX (длинному ролику — сильнее сжатие)."""
    for crf in ("21", "26", "31"):
        err = _ffmpeg(["-i", str(src), "-vf", "scale=720:-2,format=yuv420p", "-c:v", "libx264", "-crf", crf,
                       "-preset", "medium", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart"], out)
        if err or out.stat().st_size <= LIGHT_MAX:
            return err
    return f"копия больше {LIGHT_MAX / 1e6:g} МБ и при самом сильном сжатии"


def _stamp(modtime: str) -> float:
    """Время с Диска → секунды; доли секунды у rclone бывают длиннее, чем берёт fromisoformat, — их отбрасываем."""
    return datetime.fromisoformat(re.sub(r"\.\d+", "", modtime).replace("Z", "+00:00")).timestamp()


def copies(cfg: dict) -> int:
    """Лёгкая копия и кадр каждого ролика Done/<день>/<номер> за последние дни — только чего ещё нет или что устарело."""
    dcfg = cfg["drive"]
    folder = f"{dcfg['state']}/peek"
    have = {x["Name"]: x.get("ModTime") for x in drive.list_files(folder, missing_ok=True)}
    vids = [x for x in drive.list_files_recursive(dcfg["done"])
            if re.fullmatch(r"\d{4}-\d\d-\d\d/\d{1,3}/video_music\.mp4", x["Path"])]
    days = sorted({x["Path"][:10] for x in vids}, reverse=True)[:COPY_DAYS]
    vids = sorted((x for x in vids if x["Path"][:10] in days), key=lambda x: x["Path"], reverse=True)
    work, began = ROOT / "work" / "peek", time.monotonic()
    made = bad = later = 0
    for x in vids:
        t = _stamp(x["ModTime"])
        flat = (dcfg["done"] + "/" + x["Path"][:-4]).replace("/", "__")
        jobs = [n for n in (f"{flat}_poster.jpg", f"{flat}_small.mp4") if not have.get(n) or abs(_stamp(have[n]) - t) > 2]
        if not jobs:
            continue
        if time.monotonic() - began > COPY_BUDGET_S:
            later += 1
            continue
        src, pack = work / "done" / f"{flat}.mp4", work / "up" / flat
        pack.mkdir(parents=True, exist_ok=True)
        try:
            drive.download(dcfg["done"], x["Path"], src, x.get("Size"), x.get("ID"))
            for n in jobs:
                out = pack / n
                err = light(src, out) if n.endswith(".mp4") else _ffmpeg(
                    ["-ss", str(POSTER_AT), "-i", str(src), "-vf", "scale=360:-2", "-frames:v", "1", "-q:v", "4"], out)
                if err:
                    raise RuntimeError(err)
                os.utime(out, (t, t))
            drive.upload_dir(pack, folder)                   # обе одной командой: у Диска лимит на число запросов в минуту
            print(f"{x['Path']}: " + ", ".join(f"{n[len(flat) + 1:]} {(pack / n).stat().st_size // 1024} КБ" for n in jobs))
            made += 1
        except Exception as e:                               # один ролик не помешает остальным
            bad += 1
            print(f"{x['Path']}: копия не получилась: {e}")
        src.unlink(missing_ok=True)
        shutil.rmtree(pack, ignore_errors=True)
    print(f"копии для CRM: роликов {len(vids)} за {len(days)} дн., сделано {made}, не получилось {bad}"
          + (f", ещё {later} — в следующий раз" if later else ""))
    return 1 if bad else 0


def done_sheets(a, cfg: dict) -> int:
    """Все .mp4 папки Done/<день> (с подпапками) → по листу на ролик: _autoedit_state/peek/<путь через __>.jpg, и лёгкая копия
    со звуком рядом: <путь через __>_small.mp4."""
    dcfg = cfg["drive"]
    folder = a.name.rstrip("/")
    if ".." in folder.split("/"):
        print("путь с «..» не беру")
        return 1
    vids = [x for x in drive.list_files_recursive(folder) if x["Path"].lower().endswith(".mp4")]
    if not vids:
        print(f"в {folder} нет роликов")
        return 1
    work = ROOT / "work" / "peek"
    font = FONT if Path(FONT).exists() else None
    for x in vids:
        flat = (folder + "/" + x["Path"]).replace("/", "__")
        src = drive.download(folder, x["Path"], work / "done" / flat, x.get("Size"), x.get("ID"))
        t1 = a.t1 or _duration(src)
        n = max(1, int((t1 - a.t0) * a.fps + 0.999))
        cols = 8
        rows = max(1, (n + cols - 1) // cols)
        out = work / f"{flat}.jpg"
        vf = sheet_filter(a.fps, False, cfg["render"]["hdr_tonemap"], cols, rows, font)
        cmd = ["-copyts", "-ss", f"{a.t0:.2f}"] + (["-to", f"{t1:.2f}"] if a.t1 else []) \
            + ["-i", str(src), "-vf", vf, "-frames:v", "1", "-q:v", "3"]
        small = work / f"{flat[:-4]}_small.mp4"
        for what, got, err in (("лист", out, _ffmpeg(cmd, out)), ("копия", small, light(src, small))):
            if err:
                print(f"{x['Path']}: {what}: ffmpeg: {err}")
                continue
            if got is small and x.get("ModTime"):            # по этому времени CRM узнаёт, что копия от этого ролика
                os.utime(got, (_stamp(x["ModTime"]),) * 2)
            drive.upload(got, f"{dcfg['state']}/peek/{got.name}")
        print(f"{flat}: {n} кадров ({a.fps:g} к/с, {a.t0:.1f}–{t1:.1f} с) → {dcfg['state']}/peek/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
