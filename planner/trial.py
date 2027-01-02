"""Пробы: один и тот же сценарий на разной музыке — чтобы разницу было видно и слышно.

Бриф владельца 31.12: «3 пробы через videos.yml: на спокойном, среднем и энергичном треке из Music, с одним и тем же
сценарием». Запуск: «Ролики (вручную)», поле scripts — `preview:try:<шутка запаса>[@сцена]:calm,medium,energetic`. Вместо
характера можно назвать кусок имени файла музыки.

Пробы озвучки: `preview:try:<шутка>[@сцена],<шутка>[@сцена]…:voice` — критик ставит шуткам voice_fit (один вызов на все), и голос
получают только те, где он уместен (planner/voice); `:pair` — то же, и рядом с озвученным роликом лежит он же без голоса.

Проба плавного замедления (qc/seen.ease, владелец 01.01 «Делай 3,4 пункт»): `:smooth` в конце — `preview:try:<шутка>[@сцена]:<трек>:smooth`;
тот же запуск без него — тот же ролик обычным ходом.

Проба первой секунды (planner/first, бриф 01.01.2027): `:first` в конце, можно вместе с `:smooth`; без него — старое начало.

Проба дубля, где чехол держат у верха кадра: `:short` — вопрос гаснет, когда чехол раскрывают, ответ ждёт, пока его место свободно
(planner/story.give_way); вместе с `:first` начало чуть раньше обычного (SOONER): короткий вопрос надо успеть прочесть.

Только здесь действует `preview: true` у новых возможностей (music.accents, music.pace, voice — если о голосе просили): остальные превью собирают ролики,
которые потом выходят в свой день, и там новое включает только `enabled`. Проба ложится в Done/_agents_TEST, дня у неё нет,
в память роликов она не пишется.
"""
from __future__ import annotations

import copy
from contextlib import contextmanager

from audio import pace

TAILS = ("smooth", "first", "short")   # что ещё включить в этой пробе: хвосты после треков
SOONER = {"inside_by_s": 1.05, "closed_max_s": 0.2}          # :short — ворота первой секунды этой пробы
GROUP = "try"              # пробы — не ролики одного дня: на «одинаковые кадры» друг с другом не сверяются


def room(cfg: dict, yes: bool) -> dict:
    """Чехол у верха кадра: надпись уступает ему место (planner/story.give_way), а начало — чуть раньше обычного (SOONER).
    → настройки этого запуска."""
    from planner import story
    story.WAY["on"] = yes
    return {**cfg, "first_second": {**(cfg.get("first_second") or {}), **SOONER}} if yes else cfg


@contextmanager
def tight(cfg: dict, yes: bool):
    """То же — на один выбор (agents/evening.pick): следующий сценарий собирается уже как обычно."""
    from planner import first
    was = copy.deepcopy(first.STATE)
    try:
        if yes:
            first.use(room(cfg, True))
        yield
    finally:
        room(cfg, False)
        first.STATE.update(was)


def parse(arg) -> dict | None:
    """«try:phone@black_desk:calm,energetic» → {"bank", "scene", "tracks"}; «try:notawallet,pov:voice» → {"voice", "pair", "jokes"}.
    None — это не проба."""
    head, _, rest = str(arg or "").partition(":")
    if head != "try":
        return None
    extra = {}
    while (tail := rest.rpartition(":"))[2] in TAILS:
        rest, extra = tail[0], {tail[2]: True, **extra}
    what, _, how = rest.partition(":")
    jokes = [(n.strip(), s.strip() or None) for n, _, s in (x.partition("@") for x in what.split(",")) if n.strip()]
    said = how.strip() in ("voice", "pair")
    if not jokes or (len(jokes) > 1 and not said):
        raise ValueError("проба: какая шутка? preview:try:<id из agents/bank.json>[@сцена]:calm,medium,energetic или "
                         "preview:try:<id>[@сцена],<id>[@сцена]:voice")
    if said:
        return {"voice": True, "pair": how.strip() == "pair", "jokes": jokes, **extra}
    return {**extra, "bank": jokes[0][0], "scene": jokes[0][1], "tracks": [x.strip() for x in how.split(",") if x.strip()] or list(pace.KINDS)}


def voice(cfg: dict, t: dict | None) -> dict | None:
    """Озвучка этого запуска (planner/voice.settings). Проба на музыке — без голоса, хотя в роликах дня он включён: 1.01 такая
    проба упала, потому что искала несколько шуток для голоса."""
    from planner import voice as v
    return v.settings(cfg, bool(t and t.get("voice"))) if not t or t.get("voice") else None


def scripts(t: dict, sc: dict) -> list[dict]:
    """Один сценарий — столько роликов, сколько названо треков. Названа и сцена — проба остаётся в ней (story.cast): 1.01 машину
    только что показывали, подбор ушёл к столу с экраном, и сравнивать старое начало с новым стало не на чем."""
    return [{**sc, "id": f"{sc['id']}_{i}", "take_id": sc["id"], "compare_group": GROUP, "try_track": x,
             **({"stay": True} if t.get("scene") else {})} for i, x in enumerate(t["tracks"], 1)]


def pinned(want: str | None, ready: list[str]) -> list[str]:
    """Треки, которыми проба и ограничена: назвали кусок имени файла — другая музыка не заиграет, даже если склейки легли мимо
    ударов (1.01: пару «старое начало — новое» собрало на двух разных песнях). Просили характер или день — не ограничиваем."""
    if not want or want in pace.KINDS:
        return []
    if not ready:
        raise ValueError(f"проба: трека с «{want}» в имени в папке Music нет")
    return list(ready)


def queue(want: str, names: list[str], kinds: dict[str, str | None]) -> list[str]:
    """Треки этой пробы по порядку очереди: нужного характера или с таким куском имени."""
    return [n for n in names if (kinds.get(n) == want if want in pace.KINDS else want.lower() in n.lower())]
