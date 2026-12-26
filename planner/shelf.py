"""Имена и места готовых роликов в Done. Владелец 25.12: «отсортируй мне диск, поставь на каждое видео, которое я должен выложить
дату, когда выкладываю».

    Done/2026-12-27/27 декабря/27 декабря.mp4       выложить 27 декабря: дата видна и на карточке вкладки «Публикации» (она
                                                    пишет имя папки), и на самом файле
    Done/2026-12-27/27 декабря 2/27 декабря 2.mp4   второй ролик того же дня (ручной запуск)
    Done/Опубликовано/2026-12-24/24 декабря/…       уже вышло
    Done/_agents_TEST/71/video_music.mp4            пробы: номер, как и раньше

Дата цифрами снаружи — чтобы Диск расставил дни по порядку. До 25.12 ролик дня лежал в Done/<дата>/<номер>/video_music.mp4 — такие
папки код понимает по-прежнему: где лежит ролик, написано в манифесте его дня.
"""
from __future__ import annotations

import datetime as dt
import re

MONTHS = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря")
PUBLIC = "Опубликовано"              # в Done: ролики прошлых дней, которые владелец уже выложил
TEST_VIDEO = "video_music.mp4"       # файл пробы (и ролика дня до 25.12)
NUMBERS = "tidy/numbers.json"        # в _autoedit_state: {папка проб: последний занятый номер} — пробы удаляют, номера не повторяются
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
LABEL = re.compile(rf"\d{{1,2}} (?:{'|'.join(MONTHS)})(?: (\d{{1,3}})(?![\d-]))?")
FOLDER = re.compile(rf"{DAY.pattern}/(?:{LABEL.pattern}|\d{{1,3}})")


def label(date: str | dt.date, n: int = 1) -> str:
    """Имя папки и файла ролика: «27 декабря», второй в тот же день — «27 декабря 2»."""
    d = dt.date.fromisoformat(str(date))
    return f"{d.day} {MONTHS[d.month - 1]}" + (f" {n}" if n > 1 else "")


def name(folder: str, n: int) -> str:
    """Папка ролика внутри папки запуска: у дня — дата, у проб — номер."""
    return label(folder, n) if DAY.fullmatch(folder) else str(n)


def number(name_: str) -> int | None:
    """Номер ролика в дне по имени его папки: «3» → 3, «27 декабря» → 1, «27 декабря 2» → 2; None — это не папка ролика."""
    if re.fullmatch(r"\d{1,3}", name_):
        return int(name_)
    m = LABEL.fullmatch(name_)
    return int(m[1] or 1) if m else None


def numbers(names) -> dict[str, int]:
    """{имя папки: номер} — только папки роликов."""
    return {x: n for x in names if (n := number(x)) is not None}


def folders(argv) -> list[str]:
    """Папки роликов из строки ручного запуска: «2026-12-27/27 декабря, 2026-12-28/2». Лишнее в строке — ошибка."""
    text = ", ".join(argv)
    got = [m[0] for m in FOLDER.finditer(text)]
    if not got or re.sub(r"[\s,/]+", "", FOLDER.sub("", text)):
        raise SystemExit(f"нужны папки вида 2026-12-27/27 декабря через запятую, а не: {text or '—'}")
    return got


def video(folder: str) -> str:
    """Как назвать файл ролика в этой папке: файл с датой видно и после скачивания на телефон."""
    last = folder.rstrip("/").rsplit("/", 1)[-1]
    return f"{last}.mp4" if LABEL.fullmatch(last) else TEST_VIDEO


def places(folder: str) -> tuple[str, str]:
    """Где в Done искать ролик из манифеста: в папке дня, а после публикации — в «Опубликовано»."""
    return folder, f"{PUBLIC}/{folder}"


def next_number(drive, cfg: dict, folder: str) -> int:
    """Первый свободный номер в папке запуска. Номера проб не повторяются, даже когда сами пробы уже убрали: по номеру лежат
    запись о превью (_autoedit_state/previews) и проверенная копия (film/release)."""
    d = cfg["drive"]
    if folder == "_agents_TEST" and hasattr(drive, "soon"):                    # три ответа Диска — вместе, а не по очереди
        drive.soon("read_json", f"{d['state']}/{NUMBERS}")
        drive.soon("list_files", f"{d['state']}/previews", missing_ok=True)
    busy = [n for at in places(folder) for n in numbers(drive.list_dirs(f"{d['done']}/{at}")).values()] if DAY.fullmatch(folder) else \
        list(numbers(drive.list_dirs(f"{d['done']}/{folder}")).values())
    if not DAY.fullmatch(folder):
        busy.append(int((drive.read_json(f"{d['state']}/{NUMBERS}", None) or {}).get(folder) or 0))
    if folder == "_agents_TEST":
        busy += [int(m[1]) for f in drive.list_files(f"{d['state']}/previews", missing_ok=True) if (m := re.fullmatch(r"[\d-]+_(\d+)\.json", f["Name"]))]
    return max(busy, default=0) + 1
