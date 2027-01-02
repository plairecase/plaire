"""Тот же ролик на другой музыке.

Владелец 02.01.2027: «Поменяй музыку на ролике 2 января». Ролик смонтирован под удары своей песни, поэтому его собираем заново, а
меняется только она: дубли, надписи, 3D-сцена в конце и режимы (плавное замедление, первая секунда) — как у прежнего. Другую песню
ищем того же темпа: тогда и склейки остаются на своих местах.

Запуск: «Ролики (вручную)», поле scripts — `preview:agents:2027-01-02:other` (любая другая песня) или кусок имени файла вместо
`other`. Потом `config.releases` и проверка готовых роликов: на сегодняшний день новая сборка ложится в ту же папку
(planner/release.swap), описания остаются.
"""
from __future__ import annotations

import re

from qc import seen

OTHER = "other"
FAR = 9999.0               # дубля длиннее не бывает
NEAR = 0.03                # темп отличается меньше — такты той же длины, склейки там же (вдвое быстрее и медленнее — тоже)


def parse(arg) -> tuple[str, str] | None:
    """«agents:2027-01-02:other» → ("2027-01-02", "other"); None — обычный запуск."""
    m = re.fullmatch(r"agents:(\d{4}-\d\d-\d\d):(.+)", str(arg or "").strip())
    return (m[1], m[2].strip()) if m else None


def read(drive, cfg: dict, day: str, want: str) -> dict:
    """Что взять от прежнего ролика этого дня — из записи о нём (release.keep)."""
    from planner import release
    name = release.planned(cfg).get(day)
    p = release._note(drive, cfg, name, day) if name else None
    if not p:
        raise SystemExit(f"Другая музыка: готового ролика на {day} нет (config.releases)")
    return {**old(p, want), "busy": songs(drive, cfg, day)}


def songs(drive, cfg: dict, day: str) -> set[str]:
    """Песни роликов, что уже стоят на других днях: 02.01 новой песней 2 января стала та, что выходит 10-го."""
    from planner import release
    out = set()
    for date, name in release.planned(cfg).items():
        if date != day and release.PREVIEW.fullmatch(name):
            out |= {t for t in ((release._note(drive, cfg, name, date) or {}).get("memory") or {}).get("tracks") or [] if t}
    return out


def old(p: dict, want: str) -> dict:
    it, mem = p["item"], p["memory"]
    cast = it.get("cast") or []
    names = [str(c.get("file") or "") for c in cast]
    return {"want": want, "film": p["made"], "track": (mem.get("tracks") or [None])[0], "bpm": float(it.get("beat_grid_bpm") or 0) or None,
            "script": it.get("script_id"), "takes": {seen.base(n) for n in names if n and not n.startswith("lib3d/")},
            "three": {str(c.get("shot")).split(":", 1)[1] for c in cast if str(c.get("shot")).startswith("lib3d:")},
            "segments": list(mem.get("segments") or []), "busy": set(),
            "smooth": any("~slow" in n for n in names), "first": bool((mem.get("first") or {}).get("on")),
            "cast": [(n, c.get("in")) for n, c in zip(names, cast)], "cuts": [b.get("cut_s") for b in it.get("beats_timeline") or []]}


def modes(cfg: dict, was: dict) -> dict:
    """Настройки, с которыми собирали прежний ролик: включённое позже поменяло бы и начало, и замедление, а просили — музыку."""
    return {**cfg, "first_second": {**(cfg.get("first_second") or {}), "enabled": was["first"]}}


def shots(all_: list[dict], was: dict) -> list[dict]:
    return [s for s in all_ if seen.base(s["file"]["name"]) in was["takes"]]


def clips(lib3d: dict, was: dict) -> dict:
    """3D-сцена в конце — та же. Её не было (упаковка — съёмка за переходом) — библиотека как есть."""
    mine = {k for k in lib3d if k in was["three"]}
    return {k: v for k, v in lib3d.items() if k in mine or not k.startswith("sc_")} if mine else lib3d


def days(seen_: list[dict], was: dict) -> list[dict]:
    """Память без самого этого ролика и без дублей остальных: съёмка уже выбрана, «отдыхать» ей незачем. Песни и переходы соседей —
    как есть."""
    gone = ("first_shots", "shots", "segments")
    return [{k: v for k, v in d.items() if k not in gone} for d in seen_ if d.get("film") != was["film"]]


def hold(was: dict) -> dict[str, list[tuple[float, float]]]:
    """Те же секунды дублей: всё, кроме прежних кусков, — «недавно показывали» (agents/caster.overlap). {файл: [(от, до)]}."""
    cuts: dict[str, list[tuple[float, float]]] = {}
    for x in was["segments"]:
        fid, _, span = x.rpartition("#")
        a, b = map(float, re.fullmatch(r"(-?[\d.]+)-(-?[\d.]+)", span).groups())
        cuts.setdefault(fid, []).append((a, b))
    out = {}
    for fid, spans in cuts.items():
        at, out[fid] = -FAR, []
        for a, b in sorted(spans):
            if a > at:
                out[fid].append((at, a))
            at = max(at, b)
        out[fid].append((at, FAR))
    return out


def bpm(entry: dict) -> float | None:
    """Темп трека по его долям."""
    b = entry.get("beats") or []
    step = sorted(y - x for x, y in zip(b, b[1:]))
    return 60.0 / step[len(step) // 2] if step and step[len(step) // 2] > 0 else None


def near(x: float | None, want: float | None) -> bool:
    return bool(x and want) and any(abs(x * k / want - 1) <= NEAR for k in (1, 2, 0.5))


def tracks(names: list[str], entries: dict[str, dict], was: dict) -> list[str]:
    """Песни по порядку: прежней нет, как и тех, что стоят на других днях; сначала того же темпа, внутри — как рассудило разнообразие
    (audio/variety). Назван кусок имени — только она."""
    left = [n for n in names if n != was["track"]]
    if was["want"] != OTHER:
        left = [n for n in left if was["want"].lower() in n.lower()]
        if not left:
            raise SystemExit(f"Другая музыка: трека с «{was['want']}» в имени в папке Music нет (или он и звучит сейчас)")
        return left
    return sorted([n for n in left if n not in was["busy"]] or left, key=lambda n: not near(bpm(entries.get(n) or {}), was["bpm"]))


def differs(was: dict, cast: list[tuple[str, float]], cuts: list[float]) -> list[str]:
    """Что, кроме музыки, вышло не так, как в прежнем ролике."""
    bad = []
    if [n for n, _ in cast] != [n for n, _ in was["cast"]]:
        bad.append("другие дубли: " + " → ".join(n.rsplit("/", 1)[-1] for n, _ in cast))
    elif moved := [f"{n.rsplit('/', 1)[-1]} с {b:.2f} вместо {a:.2f} с" for (n, b), (_, a) in zip(cast, was["cast"]) if a is not None and abs(b - a) > 0.3]:
        bad.append("другой кусок дубля: " + ", ".join(moved))
    if len(cuts) == len(was["cuts"]) and (far := max((abs(x - y) for x, y in zip(cuts, was["cuts"]) if None not in (x, y)), default=0)) > 0.25:
        bad.append(f"склейки сдвинулись до {far:.2f} с")
    return bad


def told(was: dict, made: str, it: dict, track: str) -> str:
    """Строка отчёта: что на что сменили и осталось ли остальное прежним."""
    off = differs(was, [(str(c.get("file")), c.get("in")) for c in it.get("cast") or []], [b.get("cut_s") for b in it.get("beats_timeline") or []])
    return f"другая музыка: {was['film']} → {made}, {was['track']} → {track}; " + ("; ".join(off) or "кадры и склейки те же")
