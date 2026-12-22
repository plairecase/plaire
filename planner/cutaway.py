"""3D-перебивка (22.12): одна короткая сцена Blender без надписи перед последним битом — внутри → сцена → щелчок.

Сценарии стали короткими (хук, «что внутри», закрытие), а гибрид (planner/hybrid) держит 3D меньше половины ролика и
ставит сцену только с пяти битов: ни десяток сцен библиотеки, ни сцены с физикой в ролики дня больше не попадали.
Перебивка занимает один такт музыки — склейки остаются на сильных долях. Если ролик выходит длиннее good_total_s,
полтакта она берёт у бита перед ней (его надпись успевает прочитаться, её утверждение по-прежнему видно); длиннее
max_total_s ролик не делаем — тогда он без перебивки.

Хук, тексты, кадры сценария и финал с закрытием и логотипом не меняются. Сцен с открытием чехла здесь нет (владелец
19.12: «3д съемки где открывается чехол уже в 12 видео подряд»). Нет подходящей сцены — ролик как был.
Включается config.json → hybrid.cutaway: enabled (ролик дня) или preview (только тестовые прогоны).
"""
from __future__ import annotations

from agents.beats import BEATS, reading_s
from qc import claims as claims_mod

BEAT_N = 9                 # номер бита для режиссёра: в сценарии такого нет — «заменить план» меняет только сцену
MIN_S, MAX_S = 1.35, 2.5   # короче — сцену не успеть рассмотреть, длиннее — ролик стоит
GOOD_TOTAL_S, MAX_TOTAL_S = 10.2, 11.1
REST_DAYS = 2              # сцену с новым чехлом берём раньше прежних, если её не было последние два ролика дня
MAX_BEATS = 4              # с пяти битов сцену в середину ставит сам гибрид
NOTE = ("Beat 9 is a short wordless 3D motion shot (cases falling, stacking, spinning or gliding on a sunlit plaster "
        "set, sometimes several cases of both colours) placed on purpose between two real shots: it is a cutaway, not a "
        "change of location. Do not fail one_location, one colour or shots_feel_continuous for it.")


def settings(cfg: dict, preview: bool) -> dict | None:
    c = ((cfg or {}).get("hybrid") or {}).get("cutaway") or {}
    if not (c.get("enabled") or (preview and c.get("preview"))):
        return None
    return {"good_total_s": float(c.get("good_total_s") or GOOD_TOTAL_S),
            "max_total_s": float(c.get("max_total_s") or MAX_TOTAL_S)}


def length(unit: float, bpm: float) -> int:
    """Длина сцены в шагах сетки сценария: такт; такт длиннее MAX_S — полтакта; не вышло — 0."""
    for n in (4, 2):
        k = round(n * 60.0 / bpm / unit)
        if k and MIN_S <= k * unit <= MAX_S:
            return k
    return 0


def _shorter(ch: dict, dur: float, min_text_s: float) -> bool:
    """Бит перед сценой останется целым, если отдаст хвост: надпись читается, её утверждение видно."""
    b, txt = ch["beat"], ch["beat"].get("on_screen") or ""
    if dur + 1e-6 < max(BEATS.get(b["role"], {}).get("min_s", 0.5), max(min_text_s, reading_s(txt)) if txt else 0.0):
        return False
    sh = ch["shot"]["shot"]
    return not sh.get("inside") or all(claims_mod.shot_ok(c, sh, ch["src_start"], ch["src_start"] + dur)
                                       for c in claims_mod.by_frames(txt))


def _scene(lib: dict, color: str, dur: float, sid: str, recent: dict, skip: set) -> tuple[str, dict] | None:
    """Сцена для перебивки: сначала с новым чехлом (файлы …_v3) — тот же чехол, что в пролёте; потом любая."""
    from planner import hybrid
    last = max(recent.values(), default=0)
    fresh = {k: e for k, e in lib.items() if "_v3" in str(e.get("file"))}
    rest = {s for s, day in recent.items() if day > last - REST_DAYS}
    return hybrid.scene_pick(fresh, color, dur, "", sid, recent, skip=skip | rest) \
        or hybrid.scene_pick(lib, color, dur, "", sid, recent, skip=skip)


def insert(script: dict, cast: dict, unit: float, bpm: float, ctx) -> tuple[dict, dict, str | None]:
    """Поставить сцену перед последним битом подбора. → (сценарий, подбор, замечание в отчёт); без сцены — те же."""
    cfg, chosen = getattr(ctx, "cutaway", None), cast.get("chosen") or []
    if not cfg or not 3 <= len(chosen) <= MAX_BEATS or script.get("_xmas") or script.get("locked_text"):
        return script, cast, None
    from planner import hybrid
    last, prev = chosen[-1]["beat"], chosen[-2]
    if last["role"] not in hybrid.REVEAL and claims_mod.fits_3d(last.get("on_screen") or "", "end"):
        return script, cast, None                             # последний бит гибрид отдаст 3D-финалу — 3D уже есть
    k, take = length(unit, bpm), 0
    if not k:
        return script, cast, f"3D-перебивка: такт {240.0 / bpm:.1f} с — сцене не подходит"
    loop = cast.get("loop")
    total = sum(c["dur"] for c in chosen) + ((loop["beats"][1] - loop["beats"][0] + 1) * unit if loop else 0.0)
    if total + k * unit > cfg["good_total_s"] + 1e-6:
        half = max(1, round(2 * 60.0 / bpm / unit))
        min_text = float((getattr(ctx, "block2", None) or {}).get("text_min_s") or 0.0)
        take = half if _shorter(prev, prev["dur"] - half * unit, min_text) else 0
    if total + (k - take) * unit > cfg["max_total_s"] + 1e-6:
        return script, cast, f"3D-перебивка: на {bpm:.0f} BPM ролик вышел бы длиннее {cfg['max_total_s']:g} с — без неё"
    bad = {str(x).split(":", 1)[1].rsplit("_", 1)[0] for x in getattr(ctx, "bad_shots", None) or ()
           if str(x).startswith("lib3d:")}
    got = _scene(getattr(ctx, "lib3d", None) or {}, cast["color"], k * unit, script.get("id", ""),
                 getattr(ctx, "recent_scenes", None) or {}, set(hybrid.OPEN_SCENES) | bad)
    if not got:
        return script, cast, f"3D-перебивка: нет сцены цвета {cast['color']} на {k * unit:.1f} с"
    cid, e = got
    beat = {"n": BEAT_N, "role": "feature", "on_screen": None, "shot_need": {"need": "scene3d"}, "beats": [1, k]}
    shot = {"file": {"id": "lib3d", "name": f"lib3d/{e['file']}", "probe": {"hdr": False}},
            "shot": {"id": f"lib3d:{cid}", "start": 0.0, "end": e.get("frames", 75) / e.get("fps", 30), "metrics": {},
                     "vision": {"color": cast["color"], "world": cast["world"], "setting": "3d", "hands": "none",
                                "case_bbox": [0.0, 0.0, 1.0, 1.0]}}}
    scene = {"beat": beat, "shot": shot, "dur": k * unit, "src_start": 0.0, "need": "scene3d", "fresh_overlap": 0,
             "guest": True, "lib3d": (cid, e)}
    out = chosen[:-2] + [{**prev, "dur": prev["dur"] - take * unit}, scene, chosen[-1]]
    beats, at = [], 1
    for b in script["beats"]:
        if b["n"] == last["n"]:
            beats.append({**beat, "beats": [at, at + k - 1]})
            at += k
        u = b["beats"][1] - b["beats"][0] + 1 - (take if b["n"] == prev["beat"]["n"] else 0)
        beats.append({**b, "beats": [at, at + u - 1]})
        at += u
    note = f"3D-перебивка: «{cid}» ({(e.get('desc') or '')[:60]}), {k * unit:.1f} с перед битом {last['n']}" + (
        f"; {take * unit:.1f} с — от бита {prev['beat']['n']}" if take else "")
    return {**script, "beats": beats}, {**cast, "chosen": out}, note
