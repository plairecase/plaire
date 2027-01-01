"""Ролики собираются на дни вперёд, чтобы их успели посмотреть до публикации (владелец 25.12: «Делай первый» — раз в неделю
смотреть ролики на неделю вперёд).

Каждую ночь ролик на сегодня уже готов, и система собирает не его, а ролик на первый свободный день впереди (config.ahead.days):
сценарий пишет agents/evening, ролик собирает videos.yml (preview:agents:<дата>) — по цене прежнего ролика дня. Прошёл ворота
качества — назначен на свой день (assign). Следующей ночью planner/release кладёт его в папку этого дня, а в свой день он выходит.
Раз в неделю новые ролики смотрят глазами: хороший получает строку в config.releases, слабому собирают замену — выходит последняя
удачная сборка дня. Не посмотрели — выходит то, что прошло ворота, как выходило бы и так.

Владелец убрал папку ролика или выложил его раньше — на этот день ролик больше не выходит (refuse): день снова свободен, и ночью
на него соберут другой.

Запись — _autoedit_state/film/ahead.json: {"days": {дата: проба}, "off": {дата: [пробы, которые в этот день не выйдут]}}.
"""
from __future__ import annotations

import datetime as dt
import re

AT, NAME = "film", "ahead.json"


def _read(drive, cfg: dict) -> dict:
    folder = f"{cfg['drive']['state']}/{AT}"
    got = drive.read_json(f"{folder}/{NAME}", None)
    # «нет такого файла» Диск отвечает и когда занят; без записи готовый ролик пропал бы из плана — переспрашиваем
    if got is None and any(f["Name"] == NAME for f in drive.list_files(folder, missing_ok=True)):
        got = drive.read_json(f"{folder}/{NAME}", None)
        if got is None:
            raise RuntimeError(f"{NAME} на Диске есть, но не прочитался")
    return {"days": {}, "off": {}, **(got or {})}


def _write(drive, cfg: dict, got: dict, today: dt.date) -> None:
    first = (today - dt.timedelta(days=30)).isoformat()
    drive.write_json(f"{cfg['drive']['state']}/{AT}/{NAME}", {k: {d: x for d, x in sorted(got[k].items()) if d >= first} for k in ("days", "off")})


def load(drive, cfg: dict) -> dict:
    """Настройки, где в releases есть и то, что система назначила сама. Строка из config главнее; снятый ролик не выходит."""
    got = _read(drive, cfg)
    live = lambda rows: {d: x for d, x in rows.items() if x not in got["off"].get(d, [])}                 # noqa: E731
    return {**cfg, "releases": {**live(got["days"]), **live(cfg.get("releases") or {})}, "releases_own": live(cfg.get("releases") or {})}


def assign(drive, cfg: dict, day: dt.date, film: str, today: dt.date, log=print) -> None:
    """Сборка на этот день прошла ворота: выйдет она, если человек не назначит другую."""
    got = _read(drive, cfg)
    got["days"][day.isoformat()] = film
    _write(drive, cfg, got, today)
    own = (cfg.get("releases_own", cfg.get("releases")) or {}).get(day.isoformat())            # строка человека, а не прежняя сборка (1.01)
    log(f"{day}: выйдет {film}" if own in (None, film) else f"{day}: {film} прошёл ворота; назначен «{own}»")


def refuse(drive, cfg: dict, date: str, film: str, today: dt.date, log=print) -> dict:
    """Этот ролик в этот день не выходит (release.Off) — день свободен. → настройки без него."""
    got = _read(drive, cfg)
    got["days"].pop(date, None)
    got["off"][date] = sorted({*got["off"].get(date, []), film})
    _write(drive, cfg, got, today)
    log(f"{date}: «{film}» больше не выходит — день свободен, ночью соберём другой")
    rows = {k: {d: x for d, x in (cfg.get(k) or {}).items() if (d, x) != (date, film)} for k in ("releases", "releases_own") if k in cfg}
    return {**cfg, "releases": {}, **rows}


def failed(drive, cfg: dict, day: dt.date) -> list[str]:
    """Сценарии этого дня, сборка которых не прошла ворота качества."""
    from planner import release
    at, out = f"{cfg['drive']['state']}/{release.SEEN}", []
    for f in drive.list_files(at, missing_ok=True):
        if re.fullmatch(rf"{day}_\d+\.json", f["Name"]):
            it = (drive.read_json(f"{at}/{f['Name']}", None) or {}).get("item") or {}
            if not it.get("publish"):
                out.append(str(it.get("script_id")))
    return out


def next_day(drive, cfg: dict, today: dt.date) -> tuple[dt.date, bool] | None:
    """Ролик на сегодня готов — какой день собирать этой ночью: → (день, писать ли сценарий заново). None — все дни впереди
    заняты или выключено. Дважды не вышло — день оставляем человеку, а без него ролик соберёт обычный ночной запуск."""
    from planner import release
    a = cfg.get("ahead") or {}
    for k in range(1, int(a.get("days", 0)) + 1 if a.get("enabled") else 1):
        day = today + dt.timedelta(days=k)
        if release.due(cfg, day):
            continue
        bad = failed(drive, cfg, day)
        if len(bad) >= int(a.get("tries", 2)):
            continue
        have = drive.read_json(f"{cfg['drive']['state']}/agents/chosen/{day}.json", None) or {}
        if not have.get("winner") and int(have.get("attempts") or 0) >= int(a.get("tries", 2)):
            continue
        return day, bool(have.get("winner")) and have["winner"] in bad
    return None
