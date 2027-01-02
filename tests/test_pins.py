"""Пины для Pinterest (pins/): тексты, расписание, отбор кадров, вёрстка."""
import csv
import datetime as dt
import io
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from pins import frames, layout, run

PINS = run.PLAN["pins"]
BRAND = json.loads((run.ROOT / "brand.json").read_text(encoding="utf-8"))


def test_plan_texts():
    assert len(PINS) == 39 and len({p["id"] for p in PINS}) == 39
    n = Counter(p["link"] for p in PINS)
    assert n.pop("https://plaire.eu/pages/products") == 6 and set(n.values()) == {3} and len(n) == 11
    assert len({(p["link"], p["head"]) for p in PINS}) == 39
    for p in PINS:
        assert len(p["head"]) <= 40 and len(p["sub"]) <= 60 and len(p["title"]) <= 100 and len(p["description"]) <= 500, p["id"]
        assert p["board"] in {"Condom case & carry tips", "Condom care & expiry", "Plaire case"}
        text = " ".join((p["head"], p["sub"], p["title"], p["description"])).lower()
        assert not [w for w in BRAND["forbidden_phrases"] + BRAND["unverified_claims"] if f" {w} " in f" {text} "], p["id"]
        assert not any(x in text for x in ("first20", "€19", "#", "!")), p["id"]


def test_site_photos_never_repeat():
    site = [(p["image"]["photo"], p["image"]["variant"]) for p in PINS if "photo" in p["image"]]
    assert len(site) == len(set(site)) == 16 and {k for k, _ in site} == set(run.PLAN["photos"])


def test_schedule_two_a_day_different_links():
    rows = run.schedule(PINS, dt.date(2027, 1, 4))
    days = {}
    for p, when in rows:
        days.setdefault(when[:10], []).append(p["link"])
    assert len(rows) == 39 and len(days) == 20 and min(days) == "2027-01-04"
    assert all(len(v) == len(set(v)) <= 2 for v in days.values())
    got = list(csv.reader(io.StringIO(run.table(rows))))
    assert got[0] == run.COLUMNS and len(got) == 40
    assert all(r[1] == "" and "utm_campaign=pins_2412" in r[5] for r in got[1:])


def test_numbers():
    assert run.numbers("№3, 7 12 - 14, 7") == [3, 7, 12, 13, 14] and run.numbers("") == []
    with pytest.raises(SystemExit):
        run.numbers("3, abc")


def test_assign_no_repeat_on_one_link():
    assert run.assign(PINS, [{"n": 1}]) == {}                 # кадры заданы в plan.json — номера их не меняют
    free = [{**p, "image": {"video": True}} if "video" in p["image"] else p for p in PINS]
    got = run.assign(free, [{"n": n} for n in (1, 2)])
    assert len(got) == 23
    links = {p["id"]: p["link"] for p in PINS}
    assert max(Counter((links[k], f["n"]) for k, f in got.items()).values()) == 1
    assert len(run.assign(free, [{"n": 1}])) == 12 and run.assign(free, []) == {}


def test_plan_frames():
    """Кадр из плана: не чаще двух раз и не дважды на одной ссылке; место чехла — внутри кадра."""
    used = [(p["link"], p["image"]["frame"]) for p in PINS if "video" in p["image"]]
    assert len(used) == len(set(used)) == 23 and max(Counter(n for _, n in used).values()) <= 2
    for n, x in run.PLAN["frames"].items():
        assert int(n) in {k for _, k in used}
        x0, y0, x1, y1 = x.get("bbox", [0, 0, 1, 1])
        assert 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1 and ("bbox" in x or not x.get("close"))


def test_close_crop():
    x0, y0, x1, y1 = layout.window((1080, 1920), 1.0, [.64, .55, .84, .66], 800)
    assert round(x1 - x0) == round(y1 - y0) == 800 and x0 <= .64 * 1080 and x1 >= .84 * 1080 and x1 <= 1080


def _m(sharp=100.0, clip=0.0, luma=120, small=None):
    return {"sharp": sharp, "clip": clip, "luma": luma, "_small": np.full((60, 60), 90, np.uint8) if small is None else small}


def test_verdict():
    s = {**run.S, "sharp_min": 50, "ssim_min": 0.6}
    assert frames.verdict([_m()], 0, s, 80) is None
    assert frames.verdict([_m(sharp=70)], 0, s, 80) == "резкость" and frames.verdict([_m(sharp=40)], 0, s, 10) == "резкость"
    assert frames.verdict([_m(clip=0.03)], 0, s, 80) == frames.verdict([_m(luma=30)], 0, s, 80) == "экспозиция"
    noise = np.random.default_rng(1).integers(0, 255, (60, 60), np.uint8)
    assert frames.verdict([_m(), _m(small=noise)], 0, s, 80) == "смаз"
    assert frames.verdict([_m(), _m(small=noise)], 0, {**s, "ssim_min": None}, 80) is None


def test_unique_keeps_sharpest():
    a, b, c = ({"phash": h, "sharp": s} for h, s in (("0" * 16, 5), ("0" * 15 + "1", 9), ("f" * 16, 1)))
    assert frames.unique([a, b, c], 8) == [b, c] and frames.unique([a, b, c], 8, ["f" * 16]) == [b]


def _photo(tmp: Path, w: int, h: int, top=(204, 204, 204)) -> Path:
    im = Image.new("RGB", (w, h), top)
    im.paste((120, 60, 30), (w // 4, h // 2, w * 3 // 4, h // 2 + w // 4))
    im.save(tmp / "x.png")
    return tmp / "x.png"


def test_site_pin_has_no_seam(tmp_path):
    im = layout.site(_photo(tmp_path, 1800, 1800), "A", PINS[0]["head"], PINS[0]["sub"])
    assert im.size == (1000, 1500) and im.getpixel((500, 990)) == im.getpixel((500, 1010))
    a = np.asarray(im)[1380:]                                 # последние 120 px свободны
    assert (a == a[0, 0]).all()


def test_every_headline_fits():
    for p in PINS:
        layout.fit(p["head"], 64, 40, 880), layout.fit(p["sub"], 34, 26, 880)


def test_video_layouts(tmp_path):
    f, box = _photo(tmp_path, 1080, 1920), [0.25, 0.5, 0.75, 0.65]
    im, kind = layout.video(f, box, "Head", "Sub")
    assert im.size == (1000, 1500) and kind == "кадр целиком"
    assert layout.video(f, None, "Head", "Sub")[1] == "кадр + плашка"      # чехол не найден — текст только на плашке
    with pytest.raises(ValueError):
        layout.video(_photo(tmp_path, 700, 1200), box, "Head", "Sub")       # больше 1,25×
    with pytest.raises(ValueError):
        layout.video(_photo(tmp_path, 1920, 1080), [0.0, 0.2, 1.0, 0.8], "Head", "Sub")   # чехол обрежется
