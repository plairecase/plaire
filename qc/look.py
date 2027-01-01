"""Новый дубль система смотрит сама (владелец 25.12: «Также я буду загружать свои новые ролики»).

Главной сценой ролика дубль становится, только когда описан по кадрам: где чехол закрыт, где его открывают, где видно два
презерватива, где щёлкнул магнит, что вокруг (qc/seen). База до 25.12 просмотрена глазами (seen.json), а новую съёмку описать
было бы некому — она лежала бы без дела. Её описывает Sonnet, та же модель, что проверяет готовые ролики, в два вопроса:

1. весь дубль по порядку, 4 кадра в секунду: состояние чехла и его рамка на каждом кадре, место, руки, что происходит; лица,
   чужие марки, готовый монтаж с надписями — такое в ролик не берём;
2. куски, где створка движется, — 12 кадров в секунду: точные моменты и проверка первого ответа (модель его не видит);
   крупные кадры открытого чехла: лежат ли в нём презервативы, читается ли чужая марка.

Durex на упаковке и логотип машины — не чужая марка: владелец 26.12 «Ничего страшного если есть логотип дюрекса. Также если
есть логотип машины».

Планы, путь чехла и момент щелчка (по звуку самого дубля) считает код. Ответы не сошлись или чехол пустой — главной сценой
дубль не станет, остаётся вспомогательным, как раньше. «Одно место пустое» — только пометка в отчёте: на экзаменах 25 и
26.12 модель так отвечала про полный чехол, и хороший дубль пропадал. Лист кадров с метками, чтобы проверить глазами, —
_autoedit_state/peek/look_<имя>.jpg. Описание лежит в индексе на Диске (поле look), монтажу его отдаёт seen.learn; seen.json,
просмотренное глазами, главнее.

Новые дубли описывает analyze.index: вечером перед сценарием и утром перед сборкой. Экзамен — модели дают дубли,
просмотренные глазами, и сравнивают; в монтаж ответ не идёт:

    python -m qc.look --check IMG_8801.MOV,IMG_1955.mov
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from agents import llm                         # noqa: E402
from qc import inside, seen                    # noqa: E402

VERSION = 1
FPS, FAST = 4.0, 12.0             # кадров в секунду: весь дубль; куски, где створка движется
SIDE, BIG = 512, 960              # высота кадра для модели: обычного, крупного
MOST = 100                        # кадров в одном вопросе
LONG = 50.0                       # с: дальше дубль не смотрим
NEAR = 0.3                        # с: запас куска вокруг движения створки
LATE = (0.5, 0.65, 0.8, 1.0)      # с: магнит щёлкает и позже, чем створка легла на вид, — пока её прижимает рука (экзамены: +0,19…+0,43)
FAINT = 8.0                       # во столько раз громче найденного — значит, найденное было шорохом, а щелчок — это (click)
SPARE = 3                         # % высоты: рамка модели гуляет на 2–6 % (тот же экзамен)
NEED, SMOOTH = 6.9, 48.0          # с: столько дубля идёт история — хук, «внутри» и щелчок по четыре доли при 104 ударах; к/с: с
#                                   них кусок можно пустить вдвое медленнее, ролику 30 к/с хватает настоящих кадров
LOOK = 1.0                        # с: столько закрытый чехол виден после щелчка, чтобы его разглядели (planner/story.AFTER_S — 0,8)
CALM = (0.2, 0.34)                # доля высоты: ровное поле сверху, под которым надпись помещается, но край его ей мешает
TRIES = 3                         # столько запусков пробуем, если модель не ответила
EST = 0.12                        # $: больше один дубль не стоит — столько должно оставаться до вопроса
STATE = {"none": "n", "closed": "c", "moving": "o", "inside": "i", "empty": "e"}
WORLDS = ("gloves", "studio_paper", "street_hands", "packaging", "lifestyle_other")
SETTINGS = ("studio", "street", "indoor_lifestyle", "hands", "pocket_bag", "packaging", "other")

SYSTEM = """You watch raw footage for Plaire. Plaire sells one product: a slim eco-leather case for two condoms. Closed, it \
looks like a small square wallet (about 8 x 8 cm), cognac brown or black, with the word PLAIRE on it. A flap with a hidden \
magnet covers the front. Inside, two condom packets (foil of any colour) lie side by side under a strap or behind round windows.

An editor cuts the take by your answer without watching it. Be exact. Never guess: what you can't see isn't there.

The state of the case in a frame:
- none: the case isn't in the picture, or only a sliver of it;
- closed: the case is shut, the flap lies flat (seen from the front, the back or the edge);
- moving: the flap is on its way up or down and no packet can be seen in the case yet, or any more;
- inside: the case is open and at least one condom packet in it can be clearly seen;
- empty: the case is open, but no packet can be seen in it: fingers cover it, a bad angle, blur, or nothing is there."""

OVERVIEW = """These are {n} frames of ONE take in order, {fps:g} per second. Look through all of them first, then answer. The thin \
lines with the numbers 10 to 90 are a ruler drawn over every frame, in percent of its height and width; they are not in the footage.

frames: one entry for every frame k = 0 … {last}:
- state, as defined above;
- box: [left, top, right, bottom] of the whole case with its open flap, read off the ruler in this very frame; \
[0, 0, 0, 0] for none.

About the take:
- color: the case that is held or opened: cognac, black, or none (no Plaire case at all). second_case: a case of the other \
colour is in the picture too.
- edited: true if this isn't raw footage: captions, stickers, a watermark or other graphics over the picture, scenes already \
cut together.
- faces: stretches where a person's face can be recognised, as frame numbers.
- rivals: stretches where the name of a condom maker other than Durex can be read, on a packet or a box, as frame numbers. \
Durex is fine and doesn't count.
- labels: stretches where the name of another brand is so big and sharp that a viewer reads it at once: a bottle label, a \
poster, a printed shopping bag. The badge or name of a car doesn't count, however big it is. A small logo on a watch, a key, a \
perfume or a handbag doesn't count.
- world: gloves (white gloves, plain backdrop) | studio_paper (the case lies on plain paper, no hands) | street_hands (bare \
hands outdoors) | packaging (the box is the subject) | lifestyle_other (indoors, table, bag, pocket, car, bar, evening).
- setting: studio | street | indoor_lifestyle | hands (close-up in hands) | pocket_bag (into or out of a pocket or a bag) | \
packaging | other.
- hands: none | bare | gloves.
- alive: true if anything but the hands and the case moves in the picture, near or far: people, cars, water, smoke, \
leaves, a screen.
- hands_look: the hands in at most 8 words: nails, rings, bracelets, sleeves, gloves; "" if there are none.
- like: the id of a place from this list, only if this is surely the very same spot: the same table, the same room, the \
same view. A similar one is "new".
{known}
- same_hands: true if like isn't "new" and these are surely the hands described there.
- score: 0-10, how good the take is as the main shot of a video: sharp, steady, the case large and well lit.

And words for the person who writes the captions, in plain English, only what is really in the picture, at most 16 words \
each. Say "hands" or "a hand", never whose: no woman, man, she, his. No brands, no praise, nothing about sound.
- id: one or two words for the place, like "bar" or "car_seat".
- place: what is around the case.
- open: what the hands do when the case opens ("" if it doesn't open in this take).
- inside: what is seen while it is open ("" if it isn't).
- shut: what happens when it shuts ("" if it doesn't shut).
- suits: two or three everyday topics or moods this picture suits. Not dating, not secrets.
- scene: the whole take in one sentence.

Two examples of the words:
place "a sunny city view: a stone railing, a big fountain, blue sky"; open "two hands with leather bracelets open the \
cognac case above the railing"; inside "the case is held open, two condoms under the strap"; shut "the case is shut and its \
logo turns to the camera"; suits "a compliment from a stranger, sightseeing, a good-looking thing in good light".
place "a white table where a watch, a car key, a corkscrew and a gold perfume lie in a row"; open "hands hold the black case \
above these things and open it"; inside "a finger touches the condom under the strap"; shut "the case is shut and held next \
to the watch and the car key"; suits "getting ready to go out, the things that leave the house with you"."""

MOMENTS = """{n} frames of one take. They come in {m} pieces of real time, 12 frames per second: moments when the flap may \
move. frames: the state of the case in every frame k = 0 … {last}, as defined above. Compare neighbours: "closed" ends with \
the first frame where the flap has left the case and begins with the first frame where it lies flat again."""
OPENED = """Then {b} larger pictures of the open case. big: for every picture b = 0 … {lastb}:
- holds: "filled" if foil packets lie in the case. They overlap, hide behind each other and under the strap, so one packet \
in plain sight is "filled" too, and so is one in shadow or pushed aside by a finger; "half" only if you see both places and one \
of them is bare lining; "empty" if there is no packet;
- reads: any name or logo that can really be read on the packets or around, letter for letter, except PLAIRE, Durex and the \
badge of a car; "" if none."""


def _obj(**p) -> dict:
    return {"type": "object", "properties": p, "required": list(p), "additionalProperties": False}


def _list(x: dict) -> dict:
    return {"type": "array", "items": x}


_INT, _TXT, _YES = {"type": "integer"}, {"type": "string"}, {"type": "boolean"}
_enum = lambda *v: {"type": "string", "enum": list(v)}                                                    # noqa: E731
_PART = _list(_obj(**{"from": _INT, "to": _INT}))
ABOUT = _obj(frames=_list(_obj(k=_INT, state=_enum(*STATE), box=_list(_INT))), color=_enum("cognac", "black", "none"),
             second_case=_YES, edited=_YES, faces=_PART, rivals=_PART, labels=_PART, world=_enum(*WORLDS), setting=_enum(*SETTINGS),
             hands=_enum("none", "bare", "gloves"), alive=_YES, hands_look=_TXT, like=_TXT, same_hands=_YES, score=_INT, id=_TXT, place=_TXT, open=_TXT, inside=_TXT, shut=_TXT,
             suits=_TXT, scene=_TXT)
CLOSE = _obj(frames=_list(_obj(k=_INT, state=_enum(*STATE))), big=_list(_obj(b=_INT, holds=_enum("filled", "half", "empty"), reads=_TXT)))


def settings(cfg: dict) -> dict:
    """config.index.look: enabled; max_usd_run / max_usd_month — на описания; keep_usd_day — столько из дневного лимита
    остаётся ролику дня; skip — старые дубли без открытия, просмотрены и описания не требуют."""
    return {"enabled": False, "max_usd_run": 0.35, "max_usd_month": 2.5, "keep_usd_day": 0.15, "effort": "low", "skip": [],
            **((cfg.get("index") or {}).get("look") or {})}


# ------------------------------------------------------------------ кадры
def frames(src, a: float, b: float, fps: float, probe: dict, side: int = SIDE) -> list:
    """Кадры дубля [a, b] целиком (BGR, высота side); кадр i — момент a + (i + 0.5) / fps."""
    import numpy as np
    from covers.select_frame import _tm
    w, h = max(2, int(round(side * float(probe["width"]) / float(probe["height"]) / 2)) * 2), side
    for tm in ([_tm(True).rstrip(","), ""] if probe.get("hdr") else [""]):
        vf = ",".join(x for x in (f"fps={fps:g}", f"scale={w}:{h}:flags=area", tm) if x)
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-i", str(src), "-t", f"{b - a:.3f}", "-vf", vf,
                            "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, timeout=600)
        n = len(r.stdout) // (w * h * 3)
        if r.returncode == 0 and n:
            arr = np.frombuffer(r.stdout[:n * w * h * 3], np.uint8).reshape(n, h, w, 3)
            return [arr[i] for i in range(n)]
    return []


def ruler(fr):
    """Линейка на кадре: линии через каждые 10 % высоты и ширины, с числами у края. По ней рамка чехла читается, а не
    прикидывается: на экзамене 25.12 без линейки верх чехла уходил до 12 % высоты кадра."""
    import cv2
    h, w = fr.shape[:2]
    over = fr.copy()
    for k in range(1, 10):
        cv2.line(over, (0, h * k // 10), (w, h * k // 10), (255, 255, 0), 1)
        cv2.line(over, (w * k // 10, 0), (w * k // 10, h), (255, 255, 0), 1)
    out = cv2.addWeighted(over, 0.35, fr, 0.65, 0)
    for k in range(1, 10):
        for at in ((1, h * k // 10 - 2), (w * k // 10 + 1, 9)):
            for tone, thick in (((0, 0, 0), 2), ((255, 255, 0), 1)):
                cv2.putText(out, f"{k}0", at, cv2.FONT_HERSHEY_SIMPLEX, 0.32, tone, thick, cv2.LINE_AA)
    return out


def _pic(label: str, fr) -> list[dict]:
    import cv2
    data = base64.standard_b64encode(cv2.imencode(".jpg", fr, [cv2.IMWRITE_JPEG_QUALITY, 82])[1].tobytes()).decode()
    return [{"type": "text", "text": label},
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": data}}]


def ask(client, spend: llm.Spend, cfg: dict, content: list[dict], schema: dict) -> dict:
    """Один вопрос модели, которая проверяет готовые ролики (claude.qc_model). Дважды не вышло — AgentFailed."""
    model, why = cfg["claude"].get("qc_model") or cfg["claude"]["model"], "нет ответа"
    for _ in range(2):
        try:
            r = client.beta.messages.create(
                model=model, max_tokens=12000, system=SYSTEM, messages=[{"role": "user", "content": content}],
                output_config={"effort": settings(cfg)["effort"], "format": {"type": "json_schema", "schema": schema}},
                betas=["server-side-fallback-2026-07-01"], fallbacks="default", timeout=300.0)
        except Exception as e:                           # noqa: BLE001 — сеть, лимит запросов: попробует следующий запуск
            raise llm.AgentFailed(f"API Claude не ответил: {type(e).__name__}: {str(e)[:160]}") from e
        spend.add("look", model, llm.usage_of(r), "direct")
        if r.stop_reason in ("refusal", "max_tokens"):
            why = {"refusal": "модель отказалась", "max_tokens": "ответ обрезан"}[r.stop_reason]
            continue
        try:
            return json.loads(llm.text_of(r))
        except ValueError:
            why = "ответ не по схеме"
    raise llm.AgentFailed(why)


# ------------------------------------------------------------------ ответы → разметка
def letters(rows: list[dict], n: int, key: str = "k") -> str | None:
    """Состояния кадров 0…n−1 буквами qc/inside.CODE; пропущено больше 5 % — None, пропуск — как у соседа."""
    by = {int(r[key]): STATE.get(r["state"], "n") for r in rows}
    got = [by.get(i) for i in range(n)]
    if not n or sum(x is None for x in got) > 0.05 * n:
        return None
    return "".join(x or next((got[j] for d in range(1, n) for j in (i - d, i + d) if 0 <= j < n and got[j]), "n")
                   for i, x in enumerate(got))


def clean(st: str) -> str:
    """Одиночный кадр не как оба соседа — ошибка ответа, а не событие."""
    s = list(st)
    for i in range(1, len(s) - 1):
        if s[i - 1] == s[i + 1] != s[i]:
            s[i] = s[i - 1]
    return "".join(s)


def spans(pts: list[tuple[float, str]], end: float) -> list[list]:
    """Кадры (секунда, буква) по порядку → [[с, по, буква]]: граница — посередине между кадрами."""
    out: list[list] = []
    for i, (t, c) in enumerate(pts):
        if out and out[-1][2] == c:
            continue
        a = round((pts[i - 1][0] + t) / 2, 3) if out else 0.0
        if out:
            out[-1][1] = a
        out.append([a, round(end, 3), c])
    return out


def windows(pts: list[tuple[float, str]], end: float) -> list[list[float]]:
    """Куски вокруг каждой смены состояния чехла (появился в кадре, ушёл из него — не в счёт)."""
    out: list[list[float]] = []
    for (t, c), (u, d) in zip(pts, pts[1:]):
        if c == d or "n" in (c, d):
            continue
        a, b = max(0.0, t - NEAR), min(end, u + NEAR)
        if out and a <= out[-1][1] + 0.1:
            out[-1][1] = b
        else:
            out.append([a, b])
    return out


def differ(slow: list[tuple[float, str]], fast: list[tuple[float, str]]) -> tuple[int, int]:
    """Где первый ответ говорит «закрыт», а второй «открыт», или наоборот: (сколько таких кадров, сколько сравнили).
    Переходные кадры не в счёт: на них сходиться незачем."""
    firm = {"c": 0, "i": 1, "e": 1}
    bad = n = 0
    for t, c in slow:
        u, d = min(fast, key=lambda x: abs(x[0] - t), default=(1e9, "n"))
        if abs(u - t) <= 0.6 / FAST and c in firm and d in firm:
            n, bad = n + 1, bad + (firm[c] != firm[d])
    return bad, n


def agreed(every: list[tuple[float, str]], slow: list[tuple[float, str]]) -> list[tuple[float, str]]:
    """«Закрыт» — только если так ответили оба раза, иначе — как в первом ответе. Экзамен 26.12, терраса, 7,9–8,8 с: пальцы
    легли на окошко, частые кадры назвали открытый чехол закрытым, и щелчок пришёлся бы на открытый."""
    out, i = list(every), 0
    while i < len(out):
        j = i
        while j + 1 < len(out) and out[j + 1][1] == out[i][1]:
            j += 1
        if out[i][1] == "c":
            first = [c for t, c in slow if out[i][0] - 0.5 / FAST <= t <= out[j][0] + 0.5 / FAST]
            if first and "c" not in first:
                out[i:j + 1] = [(t, max(first, key=first.count)) for t, _ in out[i:j + 1]]
        i = j + 1
    return out


def click(src: Path, t: float) -> float:
    """Щелчок магнита у закрытия, которое видно в момент t; не слышно — сам t. Сначала ищем рядом и только потом дальше:
    через полсекунды после щелчка бывает стук погромче (экзамен 26.12, IMG_1955: магнит 5,10 с, стук 5,56 с, вдвое громче).
    Но рядом бывает и шорох створки, а сам щелчок дальше и громче на порядки (27.12, IMG_2081: шорох 4,10 с, щелчок 4,73 с,
    в сто раз громче; так далеко — только вместо найденного рядом, иначе за щелчок сошёл бы стук по столу)."""
    from audio import live_click
    got = None
    for late in LATE:
        x = live_click.find(src, t - live_click.NEAR, t + late)
        if x is None or x == got or (got is None and late == LATE[-1]):
            continue
        if got is None or live_click.loud(src, x) > FAINT * live_click.loud(src, got):
            got = x
    return round(t, 3) if got is None else got


def landed(sp: list[list], shut: list[tuple[float, float]]) -> list[list]:
    """Магнит слышно заметно позже, чем модель увидела «закрыт», — створка ещё ложилась: до щелчка чехол закрывают.
    shut — [(закрыт на вид, щелчок)]. 27.12: «закрыт» с 3,99 с, а створка легла в 4,7 — строка под щелчок встала бы раньше."""
    out = [list(x) for x in sp]
    for seen_at, real in shut:
        k = next((i for i, (a, b, c) in enumerate(out) if c == "c" and a == seen_at), None)
        if k and out[k - 1][2] == "o" and LATE[0] < real - seen_at < out[k][1] - seen_at:
            out[k - 1][1] = out[k][0] = round(real - 0.04, 3)
    return out


def easier(sp: list[list], fps: float | None) -> list[dict]:
    """Телефоном снимают и по 6 с (владелец, 26.12): на всю историю такого дубля не хватает, и середина уходила в студию.
    Снято на 50–60 к/с — «внутри» идёт вдвое медленнее своими же кадрами, раскрытие и щелчок — как были; закрытый чехол
    убрали быстрее, чем зритель его разглядит (LOOK), — вдвое медленнее и он. → куски slow для qc/seen; [] — дубль и так
    длинный, снят на 30 к/с или в нём нет открытия и закрытия подряд."""
    x = next((q for q in turns(sp) if q["c0"] is not None and q["on"] is not None and q["shut"] is not None), None)
    if not x or float(fps or 0) < SMOOTH:
        return []
    out, end = [], min(x["c1"], x["shut"] + CLOSED)
    a, b = x["shut"] + 0.05, min(end, x["shut"] + 0.05 + LOOK)
    if end - x["shut"] < LOOK and b - a >= 0.2:
        out.append((a, b))
    have = end + sum(q - p for p, q in out) - max(x["c0"], x["go"] - 0.6)          # вдвое медленнее — кусок добавляет столько, сколько длится сам
    a, b = x["on"], min(x["off"], x["on"] + NEED - have)
    if b - a >= 0.4:
        out.append((a, b))
    return [{"from": round(a, 3), "to": round(b, 3), "speed": 0.5} for a, b in sorted(out)]


def calm(pics: list) -> float | None:
    """Где кончается ровное поле наверху кадра (стена, небо), доля высоты: на краю монитора или полки надпись рвалась бы между
    светлым и тёмным, поэтому ей лучше стоять выше (seen.things). None — ровного поля нет, или оно до самого чехла."""
    import cv2
    import numpy as np
    ends = []
    for fr in pics[::max(1, len(pics) // 12)]:
        g = cv2.GaussianBlur(cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY), (5, 5), 0).astype(float)
        h, w = g.shape
        g, k = g[:, round(0.11 * w):round(0.89 * w)], max(2, round(0.02 * h))
        rows = range(round(0.12 * h), round(0.45 * h))
        ends.append(next((r / h for r in rows if (np.abs(g[r] - g[r - k]) > 28).mean() > 0.12), 1.0))
    end = float(np.percentile(ends, 10)) if ends else 1.0
    return round(end - 0.003, 3) if CALM[0] <= end <= CALM[1] else None


def without(sp: list[list], bad: list[tuple[float, float]]) -> list[list]:
    """Разметка, в которой запрещённых кусков (лицо, чужая марка) как будто нет в кадре: планы режутся мимо них."""
    out = []
    for a, b, c in sp:
        at = a
        for x, y in sorted(bad):
            x, y = max(x, at), min(y, b)
            if x < y:
                out += [[at, x, c]] * (x > at) + [[x, y, "n"]]
                at = y
        out += [[at, b, c]] * (at < b)
    return out


def turns(sp: list[list]) -> list[dict]:
    """Каждый раз, когда чехол открыт: {"c0" — с какой секунды был закрыт перед этим, "go" — створка пошла, "on"–"off" — где
    видно внутри ≥ 1 с подряд, "back" — последний такой кусок, "shut" — легла, "c1" — до какой секунды закрыт}. Нет — None."""
    out, i = [], 0
    while i < len(sp):
        if sp[i][2] not in "oie":
            i += 1
            continue
        j = i
        while j + 1 < len(sp) and sp[j + 1][2] in "oie":
            j += 1
        see = [(a, b) for a, b, c in sp[i:j + 1] if c == "i" and b - a >= inside.MIN_RUN]
        if any(c != "o" for _, _, c in sp[i:j + 1]):
            p, q = sp[i - 1] if i else None, sp[j + 1] if j + 1 < len(sp) else None
            out.append({"c0": p[0] if p and p[2] == "c" else None, "go": sp[i][0], "on": see[0][0] if see else None,
                        "off": see[0][1] if see else None, "back": see[-1] if see else None,
                        "shut": q[0] if q and q[2] == "c" else None, "c1": q[1] if q and q[2] == "c" else None})
        i = j + 1
    return out


BEFORE, AFTER = 1.2, 2.4          # план «открывают»: столько до створки и столько после того, как стало видно внутри
CLOSED = 3.4                      # план «закрывают»: столько после щелчка
REST, STILL = 0.5, 4.5            # план «закрыт»: через столько после щелчка и не длиннее
GONE = 0.3                        # чехол уже в сумке: столько ещё видно, как рука его отпустила


def cuts(sp: list[list], bad=()) -> list[dict]:
    """Планы по действиям, как их режут глазами: открывают и видно два; видно два и закрывают; закрытый чехол. Закрыли и сразу
    убрали в сумку или в карман — план кончается чуть позже: видно, что чехол уже там. bad — запрещённые куски."""
    out = []
    gone = {a for a, _, c in sp if c == "n" and not any(p < a + GONE and a < q for p, q in bad)}
    for x in turns(sp):
        if x["c0"] is not None and x["on"] is not None and x["on"] - x["c0"] >= inside.OPEN_LEAD + 0.05:
            out.append((max(x["c0"], x["go"] - BEFORE), min(x["off"], x["on"] + AFTER)))
        if x["shut"] is not None:
            a = x["back"][0] + 0.1 if x["back"] else x["go"]
            tail = GONE if x["c1"] in gone and x["c1"] - x["shut"] <= seen.AWAY_S else 0.0
            out.append((max(a, x["shut"] - 4.5), min(x["c1"] + tail, x["shut"] + CLOSED)))
            out.append((x["shut"] + REST, min(x["c1"], x["shut"] + REST + STILL)))
    last = [x["shut"] for x in turns(sp)]
    for a, b, c in sp:                                                 # закрытый чехол до открытия и в дублях, где его не открывают
        if c == "c" and a not in last and b - a >= 1.5:
            out += [(a + k * STILL, min(b, a + (k + 1) * STILL)) for k in range(int((b - a) // STILL) + 1)]
    return [{"start": round(a, 2), "end": round(b, 2)} for a, b in sorted(set(out)) if b - a >= 1.2]


def backwards(sp: list[list], st: dict, scene: str) -> dict | None:
    """Кусок, который пойдёт задом наперёд (приём владельца 21.12: «сделай reverse и будет самое то»): чехол в дубле только
    открывают — задом наперёд его закрывают, и наоборот. Только когда вокруг ничего не движется: люди и машины спиной
    вперёд выдают приём сразу. None — в дубле есть и то и другое."""
    xs = turns(sp)
    up = next((x for x in xs if x["c0"] is not None and x["on"] is not None and x["go"] - x["c0"] >= 0.8), None)
    down = next((x for x in xs if x["shut"] is not None and x["back"] and x["c1"] - x["shut"] >= inside.OPEN_LEAD + 0.05), None)
    base = {k: st[k] for k in ("id", "place", "inside", "suits") if k in st}
    if up and not any(x["shut"] is not None for x in xs):
        a, b = max(up["c0"], up["go"] - 2.2), min(up["off"], up["on"] + 2.2)
        return {"from": round(a, 2), "to": round(b, 2), "shut": [round(up["go"], 3)], "scene": f"{scene} (played backwards: the case is shut)",
                "stage": {**base, "shut": "the flap goes down and the case is shut in the hands"}}
    if down and not any(x["c0"] is not None and x["on"] is not None for x in xs):
        a, b = max(down["back"][0] + 0.05, down["shut"] - 4.0), min(down["c1"], down["shut"] + BEFORE)
        return {"from": round(a, 2), "to": round(b, 2), "shut": [], "scene": f"{scene} (played backwards: the case is opened)",
                "stage": {**base, "open": "hands open the case"}}
    return None


def path(pts: list[tuple[float, str, list[int]]], end: float) -> list[list]:
    """Верх и низ чехла каждые 0,5 с, % высоты кадра: самые дальние за четверть секунды вокруг и запас SPARE — надпись встаёт
    мимо чехла."""
    out = []
    for k in range(int(end / 0.5) + 1):
        near = [b for t, c, b in pts if abs(t - k * 0.5) <= 0.26 and c != "n" and len(b) == 4 and b[3] > b[1]]
        if near:
            out.append([k * 0.5, max(0, min(b[1] for b in near) - SPARE), min(100, max(b[3] for b in near) + SPARE)])
    return out


def around(pts: list, a: float, b: float) -> list[float] | None:
    """Рамка чехла за кусок [a, b]: [x, y, ширина, высота] в долях кадра — середина по кадрам, один промах её не сдвинет."""
    from statistics import median
    bs = [x for t, c, x in pts if a <= t <= b and c != "n" and len(x) == 4 and x[2] > x[0] and x[3] > x[1]]
    if not bs:
        return None
    x0, y0, x1, y1 = (min(100, max(0, median(z))) / 100 for z in zip(*bs))
    return [round(x0, 3), round(y0, 3), round(x1 - x0, 3), round(y1 - y0, 3)]


def ours(text: str) -> bool:
    """Прочитанное на кадре — наша надпись или обрывок, который ничего не называет."""
    t = re.sub(r"[^a-z]", "", str(text).lower())
    return len(t) < 3 or t in "plaire" or "plair" in t or "laire" in t


CARS = frozenset("""acura alfa amg aston audi bentley benz bmw bugatti byd cadillac chevrolet citroen cooper cupra dacia dodge ferrari
fiat ford honda hyundai infiniti jaguar jeep kia lamborghini lexus lincoln lucid maserati mazda mclaren mercedes mitsubishi nissan opel
peugeot polestar porsche renault rivian rover royce skoda subaru suzuki tesla toyota volkswagen volvo vw""".split())


def fine(text: str) -> bool:
    """Прочитанное на кадре ролику не мешает: наша надпись, Durex на упаковке (целиком или обрывком), машина (владелец 26.12).
    Вопрос просит их не называть, но модель забывает — а из-за одного слова ушёл бы весь миг, когда чехол открыт."""
    words = re.findall(r"[a-z]+", str(text).lower())
    t = "".join(words)
    return ours(text) or t in "durex" or "durex" in t or not CARS.isdisjoint(words)


_ONE = r"\b(?:an?|the) (?:[a-z-]+ )?(?:woman|man|girl|guy|lady|boy|person|model)"
PLAIN = ((_ONE + r"'s\b", "the"), (_ONE + r"\b", "someone"), (r"\b(?:she|he)\b", "someone"), (r"\b(?:her|his)\b", "the"),
         (r"(?<!eco-)\bleather (?=case|wallet|flap|square|cover|goods|accessor)", "eco-leather "))
OFF = re.compile(r"\b(?:dat(?:e|es|ing)|secrets?|romance|romantic|sex|park)\b", re.I)        # темы, которые владелец убрал


def plain(text, most: int = 140) -> str:
    """Описание словами сценариста: ни «она», ни «он» — в кадре руки; кожа — эко."""
    t = re.sub(r"\s+", " ", str(text or "")).strip(" .\"")
    for a, b in PLAIN:
        t = re.sub(a, b, t, flags=re.I)
    return t[:most]


def words(ans: dict, sp: list[list], known: dict[str, dict]) -> dict:
    """Сцена словами для сценариста; spot — место, которое зритель уже видел: по нему сцены отдыхают (agents/scenes)."""
    name = re.sub(r"[^a-z]+", "_", str(ans.get("id") or "").lower()).strip("_")[:24] or "new"
    slug, n = name, 2
    while slug in known:
        slug, n = f"{name}_{chr(95 + n)}", n + 1                       # bar, bar_a, bar_b: без цифр, имя видит сценарист
    x, same = turns(sp), known.get(str(ans.get("like") or "")) or {}
    st = {"id": slug, "place": plain(ans.get("place")), "spot": same.get("spot"),
          "suits": ", ".join(p for p in (q.strip() for q in plain(ans.get("suits")).split(",")) if p and not OFF.search(p))}
    if any(q["c0"] is not None and q["on"] is not None for q in x):
        st["open"] = plain(ans.get("open"))
    if any(q["on"] is not None for q in x):
        st["inside"] = plain(ans.get("inside"))
    if any(q["shut"] is not None for q in x):
        st["shut"] = plain(ans.get("shut"))
    return {k: v for k, v in st.items() if v}


# ------------------------------------------------------------------ один дубль
HANDS = {"gloves": "white gloves", "nails": "long light nails", "bracelet": "leather bracelets", "flatlay": "bare hands, short nails"}


def places() -> dict[str, dict]:
    """Места, которые уже есть в базе: {id: {"place": описание, "spot": по какому месту отдыхает, "who": чьи руки, "hands":
    как выглядят}}."""
    out = {}
    for x in seen.takes().values():
        st = x.get("stage") or {}
        if st.get("id") and st.get("place"):
            out[st["id"]] = {"place": st["place"], "spot": st.get("spot") or st["place"], "who": x.get("who"),
                             "hands": x.get("hands_look") or HANDS.get(x.get("who"))}
    return out


def whose(ans: dict, known: dict[str, dict], name: str) -> str:
    """Чьи руки: то же место и те же руки — съёмка одна, и открытие одного дубля встанет рядом с щелчком другого
    (planner/story). Иначе дубль сам по себе."""
    k = known.get(str(ans.get("like") or "")) or {}
    return k["who"] if ans.get("same_hands") and k.get("who") and k.get("hands") else f"take:{name}"


def describe(src: Path, f: dict, client, spend: llm.Spend, cfg: dict, known: dict[str, dict] | None = None) -> tuple[dict, dict]:
    """Посмотреть дубль. → (запись look, {"slow": кадры, "pts": метки, "flow": движение} — для листа и карты движения)."""
    pr = f["probe"]
    D = float(pr["duration"])
    end = min(D, LONG)
    fps = min(FPS, MOST / end)
    slow = frames(src, 0.0, end, fps, pr)[:MOST]
    if len(slow) < 4:
        raise llm.AgentFailed("кадры не прочитались")
    known, n = places() if known is None else known, len(slow)
    say = OVERVIEW.format(n=n, fps=round(fps, 1), last=n - 1, known="\n".join(
        f"  {k}: {v['place']}" + (f"; hands: {v['hands']}" if v.get("hands") else "") for k, v in known.items()) or "  (empty)")
    ans = ask(client, spend, cfg, [x for i, fr in enumerate(slow) for x in _pic(f"Frame {i}", ruler(fr))] + [{"type": "text", "text": say}], ABOUT)
    raw = letters(ans["frames"], n)
    if raw is None:
        raise llm.AgentFailed("описаны не все кадры")
    box = {int(r["k"]): [int(v) for v in r["box"]] for r in ans["frames"]}
    st = clean(raw)
    pts = [(round((i + 0.5) / fps, 3), c, box.get(i) or []) for i, c in enumerate(st)]
    pics = {"slow": slow, "pts": pts, "fps": fps, "fast": [], "flow": list(zip([p[0] for p in pts], inside.flow(slow, fps)))}
    base = {"v": VERSION, "at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")}
    if ans["edited"]:
        return {**base, "skip": "это готовый монтаж (надписи, графика или склейки) — нужна сырая съёмка"}, pics
    if ans["color"] == "none" or st.count("n") > 0.9 * n:
        return {**base, "skip": "чехла в кадре нет"}, pics

    # куски с движением створки — ещё раз и чаще; крупные кадры открытого чехла
    win = windows([p[:2] for p in pts], end)
    quick = min(FAST, 80 / max(1e-6, sum(b - a for a, b in win))) if win else FAST
    fast, say = [], []
    for i, (a, b) in enumerate(win):
        got = frames(src, a, b, quick, pr)
        say += [{"type": "text", "text": f"Piece {i + 1}"}, *(x for j, fr in enumerate(got) for x in _pic(f"Frame {len(fast) + j}", fr))]
        fast += [round(a + (j + 0.5) / quick, 3) for j in range(len(got))]
    see = [(a, b) for a, b, c in spans([p[:2] for p in pts], end) if c == "i"]
    at = sorted({round(a + (b - a) * k, 2) for a, b in sorted(see, key=lambda x: x[0] - x[1])[:2] for k in (0.3, 0.7)})
    big = [(t, fr[0]) for t in at if (fr := frames(src, t, min(D, t + 0.3), 10, pr, BIG))]
    holds, reads = [], []
    if fast or big:
        say.append({"type": "text", "text": MOMENTS.format(n=len(fast), m=len(win), last=len(fast) - 1) if fast else "No pieces: frames is []."})
        if big:
            say += [x for i, (_, fr) in enumerate(big) for x in _pic(f"Picture {i}", fr)]
            say.append({"type": "text", "text": OPENED.format(b=len(big), lastb=len(big) - 1)})
        two = ask(client, spend, cfg, say, CLOSE)
        st2 = letters(two["frames"], len(fast)) if fast else ""
        if st2 is None:
            raise llm.AgentFailed("описаны не все быстрые кадры")
        holds = [x["holds"] for x in two["big"]]
        reads = [(big[int(x["b"])][0], x["reads"]) for x in two["big"] if 0 <= int(x["b"]) < len(big) and not fine(x["reads"])]
        fast = list(zip(fast, clean(st2)))
        pics["fast"] = fast
    miss, of = differ([p[:2] for p in pts], fast)
    if miss > max(1, 0.25 * of):
        return {**base, "doubt": f"два ответа не сошлись: чехол то открыт, то закрыт ({miss} из {of} кадров)"}, pics
    every = agreed(sorted([p[:2] for p in pts if not any(a <= p[0] <= b for a, b in win)] + fast), [p[:2] for p in pts])
    if not {"filled", "half"} & set(holds):
        every = [(t, "e" if c == "i" else c) for t, c in every]
    sp = spans(every, end)
    near = lambda r: (max(0.0, (r["from"] - 0.5) / fps), min(end, (r["to"] + 1.5) / fps))                    # noqa: E731
    bad = [near(r) for r in ans["faces"] + ans["rivals"] + ans["labels"]] + [(max(0.0, t - 0.6), t + 0.6) for t, _ in reads]
    bad += [(float(a), float(b)) for a, b in (cfg.get("exclude_ranges") or {}).get(f["name"]) or []]      # запреты владельца
    shut = [(x["shut"], click(src, x["shut"])) for x in turns(sp) if x["shut"] is not None]
    sp = landed(sp, shut)
    show = without(sp, bad)
    look = {"color": ans["color"], "world": ans["world"], "setting": ans["setting"], "hands": ans["hands"],
            "both_colors_in_frame": bool(ans["second_case"]), "hero_score": min(8, max(2, int(ans["score"])))}
    scene = plain(ans["scene"], 240)
    take = {"auto": VERSION, "dur": round(D, 3), "who": whose(ans, known, f["name"]), "hands_look": plain(ans["hands_look"], 80),
            "color": ans["color"], "scene": scene, "stage": words(ans, show, known),
            "spans": sp, "shut": [real for _, real in shut], "path": path(pts, end),
            "cuts": [{**c, "vision": {**look, **({"case_bbox": b} if (b := around(pts, c["start"], c["end"])) else {})}} for c in cuts(show, bad)],
            **({"slow": s} if (s := easier(show, pr.get("fps"))) else {}), **({"fps": round(float(pr["fps"]), 2)} if pr.get("fps") else {}), **({"things": e} if (e := calm(slow)) else {})}
    back = None if ans["alive"] or not take["cuts"] else backwards(show, take["stage"], scene)
    if back:
        take["back"] = {**back, "vision": {**look, **({"case_bbox": b} if (b := around(pts, back["from"], back["to"])) else {})}}
    out = {**base, "take": take, "holds": sorted(set(holds))}
    if bad:
        out["bad"] = [[round(a, 2), round(b, 2)] for a, b in sorted(bad)]
        out["reads"] = sorted({r for _, r in reads})[:4]
    return out, pics


def tell(name: str, look: dict) -> str:
    """Строка отчёта: что увидели и куда дубль годится."""
    if not look.get("take"):
        return f"{name}: {look.get('skip') or look.get('doubt')} — в ролики сам не пойдёт"
    t = look["take"]
    xs = turns(without(t["spans"], [tuple(b) for b in look.get("bad") or []]))
    x = next((q for q in xs if q["on"] is not None), None)
    shut = next((q["shut"] for q in xs if q["shut"] is not None), None)
    two = "видно внутри" if "half" in (h := look.get("holds") or []) and "filled" not in h else "два внутри"
    what = "без открытия — вспомогательный план" if not x else (
        (f"открывают {x['go']:.1f} с, " if x["c0"] is not None else "") + f"{two} {x['on']:.1f}–{x['off']:.1f} с"
        + (f", закрыли {shut:.1f} с" if shut is not None else ", не закрывают"))
    return (f"{name}: {'чёрный' if t.get('color') == 'black' else 'коньячный'}, "
            f"«{t['stage'].get('place', '')}»; {what}; планов {len(t['cuts'])}" + ("; и задом наперёд" if t.get("back") else "")
            + ("; похоже, внутри только один — посмотреть глазами" if x and two != "два внутри" else "")
            + (f"; лицо или чужая марка: {', '.join(f'{a:.1f}–{b:.1f} с' for a, b in look['bad'])}" if look.get("bad") else ""))


def sheet(pics: dict, out: Path) -> Path:
    """Все кадры дубля с буквами и рамками — проверить описание глазами (только на Диск: это съёмка владельца)."""
    import cv2
    import numpy as np
    tone = {"n": (90, 90, 90), "c": (60, 60, 200), "o": (0, 160, 230), "i": (40, 160, 40), "e": (160, 60, 160)}
    cells = []
    for fr, (t, c, b) in zip(pics["slow"], pics["pts"]):
        im = cv2.resize(fr, (round(fr.shape[1] * 256 / fr.shape[0]), 256), interpolation=cv2.INTER_AREA).copy()
        h, w = im.shape[:2]
        if len(b) == 4 and c != "n":
            cv2.rectangle(im, (b[0] * w // 100, b[1] * h // 100), (b[2] * w // 100, b[3] * h // 100), tone[c], 1)
        cv2.rectangle(im, (0, h - 18), (w, h), tone[c], -1)
        cv2.putText(im, f"{t:.2f} {c}", (3, h - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA)
        cells.append(cv2.copyMakeBorder(im, 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=(255, 255, 255)))
    row = 10 if cells[0].shape[1] < 200 else 5
    cells += [np.full_like(cells[0], 255)] * (-len(cells) % row)
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), np.vstack([np.hstack(cells[k:k + row]) for k in range(0, len(cells), row)]), [cv2.IMWRITE_JPEG_QUALITY, 80])
    return out


# ------------------------------------------------------------------ новые дубли индекса
def _sig(f: dict) -> tuple:
    return f.get("size"), round(float((f.get("probe") or {}).get("duration") or 0), 1)


def wanted(index: dict, cfg: dict) -> list[dict]:
    """Дубли, которые ещё никто не посмотрел: ни глазами, ни модель. Свежие первыми; копии одного видео — один раз."""
    skip = {*settings(cfg)["skip"], *(cfg.get("exclude_sources") or {}), *(cfg.get("owner_picks") or {})}
    files = [f for f in (index.get("files") or {}).values() if not f.get("deleted")]
    had = {_sig(f) for f in files if seen.mine(f) or (f.get("look") or {}).get("v") == VERSION}
    out = []
    for f in sorted(files, key=lambda f: str(f.get("modtime") or ""), reverse=True):
        if f["name"] in skip or not _sig(f)[1] or _sig(f) in had or (f.get("look") or {}).get("tries", 0) >= TRIES:
            continue
        had.add(_sig(f))
        out.append(f)
    return out


def afford(cfg: dict, data: dict) -> str | None:
    """Почему сейчас не смотрим: сначала деньги ролика дня, потом описания. None — можно."""
    from covers.budget import gate
    c = settings(cfg)
    b, why = gate(cfg, data, EST + float(c["keep_usd_day"]))
    spent = float((b.month.get("by") or {}).get("look", 0.0))
    return why or (f"на описания за месяц ушло ${spent:.2f} из ${c['max_usd_month']:.2f}" if spent + EST > float(c["max_usd_month"]) else None)


def maps(f: dict, flow: list[tuple[float, float]], mp: dict) -> int:
    """Карта «внутри видно / движение» для планов описанного дубля — сразу: вечером сценарист предлагает только сцены с ней."""
    import numpy as np
    n = 0
    for s in map(seen.plain, seen.cuts(f) or []):
        sh, name = s["shot"], s["file"]["name"]
        ts = seen._ts(sh)
        at = [seen.as_source(name, t) for t in ts]                     # задом наперёд — те же кадры, в обратном порядке
        st = seen.states(name, ts) or "n" * len(ts)
        mp[sh["id"]] = {"v": inside.VERSION, "fps": inside.FPS, "a": round(float(sh["start"]), 3),
                        "flow": [round(float(x), 2) for x in np.interp(at, *zip(*flow))],
                        "st": st, "full": [float(c == "i") for c in st], "crop": [None] * len(st)}
        n += 1
    return n


def run(drive, cfg: dict, index: dict, have: dict | None = None, client=None, log=print) -> list[str]:
    """Описать новые дубли индекса (index меняется на месте, пишет его вызывающий). have — {id: уже скачанный файл}.
    → строки отчёта."""
    todo = wanted(index, cfg)
    if not settings(cfg)["enabled"] or not todo:
        return []
    d, out = cfg["drive"], []
    seen.learn(index)
    budget, inmap = f"{d['state']}/agents_budget.json", f"{d['state']}/{inside.MAP}"
    data = drive.read_json(budget, {}) or {}
    spend, mp = llm.Spend(cfg, data), {}
    client = client or llm.make_client()
    for k, f in enumerate(todo):
        why = afford(cfg, data) or (f"на этот запуск хватит (${spend.total():.2f})" if spend.total() + EST > settings(cfg)["max_usd_run"] else None)
        if why:
            out.append(f"{len(todo) - k} новых дублей посмотрю в следующий запуск: {why}")
            break
        try:
            src = (have or {}).get(f["id"])
            if not src or not Path(src).exists():
                src = drive.download(d["sources"], f.get("path") or f["name"], ROOT / "work" / "look" / f"{k}{Path(f['name']).suffix}", f.get("size"), f.get("id"))
            f["look"], pics = describe(Path(src), f, client, spend, cfg)
            same = [g for g in index["files"].values() if not g.get("deleted") and _sig(g) == _sig(f)]      # и копии этого видео
            for g in same:
                g["look"] = f["look"]
            seen.learn(index)
            for g in same:
                maps(g, pics["flow"], mp)
            name = f"look_{f['name']}.jpg"
            drive.upload(sheet(pics, ROOT / "work" / "look" / name), f"{d['state']}/peek/{name}")
            Path(src).unlink(missing_ok=True)
            out.append(tell(f["name"], f["look"]))
        except Exception as e:                           # noqa: BLE001 — один дубль не останавливает остальные
            f.setdefault("look", {})
            if f["look"].get("v") != VERSION:
                f["look"]["tries"] = f["look"].get("tries", 0) + 1
            out.append(f"{f['name']}: посмотреть не вышло ({type(e).__name__}: {str(e)[:120]})")
        log(f"  {out[-1]}")
    if spend.rows:
        now = drive.read_json(budget, {}) or {}                        # за это время мог записать другой запуск
        for r in spend.rows:
            llm.Spend(cfg, now)._budget().add(r["usd"], 1, who="look")
        drive.write_json(budget, now)
        log(f"  Claude (новые дубли): ${spend.total():.3f}")
    if mp:
        m = drive.read_json(inmap, {}) or {}
        drive.write_json(inmap, {"v": inside.VERSION, "shots": {**(m.get("shots") or {}), **mp}})
    return out


# ------------------------------------------------------------------ экзамен
def grade(eye: dict, mine: dict, end: float) -> dict:
    """Описание модели против просмотра глазами: доля одинаковых кадров, закрыт / открыт перепутаны, ошибка моментов (с) и
    пути чехла (% высоты)."""
    def at(sp, t):
        return next((c for a, b, c in sp if a <= t < b), None)
    ts = [k / 20 for k in range(int(end * 20))]
    pair = [(p, q) for p, q in ((at(eye["spans"], t), at(mine["spans"], t)) for t in ts) if p and q]
    firm = [(p == "c", q == "c") for p, q in pair if p in "cie" and q in "cie"]
    a, b = turns(eye["spans"]), turns(mine["spans"])
    err = {k: [round(y[k] - x[k], 2) for x, y in zip(a, b) if x[k] is not None and y[k] is not None] for k in ("go", "on", "off", "shut")}
    p = {round(x[0], 1): x[1:] for x in eye.get("path") or []}
    off = [(x[1] - p[x[0]][0], x[2] - p[x[0]][1]) for x in mine["path"] if x[0] in p]
    return {"same": round(sum(x == y for x, y in pair) / max(1, len(pair)), 2),
            "mixed_up": round(sum(x != y for x, y in firm) / max(1, len(firm)), 2), "turns": [len(a), len(b)], "err": err,
            "top": [min((x for x, _ in off), default=0), max((x for x, _ in off), default=0)],
            "bottom": [min((x for _, x in off), default=0), max((x for _, x in off), default=0)]}


def check(drive, cfg: dict, names: list[str]) -> int:
    """Дубли, просмотренные глазами, — модели, и сравнить. Монтаж этих ответов не видит: отчёт и листы — на Диск."""
    d = cfg["drive"]
    index = drive.read_json(f"{d['state']}/clips_index.json", {}) or {}
    data = drive.read_json(f"{d['state']}/agents_budget.json", {}) or {}
    spend, client, out = llm.Spend(cfg, data), llm.make_client(), {}
    from covers.budget import Budget, gate
    for name in names:
        f = next((x for x in (index.get("files") or {}).values() if x["name"] == name and not x.get("deleted")), None)
        why = gate(cfg, data, EST)[1] if f else "нет в индексе"
        if why:
            print(f"{name}: {why}", flush=True)
            continue
        src = drive.download(d["sources"], f.get("path") or name, ROOT / "work" / "look" / name, f.get("size"), f.get("id"))
        was, eye = spend.total(), seen.takes().get(name) or {}
        known = {k: v for k, v in places().items() if k != (eye.get("stage") or {}).get("id")}          # себя в списке мест не видит
        try:
            look, pics = describe(src, f, client, spend, cfg, known)
        except llm.AgentFailed as e:
            print(f"{name}: {e}", flush=True)
            continue
        jpg = f"look_{name}.jpg"
        drive.upload(sheet(pics, ROOT / "work" / "look" / jpg), f"{d['state']}/peek/{jpg}")
        out[name] = {"look": look, "flow": pics["flow"], "slow": [p[:2] for p in pics["pts"]], "fast": pics["fast"], "usd": round(spend.total() - was, 4)}
        if look.get("take") and eye.get("spans"):
            out[name]["grade"] = grade(eye, look["take"], min(eye["spans"][-1][1], look["take"]["spans"][-1][1]))
        print(f"{tell(name, look)}; ${out[name]['usd']:.3f}; {json.dumps(out[name].get('grade'), ensure_ascii=False)}", flush=True)
    if spend.rows:
        now = drive.read_json(f"{d['state']}/agents_budget.json", {}) or {}
        Budget(now, (cfg.get("budget") or {}).get("monthly_usd", 10.0)).add(spend.total(), len(spend.rows), who="look")
        drive.write_json(f"{d['state']}/agents_budget.json", now)
        tok = [sum(r[k] for r in spend.rows) for k in ("input_tokens", "output_tokens")]
        print(f"Claude: {len(spend.rows)} вопросов, вход {tok[0]}, выход {tok[1]} токенов, ${spend.total():.3f}", flush=True)
    drive.write_json(f"{d['state']}/look_check.json", out)
    return 0 if out else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", required=True, help="имена дублей через запятую: описать и сравнить с просмотром глазами")
    ap.add_argument("--effort", default="", choices=["", "low", "medium", "high"], help="сколько модель думает (для сравнения)")
    a = ap.parse_args(argv)
    from analyze import drive
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    if a.effort:
        cfg["index"]["look"]["effort"] = a.effort
    return check(drive, cfg, [x.strip() for x in a.check.split(",") if x.strip()])


if __name__ == "__main__":
    sys.exit(main())
