"""Машинные правки режиссёра-контролёра (задание 17.12 §2.3) → изменённый сценарий для одной пересборки.

Каждая правка — не пожелание, а операция над сценарием:
- swap_shot(beat=n)            — план бита n больше не брать (ctx.bad_shots), подбор кадров заново;
- extend_beat(beat=n, ms=+M)   — бит n длиннее на ⌈M / 500⌉ долей за счёт самого длинного другого бита;
- move_text(beat=n, zone=Z)    — надпись бита n в зону top / bottom безопасной области;
- shorten_text(beat=n)         — короче: для хука — запасной хук, иначе первая фраза; не вышло — без изменений;
- change_transition(to=X)      — склейки zoom_blur / zoom_spin; other_3d — другой вид 3D-перехода (planner/tr3d);
                                 «none» — без 3D-перехода.
Код не придумывает тексты: укорачивает только из того, что уже есть в сценарии; праздничные (locked_text) не трогает.
"""
from __future__ import annotations

import copy
import math

from agents.beats import BEATS

OPS = ("swap_shot", "extend_beat", "move_text", "shorten_text", "change_transition")
CUTS = ("zoom_blur", "zoom_spin")
OTHER_3D = "other_3d"
TRANS = ("t_spin_match", "t_flip_profile", "t_tumble", "t_spiral", "t_toss")
UNIT_MS = 500


def _units(b: dict) -> int:
    return b["beats"][1] - b["beats"][0] + 1


def _renumber(beats: list[dict]) -> None:
    k = 1
    for b in beats:
        u = _units(b)
        b["beats"] = [k, k + u - 1]
        k += u


def _min_units(b: dict) -> int:
    return max(1, math.ceil(BEATS.get(b["role"], {}).get("min_s", 0.5) * 1000 / UNIT_MS))


def _shorter(text: str, backup: str | None, first: bool) -> str | None:
    if first and backup and len(backup.split()) < len(text.split()):
        return backup.strip()
    parts = [p.strip() for p in text.replace(" / ", " ").split(". ") if p.strip()]
    if len(parts) > 1:
        p0 = parts[0]
        return p0 if p0.endswith((".", "?")) else p0 + "."
    return None


def apply(script: dict, fixes: list[dict], cast: list[dict] | None = None,
          tr3d: str | None = None) -> tuple[dict, set, list[str]]:
    """→ (новый сценарий, id планов «не брать», заметки о применённом/пропущенном). tr3d — вид 3D-перехода, который
    режиссёр видел в ролике (hybrid.tr3d)."""
    sc = copy.deepcopy(script)
    beats = sc["beats"]
    bad: set = set()
    notes: list[str] = []
    by_n = {b["n"]: b for b in beats}
    swapped = {int(fx.get("beat") or 0) for fx in fixes or [] if fx.get("op") == "swap_shot"}
    for fx in fixes or []:
        op, n = fx.get("op"), int(fx.get("beat") or 0)
        b = by_n.get(n)
        if op == "swap_shot":
            shot = next((c.get("shot") for c in cast or [] if c.get("n") == n), None)
            if shot:
                bad.add(shot)
                notes.append(f"бит {n}: другой план вместо {next((c.get('file') for c in cast if c.get('n') == n), '?')}")
            else:
                notes.append(f"бит {n}: заменить план нельзя (нет в подборе)")
        elif op == "extend_beat" and b and b["role"] not in ("loop", "a_hard_stop_loop"):
            k = max(1, math.ceil(max(0, int(fx.get("ms") or UNIT_MS)) / UNIT_MS))
            donors = sorted((x for x in beats if x is not b and x["role"] not in ("loop", "a_hard_stop_loop")),
                            key=lambda x: -(_units(x) - _min_units(x)))
            got = 0
            for d in donors:
                take = min(k - got, _units(d) - _min_units(d))
                if take > 0:
                    d["beats"][1] -= take
                    got += take
                if got >= k:
                    break
            if got:
                b["beats"][1] += got
                _renumber(beats)
                notes.append(f"бит {n}: +{got} доли")
            else:
                notes.append(f"бит {n}: удлинить не за счёт чего (все биты на минимуме)")
        elif op == "move_text" and b and n in swapped and any((c.get("n"), bool(c.get("shot"))) == (n, True)
                                                              for c in cast or []):
            # зону режиссёр выбирал по старому кадру (репетиция 22.12: «bottom» — и надпись легла на чехол нового)
            notes.append(f"бит {n}: место надписи — по новому кадру")
        elif op == "move_text" and b and fx.get("zone") in ("top", "bottom"):
            b["text_zone"] = fx["zone"]
            notes.append(f"бит {n}: надпись — {fx['zone']}")
        elif op == "shorten_text" and b and b.get("on_screen") and sc.get("locked_text"):
            # праздничный план (раздел 5 брифа 15.12): тексты не перефразируем и не укорачиваем — этап 3 21.12
            notes.append(f"бит {n}: праздничный текст не меняем — оставлено")
        elif op == "shorten_text" and b and b.get("on_screen") and sc.get("bank"):
            notes.append(f"бит {n}: готовая шутка (agents/bank) — текст не меняем")
        elif op == "shorten_text" and b and b.get("on_screen"):
            new = _shorter(b["on_screen"], sc.get("hook_backup"), n == beats[0]["n"])
            if new and new != b["on_screen"]:
                notes.append(f"бит {n}: «{b['on_screen']}» → «{new}»")
                b["on_screen"] = new
                if n == beats[0]["n"]:
                    sc["hook"] = {**sc["hook"], "text": [new]}
            else:
                notes.append(f"бит {n}: короче без новых слов не сделать — оставлено")
        elif op == "change_transition":
            to = fx.get("to")
            vp = sc.setdefault("visual_pack", {})
            if to in CUTS:
                vp["cut_style"] = to
                notes.append(f"склейки — {to}")
            elif to == "none":
                vp["transition_3d"], sc["tr3d_off"] = None, True
                notes.append("без 3D-перехода")
            elif to == OTHER_3D or (tr3d and to in TRANS):
                if tr3d:
                    sc["tr3d_skip"] = sorted({*(sc.get("tr3d_skip") or []), tr3d})
                notes.append(f"3D-переход — другой вместо «{tr3d}»" if tr3d else "3D-перехода в ролике нет — пропущено")
            elif to in TRANS:
                vp["transition_3d"] = to
                notes.append(f"3D-переход — {to}")
            else:
                notes.append(f"переход {to} не из списка — пропущен")
        elif op in OPS:
            notes.append(f"{op} бит {n}: нет такого бита — пропущено")
    sc["director_fixes"] = notes
    return sc, bad, notes


# Блок 1 (21.12): «не прошёл — пересборка с запретом причины». Режиссёр не всегда даёт правку; провал хука
# (нет движения, первый кадр не объясняет товар, хук не показывает пользу) — запрещаем план хука
HOOK_FAILS = ("first_2s_has_motion", "first_frame_explains_product", "hook_states_benefit")


def from_failed(failed: list[str] | None) -> list[dict]:
    """Правки из ключей провала, когда режиссёр правок не дал. → [{"op", "beat"}] или []."""
    return [{"op": "swap_shot", "beat": 1}] if set(failed or ()) & set(HOOK_FAILS) else []
