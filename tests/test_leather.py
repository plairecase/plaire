"""Тон 3D-чехла — как у настоящего в соседнем кадре (render3d/leather): меняется только кожа нашего рендера."""
import json
from pathlib import Path
from types import SimpleNamespace as NS

import cv2
import numpy as np
import pytest

from render3d import leather as le

ROOT = Path(__file__).resolve().parents[1]
LAB = {"кожа": (45, 20.3, 25.6), "полоска": (62.8, 13.3, 42.1), "фольга": (56, 4.7, 44), "стена": (89, 2.3, 12.7), "тень стены": (62, 2.0, 7.0),
       "магнит": (70, 0.0, 1.0), "чёрная кожа": (17, 0.3, 0.8)}


def rgb(lab):
    return np.clip(cv2.cvtColor(np.float32([[lab]]), cv2.COLOR_LAB2RGB)[0, 0] * 255 + 0.5, 0, 255).astype(np.uint8)


def frame(names=tuple(LAB)):
    """Кадр из полос: по полосе на материал; кожа — первая, самая широкая."""
    rows = [np.tile(rgb(LAB[n]), (120 if n == "кожа" else 40, 60, 1)) for n in names]
    return np.vstack(rows)


def lab_of(img, name, names=tuple(LAB)):
    y = 0
    for n in names:
        h = 120 if n == "кожа" else 40
        if n == name:
            return np.median(le._lab(img[y + 8:y + h - 8]).reshape(-1, 3), axis=0)
        y += h


def test_leather_moves_to_the_real_tone_and_nothing_else():
    a, want = frame(), le.table()["IMG_1440.MOV"]["cognac"]
    have = le.own([a])
    assert np.abs(np.subtract(have, LAB["кожа"])).max() < 1.0
    b = le.paint(a, le.by(have, want))
    assert np.linalg.norm(lab_of(b, "кожа") - want) < 2.5
    for n in ("стена", "тень стены", "магнит", "фольга", "чёрная кожа"):
        assert np.abs(lab_of(b, n) - lab_of(a, n)).max() < 0.8, n
    assert lab_of(b, "полоска")[0] < lab_of(a, "полоска")[0] - 5                     # полоска — та же кожа: темнеет вместе


def test_shift_is_limited_and_skipped_when_close():
    have = (45.0, 20.0, 26.0)
    assert le.by(have, (46.0, 21.0, 27.0)) is None and le.by(None, have) is None and le.by(have, None) is None
    for want in ((90, 60, 80), (5, -20, -30)):
        for c in le.LIMIT:
            s = le.by(have, want, c) or le.Shift(*le.STAY, have[0], c)
            assert s.color == c and all(lo <= x <= hi for x, (lo, hi) in zip(s, le.LIMIT[c]))
    assert le.by((17, 0.3, 0.0), (46, -0.8, 7.2), "black") is None                  # светлее и зеленее чёрный не станет
    img = frame()
    assert le.paint(img, None) is img                                              # менять нечего — тот же кадр


def test_alpha_stays():
    a = np.dstack([frame(), np.random.default_rng(1).integers(0, 256, frame().shape[:2], dtype=np.uint8)])
    b = le.paint(a, le.by((45, 20, 26), (37, 23, 38)))
    assert b.shape == a.shape and (b[..., 3] == a[..., 3]).all()


def test_table_is_measured_and_known():
    for name, t in le.table().items():
        if "cognac" in t:
            L, a, b = t["cognac"]
            assert 25 < L < 70 and 12 < a < 36 and 10 < b < 64, name
        if "black" in t:
            L, a, b = t["black"]
            assert 4 < L < 50 and np.hypot(a, b) < le.DARK[0][0], name
        assert set(t) and set(t) <= set(le.LIMIT), name
        assert "drive" not in name.lower() and "/" not in name                       # только имена файлов, не id Диска
    assert le.near(["IMG_1393.mov"]) is None and le.near(["нет такого"]) is None and le.near([]) is None
    assert le.near(["IMG_1393.mov"], "black")[0] > 3 * le.near(["IMG_1386.MOV"], "black")[0]       # чёрный тоже разный
    a, b = le.near(["IMG_1440.MOV"]), le.near(["IMG_2012.MOV"])
    assert le.near(["IMG_1440.MOV", "IMG_2012.MOV", "IMG_1393.mov"]) == pytest.approx(np.mean([a, b], axis=0))


def _plan():
    clips = [{"from": 0, "src": "clips/c0.mp4"}, {"from": 60, "src": "clips/c1.mp4", "lib3d": "sc_mo_air_cognac"},
             {"from": 120, "src": "clips/c2.mp4"}, {"from": 180, "src": "clips/c3.mp4", "lib3d": "dark_macro_open_cognac"}]
    segs = [NS(name="IMG_2012.MOV"), NS(name="lib3d/sc_mo_air_cognac_v3.mp4"), NS(name="IMG_1440 задом"), NS(name="lib3d/dark.mp4")]
    return {"clips": clips, "sweeps": [{"at": 120, "pre": 16, "src": "lib3d/tr_hover_cognac_v3.webm"}]}, segs


def test_daily_montage_touches_only_our_clips(monkeypatch, tmp_path):
    got = []
    monkeypatch.setattr(le, "adapt", lambda src, out, names, color, inside, run, home:
                        got.append((src.name, out.name, tuple(names))) or (0.8, 2.0, 9.0, 45.0))
    monkeypatch.setattr(le, "adapt_turn", lambda src, out, a, b, cut, inside: got.append((src.name, out.name, (a, b), cut)) or
                        {"cognac": (le.Shift(1, 0, 0, 45), le.Shift(0.8, 2, 9, 45))})
    props, segs = _plan()
    memo, of = {}, lambda n: "IMG_1440.MOV" if "задом" in n else n
    done = le.montage(props, segs, tmp_path, "cognac", of, memo, log=lambda m: None)
    assert [g[0] for g in got] == ["c1.mp4", "tr_hover_cognac_v3.webm"] and len(done) == 2
    assert got[0][2] == ("IMG_2012.MOV", "IMG_1440.MOV", *le.studio("cognac")) and got[1][2:] == ((None, "IMG_1440.MOV"), 16)  # до склейки — 3D
    assert [c["src"] for c in props["clips"]][0::2] == ["clips/c0.mp4", "clips/c2.mp4"]   # съёмка владельца — как была
    assert props["clips"][1]["src"] == "clips/" + got[0][1] and props["sweeps"][0]["src"] == "lib3d/" + got[1][1]
    got.clear()                                                                    # вторая сборка: из исходного клипа, не из крашеного
    le.montage(props, segs, tmp_path, "cognac", of, memo, log=lambda m: None)
    assert [g[0] for g in got] == ["c1.mp4", "tr_hover_cognac_v3.webm"]


def test_the_old_pass_has_its_cut_in_the_middle(monkeypatch, tmp_path):
    """У прежнего пролёта (cut_float) нет поля pre: 24.12 подгонка тона на нём падала — и ролик дня вместе с ней."""
    got = []
    monkeypatch.setattr(le, "adapt_turn", lambda src, out, a, b, cut, inside: got.append((src.name, (a, b), cut, inside)) or
                        {"cognac": (le.Shift(1, 0, 0, 45), le.Shift(0.8, 2, 9, 45))})
    clips = [{"from": 0, "src": "clips/c0.mp4"}, {"from": 60, "src": "clips/c1.mp4"}]
    props = {"clips": clips, "sweeps": [{"at": 60, "dur": 14, "startFrom": 30, "src": "lib3d/cut_float_cognac_v3.webm", "color": "cognac"}]}
    done = le.montage(props, [NS(name="IMG_2012.MOV"), NS(name="IMG_1440.MOV")], tmp_path, "cognac", log=lambda m: None)
    assert got == [("cut_float_cognac_v3.webm", ("IMG_2012.MOV", "IMG_1440.MOV"), 37, False)] and len(done) == 1


def _names(monkeypatch, tmp_path, scenes, segs, color):
    """Какие дубли montage передаёт adapt на каждый 3D-клип: [(имена, куски сцены, студия ли)]."""
    got = []
    monkeypatch.setattr(le, "adapt", lambda src, out, names, color, inside, run, home: got.append((names, [r.name for r in run], home)))
    clips = [{"from": 60 * k, "src": f"clips/c{k}.mp4", **({"lib3d": x} if x else {})} for k, x in enumerate(scenes)]
    le.montage({"clips": clips}, [NS(name=n) for n in segs], tmp_path, color, log=lambda m: None)
    return got


def test_last_scene_after_a_shady_street_keeps_the_studio_tone(monkeypatch, tmp_path):
    street, home = le.near(["IMG_8801.MOV"]), le.near(le.studio("cognac"))
    assert home[0] > street[0] + 8
    segs = ["IMG_8801.MOV", "lib3d/x_cognac_v3.mp4"]
    (names, _, studio), = _names(monkeypatch, tmp_path, [None, "sc_mo_air_cognac"], segs, "cognac")     # сцена с декорацией
    L, a, b = le.near(names)
    assert street[0] + 4 < L < home[0] and a < street[1] and b > street[2] and not studio
    for color in ("cognac", "black"):                                              # чистая студия — одна во всех роликах
        assert not _names(monkeypatch, tmp_path, [None, f"sc_st_toss_{color}"], segs, color)           # закрытый — как отрендерен
        (names, _, studio), = _names(monkeypatch, tmp_path, [None, f"sc_st_walk_{color}"], segs, color)
        assert names == le.studio(color, True) and studio and le.foil_like(names) != le.foil_like([])


def test_a_scene_cut_between_two_captions_has_one_tone(monkeypatch, tmp_path):
    """Проба 24.12: тон мерился по кускам — на невидимой склейке чехол светлел рывком."""
    segs = ["IMG_8801.MOV", "lib3d/a.mp4", "lib3d/a.mp4", "IMG_1438.MOV"]
    for scene in ("sc_st_walk_cognac", "sc_mo_air_cognac"):
        got = _names(monkeypatch, tmp_path, [None, scene, scene, None], segs, "cognac")
        assert len(got) == 2 and got[0] == got[1] and got[0][1] == ["c1.mp4", "c2.mp4"]
    got = _names(monkeypatch, tmp_path, ["sc_mo_air_cognac", None, "sc_mo_air_cognac"], ["lib3d/a.mp4", "IMG_8801.MOV", "lib3d/a.mp4"], "cognac")
    assert [g[1] for g in got] == [["c0.mp4"], ["c2.mp4"]]                          # между ними съёмка — это уже два плана


def _flat(rows: dict, n: int = 80) -> np.ndarray:
    lab = np.vstack([np.tile(np.float32(x), (n, 200, 1)) for x in rows.values()])
    return np.clip(cv2.cvtColor(lab, cv2.COLOR_LAB2RGB) * 255 + 0.5, 0, 255).astype(np.uint8)


def _row(img: np.ndarray, k: int, n: int = 80) -> np.ndarray:
    return np.median(le._lab(img)[n * k + 25:n * k + 55, 40:160].reshape(-1, 3), axis=0)


def test_studio_case_keeps_the_tone_it_was_rendered_in(monkeypatch, tmp_path):
    """Кожа студийных сцен отрендерена в тоне студийных дублей: в монтаже её не трогают (подгонка гасила блик), только фольгу."""
    img, wrote = _flat({"стена": (88, 1.5, 9), "кожа": (20, 0.2, 0), "блик": (30, 0, 0.5)}), []
    monkeypatch.setattr(le, "read", lambda p: ([img] * 8, "30/1"))
    monkeypatch.setattr(le, "write", lambda frames, rate, out: wrote.append(frames))
    names = le.studio("black", True)
    assert le.adapt(tmp_path / "a.mp4", tmp_path / "b.mp4", names, "black", True, (), True) is None and not wrote
    monkeypatch.setattr(le, "foil", lambda *a: le.Foil(70.0, ((40, 5, 40),) * 5, ((60, -3, 45),) * 5))
    assert isinstance(le.adapt(tmp_path / "a.mp4", tmp_path / "b.mp4", names, "black", True, (), True), le.Foil)
    for k in range(3):
        assert np.linalg.norm(_row(wrote[0][0], k) - _row(img, k)) < 0.6


def test_daily_montage_survives_a_failure_and_needs_a_measured_take(monkeypatch, tmp_path):
    def boom(*a):
        raise RuntimeError("нет ffmpeg")
    monkeypatch.setattr(le, "adapt", boom)
    monkeypatch.setattr(le, "adapt_turn", boom)
    props, segs = _plan()
    before = json.dumps(props)
    assert le.montage(props, segs, tmp_path, "cognac", log=lambda m: None) == [] and json.dumps(props) == before
    for f in ("adapt", "adapt_turn"):
        monkeypatch.setattr(le, f, lambda *a: pytest.fail("замера нет — клип как есть"))
    assert le.montage(props, [NS(name=f"новый{k}.mov") for k in range(4)], tmp_path, "black", log=lambda m: None) == []


# ------------------------------------------------------------------ фольга упаковок
def _inside(foil=(36, 2.6, 38), strap=(60, 14, 38)):
    """Раскрытый чехол: кожа, ремешок, фольга в складках, магнит и стена — полосами; складки — светлота ±10 вдоль полосы."""
    rows = {n: np.tile(np.float32(LAB[n]), (60, 160, 1)) for n in ("кожа", "магнит", "стена", "чёрная кожа")}
    rows["ремешок"], rows["фольга"] = (np.tile(np.float32(x), (60, 160, 1)) for x in (strap, foil))
    rows["фольга"][..., 0] += 10 * np.sin(np.linspace(0, 8 * np.pi, 160))
    img = np.clip(cv2.cvtColor(np.vstack(list(rows.values())), cv2.COLOR_LAB2RGB) * 255 + 0.5, 0, 255).astype(np.uint8)
    return img, {n: slice(60 * k + 6, 60 * k + 54) for k, n in enumerate(rows)}


@pytest.mark.parametrize("take", ["-6741131299191009673.MP4", "IMG_1440.MOV", "ещё не замерен"])
def test_foil_shines_like_the_real_one_and_nothing_else_moves(take):
    """Разбор 23.12: в «Two» фантики над водой были болотными, а в следующем настоящем кадре — кремовые."""
    img, at = _inside()
    x = le.foil([img], [take])
    out = le.paint(img, None, shine=x)
    lab, new = le._lab(img), le._lab(out)
    want = le.foil_like([take])
    assert np.linalg.norm(np.median(new[at["фольга"]].reshape(-1, 3), axis=0) - want[2]) < 6, take
    for n in ("кожа", "ремешок", "магнит", "стена", "чёрная кожа"):
        assert np.abs(new[at[n]] - lab[at[n]]).max() < 1.5, n
    a, b = (v[at["фольга"]][10, :, 0] for v in (lab, new))
    assert np.corrcoef(a, b)[0, 1] > 0.97 and 1.0 <= (b.max() - b.min()) / (a.max() - a.min()) <= le.RISE + 0.1   # складки те же


def test_foil_of_the_black_case_and_only_inside_the_mask():
    img, at = _inside(foil=(52, 10.4, 49), strap=(12, 0.5, 0.5))
    x = le.foil([img], ["IMG_2007.MOV"], "black")
    half = np.zeros(img.shape[:2], np.float32)
    half[:, :80] = 1
    out = le._lab(le.paint(img, None, mask=half, shine=x))[at["фольга"]]
    assert np.median(out[:, :70, 0]) > 70 and np.abs(out[:, 90:] - le._lab(img)[at["фольга"]][:, 90:]).max() < 1.0
    assert le.foil([img[at["кожа"]]], ["IMG_2007.MOV"]) is None                     # чехол закрыт — фольги нет
    good, at = _inside(foil=le.foil_like(["IMG_1278.mov"])[2])
    assert le.foil([good], ["IMG_1278.mov"]) is None                                # уже такая


def test_foil_table_goes_from_fold_to_glare():
    t = le._json()["foil"]
    assert t[""] and set(t) - {""} <= set(le.table())
    for name, rows in t.items():
        assert len(rows) == len(le.STEPS) and [r[0] for r in rows] == sorted(r[0] for r in rows), name
        assert all(15 < L < 95 and np.hypot(a, b) <= 50 for L, a, b in rows), name      # «Слишком яркие цвета» — кислотного нет
        assert rows[2][0] <= 81 and rows[4][0] - rows[2][0] >= 9, name                  # бликам есть куда расти: иначе плоская бумага


def test_open_scenes_get_their_foil_even_from_a_new_take(monkeypatch, tmp_path):
    got = []
    monkeypatch.setattr(le, "adapt", lambda src, out, names, color, inside, run, home: got.append(inside) or
                        le.Foil(76.0, ((40, 3, 38),) * 5, ((70, 7, 20),) * 5))
    props, segs = _plan()
    props["clips"][1]["lib3d"], props["sweeps"] = "sc_st_lid_cognac", []
    said = []
    assert le.montage(props, [NS(name="новый.mov"), *segs[1:2], NS(name="новый 2.mov"), segs[3]], tmp_path, "cognac", log=said.append)
    assert got == [True] and "фольга: светлота 40 → 70" in said[0]


def _alpha(names=tuple(LAB)):
    img = frame(names)
    return np.dstack([img, np.full(img.shape[:2], 255, np.uint8)])


def test_black_leather_follows_the_real_one_and_nothing_else_moves():
    a = _alpha()
    have = le.own([a], "black")
    assert np.abs(np.subtract(have, LAB["чёрная кожа"])).max() < 1.0 and le.own([a[..., :3]], "black") is None     # сцены не трогаем
    dark, grey = (le.paint(a, le.by(have, le.near([n], "black"), "black")) for n in ("IMG_1386.MOV", "IMG_1955.mov"))
    assert lab_of(dark, "чёрная кожа")[0] < 0.62 * have[0]
    for n in ("кожа", "полоска", "фольга", "магнит", "стена"):
        assert np.abs(lab_of(dark, n) - lab_of(a, n)).max() < 0.8, n
    assert np.abs(lab_of(grey, "чёрная кожа") - lab_of(a, "чёрная кожа")).max() < 0.8             # светлее не становится


def test_the_tone_turns_from_one_shot_to_the_other():
    a = _alpha()
    ends = le.turn([a], "IMG_1955.mov", "IMG_1386.MOV")
    assert set(ends) == {"black"}                                                  # коньячного чехла в этих планах нет
    tone = [lab_of(le.paint(a, le.at(ends, k, 8)), "чёрная кожа")[0] for k in (0, 5, 8, 10, 24)]
    assert tone == sorted(tone, reverse=True) and tone[3] == tone[4] < 0.62 * tone[0]
    assert tone[2] < tone[4] + 0.25 * (tone[0] - tone[4])                          # чехол сел на новый план — тон уже его
    one = le.turn([a], "IMG_2008.MOV", None)                                       # второй план — 3D-сцена: тон один весь полёт
    assert "cognac" in one and all(p == q for p, q in one.values()) and one.get("black", [NS(light=1)])[0].light == 1
    assert le.turn([a], None, None) == {} and le.turn([a], "нет", "такого") == {}
    assert le.paint(a, le.at({}, 5, 8)) is a


def test_switch_and_wiring():
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))["hybrid"]
    assert cfg["match_leather"] is True
    s = (ROOT / "scripts/make_videos.py").read_text(encoding="utf-8")
    assert s.index("shutil.copyfile(get_src(st_[key_])") < s.index("leather_mod.montage(") < s.index('d / "_silent.mp4", cfg)')
    assert s.index("leather_mod.montage(") < s.index("front_matte(p, REMOTION")     # вырезанный чехол — уже в тоне плана под ним


@pytest.mark.skipif(not __import__("shutil").which("ffmpeg"), reason="нет ffmpeg")
@pytest.mark.parametrize("ext", ["mp4", "webm"])
def test_clip_is_repainted(tmp_path, ext):
    names = ("кожа", "стена")
    img = np.tile(frame(names), (2, 3, 1))[:240, :160]
    fr = [np.dstack([img, np.full(img.shape[:2], 255, np.uint8)]) if ext == "webm" else img] * 5
    le.write(fr, "30/1", tmp_path / f"a.{ext}")
    shift = le.adapt(tmp_path / f"a.{ext}", tmp_path / f"b.{ext}", ["IMG_1440.MOV", "IMG_1393.mov"])
    out, rate = le.read(tmp_path / f"b.{ext}")
    assert shift and len(out) == 5 and rate == "30/1" and out[0].shape == fr[0].shape
    assert np.linalg.norm(lab_of(out[2], "кожа", names) - le.table()["IMG_1440.MOV"]["cognac"]) < 4
    assert np.linalg.norm(lab_of(out[2], "стена", names) - LAB["стена"]) < 2.5
    assert le.adapt(tmp_path / f"a.{ext}", tmp_path / f"c.{ext}", ["IMG_1393.mov"]) is None and not (tmp_path / f"c.{ext}").exists()
