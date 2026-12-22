"""Запас готовых сценариев (22.12): `agents/bank.json` — шутки в три кадра, написанные и проверенные заранее, без API.

Каждый — «открыли → внутри два → закрыли на магнит»: развязка шутки приходится на щелчок (формат `punchline`).
Вечером до `per_day` из них идут к критику вместе с кандидатами сценариста — тот же вызов, побеждает лучший. Сценарист
или критик не дали победителя — ролик дня по сценарию из запаса, а не по одинаковому шаблону daily_format.

Каждый сценарий показывается один раз: память `_autoedit_state/agents/bank.json` {"used": {id: дата}, "offered":
{id: сколько раз предлагали}} и ролики из used.json (id сценария — `<дата>_bank_<id>_<цвет>`). Выбор не случайный: порядок файла, предложенные и не выбранные — в конец очереди; цвет и
мир — из разрешённых на день (ротация, цвет через день); проверки кода — те же, что у сценариста (agents/checks).
"""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

from agents import checks as chk
from agents import formats as fm

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "agents/bank.json"
MEMORY = "agents/bank.json"          # в _autoedit_state на Диске
FORMAT = "punchline"
UNITS = (5, 4, 5, 2)                 # хук, внутри, развязка (с карточкой конца), луп — 16 долей
# проверкам готового ролика: игра слов вместо «пользы» в хуке задумана
NOTE = ("The on-screen text is one finished joke in three lines on purpose: the setup while the case opens, the count "
        "of what is inside, the punchline on the magnet click. Judge legibility and whether each line fits its shot, "
        "do not require the hook to state a benefit and never request shorten_text.")
VISUAL = {"layout": "L1", "text_anim": "reveal", "pace": "medium", "transition_3d": "none"}


def settings(cfg: dict) -> dict | None:
    b = (cfg.get("agents") or {}).get("bank") or {}
    return b if b.get("enabled") and FORMAT in fm.catalogue(cfg) else None


def items() -> list[dict]:
    return json.loads(FILE.read_text(encoding="utf-8"))["scripts"]


def raw(e: dict, cfg: dict, color: str, world: str) -> dict:
    """Запись запаса → кандидат в той же форме, что отдаёт сценарист (дальше writer.to_script и checks.check)."""
    skel = fm.catalogue(cfg)[FORMAT]["skeleton"]
    cap = f"{e['caption']} plaire.eu #plaire #condomcase {e['tag']}"
    return {"format": FORMAT, "color": color, "world": world, "hook_mechanic": e["mechanic"], "hook_options": [],
            "hook": e["hook"], "hook_backup": "", "angle": e["angle"],
            "beats": [{"role": r, "need": nds[0] if nds else "none", "units": u, "on_screen": t}
                      for (r, nds), u, t in zip(skel, UNITS, (e["hook"], e["inside"], e["end"], ""))],
            "visual_pack": {**VISUAL, "cut_style": ("zoom_blur", "zoom_spin")[sum(map(ord, e["id"])) % 2]}, "captions": {"tiktok": cap, "instagram": cap, "pinned_comment": e["pinned"]},
            "why": f"запас «{e['id']}»"}


def script(e: dict, c: dict, cfg: dict, day: dt.date) -> dict:
    """Сценарий монтажа из записи запаса. В последнем бите закрытие чехла обязано быть в кадре (qc/claims.of_beat)."""
    from agents import writer
    sc = writer.to_script(c, cfg, day, 0)
    return {**sc, "id": f"{day.isoformat()}_bank_{e['id']}_{c['color']}", "bank": e["id"],
            "beats": [{**b, "shows": ["shut"]} if b["role"] == "close_click" else b for b in sc["beats"]]}


def shown(days: list[dict], day: dt.date) -> dict:
    """{id: дата} сценариев запаса, по которым ролик уже вышел (used.json), кроме самого этого дня."""
    out = {}
    for d in days or []:
        for h in d.get("hooks") or []:
            m = re.search(r"_bank_([a-z0-9]+)_", str(h or ""))
            if m and d.get("date") != day.isoformat():
                out[m[1]] = d.get("date")
    return out


def queue(mem: dict, day: dt.date, days: list[dict] | None = None) -> list[dict]:
    """Ещё не показанные: сначала те, что реже предлагали; дальше — порядок файла."""
    used, seen = {**(mem.get("used") or {}), **shown(days or [], day)}, mem.get("offered") or {}
    return [e for _, _, e in sorted(((seen.get(e["id"], 0), i, e) for i, e in enumerate(items())
                                     if used.get(e["id"]) in (None, day.isoformat())), key=lambda x: x[:2])]


def build(cfg: dict, state: dict, day: dt.date, e: dict, places: list[tuple]) -> tuple[dict, dict] | None:
    """Одна запись запаса в первом месте (цвет, мир), где она проходит все проверки кода. → (кандидат, сценарий)."""
    if not places:
        return None
    k = day.toordinal() % len(places)                                  # мир — по очереди, без случайности
    # тестовые прогоны зритель не видел: шутка, которую только проверяли, не «похожа на прошлый ролик»
    old = [r for r in state["archive"] if r.get("origin") != "test"]
    for _, color, world in places[k:] + places[:k]:
        if e.get("colors") and color not in e["colors"]:
            continue
        c = raw(e, cfg, color, world)
        errs, sc = chk.check(c, script(e, c, cfg, day), cfg, state["shots"], places, old)
        if not errs:
            return c, sc
    return None


def offer(cfg: dict, state: dict, day: dt.date, allowed: list[tuple], n: int) -> list[tuple[dict, dict]]:
    """До n сценариев запаса, прошедших все проверки кода на этот день. → [(кандидат, сценарий)]."""
    places, out = [tuple(a) for a in allowed if a[0] == FORMAT], []
    if not places or n <= 0:
        return []
    for e in queue(state.get("bank") or {}, day, (state.get("used") or {}).get("days")):
        got = build(cfg, state, day, e, places)
        if got:
            out.append(got)
        if len(out) >= n:
            break
    return out


def anywhere(cfg: dict, state: dict, avoid: str | None) -> list[tuple]:
    """Где формат запаса вообще собирается — для запасного выхода: без ротации форматов, но цвет — не вчерашний."""
    fmt = fm.catalogue(cfg)[FORMAT]
    ok = [(FORMAT, c, w) for c in ("cognac", "black") for w in fm.worlds_of(fmt)
          if fm.feasible(state["shots"], FORMAT, fmt, c, w)[0]]
    return [a for a in ok if a[1] != avoid] or ok


def fallback(cfg: dict, state: dict, day: dt.date, out: dict, log: list[str]) -> dict:
    """Победителя нет — сценарий из запаса: лучший по оценке критика, если он их видел, иначе первый в очереди."""
    b = settings(cfg)
    if not b or not b.get("fallback") or out.get("winner"):
        return out
    rows = (out.get("critic") or {}).get("scores") or {}
    from agents import critic
    got = [c["script"] for c in out.get("candidates") or [] if c.get("passed") and (c.get("script") or {}).get("bank")]
    got.sort(key=lambda s: -critic.total(rows.get(s["id"]) or {}))
    if not got:
        opts = fm.options(cfg, state["shots"], state["used"].get("days", []), day, state.get("near"))
        got = [s for _, s in offer(cfg, state, day, anywhere(cfg, state, opts.get("avoid_color")), 1)]
    if not got:
        log.append("Запас сценариев: ни один не подошёл — утром шаблон daily_format")
        return out
    sc = got[0]
    log.append(f"Запас сценариев: победителя нет ({out.get('why') or '—'}) — берём «{sc['bank']}»: "
               + " → ".join(f"«{x['on_screen']}»" for x in sc["beats"] if x.get("on_screen")))
    return {**out, "winner": sc["id"], "script": sc, "from_bank": sc["bank"]}


def alternate(cfg: dict, state: dict, day: dt.date, sc: dict) -> dict:
    """Утром: вчера вышел ролик с чехлом того же цвета — тот же сценарий с чехлом другого цвета, без API (и шутка из
    запаса, и сценарий сценариста). Вечером вчерашнего ролика могло ещё не быть (запуск вручную, опоздание GitHub).
    Кадров другого цвета нет — сценарий как был."""
    prev = fm.last_color((state.get("used") or {}).get("days") or [], state["shots"], day)
    if prev is None or prev != sc.get("color"):
        return sc
    e = next((x for x in items() if x["id"] == sc.get("bank")), None)
    if not e:
        return chk.recolour(sc, cfg, state["shots"], "cognac" if prev == "black" else "black") or sc
    got = build(cfg, state, day, e, [a for a in anywhere(cfg, state, prev) if a[1] != prev])
    return {**got[1], **{k: sc[k] for k in ("critic_scores", "novelty_score") if k in sc}} if got else sc


def spare(cfg: dict, state: dict, day: dt.date, sc: dict) -> dict | None:
    """Утром: сценарий дня может не встать на кадры или треки — запасной из запаса того же цвета (до шаблона)."""
    b = settings(cfg)
    if not b or not b.get("fallback") or sc.get("bank"):
        return None
    same = [a for a in anywhere(cfg, state, None) if a[1] == sc.get("color")]
    return next((s for _, s in offer(cfg, state, day, same, 1)), None)


def remember(mem: dict, offered: list[str] | None, script: dict | None, day: dt.date) -> dict:
    """Память после запуска: кого предлагали критику и по какому сценарию выйдет ролик этого дня."""
    mem = {"used": dict(mem.get("used") or {}), "offered": dict(mem.get("offered") or {})}
    for i in offered or []:
        mem["offered"][i] = mem["offered"].get(i, 0) + 1
    won = (script or {}).get("bank")
    for i in [i for i, d in mem["used"].items() if d == day.isoformat() and i != won]:
        del mem["used"][i]                                             # сценарий этого дня переписали — снова свободен
    if won:
        mem["used"][won] = day.isoformat()
    return mem
