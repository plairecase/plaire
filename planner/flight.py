"""Надпись живёт вместе с чехлом: когда появляется, когда и куда уходит. Рисуют remotion/src/components/MotionText.tsx и
Letters.tsx.

Владелец 22.12: «Хочу больше motion текста, чтобы он мог быть и сзади чехла», «Мне не нравится 3д текст. Используй
прошлый тип текста и пытайся в него внедрить больше motion»; 23.12: «Мне не нравится, как текст появляется на видео.
Раньше было лучше. Я не хочу чтобы он поднимался». Шрифт, размер и место надписей — прежние. Появляется надпись на своём
месте, слово за словом из расфокуса, и вверх не едет ни разу. Движение рассказывает ту же историю, что и кадр
(planner/story):

  хук    — вопрос стоит с кадра 0, ключевое слово перекрашивается; когда его прочли, буквы затягивает вниз, в чехол;
  внутри — слова ответа проявляются по очереди, последнее — в долю; хватает времени — перед закрытием он уходит в чехол;
  щелчок — слова развязки уже стоят, а точка встаёт ровно на щелчок.

Севшая надпись стоит неподвижно (17.12: «убери тряску текста»). Где чехол в кадре — отметки глазами (qc/seen: pocket),
без них — середина рамки чехла. Времена и места считаются здесь, перед рендером: щелчок уже измерен, камера плана готова.

Где руки и чехол дубля вырезаны (render/front), буквы проходят не перед ними, а позади («чтобы он мог быть и сзади
чехла»): прочитанное скрывается за раскрытой створкой. Пока надпись читают, её слова открыты.
"""
from __future__ import annotations

import math

from agents.beats import reading_s
from planner import block2
from qc import seen
from render import front

WORD_S = 0.3                 # слово становится резким
STEP_S = 0.08                # слово за словом
LAND_S = 0.45                # раньше ответ не садится: словам надо появиться по очереди
OUT_S, BACK_S = 0.5, 0.4     # вопрос уходит в чехол; ответ возвращается
DOT_AFTER_S = 0.1            # точка — когда слова уже стоят
LEAD_S = 0.75                # развязка начинает появляться не раньше этого до щелчка (дольше — ради чтения)
SEEN_S = 0.25                # летящие буквы уже (ещё) читаются: столько времени чтения приходится на полёт
ENTERS, EXITS = ("click_in",), ("into_case",)
CLEAR = ("cut", "punch", "snap", "impact")               # склейки без смаза: чехол поверх букв рисуется и на них


def letters(text: str) -> int:
    return sum(len(w) for w in text.replace(" / ", " ").split())


def words(text: str) -> int:
    return len(text.replace(" / ", " ").split())


def dotted(text: str) -> bool:
    """Надпись кончается точкой — на щелчок встаёт она."""
    return text.rstrip()[-1:] in tuple(".!?") and letters(text) > 1


def need_s(n: int, text: str) -> float:
    """Сколько длится бит n (1 — хук, 2 — внутри), чтобы надпись успели прочитать между полётами."""
    return reading_s(text) + (OUT_S if n == 1 else LAND_S + 0.05 + BACK_S) - SEEN_S if text else 0.0


def _lead(text: str) -> float:
    """За сколько до щелчка начинает появляться развязка: слова встают, и точка — на щелчок."""
    return min(LEAD_S, WORD_S + STEP_S * (words(text) - 1) + (DOT_AFTER_S if dotted(text) else 0.0))


def wait_s(click: float, dur: float, text: str) -> float:
    """На сколько после склейки появляется развязка: click и dur — от начала плана. Стоит не меньше block2.TEXT_MIN_S
    и успевает прочитаться — тогда точка просто дольше ждёт щелчка."""
    late = min(click - _lead(text), dur - max(block2.TEXT_MIN_S, reading_s(text)))
    return round(late, 3) if text and late >= 0.1 else 0.0


# ------------------------------------------------------------------ где чехол на экране
def spot(c: dict, sg, f: float, fps: int) -> list[int]:
    """Карман (или середина чехла) на экране, px, в кадре f плана — с наездом, проездом и сдвигом плана (ClipLayer)."""
    from planner.motion import TOKENS, bezier
    t = sg.src_start + f / fps * float(getattr(sg, "slow", None) or 1.0)
    if c.get("act"):
        from render3d import day_scenes
        x, y = day_scenes.pocket(c["lib3d"].rsplit("_", 1)[0], t)
        return [round(1080 * x), round(1920 * y)]
    at = seen.pocket(sg.name, t)
    if at is None:
        x, y, w, h = getattr(sg, "bbox", None) or (0.3, 0.45, 0.4, 0.25)
        ab = seen.span(sg.name, t - 0.05, t + 0.05)
        at = (x + w / 2, sum(ab) / 2 if ab else y + h / 2)
    u = min(1.0, max(0.0, f / max(1, c["durationInFrames"])))
    cam = c.get("camera") or {}
    q = bezier(TOKENS["ease"]["move"], u)
    s0, s1 = c.get("pushIn") or (1.0, 1.0)
    s = s0 + (s1 - s0) * (q if c.get("camera") else u)
    pan, roll, drift = cam.get("pan") or (0, 0, 0, 0), cam.get("roll") or (0, 0), cam.get("drift") or (0, 0)
    th = math.radians(roll[0] + (roll[1] - roll[0]) * q)
    px, py = (at[0] * 1080 - 540) * s, (at[1] * 1920 - 960) * s
    tx, ty = (drift[k] * f / fps + pan[k] + (pan[k + 2] - pan[k]) * q for k in (0, 1))
    return [round(540 + px * math.cos(th) - py * math.sin(th) + tx * 10.8),
            round(960 + px * math.sin(th) + py * math.cos(th) + ty * 19.2 + float(c.get("offsetY") or 0))]


def smear(c: dict, key: str) -> int:
    """Сколько кадров смаза у склейки в конце (transitionOut) или в начале (transitionIn) плана: чехла поверх букв на них
    нет (ClipLayer), и буквам, которые ушли за него, на экране уже нечего делать."""
    t = c.get(key) or {}
    return int(t.get("frames") or 0) if t.get("type") and t["type"] not in CLEAR else 0


def behind(c: dict, sg, sc: dict, a: int, b: int, fps: int) -> int | None:
    """С какого кадра плана надпись идёт позади рук и чехла. План вырезан целиком, а пока надпись стоит (кадры a…b), её
    слова открыты: пальцы у верха кадра закрыли бы буквы, которые надо прочесть (первые мгновения она поверх них). None —
    надпись остаётся спереди."""
    if c.get("act"):                                       # в 3D-сцене верх кадра пустой, маска чехла снята вместе с кадрами
        return 0 if c.get("mask") else None
    if getattr(sg, "reverse", False) or max(1.0, (getattr(sg, "zoom", None) or (1.0,))[0]) != 1.0:
        return None
    at = lambda f: sg.src_start + f / fps * float(getattr(sg, "slow", None) or 1.0)      # noqa: E731
    if b <= a or sc.get("layout", "L1") != "L1" or not front.ready(sg.name, at(0), at(c["durationInFrames"])):
        return None
    wait = front.since(sg.name, at(a), at(b), sc["text"], int(sc.get("top") or 300), (c.get("pushIn") or [1.0])[0],
                       float(c.get("offsetY") or 0), front.HIDE + 0.03)
    return None if wait is None else a + math.ceil(wait * fps - 1e-6) + 1 if wait else 0


def _clip_of(clips: list[dict], sc: dict) -> int | None:
    return next((k for k, c in enumerate(clips) if c["from"] <= sc["from"] < c["from"] + c["durationInFrames"]), None)


def _down(sc: dict, to: list[int]) -> bool:
    """Чехол ниже надписи: буквы уходят в него вниз. Чехол выше — надпись гаснет на месте: вверх она не едет."""
    from planner.script_video import _block
    return to[1] > int(sc.get("top") or 300) + _block(sc)


def assign(props: dict, segments: list, sfx: list[dict], bpm: float) -> list[str]:
    """Движение надписей ролика-истории: меняет motion (а у развязки — и начало) после того, как камера и щелчок
    посчитаны. → что получилось, для отчёта; пусто — надписи без анимации, ничего не тронуто."""
    fps, clips, notes = props["fps"], props["clips"], []
    half = 30.0 * fps / bpm
    scs = [(k, sc) for sc in props.get("screens") or [] if sc.get("text") and sc.get("motion") and not sc.get("stage")
           and (k := _clip_of(clips, sc)) is not None and k < min(3, len(segments)) and (not clips[k].get("lib3d") or clips[k].get("act"))]
    for k, sc in scs:
        c, sg, m, text = clips[k], segments[k], sc["motion"], sc["text"]
        rel, n, last = sc["from"] - c["from"], sc["durationInFrames"], sc is scs[-1][1]
        gaps, word = max(1, words(text) - 1), round(WORD_S * fps)
        read, clear = (reading_s(text) - SEEN_S) * fps, n - smear(c, "transitionOut")
        if k == 0:                                             # вопрос затягивает в чехол
            late = min(clear - 9, int(c.get("under") or clear))                       # с этого кадра его может закрыть створка
            since = behind(c, sg, sc, rel, rel + max(round(read), late), fps) if clear - round(read) >= 9 else None
            back = since is not None
            end = clear if back else n
            to, out = spot(c, sg, rel + end - 2, fps), min(round(OUT_S * fps), end - round(read))
            if out < 9 or not _down(sc, to):
                continue
            m["exit"] = {"preset": "into_case", "start": end - out, "end": end, "to": to}
            if back:
                c.update(front=True, matteFrom=since)
            else:
                apart(props, k)
            out, a = m["exit"]["start"], m.get("accent")
            if a and a["land"] > out - 2:                      # слово докрашивается до того, как буквы сорвутся
                a["start"], a["land"] = max(0, a["start"] - (a["land"] - (out - 2))), out - 2
            notes.append(f"«{text}» → " + ("за чехол" if back else "в чехол")
                         + (f" (через {c['under'] / fps:.1f} с его закроет створка)" if back and c.get("under") else ""))
        elif k == 1:                                           # ответ появляется слово за словом, последнее — в долю
            old = m["enter"]["land"]
            land = round(math.ceil((sc["from"] + LAND_S * fps) / half - 1e-6) * half) - sc["from"]
            m["stagger"] = round(min(STEP_S * fps, max(0, land - 1 - word) / gaps), 2)
            m["enter"] = {"preset": block2.ENTER, "start": max(0, round(land - word - m["stagger"] * gaps)), "land": land,
                          "frames": min(word, land), "half": True}
            out = round(BACK_S * fps)
            since = behind(c, sg, sc, rel + m["enter"]["start"], rel + clear - out, fps) if clear - out - land >= read - 1 else None
            back = since is not None
            end = clear if back else n
            to = spot(c, sg, rel + end - 2, fps)
            if end - out - land >= read - 1 and _down(sc, to):
                m["exit"] = {"preset": "into_case", "start": end - out, "end": end, "to": to}
                if back:
                    c.update(front=True, matteFrom=since)
            home = (m.get("exit") or {}).get("preset") == "into_case"
            end, a = (m["exit"]["start"] if m.get("exit") else n) - 2, m.get("accent")
            if a:                                              # акцент — следом за посадкой и до ухода
                long = a["land"] - a["start"]
                a["start"] = min(max(land + 2, a["start"] - (old - land)), max(land + 2, end - long))
                a["land"] = a["start"] + long
                if a["land"] > end:
                    m["accent"] = None
            notes.append(f"«{text}» — слово за словом за {land / fps:.2f} с" + (f", потом {'за' if c.get('front') else 'в'} чехол" if home else ""))
        else:                                                  # точка — на щелчок
            t0, t1 = c["from"] / fps, (sc["from"] + n) / fps
            click = next((x["t"] for x in sfx if x.get("kind") == "magnet" and not x.get("t3d") and t0 <= x["t"] < t1), None)
            if click is None:
                continue
            at = c["from"] + max(1, round(wait_s(click - t0, t1 - t0, text) * fps))
            sc["from"], sc["durationInFrames"] = at, sc["from"] + n - at
            land, dot = max(1, round(click * fps) - at), dotted(text)
            still = max(1, land - round(DOT_AFTER_S * fps)) if dot else land          # к этому кадру слова уже стоят
            word = min(word, still)
            m["stagger"] = round(min(STEP_S * fps, (still - word) / gaps), 2)
            ready = min(still, math.ceil(word + m["stagger"] * gaps)) if dot else land
            m["enter"] = {"preset": "click_in", "start": max(0, round(ready - word - m["stagger"] * gaps)), "land": land,
                          "frames": word, "ready": ready, "dot": dot}
            m["accent"] = None
            if m.get("exit") and last:
                m["exit"] = None
            notes.append(f"«{text}» — {'точка' if dot else 'последнее слово'} на щелчок ({click - t0:.2f} с после склейки)")
        for key in ("echo", "pulse"):
            m[key] = None
    return notes


def apart(props: dict, k: int) -> None:
    """Руки и чехол плана k не вырезаны: буквы уходят перед чехлом. Вопрос, который закрыла бы створка, уходит сразу
    после чтения — на чехле он не стоит."""
    c = props["clips"][k]
    late = c.get("under")
    for sc in props.get("screens") or []:
        x = (sc.get("motion") or {}).get("exit")
        if late and x and x.get("preset") == "into_case" and _clip_of(props["clips"], sc) == k:
            long, x["start"] = x["end"] - x["start"], min(x["start"], max(1, late - (sc["from"] - c["from"])))
            x["end"] = min(x["end"], x["start"] + long)


def presets(props: dict) -> list[str]:
    """Пресеты текста ролика по порядку (visual_pack.text_motion, проверка разнообразия motion.qc)."""
    out = [p for sc in props.get("screens") or [] for part in ("enter", "accent", "exit")
           if (p := (((sc.get("motion") or {}).get(part)) or {}).get("preset"))]
    return sorted(set(out), key=out.index)
