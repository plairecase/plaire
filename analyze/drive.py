"""Работа с Google Диском через rclone (remote `gdrive:`, корень = папка Plaire).

Пишем только в папку состояния (_autoedit_state) и Done. Исходники, 3D, SFX и
Music только читаем; единственное исключение — новые звуки earshot в SFX/_earshot_preview (`upload_sfx_preview`,
ручной workflow «Библиотека звуков (earshot)», без перезаписи и удаления).
"""
from __future__ import annotations

import json
import subprocess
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


def list_files(folder: str, missing_ok: bool = False) -> list[dict]:
    """Файлы папки (без подпапок): Name, Size, ModTime, ID, MimeType. missing_ok — нет папки → []."""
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


def folder_ids(folder: str) -> dict[str, str]:
    """{имя подпапки: её ID на Диске}. В журнал запуска не печатать: он открыт всем."""
    return {d["Name"]: d["ID"] for d in json.loads(_run("lsjson", f"{REMOTE}{folder}", "--dirs-only") or "[]")}


def download(folder: str, name: str, dest: Path, size: int | None = None, file_id: str | None = None) -> Path:
    """Скачать файл; если в кеше уже лежит файл того же размера — не качать.
    Сначала по пути, при ошибке — по ID файла на Диске (не зависит от пробелов и спецсимволов в имени)."""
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


def _check_writable(path: str) -> None:
    if not path.split("/")[0] in WRITABLE:
        raise DriveError(f"запись в «{path}» запрещена: можно только в {', '.join(WRITABLE)}")


def read_json(path: str, default):
    res = subprocess.run(["rclone", "cat", f"{REMOTE}{path}", *NET], capture_output=True, text=True, timeout=300)
    if res.returncode != 0:
        if "not found" in res.stderr.lower() or "doesn't exist" in res.stderr.lower():
            return default
        raise DriveError(f"rclone cat {path}: {res.stderr.strip()[-800:]}")
    return json.loads(res.stdout) if res.stdout.strip() else default


def read_text(path: str, default: str = "") -> str:
    res = subprocess.run(["rclone", "cat", f"{REMOTE}{path}", *NET], capture_output=True, text=True, timeout=300)
    if res.returncode != 0:
        if "not found" in res.stderr.lower() or "doesn't exist" in res.stderr.lower():
            return default
        raise DriveError(f"rclone cat {path}: {res.stderr.strip()[-800:]}")
    return res.stdout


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


def remove_video_folder(path: str) -> None:
    """Удалить папку одного ролика Done/<дата>/<номер> (в корзину Диска — можно восстановить).
    Только по прямой просьбе владельца; ничего, кроме папки ролика в Done, удалить нельзя."""
    import re

    if not re.fullmatch(r"Done/\d{4}-\d{2}-\d{2}/\d{1,3}", path):
        raise DriveError(f"удалять можно только папку ролика Done/<дата>/<номер>, а не «{path}»")
    _run("purge", f"{REMOTE}{path}", "--drive-use-trash=true")


def move_video_folder(src: str, dst: str) -> None:
    """Перенести папку одного ролика внутри Done (Done/<дата>/<номер> → Done/_xmas_TEST/<номер>): ничего не удаляет."""
    import re

    pat = r"Done/(\d{4}-\d{2}-\d{2}|_xmas_TEST|_agents_TEST)/\d{1,3}"
    if not (re.fullmatch(pat, src) and re.fullmatch(pat, dst)):
        raise DriveError(f"переносить можно только папку ролика внутри Done, а не «{src}» → «{dst}»")
    _check_writable(dst)
    _run("moveto", f"{REMOTE}{src}", f"{REMOTE}{dst}")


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

