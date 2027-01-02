"""Гибрид в каждом ролике (владелец 16.12, приёмы из Reference: «крупная типографика, чехол на цветных фонах,
выноски с линиями, тёмное кино-3D и переходы»; «гибрид в каждом ролике»). Владелец 17.12: «хук без 3D модели —
это может убрать интерес зрителя»: хук — реальный кадр (как его собрал script_video), 3D — середина и финал.

Поверх готового плана script_video.build:
* хук — реальный кадр с текстом хука (план не трогаем; луп повторяет реальный хук);
* финал — сцена: чехол влетает и садится (cut_drop), логотип владельца, текст последнего бита;
* середина — реальные кадры; на одном бите по смыслу надписи — сцена с выносками (cut_open / cut_edge,
  подписи — только факты из brand.json), тёмная 3D-вставка (dark_*) со вспышками на склейках или сцена Plaire
  (sc_*, render3d/blender_scenes.py, владелец 18.12: «10 3д сцен … каждую уникальным») — полный кадр в декорации,
  надпись бита поверх (цвет — из manifest по яркости зоны текста); сцены идут по очереди давно не бывших;
* 3D-битов — меньше половины ролика (финал и одна вставка в середине на 5–6 битов).

Тексты битов не меняются и не добавляются (правило праздничного брифа §8): сцена показывает тот же текст бита.
Выбор детерминирован (по смыслу надписи и id сценария), без случайности.
"""
from __future__ import annotations

import math
import zlib

from planner.script_video import lib3d_segment
from planner.story import TOPS
from qc import claims as claims_mod
from qc import numbers
from render3d.sets import FIELDS

# поле бренда (brand.json palette) под цвет чехла: (поле, центр поля, текст). Коньячный чехол — на светлом
# камне/песке, чёрный — на тёплом тане/коньяке: контраст чехла и поля, как банки Monster на белом. Те же цвета —
# у студийной декорации 3D-библиотеки (render3d/sets.py: подиум, стена, арка в цвет поля) — FIELDS оттуда
WHIP = 6                          # кадров свайпа сцены на склейке
SLIM = ("slim", "thin", "flat", "pocket", "тонк")
OPEN = ("magnet", "open", "inside", "holds", "closure", "откр", "магнит")
# деталь 3D-чехла ← ключевое слово факта brand.json (подпись выноски — сам факт, дословно)
FEATURE_FACT = (("magnet", "magnet"), ("window", "holds"), ("edge", "slim"), ("face", "leather"))
CALLOUT_READ_S = 1.2              # выноска на экране не короче: подпись встаёт 0.6 с + прочесть одно-два слова
DROP_LAND = 27                    # cut_drop: кадр клипа, на котором чехол садится
DROP_AT = 10                      # кадр клипа на первом кадре финала: чехол уже в кадре (свайп не открывает пустое поле)
# сцена Plaire по смыслу надписи — только при равной давности (очередь давно не бывших важнее)
SCENE_BY_TEXT = (("sc_slot_slide", SLIM), ("sc_table_open", OPEN), ("sc_mo_open", OPEN))
LIGHT_INK = "#F5F4F0"
# владелец 19.12: «3д съемки где открывается чехол уже в 12 видео подряд, нужно придумать более уникальное» — 3D с
# открытием чехла (выноски на открытом cut_open, сцена у стола) — не чаще раза в неделю (allow_open, make_videos)
OPEN_SCENES = ("sc_table_open", "sc_mo_open", "sc_mx_hall", "sc_st_spin", "sc_st_float", "sc_st_sun", "sc_st_lid")
REVEAL = ("open_inside", "slow_open", "close_click")   # биты раскрытия чехла (реальный кадр — суть бита)
OPEN_MID = ("feature_open",)
# владелец 19.12: «не нравятся кадры, где ты приближаешь 3д модель надпись Plaire» — наезд на тиснение
# (dark_macro_logo) не берём; тёмная вставка — полоса света по силуэту (dark_reveal) или ребро (dark_macro_edge)


SWEEP = 14                        # кадров 3D-пролёта чехла на склейке (склейка — посередине)
# владелец 19.12 (день): «3д пролёт странный, сделай чтобы чехол был полного размера при переходе» — чехол целиком,
# как в обычном плане (не наезд в 4–5 раз, где видна только кожа), пролетает через кадр от края до края
SWEEP_SCALE = 1.05                # масштаб клипа cut_float: чехол ≈ 60 % ширины кадра, целиком в кадре
CASE_HALF_H = (1289 - 627) / 2    # px: половина высоты чехла в кадре клипа cut_* (Stage.tsx CASE_TOP / CASE_HALF)
CASE_HALF_W = 0.34 * 1080         # px: половина ширины (с запасом на поворот)
SWEEP_WHIP = 6                    # кадров рывка фона (whip_blur) по обе стороны склейки — в сторону полёта чехла


# камера 3D-сцен: наезд за показ и проезд вбок, px (финал спокойнее: чехол садится, логотип)
CAM_PUSH = {"feature": 0.07, "end": 0.05}
CAM_PAN = {"feature": 24, "end": 14}


def _has(text: str, words) -> bool:
    t = (text or "").lower()
    return any(w in t for w in words)


def _fact(facts: list[str], feature: str) -> str | None:
    key = dict(FEATURE_FACT)[feature]
    f = next((f for f in facts if key in f.lower()), None)
    return f and numbers.spell(f)                          # на экране нет цифр: «Holds two»


def _clip(lib: dict, shot: str, color: str) -> tuple[str, dict] | None:
    cid = f"{shot}_{color}"
    e = lib.get(cid)
    return (cid, e) if e and e.get("file") else None


def scene_pick(lib: dict, color: str, dur_s: float, text: str, sid: str, recent: dict | None = None,
               taken=(), skip=()) -> tuple[str, dict] | None:
    """Сцена Plaire цвета чехла, не короче бита: сначала не взятые в этом запуске, потом давно не бывшие
    (recent: сцена → номер дня, когда была; нет — не было), при равенстве — по смыслу надписи, потом по id сценария.
    Без случайности."""
    recent = recent or {}
    shots = sorted({e.get("shot") for cid, e in lib.items()
                    if e.get("kind") == "scene" and e.get("file") and cid == f"{e.get('shot')}_{color}"
                    and not e.get("shut")                          # раскрыт → закрылся: середина истории (planner/story)
                    and e.get("shot") not in skip and e.get("frames", 0) / e.get("fps", 30) >= dur_s + 0.05})
    if not shots:
        return None
    rot = sum(map(ord, sid))
    meaning = {sh for sh, words in SCENE_BY_TEXT if _has(text, words)}
    best = min(shots, key=lambda sh: (sh in taken, recent.get(sh, -1), sh not in meaning,
                                      (shots.index(sh) - rot) % len(shots)))
    return f"{best}_{color}", lib[f"{best}_{color}"]


def _decor(st: dict, e: dict, k: int) -> None:
    """Студийная декорация под сценой (владелец 17.12: «фон у 3D сцен пустой»): плита того же варианта поля, что у
    сцены; текст — тёмный или светлый по яркости плиты в зоне текста. Нет плит (старый рендер) — поле, как раньше."""
    plates = e.get("plates") or []
    if not plates:
        return
    pl = next((x for x in plates if x.get("field") == st.get("field")), plates[min(k, len(plates) - 1)])
    st["bg"] = f"lib3d/{pl['file']}"
    st["bgScale"] = float(e.get("overscan") or 1.8)
    if pl.get("ink"):
        st["ink"] = pl["ink"]


def _callouts(e: dict, features: list[str], facts: list[str], text: str, start: int, pre: int, dur: int,
              fps: int, post: int = 0) -> list[dict]:
    """Выноска появляется, когда деталь впервые видна в кадре сцены (точки из рендера), и не раньше 0.25 с.
    Факт, который уже есть в надписи бита, второй раз не подписываем. Деталь должна быть видна с появления выноски
    не меньше CALLOUT_READ_S до ухода сцены — иначе подпись не успеть прочесть (её не ставим)."""
    pts = e.get("points") or {}
    out = []
    for feat in features:
        label = _fact(facts, feat)
        if not label or _has(text, [dict(FEATURE_FACT)[feat]]):
            continue
        first = None
        for k in range(dur):
            row = pts.get(str(start - pre + k + 1)) or {}
            p = row.get(feat)
            if p and p[2]:
                first = k
                break
        if first is None:
            continue
        x = (pts.get(str(start - pre + first + 1)) or {})[feat][0]
        at = max(first + 3, pre + round(0.25 * fps)) + 6 * len(out)
        # предпросмотр x20a 20.12: «Ultra-slim» показалась на 0.6 с и пропала — ребро ушло из вида
        hold = round(CALLOUT_READ_S * fps)
        if at + hold > dur - post or not all(
                ((pts.get(str(start - pre + k + 1)) or {}).get(feat) or [0, 0, False])[2]
                for k in range(at, at + hold)):
            continue
        out.append({"feature": feat, "label": label, "side": "left" if x < 0.5 else "right", "at": at})
    sides = [c["side"] for c in out]
    if len(out) == 2 and sides[0] == sides[1]:            # две подписи на одной стороне налезут друг на друга
        out[1]["side"] = "right" if sides[0] == "left" else "left"
    return out


def _end_early(s: dict, k: int) -> None:
    """Надпись тёмной вставки гаснет за k кадров до склейки: на кадрах вспышки выхода (тёмное + белое = серое)
    буквы не читаются (QC text_readable, тест x16a 16.12). Выход — тот же пресет, раньше; без выхода — blur_out."""
    d = int(s.get("durationInFrames") or 0)
    if d <= k + 15:
        return
    nd = d - k
    s["durationInFrames"] = nd
    m = s.get("motion")
    if not m:
        return
    x = m.get("exit")
    if x:
        span = max(3, int(x["end"]) - int(x["start"]))
        x["end"], x["start"] = nd, max(0, nd - span)
    else:
        x = m["exit"] = {"preset": "blur_out", "start": nd - 5, "end": nd}
    enter = m.get("enter") or {}
    if enter.get("land") is not None and enter["land"] > x["start"]:
        x["start"] = min(nd - 1, int(enter["land"]))
    a = m.get("accent")
    if a and a.get("land") is not None and a["land"] > x["start"]:
        m["accent"] = None                                # удар после начала выхода не нужен
    q = m.get("pulse")
    if q and q.get("end") is not None:
        q["end"] = min(int(q["end"]), int(x["start"]))


def _whoosh(plan, t: float, fps: int) -> None:
    """Тихий «вжух» на свайпе сцены; другие звуки рядом убираем — один звук на событие (владелец 16.12).
    Обязательный «вжух» склейки-наезда рядом тоже уходит (критик 20.12, предпросмотр 22.12: пролёт на склейке
    с наездом — два «вжуха» через 0.1 с), его громкость переходит к «вжуху» пролёта; удар и магнит остаются."""
    near = [x for x in plan.sfx if abs(x["t"] - t) <= 0.3]
    gain = max([-14] + [x.get("gain_db", -14) for x in near if x.get("force") and x["kind"] == "whoosh"])
    plan.sfx[:] = [x for x in plan.sfx if abs(x["t"] - t) > 0.3 or (x.get("force") and x["kind"] != "whoosh")]
    plan.sfx.append({"t": round(max(0.0, t), 2), "kind": "whoosh", "gain_db": gain, "force": True,
                     "prefer": ("whoosh", "swoosh")})           # именно «вжух» (владелец 17.12), не «box slide»


def _cuts(plan, clips: list, beats: list, three_d: set, C: str, sid: str = "") -> list[tuple[int, str]]:
    """Склейки двух реальных планов для 3D-перехода, по предпочтению: (номер плана B, его цвет)."""
    shots = [x for x in (getattr(plan, "shots", None) or []) if x.get("role") != "loop"]
    col = lambda i: (shots[i].get("color") if i < len(shots) else None) or C          # noqa: E731
    cands = []
    # одна история (planner/story): 3D-переход — только там, где ролик меняет место: с действия на упаковку в студии
    only = [k for k in beats[1:] if clips[k].get("pack")]
    if (getattr(plan, "script", None) or {}).get("sweep_inside"):     # или с рук — на открытый чехол в студии (владелец 02.01
        only = [k for k in beats[1:] if clips[k].get("role") == "open_inside" and not clips[k].get("same")] or only   # «почему так редко 3д переходы»)
    for j, k in enumerate(beats[1:] if only else beats[1:-1], 1):
        if only and k not in only:
            continue
        a = beats[j - 1]
        if a != k - 1 or a in three_d or k in three_d or clips[k].get("lib3d") or clips[a].get("lib3d"):
            continue
        half = SWEEP // 2 + 2
        if clips[k]["from"] - clips[a]["from"] < half or clips[k]["durationInFrames"] < half:
            continue
        cands.append((col(a) == col(k), k))
    # склейка со сменой цвета — в первую очередь; среди равных — по кругу от id сценария (владелец 19.12: «ролик
    # очень сильно похож на прошлый» — пролёт каждый день стоял на склейке 1→2)
    rot = zlib.crc32(sid.encode())                    # сумма кодов букв у id соседних дней — одной чётности
    best = [k for same, k in cands if same == min((c[0] for c in cands), default=False)]
    best = best[rot % len(best):] + best[:rot % len(best)] if best else []
    return [(k, col(k)) for k in best + [k for _, k in sorted(cands) if k not in best]]


def _sweep(plan, lib: dict, clips: list, beats: list, three_d: set, C: str, fps: int, sid: str = "") -> dict | None:
    """3D-пролёт на склейке k−1 → k: оба плана — реальные (не сцена, не тёмная вставка, не финал), чехол — цвета
    плана B (cut_float, нет — цвета ролика). Пролёт целиком внутри двух планов."""
    for k, own in _cuts(plan, clips, beats, three_d, C, sid):
        got = _clip(lib, "cut_float", own) or _clip(lib, "cut_float", C)
        if not got:
            continue
        cid, e = got
        L = int(e.get("frames", 90))
        start = max(0, min(L - SWEEP - 1, L // 3))
        row = (e.get("points") or {}).get(str(start + SWEEP // 2 + 1)) or {}
        face = row.get("face")
        cx, cy = (face[0], face[1]) if face else (0.5, 0.5)
        S = SWEEP_SCALE
        hh = CASE_HALF_H / 1920
        # тень под чехлом (она в альфе клипа) не берём: летящее тёмное пятно под чехлом выглядит странно
        crop = [round(max(0.0, cy - hh - 0.04), 3), round(min(1.0, cy + hh + 0.025), 3)]
        return {"at": clips[k]["from"], "dur": SWEEP, "src": f"lib3d/{e['file']}", "startFrom": start,
                "dir": 1 if k % 2 else -1, "scale": S, "cx": round(cx, 3), "cy": round(cy, 3),
                "x0": round(540 + CASE_HALF_W * S + 40), "y0": 0, "crop": crop, "clip": k,
                "color": cid.rsplit("_", 1)[1]}
    return None


def apply(plan, lib: dict, brand: dict, logo: str | None = None, avoid_mid: set | None = None,
          recent_scenes: dict | None = None, allow_open: bool = True, tr3d: dict | None = None) -> list[str]:
    """Переделывает план в гибрид. Возвращает замечания для отчёта; план без нужных клипов не трогает.
    avoid_mid — 3D-приёмы середины, уже взятые роликами этого запуска и последним днём (feature_open / dark /
    feature_float / scene): следующий ролик берёт другой, если может (владелец 17.12 вечер: «3 уникальных видео»).
    Сцена Plaire, если её нет в avoid_mid, — первая (владелец 18.12: новые сцены); recent_scenes — когда какая
    сцена была (used.json): берётся давно не бывшая."""
    p = plan.props
    fps = p["fps"]
    clips, screens = p["clips"], p["screens"]
    C = plan.color
    sid = (getattr(plan, "script", None) or {}).get("id", "")
    notes: list[str] = []
    end_c = _clip(lib, "cut_drop", C)
    if not end_c:
        return [f"гибрид: в 3D-библиотеке нет клипов без фона цвета {C} — ролик как раньше"]
    beats = [i for i, c in enumerate(clips) if c.get("role") != "loop"]
    n = len(beats)
    if n < 3:
        return ["гибрид: меньше 3 битов — ролик как раньше"]
    var = sum(map(ord, sid)) % 2
    field, field2, ink = FIELDS.get(C, FIELDS["cognac"])[var]
    facts = list((brand.get("product") or {}).get("facts") or [])

    def screen_of(ci: int) -> dict | None:
        return next((s for s in screens if s["from"] == clips[ci]["from"] and s.get("role") != "loop"), None)

    def text_of(ci: int) -> str:
        s = screen_of(ci)
        return str(s.get("text") or "") if s else ""

    def end_of(ci: int) -> int:
        return clips[ci]["from"] + clips[ci]["durationInFrames"]

    def base(kind: str, ci: int, pre: int, post: int) -> dict:
        s = screen_of(ci)
        if s is not None:
            s["stage"] = True                              # текст бита рисует сцена
        # камера сцены (владелец 17.12 вечер: «больше MOTION»): наезд и проезд вбок — декорация и чехол едут
        # вместе, текст и логотип стоят (Stage.tsx); сторона проезда чередуется
        st = {"kind": kind, "from": clips[ci]["from"] - pre, "field": field, "field2": field2, "ink": ink,
              "pre": pre, "post": post, "durationInFrames": clips[ci]["durationInFrames"] + pre + post,
              "camPush": CAM_PUSH.get(kind, 0.07), "camPan": CAM_PAN.get(kind, 22) * (1 if ci % 2 else -1)}
        if s is not None and s.get("text"):
            st["text"] = s["text"]
        return st

    stages, flashes, used = [], [], {beats[0], beats[-1]}
    # 3D-переход (Three.js, владелец 19.12: «нет 3D переходов, хотя они были бы уместны») идёт между двумя реальными
    # планами — вставку середины на них не ставим
    for l in p.get("threeD") or []:
        if l.get("clipB") is not None:
            used |= {int(l["clipB"]), int(l["clipB"]) - 1}
    # --- хук — реальный кадр (владелец 17.12): сцену хука не строим, текст и «текст за чехлом» — как в плане
    # --- финал: чехол влетает и садится, логотип, текст последнего бита перед чехлом. Последний бит — раскрытие
    # чехла (формат дня после праздников: open_inside / slow_open / close_click, потом луп) — его не закрываем:
    # предпросмотр 30.12 — сцена финала легла на открытый чехол, «Holds 2.» стояла на закрытом
    kl = beats[-1]
    sb_ = list((getattr(plan, "script", None) or {}).get("beats") or [])

    def role_of(ci: int) -> str:
        return str((sb_[ci] if ci < len(sb_) and isinstance(sb_[ci], dict) else {}).get("role") or "")

    role_kl = role_of(kl)
    # Блок 1 (разбор 21.12): надпись про коробку / размер / что внутри / магнит — 3D-финал (закрытый чехол на
    # пустом поле) её не показывает; бит остаётся реальным кадром
    end_txt = text_of(kl)
    pack = bool(clips[kl].get("pack"))                          # упаковка с логотипом уже в плане (planner/story)
    end_on = not pack and role_kl not in REVEAL and claims_mod.fits_3d(end_txt, "end")
    cuts3d = {i for i, c in enumerate(clips) if c.get("cutaway")}      # 3D-перебивка (planner/cutaway) — уже в плане
    three_d = ({kl} if end_on else set()) | cuts3d
    if pack:
        pass
    elif role_kl in REVEAL:
        notes.append(f"гибрид: последний бит — раскрытие чехла ({role_kl}), финал-сцену на него не ставим")
    elif not end_on:
        notes.append(f"гибрид: надпись последнего бита «{end_txt}» — про то, чего 3D-финал не показывает; реальный кадр")
    else:
        cid_e, e_e = end_c
        if (p.get("endFrame") or {}).get("card"):
            # у финал-сцены свой логотип и сайт — карточка конца (script_video) второй раз их не показывает
            from planner.script_video import drop_card
            drop_card(p)
            notes.append("гибрид: финал-сцена с логотипом — карточка конца не нужна")
        st = base("end", kl, WHIP, 0)
        Le = int(e_e.get("frames", 60))
        land = DROP_LAND - DROP_AT                            # кадр сцены, на котором чехол садится
        site = (brand.get("product") or {}).get("site")
        if site and site.lower().replace("https://", "").strip("/") in (st.get("text") or "").lower():
            site = None                                       # сайт уже в тексте бита — второй строкой не повторяем
        # текст и логотип — после посадки: чехол не пролетает сквозь буквы
        st.update(src=f"lib3d/{e_e['file']}", startFrom=WHIP + DROP_AT, clipFrames=Le, points=e_e.get("points"),
                  animateIn=True, textFront=True, textAt=land + 6, caseScale=0.82, caseY=300, logo=logo,
                  logoAt=land + 3, logoTop=300, textBottom=760, site=site,
                  impactAt=land)                              # посадка: короткий удар камеры (как у рекламных 3D-финалов)
        _decor(st, e_e, var)
        stages.append(st)
        # посадка чехла — один магнитный щелчок (SFX не перегружаем: владелец 16.12)
        land_t = round((st["from"] + land) / fps, 2)
        plan.sfx[:] = [x for x in plan.sfx if not (st["from"] / fps - 0.05 <= x["t"] <= end_of(kl) / fps)]
        plan.sfx.append({"t": land_t, "kind": "magnet", "gain_db": -7, "force": True})
        # свайп реальный план → финал: «вжух» чуть раньше середины свайпа (остальные склейки — sfx_plan.transitions)
        _whoosh(plan, st["from"] / fps - 0.06, fps)
    # --- середина: 3D-битов меньше половины ролика (финал + не больше ceil(n/2) − 2 в середине)
    room = 0 if cuts3d or pack else max(0, math.ceil(n / 2) - 2)
    mid = [i for i in beats[1:-1]]
    # 3D-вставка — сначала на бит, чей дубль уже виден в другом бите (кадров мало: предпросмотр x19a 19.12 — под
    # сцену уходил единственный план коньяка в студии, а дубль хука повторялся); потом от середины ролика к краям.
    # План финала не считается — его закрывает сцена финала
    fid = [getattr(plan.segments[i], "file_id", None) if i < len(plan.segments) else None for i in range(len(clips))]
    shown = [fid[i] for i in beats[:-1]]

    def repeat(i: int) -> bool:
        return bool(fid[i]) and shown.count(fid[i]) > 1

    # при равном расстоянии до середины — сторона по id сценария (каждый день сцена не на одном и том же бите)
    side = zlib.crc32(sid.encode()) >> 3 & 1
    order = sorted(mid, key=lambda i: (not repeat(i), abs(i - (beats[0] + beats[-1]) / 2), (i + side) % 2))
    feat_i = next((i for i in order if _has(text_of(i), OPEN)), None)
    slim_i = next((i for i in order if _has(text_of(i), SLIM) and i != feat_i), None)
    # не больше одной сцены с выносками и одной тёмной вставки; между 3D-битами — реальный кадр
    picks: list[tuple[int, str]] = []

    def free(i: int) -> bool:
        return i not in used and all(abs(i - x) > 1 for x, _ in picks)

    # бит раскрытия (открытый чехол, «Holds 2», «Room for two») — реальный кадр: тёмная вставка, сцена Plaire и парящий
    # чехол показывают закрытый чехол (предпросмотры 24.12 и 28.12: «Room for two» на закрытом чехле в тёмной
    # вставке). Можно только 3D с открытым чехлом и выносками (feature_open)
    # Блок 1 (разбор 21.12: «Arrives in a Plaire box» на 3D без коробки, «Looks like a mini wallet» на 3D без
    # масштаба): надпись бита должна быть показана и 3D-вставкой — иначе бит остаётся реальным кадром
    def closed_ok(i: int, kind: str) -> bool:
        return free(i) and role_of(i) not in REVEAL and claims_mod.fits_3d(text_of(i), kind)

    def opt_open():
        return (feat_i, "feature_open") if allow_open and feat_i is not None and free(feat_i) \
            and claims_mod.fits_3d(text_of(feat_i), "feature_open") and _clip(lib, "cut_open", C) else None

    def opt_dark():
        if slim_i is not None and closed_ok(slim_i, "dark_macro_edge") and _clip(lib, "dark_macro_edge", C):
            return slim_i, "dark_macro_edge"
        rest = [i for i in order if closed_ok(i, "dark_reveal")]
        return (rest[0], "dark_reveal") if rest and _clip(lib, "dark_reveal", C) else None

    def opt_float():
        rest = [i for i in order if closed_ok(i, "feature_float")]
        return (rest[0], "feature_float") if rest and _clip(lib, "cut_float", C) else None

    def opt_scene():
        for i in [i for i in order if closed_ok(i, "sc_")]:
            got = scene_pick(lib, C, clips[i]["durationInFrames"] / fps, text_of(i), sid, recent_scenes,
                             skip=() if allow_open else OPEN_SCENES)
            if got:
                return i, got[1]["shot"]
        return None

    # порядок: приём, которого ещё не было в этом запуске → по смыслу надписи (магнит/окошко — выноски на открытом,
    # «slim» — тёмное ребро) → по кругу от id сценария. Не больше одной сцены с выносками и одной тёмной вставки
    opts = [("feature_open", opt_open, feat_i is not None), ("dark", opt_dark, slim_i is not None),
            ("feature_float", opt_float, False)]
    rot = sum(map(ord, sid)) % 3
    avoid = avoid_mid or set()
    opts = [o for _, o in sorted(enumerate(opts), key=lambda io: (io[1][0] in avoid, not io[1][2], (io[0] - rot) % 3))]
    scene_opt = ("scene", opt_scene, True)
    opts = [scene_opt] + opts if "scene" not in avoid else opts + [scene_opt]
    for name, fn, _ in opts:
        if len(picks) >= room:
            break
        if name.startswith("feature") and any(w.startswith("feature") for _, w in picks):
            continue
        if name == "scene" and any(w.startswith("sc_") for _, w in picks):
            continue
        got = fn()
        if got:
            picks.append(got)
    plan.hybrid_mid = [w if w.startswith("feature") else "scene" if w.startswith("sc_") else "dark" for _, w in picks] \
        + ["scene"] * bool(cuts3d)
    for ci, what in picks:
        dur_f = clips[ci]["durationInFrames"]
        if what.startswith("feature"):
            shot_f, feats = ("cut_open", ["magnet", "window"]) if what == "feature_open" else ("cut_float", ["face", "edge"])
            cid_f, e_f = _clip(lib, shot_f, C)
            Lf = int(e_f.get("frames", 90))
            st = base("feature", ci, WHIP, WHIP)
            st["what"] = what                                  # вид вставки — для проверки «надпись ↔ кадр» (qc/claims)
            # клип начинается так, чтобы деталь показалась через ~0.35 с после склейки: бит короткий (1–2 с),
            # выноске нужно время на чтение
            vis = [int(k) for k, row in (e_f.get("points") or {}).items()
                   if any((row.get(f_) or [0, 0, False])[2] for f_ in feats)]
            want = (min(vis) - 1 - round(0.35 * fps)) if vis else 12
            start = max(WHIP, min(Lf - dur_f - WHIP, want))
            st.update(src=f"lib3d/{e_f['file']}", startFrom=start, clipFrames=Lf, points=e_f.get("points"),
                      animateIn=True, textFront=True, textBottom=560, caseY=140)
            st["callouts"] = _callouts(e_f, feats, facts, st.get("text", ""), start, WHIP,
                                       st["durationInFrames"], fps, post=WHIP)
            _decor(st, e_f, var)
            stages.append(st)
            three_d.add(ci)
            notes.append(f"гибрид: бит {ci + 1} — сцена с выносками ({', '.join(c['label'] for c in st['callouts']) or 'детали не видны — без выносок'})")
        else:
            got = _clip(lib, what, C)
            if not got or ci >= len(plan.segments):
                continue
            cid_d, e_d = got
            if e_d.get("frames", 0) / e_d.get("fps", 30) < plan.segments[ci].src_dur + 0.05:
                notes.append(f"гибрид: {cid_d} короче бита {ci + 1} — реальный кадр")
                continue
            scene = what.startswith("sc_")
            plan.segments[ci] = lib3d_segment(cid_d, e_d, plan.segments[ci].src_dur, C, 60.0 / plan.bpm if plan.bpm else 0.0)
            c = clips[ci]
            for key in ("offsetY", "pivot", "zoom", "fill", "fillColor", "fillGradient", "roomFor", "detailPull", "slide"):
                c.pop(key, None)
            # проезд/поворот камеры реального плана (motion.camera) к 3D-вставке не относится: без наезда он открыл
            # бы край кадра; у клипа Blender своя камера
            for key in ("pan", "roll", "drift"):
                (c.get("camera") or {}).pop(key, None)
            c["lib3d"] = cid_d
            c["pushIn"] = [1.0, 1.0]
            c["transitionIn"] = {"type": "cut", "frames": 0}
            if ci > 0:
                clips[ci - 1].pop("transitionOut", None)
            if ci + 1 < len(clips):
                clips[ci + 1]["transitionIn"] = {"type": "cut", "frames": 0}
                c.pop("transitionOut", None)
            s = screen_of(ci)
            three_d.add(ci)
            if scene:
                # сцена Plaire: светлая декорация, чистые склейки (вспышки — только у тёмного кино); надпись —
                # тёмная или светлая по зоне текста готового клипа (manifest «ink», render3d/blender_scenes.py)
                if s is not None:
                    s["color"] = "white" if e_d.get("ink") == LIGHT_INK else "ink"
                    s["scrim"] = False
                    # надпись — в чистой зоне сцены сверху (её цвет мерили там, TEXT_ZONE): место под чехлом
                    # реального плана (_place_text «под чехлом») на сцене легло бы на чехол и пол
                    # (высоту всех надписей ролика — 300 или 270 — уже выбрала история: сцена её не меняет)
                    s["top"] = 330 if s.get("layout") == "L3" else s["top"] if s.get("top") in TOPS else 300
                notes.append(f"гибрид: бит {ci + 1} — сцена Plaire «{cid_d}» ({e_d.get('desc', '')[:60]})")
                used.add(ci)
                continue
            flashes += [{"at": c["from"], "up": 2, "down": 6}, {"at": end_of(ci), "up": 2, "down": 5, "peak": 0.7}]
            if s is not None:
                s["color"], s["scrim"] = "white", False     # белый текст на тёмной сцене
                _end_early(s, 4)
            notes.append(f"гибрид: бит {ci + 1} — тёмная 3D-вставка «{cid_d}» со вспышками на склейках")
        used.add(ci)
    # --- 3D-переход (владелец 19.12: «нет 3D переходов, хотя они были бы уместны»): пролёт чехла Blender на склейке
    # двух реальных планов — лучше там, где меняется цвет чехла (пролёт «меняет» чехол), и раньше в ролике
    p["stages"] = sorted(stages, key=lambda s: s["from"])
    p["flashes"] = flashes
    # владелец 22.12: «разнообразие 3д роликов с 3д переходами» — виды tr_* по очереди (planner/tr3d), пролёт — один из них
    from planner import tr3d as kinds
    past, sweep, rest = (tr3d or {}).get("past") or [], None, False
    if tr3d and any(k.startswith("tr_") for k in lib):
        rest = bool(tr3d.get("off")) or (bool(three_d) and kinds.resting(past, tr3d.get("rest_after") or kinds.REST_AFTER))
        if not rest:
            sweep = kinds.place(plan, lib, _cuts(plan, clips, beats, three_d, C, sid), fps, sid, past, allow_open,
                                SWEEP_WHIP, tr3d.get("ok"), tr3d.get("skip"))
    if isinstance(sweep, dict):
        k = sweep["clip"]
        notes.append(f"гибрид: 3D-переход «{sweep['kind']}» ({kinds.ABOUT[sweep['kind']]}, {sweep['color']}) на склейке "
                     f"{k}→{k + 1}")
    elif rest:
        sweep = None
        why = tr3d.get("off")
        notes.append(f"гибрид: без 3D-перехода — {why if isinstance(why, str) else 'так решил режиссёр'}" if why else
                     "гибрид: сегодня без 3D-перехода — был в последних роликах подряд; 3D в ролике — сценой")
    else:
        sweep = _sweep(plan, lib, clips, beats, three_d, C, fps, sid)
        if sweep:
            p["sweeps"] = [sweep]
            k = sweep["clip"]
            # фон «следит» за чехлом: оба плана рвутся в сторону его полёта (whip_blur), склейка — когда чехол в центре
            clips[k]["transitionIn"] = {"type": "whip_blur", "frames": SWEEP_WHIP + 1, "dir": sweep["dir"]}
            clips[k - 1]["transitionOut"] = {"type": "whip_blur", "frames": SWEEP_WHIP, "dir": sweep["dir"]}
            _whoosh(plan, sweep["at"] / fps - 0.1, fps)
            notes.append(f"гибрид: 3D-пролёт чехла ({sweep['color']}, целиком) на склейке {k}→{k + 1}, фон — рывок за ним")
    share = (sum(clips[i]["durationInFrames"] for i in three_d)) / max(1, p["durationInFrames"])
    plan.hybrid = {"stages": [s["kind"] for s in p["stages"]], "sweep": (sweep or {}).get("clip"),
                   "tr3d": (sweep.get("kind") or kinds.FLY) if sweep else None,
                   "dark": [c.get("lib3d") for c in clips if str(c.get("lib3d") or "").startswith("dark_")],
                   "scenes": [c.get("lib3d") for c in clips if str(c.get("lib3d") or "").startswith("sc_")],
                   "field": field, "share3d": round(share, 2), "decor": sum(1 for s in p["stages"] if s.get("bg")),
                   "logo": "файл владельца" if logo else "векторный PLAIRE"}
    if end_on:
        fin = (f"финал — сцена на поле {field} (чехол {C})"
               f"{', студийная декорация (подиум, арка, свет из окна)' if plan.hybrid['decor'] else ''}, "
               f"логотип — {plan.hybrid['logo']}")
    elif pack:
        fin = "финал — " + ("3D-сцена" if clips[kl].get("lib3d") else "студия") + " с закрытым чехлом и логотипом"
    else:
        fin = "финал — реальный кадр раскрытия чехла"
    notes.insert(0, f"гибрид: хук — реальный кадр, {fin}; 3D {share:.0%} ролика")
    return notes
