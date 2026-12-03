"""Какую 3D-модель брать для цвета (plaire-3d-open-rig.md, 03.12.2026).

В Plaire/3D лежат старые закрытые `plaire-case-*.glb` и новые `*-open-rig.glb` (створка открывается,
при угле 0° совпадают со старыми один в один). Берём риг; старый файл — только если рига этого цвета нет.
`plaire-case-clay-open-rig.glb` (серая «глина») — только для тестов света, в ролики не идёт.
"""
from __future__ import annotations


def color_of(name: str) -> str | None:
    n = name.lower()
    return "cognac" if "cognac" in n else ("black" if "black" in n else None)


def pick_models(listing: list[dict]) -> dict[str, dict]:
    """listing — файлы папки 3D (rclone lsjson: Name, Size, ID) → {цвет: файл}."""
    best: dict[str, tuple[int, dict]] = {}
    for f in listing:
        n = f["Name"].lower()
        col = color_of(n)
        if not n.endswith(".glb") or "clay" in n or not col:
            continue
        rank = 2 if "open-rig" in n else 1
        if rank > best.get(col, (0, {}))[0]:
            best[col] = (rank, f)
    return {c: f for c, (_, f) in best.items()}
