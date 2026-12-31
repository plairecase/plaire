"""Пробы: один и тот же сценарий на разной музыке — чтобы разницу было видно и слышно.

Бриф владельца 31.12: «3 пробы через videos.yml: на спокойном, среднем и энергичном треке из Music, с одним и тем же
сценарием». Запуск: «Ролики (вручную)», поле scripts — `preview:try:<шутка запаса>[@сцена]:calm,medium,energetic`. Вместо
характера можно назвать кусок имени файла музыки.

Только здесь действует `preview: true` у новых возможностей (music.accents, music.pace): остальные превью собирают ролики,
которые потом выходят в свой день, и там новое включает только `enabled`. Проба ложится в Done/_agents_TEST, дня у неё нет,
в память роликов она не пишется.
"""
from __future__ import annotations

from audio import pace

GROUP = "try"              # пробы — не ролики одного дня: на «одинаковые кадры» друг с другом не сверяются


def parse(arg) -> dict | None:
    """«try:phone@black_desk:calm,energetic» → {"bank", "scene", "tracks"}; None — это не проба."""
    head, _, rest = str(arg or "").partition(":")
    if head != "try":
        return None
    what, _, tracks = rest.partition(":")
    name, _, scene = what.partition("@")
    if not name.strip():
        raise ValueError("проба: какая шутка? preview:try:<id из agents/bank.json>[@сцена]:calm,medium,energetic")
    return {"bank": name.strip(), "scene": scene.strip() or None, "tracks": [x.strip() for x in tracks.split(",") if x.strip()] or list(pace.KINDS)}


def scripts(t: dict, sc: dict) -> list[dict]:
    """Один сценарий — столько роликов, сколько названо треков."""
    return [{**sc, "id": f"{sc['id']}_{i}", "take_id": sc["id"], "compare_group": GROUP, "try_track": x} for i, x in enumerate(t["tracks"], 1)]


def queue(want: str, names: list[str], kinds: dict[str, str | None]) -> list[str]:
    """Треки этой пробы по порядку очереди: нужного характера или с таким куском имени."""
    return [n for n in names if (kinds.get(n) == want if want in pace.KINDS else want.lower() in n.lower())]
