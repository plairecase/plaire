"""Сцена дня: под какую настоящую сцену сценарист пишет завтрашний ролик.

Владелец 22.12: «у тебя сейчас все в кучу. Надо придумать логическую цепочку видео для сценариста, чтобы видео имело
смысл», «И видео должны тоже идти по логике». Кадры уже идут по порядку (planner/story), а сценарист писал вслепую:
«открытый чехол, чёрный, улица», — и строка про сумку вставала на стол с часами. Теперь вечером код сам смотрит, какие
сцены завтра соберутся целиком — открыли, внутри два, закрыли — тем же подбором, что и утром. Сценарист берёт одну и пишет
три строки под то, что в ней происходит (описания — qc/seen.json: stage, дубли просмотрены глазами). Сценарий несёт имя
дубля (take), и утром монтаж берёт именно его.

Нет ни одной описанной сцены (новая база, тесты) — вечер работает по форматам и видам кадра, как раньше.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import io
import random
from collections import Counter

from agents import caster
from planner import rows as typeset
from planner import first, problem, scheme, story
from qc import inside, seen
from render3d import day_scenes

TEMPOS = (92, 104, 116, 128)          # темпы музыки роликов: сцена годится, если встаёт хотя бы на половине
PROBE = ("Where do condoms / go on dates?", "Two, to be exact.", "Now you know.")
SHORT = ("Where do condoms / live?", *PROBE[1:])     # длинный вопрос створка закрыла бы раньше, чем его прочтут
SHORT_WORDS = 4
FLAT = ("Condoms, but tidy?", *PROBE[1:])            # над краем монитора или полки встаёт только одна строка (qc/seen: things)
FLAT_WORDS = 3
ROW, ROWS, WIDE = 16, 32, 17           # знаков с пробелами: в одну строку экрана с запасом, в две, самая длинная строка (92 px, TikTok Sans)
TRY = ((FLAT_WORDS, FLAT[0]), (4, SHORT[0]), (5, "Where do condoms / go tonight?"), (6, PROBE[0])), \
      ((ROW, PROBE[1]), (ROWS, "Always ready for two.")), ((ROW, "Viewing is over."), (ROWS, "And nobody ever knows."))      # вопрос — по словам
FRESH_DAYS = 5                        # хук этого дубля уже был в последние дни — сцена отдыхает: цвет меняется через день, сцен на
#                                       цвет по три — каждая возвращается не раньше чем через шесть дней
PLACE_DAYS = 2                        # и место: белые перчатки вчера с коньячным, сегодня с чёрным — на вид тот же ролик
FEW = 4                               # меньше сцен на цвет — просим владельца снять ещё
RU = {"cognac": "коньячный", "black": "чёрный"}


def on(cfg: dict, shots: list[dict] | None) -> bool:
    """Ролики собираются одной историей, и кадры просмотрены (есть карта «внутри видно»)."""
    return bool(story.settings(cfg) and any(s["shot"].get("inside") for s in shots or []))


def stage(name: str) -> dict:
    return (seen.takes().get(name) or {}).get("stage") or {}


def context(shots: list[dict], days: list[dict] | None = None, day: dt.date | None = None):
    """Память монтажа на этот день — как утром (scripts/make_videos): планы двух дней, хуки трёх, цепочки двенадцати."""
    from planner.templates import Ctx
    ctx = Ctx(shots=shots, texts=[], rng=random.Random(0), fps=30, dissolve=0)
    ctx.gates, ctx.block2 = {"relaxed": False}, {"text_min_s": 1.5}
    if not days or not day:
        return ctx
    since = lambda n: [d for d in days if (day - dt.timedelta(days=n)).isoformat() <= str(d.get("date", "")) < day.isoformat()]  # noqa: E731
    name = {s["file"]["id"]: s["file"]["name"] for s in shots}
    files = lambda ids: {name[k] for k in (str(x).split("#")[0] for x in ids) if k in name}                                       # noqa: E731
    ctx.recent_shots = {x for d in since(2) for k in ("shots", "segments") for x in d.get(k) or []}
    ctx.avoid_first = {x for d in since(3) for x in d.get("first_shots") or []}
    ctx.recent_files, ctx.first_files = files(ctx.recent_shots), files(ctx.avoid_first)
    ctx.story = story.memory(days, day, shots)
    ctx.recent_scenes = {x: i for i, d in enumerate(days) for x in d.get("scenes3d") or []}       # какая 3D-сцена была давно
    return ctx


def chains(script: dict, shots: list[dict], ctx, take: list[str] | None = None) -> list[dict]:
    """Как сценарий встаёт на кадры на разных темпах: только подборы, где каждой надписи есть место. Строки под 3D-середину
    (act3d) — только подборы с ней."""
    from planner import script_video as sv
    sc, out = story.shape(script), []
    if sc is None:
        return out
    for bpm in TEMPOS:
        unit, _ = sv.grid_unit([k * 60.0 / bpm for k in range(64)], "medium")
        with contextlib.redirect_stdout(io.StringIO()):                                  # пробные подборы в журнал не пишем
            got = story.pick(sc, shots, ctx, unit, bpm, only=take)
        if got["ok"] and bool(got["chosen"][2].get("lib3d")) == bool(script.get("act3d")) and not any(c.get("crowded") for c in got["chosen"]):
            out.append(got)
    return out


def _script(color: str, lines=PROBE, act: str | bool = False, kind: str = scheme.OPEN) -> dict:
    roles = ("a_introducing_open", "open_inside", "close_click")
    return {"id": "probe", "color": color, "act3d": act, "scheme": kind, "hook": {"text": [lines[0]]},
            "beats": [{"n": i + 1, "beats": [4 * i + 1, 4 * i + 4], "role": r, "on_screen": t} for i, (r, t) in enumerate(zip(roles, lines))]}


def every(shots: list[dict]) -> list[tuple[str, str, str, str]]:
    """Описанные дубли, где видно, как чехол открывают и что внутри: [(дубль, цвет, мир, схема)]; включены схемы — и
    начала других (planner/scheme)."""
    out = {}
    for s in shots:
        if s["shot"].get("scheme") == problem.SCHEME:            # кошелёк: чехла в нём нет, это не сцена
            continue
        if s["shot"].get("scheme"):
            k, v = s["shot"]["scheme"], caster.v(s)
            if scheme.on() and s["shot"].get("inside"):
                out.setdefault((s["file"]["name"], k), (s["file"]["name"], v["color"], v.get("world"), k))
            continue
        n, v, pr = s["file"]["name"], caster.v(s), inside.proof(s["shot"].get("inside"))
        if stage(n).get("open") and pr and pr["open"] and not s["shot"].get("no_hook") and v.get("color") in RU:
            out.setdefault(n, (n, v["color"], v.get("world"), scheme.OPEN))
    return list(out.values())


def ready(shots: list[dict], days: list[dict] | None = None, day: dt.date | None = None) -> list[dict]:
    """Сцены, которые завтра соберутся: [{"id", "take", "color", "world", "place", "suits", "see": [что видно под каждой из
    трёх строк], "whole": один дубль на всё действие, "joined": закрывают те же руки, "score", "rest": отдыхает после
    показа (своего или такого же места), "age": сколько дней назад был её хук, None — давно или никогда, "new": новая съёмка
    владельца, ещё не показана, "words": больше стольких слов вопрос здесь не встанет, None — обычный предел, "act3d": имя 3D-сцены, которая
    покажет середину, — раз в несколько дней, planner/story: closers, "lone": как этот чехол закрывают, не снято, и дубль давно не
    показывали — без 3D ему кончиться нечем}], лучшие первыми."""
    ctx, out = context(shots, days, day), []
    hooks = (getattr(ctx, "story", None) or {}).get("hooks") or []
    spot = lambda st: st.get("spot") or st.get("place")                                                   # noqa: E731 — новый дубль снят там же (qc/look)
    where = {s["file"]["id"]: spot(stage(s["file"]["name"])) for s in shots}
    for name, color, world, kind in every(shots):
        # начали с раскрытого чехла крупно — дальше настоящие руки, 3D была бы вторым таким же планом без рук
        three = dict.fromkeys(str(c["lib3d"][1].get("shot")) for c in story.closers(ctx, {"color": color, "scheme": kind})) if kind != scheme.SHOWN else {}
        asks = ((PROBE, None), (SHORT, SHORT_WORDS), *([(FLAT, FLAT_WORDS)] if seen.things(name) or first.on() else []))
        for act, lines, short in ((a, x, n) for a in (*three, False) for x, n in asks):
            got = chains(_script(color, lines, act, kind), shots, ctx, [name])
            if len(got) >= len(TEMPOS) / 2:
                break
        else:
            continue
        names = [Counter(g["chosen"][k]["shot"]["file"]["name"] for g in got).most_common(1)[0][0] for k in range(3)]
        # щелчок — в тех же руках, что открывали; иначе это другое место, и ролик «в куче»
        joined = sum(scheme.joined(kind, g["chosen"][0]["shot"], g["chosen"][2]["shot"]) != "other" for g in got) >= len(TEMPOS) / 2
        st, see = stage(name) if kind == scheme.OPEN else seen.opening(name, kind)["stage"], day_scenes.SEE.get(act, {}) if act else {}
        shown = [age for age, ids in hooks if story._began(_id(shots, name), ids)]
        near = [age for age, ids in hooks if any(where.get(k) == spot(st) for k in ids)]
        same = [s for s in shots if caster.v(s).get("color") == color]
        looks = [see.get(k) or stage(n).get(k) or d for n, k, d in zip(names, ("open", "inside", "shut"), DEFAULT)]
        if kind != scheme.OPEN:
            looks = [st.get(k) or x for k, x in zip(("open", "inside"), looks)] + looks[2:]
        out.append({"id": st["id"], "take": [name], "color": color, "world": world, "place": st["place"], "suits": st.get("suits") or "",
                    "see": looks, **({"scheme": kind} if kind != scheme.OPEN else {}),
                    "act3d": act, "whole": len({seen.base(n) for n in names}) == 1, "joined": joined, "score": round(max(g["score"] for g in got), 2), "words": short,
                    "lone": bool(act) and kind == scheme.OPEN and not shown and not story.closes(got[0]["chosen"][0]["shot"], same),
                    **({"tired": first.dull(st["id"]) and bool((getattr(ctx, "story", None) or {}).get("tired"))} if first.on() else {}),
                    "age": min(shown, default=None), "new": seen.auto(name) and not shown,
                    "rest": any(age <= scheme.rest_days(FRESH_DAYS) for age in shown) or any(age <= PLACE_DAYS for age in near)})
    return sorted(out, key=lambda x: (x["rest"], not x["joined"], -x["score"], x["id"]))


def awake(shots: list[dict], days: list[dict] | None = None, day: dt.date | None = None) -> list[dict]:
    """Сцены дня, которые уже отдохнули (planner/scheme.awake). В режиме первой секунды не годится ни одна — этот день собираем по
    старым правилам: без ролика хуже."""
    found = scheme.awake(ready(shots, days, day))
    if not found and first.on():
        first.retreat("ни в одной сцене дня чехол не открывают с первого кадра")
        found = scheme.awake(ready(shots, days, day))
    return found


def room(x: dict, shots: list[dict]) -> tuple[int, int, int] | None:
    """Что ещё встаёт под каждую строку этой сцены, вместе и так, чтобы закрывали те же руки: слов в вопросе, знаков во
    «внутри» и в развязке (ROW — только одна строка экрана). 23.12: сценарист писал длиннее, чем держит снятое, и все его
    сценарии на 27.12 выбыли («нет кадров»). None — сцена не держит и самых коротких."""
    ok = lambda n: fits({**_script(x["color"], [t[k][1] for t, k in zip(TRY, n)], x.get("act3d") or False, x.get("scheme") or scheme.OPEN),
                         "take": x.get("take")}, shots) is None   # noqa: E731
    n = next((k for k in ([1, 0, 0], [0, 0, 0]) if ok(k)), None)
    if n is None:
        return None
    for i in (1, 2, 0, 0):                                            # сначала место ответу и развязке, потом вопросу
        more = [*n[:i], n[i] + 1, *n[i + 1:]]
        n = more if more[i] < len(TRY[i]) and ok(more) else n
    return tuple(t[k][0] for t, k in zip(TRY, n))


def rows(text: str) -> int:
    """Сколько строк экрана займёт надпись: « / » — свой перенос, длинная часть переносится сама (92 px, WIDE знаков в строке)."""
    n = 0
    for part in str(text or "").split("/"):
        n, x = n + 1, 0
        for w in part.split():
            if x and x + 1 + len(w) > WIDE:
                n, x = n + 1, 0
            x += len(w) + (x > 0)
    return n


def one_row(text: str) -> bool:
    """Встаёт одной строкой обычного размера — по настоящей ширине букв: «Spot the difference.» длиннее WIDE, но помещается."""
    got = typeset.split(text)
    return bool(got) and "/" not in got[1]


def over(limits: tuple[int, int, int] | None, hook: str, *ends: str) -> int:
    """Сколько из трёх строк длиннее, чем держит сцена (room); вопрос в FLAT_WORDS слова — ещё и одной строкой."""
    if not limits:
        return 0
    tall = not one_row(hook) if limits[0] <= FLAT_WORDS else rows(hook) > 2
    return (len(hook.replace("/", " ").split()) > limits[0] or tall) + sum(rows(t) > (n > ROW) + 1 for t, n in zip(ends, limits[1:]))


def fresh(found: list[dict]) -> list[dict]:
    """Из сцен дня — лучшие по смыслу, пока есть из чего выбрать: сначала новая съёмка владельца, которую ещё не показывали
    (25.12 «Также я буду загружать свои новые ролики»); в день 3D-середины — дубль без своего конца, иначе не отдыхают и
    закрывают чехол те же руки. Отдыхают все — та, что была раньше других."""
    for ok in (lambda x: x.get("new") and x["joined"] and not x["rest"], lambda x: x.get("lone"), lambda x: not x["rest"] and x["joined"], lambda x: not x["rest"]):
        if any(ok(x) for x in found):
            return [x for x in found if ok(x)]
    ago = lambda x: scheme.rest_days(FRESH_DAYS) + 1 if x.get("age") is None else x["age"]                                  # noqa: E731
    return [x for x in found if ago(x) == max(map(ago, found))]


DEFAULT = ("a hand opens the case, two condoms come into view", "the case is open, two condoms under the strap",
           "the case is shut")


def _id(shots: list[dict], name: str) -> str | None:
    return next((s["file"]["id"] for s in shots if s["file"]["name"] == name), None)


def fits(script: dict, shots: list[dict]) -> str | None:
    """Соберётся ли этот сценарий своими кадрами и текстами (утром трек выбирают по темпу — хватит половины темпов):
    каждой строке есть место и время, а чехол закрывают те же руки, что открыли, — или 3D, если строки написаны под него.
    → причина или None."""
    got = chains({**script, "act3d": script.get("act3d") or False}, shots, context(shots), script.get("take"))
    if sum(not g["elsewhere"] for g in got) >= len(TEMPOS) / 2:
        return None
    lines = " → ".join(f"«{b['on_screen']}»" for b in script["beats"] if b.get("on_screen"))
    return (f"нет кадров: {('сцена ' + script['scene']) if script.get('scene') else RU.get(script.get('color'), '?') + ' чехол'} "
            + ("закрывается в другом месте" if len(got) >= len(TEMPOS) / 2 else "не собирается") + f" с {lines}")


def wanted(found: list[dict]) -> list[str]:
    """Что снять: сцен этого цвета мало, и ролики повторяют места. В режиме первой секунды — список из брифа владельца."""
    if first.on():
        return first.shoot()
    out = []
    for color, ru in RU.items():
        n = sum(x["color"] == color for x in found)
        if n < FEW:
            out.append(f"{ru} чехол: сцен, где одним дублем видно «закрыт → открыли, внутри два → закрыли», {n} — снять новое место (бар, "
                       "такси, спальня, спортзал): 8–10 с без остановки, чехол крупно, сверху место для надписи")
    return out


def places(found: list[dict], formats: dict, blocked=()) -> list[tuple[str, str, str]]:
    """Сцены → что можно взять завтра, в прежнем виде (формат, цвет, мир)."""
    from agents import formats as fm
    return [(f, x["color"], x["world"]) for f, d in formats.items() if f not in blocked and d.get("writer", True)
            for x in found if x["world"] in fm.worlds_of(d)]


def plain(allowed: list[tuple], world_en: dict) -> list[dict]:
    """Дубли глазами не просмотрены: «сцены» из разрешённых цветов и миров — без дубля и подробностей."""
    return [{"id": f"{c}_{w}", "take": None, "color": c, "world": w, "place": world_en.get(w, w), "suits": "", "see": list(DEFAULT),
             "act3d": False, "lone": False, "whole": False, "joined": True, "score": 0.0, "rest": False, "words": None} for c, w in dict.fromkeys((a[1], a[2]) for a in allowed)]
