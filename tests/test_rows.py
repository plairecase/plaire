"""Строки надписей рвутся по смыслу (проба 27.12: «Park date: where / is the condom?», «Nobody will / know.»)."""
import json
from pathlib import Path

import pytest

from agents.beats import screen_lines, screen_rows
from planner import rows

ROOT = Path(__file__).resolve().parent.parent
SAID = [("Park date: where / is the condom?", "Park date: / where is the condom?"), ("Nobody will / know.", "Nobody will know."),
        ("Condoms, but / tidy?", "Condoms, but tidy?"), ("Condoms, but / make it fashion.", "Condoms, / but make it fashion."), ("Stop sitting on / your condoms.", "Stop sitting / on your condoms."),
        ("They have a case now.", "They have / a case now."), ("Eco-leather. Holds two.", "Eco-leather. / Holds two."),
        ("Now you see / condoms.", "Now you see / condoms."), ("A condom case, / curated.", "A condom case, / curated."),
        ("How many condoms / for one date?", "How many condoms / for one date?"), ("Shh. / Nobody saw.", "Shh. / Nobody saw."),
        ("Right here, two.", "Right here, two."), ("POV: the date / is going well", "POV: the date / is going well")]


@pytest.mark.parametrize("was, now", SAID)
def test_a_row_ends_where_a_speaker_would_pause(was, now):
    (got,), px = rows.fit([was])
    assert got == now and 82 <= px <= 92
    assert rows.fit([got]) == ([got], px)                                  # второй раз ничего не меняет: вечером и утром одно и то же


def test_one_size_for_every_line_of_a_video_and_no_word_changes():
    texts = ["Park date: where / is the condom?", "Right here, two.", "Nobody will / know."]
    sc = rows.script({"beats": [{"n": i + 1, "on_screen": t} for i, t in enumerate(texts)] + [{"n": 4, "on_screen": None}],
                      "hook": {"text": [texts[0]], "mechanic": "question"}, "type_px": 60})
    flat = lambda t: t.replace(" / ", " ")                                                               # noqa: E731
    assert [flat(b["on_screen"]) for b in sc["beats"][:3]] == [flat(t) for t in texts] and sc["beats"][3]["on_screen"] is None
    assert sc["hook"]["text"] == [sc["beats"][0]["on_screen"]] and 80 < sc["type_px"] < 92
    assert "type_px" not in rows.script({"beats": [{"on_screen": "Right here, two."}], "type_px": 82})   # обычному размеру метка не нужна
    locked = {"beats": [{"on_screen": "Nobody will / know."}], "locked_text": True}
    assert rows.script(locked) == locked                                   # тексты владельца — как есть


def test_every_line_of_the_bank_reads_by_sense_and_fits_two_rows():
    for x in json.loads((ROOT / "agents/bank.json").read_text(encoding="utf-8"))["scripts"]:
        got, px = rows.fit([x["hook"], x["inside"], x["end"]])
        for was, now in zip((x["hook"], x["inside"], x["end"]), got):
            assert was.replace(" / ", " ") == now.replace(" / ", " ") and screen_lines(now, "L1", px) <= 2
            for part in now.split(" / "):
                assert rows.width(part.split(), px) <= rows.WIDTH           # в браузере после слова ещё отступ
            assert len(screen_rows(now, "L1", px)) == len(now.split(" / "))


def test_the_picture_draws_the_size_the_plan_asked_for():
    for name in ("MotionText", "ScriptText"):
        src = (ROOT / f"remotion/src/components/{name}.tsx").read_text(encoding="utf-8")
        assert "s.size ?? 92" in src
