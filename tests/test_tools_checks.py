"""Проверки 03.12: Whisper (слова в музыке) и HyperFrames (готовый ролик) — без самих моделей."""
from pathlib import Path

from audio import lyrics
from qc import hf_check


def test_explicit_words_catch_swears_not_lookalikes():
    assert lyrics.explicit_words("Fucking bitches, cumbersome cockpit, class pass") == ["bitches", "fucking"]
    assert lyrics.explicit_words("hold me close tonight") == []


def test_hf_check_skips_without_hyperframes(monkeypatch):
    monkeypatch.setattr(hf_check.shutil, "which", lambda _: None)
    assert hf_check.check(Path("x.mp4"), {"fps": 30, "clips": [], "screens": []}) == {"skipped": "hyperframes не установлен"}


def test_pick_models_prefers_open_rig_and_skips_clay():
    from render3d.pick import pick_models
    ls = [{"Name": n} for n in ("plaire-case-cognac-brown.glb", "plaire-case-cognac-brown-open-rig.glb",
                               "plaire-case-midnight-black.glb", "plaire-case-clay-open-rig.glb", "plaire-3d-open-rig.md")]
    got = {c: f["Name"] for c, f in pick_models(ls).items()}
    assert got == {"cognac": "plaire-case-cognac-brown-open-rig.glb", "black": "plaire-case-midnight-black.glb"}


def test_sfx_in_measure_spaced_and_prioritized():
    """Владелец 04.12 (2): «перебор SFX»; 05.12: «больше SFX в тему» — звук у того, что делает текст
    (pop у выпрыгивающих слов, swish у маркера, тихий тап у остальных входов), не чаще 1 на 0.3 с,
    магнит не вытесняется; магнит = щелчок + тихий низкий удар; вспышка 3D — flicker."""
    import random
    from audio import mix, sfx_plan
    lib = mix.library([{"Name": n} for n in ("soft whoosh 1.wav", "pop.wav", "tap.wav", "phone tap 1.wav", "click.wav",
                                             "keyboard typing 1.wav", "shutter 1.wav", "shutter clicks 1.wav",
                                             "hit 808.wav", "crash 808.wav", "flicker v3.wav")])
    assert "shutter clicks 1.wav" in lib["shutter"] and "pop.wav" in lib["pop"]
    props = {"screens": [
        {"from": 0, "durationInFrames": 60, "text": "Hook", "motion": {"enter": {"preset": "settle", "land": 24},
                                                                       "accent": {"preset": "highlight_box", "start": 8, "land": 21}}},
        {"from": 60, "durationInFrames": 60, "text": "Two", "motion": {"enter": {"preset": "pop_in", "land": 20},
                                                                       "accent": {"preset": "scale_punch", "start": 30, "land": 45}}},
        {"from": 120, "durationInFrames": 60, "text": "Three", "motion": {"enter": {"preset": "blur_rise", "land": 20}}},
        {"from": 180, "durationInFrames": 30, "text": "Hook", "role": "loop",
         "motion": {"enter": {"preset": "blur_rise", "land": 10}}}],
        "threeD": [{"type": "spin", "bgSharp": True, "from": 40, "durationInFrames": 23, "fade": 3}]}
    cues = sfx_plan.enrich(props, [{"t": 1.92, "kind": "whoosh"}, {"t": 2.7, "kind": "magnet"}], 30)
    assert [c["t"] for c in cues if c["kind"] == "pop"] == [round(80 / 30 - 0.05, 2)]   # слова выпрыгнули
    # 17.12 (вечер): у каждой надписи свой звук — тап (чуть раньше посадки) или мягкий «вжик»; акцент — тап
    assert {round(c["t"], 2) for c in cues if c["kind"] == "tick"} == {round(105 / 30, 2), round(140 / 30 - 0.02, 2)}
    assert all(c.get("force") and c.get("text") for c in cues if c["kind"] in ("pop",) or c["t"] == round(140 / 30 - 0.02, 2))
    assert any(c["kind"] == "whoosh" and c["t"] == round(8 / 30, 2) and c["gain_db"] <= -14 for c in cues)  # маркер
    assert any(c["kind"] == "flicker" and c.get("force") for c in cues)                 # вспышка 3D
    assert not any(c["t"] >= 6.0 for c in cues)                                         # луп без звуков текста
    assert all(c["gain_db"] <= -12 for c in cues if c["kind"] in ("pop", "tick", "flicker"))   # тише склеек
    out = mix.pick(lib, cues, random.Random(0))
    ts = sorted(c["t"] for c in out if not c.get("layer") and not c.get("force"))
    assert all(b - a >= 0.3 - 1e-9 for a, b in zip(ts, ts[1:]))
    mg = [c for c in out if c["kind"] == "magnet"]
    assert mg and mg[0]["file"] in ("click.wav", "tap.wav")                 # действие не вытеснено надписью
    assert any(c.get("layer") and c["file"] == "hit 808.wav" and c["t"] == mg[0]["t"] for c in out)
    assert not any("keyboard" in c["file"] for c in out)


def test_hf_safe_zone_ignores_background_ink_at_frame_edge():
    # 19.12: пёстрый фон (листья, руки) давал «x 0–886» / «x 0–1072» на надписях внутри зоны
    assert not hf_check.overflow(0, 886)
    assert not hf_check.overflow(0, 1072)
    assert not hf_check.overflow(126, 900)
    # 20.12: «x 32–886» — лист у левого края; надписи стоят от левого поля или по центру, вылет только влево — фон
    assert not hf_check.overflow(32, 886)
    assert not hf_check.overflow(70, 900)
    assert hf_check.overflow(130, 1010)      # длинная строка правда залезла за правое поле
    assert hf_check.overflow(70, 1010)       # центрированная — в обе стороны
