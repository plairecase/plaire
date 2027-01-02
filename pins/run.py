"""Пины для Pinterest: python -m pins.run --stage frames|photos|pins (workflow «Пины для Pinterest»).

frames — новые видео из Videos → листы-превью и log.jsonl в Pinterest/ на Диске.
photos — выбранные кадры без текста и фото с сайта → Pinterest/photos.
pins   — фото с сайта и кадры, которые владелец назвал номерами (--selected), → Pinterest/pins + pins.csv.
Исходники только читаются. ID файлов Диска не пишутся ни в лог запуска, ни в log.jsonl.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S = json.loads((ROOT / "pins/settings.json").read_text(encoding="utf-8"))
PLAN = json.loads((ROOT / "pins/plan.json").read_text(encoding="utf-8"))
COLUMNS = ["Title", "Media URL", "Pinterest board", "Thumbnail", "Description", "Link", "Publish date", "Keywords"]
VIDEO = {".mp4", ".mov", ".m4v"}


def say(text: str) -> None:
    print(text, flush=True)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text + "\n\n")


def read_log() -> list[dict]:
    from analyze import drive
    return [json.loads(x) for x in drive.read_text(f"{S['folder']}/log.jsonl").splitlines() if x.strip()]


def write_log(log: list[dict]) -> None:
    from analyze import drive
    drive.write_text(f"{S['folder']}/log.jsonl", "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in log))


def numbers(text: str) -> list[int]:
    """«3, 7 12-14» → [3, 7, 12, 13, 14]: порядок владельца, без повторов."""
    out: list[int] = []
    for x in re.split(r"[,;\s]+", re.sub(r"\s*[-–]\s*", "-", text.replace("№", " ")).strip()):
        if not x:
            continue
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", x)
        if not m:
            raise SystemExit(f"не понял номер кадра: «{x}»")
        a, b = int(m[1]), int(m[2] or m[1])
        out += [n for n in range(a, b + 1) if n not in out]
    return out


def rules() -> str:
    """Отпечаток правил отбора: сменили порог — видео проверяются заново."""
    keys = ("fps", "sharp_min", "sharp_top", "clip_max", "luma", "ssim_min", "phash_max")
    return hashlib.sha256(json.dumps([S[k] for k in keys]).encode()).hexdigest()[:8]


def sources(cfg: dict) -> list[dict]:
    """Видео из папки исходников с md5; запрещённые владельцем и копии одного файла — без них."""
    from analyze import drive
    raw = drive._run("lsjson", f"{drive.REMOTE}{cfg['drive']['sources']}", "-R", "--files-only", "--hash", "--fast-list")
    out, seen = [], set()
    for f in sorted(json.loads(raw or "[]"), key=lambda f: f["Path"]):
        md5 = (f.get("Hashes") or {}).get("md5") or f"{f['Name']}#{f['Size']}"
        if Path(f["Name"]).suffix.lower() not in VIDEO or f["Name"] in cfg.get("exclude_sources", {}) or md5 in seen:
            continue
        seen.add(md5)
        out.append({"name": f["Name"], "path": f["Path"], "size": f["Size"], "id": f["ID"], "hash": md5})
    return out


def stage_frames(limit: int, work: Path) -> int:
    from analyze import drive
    from pins import frames as fr
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    log = read_log()
    done = {x["hash"] for x in log if x["type"] == "video" and x.get("rules") == rules()}
    todo = [f for f in sources(cfg) if f["hash"] not in done]
    waiting = len(todo)
    if limit:
        todo = todo[:limit]
    t0, cands, videos, failed = time.monotonic(), [], [], 0
    for f in todo:
        if time.monotonic() - t0 > S["budget_min"] * 60:
            break
        src = work / "src" / f"{f['hash'][:12].replace('/', '_')}{Path(f['name']).suffix}"
        try:
            drive.download(cfg["drive"]["sources"], f["path"], src, f["size"], f["id"])
            got, why = fr.from_video(src, f["name"], (cfg.get("exclude_ranges") or {}).get(f["name"]) or [], S,
                                     work / "frames")
        except Exception as e:                                # noqa: BLE001 — одно битое видео не роняет запуск
            failed += 1
            print(f"{f['name']}: не разобрано ({type(e).__name__}: {str(e).replace(f['id'], '…')[-200:]})", flush=True)
            continue
        finally:
            src.unlink(missing_ok=True)
        print(f"{f['name']}: подошло {len(got)}; {why}", flush=True)
        videos.append({"type": "video", "source": f["name"], "hash": f["hash"], "rules": rules(), "passed": len(got), "stats": why})
        cands += got
    shown = [x["phash"] for x in log if x["type"] == "frame"]
    fresh = fr.unique(cands, S["phash_max"], shown)
    best = fr.rank(fresh, S["per_run"], S["per_video"])
    n0 = max([x["n"] for x in log if x["type"] == "frame"], default=0)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d_%H%M")
    entries = []
    for i, c in enumerate(best, n0 + 1):
        c["n"] = i
        entries.append({"type": "frame", "n": i, "source": c["source"], "t": c["t"],
                        "size": c["size"], "sharp": round(c["sharp"], 1), "clip": round(c["clip"], 4), "luma": c["luma"],
                        "phash": c["phash"], "state": c["state"], "case": c["case"], "has_face": c["has_face"]})
    out = work / "contact"
    out.mkdir(parents=True, exist_ok=True)
    pages = fr.sheets(best, out, stamp) if best else []
    for p in pages:
        drive.upload(p, f"{S['folder']}/contact/{p.name}")
    write_log(log + videos + entries)                         # последним: прерванный запуск повторится целиком
    say(f"Видео обработано: {len(videos)}, не разобрано: {failed}, осталось: {waiting - len(videos)}. "
        f"Кадров прошло проверки: {len(cands)}, без повторов: {len(fresh)}, на листах: {len(best)} (листов {len(pages)}). "
        f"С лицами: {sum(c['has_face'] for c in best)}. Порог резкости: {S['sharp_min']}.")
    return 1 if failed and not videos else 0


def stage_photos(selected: str, work: Path) -> int:
    """Чистые фото без текста (владелец 24.12): выбранные кадры в полном размере и 8 фото с сайта → Pinterest/photos."""
    import cv2
    from analyze import drive
    from pins import frames as fr
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    log = read_log()
    known = {x["n"]: x for x in log if x["type"] == "frame"}
    nums = numbers(selected)
    if bad := [n for n in nums if n not in known]:
        raise SystemExit(f"нет таких кадров: {bad}")
    out = work / "photos"
    out.mkdir(parents=True, exist_ok=True)
    for i, key in enumerate(PLAN["photos"], 1):
        (out / f"site_{i}_{key}.jpg").write_bytes(photo(key, work).read_bytes())
    videos = {f["name"]: f for f in sources(cfg)}
    for name in dict.fromkeys(known[n]["source"] for n in nums):
        v = videos[name]
        src = drive.download(cfg["drive"]["sources"], v["path"], work / "src" / f"one{Path(name).suffix}", None, v["id"])
        info = fr.probe(src)
        for x in (known[n] for n in nums if known[n]["source"] == name):
            f = out / f"video_{x['n']:03d}_{re.sub(r'[^A-Za-z0-9_-]+', '_', Path(name).stem)}_{x['t']:.1f}s.jpg"
            cv2.imwrite(str(f), fr.grab(src, x["t"], info), [cv2.IMWRITE_JPEG_QUALITY, 95])
            x["file"] = f"photos/{f.name}"
        src.unlink(missing_ok=True)
    drive.upload_dir(out, f"{S['folder']}/photos")
    write_log(log)
    say(f"Чистых фото: {len(list(out.iterdir()))} (с сайта {len(PLAN['photos'])}, из видео {len(nums)}).")
    return 0


def assign(pins: list[dict], frames: list[dict]) -> dict[str, dict]:
    """Кадры владельца → места «video»: по кругу, на одной ссылке кадр не повторяется; не хватило — места нет в ответе."""
    out, used, count = {}, {}, {f["n"]: 0 for f in frames}
    slots = [p for p in pins if p["image"].get("video") and "frame" not in p["image"]]
    for p in sorted(slots, key=lambda p: p["id"].rsplit("_", 1)[1]):
        free = [f for f in frames if f["n"] not in used.setdefault(p["link"], set())]
        if free:
            f = min(free, key=lambda f: count[f["n"]])
            used[p["link"]].add(f["n"])
            count[f["n"]] += 1
            out[p["id"]] = f
    return out


def schedule(pins: list[dict], start: dt.date | None) -> list[tuple[dict, str]]:
    """По 2 пина в день, в один день — разные ссылки; первыми — ссылки, где пинов осталось больше."""
    left: dict[str, list] = {}
    for p in pins:
        left.setdefault(p["link"], []).append(p)
    order, out, day = {k: i for i, k in enumerate(left)}, [], 0
    last: dict[str, int] = {}
    while any(left.values()):
        links = sorted((k for k, v in left.items() if v), key=lambda k: (-len(left[k]), last.get(k, -99), order[k]))[:2]
        for hour, k in zip((9, 18), links):
            when = f"{(start + dt.timedelta(day)).isoformat()}T{hour:02d}:00:00" if start else ""
            out.append((left[k].pop(0), when))
            last[k] = day
        day += 1
    return out


def table(rows: list[tuple[dict, str]]) -> str:
    f = io.StringIO()
    w = csv.writer(f)
    w.writerow(COLUMNS)
    for p, when in rows:
        w.writerow([p["title"], "", p["board"], "", p["description"], p["link"] + S["utm"], when, p["keywords"]])
    return f.getvalue()


def files_table(rows: list[tuple[dict, str]]) -> str:
    """Какая картинка к какой строке pins.csv: в формате Pinterest колонки для имени файла нет."""
    f = io.StringIO()
    w = csv.writer(f)
    w.writerow(["File", "Title", "Link", "Publish date"])
    for p, when in rows:
        w.writerow([f"{p['id']}.jpg", p["title"], p["link"] + S["utm"], when])
    return f.getvalue()


def photo(key: str, work: Path) -> Path:
    name = PLAN["photos"][key]
    out = work / "site" / name
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(S["cdn"] + name, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            out.write_bytes(r.read())
    return out


def stage_pins(selected: str, start: str, work: Path, local: bool = False) -> int:
    from analyze import drive
    from pins import layout
    log = [] if local else read_log()
    known = {x["n"]: x for x in log if x["type"] == "frame"}
    # без номеров — прежний выбор владельца, чтобы повторный запуск не выбросил его кадры
    nums = numbers(selected) or next((x["numbers"] for x in reversed(log) if x["type"] == "choice"), [])
    if bad := [n for n in nums if n not in known]:
        raise SystemExit(f"нет таких кадров: {bad}")
    fixed = {} if local else {p["id"]: p["image"]["frame"] for p in PLAN["pins"] if "frame" in p["image"]}
    used = list(dict.fromkeys([*nums, *fixed.values()]))
    if bad := [n for n in used if "file" not in known.get(n, {})]:
        raise SystemExit(f"сначала выгрузите эти кадры: --stage photos --selected {bad}")
    faces = [n for n in used if known[n]["has_face"]]          # лица — только с отдельного «ок» владельца
    slots = assign(PLAN["pins"], [known[n] for n in nums if n not in faces])
    slots |= {k: known[n] for k, n in fixed.items() if n not in faces}
    out = work / "pins"
    out.mkdir(parents=True, exist_ok=True)
    ready, entries, problems = [], [], []
    for p in PLAN["pins"]:
        img = p["image"]
        try:
            if img.get("video"):
                f = slots.get(p["id"])
                if not f:
                    continue
                src = work / "chosen" / Path(f["file"]).name
                if not src.exists():
                    drive.download(f"{S['folder']}/photos", src.name, src)
                hand = PLAN["frames"].get(str(f["n"]), {})     # место чехла, заданное глазами, главнее поиска по цвету
                bbox = hand.get("bbox") or (f["case"] or {}).get("bbox")
                im, kind = layout.video(src, bbox, p["head"], p["sub"], S["max_upscale"],
                                        hand.get("close", False), hand.get("panel", False))
                origin = {"frame": f["n"], "source": f["source"], "t": f["t"]}
                if not bbox:
                    problems.append(f"{p['id']}: чехол по цвету не найден, кроп по центру — проверьте глазами")
            else:
                im, kind = layout.site(photo(img["photo"], work), img["variant"], p["head"], p["sub"]), img["variant"]
                origin = {"site_photo": S["cdn"] + PLAN["photos"][img["photo"]]}
            layout.save(im, out / f"{p['id']}.jpg")
        except ValueError as e:                              # кадр мал или чехол не помещается: пина нет, остальные — есть
            problems.append(f"{p['id']}: {e}")
            continue
        ready.append(p)
        entries.append({"type": "pin", "file": f"pins/{p['id']}.jpg", "layout": kind, **origin})
    rows = schedule(ready, dt.date.fromisoformat(start) if start else None)
    (work / "pins.csv").write_text(table(rows), encoding="utf-8", newline="")
    (work / "pins_files.csv").write_text(files_table(rows), encoding="utf-8", newline="")
    if not local:
        drive.upload_dir(out, f"{S['folder']}/pins")
        for n in ("pins.csv", "pins_files.csv"):
            drive.upload(work / n, f"{S['folder']}/{n}")
        choice = [{"type": "choice", "numbers": nums}] if nums else []
        write_log([x for x in log if x["type"] not in ("pin", "choice")] + choice + entries)
    say(f"Пинов готово: {len(ready)} из {len(PLAN['pins'])} (фото с сайта: {sum('site_photo' in e for e in entries)}, "
        f"кадры из видео: {sum('frame' in e for e in entries)}).")
    if faces:
        say(f"Кадры с лицами не взяты, нужно отдельное «ок»: {faces}")
    for x in problems:
        say("⚠️ " + x)
    return 0


def main(argv=None) -> int:
    a = argparse.ArgumentParser()
    a.add_argument("--stage", choices=["frames", "photos", "pins"], required=True)
    a.add_argument("--selected", default="")
    a.add_argument("--start-date", default="")
    a.add_argument("--limit", type=int, default=0, help="frames: сколько видео взять (0 — все, что успеем)")
    a.add_argument("--local", action="store_true", help="pins: без Диска, только фото с сайта")
    a = a.parse_args(argv)
    work = ROOT / "work" / "pins"
    if a.stage == "frames":
        return stage_frames(a.limit, work)
    if a.stage == "photos":
        return stage_photos(a.selected, work)
    return stage_pins(a.selected, a.start_date.strip(), work, a.local)


if __name__ == "__main__":
    sys.exit(main())
