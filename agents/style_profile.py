"""Профиль стиля референсов (бриф 20.12, часть A) — только числа, без Claude.

Источник — видео в `Reference/style/` на Диске; если такой подпапки нет — видео из корня `Reference`. Плюс ссылки из
`Reference/links.txt` с хвостом « style» (agents/ref_links). Каждый ролик меряется один раз
(analyze.style_metrics), числа кэшируются в `_autoedit_state/agents/style_metrics.json` по ключу «имя#размер»
(у ссылки — нормализованная ссылка). Профиль — медиана и межквартильный размах (25–75 %) каждой метрики по роликам,
которые сейчас лежат в источнике → `_autoedit_state/agents/style_profile.json`. Меньше 3 роликов — профиля нет
(«рано»).

Чужие ролики — только для анализа: в наш монтаж не попадает ни кадр, ни звук, ни текст из них; файл живёт во
временной папке на время замера и удаляется.

Обновляется вместе с разведчиком (раз в 14 дней) и вручную: «ИИ-агенты (вечер)» → mode: style. Утренний прогон
меряет готовый ролик и пишет в отчёт 2–4 строки по метрикам вне диапазона профиля (`compare`), дрейф за 14 дней —
`_autoedit_state/style_drift.json`. На монтаж профиль влияет только при `config.json style.enabled_bonus = true`
(решение владельца после 3 дней отчётов; planner/style_bias.py).

    python -m agents.style_profile local ref1.mp4 ref2.mp4 ref3.mp4 --ours наш.mp4   # без Диска: профиль и сравнение
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
import tempfile
import time
from pathlib import Path

from planner import shelf

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

CACHE = "agents/style_metrics.json"
PROFILE = "agents/style_profile.json"
CALIB = "agents/style_calibration.json"
DRIFT = "style_drift.json"
MIN_REFS = 3
DRIFT_DAYS = 14
VIDEO_EXT = (".mp4", ".mov", ".m4v", ".webm", ".mkv")
# метрики профиля: доли и «на 10 с» сравнимы между роликами разной длины
METRICS = ("duration_s", "avg_shot_s", "cuts_per_10s", "first_cut_s", "motion_first_2s", "motion_avg",
           "zooms_per_10s", "text_frames_ratio", "text_changes_per_10s", "loudness_lufs", "onsets_per_s",
           "brightness", "saturation")


def _n(x: float, nd: int = 1) -> str:
    """Число по-русски: десятичная запятая, минус «−»."""
    s = f"{x:.{nd}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".") if nd > 1 else s
    return s.replace("-", "−").replace(".", ",")


def _pct(x: float) -> str:
    return f"{round(x * 100)} %"


# (подпись, формат строки, минимальная заметная разница, ярус: 1 — монтаж правит сам, 2 — приём, 3 — правило владельца)
SPEC = {
    "avg_shot_s": (lambda o, r: f"Склейки: у тебя 1 на {_n(o)} с, в референсах 1 на {_n(r)} с", 0.25, 1),
    "first_cut_s": (lambda o, r: f"Первая склейка: у тебя на {_n(o)} с, в референсах на {_n(r)} с", 0.25, 1),
    "motion_first_2s": (lambda o, r: f"Движение в первые 2 с: у тебя {_n(o, 0)} % кадра в секунду, в референсах "
                                     f"{_n(r, 0)} %", 2.0, 1),
    "text_changes_per_10s": (lambda o, r: f"Смены надписей: у тебя {_n(o)} на 10 с, в референсах {_n(r)} на 10 с",
                             0.4, 2),
    "zooms_per_10s": (lambda o, r: f"Наезды и отъезды: у тебя {_n(o)} на 10 с, в референсах {_n(r)} на 10 с", 0.4, 2),
    "text_frames_ratio": (lambda o, r: f"Текст на экране: у тебя {_pct(o)} времени, в референсах {_pct(r)}", 0.08, 2),
    "motion_avg": (lambda o, r: f"Движение в среднем: у тебя {_n(o, 0)} % кадра в секунду, в референсах {_n(r, 0)} %",
                   2.0, 2),
    "onsets_per_s": (lambda o, r: f"Ритм звука: у тебя {_n(o)} удара в секунду, в референсах {_n(r)}", 0.3, 2),
    "loudness_lufs": (lambda o, r: f"Громкость: у тебя {_n(o)} LUFS, в референсах {_n(r)} LUFS (наша норма −14 LUFS "
                                   "не меняется: платформы сами выравнивают громкость)", 1.5, 3),
    "brightness": (lambda o, r: f"Яркость: у тебя {_pct(o)}, в референсах {_pct(r)} (свет не правим — без фильтров, "
                                "правило владельца)", 0.04, 3),
    "saturation": (lambda o, r: f"Насыщенность: у тебя {_pct(o)}, в референсах {_pct(r)} (цвет не правим — без "
                                "фильтров, правило владельца)", 0.04, 3),
}


def _quantiles(vals: list[float]) -> tuple[float, float, float]:
    import numpy as np

    a = np.asarray(sorted(vals), dtype=float)
    return float(np.percentile(a, 25)), float(np.median(a)), float(np.percentile(a, 75))


def build_profile(entries: list[dict], today: dt.date, source: str, min_refs: int = MIN_REFS) -> dict:
    """entries — замеры роликов-референсов (dict метрик). → профиль: медиана и 25–75 % по каждой метрике."""
    out = {"date": today.isoformat(), "n": len(entries), "source": source, "min_refs": min_refs, "metrics": {}}
    if len(entries) < min_refs:
        out["status"] = "рано"
        out["why"] = f"референсов для стиля {len(entries)} из {min_refs} нужных"
        return out
    out["status"] = "ok"
    for m in METRICS:
        vals = [float(e[m]) for e in entries if e.get(m) is not None]
        if len(vals) < min_refs:
            continue
        q25, med, q75 = _quantiles(vals)
        out["metrics"][m] = {"median": round(med, 3), "q25": round(q25, 3), "q75": round(q75, 3), "n": len(vals)}
    return out


def outside(m: str, value, prof_m: dict | None) -> float:
    """Насколько значение вне диапазона 25–75 % профиля (0 — внутри или разница незаметна)."""
    if value is None or not prof_m or m not in SPEC:
        return 0.0
    _f, tol, _tier = SPEC[m]
    v = float(value)
    lo, hi = float(prof_m["q25"]), float(prof_m["q75"])
    d = (lo - v) if v < lo else (v - hi) if v > hi else 0.0
    if d <= 0 or abs(v - float(prof_m["median"])) < tol:
        return 0.0
    return d / max(hi - lo, tol)


def compare(ours: dict, profile: dict | None, limit: int = 4) -> list[str]:
    """2–4 строки по-русски — только по метрикам вне диапазона профиля; сначала то, что монтаж правит сам."""
    if not profile or profile.get("status") != "ok":
        return []
    pm = profile.get("metrics") or {}
    out = []
    for m, (fmt, _tol, tier) in SPEC.items():
        dev = outside(m, ours.get(m), pm.get(m))
        if dev > 0:
            out.append((tier, -dev, fmt(float(ours[m]), float(pm[m]["median"]))))
    out.sort(key=lambda x: (x[0], x[1]))
    return [x[2] for x in out[:limit]]


def report_lines(ours: dict | None, profile: dict | None) -> list[str]:
    """Строки для отчёта дня (без ссылок и имён файлов: отчёт публичный)."""
    if not ours:
        return []
    if not profile or profile.get("status") != "ok":
        why = (profile or {}).get("why") or "профиля ещё нет"
        return [f"профиля стиля нет ({why}) — положи 3+ ролика в Reference/style и запусти «ИИ-агенты (вечер)» → "
                "mode: style"]
    lines = compare(ours, profile)
    return lines or [f"все числа в диапазоне референсов (профиль из {profile.get('n')} роликов) ✅"]


def update_drift(drift: dict | None, day: str, video: str, ours: dict, profile: dict | None,
                 keep_days: int = DRIFT_DAYS) -> dict:
    """Дрейф: числа каждого ролика за последние 14 дней и какие метрики вне диапазона профиля."""
    d = dict(drift or {})
    items = [x for x in d.get("items") or [] if not (x.get("date") == day and x.get("video") == video)]
    pm = ((profile or {}).get("metrics") or {}) if (profile or {}).get("status") == "ok" else {}
    items.append({"date": day, "video": video, "metrics": {m: ours.get(m) for m in METRICS},
                  "outside": [m for m in SPEC if outside(m, ours.get(m), pm.get(m)) > 0],
                  "profile_date": (profile or {}).get("date")})
    first = (dt.date.fromisoformat(day) - dt.timedelta(days=keep_days - 1)).isoformat()
    d["items"] = sorted((x for x in items if x.get("date", "") >= first), key=lambda x: (x["date"], x["video"]))
    d["updated"] = day
    return d


def drift_summary(drift: dict | None) -> list[str]:
    """«Склейки вне диапазона в 9 из 12 роликов за 14 дней» — по метрикам, которые выходят чаще половины раз."""
    items = (drift or {}).get("items") or []
    if not items:
        return []
    names = {"avg_shot_s": "склейки", "first_cut_s": "первая склейка", "motion_first_2s": "движение в первые 2 с",
             "text_changes_per_10s": "смены надписей", "zooms_per_10s": "наезды", "text_frames_ratio": "текст на экране",
             "motion_avg": "движение в среднем", "onsets_per_s": "ритм звука", "loudness_lufs": "громкость",
             "brightness": "яркость", "saturation": "насыщенность"}
    out = []
    for m in SPEC:
        k = sum(1 for x in items if m in (x.get("outside") or []))
        if k * 2 > len(items):
            out.append(f"{names[m]} вне диапазона в {k} из {len(items)} роликов за {DRIFT_DAYS} дней")
    return out


# ------------------------------------------------------------------ замеры: свои и чужие
def metrics_version(cfg: dict) -> str:
    """Замер с другими порогами склейки — другие числа: кэш с иной версией меряется заново."""
    from analyze import style_metrics as sm

    sc = {"threshold": sm.SCD_THRESHOLD, "floor": sm.SCD_FLOOR, "ratio": sm.SCD_RATIO, **(style_cfg(cfg).get("scd") or {})}
    # m2 (20.12): удары в секунду — спектральный поток вместо общей громкости
    return f"m2/{float(sc['threshold']):g}/{float(sc['floor']):g}/{float(sc['ratio']):g}/{sm.MAX_S:g}"


def style_cfg(cfg: dict) -> dict:
    return {k: v for k, v in (cfg.get("style") or {}).items() if not k.startswith("_")}


def measure(path: Path, cfg: dict) -> dict:
    from analyze import style_metrics as sm

    m = sm.measure(path, scd=style_cfg(cfg).get("scd"))
    return {k: m.get(k) for k in (*METRICS, "cuts", "zooms", "text_changes")}


def ref_files(drive, cfg: dict) -> tuple[str, list[dict]]:
    """(папка-источник, видеофайлы в ней): Reference/style, если есть; иначе корень Reference."""
    ref = cfg["drive"]["reference"]
    folder = f"{ref}/style" if "style" in drive.list_dirs(ref) else ref
    files = [f for f in drive.list_files(folder, missing_ok=True) if f["Name"].lower().endswith(VIDEO_EXT)]
    return folder, files


def refresh(cfg: dict, drive, today: dt.date, log: list[str] | None = None, links: list[dict] | None = None,
            link_state: dict | None = None, max_new: int | None = None) -> dict:
    """Домерить новые референсы (файлы и ссылки « style»), пересчитать профиль. → профиль (+ служебные поля)."""
    from agents import ref_links

    log = log if log is not None else []
    st = cfg["drive"]["state"]
    sc = style_cfg(cfg)
    max_new = int(max_new if max_new is not None else sc.get("max_new_per_run", 20))
    ver = metrics_version(cfg)
    cache = drive.read_json(f"{st}/{CACHE}", {}) or {}
    folder, files = ref_files(drive, cfg)
    if links is None:
        links, link_state, err = ref_links.load(drive, cfg)
        if err:
            log.append(err)
    link_state = link_state if link_state is not None else {}
    style_links = [x for x in links if x.get("style")]
    present: list[str] = []
    new = failed = 0
    t0 = time.time()
    with tempfile.TemporaryDirectory(prefix="plaire_style_") as td:
        tmp = Path(td)
        for f in files:
            key = f"{f['Name']}#{f.get('Size')}"
            present.append(key)
            if (cache.get(key) or {}).get("v") == ver or new >= max_new:
                continue
            dest = tmp / f"ref{Path(f['Name']).suffix.lower()}"
            try:
                drive.download(folder, f["Name"], dest, f.get("Size"), f.get("ID"))
                cache[key] = {"kind": "file", "folder": folder, "date": today.isoformat(), "v": ver,
                              "metrics": measure(dest, cfg)}
                new += 1
            except Exception as e:                       # noqa: BLE001 — один файл не роняет профиль
                failed += 1
                log.append(f"Стиль: файл из {folder} не замерился ({type(e).__name__})")
            finally:
                dest.unlink(missing_ok=True)
        for ln in style_links:
            key = ln["url"]
            present.append(key)
            if (cache.get(key) or {}).get("v") == ver or new >= max_new:
                continue
            if not ref_links.may_try(link_state.get(key), today):
                continue
            sub = tmp / f"link{len(present)}"
            try:
                v = ref_links.fetch(key, sub, cfg)
                cache[key] = {"kind": "link", "site": ref_links.site(key), "date": today.isoformat(), "v": ver,
                              "metrics": measure(v, cfg)}
                ref_links.mark(link_state, ln, today, True)
                new += 1
            except ref_links.FetchFailed as e:
                e_ = ref_links.mark(link_state, ln, today, False, str(e))
                log.append(ref_links.fail_line(ln, e_))
                failed += 1
            except Exception as e:                       # noqa: BLE001 — скачалось, но не замерилось
                failed += 1
                log.append(f"Стиль: ссылка из строки {ln.get('line')} не замерилась ({type(e).__name__})")
            finally:
                for p in sub.glob("*"):
                    p.unlink(missing_ok=True)
    entries = [cache[k]["metrics"] for k in present if (cache.get(k) or {}).get("v") == ver]
    prof = build_profile(entries, today, folder, int(sc.get("min_refs", MIN_REFS)))
    prof.update({"files": sum(1 for k in present if not k.startswith("http")), "links": len(style_links), "v": ver})
    drive.write_json(f"{st}/{CACHE}", cache)
    drive.write_json(f"{st}/{PROFILE}", prof)
    if style_links:
        ref_links.save(drive, cfg, link_state)
    log.append(f"Стиль: источник {folder} — роликов {prof['files']}, ссылок « style» {len(style_links)}; замерено новых "
               f"{new}, не вышло {failed}; профиль: {prof['status']} ({prof['n']} шт.) за {time.time() - t0:.0f} с")
    return prof


def profile_table(prof: dict) -> list[str]:
    if prof.get("status") != "ok":
        return [f"Профиля нет: {prof.get('why', 'рано')}."]
    L = ["| метрика | медиана | 25–75 % |", "|---|---|---|"]
    for m, x in (prof.get("metrics") or {}).items():
        L.append(f"| {m} | {_n(x['median'], 2)} | {_n(x['q25'], 2)}–{_n(x['q75'], 2)} |")
    return L


# ------------------------------------------------------------------ калибровка порога склеек на наших роликах
# окно, в котором найденная склейка засчитывается склейке плана: у наезда и свайпа видимая склейка позже начала
# плана на 6–7 кадров; у переходов с уходом (рывок, вспышка) кадр меняется за ~5 кадров до неё (калибровка 20.12:
# все 20 склеек плана найдены в ±0,2 с, 6 из них — за 0,16–0,17 с до начала плана)
CUT_BEFORE, CUT_AFTER = 0.2, 0.3


def match_cuts(truth: list[float], found: list[float], before: float = CUT_BEFORE,
               after: float = CUT_AFTER) -> tuple[int, int, int]:
    """(верно, лишние, пропущенные): склейка плана засчитана, если найдена в окне [t − before, t + after] с."""
    used = set()
    tp = 0
    for t in truth:
        best = None
        for j, f in enumerate(found):
            if j in used or not (t - before <= f <= t + after):
                continue
            if best is None or abs(f - t) < abs(found[best] - t):
                best = j
        if best is not None:
            used.add(best)
            tp += 1
    return tp, len(found) - len(used), len(truth) - tp


def _exists(drive, folder: str, name: str) -> bool:
    """Файл ещё лежит в Done? Одна быстрая проверка без повторов: ролик, убранный из Done, иначе стоил бы ~3 мин
    повторов rclone на каждом скачивании."""
    try:
        return any(f.get("Name") == name for f in drive.list_files(folder, missing_ok=True))
    except Exception:                                    # noqa: BLE001
        return False


def calibrate(cfg: dict, drive, days: int = 10, log: list[str] | None = None) -> dict:
    """Порог склейки: наши ролики последних дней, где склейки известны из плана (manifests → beats_timeline)."""
    from analyze import style_metrics as sm

    log = log if log is not None else []
    st, done = cfg["drive"]["state"], cfg["drive"]["done"]
    names = sorted(f["Name"] for f in drive.list_files(f"{st}/manifests", missing_ok=True)
                   if re.match(r"^\d{4}-\d{2}-\d{2}\.json$", f["Name"]))[-days:]
    samples = []
    with tempfile.TemporaryDirectory(prefix="plaire_calib_") as td:
        for nm in names:
            man = drive.read_json(f"{st}/manifests/{nm}", {}) or {}
            for it in man.get("items") or []:
                tl = it.get("beats_timeline") or []
                rel = (it.get("files") or {}).get("music") or (it.get("files") or {}).get("clean")
                if len(tl) < 2 or not rel:
                    continue
                folder, name = rel.rsplit("/", 1)
                at = next((p for p in shelf.places(folder) if _exists(drive, f"{done}/{p}", name)), None)
                if not at:
                    log.append(f"калибровка: {folder} — ролика уже нет в Done")
                    continue
                dest = Path(td) / "v.mp4"
                try:
                    drive.download(f"{done}/{at}", name, dest)
                    m = sm.measure(dest, keep_scores=True, scd=style_cfg(cfg).get("scd"))
                except Exception as e:                   # noqa: BLE001
                    log.append(f"калибровка: {folder} не замерился ({type(e).__name__})")
                    continue
                finally:
                    dest.unlink(missing_ok=True)
                samples.append({"video": folder, "truth": [round(float(c.get("cut_s", c["from_s"])), 3) for c in tl[1:]],
                                "times": m["_scores"]["times"], "scores": m["_scores"]["scores"],
                                "metrics": {k: m.get(k) for k in METRICS}})
    if not samples:
        return {"samples": 0, "why": "нет роликов с планом склеек"}
    grid = []
    for thr in (8, 10, 12, 14, 17, 20, 24, 30):
        for floor in (3, 4, 5, 6, 8):
            if floor > thr:
                continue
            for ratio in (2.5, 3, 4, 5, 6):
                tp = fp = fn = 0
                for s in samples:
                    found = sm.cuts_from_scores(s["times"], s["scores"], thr, floor=floor, ratio=ratio)
                    a, b, c = match_cuts(s["truth"], found)
                    tp, fp, fn = tp + a, fp + b, fn + c
                p = tp / max(tp + fp, 1)
                r = tp / max(tp + fn, 1)
                f1 = 2 * p * r / max(p + r, 1e-9)
                grid.append({"threshold": thr, "floor": floor, "ratio": ratio, "precision": round(p, 3),
                             "recall": round(r, 3), "f1": round(f1, 3), "tp": tp, "fp": fp, "fn": fn})
    cur = {"threshold": sm.SCD_THRESHOLD, "floor": sm.SCD_FLOOR, "ratio": sm.SCD_RATIO, **(style_cfg(cfg).get("scd") or {})}

    def change(g: dict) -> float:
        """Насколько настройка отличается от текущей (лог-масштаб): при равном F1 — наименьшая перемена."""
        import math

        return sum(abs(math.log(float(g[k]) / float(cur[k]))) for k in ("threshold", "floor", "ratio"))

    grid.sort(key=lambda g: (-g["f1"], -g["precision"], change(g)))
    cur_row = next((g for g in grid if g["threshold"] == cur["threshold"] and g["floor"] == cur["floor"]
                    and g["ratio"] == cur["ratio"]), None)
    # оценки на склейках плана и вне их: насколько они разделимы
    import numpy as np

    at_cut, off_cut = [], []
    for s_ in samples:
        for tt in s_["truth"]:
            at_cut.append(max([v for t, v in zip(s_["times"], s_["scores"]) if tt - CUT_BEFORE <= t <= tt + CUT_AFTER]
                              or [0.0]))
        off_cut += [v for t, v in zip(s_["times"], s_["scores"])
                    if not any(tt - CUT_BEFORE <= t <= tt + CUT_AFTER for tt in s_["truth"])]

    def pct(a, q):
        return round(float(np.percentile(a, q)), 2) if a else None

    best = grid[0]
    per_video = []
    for s in samples:
        found = sm.cuts_from_scores(s["times"], s["scores"], best["threshold"], floor=best["floor"], ratio=best["ratio"])
        a, b, c = match_cuts(s["truth"], found)
        per_video.append({"video": s["video"], "truth": len(s["truth"]), "found": len(found), "tp": a, "fp": b, "fn": c,
                          "truth_s": [round(x, 2) for x in s["truth"]], "found_s": [round(x, 2) for x in found]})
    return {"date": dt.datetime.now(dt.timezone.utc).date().isoformat(), "samples": len(samples),
            "cuts_truth": sum(len(s["truth"]) for s in samples), "best": best, "top": grid[:8], "current": cur,
            "current_score": cur_row, "per_video": per_video,
            "score_at_cut": {q: pct(at_cut, q) for q in (10, 25, 50)},
            "score_off_cut": {q: pct(off_cut, q) for q in (90, 99, 99.9)},
            "ours": [dict(s["metrics"], video=s["video"]) for s in samples]}


def calibrate_report(res: dict) -> str:
    if not res.get("samples"):
        return f"# Калибровка склеек\n\n{res.get('why', 'нет данных')}\n"
    b, c = res["best"], res.get("current_score") or {}
    L = ["# Калибровка порога склеек (наши ролики, склейки из плана)", "",
         f"Роликов {res['samples']}, склеек по плану {res['cuts_truth']}.", "",
         f"Лучшее: threshold {b['threshold']}, floor {b['floor']}, ratio {b['ratio']} — F1 {b['f1']} "
         f"(точность {b['precision']}, полнота {b['recall']}; верно {b['tp']}, лишних {b['fp']}, пропущено {b['fn']})",
         f"Сейчас: {res['current']} — F1 {c.get('f1', '—')}", "",
         f"Оценка scdet на склейке плана (макс. в окне): 10 % {res['score_at_cut'][10]}, 25 % {res['score_at_cut'][25]}, "
         f"медиана {res['score_at_cut'][50]}; вне склеек: 90 % {res['score_off_cut'][90]}, 99 % "
         f"{res['score_off_cut'][99]}, 99,9 % {res['score_off_cut'][99.9]}", "",
         "| threshold | floor | ratio | F1 | точность | полнота |", "|---|---|---|---|---|---|"]
    L += [f"| {g['threshold']} | {g['floor']} | {g['ratio']} | {g['f1']} | {g['precision']} | {g['recall']} |"
          for g in res["top"]]
    L += ["", "| ролик | склеек по плану | найдено | верно | лишних | пропущено |", "|---|---|---|---|---|---|"]
    L += [f"| {p['video']} | {p['truth']} | {p['found']} | {p['tp']} | {p['fp']} | {p['fn']} |" for p in res["per_video"]]
    L += ["", "Время склеек, с (план — начало плана в манифесте; у наезда/свайпа видимая склейка позже на 0,2 с):", ""]
    L += [f"- {p['video']}: план {', '.join(_n(x, 2) for x in p.get('truth_s', []))} → найдено "
          f"{', '.join(_n(x, 2) for x in p.get('found_s', [])) or '—'}" for p in res["per_video"]]
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------ вечерний режим style (agents/evening)
def run_style_mode(cfg: dict, drive, today: dt.date) -> str:
    """mode: style — домерить референсы, пересчитать профиль; пример сравнения на последнем ролике из Done."""
    log: list[str] = []
    prof = refresh(cfg, drive, today, log)
    L = ["# Стиль референсов в цифрах", ""] + [f"- {x}" for x in log] + [""] + profile_table(prof)
    st = cfg["drive"]["state"]
    if prof.get("status") == "ok":
        ex = latest_done_example(cfg, drive)
        if ex:
            L += ["", f"## Пример: ролик {ex['video']} против профиля", ""]
            L += [f"- {x}" for x in report_lines(ex["metrics"], prof)]
            L += ["", "Наши числа: " + ", ".join(f"{k} {_n(float(v), 2)}" for k, v in ex["metrics"].items()
                                                  if v is not None)]
    ds = drift_summary(drive.read_json(f"{st}/{DRIFT}", {}) or {})
    if ds:
        L += ["", "## Дрейф за 14 дней", ""] + [f"- {x}" for x in ds]
    return "\n".join(L) + "\n"


def latest_done_example(cfg: dict, drive) -> dict | None:
    """Последний ролик дня (не предпросмотр) — замер для примера сравнения в отчёте style."""
    st, done = cfg["drive"]["state"], cfg["drive"]["done"]
    names = sorted(f["Name"] for f in drive.list_files(f"{st}/manifests", missing_ok=True)
                   if re.match(r"^\d{4}-\d{2}-\d{2}\.json$", f["Name"]))
    for nm in reversed(names[-5:]):
        man = drive.read_json(f"{st}/manifests/{nm}", {}) or {}
        for it in reversed(man.get("items") or []):
            rel = (it.get("files") or {}).get("music") or (it.get("files") or {}).get("clean")
            if not rel:
                continue
            folder, name = rel.rsplit("/", 1)
            at = next((p for p in shelf.places(folder) if _exists(drive, f"{done}/{p}", name)), None)
            if not at:
                continue
            with tempfile.TemporaryDirectory(prefix="plaire_ex_") as td:
                dest = Path(td) / "v.mp4"
                try:
                    drive.download(f"{done}/{at}", name, dest)
                    return {"video": folder, "metrics": measure(dest, cfg)}
                except Exception:                        # noqa: BLE001
                    continue
    return None


# ------------------------------------------------------------------ без Диска (проверка руками)
def main(argv=None) -> int:
    import argparse

    from analyze import style_metrics as sm

    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    lo = sub.add_parser("local", help="профиль из локальных роликов и сравнение с нашим")
    lo.add_argument("refs", nargs="+")
    lo.add_argument("--ours")
    a = ap.parse_args(argv)
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    entries = [measure(Path(p), cfg) for p in a.refs]
    prof = build_profile(entries, dt.date.today(), "local", int(style_cfg(cfg).get("min_refs", MIN_REFS)))
    print("\n".join(profile_table(prof)))
    if a.ours:
        ours = measure(Path(a.ours), cfg)
        print("\n".join(f"- {x}" for x in report_lines(ours, prof)))
    _ = sm
    return 0


if __name__ == "__main__":
    sys.exit(main())
