"""Готовые гибриды роликами дня (planner/release.py). Владелец 22.12: «Да, выпусти их 24, 25 и 26 декабря»."""
import datetime as dt
import functools
import itertools
import json
import sys
import threading
from pathlib import Path

import pytest

from agents import archivist, evening, formats, stats
from analyze import drive
from audio import variety
from planner import hybrid, posted, release, shelf, tr3d
from qc import captions as capqc, text_check
from render3d import hybrid_film as hf
from scripts import make_videos as mv

ROOT = Path(__file__).resolve().parents[1]
LIVE = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
DATES = {"2026-12-24": "two", "2026-12-25": "pocket", "2026-12-26": "black"}
CFG = {**LIVE, "releases": DATES}                                      # превью, назначенные позже, проверки фильмов не меняют
DAY = dt.date(2026, 12, 24)
FILMS = list(hf.FILMS.values())


def whole(cls):
    """Команды Диска идут из нескольких потоков, но каждая — целиком."""
    lock = threading.RLock()

    def one(fn):
        @functools.wraps(fn)
        def run(*a, **k):
            with lock:
                return fn(*a, **k)
        return run
    for name, fn in [*vars(cls).items()]:
        if callable(fn) and not name.startswith("__"):
            setattr(cls, name, one(fn))
    return cls


@whole
class Disk:
    """Диск в памяти — те же функции, что в analyze/drive."""

    def __init__(self, **films):
        self.f = {f"Done/_film_TEST/hybrid_{k}.mp4": v for k, v in films.items()}
        self.ids, self.bin = {}, []                                    # {новый путь: прежний номер папки}; что ушло в корзину
        self.put("_autoedit_state/clips_index.json", {"files": {n: {"id": f"ID{i}", "name": n, "shots": []} for i, n in enumerate(
            sorted({s.src for m in FILMS for s in m.shots if not s.three_d}))}})
        self.put("_autoedit_state/used.json", {"days": [{"date": "2026-12-23", "hooks": ["2026-12-23_ai1_studio3d_black:hook"]}]})

    def put(self, path, data):
        self.f[path] = json.dumps(data, ensure_ascii=False).encode()

    write_json = put

    def read_json(self, path, default):
        return json.loads(self.f[path]) if path in self.f else default

    def list_files(self, folder, missing_ok=False):
        return [{"Name": p.rsplit("/", 1)[1], "Size": len(b)} for p, b in self.f.items() if p.rsplit("/", 1)[0] == folder]

    def list_dirs(self, folder):
        return sorted({p[len(folder) + 1:].split("/")[0] for p in self.f if p.startswith(folder + "/") and "/" in p[len(folder) + 1:]})

    def has_dir(self, path):
        return path.rsplit("/", 1)[1] in self.list_dirs(path.rsplit("/", 1)[0])

    def all_dirs(self, folder):
        cut = [p[len(folder) + 1:].split("/")[:-1] for p in self.f if p.startswith(folder + "/")]
        return {"/".join(c[:k]) for c in cut for k in range(1, len(c) + 1)}

    def folder_ids(self, folder):
        return {n: self.ids.get(f"{folder}/{n}", f"папка {folder}/{n}".replace("/", "·")) for n in self.list_dirs(folder)}

    def remove_video_folder(self, path):
        assert drive.VIDEO_FOLDER.fullmatch(path), path
        self.bin.append(path)
        self.f = {p: b for p, b in self.f.items() if not p.startswith(path + "/")}

    def move_video_folder(self, src, dst):
        assert drive.VIDEO_FOLDER.fullmatch(src) and drive.PUBLIC_FOLDER.fullmatch(dst), (src, dst)
        self.ids[dst] = self.folder_ids(src.rsplit("/", 1)[0])[src.rsplit("/", 1)[1]]
        self.f = {dst + p[len(src):] if p.startswith(src + "/") else p: b for p, b in self.f.items()}

    def rename_video(self, folder, old, new):
        self.f[f"{folder}/{new}"] = self.f.pop(f"{folder}/{old}")

    def remove_empty(self, path):
        assert not self.list_dirs(path) and not self.list_files(path)

    def remove_spare(self, path):
        assert drive.SPARE.fullmatch(path), path
        self.bin.append(path)
        self.f = {p: b for p, b in self.f.items() if not p.startswith(path + "/")}

    def remove_spare_files(self, folder, names):
        for x in names:
            assert drive.SPARE_FILES.fullmatch(f"{folder}/{x}"), x
            self.bin.append(f"{folder}/{x}")
            del self.f[f"{folder}/{x}"]

    def download_dir(self, folder, dest, include):
        for x in self.list_files(folder):
            (dest / x["Name"]).write_bytes(self.f[f"{folder}/{x['Name']}"])

    def copy(self, src, path):
        self.f[path] = self.f[src]

    def upload_dir(self, local, path):
        self.f.update({f"{path}/{x.name}": x.read_bytes() for x in Path(local).iterdir()})

    def verify_remote(self, local, path):
        return self.f.get(path) == Path(local).read_bytes()

    def download(self, folder, name, dest, **_):
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(self.f[f"{folder}/{name}"])
        return dest

    def days(self):
        return self.read_json("_autoedit_state/used.json", None)["days"]


@pytest.fixture
def disk():
    return Disk(two=b"2" * 20, pocket=b"p" * 30, black=b"b" * 40)


# ------------------------------------------------------------------ что и когда
def test_owner_dates():
    plan = release.planned(LIVE)
    assert {k: v for k, v in plan.items() if v in hf.FILMS} == DATES
    assert [k for k in LIVE["releases"] if not k.startswith("_")] == list(plan)                  # опечатка в имени не пройдёт
    assert all(dt.date.fromisoformat(k) for k in plan) and len(set(plan.values())) == len(plan)  # один ролик — один день
    assert release.due(LIVE, dt.date(2026, 12, 23)) is None and release.due(LIVE, dt.date(2027, 2, 1)) is None


@pytest.mark.parametrize("m", FILMS, ids=[m.name for m in FILMS])
def test_captions_like_daily_videos(m):
    """Описание — первая фраза, что это и где купить, 3 хэштега (владелец 21.12 и 26.12); проверки те же, что у роликов дня."""
    caps, screens = release.captions(m), [ln.text for ln in m.text]
    assert release.bad_captions(caps, screens, []) == []
    assert caps["tiktok"] == text_check.short_caption(caps["tiktok"]) and caps["tiktok"].startswith(m.post[0] + "\n\n")
    said = " ".join(screens).lower().replace(".", "").replace(",", "")
    assert set(m.post[0].lower().replace(".", "").replace(",", "").replace("?", "").split()) <= set(said.replace("?", "").split())
    assert caps["pinned_comment"].endswith("👇") and m.color in ("cognac", "black")


def test_captions_do_not_repeat():
    caps = [release.captions(m) for m in FILMS]
    for a, b in itertools.permutations(caps, 2):
        assert capqc.repeats(a, [b]) == []
    pinned = [e["pinned"] for e in json.loads((ROOT / "agents" / "bank.json").read_text(encoding="utf-8"))["scripts"]]
    assert not {c["pinned_comment"] for c in caps} & set(pinned) and len({m.post[1] for m in FILMS}) == len(FILMS)


# ------------------------------------------------------------------ выпуск
def test_film_becomes_video_of_the_day(disk):
    assert release.put(disk, CFG, DAY) == "2026-12-24/24 декабря"
    out = "Done/2026-12-24/24 декабря"
    assert disk.f[f"{out}/24 декабря.mp4"] == disk.f["Done/_film_TEST/hybrid_two.mp4"]
    said = disk.f[f"{out}/caption_tiktok.txt"].decode()
    assert said.startswith("How many condoms for one date?\n\n") and said.endswith("\n\n#plaire #condomcase #datenight\n") and "plaire.eu" in said
    assert sorted(p.rsplit("/", 1)[1] for p in disk.f if p.startswith(out)) == \
        ["24 декабря.mp4", "caption_instagram.txt", "caption_tiktok.txt", "pinned_comment.txt"]
    man = disk.read_json("_autoedit_state/manifests/2026-12-24.json", None)
    assert man["mode"] == "daily" and [i["id"] for i in man["items"]] == ["2026-12-24_01"]
    assert [d["date"] for d in disk.days()] == ["2026-12-23", "2026-12-24"]


def test_second_run_changes_nothing(disk):
    release.put(disk, CFG, DAY)
    was = dict(disk.f)
    assert release.put(disk, CFG, DAY) is None and disk.f == was
    assert release.put(disk, CFG, dt.date(2026, 12, 23)) is None and disk.f == was


@pytest.mark.parametrize("where", [None, "queue", "done"])
def test_better_cut_replaces_the_unpublished_file_only(disk, monkeypatch, tmp_path, where):
    """Проверка 23.12: ночной запуск кладёт фильм раньше, чем готова новая сборка. Номер папки владелец уже знает — меняется
    только файл; ролик в очереди или опубликован — не трогаем."""
    monkeypatch.setattr(release.time, "sleep", lambda s: None)
    monkeypatch.setattr(release, "bad_file", lambda p, m: [])
    release.put(disk, CFG, DAY)
    was, film = dict(disk.f), "Done/2026-12-24/24 декабря/24 декабря.mp4"
    disk.f["Done/_film_TEST/hybrid_two.mp4"] = b"new" * 9
    if where:
        monkeypatch.setattr(disk, "folder_ids", lambda folder: {"24 декабря": "ID-ПАПКИ"})
        disk.put(f"_publish/{where}/ID-ПАПКИ.json", {})
    assert release.check(disk, CFG, DAY, tmp_path) == []
    assert disk.f["_autoedit_state/film/release/two.mp4"] == b"new" * 9
    assert disk.f[film] == (was[film] if where else b"new" * 9)
    assert {k: v for k, v in disk.f.items() if k in was and k not in (film, "Done/_film_TEST/hybrid_two.mp4")} == \
        {k: v for k, v in was.items() if k not in (film, "Done/_film_TEST/hybrid_two.mp4")}
    assert release.put(disk, CFG, DAY) is None                                       # и утренний запуск ничего не добавит
    assert disk.list_dirs("Done/2026-12-24") == ["24 декабря"]


@pytest.mark.parametrize("out", [False, True])
def test_memory_tells_about_the_new_cut(disk, monkeypatch, tmp_path, out):
    """24.12 из «Two» убрали 3D-сцену, когда ролик уже лежал в папке дня: файл сменился, а в памяти осталась прежняя сборка.
    Проверка фильмов это поправляет; прежнюю сборку уже публиковали — в папке и в записи остаётся то, что увидели люди."""
    monkeypatch.setattr(release.time, "sleep", lambda s: None)
    monkeypatch.setattr(release, "bad_file", lambda p, m: [])
    release.put(disk, CFG, DAY)
    right, at, mem = dict(disk.f), "_autoedit_state/manifests/2026-12-24.json", "_autoedit_state/used.json"
    man, days = disk.read_json(at, None), disk.days()
    days[-1] = {**days[-1], "scenes3d": ["sc_mx_old"], "mid3d": ["scene"], "segments": ["ID0#0.00-1.00"]}
    man["items"][0] = {**man["items"][0], "structure": "hook → scene_3d", "3d": {"transition": [], "segment": ["sc_mx_old"]},
                       "metrics": {"tiktok": {"views": 5}, "instagram": None}}
    disk.put(mem, {"days": days})
    disk.put(at, man)
    disk.f["Done/_film_TEST/hybrid_two.mp4"] = b"new" * 9
    if out:
        monkeypatch.setattr(disk, "folder_ids", lambda folder: {"24 декабря": "ID-ПАПКИ"})
        disk.put("_publish/done/ID-ПАПКИ.json", {})
    was = dict(disk.f)
    with monkeypatch.context() as mp:                                                       # запись не далась — фильму это не мешает
        real = release.memory
        mp.setattr(release, "memory", lambda m, *a: real(m, *a) if m.name != "two" else 1 / 0)
        assert release.check(disk, CFG, DAY, tmp_path) == []
        assert disk.f[mem] == was[mem] and disk.f[at] == was[at]
    assert release.check(disk, CFG, DAY, tmp_path) == []
    if out:
        assert disk.f[mem] == was[mem] and disk.f[at] == was[at]
        return
    assert disk.f[mem] == right[mem]
    got, want = disk.read_json(at, None), json.loads(right[at])
    assert got["items"][0].pop("metrics") == {"tiktok": {"views": 5}, "instagram": None} and want["items"][0].pop("metrics")
    assert got == want
    same = dict(disk.f)
    assert release.put(disk, CFG, DAY) is None and release.check(disk, CFG, DAY, tmp_path) == [] and disk.f == same


def test_unknown_publication_state_means_hands_off(disk, monkeypatch):
    monkeypatch.setattr(disk, "folder_ids", lambda folder: 1 / 0)
    assert release.published(disk, "Done/2026-12-24/24 декабря") and release.published(Disk(), "Done/2026-12-24/24 декабря")


@pytest.mark.parametrize("step", ["copy", "upload_dir", "download_dir", "write_json"])
def test_interrupted_run_is_finished_by_the_next(disk, monkeypatch, step):
    """Сбой на любом шаге: манифеста ещё нет — следующий запуск доделывает в той же папке, без второго ролика."""
    real, left = getattr(disk, step), [1]

    def once(*a):
        if left:
            left.pop()
            if step == "write_json":
                real(*a)                                            # память записана, манифест — нет
            raise RuntimeError("Диск не ответил")
        return real(*a)
    monkeypatch.setattr(disk, step, once)
    with pytest.raises(RuntimeError):
        release.put(disk, CFG, DAY)
    assert "_autoedit_state/manifests/2026-12-24.json" not in disk.f
    assert release.put(disk, CFG, DAY) == "2026-12-24/24 декабря"
    assert disk.list_dirs("Done/2026-12-24") == ["24 декабря"] and [d["date"] for d in disk.days()].count("2026-12-24") == 1


@pytest.mark.parametrize("own", ["24 декабря/24 декабря.mp4", "1/video_music.mp4"])                    # до 25.12 папки были номерами
def test_never_writes_over_another_video(disk, own):
    disk.f[f"Done/2026-12-24/{own}"] = b"daily"
    disk.put("_autoedit_state/manifests/2026-12-24.json", {"date": "2026-12-24", "items": [{"id": "2026-12-24_01"}]})
    assert release.put(disk, CFG, DAY) == "2026-12-24/24 декабря 2" and disk.f[f"Done/2026-12-24/{own}"] == b"daily"
    assert "Done/2026-12-24/24 декабря 2/24 декабря 2.mp4" in disk.f
    man = disk.read_json("_autoedit_state/manifests/2026-12-24.json", None)
    assert [i["id"] for i in man["items"]] == ["2026-12-24_01", "2026-12-24_02"]


def test_half_copied_film_is_not_released(disk, monkeypatch):
    """Файл виден не сразу — ждём; так и не долетел — в манифест не попадает, номер папки остаётся тем же."""
    waits, seen, real = [], [0], disk.list_files
    monkeypatch.setattr(release.time, "sleep", waits.append)

    def late(folder, missing_ok=False):
        got = real(folder, missing_ok)
        if folder == "Done/2026-12-24/24 декабря" and got and seen[0] < 2:
            seen[0] += 1
            return []
        return got
    monkeypatch.setattr(disk, "list_files", late)
    assert release.put(disk, CFG, DAY) == "2026-12-24/24 декабря" and sum(waits) >= 3
    monkeypatch.setattr(disk, "copy", lambda src, path: disk.f.update({path: b"p"}))
    with pytest.raises(RuntimeError):
        release.put(disk, CFG, dt.date(2026, 12, 25))
    assert "_autoedit_state/manifests/2026-12-25.json" not in disk.f and [d["date"] for d in disk.days()][-1] == "2026-12-24"


def test_checked_copy_goes_first(disk):
    """Владелец может убрать тестовую папку — проверенная копия лежит отдельно."""
    disk.f["_autoedit_state/film/release/two.mp4"] = b"checked"
    del disk.f["Done/_film_TEST/hybrid_two.mp4"]
    release.put(disk, CFG, DAY)
    assert disk.f["Done/2026-12-24/24 декабря/24 декабря.mp4"] == b"checked"


def test_no_film_means_usual_video(disk, tmp_path, capsys, monkeypatch):
    """День без ролика хуже, чем день без фильма: фильма нет или Диск не отвечает — утренний запуск собирает обычный."""
    del disk.f["Done/_film_TEST/hybrid_two.mp4"]
    was = dict(disk.f)
    assert release.morning(disk, CFG, DAY, tmp_path / "r.md") is False and disk.f == was and not (tmp_path / "r.md").exists()
    monkeypatch.setattr(disk, "copy", lambda *a: (_ for _ in ()).throw(RuntimeError("file 1AbCdEfGhIjKlMnOpQrStUvWxYz0123456 not found")))
    assert release.morning(disk, CFG, dt.date(2026, 12, 25), tmp_path / "r.md") is False
    said = capsys.readouterr().out
    assert "обычный ролик дня" in said and "1AbCdEf" not in said            # журнал открыт всем: номеров файлов в нём нет
    assert release.morning(disk, CFG, dt.date(2027, 2, 1), tmp_path / "r.md") is False


def test_morning_report_is_text_only(disk, tmp_path):
    assert release.morning(disk, CFG, DAY, tmp_path / "work" / "videos_report.md") is True
    text = (tmp_path / "work" / "videos_report.md").read_text(encoding="utf-8")
    assert "2026-12-24/24 декабря" in text and "ID" not in text and [p.name for p in (tmp_path / "work").iterdir()] == ["videos_report.md"]


# ------------------------------------------------------------------ проверенное превью
PV = "_agents_TEST/44"
PV_CFG = {**CFG, "releases": {**DATES, "2026-12-28": PV}}
PV_DAY = dt.date(2026, 12, 28)
SAID = {"tiktok": text_check.short_caption("Good help is hard to find. #datenight"), "pinned_comment": "What would you ask a butler for?"}


@pytest.fixture
def shown(disk):
    """Превью на 28 декабря лежит в Done/_agents_TEST/44, запись о нём — рядом с памятью (scripts/make_videos → keep)."""
    caps = {**SAID, "instagram": SAID["tiktok"]}
    disk.f[f"Done/{PV}/video_music.mp4"] = b"v" * 50
    files = {k: f"{PV}/{n}" for k, n in (("music", "video_music.mp4"), ("caption_tiktok", "caption_tiktok.txt"), ("caption_instagram", "caption_instagram.txt"))}
    it = {"id": "2026-12-24_01", "style": "premium", "script_id": "2026-12-28_bank_butler_black", "color": "black", "duration_s": 8.8, "files": files,
          "publish": True, "on_screen": ["Your condoms are served.", "Two, as usual.", "Will that be all?"], "format": "punchline",
          "captions": {"tiktok": caps["tiktok"], "instagram": caps["instagram"]}, "hook_text": "Your condoms are served.", "beats_timeline": []}
    release.keep(disk, CFG, PV_DAY, PV, it, {"date": "2026-12-24", "hooks": ["2026-12-28_bank_butler_black:hook"], "caption_texts": [caps],
                                             "first_shots": ["ID1#0"], "tr3d": [], "scenes3d": ["sc_st_toss"], "music": [{"track": "a.mp3", "start": 3.0}]})
    return disk


def test_checked_preview_becomes_video_of_its_day(shown):
    """Владелец видел превью — в свой день выходит тот же файл, с теми же описаниями."""
    assert release.put(shown, PV_CFG, PV_DAY) == "2026-12-28/28 декабря"
    out = "Done/2026-12-28/28 декабря"
    assert shown.f[f"{out}/28 декабря.mp4"] == b"v" * 50 and shown.f[f"{out}/caption_tiktok.txt"].decode() == SAID["tiktok"] + "\n"
    assert shown.f[f"{out}/pinned_comment.txt"].decode() == SAID["pinned_comment"] + "\n"
    man = shown.read_json("_autoedit_state/manifests/2026-12-28.json", None)
    assert man["mode"] == "daily" and [(i["id"], i["film"], i["publish"]) for i in man["items"]] == [("2026-12-28_01", PV, True)]
    assert set(man["items"][0]["files"].values()) == {f"2026-12-28/28 декабря/{n}" for n in ("28 декабря.mp4", "caption_tiktok.txt", "caption_instagram.txt")}
    last = shown.days()[-1]
    assert last["date"] == "2026-12-28" and last["scenes3d"] == ["sc_st_toss"] and last["music"] == [{"track": "a.mp3", "start": 3.0}]
    assert formats.last_color(shown.days(), [], dt.date(2026, 12, 29)) == "black"
    was = dict(shown.f)
    assert release.put(shown, PV_CFG, PV_DAY) is None and shown.f == was
    # архив видит обычный ролик дня
    rec, = archivist.from_manifest(man, "_autoedit_state/manifests/2026-12-28.json", {}, {}, {})
    assert (rec["date"], rec["origin"], rec["color"]) == ("2026-12-28", "daily", "black") and rec["hook"]


def test_preview_never_comes_on_top_of_a_built_video(shown):
    shown.put("_autoedit_state/manifests/2026-12-28.json", {"date": "2026-12-28", "items": [{"id": "2026-12-28_01"}]})
    was = dict(shown.f)
    assert release.put(shown, PV_CFG, PV_DAY) is None and shown.f == was


def test_unfit_preview_means_usual_video(shown, tmp_path):
    """Нет записи или ворота качества против — собирается обычный ролик дня."""
    at = "_autoedit_state/previews/2026-12-28_44.json"
    p = shown.read_json(at, None)
    shown.put(at, {**p, "item": {**p["item"], "publish": False}})
    assert release.morning(shown, PV_CFG, PV_DAY, tmp_path / "r.md") is False
    del shown.f[at]
    assert release.morning(shown, PV_CFG, PV_DAY, tmp_path / "r.md") is False and not shown.list_dirs("Done/2026-12-28")
    shown.put(at, p)
    assert release.morning(shown, PV_CFG, PV_DAY, tmp_path / "r.md") is True and SAID["tiktok"] in (tmp_path / "r.md").read_text(encoding="utf-8")


def test_check_keeps_a_copy_of_the_preview(shown, monkeypatch, tmp_path):
    """Тестовую папку владелец может убрать — проверенная копия лежит в запасе."""
    asked = {}
    monkeypatch.setattr(release, "bad_file", lambda path, long: asked.update({path.name: long}) or [])
    assert release.check(shown, PV_CFG, dt.date(2026, 12, 27), tmp_path) == [] and asked == {"test44.mp4": 8.8}
    assert shown.f["_autoedit_state/film/release/test44.mp4"] == b"v" * 50 and shown.list_dirs("Done/2026-12-28") == ["28 декабря"]
    assert shown.bin == [f"Done/{PV}"] and not shown.list_dirs("Done/_agents_TEST")                      # проба без даты больше не нужна
    asked.clear()
    assert release.check(shown, PV_CFG, dt.date(2026, 12, 27), tmp_path) == [] and not asked             # уже проверен и разложен
    assert release.put(shown, PV_CFG, PV_DAY) == "2026-12-28/28 декабря" and shown.f["Done/2026-12-28/28 декабря/28 декабря.mp4"] == b"v" * 50


def test_script_written_ahead_knows_the_preview(shown):
    got = release.ahead(PV_CFG, [{"date": d} for d in DATES], {}, [], dt.date(2026, 12, 30), shown)
    assert [(d["date"], d["film"], d["scenes3d"]) for d in got] == [("2026-12-28", PV, ["sc_st_toss"])]
    assert release.ahead(PV_CFG, [{"date": d} for d in DATES], {}, [], dt.date(2026, 12, 30)) == []


# ------------------------------------------------------------------ соседние дни и агенты
def test_script_written_days_ahead_already_knows_the_films(disk, monkeypatch):
    """Сценарий на 27.12 можно написать 23-го: фильмы, которые ещё не вышли, вечер считает показанными."""
    monkeypatch.setattr(mv, "load_shots", lambda index, cfg: [])
    monkeypatch.setattr(evening, "read_stats", lambda *a: {})
    disk._run = lambda *a, **k: ""
    disk.REMOTE = "gdrive:"
    was = disk.days()
    early = evening.load_state(disk, CFG, dt.date(2026, 12, 27))["used"]["days"]
    assert disk.days() == was                                                             # в общую память ничего не пишем
    near = evening.load_state(disk, CFG, dt.date(2026, 12, 25))["used"]["days"]
    assert [d["date"] for d in near if not d.get("after")] == ["2026-12-23", "2026-12-24"]
    assert [(d["date"], d["after"]) for d in near if d.get("after")] == [("2026-12-24", "2026-12-26")]         # завтрашний — такой же сосед, как вчерашний
    assert len(evening.load_state(disk, CFG)["used"]["days"]) == 1                          # день не назван — как раньше
    for d in DATES:
        assert release.put(disk, CFG, dt.date.fromisoformat(d))
    assert early == disk.days()                                                           # та же память, что будет 26-го вечером
    assert evening.load_state(disk, CFG, dt.date(2026, 12, 27))["used"]["days"] == early      # вышли — второй раз не добавляем


@pytest.fixture
def released(disk):
    for d in DATES:
        assert release.put(disk, CFG, dt.date.fromisoformat(d))
    return disk


def test_next_days_do_not_repeat_the_films(released):
    days, after = released.days(), dt.date(2026, 12, 27)
    assert [formats.last_color(days, [], dt.date.fromisoformat(d)) for d in ("2026-12-25", "2026-12-26", "2026-12-27")] == \
        ["cognac", "cognac", "black"]
    past = tr3d.history(days)
    assert [list(d) for d in past[1:]] == [[k for k, _, _ in m.sweeps] for m in FILMS]                 # чередование видов их видит
    heard = {h["track"]: h["start"] for h in variety.history(days)}
    assert set(heard) == {m.track for m in FILMS} and all(v and v > 0 for v in heard.values())
    assert set(days[3]["scenes3d"]) & set(hybrid.OPEN_SCENES)                  # «Black»: чехол раскрывался — 3D-открытие ждёт
    assert not days[1]["scenes3d"] and not days[1]["mid3d"]                    # «Two»: раскрывают руки, 3D — только переход
    names = {f["name"]: f["id"] for f in released.read_json("_autoedit_state/clips_index.json", None)["files"].values()}
    for m, d in zip(FILMS, days[1:]):
        real = [names[s.src] for s in m.shots if not s.three_d]
        assert [x.split("#")[0] for x in d["segments"]] == real and [x.split("#")[0] for x in d["shots"]] == real
        assert all(float(b) - float(a) > 0.7 for a, b in (x.split("#")[1].split("-") for x in d["segments"]))
    rot = formats.rotation(CFG, formats.history(days, after), after)
    assert "hybrid_film" not in rot["blocked"] and rot["avoid_world"] in (None, *formats.WORLDS)


def test_archive_and_statistics_know_the_films(released):
    recs = [r for d in DATES for r in archivist.from_manifest(
        released.read_json(f"_autoedit_state/manifests/{d}.json", None), f"_autoedit_state/manifests/{d}.json", {}, {}, {})]
    assert [(r["date"], r["origin"], r["format"], r["color"]) for r in recs] == \
        [(d, "daily", "hybrid_film", hf.FILMS[n].color) for d, n in DATES.items()]
    assert all(r["hook"] and r["structure"][0] == "hook" and len(r["hashtags"]) == 3 for r in recs)
    got = stats.match([{"caption": r["caption_tt"], "date": r["date"]} for r in recs], recs)
    assert [g["video_date"] for g in got] == list(DATES)


def test_evening_agents_do_not_pay_for_a_release_day(monkeypatch, capsys):
    """Сценарий на такой день не нужен: ни чтения Диска, ни Claude."""
    class Reached(Exception):
        pass

    def stop(*a, **k):
        raise Reached
    monkeypatch.setattr("planner.ahead.load", lambda drive, cfg: cfg)
    monkeypatch.setattr(drive, "read_json", stop)
    monkeypatch.setattr(evening, "load_state", stop)
    for d, name in DATES.items():
        assert evening.main(["--day", d]) == 0 and name in capsys.readouterr().out
    with pytest.raises(Reached):
        evening.main(["--day", "2027-02-01"])
    with pytest.raises(Reached):
        evening.main(["--day", "2026-12-24", "--force"])


def test_daily_run_puts_the_film_and_stops(disk, monkeypatch, tmp_path):
    monkeypatch.setattr(mv, "drive", disk)
    monkeypatch.setattr(mv, "WORK", tmp_path)
    monkeypatch.setattr(mv, "tallinn_now", lambda: dt.datetime(2026, 12, 24, 9, 0))
    monkeypatch.setattr(mv, "load_shots", lambda *a: [])
    monkeypatch.setattr(mv._Heartbeat, "_arm", lambda self: None)
    monkeypatch.setattr(sys, "stdout", sys.stdout)                               # main() оборачивает вывод — вернуть после теста
    assert mv.main(["--mode", "daily"]) == 0
    assert "Done/2026-12-24/24 декабря/24 декабря.mp4" in disk.f and (tmp_path / "videos_report.md").exists()
    was = dict(disk.f)
    assert mv.main(["--mode", "daily"]) == 0 and disk.f == was                   # ночной запуск уже положил


# ------------------------------------------------------------------ проверка заранее
def test_check_lays_the_videos_by_day(disk, monkeypatch, tmp_path):
    """Проверенные ролики заранее лежат в папках своих дней; в память и манифест каждый попадает только в свой день."""
    monkeypatch.setattr(release, "bad_file", lambda path, m: [])
    was, order = dict(disk.f), []
    monkeypatch.setattr(disk, "copy", lambda src, path: (order.append(path), Disk.copy(disk, src, path)))
    assert release.check(disk, CFG, dt.date(2026, 12, 23), tmp_path) == []
    new = {k for k in disk.f if disk.f[k] != was.get(k)}
    assert all(k.startswith(("_autoedit_state/film/", "Done/2026-12-2")) for k in new)
    assert {f"_autoedit_state/film/release/{n}.mp4" for n in DATES.values()} <= new
    assert {f"Done/2026-12-{n}/{n} декабря/{n} декабря.mp4" for n in (24, 25, 26)} == {k for k in new if k.startswith("Done/") and k.endswith(".mp4")}
    assert [p[12:15] for p in order if p.startswith("Done/")] == ["-26", "-25", "-24"]                   # ближайший — новее всех: он первый во вкладке
    trial = "_autoedit_state/film/trial/"
    assert f"{trial}Done/2026-12-24/24 декабря/24 декабря.mp4" in new and f"{trial}_autoedit_state/used.json" in new
    same = dict(disk.f)
    assert release.check(disk, CFG, dt.date(2026, 12, 23), tmp_path) == [] and disk.f == same and not disk.bin     # второй раз — ничего нового
    assert release.check(disk, CFG, dt.date(2026, 12, 27), tmp_path) == []       # всё вышло — проверять нечего


def test_check_does_not_keep_a_bad_file(disk, monkeypatch, tmp_path):
    monkeypatch.setattr(release, "bad_file", lambda path, long: ["тишина"] if path.stem == "pocket" else [])
    assert release.check(disk, CFG, dt.date(2026, 12, 23), tmp_path) == ["pocket: тишина"]
    assert "_autoedit_state/film/release/pocket.mp4" not in disk.f and "_autoedit_state/film/release/black.mp4" in disk.f


def test_check_after_the_release_does_not_blame_its_own_caption(released, monkeypatch, tmp_path):
    monkeypatch.setattr(release, "bad_file", lambda path, m: [])
    two = hf.FILMS["two"]
    assert release.bad_captions(release.captions(two), [ln.text for ln in two.text], released.days()[1]["caption_texts"])
    assert not [e for e in release.check(released, CFG, DAY, tmp_path) if "повтор" in e or "похож" in e]


def test_the_night_run_queues_the_video_of_the_day():
    """Ролик дня — к утру: сборку ставит ночной запуск после сценария, а не только опаздывающее расписание. Последней из
    запусков этого шага: в общей очереди новый ждущий запуск вытесняет прежнего."""
    text = (ROOT / ".github" / "workflows" / "agents_evening.yml").read_text(encoding="utf-8")
    at = text.index("run daily.yml")
    step = text[text.rindex("- name:", 0, at):text.index("- name:", at)]
    assert '[ "$EVENT" = "schedule" ]' in step and "continue-on-error: true" in step             # ручной запуск день не собирает
    assert "force" not in step                                                                   # ролик уже есть — второго не будет
    assert text.index("python -m agents.evening") < at and text.rindex("/dispatches") > text.index("videos.yml/dispatches")
    assert "actions: write" in text
    daily = (ROOT / ".github" / "workflows" / "daily.yml").read_text(encoding="utf-8")
    assert daily.count("- cron:") >= 4 and "workflow_dispatch:" in daily                         # утренние запуски — запас
    group = "group: plaire-autoedit"
    assert group in daily and "'plaire-autoedit'" in text


def test_the_morning_builds_only_when_there_is_no_video(tmp_path, monkeypatch, capsys):
    """Запасной запуск узнавал, что ролик дня уже есть, после восьми минут установки — и держал общую очередь (26.12)."""
    monkeypatch.setattr("planner.ahead.load", lambda d, cfg: cfg)
    disk, report = Disk(two=b"v" * 50), tmp_path / "r.md"
    assert release.have(disk, CFG, DAY, report) is True and disk.list_dirs("Done/2026-12-24")            # готовый лёг сразу, без сборки
    monkeypatch.setattr(release, "morning", lambda *a: pytest.fail("ролик уже лежит"))
    assert release.have(disk, CFG, DAY, report) is True
    monkeypatch.setattr(release, "morning", lambda *a: False)
    assert release.have(disk, CFG, dt.date(2027, 2, 1), report) is False                                # на этот день готового нет
    monkeypatch.setattr(disk, "read_json", lambda *a: 1 / 0)
    assert release.have(disk, CFG, DAY, report) is False and "ролик дня" in capsys.readouterr().out      # Диск не ответил — решит сборка
    monkeypatch.setattr(release, "have", lambda *a: print("  Диск занят") or True)
    assert release.main(["--have"]) == 0 and capsys.readouterr().out.splitlines()[-1] == "ready=1"


def test_the_daily_run_asks_before_it_installs():
    text = (ROOT / ".github" / "workflows" / "daily.yml").read_text(encoding="utf-8")
    ask, build = text[text.index("\n  check:"):text.index("\n  daily:")], text[text.index("\n  daily:"):]
    assert ask.index("setup_rclone.sh") < ask.index("planner.release --have") < ask.index("analyze.index")
    assert "torch" not in ask and "npm" not in ask and "grep -x 'ready=[01]'" in ask                    # лишние строки ответ не портят
    assert "needs: check" in build and "analyze.index" not in build
    assert "if: ${{ !cancelled() && (inputs.force || needs.check.outputs.ready != '1') }}" in build     # проверка сломалась — собираем


def test_workflows_put_and_check():
    text = (ROOT / ".github" / "workflows" / "agents_evening.yml").read_text(encoding="utf-8")
    at = text.index("run: python -m planner.release")
    assert text.index("scripts/setup_rclone.sh") < at < text.index("agents.archivist update") < text.index("python -m agents.evening")
    film = (ROOT / ".github" / "workflows" / "hybrid_film.yml").read_text(encoding="utf-8")
    assert "python -m planner.release --check" in film and "needs: cut" in film
