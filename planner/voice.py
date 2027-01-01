"""Озвучка ролика: кому нужен голос, какие слова он говорит и когда.

Бриф владельца 31.12: «Я хочу чтобы была voice озвучка, но не на всех видео, а на тех, где агенты считают самым логичным».

* решают сценарист и критик в своих обычных вызовах (agents/writer: voice.use, agents/critic: voice_fit 0–3). Код добавляет
  только границы: не больше трёх озвученных роликов за 7 дней и не два дня подряд; сценариям про сам щелчок голос закрыт в
  запасе ("voice": false), любому дню или шутке — в config.voice.skip;
* голос говорит три надписи ролика, слово в слово: надпись работает субтитром;
* он подстраивается под монтаж: хук — с первых мгновений, ответ — вместе со своей надписью, развязка — после щелчка. Щелчок
  голос не накрывает никогда. Не помещается — скорость до speed_max, потом другой трек, потом ролик без голоса;
* музыка — спокойная или средняя и без пения: голос поверх чужого голоса не ставим.

* в самом конце голос говорит ещё одну фразу — призыв (config.voice.cta, владелец 31.12: «пусть под конец голос говорит "link in
  bio"»): вместе с кнопкой «Link in bio» на карточке конца;
* говорит ИИ-голос (engine: "kokoro"; владелец 01.01: «Включи тот голос, который был до этого. Просто я не буду ставить ИИ метку»).
  Напоминание о метке и сама метка — за config.voice.label (label, MARK); в отчёте и памяти голос всегда назван своим именем;
* запасной — живой голос (engine: "live", audio/live_voice): его получают шутки запаса, которые начитаны на диктофон и лежат в папке
  Voice. Сценариев сценариста в записи нет — они без голоса, и агентов о голосе не спрашиваем. Прочие правила — те же.

Звук — audio/voice. Включается в config.json → voice (enabled — ролики по датам, preview — только пробы preview:try:…:voice).
"""
from __future__ import annotations

import copy
import datetime as dt
import re

from audio import live_voice, pace, voice as sound
from audio.variety import _gap

KINDS = ("calm", "medium")   # под энергичную музыку голос не ставим
LOOK = 5                     # столько треков смотрим, прежде чем собрать ролик без голоса
START_S = (0.15, 0.10, 0.25)                              # первая фраза после первого кадра: хотим, не раньше, не позже
GAP_S = 0.25                 # тишина между фразами
WITH_S = 0.05                # вторая фраза — когда первое слово надписи уже проступило
LATE_S = 0.25                # и не позже этого после него
OVER_S = 0.15                # ответ договаривают не дальше этого за склейкой: там уже надпись развязки
BEFORE_S, ON_S = 0.10, 0.10  # вокруг щелчка голоса нет: до него и после
AFTER_S = (0.12, 0.25)       # пауза между щелчком и развязкой
END_S = 0.4                  # голос заканчивается раньше ролика на столько
CTA_S, CTA_END_S = 0.05, 0.12          # призыв: после появления кнопки; до конца ролика — короче, иначе ему не хватает карточки
STEP = 0.04                  # шаг скорости
MIN_S = 9.0                  # кусок без пения не короче ролика
NEVER = re.compile(r"plaire|\.eu\b|€|\beuros?\b|\blink in\b|\bbio\b", re.I)          # в трёх строках этого нет: ссылку голос говорит один раз, в конце (cta)
LABEL = "Есть ИИ-голос: включи метку AI-generated content"
MARK = "ai_voice.txt"        # файл в папке ролика: по нему метку видят вкладка публикаций и scripts/publish
PLAIN = "video_without_voice.mp4"                         # проба «:pair»: тот же ролик без голоса


# ------------------------------------------------------------------ кому нужен голос
def settings(cfg: dict, trial: bool = False) -> dict | None:
    v = (cfg or {}).get("voice") or {}
    if not pace.on(v, trial):
        return None
    base = {"name": sound.NAME, "speed": 1.0, "speed_max": 1.12, "min_fit": 2, "max_per_7_days": 3, "max_in_row": 1,
            "music_under_db": -9, "after_click_s": 0.18, "say": {}, "skip": [], "cta": ""}
    st = {**base, **{k: x for k, x in v.items() if not k.startswith("_") and x is not None}}
    return {**st, "name": live_voice.NAME, "say": {}} if live(st) else st             # человек сам знает, как читать


def live(st: dict | None) -> bool:
    """Говорит человек, а не ИИ."""
    return (st or {}).get("engine") == live_voice.NAME


def synthetic(v: dict | None) -> bool:
    """В ролике голос ИИ, а не человека."""
    return bool((v or {}).get("on")) and v.get("name") != live_voice.NAME


def label(cfg: dict | None, v: dict | None) -> str:
    """Напоминание о метке ИИ для папки ролика или пусто. Ставить ли её, решает владелец: config.voice.label (01.01: «Просто я не буду
    ставить ИИ метку»). Выключено — файла MARK нет, и публикация о голосе ничего не заявляет: ни «ИИ», ни «не ИИ»."""
    return LABEL if synthetic(v) and ((cfg or {}).get("voice") or {}).get("label", True) else ""


def turn(cfg: dict, days: list[dict], day: dt.date):
    """Очередь запаса при живом голосе: e → 0 — начитана, и голосу в этот день есть место; 2 — начитана, но день без голоса (запись не
    тратим); 1 — остальные."""
    st = settings(cfg)
    if not live(st):
        return lambda e: 1
    free = day.isoformat() not in st["skip"] and not full(st, dates(days), day)
    return lambda e: 1 if e.get("voice") is False or e["id"] in st["skip"] or not live_voice.recorded(e) else 0 if free else 2


def judged(script: dict, row: dict | None) -> dict:
    """Сценарий с оценкой критика: voice.fit и voice.why (voice.use и voice.writer уже поставил сценарист)."""
    got = (row or {}).get("voice_fit") or {}
    if got.get("score") is None:
        return script
    return {**script, "voice": {**(script.get("voice") or {}), "fit": max(0, min(3, int(got["score"]))), "why": str(got.get("why") or "")}}


def dates(days: list[dict]) -> set[str]:
    """Дни с озвученным роликом — вышедшие и уже назначенные вперёд (release.ahead: after — настоящая дата)."""
    return {str(d.get("after") or d.get("date") or "")[:10] for d in days or [] if any((v or {}).get("on") for v in d.get("voice") or [])}


def full(st: dict, said: set[str], day: dt.date) -> str:
    """Потолок: «не на всех видео». Пусто — место для голоса есть."""
    on = lambda k: (day + dt.timedelta(days=k)).isoformat() in said                      # noqa: E731
    row = 1
    for way in (-1, 1):
        k = way
        while on(k):
            row, k = row + 1, k + way
    if row > int(st["max_in_row"]):
        return "рядом уже есть озвученный ролик" if int(st["max_in_row"]) == 1 else f"уже {row - 1} озвученных дня подряд"
    most = max(sum(on(k) for k in range(a, a + 7) if k) for a in range(-6, 1))
    return f"за 7 дней уже {most} озвученных" if most + 1 > int(st["max_per_7_days"]) else ""


def decide(script: dict, st: dict, said: set[str], day: dt.date) -> tuple[bool, str]:
    """(нужен ли голос, почему) — до подбора музыки и кадров."""
    v, name = script.get("voice") or {}, script.get("bank")
    why = str(v.get("why") or "").strip().rstrip(".")
    if day.isoformat() in st["skip"] or (name and name in st["skip"]):
        return False, "выключен для этого ролика (config.voice.skip)"
    if v.get("ban"):
        return False, "сценарий про сам звук — в запасе голос закрыт"
    if live(st):
        if not name or not live_voice.source(texts(script)):
            return False, "живым голосом этот текст не начитан"
        return (False, over) if (over := full(st, said, day)) else (True, "текст начитан живым голосом")
    if v.get("hand"):                                         # шутку и голос выбрали руками (agents/evening --pick «…:voice»)
        return (False, over) if (over := full(st, said, day)) else (True, "выбран руками")
    if v.get("fit") is None:
        return False, "критик этот сценарий не оценивал"
    if v["fit"] < int(st["min_fit"]):
        return False, f"критик: {v['fit']} из 3" + (f" — {why}" if why else "")
    if not name and not v.get("use"):
        return False, "сценарист: " + (str(v.get("writer") or "").strip().rstrip(".") or "без голоса лучше")
    if any(NEVER.search(t) for t in texts(script)):
        return False, "в строках сайт, бренд или цена — голос их не произносит"
    if over := full(st, said, day):
        return False, over
    return True, f"критик: {v['fit']} из 3" + (f" — {why}" if why else "")


def needed(script: dict | None, st: dict | None) -> bool:
    """Ставить ли движок перед сборкой (workflow): оценки хватает. Даты проверит сама сборка."""
    v = (script or {}).get("voice") or {}
    return bool(st and script and not live(st) and not v.get("ban") and (v.get("hand") or (v.get("fit") or 0) >= int(st["min_fit"]) and (script.get("bank") or v.get("use"))))


def ask(scripts: list[dict], cfg: dict, day: dt.date, log=print) -> list[dict]:
    """Пробы: шутки запаса взяты по имени, критик их не видел — один его вызов на все (около двух центов). В роликах по датам
    этого вызова нет: там оценка приходит вместе с вечерней."""
    from agents import critic, llm
    from analyze import drive
    ask_cfg, at = {**cfg, "voice": {**(cfg.get("voice") or {}), "enabled": True}}, f"{cfg['drive']['state']}/agents_budget.json"
    spend = llm.Spend(cfg, drive.read_json(at, {}) or {})
    try:
        dec, _ = critic.judge(llm.make_client(), spend, ask_cfg, scripts, [], batch=False)
    except (llm.AgentOff, llm.AgentFailed) as e:
        raise ValueError(f"критик не ответил ({e}) — без его оценки голоса нет") from None
    if spend.rows:
        drive.write_json(at, spend.data)
    out = [judged(s, (dec.get("scores") or {}).get(s["id"])) for s in scripts]
    for s in out:
        v = s.get("voice") or {}
        log(f"  критик о голосе: «{s.get('bank') or s['id']}» — {v.get('fit', '?')} из 3 — {v.get('why') or '—'}")
    log(f"  {spend.summary()}")
    return out


# ------------------------------------------------------------------ слова
def texts(script: dict) -> list[str]:
    from qc import numbers
    return [str(b.get("on_screen") or "").strip() for b in numbers.script(script).get("beats") or [] if b.get("on_screen")][:3]


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", text.lower().replace("’", "'"))


class Take:
    """Три фразы ролика и призыв в конце: движок считает каждую один раз на скорость."""

    def __init__(self, lines: list[str], st: dict, speak=None):
        if len(lines) != 3 or not all(_words(t) for t in lines):
            raise ValueError("в ролике не три строки")
        self.lines, self.st, self.speak, self._made, self._last = lines, st, speak or sound.speak, {}, {}

    def speeds(self) -> list[float]:
        lo, hi = float(self.st["speed"]), float(self.st["speed_max"])
        return [round(min(hi, lo + STEP * k), 3) for k in range(int(round((hi - lo) / STEP + 0.49)) + 1)] if hi > lo else [lo]

    def at(self, speed: float) -> list:
        if speed not in self._made:
            self._made[speed] = [self.speak(sound.clean(t, self.st["say"]), self.st["name"], speed) for t in self.lines]
        return self._made[speed]

    def lens(self, speed: float) -> list[float]:
        return [len(x) / sound.physics.SR for x in self.at(speed)]

    def last(self, speed: float):
        """Призыв в конце: звук или None — его нет в настройках или человек его не записал."""
        text = str(self.st.get("cta") or "").strip()
        if speed not in self._last:
            try:
                self._last[speed] = self.speak(sound.clean(text, self.st["say"]), self.st["name"], speed) if text else None
            except KeyError:                                  # живая запись без этой фразы (audio/live_voice.speaker)
                self._last[speed] = None
        return self._last[speed]

    def need(self) -> dict:
        """Чего голос просит у длин планов (planner/story.layouts)."""
        return {"lens": self.lens(self.speeds()[0]), "most": self.speeds()[-1] / self.speeds()[0]}


def cast(script: dict, st: dict, said: set[str], day: dt.date, log=print) -> tuple["Take | None", str]:
    """Сценарий → (фразы, почему голос) или (None, почему без него). Движок ставится здесь, если его ещё нет; не встал или не
    записал — ролик выходит без голоса."""
    on, why = decide(script, st, said, day)
    if not on:
        return None, why
    try:
        if live(st):
            take = Take(texts(script), st, st["speaker"](texts(script)))
        elif not (sound.ready() or sound.setup(log)):
            return None, "движок голоса не встал"
        else:
            take = Take(texts(script), st)
        take.need()
        return take, why
    except Exception as e:                                    # noqa: BLE001 — голос — дополнение: день из-за него не теряем
        return None, str(e)[:160] if isinstance(e, ValueError) else f"голос не записался ({type(e).__name__})"


WORD_S = 0.15                # первое слово второй надписи — столько после склейки (planner/lines), пока план не собран


def room(need: dict) -> tuple[tuple[float, float], tuple[float, float]]:
    """Длины плана хука и плана «внутри»: ((меньше нельзя и на speed_max), (чтобы никуда не спешить))."""
    (d1, d2, _), most, at = need["lens"], need["most"], WORD_S + WITH_S
    return (START_S[1] + d1 / most + GAP_S - at - LATE_S, at + d2 / most - OVER_S), (START_S[0] + d1 + GAP_S - at, at + d2 + 0.05)


# ------------------------------------------------------------------ когда говорит
def _screens(props: dict) -> list[dict]:
    from planner.lines import _clip_of
    return [sc for sc in props.get("screens") or [] if sc.get("text") and not sc.get("stage")
            and (k := _clip_of(props["clips"], sc)) is not None and k < 3][:3]


def clicks(sfx: list[dict]) -> list[float]:
    return sorted({round(float(x["t"]), 3) for x in sfx or [] if x.get("kind") == "magnet" or (x.get("shut") and not x.get("layer"))})


def timeline(props: dict, sfx: list[dict], take: Take, st: dict) -> dict:
    """Готовый план → {"speed", "click", "phrases": [{"t", "dur", "text"}]}. ValueError — не помещается, с причиной."""
    from planner.script_video import CTA_AT
    fps, total = props["fps"], props["durationInFrames"] / props["fps"]
    scs = _screens(props)
    if [_words(sc["text"]) for sc in scs] != [_words(t) for t in take.lines]:
        raise ValueError("надписи ролика не те, что у голоса")
    shut = next((c for c in props["clips"] if c.get("role") == "close_click"), props["clips"][2])
    a, b = shut["from"] / fps, (shut["from"] + shut["durationInFrames"]) / fps
    every = clicks(sfx)
    main = next((x["t"] for x in sfx or [] if x.get("kind") == "magnet" and not x.get("t3d") and a <= x["t"] < b), None)
    if main is None:
        raise ValueError("щелчка в ролике нет — развязке не за чем встать")
    word = lambda sc: (sc["from"] + ((sc.get("motion") or {}).get("enter") or {}).get("start", 0)) / fps            # noqa: E731
    want2, after = word(scs[1]) + WITH_S, min(max(float(st["after_click_s"]), AFTER_S[0]), AFTER_S[1])
    end = props.get("endFrame") or {}
    button = end["from"] / fps + CTA_AT if end.get("card") and end.get("cta") else None       # нет кнопки — нет и призыва голосом
    why = ""
    for speed in take.speeds():
        d = take.lens(speed)
        t1 = START_S[0] if START_S[0] + d[0] + GAP_S <= want2 + LATE_S else START_S[1]
        t2 = max(want2, t1 + d[0] + GAP_S)
        t3 = main + after
        got = [(t1, d[0]), (t2, d[1]), (t3, d[2])]
        cta = take.last(speed) if button is not None else None
        if cta is not None:
            got.append((max(button + CTA_S, t3 + d[2] + GAP_S), len(cta) / sound.physics.SR))
        over = next((f"щелчок на {x:.2f} с" for x in every for t, n in got if t - ON_S < x < t + n + BEFORE_S), "")
        why = ("вопрос длиннее своего плана" if t2 > want2 + LATE_S else
               "ответ не успевает до щелчка" if t2 + d[1] > main - BEFORE_S or t2 + d[1] + GAP_S > t3 else
               "ответ заходит на развязку" if t2 + d[1] > a + OVER_S else
               "развязка не успевает до конца" if t3 + d[2] > total - END_S else
               "призыв не успевает после развязки" if cta is not None and sum(got[3]) > total - CTA_END_S else
               f"фраза ложится на {over}" if over else "")
        if not why:
            return {"speed": speed, "click": round(main, 3), "phrases": [{"t": round(t, 3), "dur": round(n, 3), "text": s}
                                                                         for (t, n), s in zip(got, [*take.lines, str(st.get("cta") or "").strip()])]}
    raise ValueError(why)


def cues(line: dict, take: Take, st: dict) -> dict:
    """Фразы для сведения (audio/music.render)."""
    said = [*take.at(line["speed"]), take.last(line["speed"])]
    return {"phrases": [{"t": p["t"], "x": x} for p, x in zip(line["phrases"], said)],
            "under_db": float(st["music_under_db"])}


def fits(plan, take: Take, st: dict, shot_of=None) -> str:
    """Помещаются ли фразы в собранный план — до рендера. Щелчки по карте кадров (audio/live_click) и времена надписей
    (planner/lines) сборка посчитает так же, здесь — на копии. Пусто — помещаются."""
    from audio import live_click
    from planner import lines
    props, sfx = copy.deepcopy(plan.props), [dict(x) for x in plan.sfx]
    try:
        if shot_of:
            live_click.place(sfx, props, plan.segments, props["fps"], None, shot_of, log=lambda m: None)
        if getattr(plan, "bpm", None):
            lines.assign(props, plan.segments, sfx, float(plan.bpm))
        timeline(props, sfx, take, st)
        return ""
    except ValueError as e:
        return str(e)


# ------------------------------------------------------------------ музыка под голос
def queue(names: list[str], entries: dict[str, dict], edges=pace.EDGES) -> list[str]:
    """Треки, где может найтись спокойный или средний кусок без пения, — по порядку очереди, не больше LOOK. Что в треке, видно по
    кэшу; новый трек разберём по дороге."""
    def may(n: str) -> bool:
        e = entries.get(n) or {}
        info, long = e.get("lyrics"), e.get("dur")
        if long and _gap(long, [(w[0], w[1]) for w in (info or {}).get("words") or []]) < MIN_S:            # поют или трек короче ролика
            return False
        return pace.of_track(e, edges) in (None, *KINDS)
    return [n for n in names if may(n)][:LOOK]


def suits(track, edges=pace.EDGES) -> bool:
    """Оставить у трека только куски под голос: без пения, спокойные или средние. False — таких нет."""
    from planner import tune
    good = [x for x in tune.pieces(track) if (x.lyrics or {}).get("vocals") is False and pace.kind(x.feel, edges) in KINDS]
    if good:
        tune.use(track, good[0])
        track.others = [x for x in good[1:] if x is not track]
    return bool(good)


# ------------------------------------------------------------------ запись о голосе
def brief(v: dict | None) -> dict:
    """Для памяти и манифеста: был ли голос и почему — потом сравнить удержание (agents/stats)."""
    return {k: v[k] for k in ("on", "name", "speed", "fit", "why") if v and v.get(k) is not None}


def line(v: dict) -> str:
    """Строка отчёта."""
    if not v.get("on"):
        return f"без голоса: {v.get('why') or 'не просили'}"
    num = lambda x: f"{x:.2f}".replace(".", ",")                                       # noqa: E731
    got = v.get("line") or {}
    say = " · ".join(f"{num(p['t'])} с «{p['text'].replace(' / ', ' ')}»" for p in got.get("phrases") or [])
    mix = v.get("mix") or {}
    who = "живой" if v["name"] == live_voice.NAME else v["name"]
    return (f"голос: {who}, скорость {num(got.get('speed') or 1.0)} — {say}; щелчок {num(got.get('click') or 0)} с; {v['why']}"
            + (f"; музыка на {num(-mix['under_db']).rstrip('0').rstrip(',')} дБ тише голоса, ровная (±{num(mix['even'] / 2)} дБ)" if mix else ""))


def main(argv=None) -> int:
    """python -m planner.voice need <scripts> — нужен ли этому запуску движок: строка need=true|false для workflow."""
    import json
    import os
    import sys
    from pathlib import Path
    from zoneinfo import ZoneInfo
    from planner import trial
    what = (argv or sys.argv[1:] or ["need"])[1:2]
    what, cfg = (what or [""])[0], json.loads((Path(__file__).resolve().parent.parent / "config.json").read_text(encoding="utf-8"))
    need = False
    try:
        head, _, rest = what.partition(":")
        rest = rest if head == "preview" else what
        t = trial.parse(rest)
        st = settings(cfg, bool(t and t.get("voice")))
        if t:
            need = bool(st and t.get("voice") and not live(st))
        elif st and not live(st):                             # по сценарию этого дня, записанному вечером
            from analyze import drive
            day = rest.partition(":")[2] if rest.startswith("agents:") else dt.datetime.now(ZoneInfo("Europe/Tallinn")).date().isoformat()
            need = needed((drive.read_json(f"{cfg['drive']['state']}/agents/chosen/{day}.json", None) or {}).get("script"), st)
    except Exception as e:                                    # noqa: BLE001 — сборка поставит движок сама, если он понадобится
        print(f"голос: не узнали заранее ({type(e).__name__})", file=sys.stderr)
    out = f"need={'true' if need else 'false'}"
    print(out)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as f:
            f.write(out + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
