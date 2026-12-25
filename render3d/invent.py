"""Новые 3D-сцены: система придумывает одну-две в неделю сама, а в ролики они попадают только после «да» владельца (25.12).

make   — берёт замыслы, которых владелец ещё не видел (render3d/ideas), для каждого пробует сотни бросков, негодные отсеивает по
         правилам (render3d/scene_rules), из годных выбирает лучший → рядом рецепт sc_st_….json и запись движения sc_st_….npz;
render — кадры пробного клипа: один цвет, кусок k/n;
show   — клип со звуком (коньячный, за ним чёрный) и лист кадров: это и показываем владельцу; --put — ещё и на Диск;
mark   — владелец клип увидел: ждём ответа и второй раз этот замысел не предлагаем;
keep   — «да»: рецепт и запись уходят в render3d/invented, дальше сцена живёт как остальные упаковки (render3d/day_scenes.learn);
drop   — «нет»: этого замысла больше не будет никогда.
Сцена на диске — путь без расширения: work/new3d/sc_st_tower. Раз в неделю всё это делает .github/workflows/new_scenes.yml.

Память — render3d/invented/log.json. Claude здесь не вызывается, платного ничего нет: физика и Blender.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import re
import shutil
import subprocess
import time
import zlib
from pathlib import Path

import numpy as np

from render3d import day_scenes as day, ideas, motion_bake as mb, scene_rules as rules

ROOT = Path(__file__).resolve().parents[1]
HOME, LOG = day.INVENTED, day.INVENTED / "log.json"
WAIT, YES, NO, WEAK = "ждёт ответа", "да", "нет", "не показали"      # WEAK — кадры не понравились мне самой системе: замысел ещё вернётся
WAITING = 3                                                       # больше клипов без ответа владельца не копим: не заваливать вопросами
TRIES, ENOUGH = 480, 16                                           # бросков на замысел; годных столько — хватит, чтобы выбрать лучший
FRAMES, RES, SAMPLES = day.SHORT, "720x1280", 20
SHELF = "3d_new"                                                  # папка проб на Диске, внутри служебной
# солнце и бумага новой сцены: и слева, и справа, всегда сбоку и невысоко — кожа рельефная, тень длинная
SUNS = (("солнце слева", (-152.0, 30.0)), ("солнце справа", (-30.0, 32.0)), ("солнце слева сверху", (-146.0, 38.0)), ("солнце справа, длинная тень", (-24.0, 29.0)),
        ("солнце слева, длинная тень", (-160.0, 28.5)))
PAPERS = ((day.WHITE, day.SAND), (day.SAND, day.WHITE), (day.STONE, day.WHITE), (day.WHITE, day.STONE), (day.SAND, day.STONE))


# ------------------------------------------------------------------ память
def memory() -> dict:
    return json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else {}


def remember(idea: str, state: str, why: str = "") -> None:
    log = memory()
    log[idea] = {"state": state, "day": time.strftime("%Y-%m-%d", time.gmtime()), **({"why": why} if why else {})}
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text(json.dumps(log, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def unseen(log: dict | None = None) -> list[str]:
    """Что ещё можно предложить, по очереди: владелец этого не видел. Слабые пробы — в конец."""
    log = memory() if log is None else log
    fresh = [i for i in ideas.IDEAS if i not in log]
    return fresh + sorted((i for i in ideas.IDEAS if log.get(i, {}).get("state") == WEAK), key=lambda i: log[i]["day"])


# ------------------------------------------------------------------ поиск броска
def seen(got: dict) -> tuple:
    """Движение замысла глазами зрителя: (середины, повороты, камера) на кадрах 0…75."""
    q = np.asarray(got["quat"], float)[1:FRAMES + 2]
    at = np.asarray(got["pos"], float)[1:FRAMES + 2] + mb.spin(q, mb.MID) + (0, 0, 0.02)
    return at, q, [day.along(got["path"], f / rules.FPS) for f in range(len(at))]


def judge(got: dict) -> list[str]:
    at, q, eye = seen(got)
    return rules.packshot(at, q, eye, got["main"], got["hit"], got["hits"], got.get("wall", False), got.get("around", False)) \
        + rules.lively(at, q, eye, got["hit"])


def score(got: dict) -> float:
    """Какой из годных бросков красивее: главный чехол крупнее, движение видно с первого кадра и нигде не мельтешит, после удара
    всё быстро замирает, а чехол лежит чуть повёрнутым к зрителю."""
    at, q, eye = seen(got)
    px = np.array([rules.view(eye[f], rules.corners(at[f], q[f]).reshape(-1, 3)).reshape(-1, 8, 2) for f in range(len(at))])
    shown = ((px.max(2) > 0) & (px.min(2) < 1)).all(-1)                # в кадре хоть краем
    go = np.abs(np.diff(px, axis=0)).max((2, 3)) * (shown[1:] & shown[:-1])
    go, hit, main = go.max(1), round(got["hit"] * rules.FPS), got["main"]
    wide = float(np.ptp(px[-1, main, :, 0]))
    still = next((f for f in range(hit, len(go)) if go[f:].max() < 0.004), len(go))
    turn = abs(ideas.yaw_of(q[-1, main]))
    return round(1.6 * min(wide, 0.64) / 0.64 + min(go[:4].mean() / 0.02, 1.0) + min(np.mean(go[:hit] > 0.006), 1.0)
                 - 6.0 * max(float(np.sort(go)[-2]) - 0.16, 0.0) - 1.2 * max((still - hit) / rules.FPS - 0.25, 0.0)
                 - 0.5 * abs(got["hit"] - 0.75) - (0.0 if 3 < turn < 16 or got.get("wall") else 0.2), 4)


def attempt(job: tuple) -> tuple:
    idea, seed = job
    try:
        got = ideas.IDEAS[idea][0](np.random.default_rng(seed))
    except ideas.Miss as e:
        return seed, None, f"бросок: {e}"
    bad = judge(got)
    return (seed, None, re.sub(r":.*| на -?\d.*| \d.*", "", bad[0])) if bad else (seed, score(got), "")


def search(idea: str, start: int, tries: int = TRIES, jobs: int | None = None) -> tuple[int | None, dict]:
    """Лучший бросок замысла: (его число, отчёт). Не нашлось — None и почему."""
    jobs, good, why, done = jobs or min(4, os.cpu_count() or 1), [], {}, 0
    with cf.ProcessPoolExecutor(jobs) as pool:
        for a in range(0, tries, 8 * jobs):
            for seed, s, bad in pool.map(attempt, [(idea, start + k) for k in range(a, min(a + 8 * jobs, tries))]):
                done += 1
                if s is None:
                    why[bad] = why.get(bad, 0) + 1
                else:
                    good.append((s, seed))
            if len(good) >= ENOUGH:
                break
    best = max(good, default=None)
    return (best[1] if best else None), {"tries": done, "good": len(good), "score": best[0] if best else None,
                                         "why": dict(sorted(why.items(), key=lambda x: -x[1])[:3])}


def recipe(idea: str, seed: int, got: dict, look: int) -> dict:
    """Всё, из чего day_scenes.learn собирает сцену. look — какой по счёту: от сцены к сцене меняются солнце и бумага."""
    (sun, way), (a, b) = SUNS[look % len(SUNS)], PAPERS[look % len(PAPERS)]
    az, el = got["path"][0][2], got["path"][-1][3]
    camera = f"{'облетает' if got.get('around') else 'плывёт'} {'слева' if az < -90 else 'справа'}, в конце {'сверху в 3/4' if el < 50 else 'почти сверху'}"
    return {"shot": f"sc_st_{idea}", "desc": ideas.IDEAS[idea][1], "seed": seed, "made": time.strftime("%Y-%m-%d", time.gmtime()),
            "hit": round(float(got["hit"]), 3), "main": int(got["main"]), "alone": got["pos"].shape[1] == 1, "say": [sun, camera, ideas.IDEAS[idea][1].split(" (")[0]],
            "end_at": 0.8, "fstop": 2.8, "paper": {"cognac": a, "black": b}, "light": {"sun": list(way), "reach": 84.0, "power": 1.15},
            "path": [[round(float(p[0]), 3), *(round(float(x), 2) for x in p[1:4]), [round(float(x), 2) for x in p[4]]] for p in got["path"]],
            **({"wall": True} if got.get("wall") else {}), **({"around": True} if got.get("around") else {})}


def write(idea: str, seed: int, look: int, out: Path) -> Path:
    got = ideas.IDEAS[idea][0](np.random.default_rng(seed))
    home = Path(out) / f"sc_st_{idea}"
    home.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(home.with_suffix(".npz"), pos=np.float32(got["pos"]), quat=np.float32(got["quat"]), hits=np.float32(got["hits"]),
                        **({"rub": np.float32(got["rub"])} if "rub" in got else {}))
    home.with_suffix(".json").write_text(json.dumps(recipe(idea, seed, got, look), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return home


def make(out: Path, want: int = 2, only: str = "", log=print) -> list[str]:
    """Одна-две новые сцены в out. → слова сцен."""
    known = memory()
    asked = [x for x in only.split(",") if x]
    waiting = [i for i, v in known.items() if v["state"] == WAIT]
    if not asked and waiting:
        want = min(want, WAITING - len(waiting))
        log(f"ещё ждут ответа владельца: {', '.join(waiting)} — новых сцен сейчас не больше {max(want, 0)}")
        if want <= 0:
            return []
    line, made = asked or unseen(known), []
    log(f"замыслов, которых владелец ещё не видел: {len(unseen(known))}")
    look = len(known)
    for idea in line:
        if len(made) >= max(want, len(asked)):
            break
        seed, got = search(idea, zlib.crc32(f"{idea} {time.strftime('%G-%V', time.gmtime())}".encode()) % 100000)
        log(f"  {idea}: бросков {got['tries']}, годных {got['good']}, оценка {got['score']}; отсеяно: "
            + ("; ".join(f"{w} — {n}" for w, n in got["why"].items()) or "нет"))
        if seed is None:
            continue
        write(idea, seed, look, out)
        made.append(idea)
        look += 1
    return made


# ------------------------------------------------------------------ проба: кадры, клип, лист
def learn(home: Path) -> dict:
    """Проба становится известна этому процессу — и только ему: в ролики она не попадёт."""
    r = json.loads(Path(home).with_suffix(".json").read_text(encoding="utf-8"))
    day.learn(r, str(Path(home).with_suffix("").resolve()))
    return r


def frames_of(home: Path, color: str) -> Path:
    return Path(home).parent / "frames" / f"{Path(home).stem}_{color}"


def render(home: Path, color: str, part: str = "0/1", res: str = RES, samples: int = SAMPLES, detail: float = 0.6) -> int:
    r = learn(home)
    k, n = (int(x) for x in part.split("/"))
    return day.main(["--shot", r["shot"], "--color", color, "--out", str(frames_of(home, color)), "--only", ",".join(map(str, range(1, FRAMES + 1)[k::n])),
                     "--samples", str(samples), "--res", res, "--detail", str(detail)])


def moments(hit: float) -> list[int]:
    """Кадры для листа: начало, движение, удар, покой."""
    h = hit * rules.FPS
    return [max(1, min(FRAMES, 1 + round(x))) for x in (0, h * 0.4, h * 0.75, h + 1, h + 9, FRAMES - 4)]


def picture(home: Path, hit: float) -> list[str]:
    """Проверка по самим кадрам: все на месте, бумага светлая, под логотипом чисто."""
    import cv2
    bad = []
    for color in ("cognac", "black"):
        got = {int(p.stem[1:]): p for p in frames_of(home, color).glob("f*.png")}
        if len(got) < FRAMES:
            bad.append(f"{color}: кадров {len(got)} из {FRAMES}")
            continue
        for f in (round((hit + rules.SETTLE) * rules.FPS), FRAMES - 2):
            g = cv2.cvtColor(cv2.imread(str(got[f])), cv2.COLOR_BGR2GRAY).astype(float) / 255
            top = g[int(0.14 * g.shape[0]):int(0.30 * g.shape[0])]
            if top.mean() < 0.72 or np.ptp(np.percentile(top, (2, 98))) > 0.16:
                bad.append(f"{color}, кадр {f}: под логотипом не чисто ({top.mean():.2f}, разброс {np.ptp(np.percentile(top, (2, 98))):.2f})")
    return bad


def card(folder: Path, size: tuple[int, int], mark: Path = ROOT / "remotion" / "public" / "brand_logo" / "plaire.png") -> list[tuple[Path, float]]:
    """Конец ролика поверх пробы — логотип, кнопка, сайт, размеры и время как в remotion/src/components/EndFrame.tsx: владелец видит
    сцену на её месте в ролике. → [(картинка, через сколько секунд после удара)]; логотип не скачался — ничего."""
    from PIL import Image, ImageDraw, ImageFont
    from render import logo
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    ink = json.loads((ROOT / "brand.json").read_text(encoding="utf-8"))["palette"]["ink"]
    if not mark.exists() and not logo.fetch(cfg["hybrid"]["logo_url"], mark):
        return []
    font = lambda px: ImageFont.truetype(str(ROOT / "remotion" / "public" / "fonts" / "TikTokSans-600-normal.ttf"), px)        # noqa: E731
    letters = Image.open(mark).getchannel("A")
    letters = letters.resize((500, round(500 * letters.height / letters.width)), Image.LANCZOS)
    top, middle, layers = 300, 540, []

    def layer(after: float):
        im = Image.new("RGBA", (1080, 1920), ink + "00")
        layers.append((im, after))
        return im, ImageDraw.Draw(im)
    im, _ = layer(0.13)
    im.paste(Image.new("RGBA", letters.size, ink), (middle - 250, top), letters)
    im, pen = layer(0.25)
    say, half = cfg["end_card"]["cta"], font(50).getlength(cfg["end_card"]["cta"]) / 2
    y = top + letters.height + 36
    pen.rounded_rectangle((middle - half - 54, y, middle + half + 54, y + 96), 48, fill=ink)
    pen.text((middle, y + 48), say, font=font(50), fill="#ffffff", anchor="mm")
    im, pen = layer(0.40)
    site, gap = "plaire.eu", 0.03 * 44
    x = middle - (font(44).getlength(site) + gap * len(site)) / 2
    for ch in site:
        pen.text((x, y + 96 + 12 + 28), ch, font=font(44), fill=ink, anchor="lm")
        x += font(44).getlength(ch) + gap
    out = []
    for k, (im, after) in enumerate(layers):
        out.append((Path(folder) / f"card{k}.png", after))
        im.resize(size, Image.LANCZOS).save(out[-1][0])
    return out


def clip(home: Path, r: dict) -> Path:
    """Клип для владельца: коньячный, за ним чёрный, каждый со своим звуком сцены и с концом ролика поверх."""
    import cv2
    from audio import physics, scene_sound
    home, dur = Path(home), FRAMES / rules.FPS
    x = scene_sound.track(r["shot"], 0.0, dur)
    n = int(round(dur * physics.SR))
    x = np.zeros((n, 2)) if x is None else np.vstack([x, np.zeros((max(n - len(x), 0), 2))])[:n]
    wav, out = home.with_suffix(".wav"), home.with_suffix(".mp4")
    physics.write(0.5 * np.vstack([x, x]), wav)                          # с запасом: в ролике удар тоже не громче музыки в разы
    films = [frames_of(home, c) / "f%04d.png" for c in ("cognac", "black")]
    layers = card(home.parent, cv2.imread(str(films[0]) % 1).shape[1::-1])
    give = [a for f in films for a in ("-framerate", str(rules.FPS), "-start_number", "1", "-i", str(f))] + ["-i", str(wav)] \
        + [a for p, _ in layers for a in ("-loop", "1", "-framerate", str(rules.FPS), "-t", str(dur), "-i", str(p))]
    chain = [f"[{3 + k}:v]format=rgba,fade=t=in:st={r['hit'] + after:.3f}:d=0.45:alpha=1,split[l{k}c0][l{k}c1]" for k, (_, after) in enumerate(layers)]
    for c in (0, 1):
        for k in range(len(layers)):
            chain.append(f"[{f'{c}:v' if k == 0 else f'v{k - 1}c{c}'}][l{k}c{c}]overlay=0:0:format=rgb[v{k}c{c}]")
    last = [f"[v{len(layers) - 1}c{c}]" if layers else f"[{c}:v]" for c in (0, 1)]
    even = "scale=out_color_matrix=bt709:out_range=tv:flags=bicubic+accurate_rnd+full_chroma_int,format=yuv420p"      # цвет как в кадрах, на любом экране
    subprocess.run(["ffmpeg", "-y", "-v", "error", *give, "-filter_complex", ";".join([*chain, f"{last[0]}{last[1]}concat=n=2:v=1,{even}[v]"]),
                    "-map", "[v]", "-map", "2:a", "-c:v", "libx264", "-preset", "slow", "-crf", "17",
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", str(out)], check=True)
    return out


def sheet(home: Path, hit: float, wide: int = 300) -> Path:
    """Кадры клипа одной картинкой: сверху коньячный, снизу чёрный."""
    import cv2
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(Path(home).with_suffix(".mp4")), "-vf",
                          f"scale={wide}:-2:flags=area+accurate_rnd+full_chroma_int,format=bgr24", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(2 * FRAMES, -1, wide, 3)
    rows = [np.hstack([frames[base + f - 1] for f in moments(hit)]) for base in (0, FRAMES)]
    out = Path(home).with_suffix(".jpg")
    cv2.imwrite(str(out), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])
    return out


def show(home: Path, log=print) -> bool:
    """Клип и лист пробы. False — показывать нечего: не все кадры дошли."""
    r = learn(home)
    bad = picture(home, r["hit"])
    log(f"\n## {r['shot']}\n\n{r['desc']}. {r['say'][0].capitalize()}, камера {r['say'][1]}.\n\nКартинка: " + ("; ".join(bad) or "чисто"))
    if any("кадров" in b for b in bad):
        return False
    clip(home, r)
    sheet(home, r["hit"])
    return True


def put(home: Path) -> str:
    """Проба — на Диск, в служебную папку, по дням: в папки с роликами она не попадает."""
    from analyze import drive
    state = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))["drive"]["state"]
    at = f"{state}/{SHELF}/{json.loads(Path(home).with_suffix('.json').read_text(encoding='utf-8'))['made']}"
    for ext in (".mp4", ".jpg", ".json", ".npz"):
        drive.upload(Path(home).with_suffix(ext), f"{at}/{Path(home).stem}{ext}")
    return at


# ------------------------------------------------------------------ ответ владельца
def keep(home: Path) -> str:
    HOME.mkdir(parents=True, exist_ok=True)
    for ext in (".json", ".npz"):
        shutil.copy(Path(home).with_suffix(ext), HOME / f"{Path(home).stem}{ext}")
    remember(Path(home).stem.removeprefix("sc_st_"), YES)
    return Path(home).stem


def drop(idea: str, why: str = "", state: str = NO) -> None:
    idea = idea.removeprefix("sc_st_")
    for ext in ("json", "npz"):
        (HOME / f"sc_st_{idea}.{ext}").unlink(missing_ok=True)
    remember(idea, state, why)


def _out(name: str, value) -> None:
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(f"{name}={value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)}\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("do", choices=["make", "render", "show", "mark", "keep", "drop", "left"])
    ap.add_argument("what", nargs="*", help="пути проб без расширения (render, show, keep) или слова замыслов (mark, drop)")
    ap.add_argument("--out", type=Path, default=ROOT / "work" / "new3d")
    ap.add_argument("--want", type=int, default=2)
    ap.add_argument("--only", default="", help="make: именно эти замыслы, через запятую")
    ap.add_argument("--color", choices=["cognac", "black"], default="cognac")
    ap.add_argument("--part", default="0/1")
    ap.add_argument("--parts", type=int, default=3, help="make: на сколько кусков делить клип в матрице GitHub")
    ap.add_argument("--res", default=RES)
    ap.add_argument("--samples", type=int, default=SAMPLES)
    ap.add_argument("--report", type=Path, help="show: дописать сюда, что получилось")
    ap.add_argument("--put", action="store_true", help="show: выложить на Диск")
    ap.add_argument("--why", default="")
    ap.add_argument("--weak", action="store_true", help="drop: не показали владельцу — вернёмся к замыслу с другим броском")
    a = ap.parse_args(argv)
    if a.do == "make":
        made = make(a.out, a.want, a.only)
        _out("made", made)
        _out("count", str(len(made)))
        _out("matrix", {"include": [{"shot": f"sc_st_{i}", "color": c, "part": f"{k}/{a.parts}", "piece": f"{i}-{c}-{k}"}
                                    for i in made for c in ("cognac", "black") for k in range(a.parts)]})
        print("новые сцены: " + (", ".join(made) or "нет"))
    elif a.do == "render":
        for home in a.what:
            render(Path(home), a.color, a.part, a.res, a.samples)
    elif a.do == "show":
        lines = [f"# Новые 3D-сцены — пробы ({time.strftime('%Y-%m-%d %H:%M', time.gmtime())} UTC)"]
        done = [home for home in a.what if show(Path(home), lines.append)]
        if a.put:
            lines += [f"\n{Path(home).stem} → {put(Path(home))}" for home in done]
        print("\n".join(lines))
        if a.report:
            a.report.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return int(len(done) < len(a.what))
    elif a.do == "mark":
        for idea in a.what:
            remember(idea.removeprefix("sc_st_"), WAIT)
    elif a.do == "keep":
        for home in a.what:
            print("в роликах будет", keep(Path(home)))
    elif a.do == "drop":
        for idea in a.what:
            drop(idea, a.why, WEAK if a.weak else NO)
    else:
        print(f"ещё не показано: {len(unseen())} — {', '.join(unseen())}")
        print("ждут ответа: " + (", ".join(i for i, v in memory().items() if v["state"] == WAIT) or "нет"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
