"""Надписи ролика-истории: когда появляются, когда гаснут и что проходит перед ними. Рисует MotionText.tsx.

Владелец 23.12: «Мне не нравится, как текст появляется на видео. Раньше было лучше. Я не хочу чтобы он поднимался»,
«Мне не нравится как текст уходит вниз, пусть он будет на одной высоте»; 22.12: «чтобы он мог быть и сзади чехла»; 17.12:
«убери тряску текста». Поэтому буквы никуда не едут: слова проявляются из расфокуса там, где стоят, и там же гаснут, а
все надписи ролика — на одной высоте (planner/story: frame). Рассказывают они ту же историю, что и кадр:

  хук    — вопрос стоит с кадра 0, ключевое слово докрашивается ровно к секунде, когда видно, что внутри (там же удар
           звука), к склейке вопрос гаснет;
  внутри — слова ответа проявляются по очереди, последнее — в долю, и не раньше, чем презервативы видно (владелец 01.01 «Делай
           3,4 пункт» — слова точно под кадр: чехол ещё закрыт или его закрыли пальцы — строка ждёт);
  щелчок — слова развязки уже стоят, а точка встаёт ровно на щелчок. «Closed, / it looks like a wallet.» — наоборот: «Closed,»
           встаёт на щелчок, остальное за ним.

Времена считаются здесь, перед рендером: щелчок уже измерен, камера плана готова. Где руки и чехол дубля вырезаны
(render/front), они проходят перед буквами; пока надпись читают, её слова открыты.
"""
from __future__ import annotations

import math
import re

from agents.beats import reading_s
from planner import block2, first
from qc import seen
from render import front

WORD_S = 0.3                 # слово становится резким
STEP_S = 0.08                # слово за словом
LAND_S = 0.45                # раньше ответ не садится: словам надо появиться по очереди
FADE_S = 0.3                 # гаснет на месте
DOT_AFTER_S = 0.1            # точка — когда слова уже стоят
LEAD_S = 0.75                # развязка начинает появляться не раньше этого до щелчка (дольше — ради чтения)
SEEN_S = 0.15                # проявляясь и угасая, надпись уже (ещё) читается: столько времени чтения приходится на это
VIEW_S = 0.25                # презервативы видно, если их видно хотя бы столько подряд
SHUT_WORD = re.compile(r"(?i)^(closed|shut|click|snap)\b")       # первое слово развязки называет то, что случается на щелчке
CLEAR = ("cut", "punch", "snap", "impact")               # склейки без смаза: чехол поверх букв рисуется и на них


def letters(text: str) -> int:
    return sum(len(w) for w in text.replace(" / ", " ").split())


def words(text: str) -> int:
    return len(text.replace(" / ", " ").split())


def dotted(text: str) -> bool:
    """Надпись кончается точкой — на щелчок встаёт она."""
    return text.rstrip()[-1:] in tuple(".!?") and letters(text) > 1


def need_s(n: int, text: str) -> float:
    """Сколько длится бит n (1 — хук, 2 — внутри), чтобы надпись успела проявиться, её прочитали и она погасла."""
    return reading_s(text) + (FADE_S if n == 1 else LAND_S + 0.05 + FADE_S) - SEEN_S if text else 0.0


def on_click(text: str, after: float) -> bool:
    """Развязка начинается словом «Closed», а чехол до щелчка открыт: первое слово встаёт на щелчок, остальные за ним. after —
    сколько план стоит после щелчка: надпись надо успеть прочесть."""
    return bool(SHUT_WORD.match(text or "")) and words(text) > 1 and after >= reading_s(text) - SEEN_S - 0.04


def shown(name: str, x: float, speed: float, n: int, fps: int) -> int:
    """С какого кадра куска (начало x, n кадров) видно презервативы: чехол открыт, пальцы их не закрыли (qc/seen). 0 — с первого,
    не видно вовсе или дубль не размечен."""
    got = [seen.sees(name, x + f / fps * speed) for f in range(n)]
    need = max(1, round(VIEW_S * fps))
    return next((f for f in range(n - need + 1) if all(got[f:f + need])), 0)


def _lead(text: str) -> float:
    """За сколько до щелчка начинает появляться развязка: слова встают, и точка — на щелчок."""
    return min(LEAD_S, WORD_S + STEP_S * (words(text) - 1) + (DOT_AFTER_S if dotted(text) else 0.0))


def wait_s(click: float, dur: float, text: str) -> float:
    """На сколько после склейки появляется развязка: click и dur — от начала плана. Стоит не меньше block2.TEXT_MIN_S
    и успевает прочитаться — тогда точка просто дольше ждёт щелчка."""
    if on_click(text, dur - click):
        return round(max(0.0, click - WORD_S), 3)
    late = min(click - _lead(text), dur - max(block2.TEXT_MIN_S, reading_s(text)))
    return round(late, 3) if text and late >= 0.1 else 0.0


# ------------------------------------------------------------------ что проходит перед надписью
def smear(c: dict, key: str) -> int:
    """Сколько кадров смаза у склейки в конце (transitionOut) или в начале (transitionIn) плана: рук и чехла поверх букв на
    них нет (ClipLayer), и надписи, перед которой они проходят, на экране уже быть не должно."""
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
                       float(c.get("offsetY") or 0), front.HIDE + 0.03, sc.get("size"))
    return None if wait is None else a + math.ceil(wait * fps - 1e-6) + 1 if wait else 0


def _clip_of(clips: list[dict], sc: dict) -> int | None:
    return next((k for k, c in enumerate(clips) if c["from"] <= sc["from"] < c["from"] + c["durationInFrames"]), None)


def _fade(end: int, fps: int) -> dict:
    return {"preset": block2.EXIT, "start": max(1, end - round(FADE_S * fps)), "end": end}


def assign(props: dict, segments: list, sfx: list[dict], bpm: float) -> list[str]:
    """Времена надписей ролика-истории: меняет motion (а у развязки — и начало) после того, как камера и щелчок
    посчитаны. → что получилось, для отчёта; пусто — надписи без анимации, ничего не тронуто."""
    fps, clips, notes = props["fps"], props["clips"], []
    half, out = 30.0 * fps / bpm, round(FADE_S * fps)
    half *= 2 if half < 0.19 * fps else 1                      # быстрый трек (от 158 BPM): полудоля — не удар, садимся в долю
    scs = [(k, sc) for sc in props.get("screens") or [] if sc.get("text") and sc.get("motion") and not sc.get("stage")
           and (k := _clip_of(clips, sc)) is not None and k < min(3, len(segments)) and (not clips[k].get("lib3d") or clips[k].get("act"))]
    for k, sc in scs:
        c, sg, m, text = clips[k], segments[k], sc["motion"], sc["text"]
        rel, n, last = sc["from"] - c["from"], sc["durationInFrames"], sc is scs[-1][1]
        gaps, word = max(1, words(text) - 1), round(WORD_S * fps)
        read, clear = (reading_s(text) - SEEN_S) * fps, n - smear(c, "transitionOut")
        if k == 0:                                             # вопрос: прочли — может пройти чехол, к склейке погас
            late = min(clear - out, int(c.get("under") or clear))                     # с этого кадра его может закрыть створка
            since = behind(c, sg, sc, rel, rel + max(round(read), late), fps) if clear - out >= round(read) else None
            m["exit"] = _fade(clear if since is not None else n, fps)
            if since is not None:
                c.update(front=True, matteFrom=since)
            else:
                apart(props, k)
            gone, a, on = m["exit"]["start"], m.get("accent"), round(float(c.get("opens") or 0) * fps) - rel
            if a and a["land"] - a["start"] <= on <= gone - VIEW_S * fps:            # слово докрасилось — и видно, что внутри
                a["start"], a["land"] = a["start"] + on - a["land"], on
            elif a and first.on() and first.LAND_F <= on < a["land"]:                # открывают сразу — слово докрашивается быстрее
                a["start"], a["land"] = 0, on
            if a and a["land"] > gone - 2:                     # слово докрашивается до того, как вопрос начнёт гаснуть
                a["start"], a["land"] = max(0, a["start"] - (a["land"] - (gone - 2))), gone - 2
            notes.append(f"«{text}» с первого кадра" + (", чехол проходит перед буквами" if since is not None else "")
                         + (f" (створка закроет их через {c['under'] / fps:.1f} с)" if since is not None and c.get("under") else ""))
        elif k == 1:                                           # ответ появляется слово за словом, последнее — в долю
            old = m["enter"]["land"]
            beat = lambda x: round(math.ceil((sc["from"] + x) / half - 1e-6) * half) - sc["from"]      # noqa: E731 — первая доля не раньше x
            land = beat(LAND_S * fps)
            # слово читается с середины своего появления: первое — не раньше, чем видно, что внутри
            see = 0 if c.get("act") else shown(sg.name, sg.src_start, float(getattr(sg, "slow", None) or 1.0), c["durationInFrames"], fps) - rel
            see = max(see, int(c.get("since") or 0) - rel)                             # и не раньше, чем чехол уйдёт с места надписи
            if see > 0:
                last_ = math.floor((sc["from"] + clear - out - read + 1) / half + 1e-6) * half - sc["from"]      # позже — не прочесть
                late = [beat(see + word / 2 + step * gaps) for step in (STEP_S * fps, 0.0)]
                land = max(land, next((x for x in late if x <= last_ + 0.5), round(last_)))
            m["stagger"] = round(min(STEP_S * fps, max(0, land - 1 - word) / gaps), 2)
            m["enter"] = {"preset": block2.ENTER, "start": max(0, round(land - word - m["stagger"] * gaps)), "land": land,
                          "frames": min(word, land), "half": True}
            since = behind(c, sg, sc, rel + m["enter"]["start"], rel + clear - out, fps) if clear - out - land >= read - 1 else None
            if since is not None:
                c.update(front=True, matteFrom=since)
            m["exit"] = _fade(clear if since is not None else n, fps)
            gone, a = m["exit"]["start"] - 2, m.get("accent")
            if a:                                              # акцент — следом за посадкой и до ухода
                long = a["land"] - a["start"]
                a["start"] = min(max(land + 2, a["start"] - (old - land)), max(land + 2, gone - long))
                a["land"] = a["start"] + long
                if a["land"] > gone:
                    m["accent"] = None
            notes.append(f"«{text}» — слово за словом за {land / fps:.2f} с" + (f" (внутри видно с {(see + rel) / fps:.2f} с)" if see > 0 else "")
                         + (", чехол проходит перед буквами" if since is not None else ""))
        else:                                                  # точка — на щелчок
            t0, t1 = c["from"] / fps, (sc["from"] + n) / fps
            click = next((x["t"] for x in sfx if x.get("kind") == "magnet" and not x.get("t3d") and t0 <= x["t"] < t1), None)
            if click is None:
                continue
            at = c["from"] + max(1, round(wait_s(click - t0, t1 - t0, text) * fps))
            sc["from"], sc["durationInFrames"] = at, sc["from"] + n - at
            land, dot = max(1, round(click * fps) - at), dotted(text)
            if on_click(text, t1 - click):                            # «Closed,» — на щелчок, остальное — следом
                word = min(word, land)
                m["stagger"] = round(STEP_S * fps, 2)
                m["enter"] = {"preset": "click_in", "start": land - word, "land": land, "frames": word,
                              "ready": math.ceil(land + m["stagger"] * gaps), "dot": False}
                m["accent"] = None
                if m.get("exit") and last:
                    m["exit"] = None
                m["pulse"] = None
                notes.append(f"«{text}» — первое слово на щелчок ({click - t0:.2f} с после склейки)")
                continue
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
        m["pulse"] = None
    return notes


def apart(props: dict, k: int) -> None:
    """Руки и чехол плана k не вырезаны: надпись — поверх них. Вопрос, который закрыла бы створка, гаснет сразу после
    чтения: на чехле он не стоит."""
    c = props["clips"][k]
    late = c.get("under")
    for sc in props.get("screens") or []:
        x = (sc.get("motion") or {}).get("exit")
        if late and x and _clip_of(props["clips"], sc) == k:
            long, x["start"] = x["end"] - x["start"], min(x["start"], max(1, late - (sc["from"] - c["from"])))
            x["end"] = min(x["end"], x["start"] + long)


def presets(props: dict) -> list[str]:
    """Пресеты текста ролика по порядку (visual_pack.text_motion, проверка разнообразия motion.qc)."""
    out = [p for sc in props.get("screens") or [] for part in ("enter", "accent", "exit")
           if (p := (((sc.get("motion") or {}).get(part)) or {}).get("preset"))]
    return sorted(set(out), key=out.index)
