"""Буквы живут вместе с чехлом: что летит, когда и откуда. Рисует remotion/src/components/Letters.tsx.

Владелец 22.12: «Хочу больше motion текста, чтобы он мог быть и сзади чехла», «Мне не нравится 3д текст. Используй
прошлый тип текста и пытайся в него внедрить больше motion». Шрифт, размер и место надписей — прежние. Движение
рассказывает ту же историю, что и кадр (planner/story):

  хук    — вопрос стоит с кадра 0, ключевое слово перекрашивается; под конец буквы затягивает в открытый чехол;
  внутри — ответ вылетает из раскрытого чехла, буква за буквой, и садится в долю; хватает времени — перед закрытием
           прячется обратно;
  щелчок — развязка поднимается из строки, а точка прилетает от чехла и встаёт ровно на щелчок.

Севшая надпись стоит неподвижно (17.12: «убери тряску текста»). Где чехол в кадре — отметки глазами (qc/seen: pocket),
без них — середина рамки чехла. Времена и места считаются здесь, перед рендером: щелчок уже измерен, камера плана готова.
"""
from __future__ import annotations

import math

from agents.beats import reading_s
from planner import block2
from qc import seen

IN_S = 0.37                  # буква долетает из чехла до места (пружина в Letters.tsx)
LAND_S = 0.45                # раньше ответ не садится: буквам надо вылететь по очереди
GAP_S = 0.024                # буква за буквой
REST_S = 0.4                 # пружина последней буквы дорабатывает после посадки
OUT_S, BACK_S = 0.5, 0.4     # вопрос уходит в чехол; ответ возвращается
RISE_S, DOT_S = 0.3, 0.3     # буква развязки поднимается; точка летит от чехла
DOT_AFTER_S = 0.05           # точка — когда слово уже стоит
LEAD_S = 0.75                # развязка начинает появляться не раньше этого до щелчка (дольше — ради чтения)
SEEN_S = 0.25                # летящие буквы уже (ещё) читаются: столько времени чтения приходится на полёт
ENTERS, EXITS = ("from_case", "click_in"), ("into_case",)


def letters(text: str) -> int:
    return sum(len(w) for w in text.replace(" / ", " ").split())


def dotted(text: str) -> bool:
    """Надпись кончается точкой — на щелчок прилетает она."""
    return text.rstrip()[-1:] in tuple(".!?") and letters(text) > 1


def need_s(n: int, text: str) -> float:
    """Сколько длится бит n (1 — хук, 2 — внутри), чтобы надпись успели прочитать между полётами."""
    return reading_s(text) + (OUT_S if n == 1 else LAND_S + 0.05 + BACK_S) - SEEN_S if text else 0.0


def _lead(text: str) -> float:
    """За сколько до щелчка начинает подниматься развязка: слово встаёт, и точка — на щелчок."""
    n = letters(text)
    return min(LEAD_S, RISE_S + (DOT_AFTER_S + GAP_S * (n - 2) if dotted(text) else GAP_S * (n - 1)))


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


def _clip_of(clips: list[dict], sc: dict) -> int | None:
    return next((k for k, c in enumerate(clips) if c["from"] <= sc["from"] < c["from"] + c["durationInFrames"]), None)


def assign(props: dict, segments: list, sfx: list[dict], bpm: float) -> list[str]:
    """Полёты букв ролика-истории: меняет motion надписей (а у развязки — и начало) после того, как камера и щелчок
    посчитаны. → что получилось, для отчёта; пусто — надписи без анимации, ничего не тронуто."""
    fps, clips, notes = props["fps"], props["clips"], []
    half = 30.0 * fps / bpm
    scs = [(k, sc) for sc in props.get("screens") or [] if sc.get("text") and sc.get("motion") and not sc.get("stage")
           and (k := _clip_of(clips, sc)) is not None and k < min(3, len(segments)) and not clips[k].get("lib3d")]
    for k, sc in scs:
        c, sg, m, text = clips[k], segments[k], sc["motion"], sc["text"]
        rel, n, last = sc["from"] - c["from"], sc["durationInFrames"], sc is scs[-1][1]
        if k == 0:                                             # вопрос затягивает в чехол
            out = min(round(OUT_S * fps), n - round((reading_s(text) - SEEN_S) * fps))
            if out < 9:
                continue
            m["exit"] = {"preset": "into_case", "start": n - out, "end": n, "to": spot(c, sg, rel + n - 2, fps)}
            a = m.get("accent")
            if a and a["land"] > n - out - 2:                  # слово докрашивается до того, как буквы сорвутся
                a["start"], a["land"] = max(0, a["start"] - (a["land"] - (n - out - 2))), n - out - 2
            notes.append(f"«{text}» → в чехол")
        elif k == 1:                                           # ответ вылетает из чехла
            land = round(math.ceil((sc["from"] + LAND_S * fps) / half - 1e-6) * half) - sc["from"]
            j = max(1, letters(text) - 1)
            gap = min(GAP_S, (land / fps - 1 / fps - IN_S) / j)
            m["enter"] = {"preset": "from_case", "start": land - math.ceil((IN_S + gap * j) * fps), "land": land,
                          "frames": math.ceil(IN_S * fps), "rest": min(n, land + round(REST_S * fps)), "gap": round(gap, 4),
                          "from": spot(c, sg, rel + 2, fps)}
            m["accent"] = None
            back = round(BACK_S * fps)
            if n - back - land >= (reading_s(text) - SEEN_S) * fps - 1:
                m["enter"]["rest"] = min(m["enter"]["rest"], n - back)
                m["exit"] = {"preset": "into_case", "start": n - back, "end": n, "to": spot(c, sg, rel + n - 2, fps)}
            elif m.get("exit") and m["exit"]["start"] < m["enter"]["rest"]:
                m["enter"]["rest"] = max(land + 4, m["exit"]["start"])
                m["exit"]["start"] = m["enter"]["rest"]
            notes.append(f"«{text}» ← из чехла за {land / fps:.2f} с" + (", и обратно" if (m.get("exit") or {}).get("preset") == "into_case" else ""))
        else:                                                  # точка — на щелчок
            t0, t1 = c["from"] / fps, (sc["from"] + n) / fps
            click = next((x["t"] for x in sfx if x.get("kind") == "magnet" and not x.get("t3d") and t0 <= x["t"] < t1), None)
            if click is None:
                continue
            at = c["from"] + max(1, round(wait_s(click - t0, t1 - t0, text) * fps))
            sc["from"], sc["durationInFrames"] = at, sc["from"] + n - at
            land, dot, j = round(click * fps) - at, dotted(text), letters(text)
            j = max(1, j - 2 if dot else j - 1)
            room = land / fps - RISE_S - (DOT_AFTER_S if dot else 0.0)
            gap = min(GAP_S if dot else 0.045, max(0.0, room) / j)
            m["enter"] = {"preset": "click_in", "start": 0 if dot else max(0, round(land - (RISE_S + gap * j) * fps)),
                          "land": land, "frames": round(RISE_S * fps), "rest": min(sc["durationInFrames"], land + 4),
                          "gap": round(gap, 4), "from": spot(c, sg, at - c["from"] + land, fps)}
            m["accent"] = None
            if m.get("exit") and last:
                m["exit"] = None
            notes.append(f"«{text}» — {'точка' if dot else 'последняя буква'} на щелчок ({click - t0:.2f} с после склейки)")
        for key in ("echo", "pulse"):
            m[key] = None
    return notes


def presets(props: dict) -> list[str]:
    """Пресеты текста ролика по порядку (visual_pack.text_motion, проверка разнообразия motion.qc)."""
    out = [p for sc in props.get("screens") or [] for part in ("enter", "accent", "exit")
           if (p := (((sc.get("motion") or {}).get(part)) or {}).get("preset"))]
    return sorted(set(out), key=out.index)
