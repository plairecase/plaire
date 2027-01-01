"""Архивариус (раздел 7 задания): отпечаток каждого ролика в `_autoedit_state/archive/index.jsonl`.

    python -m agents.archivist update      # все манифесты + статусы публикаций + pHash первого кадра → архив
    python -m agents.archivist report      # отчёт этапа 1: сколько роликов, частые слова/конструкции, структуры
    python -m agents.archivist calibrate   # пороги похожести по размеченным парам (agents/calibration/pairs.json)

Источники: `_autoedit_state/manifests/*.json` (с 02.12), `Done/<папка>/manifest.json` (раньше),
`_publish/done/<ID папки ролика>.json` (что опубликовано). На Диск пишет только в `_autoedit_state/archive/`.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from collections import Counter
from pathlib import Path

from planner import shelf

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
ARCH = "_autoedit_state/archive/index.jsonl"

# структура старых шаблонов (до агентов) — по битам, как в задании (раздел 11)
OLD_STRUCTURES = {
    "p_studio_to_life": ["hero_hook", "feature", "proof_life", "loop"],
    "p_gloves_pov": ["hero_hook", "close_click", "profile_slim", "loop"],
    "p_studio_pov": ["hero_hook", "feature", "feature", "loop"],
    "p_street_pov": ["street_hook", "close_click", "proof_hand", "loop"],
    "p_life_pov": ["life_hook", "close_click", "proof_pocket", "loop"],
}
OLD_PACK = {"text_layout": "reveal_top", "text_animation": "reveal", "transition_3d": "fly", "pacing": "calm",
            "audio_mode": "music"}


def weight(rec: dict, today: dt.date) -> float:
    """Вес записи для похожести: опубликованные — всегда 1; неопубликованные daily — 30 дней; test — 7 дней."""
    if any((rec.get("published") or {}).values()):
        return 1.0
    age = (today - dt.date.fromisoformat(rec["date"])).days
    limit = 7 if rec.get("origin") == "test" else 30
    return 1.0 if age <= limit else 0.0


def _texts() -> dict:
    data = json.loads((ROOT / "texts.json").read_text(encoding="utf-8"))
    items = data["items"] if isinstance(data, dict) else data
    return {t["id"]: t for t in items}


def _hook_text(item: dict, texts: dict) -> str:
    t = texts.get(item.get("hook_id") or "")
    if t:
        return " ".join(t.get("screens") or [t.get("text", "")]).strip()
    cap = (item.get("captions") or {}).get("tiktok", "")
    first = re.sub(r"\s*The slim condom case by Plaire\.?", "", cap.split("\n")[0]).strip()
    if item.get("script_id"):
        # ролики по сценариям до 18.12: текста хука в манифесте нет — берём начало подписи до эмодзи или конца фразы
        first = re.split(r"[\U0001F000-\U0001FAFF\u2600-\u27BF]|(?<=[.!?])\s", first)[0].strip()
    return first


TYPES = ("premium_product", "problem_solution", "gift_behind")
TEMPLATE_FORMATS = {"p_gloves_pov": "gloves_story", "p_street_pov": "street_pov", "p_life_pov": "life_pov",
                    "p_studio_pov": "studio_pov", "p_studio_to_life": "studio_to_life"}
FORMAT_IDS = ("studio3d", "studio_detail", "street_pov", "gloves_story", "life_pov", "studio_to_life",
              "problem_solution", "question_answer", "walletcheck", "gift_behind")


def _structure(it: dict) -> list[str]:
    """Биты ролика списком: в манифестах сценариев — строка «a → b(…) → c»."""
    st = it.get("structure")
    if isinstance(st, str) and st.strip():
        return [re.sub(r"\(.*?\)", "", x).strip() for x in st.split("→") if x.strip()]
    if isinstance(st, list) and st:
        return st
    tl = [b.get("role") for b in it.get("beats_timeline") or [] if b.get("role")]
    return tl or OLD_STRUCTURES.get(it.get("template"), ["hero_hook", "loop"])


def _format(it: dict) -> str:
    """Формат ролика (задание 17.12 §2.5): из манифеста, праздничный план, id сценария (…_studio3d_black), шаблон."""
    if it.get("format"):
        return it["format"]
    if it.get("season"):
        return "xmas"
    sid = str(it.get("script_id") or "")
    for f in sorted(FORMAT_IDS, key=len, reverse=True):
        if f"_{f}_" in sid:
            return f
    return TEMPLATE_FORMATS.get(it.get("template"), "studio3d")


def from_manifest(man: dict, src: str, texts: dict, folder_ids: dict, published: dict) -> list[dict]:
    from agents import similarity as sim
    out = []
    for it in man.get("items", []):
        files = it.get("files") or {}
        # с 04.12 (ролики по сценариям) поле type — тип сценария (premium_product…), а не «video»:
        # роликом считаем любой элемент с файлом ролика
        if it.get("type") != "video" and not (files.get("music") or files.get("clean")):
            continue
        music = files.get("music") or files.get("clean") or ""
        folder = music.rsplit("/", 1)[0] if "/" in music else ""
        if src.startswith("Done/") and folder and not folder.startswith(src.split("/")[1]):
            folder = f"{src.split('/')[1]}/{folder}"                # старые манифесты: путь внутри папки запуска
        test = (man.get("mode") == "test" and (folder.startswith("TEST_") or "_CHECK" in folder)) \
            or folder.startswith(("_agents_TEST", "_xmas_TEST"))         # тесты агентов и праздников не публикуются
        caps = it.get("captions") or {}
        tt = re.sub(r"\n\[sound:[^\]]*\]\s*$", "", caps.get("tiktok", "")).strip()
        ig = re.sub(r"\n\[sound:[^\]]*\]\s*$", "", caps.get("instagram", "")).strip()
        fid = folder_ids.get(folder)
        pub = published.get(fid, {}) if fid else {}
        script = it.get("script") or {}
        rec = {
            "id": re.sub(r"[^\w]+", "_", folder) if folder else it["id"],
            "date": man.get("date") or it["id"][:10], "origin": "test" if test else "daily",
            "published": {"tiktok": bool(pub.get("tiktok")), "instagram": bool(pub.get("instagram"))},
            "type": it.get("agent_type") or (it["type"] if it.get("type") in TYPES else "premium_product"),
            "structure": _structure(it),
            "series": it.get("series"), "world": it.get("world"), "color": it.get("color"),
            "tone": it.get("tone") or ("calm" if it.get("purpose") == "promote" else "calm"),
            "purpose": it.get("purpose"), "template": it.get("template"),
            "hook": it.get("hook_text") or script.get("hook_text") or _hook_text(it, texts), "hook_id": it.get("hook_id"),
            "hook_mechanic": it.get("hook_mechanic"), "on_screen": it.get("on_screen") or [],
            "caption_tt": tt, "caption_ig": ig, "caption_structure": it.get("caption_structure") or "legacy_facts",
            "hashtags": sim.hashtags(tt), "visual_pack": it.get("visual_pack") or dict(OLD_PACK),
            "clips": it.get("source_clips") or [], "music": (it.get("music") or {}).get("title"),
            # ИИ-агенты (задание 17.12 §2.5): формат ролика — для ротации и новизны
            "format": _format(it),
            # бриф 31.12: характер музыки, склейки на ударах, был ли голос и почему — сравнить с удержанием (agents/stats)
            **{k: it[k] for k in ("pace", "accents", "voice", "first") if it.get(k)},
            "first_frame_phash": None, "folder": folder, "folder_id": fid, "file": music.rsplit("/", 1)[-1], "source": src,
        }
        out.append(rec)
    return out


def collect(drive, cfg: dict, old: dict, frames: bool = True) -> list[dict]:
    """Все ролики из манифестов на Диске; pHash первого кадра берётся из прошлого архива или считается заново
    (frames=False — не скачивать ролики: вечерним агентам pHash не нужен)."""
    import time
    t0 = time.time()
    texts = _texts()
    st, done = cfg["drive"]["state"], cfg["drive"]["done"]
    dirs = json.loads(drive._run("lsjson", f"{drive.REMOTE}{done}", "-R", "--dirs-only", "--fast-list") or "[]")
    folder_ids = {d["Path"]: d["ID"] for d in dirs}
    real = {p: p for p in folder_ids}                       # путь из манифеста → где папка сейчас (вышедшие — в «Опубликовано»)
    for p in [p for p in folder_ids if p.startswith(f"{shelf.PUBLIC}/")]:
        real.setdefault(p.split("/", 1)[1], p)
        folder_ids.setdefault(p.split("/", 1)[1], folder_ids[p])
    published = {}
    try:
        for f in drive.list_files("_publish/done"):
            if f["Name"].endswith(".json") and f["Name"][:-5] in folder_ids.values():
                j = drive.read_json(f"_publish/done/{f['Name']}", {})
                res = j.get("results") or {}
                published[j.get("id") or f["Name"][:-5]] = {p: bool((res.get(p) or {}).get("ok")) for p in res}
    except Exception as e:                                  # noqa: BLE001 — без статусов архив всё равно нужен
        print(f"  _publish/done недоступна: {e}", flush=True)
    recs: dict[str, dict] = {}
    mans = [(f"{st}/manifests/{f['Name']}", f) for f in drive.list_files(f"{st}/manifests") if f["Name"].endswith(".json")]
    for f in drive.list_files_recursive(done):
        if f["Name"] == "manifest.json":
            mans.append((f"{done}/{f['Path']}", f))
    print(f"  списки Диска: {time.time() - t0:.0f} с; манифестов {len(mans)}", flush=True)
    # все манифесты — двумя копированиями rclone в work/ (по одному файлу — ~13 с на манифест, 17 мин на 77)
    loc = WORK / "archive_manifests"
    try:
        drive._run("copy", f"{drive.REMOTE}{st}/manifests", str(loc / "state"), "--fast-list", "--include", "*.json")
        drive._run("copy", f"{drive.REMOTE}{done}", str(loc / "done"), "--fast-list", "--include", "**/manifest.json")
    except Exception as e:                                  # noqa: BLE001 — тогда по одному, как раньше
        print(f"  манифесты одним копированием не скачались ({type(e).__name__}) — читаю по одному", flush=True)
        loc = None

    def _read(path: str) -> dict:
        if loc is not None:
            f_ = (loc / "state" / path[len(st) + len("/manifests/"):]) if path.startswith(f"{st}/manifests/") \
                else (loc / "done" / path[len(done) + 1:])
            if f_.exists():
                try:
                    return json.loads(f_.read_text(encoding="utf-8"))
                except ValueError:
                    return {}
        return drive.read_json(path, {})

    for path, _ in sorted(mans):
        man = _read(path)
        for r in from_manifest(man, path, texts, folder_ids, published):
            if r["folder"] and r["folder"] not in folder_ids:
                r["deleted"] = True                          # ролик удалён из Done владельцем — в архиве с весом теста
                r["origin"] = "test"
            recs[r["id"]] = r
    print(f"  манифесты прочитаны: {time.time() - t0:.0f} с; роликов {len(recs)}", flush=True)
    # pHash первого кадра: ролик → кадр 0
    import cv2
    from agents import similarity as sim
    tmp = WORK / "archive_frames"
    tmp.mkdir(parents=True, exist_ok=True)
    # pHash первого кадра нужен только для последних роликов (config.agents.similarity.phash_last): считаем для
    # роликов за 14 дней, не больше 20 скачиваний за запуск (новые первыми) — шаг архива укладывается в минуты
    since = (dt.date.today() - dt.timedelta(days=14)).isoformat()
    budget = 20 if frames else 0
    for r in sorted(recs.values(), key=lambda x: (x["date"], x["id"]), reverse=True):
        prev = old.get(r["id"]) or {}
        if prev.get("first_frame_phash"):
            r["first_frame_phash"] = prev["first_frame_phash"]
            continue
        if r.get("deleted") or not r["folder"] or r["date"] < since or budget <= 0:
            continue
        budget -= 1
        try:
            mp4 = drive.download(f"{done}/{real[r['folder']]}", r["file"], tmp / f"{r['id']}.mp4")
            cap = cv2.VideoCapture(str(mp4))
            ok, fr = cap.read()
            cap.release()
            if ok:
                r["first_frame_phash"] = sim.phash(fr)
                cv2.imwrite(str(tmp / f"{r['id']}.jpg"), cv2.resize(fr, (270, 480)))
            mp4.unlink(missing_ok=True)
        except Exception as e:                              # noqa: BLE001
            print(f"  {r['id']}: первый кадр недоступен: {e}", flush=True)
    print(f"  первые кадры: {time.time() - t0:.0f} с", flush=True)
    return sorted(recs.values(), key=lambda r: (r["date"], r["id"]))


def load_local(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


def dump_jsonl(recs: list[dict]) -> str:
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs)


# ------------------------------------------------------------ отчёт этапа 1
def report(recs: list[dict]) -> str:
    from agents import similarity as sim
    L = ["# Архив роликов Plaire — этап 1", ""]
    pub = [r for r in recs if any(r["published"].values())]
    L += [f"- Роликов в архиве: **{len(recs)}** (из них test {sum(r['origin'] == 'test' for r in recs)}, "
          f"daily {sum(r['origin'] == 'daily' for r in recs)}; опубликовано **{len(pub)}**).",
          f"- Разных структур: **{len({tuple(r['structure']) for r in recs})}**, шаблонов: "
          f"{len({r['template'] for r in recs})}, 3D-переход: {Counter(r['visual_pack'].get('transition_3d') for r in recs).most_common()}.",
          f"- Разных хуков: {len({r['hook'] for r in recs})} из {len(recs)}; разных первых строк подписи: "
          f"{len({sim.first_line(r['caption_tt']) for r in recs})}; наборов хэштегов: {len({tuple(r['hashtags']) for r in recs})}.",
          f"- Музыка: {len({r['music'] for r in recs})} трека на {len(recs)} роликов.", ""]
    words = Counter()
    for r in recs:
        words.update(w for w in sim.norm(r["hook"] + " " + r["caption_tt"], drop_brand=False).split()
                     if w not in sim.FUNC and len(w) > 2)
    L += ["## Топ-20 повторяющихся слов (хуки + подписи TikTok)", "",
          ", ".join(f"{w} ×{c}" for w, c in words.most_common(20)), ""]
    cons = Counter()
    for r in recs:
        for ln in r["caption_tt"].split("\n")[:3]:
            for part in re.split(r"(?<=[.!?])\s+", ln):
                if part.strip() and not part.startswith("#"):
                    cons[part.strip()] += 1
    L += ["## Топ-20 повторяющихся фраз/конструкций в подписях", ""]
    L += [f"- «{p}» — {c} раз" for p, c in cons.most_common(20) if c > 1]
    hc = Counter(sim.construction(r["hook"]) for r in recs)
    L += ["", "## Конструкции хуков (существительные → <X>)", ""]
    L += [f"- `{c}` — {n}" for c, n in hc.most_common(20)]
    L += ["", "## Структуры", ""]
    L += [f"- {' → '.join(s)} — {n}" for s, n in Counter(tuple(r['structure']) for r in recs).most_common()]
    L += ["", "## Все ролики", "", "| id | дата | origin | опубл. | шаблон | хук | первая строка TikTok |", "|---|---|---|---|---|---|---|"]
    for r in recs:
        p = "+".join(k for k, v in r["published"].items() if v) or "—"
        L.append(f"| {r['id']} | {r['date']} | {r['origin']} | {p} | {r['template']} | {r['hook']} | {sim.first_line(r['caption_tt'])} |")
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["update", "report", "calibrate"])
    ap.add_argument("--local", help="локальный index.jsonl вместо Диска (для отчёта/калибровки)")
    ap.add_argument("--no-frames", action="store_true", help="не скачивать ролики ради pHash первого кадра")
    args = ap.parse_args(argv)
    WORK.mkdir(exist_ok=True)
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    if args.cmd == "update":
        from analyze import drive
        old_raw = drive._run("cat", f"{drive.REMOTE}{ARCH}") if drive.list_dirs("_autoedit_state").count("archive") else ""
        old = {r["id"]: r for r in (json.loads(x) for x in old_raw.splitlines() if x.strip())}
        recs = collect(drive, cfg, old, frames=not args.no_frames)
        (WORK / "index.jsonl").write_text(dump_jsonl(recs), encoding="utf-8")
        drive._check_writable(ARCH)
        drive._run("rcat", f"{drive.REMOTE}{ARCH}", input_text=dump_jsonl(recs))
        print(f"архив: {len(recs)} роликов → {ARCH}", flush=True)
        (WORK / "archive_report.md").write_text(report(recs), encoding="utf-8")
        return 0
    recs = load_local(Path(args.local) if args.local else WORK / "index.jsonl")
    if args.cmd == "report":
        (WORK / "archive_report.md").write_text(report(recs), encoding="utf-8")
        print((WORK / "archive_report.md").read_text(encoding="utf-8"))
        return 0
    from agents import calibrate
    return calibrate.run(recs, cfg)


if __name__ == "__main__":
    sys.exit(main())
