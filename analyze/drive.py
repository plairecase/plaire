"""Работа с Google Диском через rclone (remote `gdrive:`, корень = папка Plaire).

Пишем только в папку состояния (_autoedit_state) и Done. Исходники, 3D, SFX и
Music только читаем; единственное исключение — новые звуки earshot в SFX/_earshot_preview (`upload_sfx_preview`,
ручной workflow «Библиотека звуков (earshot)», без перезаписи и удаления).
"""
from __future__ import annotations

import json
import re
import subprocess
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path

REMOTE = "gdrive:"
WRITABLE = ("_autoedit_state", "Done")
# бриф 20.12, часть C: новые звуки earshot — только сюда (не в саму папку SFX), без удаления и перезаписи
SFX_PREVIEW = "SFX/_earshot_preview"


class DriveError(RuntimeError):
    pass


# сеть: таймауты и повторы, чтобы зависание Диска не съедало весь запуск
NET = ["--timeout", "60s", "--contimeout", "20s", "--low-level-retries", "10", "--retries", "3"]
# общий лимит Google API у встроенного приложения rclone иногда переполнен: ждём и повторяем
TRANSIENT = ("ratelimitexceeded", "userratelimitexceeded", "rate limit", "directory not found",
             "quota", "backend error", "internal error", "503", "500")
BACKOFF = (20, 45, 90)


def _run(*args: str, input_text: str | None = None, timeout: int = 900, missing_ok: bool = False) -> str:
    """missing_ok: папки может не быть (_publish/done, Done/<дата> теста) — «directory not found» сразу даёт
    пустой ответ, без повторов (16.12: три такие папки съели 17 мин запуска на повторах)."""
    import time

    net = [*NET[:-1], "1"] if missing_ok else NET              # --retries 1: отсутствие папки повтором не лечится
    for attempt in range(len(BACKOFF) + 1):
        try:
            res = subprocess.run(["rclone", *args, *net], input=input_text, capture_output=True, text=True,
                                 timeout=timeout)
        except subprocess.TimeoutExpired as e:
            raise DriveError(f"rclone {args[0]}: нет ответа {timeout} с") from e
        if missing_ok and res.returncode != 0 and "directory not found" in res.stderr.lower():
            return ""
        if res.returncode == 0 or attempt == len(BACKOFF):
            break
        if not any(t in res.stderr.lower() for t in TRANSIENT):
            break
        print(f"  Диск занят ({args[0]}), повтор через {BACKOFF[attempt]} с", flush=True)
        time.sleep(BACKOFF[attempt])
    if res.returncode != 0:
        raise DriveError(f"rclone {args[0]}: {res.stderr.strip()[-800:]}")
    return res.stdout


# Чтение заранее. Лимит Google у rclone — один на всех его пользователей и считается по минутам: когда он выбран, команда
# ждёт начала следующей минуты (26.12: ответы приходили на :56–:04, сборка читала записи по очереди и простояла так семь
# минут из двенадцати). Все вместе они проходят в одну минуту: soon() запускает чтение, а обычный вызов забирает ответ
AT_ONCE = 16
_pool: ThreadPoolExecutor | None = None
_early: dict[tuple, Future] = {}


def later(fn, *args, **kw) -> Future:
    """Сделать в фоне; .result() — дождаться."""
    global _pool
    _pool = _pool or ThreadPoolExecutor(AT_ONCE, thread_name_prefix="drive")
    return _pool.submit(fn, *args, **kw)


def soon(what: str, *args, **kw) -> None:
    """Начать чтение, которое скоро понадобится: soon("read_json", путь), soon("list_files", папка),
    soon("download", папка, имя, куда, …). Ответ отдаётся один раз: второй раз файл читают перед записью — там нужен свежий."""
    do = {"read_json": _cat, "read_text": _cat, "list_files": _files, "download": _fetch}[what]
    key = (do.__name__, *map(str, args[:3]))
    if key not in _early:
        _early[key] = later(do, *args, **kw)


def _ask(do, *args, **kw):
    """Ответ, начатый заранее; не начинали или не вышло — читаем сейчас."""
    job = _early.pop((do.__name__, *map(str, args[:3])), None)
    if job is not None:
        try:
            return job.result()
        except Exception:                                          # noqa: BLE001 — обычное чтение повторит и скажет, в чём дело
            pass
    return do(*args, **kw)


def list_files(folder: str, missing_ok: bool = False) -> list[dict]:
    """Файлы папки (без подпапок): Name, Size, ModTime, ID, MimeType. missing_ok — нет папки → []."""
    return _ask(_files, folder, missing_ok=missing_ok)


def _files(folder: str, missing_ok: bool = False) -> list[dict]:
    out = _run("lsjson", f"{REMOTE}{folder}", "--files-only", "--fast-list", missing_ok=missing_ok)
    return json.loads(out or "[]")


def list_files_recursive(folder: str) -> list[dict]:
    """Файлы папки вместе с подпапками: Name, Path (относительно папки), Size, ModTime, ID."""
    out = _run("lsjson", f"{REMOTE}{folder}", "-R", "--files-only", "--fast-list")
    return json.loads(out or "[]")


def list_dirs(folder: str) -> list[str]:
    """Имена подпапок; если папки нет — пустой список. Её правда нет или Диск ответил так, потому что занят, — видно по
    папке выше: новый день в Done ждали повторами по 3–5 минут каждую ночь."""
    above, _, name = folder.rpartition("/")
    try:
        out = _run("lsjson", f"{REMOTE}{folder}", "--dirs-only", missing_ok=True)
        if not out and (not above or name in list_dirs(above)):
            out = _run("lsjson", f"{REMOTE}{folder}", "--dirs-only")
    except DriveError:
        return []
    return [d["Name"] for d in json.loads(out or "[]")]


def has_dir(path: str) -> bool:
    """Есть ли такая папка. list_dirs на сбой Диска отвечает пустым списком, а здесь сбой остаётся ошибкой: по ответу «нет»
    planner/release решает, что ролик убрал владелец."""
    above, _, name = path.rpartition("/")
    out = _run("lsjson", f"{REMOTE}{above}", "--dirs-only", missing_ok=True)
    if not out and above and has_dir(above):
        out = _run("lsjson", f"{REMOTE}{above}", "--dirs-only")
    return any(d["Name"] == name for d in json.loads(out or "[]"))


def all_dirs(folder: str) -> set[str]:
    """Все подпапки одной командой: «2026-12-27/27 декабря». Сбой Диска — ошибка, а не пустой ответ."""
    return {d["Path"] for d in json.loads(_run("lsjson", f"{REMOTE}{folder}", "-R", "--dirs-only", "--fast-list") or "[]")}


def folder_ids(folder: str) -> dict[str, str]:
    """{имя подпапки: её ID на Диске}. В журнал запуска не печатать: он открыт всем."""
    return {d["Name"]: d["ID"] for d in json.loads(_run("lsjson", f"{REMOTE}{folder}", "--dirs-only") or "[]")}


def download(folder: str, name: str, dest: Path, size: int | None = None, file_id: str | None = None) -> Path:
    """Скачать файл; если в кеше уже лежит файл того же размера — не качать.
    Сначала по пути, при ошибке — по ID файла на Диске (не зависит от пробелов и спецсимволов в имени)."""
    return _ask(_fetch, folder, name, dest, size=size, file_id=file_id)


def _fetch(folder: str, name: str, dest: Path, size: int | None = None, file_id: str | None = None) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if size and dest.exists() and dest.stat().st_size == size:
        return dest
    try:
        _run("copyto", f"{REMOTE}{folder}/{name}", str(dest))
        return dest
    except DriveError:
        if not file_id:
            raise
    tmp = dest.parent / f".id_{file_id}"
    tmp.mkdir(exist_ok=True)
    _run("backend", "copyid", REMOTE, file_id, str(tmp) + "/")
    got = next(tmp.iterdir(), None)
    if not got:
        raise DriveError(f"файл {name} (ID {file_id}) не скачался")
    got.replace(dest)
    tmp.rmdir()
    return dest


def download_dir(folder: str, dest: Path, include: str) -> None:
    """Файлы папки одной командой (по одному — секунды на каждый): include — какие, «*.json»."""
    _run("copy", f"{REMOTE}{folder}", str(dest), "--fast-list", "--max-depth", "1", "--include", include)


def _check_writable(path: str) -> None:
    _early.pop(("_cat", path), None)                               # прочитанное заранее — уже не то, что будет в файле
    if not path.split("/")[0] in WRITABLE:
        raise DriveError(f"запись в «{path}» запрещена: можно только в {', '.join(WRITABLE)}")


def _cat(path: str) -> str | None:
    """Текст файла; None — такого файла нет."""
    res = subprocess.run(["rclone", "cat", f"{REMOTE}{path}", *NET], capture_output=True, text=True, timeout=300)
    if res.returncode != 0:
        if "not found" in res.stderr.lower() or "doesn't exist" in res.stderr.lower():
            return None
        raise DriveError(f"rclone cat {path}: {res.stderr.strip()[-800:]}")
    return res.stdout


def read_json(path: str, default):
    text = _ask(_cat, path)
    return json.loads(text) if text and text.strip() else default


def read_text(path: str, default: str = "") -> str:
    text = _ask(_cat, path)
    return default if text is None else text


def write_text(path: str, text: str) -> None:
    _check_writable(path)
    _run("rcat", f"{REMOTE}{path}", input_text=text)


def write_json(path: str, data) -> None:
    _check_writable(path)
    _run("rcat", f"{REMOTE}{path}", input_text=json.dumps(data, ensure_ascii=False, indent=1))


def upload(local: Path, path: str) -> None:
    _check_writable(path)
    _run("copyto", str(local), f"{REMOTE}{path}")


def copy(src: str, path: str) -> None:
    """Копия файла внутри Диска — на стороне Google, без скачивания (готовый фильм → папка дня)."""
    _check_writable(path)
    _run("copyto", f"{REMOTE}{src}", f"{REMOTE}{path}")


def upload_sfx_preview(local_dir: Path) -> None:
    """Звуки earshot (es_*.wav) — в SFX/_earshot_preview: rclone copy с --ignore-existing (файл с таким именем на
    Диске не перезаписывается, ничего не удаляется). Утренний прогон подпапку не видит (list_files без -R);
    понравившиеся владелец сам переносит в SFX."""
    _run("copy", str(local_dir), f"{REMOTE}{SFX_PREVIEW}", "--ignore-existing", "--include", "es_*.wav")


def upload_dir(local: Path, path: str) -> None:
    """Папка целиком одной командой rclone copy (меньше запросов к Диску — меньше упора в лимиты)."""
    _check_writable(path)
    _run("copy", str(local), f"{REMOTE}{path}")


DAY = r"\d{4}-\d{2}-\d{2}"
NAME = r"(?:\d{1,3}|\d{1,2} [а-я]{3,8}(?: \d{1,3})?)"            # папка ролика: «3», «27 декабря», «27 декабря 2» (planner/shelf)
VIDEO_FOLDER = re.compile(rf"Done/(?:{DAY}|_agents_TEST|_xmas_TEST)/{NAME}")
PUBLIC_FOLDER = re.compile(rf"Done/Опубликовано/{DAY}/{NAME}")
# что ещё можно убрать в корзину: папка проб целиком и временное самой системы (scripts/tidy_drive, владелец 25.12: «Удали ненужные видео»)
SPARE = re.compile(r"Done/_film_TEST|_autoedit_state/film/(?:trial|approved_\w+)")
SPARE_FILES = re.compile(r"_autoedit_state/(?:film/release/test\d+\.mp4|(?:film|peek)/[^/]+_small\.mp4)")


def remove_video_folder(path: str) -> None:
    """Папка одного ролика в Done (день или проба) — в корзину Диска: 30 дней её можно вернуть. Опубликованные («Опубликовано») и
    всё, что не папка ролика, удалить нельзя; опубликован ли ролик, проверяет тот, кто зовёт."""
    if not VIDEO_FOLDER.fullmatch(path):
        raise DriveError(f"удалять можно только папку ролика Done/<дата>/<ролик>, а не «{path}»")
    _run("purge", f"{REMOTE}{path}", "--drive-use-trash=true")


def remove_spare(path: str) -> None:
    """Временная папка самой системы (SPARE) — в корзину Диска."""
    if not SPARE.fullmatch(path):
        raise DriveError(f"это не временная папка: «{path}»")
    _run("purge", f"{REMOTE}{path}", "--drive-use-trash=true")


def remove_spare_files(folder: str, names: list[str]) -> None:
    """Временные файлы системы (SPARE_FILES) — в корзину Диска, одной командой."""
    import tempfile

    bad = [x for x in names if not SPARE_FILES.fullmatch(f"{folder}/{x}")]
    if bad:
        raise DriveError(f"это не временные файлы: {', '.join(bad[:3])}")
    with tempfile.TemporaryDirectory() as td:
        (Path(td) / "names.txt").write_text("".join(f"{x}\n" for x in names), encoding="utf-8")
        _run("delete", f"{REMOTE}{folder}", "--files-from-raw", str(Path(td) / "names.txt"), "--drive-use-trash=true")


def remove_empty(path: str) -> None:
    """Пустая папка дня или проб в Done: rclone rmdir непустую не тронет. Её уже нет — тоже готово."""
    if not re.fullmatch(rf"Done/(?:{DAY}|_agents_TEST|_xmas_TEST)", path):
        raise DriveError(f"это не папка дня: «{path}»")
    _run("rmdir", f"{REMOTE}{path}", "--drive-use-trash=true", missing_ok=True)


def move_video_folder(src: str, dst: str) -> None:
    """Перенести папку одного ролика внутри Done (день, пробы, «Опубликовано»): ничего не удаляет, номер папки на Диске прежний."""
    if not (VIDEO_FOLDER.fullmatch(src) and (VIDEO_FOLDER.fullmatch(dst) or PUBLIC_FOLDER.fullmatch(dst))):
        raise DriveError(f"переносить можно только папку ролика внутри Done, а не «{src}» → «{dst}»")
    _check_writable(dst)
    _run("moveto", f"{REMOTE}{src}", f"{REMOTE}{dst}")


def rename_video(folder: str, old: str, new: str) -> None:
    """Имя файла ролика в его папке: видео с датой в имени видно и после скачивания на телефон."""
    if not (VIDEO_FOLDER.fullmatch(folder) or PUBLIC_FOLDER.fullmatch(folder)) or "/" in old + new or not new.endswith(".mp4"):
        raise DriveError(f"переименовать можно только ролик в его папке, а не «{folder}/{old}»")
    _run("moveto", f"{REMOTE}{folder}/{old}", f"{REMOTE}{folder}/{new}")


UTF8_PROBE = "Plaire 👀👇🖤 — кириллица, ёЁ, €29 · ü é ñ · #mensstyle\n"


def roundtrip_bytes(local: Path, path: str) -> tuple[bool, int, int]:
    """Загрузить файл и прочитать его с Диска обратно: байт-в-байт совпадение (обновление 01, раздел 2.4).
    → (совпало, байт локально, байт с Диска)."""
    import tempfile

    upload(local, path)
    with tempfile.TemporaryDirectory() as td:
        back = Path(td) / "back"
        _run("copyto", f"{REMOTE}{path}", str(back))
        a, b = local.read_bytes(), back.read_bytes()
    return a == b, len(a), len(b)


def verify_remote(local: Path, path: str) -> bool:
    """Файл, уже лежащий на Диске, совпадает с локальным байт-в-байт (без повторной загрузки)."""
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        back = Path(td) / "back"
        _run("copyto", f"{REMOTE}{path}", str(back))
        return back.read_bytes() == local.read_bytes()

