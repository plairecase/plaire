"""Владелец 22.12: «Не надо цифры!» — на экране числа словами, кто бы ни написал текст."""
import json
import re
from pathlib import Path

import pytest

from qc import claims, numbers

ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("was, now", [
    ("Holds 2.", "Holds two."), ("2 on board.", "Two on board."), ("Found: 2.", "Found: two."),
    ("New office. Fits 2.", "New office. Fits two."), ("Eco-leather. 2 inside.", "Eco-leather. Two inside."),
    ("Room for 2 / condoms", "Room for two / condoms"), ("€29", "Twenty-nine euros"), ("Only 29 €", "Only twenty-nine euros"),
    ("14-day returns", "Fourteen-day returns"), ("From 1 to 10", "From one to ten"), ("Two. Check.", "Two. Check."), ("", ""),
])
def test_numbers_are_spelled(was, now):
    assert numbers.spell(was) == now and not numbers.digits(numbers.spell(was))


@pytest.mark.parametrize("text", ["Open 24/7", "Shot in 9:16", "1.5 seconds", "2x better", "#2 pick"])
def test_what_words_cannot_say_is_reported(text):
    assert numbers.spell(text) == text and numbers.digits(text)


def test_every_screen_text_of_a_script_is_spelled():
    sc = {"id": "2026-12-24_x", "hook": {"text": ["2 condoms, / one case."], "mechanic": "fact"}, "hook_backup": "Fits 2.",
          "hook_options": ["2 a day"], "beats": [{"n": 1, "beats": [1, 5], "on_screen": "2 condoms, / one case."},
                                                 {"n": 2, "beats": [6, 9], "on_screen": None}],
          "captions": {"tiktok": "holds 2 plaire.eu #plaire"}}
    got = numbers.script(sc)
    assert got["hook"]["text"] == ["Two condoms, / one case."] == [got["beats"][0]["on_screen"]]
    assert got["hook_backup"] == "Fits two." and got["beats"][1]["on_screen"] is None and got["hook_options"] == ["Two a day"]
    assert got["id"] == sc["id"] and got["beats"][0]["beats"] == [1, 5] and got["captions"] == sc["captions"]
    assert sc["beats"][0]["on_screen"] == "2 condoms, / one case."                  # исходный сценарий не тронут


def test_no_digits_in_the_bank_and_in_the_template():
    from planner import daily_format as df
    for e in json.loads((ROOT / "agents/bank.json").read_text(encoding="utf-8"))["scripts"]:
        assert not re.search(r"\d", e["hook"] + e["inside"] + e["end"]), e["id"]
    assert not any(numbers.digits(t) for t in df.HOOKS + df.FACTS + df.PAYOFFS)


def test_callouts_have_no_digits():
    from planner import hybrid
    assert hybrid._fact(["Eco-leather", "Holds 2"], "pocket" if "pocket" in dict(hybrid.FEATURE_FACT) else
                        next(k for k, w in hybrid.FEATURE_FACT if w in "holds 2")) == "Holds two"


def test_a_count_needs_the_open_case():
    """Счёт того, что внутри, стоит на открытом чехле: «Two on board.» под закрытым — надпись мимо кадра."""
    for t in ("Two on board.", "Found: two.", "Both of them.", "In here. Both.", "Two survivors.", "Valid for two.",
              "They wait in here.", "Holds 2."):
        assert "inside" in claims.claims(t), t
    for t in ("Two colours.", "Both hands free.", "One pocket.", "Two seconds.", "Case closed.", "From wallet to this."):
        assert "inside" not in claims.claims(t), t
