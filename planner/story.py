"""Одна история на ролик: действие идёт по порядку, кадры — из одного дубля.

Владелец 22.12: «у тебя сейчас все в кучу. Надо придумать логическую цепочку видео для сценариста, чтобы видео имело
смысл» и «И видео должны тоже идти по логике». Так и было: чехол открывали на улице, внутри показывали в студии, посреди
действия влетала 3D-сцена, закрывали в перчатках (две недели вперёд на настоящей базе: 23 смены места на 14 роликов).

Цепочка ролика — одно действие по порядку времени:

  1. хук     — чехол открывают, внутри два (надпись: завязка);
  2. внутри  — тот же дубль дальше, чехол открыт (надпись: ответ);
  3. щелчок  — тот же дубль дальше, чехол закрывают; щелчок — в удар музыки (надпись: развязка, без логотипа поверх);
  4. упаковка — закрытый чехол крупно, логотип и сайт. Единственная смена места, и только здесь 3D: действие кончилось,
     дальше вещь и имя. Это сцена Blender или студия, куда ведёт 3D-переход (каждый третий ролик).

Правила: время дубля не идёт назад; чехол не перескакивает из состояния в состояние (закрыт → открывают → открыт →
закрывают → закрыт); цвет один. Нет в дубле закрытия — закрывают те же руки (qc/seen: who) или другой дубль того же
места; «внутри» может показать нейтральная студия — тот же чехол, тоже открытый. Склейка внутри дубля — кадр чуть
ближе, без размытия и «вжуха»: место не меняется.

Тексты сценария не переписываются. Включается config.json → story.enabled; цепочку не из чего собрать — монтаж как раньше.
"""
from __future__ import annotations

import math
import zlib

from agents import caster
from agents.beats import BEATS, LOOP_ALIASES, reading_s
from planner import first as first_mod
from planner import problem
from planner import lines, rows, scheme, tune
from qc import claims as claims_mod
from qc import inside, seen
from render import front, stretch

HOOK_S = (1.85, 3.3)         # хук: открытие и «внутри»; дольше третьей секунды первую склейку не ждём
INSIDE_S = (1.0, 2.7)        # «внутри»: с надписью — не меньше text_min_s и времени чтения
SHUT_S = (1.7, 3.2)          # закрытие, щелчок и закрытый чехол под развязкой
PACK_S, PACK_BEST_S = (1.3, 3.3), 2.6    # упаковка: логотип, кнопка «Link in bio» и сайт; сцене 2.5 с хвост продлит stretch
PACK_REAL_S = 3.6            # студийный план держится дольше сцены (медленные треки)
TOTAL_S, BEST_S = (7.2, 10.95), 9.2      # до 10,95: на 88–90 BPM четыре такта — 10,7–10,9 с, а трёх на кнопку мало
BEFORE_S = (0.3, 1.7)        # сколько видно, как чехол закрывают, до щелчка
AFTER_S = 0.8                # и закрытым — после
HALF = 1.5                   # склейка, когда чехол ещё несут в сумку: действие брошено на полпути (25.12, дубли с сумками)
LEAD_S = (0.3, inside.FIRST_BY)     # от первого кадра до «внутри видно»
NUDGE_S = 0.07               # на столько начало куска сдвигается при раскладке по кадрам
GO_S = (0.5, 0.95)                  # лучше всего — столько: створка пошла с первого кадра (у каждого дубля открытие своей длины)
LATE_S, LATE = 1.25, 6.0            # позже — хук уже не хук: лучше середина из студии, чем закрытый чехол полторы секунды
OPEN_SHARE = 0.5             # доля кадров «внутри видно» в бите 2
LAP_S = 0.1                  # нахлёст склейки внутри дубля: до трёх кадров движения дважды глаз не видит
SLACK_S = 0.04               # доля чуть короче нужного времени (на кадр) — ещё годится
JUMP_S = 0.12                # пропуск действия на склейке внутри дубля, который уже видно (больше трёх кадров)
MEMORY_DAYS = 12             # хук того же дубля — чем позже, тем лучше
SAME_CHAIN = 4.0             # та же цепочка дублей, что в прошлые MEMORY_DAYS дней, — вчера: полный штраф
WEIGHT = {"take": 3.5, "back": 3.0, "hands": 0.5, "studio": -1.0, "other": -10.0}
SCENE_DAYS = 5               # раскрытый чехол в 3D — раз в столько дней, не чаще (владелец 19.12: «уже в 12 видео подряд»)
LONE = 4.0                   # в день 3D-сцены — дубль, где чехол так и не закрывают: в другие дни ему кончиться нечем
CLOSER = (1.12, 1.09, 1.06)  # склейка внутри дубля: на сколько ближе кадр (меньше — если мешает чехол или надпись)
TOPS = (300, 270)            # верх надписей, px: один на все три; 270 — если на 300 хоть одной мешает чехол, иначе под ним
STEP = 0.05                  # меньшую разницу крупности соседних планов глаз принимает за дрожь, а не за склейку
THING_GAP = 20               # от надписи до вещи, которая лежит в кадре, px
PAD = 0.012                  # запас между надписью и чехлом сверх зазора, доля высоты: кадр в плане почти стоит
CARD_WAIT = (0.35, 0.6)      # логотип: через сколько после склейки — сцена Blender, студия за 3D-переходом
CARD_SOON = 0.42             # за переходом в коротком ролике (planner/first): место логотипа свободно через 0,2–0,53 с, сам он виден ещё через
#                              0,08; с 0,46 на 127 BPM четырёх долей упаковке не хватало на две сотых, и она росла до 2,4 с (проба 1.01)
CARD_S, CARD_GOOD_S = 1.5, 1.9          # и сколько он стоит: кнопка видна целиком через полсекунды, её читают секунду и больше
CARD_MAX, CARD_SHARE = 2.4, 0.3          # и не больше: дальше ролик просто стоит
NO_ROOM = 20.0               # надпись легла бы на чехол: такой кусок — только когда другого нет
HIDDEN = 3.0                 # «внутри» — кусок, где презервативы закрыты пальцами: за всё время куска столько (владелец 01.01, слова под кадр)
AGAIN = 4.0                  # в хуке и сразу за ним один и тот же жест или те же секунды (вперёд и задом наперёд)
OWN_SCENE = 12.0             # тексты написаны под эту сцену (agents/scenes): другая — только если в этой нет места
BEAT_N = 9                   # номер последнего плана для режиссёра: «заменить план 9» меняет только его
REAL_EVERY = 3               # студия за 3D-переходом — каждый третий ролик, иначе сцена Blender
HOME_EVERY = 2               # закрытый чехол снят там же, где шла история, — и через день: такие концовки все разные
PACK_REST = 3                # студийный дубль под логотипом отдыхает столько дней: у каждого цвета он один (26.12)
LIB: dict = {}               # 3D-библиотека для вечерних проверок (agents/evening): у утреннего монтажа своя, ctx.lib3d
ONE = ("The video is one action in time order, cut from one continuous take on purpose: the case is opened with two "
       "condoms inside, stays open, is closed with a click, then a packshot of the closed case carries the logo. Cuts "
       "inside the take jump slightly closer: the same place and hands in consecutive shots are intended — do not call "
       "them a repeated shot. The only change of place is the packshot at the end: a rendered 3D scene, a studio shot of "
       "the same case or the closed case lying in the same place. Do not fail one_location, one_colour or shots_feel_continuous for it. ")
ACT = ("The video is one action in time order, real → 3D → real on purpose: in the first shot hands open the case with two "
       "condoms inside; the middle is one continuous rendered 3D scene of the same case: {scene}; then a real studio shot of "
       "the closed case carries the logo. Do not call the scene another location, another product or a mistake, do not fail "
       "one_location, one_colour or shots_feel_continuous for it, and do not ask to swap it unless the case in it looks "
       "broken. ")
WORDS = ("The captions never move: every caption stands at the same height, its words appear in place one after another, fade out "
         "in place, and the final full stop lands exactly on the click. Once a caption has been read, hands or the case may "
         "pass in front of it on purpose; judge readability on the frames before that.")
NOTE = ONE + WORDS                                             # режиссёру: что задумано (scripts/make_videos: shot_notes)


def act_note(shot: str | None, script: dict | None = None) -> str:
    """Режиссёру, что задумано: ролик с 3D-серединой — что происходит именно в этой сцене, другая схема — с чего он
    начинается (planner/scheme)."""
    from render3d import day_scenes
    scene = day_scenes.SHOWN[shot] if shot else None
    return problem.note(script) + (scheme.note(script, scene) or (ACT.format(scene=scene) if scene else ONE)) + WORDS


def settings(cfg: dict, preview: bool = False) -> dict | None:
    c = (cfg or {}).get("story") or {}
    return {"real_every": int(c.get("real_every") or REAL_EVERY)} if c.get("enabled") or (preview and c.get("preview")) \
        else None


def _age(day: dict, today) -> int | None:
    """Сколько дней назад вышел ролик дня из памяти; None — даты нет."""
    import datetime as dt
    try:
        return (today - dt.date.fromisoformat(str(day.get("date", ""))[:10])).days
    except ValueError:
        return None


def lately(days: list[dict], today, n: int) -> list[dict]:
    """Ролики последних n дней — по датам, а не по местам в памяти: ролик, который выйдет через n дней после этого, лежит в
    ней рядом с вышедшим за n дней до (planner/release.ahead), и последние шесть записей — уже не шесть дней (26.12)."""
    return [d for d in days or [] if 0 < (_age(d, today) or 0) <= n]


def memory(days: list[dict], today, shots: list[dict] | None = None) -> dict:
    """used.json → {"hooks": [(сколько дней назад, id файлов первых планов)], "chains": [(дней назад, id файлов
    ролика по порядку)], "opens": [сколько дней назад в ролике был раскрытый чехол в 3D], "swept": [… был 3D-переход]};
    в режиме первой секунды ещё "tired": перчатки или студия в хуке на этой неделе уже есть (shots — все планы)."""
    from planner import hybrid
    from render3d import transitions as tr
    out = {"hooks": [], "chains": [], "opens": [], "swept": []}
    for d in lately(days, today, scheme.rest_days(MEMORY_DAYS)):
        age = _age(d, today)
        out["hooks"].append((age, {str(x).split("#")[0] for x in d.get("first_shots") or []}))
        if age > MEMORY_DAYS:                                # дальше помним только начала
            continue
        out["chains"].append((age, [str(x).split("#")[0] for x in d.get("segments") or []]))
        if any(set(d.get(k) or []) & set(opening) for k, opening in
               (("scenes3d", hybrid.OPEN_SCENES), ("mid3d", hybrid.OPEN_MID), ("tr3d", tr.OPENING))):
            out["opens"].append(age)
        if d.get("tr3d"):
            out["swept"].append(age)
    if first_mod.on() and shots:
        out["tired"] = first_mod.worn(days, shots, today)
    return out


def _text(b: dict) -> str:
    return b.get("on_screen") or ""


def _loop(b: dict) -> bool:
    return b.get("role") == "loop" or b.get("role") in LOOP_ALIASES


def shape(script: dict) -> dict | None:
    """Сценарий любого формата → три бита цепочки: хук, внутри, щелчок. Тексты слово в слово: про «внутри» — на открытый
    чехол, последний из остальных — на щелчок; лишняя надпись (четвёртый бит) не идёт. У шаблона дня свои ответ и развязка
    под каждый хук (story_lines). None — битов меньше двух."""
    body = [b for b in script.get("beats") or [] if not _loop(b)]
    if len(body) < 2 or script.get("_xmas") or script.get("locked_text"):
        return None
    hook, rest = body[0], body[1:]
    says = lambda b, c: c in claims_mod.claims(_text(b))              # noqa: E731
    shut = next((b for b in reversed(rest) if says(b, "shut") or says(b, "click") or b["role"] == "close_click"), None)
    if shut is None:
        shut = next((b for b in reversed(rest) if _text(b) and not says(b, "inside")), rest[-1])
    if says(shut, "inside") and len(rest) > 1:                        # «Holds two.» — не на закрытый чехол
        shut = next((b for b in reversed(rest) if b is not shut and not says(b, "inside")), shut)
    mids = [b for b in rest if b is not shut]
    mid = next((b for b in mids if says(b, "inside")), next((b for b in mids if _text(b)), mids[0] if mids else {}))
    keep = lambda b: {k: v for k, v in b.items() if k not in ("shot_need", "card_s", "transition_in", "match_to")}   # noqa: E731
    beats = [{**keep(hook), "n": 1, "shot_need": {"need": "open_proof", "alt": [], "any_world": True}},
             {**keep(mid), "n": 2, "role": "open_inside", "on_screen": mid.get("on_screen"),
              "shot_need": {"need": "open_inside"}},
             {**keep(shut), "n": 3, "role": "close_click", "shot_need": {"need": "close_click"}, "shows": ["shut"]}]
    if script.get("story_lines"):
        beats[1]["on_screen"], beats[2]["on_screen"] = script["story_lines"]
    if says(beats[2], "inside"):                                      # один бит кроме хука и он про «внутри»
        beats[1]["on_screen"], beats[2]["on_screen"] = beats[2]["on_screen"], None
    return {**script, "beats": beats, "proof": "hook", "story": True}


def wait(cut3d: bool) -> float:
    """Через сколько после склейки появляется логотип; cut3d — склейку закрывает 3D-переход."""
    return CARD_SOON if cut3d and first_mod.on() else CARD_WAIT[bool(cut3d)]


def layouts(script: dict, unit: float, bpm: float, text_min: float, real: bool = False, card: bool = False,
            plain: bool = False, tuned: dict | None = None, voice: dict | None = None, late: float = 0.0) -> list[tuple[float, tuple]]:
    """Длины (хук, внутри, щелчок, упаковка) в шагах сетки: ролик — целые такты, склейки на долях, лучше на 1-й и 3-й.
    card — в упаковке стоит логотип, ему нужно CARD_S; plain — перед студией нет 3D-перехода, он встаёт раньше.
    tuned — музыка ведёт монтаж (planner/tune): склейки ищут удары, длины — под характер куска.
    voice — строки ещё и произносят (planner/voice): хук и ответ успевают прозвучать на своих планах.
    late — столько секунд хука занимает кошелёк (planner/problem), чехол появляется после него.
    → [(оценка, (a, b, c, d))], лучшие — первыми."""
    ib = 60.0 / bpm
    step, half = max(1, round(ib / unit)), max(1, round(2 * ib / unit))          # доля и полтакта в шагах сетки
    bar = max(1, round(4 * ib / unit))
    b1, b2, b3 = script["beats"][:3]
    # с надписью: она успевает проявиться, её читают, и она гаснет (planner/lines)
    need = lambda b, lo, n: max(lo, reading_s(_text(b)), lines.need_s(n, _text(b)) - SLACK_S, text_min if _text(b) else 0.0)   # noqa: E731
    lo_a, lo_b = need(b1, HOOK_S[0], 1), need(b2, INSIDE_S[0], 2)
    lo_c = max(SHUT_S[0], reading_s(_text(b3)), text_min if _text(b3) else 0.0)
    say = (0.0, 0.0)
    if voice:
        from planner import voice as voice_mod
        least, say = voice_mod.room(voice)
        lo_a, lo_b = max(lo_a, least[0]), max(lo_b, least[1])
    lo_a = max(lo_a, late + problem.CASE_S) if late else lo_a
    top = min(TOTAL_S[1], float(script.get("max_s") or 99) + 0.1, float((tuned or {}).get("room") or 99) + 0.04)     # кусок трека короткий
    rng = lambda lo, hi: range(math.ceil(lo / unit / step - 1e-6) * step, int((hi + SLACK_S) / unit + 1e-6) + 1, step)      # noqa: E731
    out, by, rules = [], bar, (tuned or {}).get("rules") or first_mod.rules(None, {})
    best_s, late_s = BEST_S, 2.4
    short = first_mod.on()                                    # первая секунда: ролик и упаковка короче, текст — как читался
    if rules.get("total_s"):                                  # ролик нужной длины в целые такты не всегда встаёт — можно и полтакта
        by, best_s = step if short else half, sum(rules["total_s"]) / 2            # а короткому хватит и целых долей
    if rules.get("first_s"):
        late_s = rules["first_s"][1]
    late_s += late / 2
    pack_s, good_s = (sum(first_mod.get("pack_s")) / 2, CARD_S) if short else (PACK_BEST_S, CARD_GOOD_S)
    for n in range(by, int(top / unit + 1e-6) + 1, by):
        if n * unit < TOTAL_S[0] - 1e-6:
            continue
        for d in rng(max(PACK_S[0], wait(real and not plain) + CARD_S - SLACK_S if card else 0.0),
                     PACK_REAL_S if real else PACK_S[1]):
            for a in rng(lo_a, lo_a + 0.5 if late else max(HOOK_S[1], lo_a + 0.4)):     # кошелёк секунду уже занял
                for b in rng(lo_b, max(INSIDE_S[1], lo_b + 0.4)):
                    c = n - d - a - b
                    if c % step or not lo_c - 1e-6 <= c * unit <= max(SHUT_S[1], lo_c + 0.4) + SLACK_S:
                        continue
                    at = a + b + c
                    sc = 0.6 * (a % half == 0) + 0.6 * ((a + b) % half == 0) \
                        + (1.2 if at % bar == 0 else 0.7 if at % half == 0 else 0.0) \
                        - 0.35 * abs(n * unit - best_s) - 0.5 * abs(d * unit - pack_s) - 0.4 * max(0.0, a * unit - late_s) \
                        - (1.5 * max(0.0, wait(real and not plain) + good_s - d * unit) if card else 0.0) \
                        - 2.0 * (max(0.0, say[0] - a * unit) + max(0.0, say[1] - b * unit))        # тесно — голосу пришлось бы спешить
                    if tuned:
                        sc += tune.layout(tuned, unit, (a, b, c, d), half, bar) - 0.2 * (n % bar != 0)
                    if short:                                 # за длину ролика tune.layout тоже вычел: удары музыки этого не перевесят
                        sc -= first_mod.OFF_PACK * first_mod.off(d * unit, first_mod.get("pack_s")) \
                            + first_mod.OFF_TOTAL * first_mod.off(n * unit, rules["total_s"])
                    out.append((round(sc, 3), (a, b, c, d)))
    return sorted(out, key=lambda x: (-x[0], x[1]))


# ------------------------------------------------------------------ 3D-сцена вместо середины: раскрыт → закрылся
def use(lib: dict | None) -> None:
    """3D-библиотека для вечерних проверок: вечер обещает сценаристу те же кадры, что утром возьмёт монтаж."""
    LIB.clear()
    LIB.update(lib or {})


def closers(ctx, script: dict) -> list[dict]:
    """Сцены библиотеки (render3d/day_scenes), где раскрытый чехол этого цвета сам закрывается, — в виде планов. Руки
    открывают чехол в съёмке, дальше «внутри» и щелчок идут одним куском 3D, в конце — снова съёмка.
    script["act3d"] — как решил вечер (agents/scenes): имя сцены, под которую написаны строки, или False — под съёмку; не
    решено — сцена отдыхает, если раскрытый чехол в 3D был в последние SCENE_DAYS дней (у схемы taken 3D показывает только
    щелчок — не отдыхает: снятых закрытий рядом с карманом нет)."""
    say = script.get("act3d")
    opens = (getattr(ctx, "story", None) or {}).get("opens") or ()
    if say is False or (say is None and scheme.of(script) != scheme.TAKEN and any(age < SCENE_DAYS for age in opens)):
        return []
    C, bad = script.get("color"), {str(x) for x in getattr(ctx, "bad_shots", None) or ()}
    recent = getattr(ctx, "recent_scenes", None) or {}
    lib = [(cid, e) for cid, e in (getattr(ctx, "lib3d", None) or LIB).items()
           if e.get("shut") and e.get("file") and e.get("color") == C and f"lib3d:{cid}" not in bad
           and (not isinstance(say, str) or e.get("shot") == say)]
    return [{"file": {"id": "lib3d", "name": f"lib3d/{e['file']}", "probe": {"hdr": False}}, "lib3d": (cid, e),
             "shot": {"id": f"lib3d:{cid}", "start": 0.0, "end": e.get("frames", 75) / e.get("fps", 30), "metrics": {"text_luma": 0.7},
                      "vision": {"color": C, "world": "3d", "setting": "3d", "hands": "none", "case_bbox": [0.0, 0.0, 1.0, 1.0]}}}
            for cid, e in sorted(lib, key=lambda x: (recent.get(x[1].get("shot"), -1), x[0]))]


def _acts(s: dict, b2: dict, b3: dict, db: float, dc: float, ib: float) -> tuple[float, float, float, float] | None:
    """Кусок сцены на «внутри» (db) и щелчок (dc) подряд, щелчок — в удар музыки (сцена короче на кадр — на кадр позже).
    → (оценка, начало, где второй бит, щелчок)."""
    _, e = s["lib3d"]
    end, t, kind, out = s["shot"]["end"], float(e["shut"]), str(e.get("shot")), []
    if not all(claims_mod.three_ok(c, kind) for b in (b2, b3) for c in claims_mod.claims(_text(b))):
        return None
    for k in range(1, int(2 * BEFORE_S[1] / ib) + 1):
        lead = k * ib / 2
        x = max(t - lead, db)
        if lead >= BEFORE_S[0] and dc - lead >= AFTER_S - 1e-6 and x - (t - lead) <= SLACK_S and x + dc <= end + 1e-6:
            out.append((-0.7 * abs(lead - 0.75) - 0.6 * max(0.0, 1.3 - (dc - lead)) - 0.5 * (k % 2), round(x - db, 3), round(x, 3), t))
    return max(out, default=None)


# ------------------------------------------------------------------ дубль: где открывают, где закрывают
def shuts(s: dict) -> list[float]:
    """Моменты исходника, когда в плане чехол закрыли: снятые глазами (qc/seen) или по карте кадров."""
    sh, got = s["shot"], seen.shuts(s["file"]["name"])
    if got is None:
        got = [t for t, how in claims_mod.moves(sh, sh["start"], sh["end"]) or [] if how == "close"]
    lo, hi = _span(s)
    return [t for t in got if lo + BEFORE_S[0] <= t <= hi - AFTER_S]


def closes(h: dict, shots: list[dict]) -> bool:
    """Закрывают ли чехол в съёмке те же руки, что открыли его в плане h (этот дубль или другой)."""
    return any(shuts(s) and link(h, s) in ("take", "back", "hands") for s in scheme.plain(shots))


def _span(s: dict) -> tuple[float, float]:
    """Откуда и докуда можно резать план: у нарезанных глазами (qc/seen: cuts) края точные, у остальных — с запасом."""
    e = 0.0 if (seen.takes().get(s["file"]["name"]) or {}).get("cuts") else caster.EDGE
    return s["shot"]["start"] + e, s["shot"]["end"] - e


def _in(s: dict, x: float, d: float) -> bool:
    lo, hi = _span(s)
    return lo - 1e-6 <= x and x + d <= hi + 1e-6


def _true(b: dict, s: dict, x: float, d: float) -> bool:
    """Кадр показывает то, что говорит надпись бита (qc/claims — та же проверка, что по готовому ролику)."""
    return all(claims_mod.shot_ok(c, s["shot"], x, x + d) for c in claims_mod.claims(_text(b)))


def _twins(a: dict, b: dict) -> bool:
    """Планы одного исходника, в том числе один из них — задом наперёд (qc/seen: back): место и руки те же."""
    return seen.base(a["file"]["id"]) == seen.base(b["file"]["id"])


def link(a: dict, b: dict) -> str:
    """Чем план b продолжает план a: тот же дубль, он же задом наперёд, те же руки (или место), студия, 3D-сцена, другое
    место."""
    if b.get("lib3d"):
        return "scene"
    if a["file"]["id"] == b["file"]["id"]:
        return "take"
    if _twins(a, b):
        return "back"
    who = [seen.who(x["file"]["name"]) for x in (a, b)]
    va, vb = caster.v(a), caster.v(b)
    if who[0] and who[1]:
        if who[0] == who[1]:
            return "hands"
    elif (va.get("world"), va.get("hands")) == (vb.get("world"), vb.get("hands")):
        return "hands"
    return "studio" if vb.get("world") == "studio_paper" and vb.get("hands") in (None, "none") else "other"


def _states(s: dict, x: float, d: float) -> str:
    return inside.states(s["shot"].get("inside"), x, x + d) or ""


def _hook_at(b1: dict, s: dict, pr: dict, x: float, a: float, relaxed: bool) -> bool:
    """Хук длиной a может начаться в x: «внутри» видно вовремя и достаточно долго, чехол в кадре сразу, движение есть."""
    on, eps = pr["on"], 0.0
    if first_mod.on():                                        # первая секунда: по точным отметкам дубля, а не по карте в 0,25 с
        two = seen.reveal(s["file"]["name"], on)
        if not two or first_mod.moving(s["file"]["name"], x, *two):
            return False
        on, eps = two[1], 1e-6
    lead = on - x
    if not LEAD_S[0] - eps <= lead <= LEAD_S[1] or not _in(s, x, a) or not _true(b1, s, x, a):
        return False
    if min(x + a, pr["off"], x + inside.WINDOW) - on < min(inside.MIN_RUN, a - lead) - 1e-6 or "n" in _states(s, x, a)[:2]:
        return False
    # начало потом ложится на целый кадр (до NUDGE_S позже), а карта движения — 4 кадра в секунду: на самой границе ворота
    # видели уже соседний отсчёт и запретили ролик, который подбор считал годным (31.12: 4,2 % при подборе, 3,7 % в готовом)
    flows = [inside.hook_flow(s["shot"], x + n, a) for n in (0.0, NUDGE_S)]
    return relaxed or all(f is not None and f >= inside.FLOW_MIN for f in flows)


def _opens(s: dict, pr: dict) -> tuple[float, float]:
    """(Секунда дубля, когда створка пошла; секунда, с которой видно, что внутри)."""
    return seen.reveal(s["file"]["name"], pr["on"]) or (pr["on"] - 0.6, pr["on"])


def _hooks(b1: dict, s: dict, a: float, ib: float, relaxed: bool) -> list[tuple[float, float]]:
    """Начала хука длиной a в плане s: сначала закрыт или открывают, «внутри» — не позже 2 с; лучше — в удар музыки.
    → [(оценка, начало)]. Владелец 24.12: «давай добавим сильный хук» — ролик начинается с движения: створка идёт с
    первого кадра, а не через секунду."""
    pr = inside.proof(s["shot"].get("inside"))
    if not pr or not pr["open"] or s["shot"].get("no_hook"):
        return []
    go, on = _opens(s, pr)
    if first_mod.on():                                        # начало с движения: и в середине открытия, и мимо полудоли
        got = [(sc, round(on - lead, 3)) for lead, sc in first_mod.leads(ib / 2, go, on)
               if _hook_at(b1, s, pr, round(on - lead, 3), a, relaxed)]
        return sorted(got, reverse=True)[:6]
    out, best = [], min(GO_S[1], max(GO_S[0], on - go))
    for k in range(1, int(LEAD_S[1] / (ib / 2)) + 1):
        lead = k * ib / 2
        x = on - lead
        if not _hook_at(b1, s, pr, x, a, relaxed):
            continue
        # створка пошла на первом кадре, «внутри» — в долю, а не между
        out.append((-1.2 * max(0.0, lead - best) - LATE * max(0.0, lead - LATE_S) - 0.9 * max(0.0, best - lead) + 0.15 * (k % 2 == 0), round(x, 3)))
    return sorted(out, reverse=True)[:6]                              # надпись закроет створка — нужно начало пораньше


def _closings(b3: dict, s: dict, c: float, ib: float, same: bool) -> list[tuple[float, float, float]]:
    """Куски длиной c, где чехол закрывают и щелчок стоит в удар музыки (хуже — в полудолю). → [(оценка, начало,
    момент щелчка)]. same — тот же дубль, что в хуке; в другом чехол не должен быть пустым: два внутри уже показали."""
    out = []
    for t in shuts(s):
        for k in range(1, int(2 * BEFORE_S[1] / ib) + 1):
            lead = k * ib / 2
            x = t - lead
            if lead < BEFORE_S[0] or x + c - t < AFTER_S - 1e-6 or not _in(s, x, c) or not _true(b3, s, x, c):
                continue
            st = _states(s, x, c)
            before, after = _states(s, x, max(0.0, t - x - 0.05)), _states(s, t + 0.13, x + c - t - 0.13)
            if not st or not set(before) & set("ioe") or set(after) & set("ie") or st.count("n") > 0.25 * len(st) \
                    or (not same and "e" in before and "i" not in before):
                continue
            # закрыли и сразу кладут в сумку — склейка после того, как чехол в ней, а не на полпути
            half = x + c < (seen.away(s["file"]["name"], t) or 0.0) - 0.05
            late = bool(lines.SHUT_WORD.match(_text(b3))) and not lines.on_click(_text(b3), x + c - t)      # «Closed, …» — после щелчка
            lid = seen.falls(s["file"]["name"], t)                    # видно, как створка ложится, а не только как её прижимают
            miss = min(1.0, max(0.0, (x - lid[0]) / (lid[1] - lid[0]))) if lid else 0.0
            out.append((-0.7 * abs(lead - 0.75) - 0.6 * max(0.0, 1.3 - (x + c - t)) - 0.5 * (k % 2) - HALF * (half + late) - miss, round(x, 3), t))
    return sorted(out, reverse=True)[:4]


def _open_at(s: dict, x: float, d: float, same: bool) -> float | None:
    """Доля кадров «внутри видно», пока чехол открыт. None — в куске он закрыт, уходит из кадра или (другой дубль) его
    снова открывают: открытие зритель уже видел в хуке."""
    st = _states(s, x, d)
    if not st or set(st) & set("cn") or st.count("i") < OPEN_SHARE * len(st) or (not same and "o" in st):
        return None
    return st.count("i") / len(st)


def _hidden(s: dict, x: float, d: float) -> float:
    """Доля куска, где чехол открыт, а презервативов не видно: их закрыли пальцы (qc/seen: hidden)."""
    n = max(1, round(d * 10))
    return sum(seen.sees(s["file"]["name"], x + (k + 0.5) * d / n) is False for k in range(n)) / n


# ------------------------------------------------------------------ подбор цепочки
def _began(fid: str | None, ids) -> bool:
    """С этого дубля уже начинали; включены схемы (planner/scheme) — и с него же задом наперёд: съёмка та же."""
    return fid in ids or bool(fid) and scheme.on() and seen.base(fid) in {seen.base(x) for x in ids}


def _worth(s: dict, ctx, first: bool, sid: str) -> float:
    """Чего стоит дубль сам по себе: красота, уроки проверок, давно ли был. Случайности нет — при равенстве id сценария."""
    from agents.lessons import shot_bonus
    vis, name = caster.v(s), s["file"]["name"]
    w9 = caster.width916(s)
    sc = float(vis.get("hero_score") or 0) / 3 + (zlib.crc32((sid + name).encode()) % 100) / 400
    sc += shot_bonus(getattr(ctx, "lessons", None) or {}, vis, first, w9)
    if s["shot"]["id"] in ctx.recent_shots:
        sc -= 4
    elif name in (getattr(ctx, "recent_files", None) or ()):
        sc -= 3
    sc -= 3 * min(2, (getattr(ctx, "run_files", None) or {}).get(name, 0))
    if first:
        sc -= 6 * caster.worn_first(ctx, s)
        for age, ids in (getattr(ctx, "story", None) or {}).get("hooks") or []:
            far = scheme.rest_days(MEMORY_DAYS)
            if _began(s["file"]["id"], ids) and 0 < age <= far:
                sc -= 8 * (1 - age / (far + 1))
    return sc


def _tight(b: dict, s: dict, x: float, d: float, wait: float = 0.0) -> bool:
    """Надписи бита нет места ни в одном кадрировании: чехол закрыл бы её раньше, чем её прочтут."""
    return bool(_text(b)) and not any(places(b, s, x, d, wait, top) for top in (*TOPS, *_under(b, s, x, d, wait)))


def cast(script: dict, shots: list[dict], ctx, unit: float, bpm: float, real: bool = False, only=None, acts=None, pack_s: float = 99.0) -> dict:
    """Подобрать цепочку: длины битов, дубль, куски. → как agents/caster.cast: {"ok", "why", "color", "world", "chosen",
    "loop", "score", "pack": шагов упаковки, "never": цепочки нет ни на каком треке}. only — хук только из этих дублей
    (проба сцены вечером, agents/scenes); сцену, под которую писал сценарист (script["take"]), берём, если она собирается.
    acts — планы closers: «внутри» и щелчок показывает 3D-сцена, а не дубль. pack_s — упаковка не длиннее."""
    bad = getattr(ctx, "bad_shots", None) or set()
    C, sid, take = script.get("color"), str(script.get("id") or ""), script.get("take") or ()
    fine = lambda s: s["shot"]["id"] not in bad and caster.v(s).get("color") == C and s["shot"].get("inside")     # noqa: E731
    own = [s for s in scheme.plain(shots) if fine(s) and caster.v(s).get("focus_ok") is not False and caster.case_big(s)]
    kind = scheme.of(script)                                  # с чего ролик начинается (planner/scheme)
    relaxed = bool((getattr(ctx, "gates", None) or {}).get("relaxed"))
    ib = 60.0 / bpm
    b1, b2, b3 = script["beats"][:3]
    hooks = [s for s in own if (pr := inside.proof(s["shot"]["inside"])) and pr["open"] and not s["shot"].get("no_hook")
             and (not only or s["file"]["name"] in only)] if kind == scheme.OPEN else \
        [s for s in scheme.heads(shots, kind) if fine(s) and (not only or s["file"]["name"] in only)]
    if script.get("stay"):                                    # проба в названной сцене (planner/trial): не встала — ошибка, а не другое место
        hooks = [s for s in hooks if s["file"]["name"] in take]
    ends = [s for s in own if shuts(s)]
    no = {"ok": False, "chosen": [], "color": C}
    if not hooks or not (acts or ends):
        return {**no, "never": not (script.get("opener") or script.get("stay")), "why": f"{C}: нет дубля, где видно, как чехол "
                                            + ("открывают и что внутри" if not hooks else "закрывают")}
    text_min = float((getattr(ctx, "block2", None) or {}).get("text_min_s") or 0.0)
    tuned, say = ((getattr(ctx, "story", None) or {}).get(k) for k in ("tune", "voice"))
    try:
        op = problem.lead(script, shots, ib, bad)               # первая секунда — кошелёк (planner/problem), чехол после склейки
    except ValueError as e:
        return {**no, "why": str(e)}
    late = op["s"] if op else 0.0
    hooks = [s for s in hooks if not first_mod.plain(s)] if op else hooks          # над кошельком надпись белая — дальше съёмка из жизни
    if not hooks:
        return {**no, "why": f"{C}: после кошелька нужна съёмка из жизни, а не перчатки и студия"}
    lay = layouts(script, unit, bpm, text_min, real, bool(getattr(ctx, "end_card", None)), bool(acts), tuned, say, late)
    lay = [x for x in lay if x[1][3] * unit <= pack_s + 1e-6]
    if not lay:
        return {**no, "why": f"длина: на {bpm:.0f} BPM тексты и такты не складываются"}
    world, memo = script.get("world"), {}

    def once(key, f):
        if key not in memo:
            memo[key] = f()
        return memo[key]

    def crowd(b, s, d, x, wait=0.0):
        return once(("crowd", b["n"], s["shot"]["id"], round(d, 3), round(x, 2)), lambda: _tight(b, s, x, d, wait))

    def busy(s, x, d):
        return 0.7 * caster.overlap(ctx, s, x, x + d)
    tired = bool((getattr(ctx, "story", None) or {}).get("tired"))      # перчатки в хуке на этой неделе уже были (planner/first)
    first = {s["shot"]["id"]: _worth(s, ctx, True, sid) - 1.5 * bool(world and caster.v(s).get("world") != world)
             + OWN_SCENE * (s["file"]["name"] in take)
             + (first_mod.worth(s, tired and s["file"]["name"] not in take) if first_mod.on() else 0.0)
             + LONE * bool(acts and not closes(s, ends)) for s in hooks}
    plain = {s["shot"]["id"]: 0.5 * _worth(s, ctx, False, sid) for s in own}
    chains = (getattr(ctx, "story", None) or {}).get("chains") or []
    # больше этого к оценке длин не прибавится. До 25.12 здесь стояло 14, а своя сцена одна даёт 12: подбор кончался на
    # первой же подошедшей длине, и открытие опаздывало, хотя с хуком на долю короче всё сходилось
    near = max(WEIGHT["take"], WEIGHT["back"] + max((0.0, *plain.values())))
    most = max(first.values()) + 0.15 + scheme.SAME * (kind == scheme.SHOWN) + (0.0 if acts else 2 * near + 0.6) + (tune.click_most(tuned) if tuned else 0.0)
    beat = lambda t: tune.click(tuned, t, ib) if tuned else 0.0                     # щелчок в секунду t ролика — в удар  # noqa: E731

    def begins(h, va):
        """Начала хука: чехол в нём виден va секунд, а до него ещё мог стоять кошелёк — «внутри» не позже problem.INSIDE_S."""
        if kind != scheme.OPEN:
            return scheme.starts(kind, b1, h, va, relaxed)
        got = _hooks(b1, h, va, ib, relaxed)
        on = _opens(h, inside.proof(h["shot"]["inside"]))[1] if op else 0.0
        return [(sc, x) for sc, x in got if late + on - x <= problem.INSIDE_S + 1e-6] if op else got
    best = None
    for lsc, (a, b, c, d) in lay:
        da, db, dc = a * unit, b * unit, c * unit
        va = da - late                                       # сколько в хуке виден чехол
        if best and lsc + most < best[0]:
            break
        for h in hooks:
            for hsc, xa in once(("A", h["shot"]["id"], a), lambda: begins(h, va)):
                top = lsc + first[h["shot"]["id"]] + hsc - NO_ROOM * crowd(b1, h, va, xa) - busy(h, xa, va)
                for e in ends if not acts else ():
                    j = scheme.joined(kind, h, e)
                    for esc, xc, t in once(("C", e["shot"]["id"], c, j in ("take", "back")),
                                          lambda: _closings(b3, e, dc, ib, j in ("take", "back"))):
                        if j == "take" and xc < xa + va - LAP_S:
                            continue                                      # назад по времени дубля не идём
                        s3 = top + WEIGHT[j] + scheme.fond(kind, h, e) + esc + beat(da + db + t - xc) \
                            - NO_ROOM * crowd(b3, e, dc, xc, lines.wait_s(t - xc, dc, _text(b3))) \
                            + (0.0 if j == "take" else plain[e["shot"]["id"]] - busy(e, xc, dc))
                        got = _middle(b2, h, (xa, va), e, xc, own, db, crowd, plain, busy, chains, once) if kind == scheme.OPEN \
                            else _second(kind, b2, h, xa, va, e, xc, db, crowd)
                        if got and (best is None or s3 + got[0] > best[0] + 1e-6):
                            best = (s3 + got[0], (a, b, c, d), (h, xa), got[1:], (e, xc, t))
                for e in acts if acts and kind == scheme.TAKEN else ():     # «внутри» показали руки, 3D — только закрытие
                    end = once(("E", e["shot"]["id"], c), lambda: scheme.closing(e, b3, dc, ib))
                    mid = _second(kind, b2, h, xa, da, e, 99.0, db, crowd) if end else None
                    s3 = top + mid[0] + end[0] + beat(da + db + end[2] - end[1]) if mid else 0.0
                    if mid and (best is None or s3 > best[0] + 1e-6):
                        best = (s3, (a, b, c, d), (h, xa), mid[1:], (e, end[1], end[2]))
                for e in acts if acts and kind != scheme.TAKEN else ():
                    got = once(("S", e["shot"]["id"], b, c), lambda: _acts(e, b2, b3, db, dc, ib))
                    s3 = top + got[0] + beat(da + db + got[3] - got[2]) if got else 0.0
                    if got and (best is None or s3 > best[0] + 1e-6):
                        best = (s3, (a, b, c, d), (h, xa), (e, got[1]), (e, got[2], got[3]))
    if best is None:
        return {**no, "why": f"длина: на {bpm:.0f} BPM ни один дубль {C} не даёт открыли → внутри → закрыли"}
    score, (a, b, c, d), (h, xa), (m, xb), (e, xc, t) = best
    at, beats = 1, []
    for bt, n in zip(script["beats"][:3], (a, b, c)):
        beats.append({**bt, "beats": [at, at + n - 1]})
        at += n
    chosen, prev = [], None
    for bt, s, x, n in zip(beats, (h, m, e), (xa, xb, xc), (a, b, c)):
        n_s = n * unit - (0.0 if prev else late)
        chosen.append({"beat": bt, "shot": s, "src_start": round(x, 3), "dur": round(n_s, 3), "preroll": 0.0,
                       "need": caster.need_of(bt), "claim_win": True,
                       # 3D-сцена только под щелчок — задуманная смена места, как и студия (проба 1.01: «world_consistency»)
                       "guest": link(h, s) in ("studio", "other") or bool(s.get("lib3d") and not m.get("lib3d")),
                       "fresh_overlap": round(caster.overlap(ctx, s, x, x + n_s), 2), "locked": True,
                       **({"proof": True, **({"lead": late, "opener": op} if op else {})} if prev is None else
                          # взгляд внутрь — в студии, потом снова те же руки: это склейка, а не продолжение кадра
                          {"lib3d": s["lib3d"], "act": bt["role"], "join": "scene"} if s.get("lib3d") else
                          {"join": "take" if _twins(prev, s) else "cut"})})
        prev = s
    got = {"ok": True, "why": None, "color": C, "world": caster.v(h).get("world"), "chosen": chosen, "loop": None,
           "score": round(score, 2), "pack": d, "shut": round(t - xc, 3), "beats": beats,
           # на этом темпе или с такими строками не встало: сцена не та, под которую они написаны, или щелчок снят в
           # другом месте, хотя эти же руки чехол закрывают
           "elsewhere": (h["file"]["name"] not in take and any(s["file"]["name"] in take for s in hooks) if take else False)
           or (scheme.joined(kind, h, e) == "other" and any(scheme.joined(kind, h, x) != "other" for x in ends))}
    chosen[2]["wait"] = lines.wait_s(t - xc, c * unit, _text(b3))                      # развязка — вместе со щелчком
    _flow(chosen, relaxed)
    # миг, когда видно, что внутри: на нём кончается отъезд камеры и стоит удар (script_video.reveal, audio/scene_sound.opening)
    on = _opens(h, inside.proof(h["shot"]["inside"]))[1] if kind == scheme.OPEN else h["shot"]["mark"].get("hit")
    if on:                                                    # у раскрытого с первого кадра такого мига нет
        chosen[0]["opens"] = round(on - chosen[0]["src_start"], 3)
    if kind != scheme.OPEN:
        chosen[0]["speed"] = scheme.speed(h, chosen[0]["src_start"], chosen[0]["dur"])
    frame(got)
    return got


def _flow(chosen: list[dict], relaxed: bool) -> None:
    """Куски одного дубля — встык: подбор терпит на стыке повтор до LAP_S и пропуск до JUMP_S, но крупность там меняется
    плавно, и створка на глазах возвращалась на два кадра (превью на 30 декабря). Щелчок стоит в удар музыки, поэтому
    закрытие на месте, а хук и «внутри» сдвигаются. Нельзя (дубль ещё не начался, «внутри» покажут поздно) — всё как
    подобрано."""
    to = [c["src_start"] for c in chosen]
    for k in (2, 1):
        a, b = chosen[k - 1], chosen[k]
        if not (a["shot"].get("lib3d") or b["shot"].get("lib3d")) and link(a["shot"], b["shot"]) == "take" \
                and -JUMP_S <= to[k - 1] + a["dur"] - to[k] <= 2 * LAP_S:
            to[k - 1] = round(to[k] - a["dur"], 3)
    if chosen[0]["shot"]["shot"].get("scheme"):              # другая схема: встык стоят «внутри» и закрытие, а перед ними — склейка
        return
    (h, m), pr = chosen[:2], inside.proof(chosen[0]["shot"]["shot"].get("inside"))
    ok = (to[0] == h["src_start"] or bool(pr) and _hook_at(h["beat"], h["shot"], pr, to[0], h["dur"], relaxed)
          and not _tight(h["beat"], h["shot"], to[0], h["dur"])) \
        and (to[1] == m["src_start"] or _in(m["shot"], to[1], m["dur"]) and _true(m["beat"], m["shot"], to[1], m["dur"])
             and _open_at(m["shot"], to[1], m["dur"], True) is not None and not _tight(m["beat"], m["shot"], to[1], m["dur"]))
    for c, x in zip(chosen, to if ok else ()):
        c["src_start"] = x


def pick(script: dict, shots: list[dict], ctx, unit: float, bpm: float, real: bool = False, only=None) -> dict:
    """Цепочка на сегодня. Раскрытого чехла в 3D давно не было — середину показывает сцена библиотеки, а упаковка тогда
    настоящая (съёмка → 3D → съёмка); иначе и если сцена не встаёт — всё действие в съёмке."""
    acts = closers(ctx, script)
    if acts:
        got = cast(script, shots, ctx, unit, bpm, True, only, acts)
        if got["ok"] and not got["elsewhere"] and _pack_real(ctx, shots, got, got["pack"] * unit, CARD_S):
            return got
        if scheme.of(script) == scheme.TAKEN:             # «достали» и «открыли» сняты, в 3D — только щелчок: логотип может быть и там же
            got = cast(script, shots, ctx, unit, bpm, False, only, acts)
            if got["ok"] and not got["elsewhere"]:
                return got
    return cast(script, shots, ctx, unit, bpm, real, only)


def _again(h: dict, a: tuple[float, float], s: dict, b: tuple[float, float]) -> float:
    """Повтор на склейке хук → «внутри», 0…2: пальцы второй раз подряд ложатся на резинку; те же секунды съёмки, что
    зритель только что видел в хуке (дубль и он же задом наперёд). a, b — (начало, длина) кусков."""
    comes = lambda x, cut: any(cut[0] + LAP_S < t < sum(cut) - LAP_S for t, _ in seen.hands(x["file"]["name"]))  # noqa: E731
    (n1, a0, a1), (n2, b0, b1) = (seen.as_shot(x["file"]["name"], cut[0], sum(cut)) for x, cut in ((h, a), (s, b)))
    twice = max(0.0, min(a1, b1) - max(a0, b0) - LAP_S) if n1 == n2 else 0.0
    return (comes(h, a) and comes(s, b)) + min(1.0, 2 * twice)


def _middle(b2: dict, h: dict, a: tuple[float, float], e: dict, xc: float, own: list, db: float, crowd, plain, busy,
            chains=(), once=lambda key, f: f()):
    """Бит «внутри»: тот же дубль сразу за хуком (и до закрытия), те же руки или студия. → (оценка, план, начало).
    a — (начало, длина) хука; chains — цепочки прошлых дней: тот же набор дублей по порядку ещё раз — хуже (руки те же, а
    кадр «внутри» другой). once — память подбора: годится ли кусок, от хука и закрытия не зависит, а спрашивают о нём для
    каждой их пары (26.12: 1,3 млн одинаковых вопросов на один подбор)."""
    best, fid, sid, end = None, lambda s: s["file"]["id"], lambda s: s["shot"]["id"], sum(a)

    def cuts(s, xs, same):
        """Куски плана, где видно, что внутри: [(начало, доля «внутри», тесно ли надписи, было ли недавно)]."""
        out = []
        for x in xs:
            share = _open_at(s, x, db, same) if _in(s, x, db) and _true(b2, s, x, db) else None
            if share is not None:
                out.append((x, share, crowd(b2, s, db, x), busy(s, x, db)))
        return out

    def grid(s):
        lo, hi = _span(s)
        hi -= db
        return [lo + 0.25 * k for k in range(int(max(-1.0, hi - lo) / 0.25) + 1)] if hi >= lo else []
    for s in own:
        j = once(("j", sid(h), sid(s)), lambda: link(h, s))
        if j == "other":
            continue
        if j == "take":
            # сразу за хуком; закрытие начинается раньше, чем кончается бит, — на LAP_S раньше конца хука
            x = min(end, xc + LAP_S / 2 - db) if fid(e) == fid(s) else end
            good = once(("take", sid(s), x, db), lambda: cuts(s, [x], True)) if x >= end - LAP_S - 1e-6 else []
        else:
            good = once(("cuts", sid(s), db), lambda: cuts(s, grid(s), False))
        if not good:
            continue
        old = max((SAME_CHAIN * (1 - (age - 1) / MEMORY_DAYS) for age, ids in chains
                   if ids[:3] == [fid(h), fid(s), fid(e)]), default=0.0)
        for x, share, tight, was in good:
            if fid(e) == fid(s) and x + db > xc + LAP_S / 2 + 1e-3:
                continue
            sc = WEIGHT[j] + 0.6 * share - NO_ROOM * tight - was - old - HIDDEN * once(("hid", sid(s), x, db), lambda: _hidden(s, x, db)) \
                + (0.0 if j == "take" else plain[sid(s)]) - AGAIN * once(("again", sid(h), a, sid(s), x, db), lambda: _again(h, a, s, (x, db)))
            if best is None or sc > best[0] + 1e-6:
                best = (sc, s, x)
    return best


def _second(kind: str, b2: dict, h: dict, xa: float, da: float, e: dict, xc: float, db: float, crowd):
    """Бит «внутри» у другой схемы (planner/scheme): → (оценка, план, начало) или None."""
    return max(((sc - NO_ROOM * crowd(b2, s, db, x), s, x) for sc, s, x in scheme.middles(kind, b2, h, xa, da, e, xc, db)),
               key=lambda o: o[0], default=None)


# ------------------------------------------------------------------ упаковка: закрытый чехол, логотип, сайт
def want_real(ctx, color: str | None = None, every: int | None = None) -> bool:
    """Сегодня упаковка — студия за 3D-переходом? Каждый real_every-й ролик («иногда переходы с 3д моделью», владелец
    22.12); остальные дни — сцена Blender. Соседи считаются по дням, с обеих сторон (lately). И не тогда, когда этот же
    студийный дубль стоит под логотипом рядом: с 29 декабря по 8 января все шесть роликов с коричневым чехлом кончались
    одним и тем же кадром. every — своя частота (HOME_EVERY)."""
    st = getattr(ctx, "story", None) or {}
    past = st.get("tr3d")
    if past is None:
        return False
    n = int(every or st.get("real_every") or REAL_EVERY)
    if len(past) < n - 1 or any(past[-(n - 1):] if n > 1 else []) or any(age < n for age in st.get("swept") or ()):
        return False
    mine = {s["file"]["id"] for s in ctx.shots if _closed(ctx, s, color)} if color else set()
    return not any(age <= PACK_REST and mine & set(ids) for age, ids in st.get("chains") or ())


def _closed(ctx, s: dict, color: str | None) -> bool:
    """Студийный план закрытого чехла этого цвета (годится под логотип)."""
    vis = caster.v(s)
    return not s["shot"].get("scheme") and s["shot"]["id"] not in (getattr(ctx, "bad_shots", None) or ()) and vis.get("color") == color \
        and vis.get("world") == "studio_paper" and vis.get("start_state") == vis.get("end_state") == "closed"


def _spot(name: str) -> str | None:
    """Где снят дубль; у снятых в одном месте — одинаково (qc/seen: stage)."""
    st = (seen.takes().get(name) or {}).get("stage") or {}
    return st.get("spot") or st.get("place")


def _home(ctx, s: dict, got: dict) -> bool:
    """Закрытый чехол лежит там же, где его только что закрыли: на консоли той же машины, на камне у того же ручья
    (владелец снял такие пары 30.12). Такая концовка ближе к истории, чем студия."""
    vis, at = caster.v(s), _spot(s["file"]["name"])
    return bool(at) and not s["shot"].get("scheme") and s["shot"]["id"] not in (getattr(ctx, "bad_shots", None) or ()) and vis.get("color") == got["color"] \
        and vis.get("hands") == "none" and vis.get("start_state") == vis.get("end_state") == "closed" \
        and at == _spot(got["chosen"][-1]["shot"]["file"]["name"])


def _pack_real(ctx, shots: list[dict], got: dict, dur: float, card_s: float, own: bool = False) -> dict | None:
    """План закрытого чехла того же цвета — там же, где шла история, или студийный: чехол целиком, логотипу есть место. own —
    студия не подходит."""
    from planner import script_video as sv
    used = {c["shot"]["shot"]["id"] for c in got["chosen"]}
    best = None
    for s in shots:
        vis, home = caster.v(s), _home(ctx, s, got)
        if s["shot"]["id"] in used or not (home or not own and _closed(ctx, s, got["color"])):
            continue
        edge = 0.0 if home else caster.EDGE                          # у снятого глазами края точные, а дубль короткий
        lo, hi = s["shot"]["start"] + edge, s["shot"]["end"] - edge - dur
        for k in range(int(max(-1.0, hi - lo) / 0.25) + 1 if hi >= lo else 0):
            x = lo + 0.25 * k
            box = sv.win_box(s, x + dur - card_s, x + dur)
            spot = sv.card_spot(*(960 + (y * 1920 - 960) * 1.04 for y in box), plain=not home)
            if home and spot is None:                                # поле сверху не ровное — сдвинуть кадр нельзя
                continue
            sc = (spot is not None) * 4 + 3 * home + float(vis.get("hero_score") or 0) / 3 - 0.2 * k \
                - 0.7 * caster.overlap(ctx, s, x, x + dur) - 2 * (s["shot"]["id"] in ctx.recent_shots)
            if best is None or sc > best[0] + 1e-6:
                best = (sc, s, x)
    return {"shot": best[1], "src_start": round(best[2], 3), "need": "hero_closed", "home": _home(ctx, best[1], got),
            "fresh_overlap": round(caster.overlap(ctx, best[1], best[2], best[2] + dur), 2)} if best else None


def pack_segment(cid: str, e: dict, d: float, color: str, beat: float):
    """Кусок 3D-сцены под логотип: удар в бит, после него — место карточке, хвост сцены можно продлить (render/stretch)."""
    from planner.script_video import lib3d_segment
    return lib3d_segment(cid, e, d, color, beat, stretch.MORE, (CARD_S if first_mod.on() else CARD_GOOD_S) + 0.05)


def pack(ctx, script: dict, got: dict, unit: float, bpm: float, real: bool, own: bool = False) -> tuple[dict | None, float, str]:
    """Последний план и его карточка. → (элемент подбора, длина карточки с, замечание в отчёт)."""
    from planner import cutaway, hybrid
    d = got["pack"] * unit
    rest = wait(not got["chosen"][-1].get("lib3d"))              # после 3D-середины студия встаёт простой склейкой
    total = length(got["chosen"]) + d
    n = sum(b["beats"][1] - b["beats"][0] + 1 for b in got["beats"])
    beat = {"n": BEAT_N, "role": "endcard", "on_screen": None, "beats": [n + 1, n + got["pack"]]}
    has_card = bool(getattr(ctx, "end_card", None))

    def card(wait):
        return round(min(CARD_MAX, CARD_SHARE * total, d - wait), 3) if has_card and d - wait >= CARD_S - SLACK_S - 1e-6 else 0.0
    bad = {str(x).split(":", 1)[1].rsplit("_", 1)[0] for x in getattr(ctx, "bad_shots", None) or ()
           if str(x).startswith("lib3d:")}
    scene = cutaway._scene(getattr(ctx, "lib3d", None) or {}, got["color"], d - stretch.MORE, str(script.get("id") or ""),
                           getattr(ctx, "recent_scenes", None) or {}, set(hybrid.OPEN_SCENES) | bad) \
        if d <= PACK_S[1] + 0.03 else None
    room = _pack_real(ctx, ctx.shots, got, d, card(rest), own) if real or not scene else None
    if room:
        cs = card(rest)
        return {**room, "beat": {**beat, "shot_need": {"need": "hero_closed"}, **({"card_s": cs} if cs else {})},
                "dur": round(d, 3), "preroll": 0.0, "guest": True, "locked": True, "claim_win": True, "pack": True}, cs, \
            f"упаковка — {'то же место' if room['home'] else 'студия'}, {room['shot']['file']['name']}"
    if not scene:
        return None, 0.0, "упаковки нет: ни сцены, ни студийного плана"
    cid, e = scene
    # логотип — когда чехол уже упал или доехал (accent сцены), но на кнопку остаётся не меньше CARD_S
    hit = float(e.get("accent") or 0.0) - pack_segment(cid, e, d, got["color"], 60.0 / bpm).src_start
    cs = card(min(max(CARD_WAIT[0], hit + 0.05), max(CARD_WAIT[0], d - CARD_S)))
    shot = {"file": {"id": "lib3d", "name": f"lib3d/{e['file']}", "probe": {"hdr": False}},
            "shot": {"id": f"lib3d:{cid}", "start": 0.0, "end": e.get("frames", 75) / e.get("fps", 30), "metrics": {},
                     "vision": {"color": got["color"], "world": got["world"], "setting": "3d", "hands": "none",
                                "case_bbox": [0.0, 0.0, 1.0, 1.0]}}}
    return {"beat": {**beat, "shot_need": {"need": "scene3d"}, **({"card_s": cs} if cs else {})}, "shot": shot,
            "dur": round(d, 3), "src_start": 0.0, "need": "scene3d", "fresh_overlap": 0, "guest": True,
            "lib3d": (cid, e), "pack": True}, cs, f"упаковка — 3D-сцена «{cid}» ({(e.get('desc') or '')[:60]})"


def build(ctx, script: dict, unit: float, bpm: float) -> tuple[dict, dict, float, str] | None:
    """Сценарий → (сценарий цепочки, подбор, длина карточки, замечание). None — цепочку не из чего собрать (монтаж как
    раньше). На этом треке не складывается — ValueError (make_videos берёт другой трек). ctx.story["own_hands"]: пока
    есть другие треки, не соглашаемся ни на чужую сцену, ни на щелчок в другом месте."""
    sc = shape(script)
    if sc is None:
        return None
    real = want_real(ctx, sc.get("color"))
    got = pick(sc, ctx.shots, ctx, unit, bpm, real)
    act = bool(got["ok"] and got["chosen"][2].get("lib3d"))
    if real and got["ok"] and not act:                       # концовку снимают коротко: 2,6 с в машине
        long = max((s["shot"]["end"] - s["shot"]["start"] for s in ctx.shots if _home(ctx, s, got)), default=0.0)
        if long and got["pack"] * unit > long:
            less = cast(sc, ctx.shots, ctx, unit, bpm, True, pack_s=long)
            got = less if less["ok"] and not less["elsewhere"] and any(_home(ctx, s, less) for s in ctx.shots) else got
    if not got["ok"]:
        if got.get("never"):
            return None
        raise ValueError(got["why"])
    if (getattr(ctx, "story", None) or {}).get("own_hands"):
        if got["elsewhere"]:
            raise ValueError(f"длина: на {bpm:.0f} BPM сцена не встаёт — действие уходит в другое место")
        # на другом треке встанет — если есть и сцена, и студия под логотип (режиссёр мог забраковать любую из них)
        if script.get("act3d") and not act and closers(ctx, script) and any(_closed(ctx, s, sc.get("color")) for s in ctx.shots):
            raise ValueError(f"длина: на {bpm:.0f} BPM не встаёт 3D-сцена, под которую написаны строки")
    end = None
    if not real and not act and want_real(ctx, None, HOME_EVERY):       # закрытый чехол там же, где история, — и через день
        long = max((s["shot"]["end"] - s["shot"]["start"] for s in ctx.shots if _home(ctx, s, got)), default=0.0)
        less = cast(sc, ctx.shots, ctx, unit, bpm, True, pack_s=long) if long else {"ok": False}
        if less["ok"] and not less["elsewhere"]:
            end, card_s, note = pack(ctx, sc, less, unit, bpm, True, own=True)
            got = less if end and end.get("home") and card_s else got
            end = end if got is less else None
    if end is None:
        end, card_s, note = pack(ctx, sc, got, unit, bpm, real or act)
    if end is None and real:                                 # студии этого цвета и длины нет — сцена Blender
        got = cast(sc, ctx.shots, ctx, unit, bpm, False)
        if not got["ok"]:
            raise ValueError(got["why"])
        end, card_s, note = pack(ctx, sc, got, unit, bpm, False)
    beats = got["beats"]
    if end:
        beats, got["chosen"] = beats + [end["beat"]], got["chosen"] + [end]
    names = [f"3D «{c['lib3d'][0]}»" if c.get("lib3d") else c["shot"]["file"]["name"] for c in got["chosen"][:3]]
    one = len(set(names)) == 1
    note = ("одна история: " + (f"{names[0]} одним дублем" if one else " → ".join(dict.fromkeys(names)))
            + f", щелчок через {got['shut']:.1f} с после склейки, в удар музыки; {note}")
    if got["chosen"][0].get("opener"):
        note = f"начало — {got['chosen'][0]['opener']['id']}, {got['chosen'][0]['lead']:.2f} с, потом чехол; " + note
    vp = {**(sc.get("visual_pack") or {}), "transition_3d": None}
    return {**sc, "beats": beats, "visual_pack": vp}, got, card_s, note


def length(chosen: list[dict]) -> float:
    """Сколько длятся подобранные планы, с — вместе с кошельком перед чехлом (planner/problem)."""
    return sum(c["dur"] + (c.get("lead") or 0.0) for c in chosen)


def framings(text: str, box: tuple[float, float], top: int, px: int | None = None) -> list[tuple[float, int]]:
    """Как показать план, чтобы надпись на высоте top не легла на чехол: [(крупность, сдвиг кадра вниз px)] — от обычного
    кадра к более крупным. Ближе — от верхнего края: сверху места становится больше, а не меньше. box — верх и низ чехла в
    кадре, пока надпись на экране; px — размер букв, если он не обычный."""
    from planner import script_video as sv
    out, gap, h = [], sv.TEXT_GAP + PAD * 1920, sv._block({"text": text, "layout": "L1", "size": px})
    for k in (1.0, *reversed(CLOSER)):
        off = round((k - 1) * 960 * 0.96)                                # край кадра не открывается
        a, z = (960 + (y * 1920 - 960) * k + off for y in box)
        clear = top + h + gap <= a or (z + gap <= top and top + h <= sv.TEXT_LOW)
        if z <= 0.985 * 1920 and a >= 0.015 * 1920 and (not text or clear):
            out.append((k, off))
    return out


def _under(b: dict, s: dict, x: float, d: float, wait: float = 0.0) -> tuple[int, ...]:
    """Высота надписи под чехлом — для дубля, где чехол сам у верха кадра. () — без надписи и у 3D-сцены."""
    from planner import script_video as sv
    if not _text(b) or s.get("lib3d"):
        return ()
    return (math.ceil((text_box(s, x, d, wait)[1] + PAD) * 1920 + sv.TEXT_GAP),)


def text_box(s: dict, x: float, d: float, wait: float = 0.0) -> tuple[float, float]:
    from planner.script_video import win_box
    return win_box(s, x + wait, x + d)


def off_things(name: str, text: str, top: int, k: float, off: float, px: int | None = None) -> bool:
    """Надпись кончается выше вещей, лежащих в кадре (qc/seen.json → things): слово «Perfume.» в превью на 30 декабря
    легло на край флакона."""
    from planner import script_video as sv
    edge = seen.things(name)
    return edge is None or not text or \
        top + sv._block({"text": text, "layout": "L1", "size": px}) + THING_GAP <= 960 + (edge * 1920 - 960) * k + off


def places(b: dict, s: dict, x: float, d: float, wait: float, top: int, px: int | None = None) -> list[tuple[float, int, bool]]:
    """Как показать план с надписью бита на высоте top: [(крупность, сдвиг кадра вниз px, закроет ли её чехол)]. Обычно
    надпись стоит над чехлом. Вопрос хука может стоять и там, куда придёт раскрытая створка: сначала его читают, потом чехол
    проходит поверх букв (владелец 22.12: «чтобы он мог быть и сзади чехла») — если руки и чехол в дубле вырезаны
    (render/front)."""
    from planner import script_video as sv
    text, name = _text(b), s["file"]["name"]
    if s.get("lib3d"):                                        # у сцены своя камера, верх кадра пустой нарочно
        return [(1.0, 0, False)] if top in TOPS else []
    near = [(*f, False) for f in framings(text, text_box(s, x, d, wait), top, px)]
    if near or not text or b.get("n") != 1 or sv.framing(s)[0] != 1.0 or not front.ready(name, x, x + d):
        return near
    read, ways = min(d, reading_s(text)), [(k, round((k - 1) * 960 * 0.96)) for k in (1.0, *reversed(CLOSER))]
    return [(k, off, True) for k, off in ways if front.since(name, x, x + read, text, top, k, off, px=px) is not None]


def loud(b: dict, s: dict, x: float, d: float, wait: float, top: int, after: list | None, before: dict | None = None) -> tuple[int, str, tuple] | None:
    """Хук — самыми крупными буквами, которым в кадре есть место (владелец 24.12: «давай добавим сильный хук»): (px, строки,
    кадрирование). after — чем можно показать следующий кусок того же дубля: он должен отличаться крупностью. before — кошелёк
    перед чехлом (planner/problem): та же надпись стоит и над ним."""
    if s.get("lib3d") or not _text(b):
        return None
    for px, text in rows.hooks(_text(b)):
        if before and not problem.places(before["mark"], text, top, px):
            continue
        for f in places({**b, "on_screen": text}, s, x, d, wait, top, px):
            if off_things(s["file"]["name"], text, top, *f[:2], px) and (not after or any(abs(g[0] - f[0]) >= STEP for g in after)):
                return px, text, f
    return None


def _steps(chosen: list[dict], ways: list[list[tuple]]) -> bool:
    """На этой высоте соседние куски одного дубля можно показать разной крупностью (STEP) — все по очереди."""
    at = {f[0] for f in ways[0]}
    for c, fs in zip(chosen[1:3], ways[1:]):
        at = {f[0] for f in fs if c.get("join") != "take" or any(abs(f[0] - k) >= STEP for k in at)}
    return bool(at)


def frame(got: dict) -> None:
    """Одна высота для всех надписей ролика (владелец 23.12: «Мне не нравится как текст уходит вниз, пусть он будет на одной
    высоте») и крупность каждого плана: надписи хватает места, а соседние куски одного дубля отличаются — видно, что это
    склейка, а не дрожь камеры. Хук набран крупнее, если есть место."""
    trio = [(c, c["shot"], c["beat"], c["src_start"], c["dur"], c.get("wait") or 0.0) for c in got["chosen"][:3]]
    low = max((y for _, *row in trio for y in _under(row[1], row[0], *row[2:])), default=TOPS[-1])
    ways = {t: [places(b, s, x, d, w, t) for _, s, b, x, d, w in trio] for t in (*TOPS, low)}
    free = {t: [[f for f in fs if off_things(s["file"]["name"], _text(b), t, *f[:2])] for fs, (_, s, b, *_) in zip(got_, trio)]
            for t, got_ in ways.items()}                       # и на вещи в кадре надпись не ложится
    op = got["chosen"][0].get("opener")
    if op:                                                     # над кошельком та же надпись: высота — где ей хватает места и там
        ways = {t: w for t, w in ways.items() if problem.places(op["mark"], _text(trio[0][2]), t)} or ways
        free = {t: free[t] for t in ways}
    alone = {t: got_ if all(got_) and _steps(got["chosen"], got_) else [[]] for t, got_ in free.items()}
    top = next((t for some in (alone, free, ways) for t in ways if all(some[t])), TOPS[-1] if TOPS[-1] in ways else next(iter(ways)))
    prev = None
    for n, (c, s, b, x, d, w) in enumerate(trio):
        fs = free[top][n] or ways[top][n]
        if n == 0 and fs:
            big = loud(b, s, x, d, w, top, (free[top][1] or ways[top][1]) if trio[1][0].get("join") == "take" else None, op)
            if big:
                c["type"], fs = big[:2], [big[2]]
        if c.get("join") == "take" and prev:
            far = [f for f in fs if abs(f[0] - prev) >= STEP]
            # после обычного кадра — самый крупный, после крупного — обычный
            fs = sorted(far, key=lambda f: -abs(f[0] - prev)) or fs
        k, off, under = fs[0] if fs else (1.0, 0, False)
        c["frame"], prev = (k, off, top if _text(b) else None), k
        if _text(b) and not (fs and free[top][n]):              # места нет ни в одном кадрировании — или только на краю вещей: сценарию
            c["crowded"] = True                                #   нужен другой дубль или строка короче (agents/scenes)
        if n == 0 and op:
            way = problem.places(op["mark"], c["type"][1] if c.get("type") else _text(b), top, c["type"][0] if c.get("type") else None)
            op["frame"] = way[0] if way else (1.0, 0)
            c["crowded"] = c.get("crowded") or not way
        if under:                                              # сколько вопрос стоит открытым, пока его не закроет чехол
            c["under"] = round(min(d, reading_s(_text(b))), 3)


def units_ok(script: dict) -> bool:
    """Сценарий уже в цепочке: хук, внутри, щелчок (для проверок вечера)."""
    roles = [b["role"] for b in script.get("beats") or [] if not _loop(b)]
    return len(roles) >= 3 and roles[1] == "open_inside" and "close_click" in roles and roles[0] in BEATS
