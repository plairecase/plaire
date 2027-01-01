"""Владелец 24.12 про «Park date: where is the condom?»: «убери такой смысл, это очень плохой текст». Смысл закрыт кодом для
каждой надписи, описания и закрепа, сказан сценаристу и критику, а в запасе, шаблонах и пробах его нет."""
import datetime as dt
import json
from pathlib import Path

import pytest

from agents import bank, checks, critic, evening, similarity as sim, writer
from planner import daily_format
from qc import text_check
from tests.test_agents import CFG, DAY, _row
from tests.test_bank import ITEMS, WORLD, _shots, _state

ROOT = Path(__file__).resolve().parents[1]

BAD = ["Park date: / where is the condom?", "Where is the condom?", "Where do you keep / your condoms?", "Wait, where are / the condoms?",
       "Nobody will know.", "No one will / find out.", "And nobody ever knows.", "Lost the condom / again?", "Condoms fell out / at dinner?",
       "Forgot the condoms?", "Got a condom?", "Do you have / a condom?", "Looking for / a condom?", "The date is / going well.",
       "A walk in the park, / and then?", "Your little secret.", "Keep it a secret.", "Shhh.", "Everyone will see it."]
GOOD = ["How many condoms / for one date?", "Two.", "Just in case.", "One pocket.", "Zero drama.", "Dress code: black.", "Guest list: just two.",
        "Private party.", "Now you see / condoms.", "Now you don't.", "Nice wallet.", "It's for condoms.", "Even nicer.", "Reserved parking / for condoms.",
        "Car park full.", "Two spaces.", "Shuts with a click."]


@pytest.mark.parametrize("text", BAD)
def test_the_thrown_out_meaning_is_refused_in_any_words(text):
    assert text_check.meaning(text)
    assert any("владелец убрал" in e for e in text_check.check_screen(text, 3.0))


@pytest.mark.parametrize("text", GOOD)
def test_what_the_owner_approved_passes(text):
    assert not text_check.meaning(text)


def test_lines_are_read_together_too():
    """По отдельности строки безобидны, вместе — та же сцена."""
    def said(*lines):
        sc = writer.to_script(bank.raw({**ITEMS[0], **dict(zip(("hook", "inside", "end"), lines))}, CFG, "black", WORLD), CFG, DAY, 0)
        return [e for e in checks.texts_errors(sc) if "владелец убрал" in e]
    assert not said("Nice wallet.", "It's for condoms.", "Even nicer.")
    assert said("Where is it?", "The condom? Here.", "Good.") and not any(map(text_check.meaning, ("Where is it?", "The condom? Here.", "Good.")))


def test_nothing_ready_to_run_has_it():
    said = {f"bank:{e['id']}": [e[k] for k in ("hook", "inside", "inside_short", "end", "caption", "pinned") if e.get(k)] for e in ITEMS}
    for p in (ROOT / "agents" / "scripts").glob("trial_*.json"):              # остальные файлы — вышедшие ролики начала декабря
        for sc in json.loads(p.read_text(encoding="utf-8")).get("scripts") or []:
            said[f"{p.name}:{sc['id']}"] = [b["on_screen"] for b in sc["beats"] if b.get("on_screen")] + [sc.get("pinned_comment") or ""]
    said["texts.json"] = [s for s in _strings(json.loads((ROOT / "texts.json").read_text(encoding="utf-8")))]
    said["daily_format"] = [s for k, v in vars(daily_format).items() if not k.startswith("_") and isinstance(v, (dict, list, tuple)) for s in _strings(v)]
    assert len(said["texts.json"]) > 50 and len(said["daily_format"]) > 20
    assert not {k: t for k, texts in said.items() for t in texts if text_check.meaning(t)}


# ---------------------------------------------------------------- 31.12 «judge me точно странный… делай нормальный текст уже»
ODD = ["I carry condoms. / Judge me.", "Thought so.", "Say yes anyway.", "It's not / a ring.", "No signal, / no problem.", "Works offline.",
       "No regrets.", "The bar / is low.", "Bar raised. Raising the bar.", "Need a wingman?", "What makes / a keeper?", "My plus one / for tonight:",
       "Chivalry / isn't dead.", "Zero fuss.", "My condoms dress / better than me.", "POV: you're / a condom.", "Change my mind.", "Thank me later.",
       "Creased wrappers / in your bag?", "Tired of / bent wrappers?", "Loose wrappers / get creased.", "Magnet closure."]
PLAIN = ["Stop calling / it a wallet.", "Your phone / has a case.", "So do my condoms.", "Need a / gift idea?", "Look closer.", "Turn the / sound on.",
         "Hear me out:", "Red flag / or green flag?", "One case. / Two condoms.", "A better place / for condoms.",
         "No more foil / in your pockets.", "Closes with a magnet.", "Flat and neat."]


@pytest.mark.parametrize("text", ODD)
def test_odd_phrases_are_refused(text):
    assert checks.odd(text)


@pytest.mark.parametrize("text", PLAIN)
def test_plain_words_pass(text):
    assert not checks.odd(text)


def test_an_odd_line_stops_the_script_and_nothing_ready_has_one():
    e = next(x for x in ITEMS if x["id"] == "phone")
    errs = lambda **k: [x for x in checks.message_errors(writer.to_script(bank.raw({**e, **k}, CFG, "black", WORLD), CFG, DAY, 0))   # noqa: E731
                        if "понятные с первого чтения" in x]
    assert errs(hook="I carry condoms. / Judge me.") and errs(end="Thought so.") and not errs()
    ready = [e[k] for e in ITEMS for k in ("hook", "inside", "inside_short", "end", "caption", "pinned") if e.get(k)]
    ready += [s for k in ("HOOKS", "STORY_LINES", "FACTS", "PAYOFFS", "PINNED") for s in _strings(getattr(daily_format, k))]
    assert not {t: checks.odd(t) for t in ready if checks.odd(t)}
    w = writer.static_prompt(CFG, json.loads((ROOT / "brand.json").read_text(encoding="utf-8")), 3)
    c = (ROOT / "agents/prompts/critic.md").read_text(encoding="utf-8")
    assert all("judge me" in t.lower() and "learned English at school" in t for t in (w, c)) and "a little witty" not in w + c


def _strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from _strings(v)
    elif isinstance(x, (list, tuple, set)):
        for v in x:
            yield from _strings(v)


def test_writer_and_critic_are_told():
    brand = json.loads((ROOT / "brand.json").read_text(encoding="utf-8"))
    w, c = writer.static_prompt(CFG, brand, 3), (ROOT / "agents/prompts/critic.md").read_text(encoding="utf-8")
    for text in (w, c):
        assert "owner's taste" in text and "remove this" in text and "nobody will know" in text.lower()
    assert "Park date" not in w + c                                        # готового вопроса под рукой у модели нет
    from qc import seen
    hints = " ".join(str((x.get("stage") or {}).get("suits")) for x in seen.takes().values())
    assert not any(w in hints for w in ("a day date", "a walk", "secret"))   # такую подсказку сценарист и принял за тему


# ---------------------------------------------------------------- короткие хуки: одно служебное слово — ещё не повтор
@pytest.mark.parametrize("a, b, same", [("What's your sign?", "What's in my bag?", False), ("Plans for midnight?", "Big plans?", False),
                                        ("Nice wallet.", "Nice wallet.", True), ("How many condoms for one date?", "How many condoms fit one date?", True)])
def test_shared_word_must_mean_something(a, b, same):
    assert bool(sim.shared(a, b)) is same


# ---------------------------------------------------------------- критик: запас с форой, порог — без неё
def _won(*marks):
    return critic.decide(CFG, {"scores": [_row(i, m) for i, m in marks], "winner": marks[0][0], "asks": []}, [i for i, _ in marks])["winner"]


def test_our_own_joke_wins_a_close_call():
    own, ai = f"{DAY.isoformat()}_bank_nice_cognac", f"{DAY.isoformat()}_a1"
    assert critic.bonus(CFG, own) == CFG["agents"]["bank"]["bonus"] == 2 and critic.bonus(CFG, ai) == 0 == critic.bonus({"agents": {}}, own)
    m17, m16, m15, m14 = ([3, 3, 3, 2, 2, 2, 2], [3, 3, 2, 2, 2, 2, 2], [3, 2, 2, 2, 2, 2, 2], [2] * 7)
    assert _won((ai, m17), (own, m16)) == own and _won((ai, [3, 3, 3, 3, 2, 2, 3]), (own, m16)) == ai
    assert _won((ai, m15), (own, m14)) == ai                                  # фора порог не заменяет и чужой сценарий не роняет
    assert _won((own, m14)) is None


def test_zero_for_the_text_or_the_story_is_a_refusal():
    """Пять пунктов по три — уже 15 из 21: забракованный смысл прошёл бы порог."""
    ai, own = f"{DAY.isoformat()}_a1", f"{DAY.isoformat()}_bank_nice_cognac"
    assert _won((ai, [3, 3, 3, 3, 0, 3, 3])) is None and _won((ai, [3, 3, 3, 3, 3, 3, 0])) is None
    assert _won((ai, [3, 3, 3, 3, 0, 3, 3]), (own, [3, 2, 2, 2, 2, 2, 2])) == own


# ---------------------------------------------------------------- вторая строка тоже не вчерашняя
def test_second_line_does_not_repeat_three_videos_in_a_row():
    c = bank.raw({**ITEMS[0], "inside": "Two condoms.", "hook": "Family plans?", "end": "Not yet."}, CFG, "black", WORLD)
    row = lambda two, **k: {"date": "2026-12-20", "id": "x", "on_screen": ["Any hook", two, "Any end."], "caption_tt": "", "hook": "Any hook", **k}  # noqa: E731
    errs = lambda a: [e for e in checks.story_errors(c, a) if e.startswith("экран 2")]                                                 # noqa: E731
    assert errs([row("Two condoms.")]) and not errs([row("Two condoms.", origin="test")])
    assert not errs([row("Two condoms."), *[row(x) for x in ("A.", "B.", "C.")]])
    assert evening.middles([row("Two / condoms."), row("X", origin="test")]) == ["Two condoms."]


# ---------------------------------------------------------------- сценарий дня рукой
def test_picks_are_read_from_one_line():
    d = dt.date
    assert evening.picks("2026-12-28=dressed, 2026-12-27=nice@fountain") == [(d(2026, 12, 27), "nice", "fountain"), (d(2026, 12, 28), "dressed", None)]
    for bad in ("2026-12-27", "завтра=nice", "2026-12-27=@fountain"):
        with pytest.raises(ValueError):
            evening.picks(bad)


class Disk:
    def __init__(self, **files):
        self.files = files

    def read_json(self, p, default=None):
        return self.files.get(p, default)

    def write_json(self, p, d):
        self.files[p] = json.loads(json.dumps(d))


def _pick(monkeypatch, wanted, releases=None, state=None):
    cfg = {**json.loads(json.dumps(CFG)), "releases": releases or {}}
    cfg["drive"]["state"] = "_autoedit_state"
    monkeypatch.setattr(evening, "load_state", lambda drive, c, day=None: state or _state())
    disk = Disk(**{"_autoedit_state/agents/chosen/2026-12-27.json": {"winner": "old", "script": {"hook": {"text": ["Old hook"]}}}})
    return evening.pick(disk, cfg, evening.picks(wanted), evening.aloud(wanted)), disk.files


def test_picked_script_is_the_script_of_the_day(monkeypatch):
    log, files = _pick(monkeypatch, "2026-12-27=guess 2026-12-28=nosuch 2026-12-29=phone")
    day = files["_autoedit_state/agents/chosen/2026-12-27.json"]
    assert day["picked"] and day["winner"] == day["script"]["id"] == "2026-12-27_bank_guess_black" and day["from_bank"] == "guess"
    assert [b["on_screen"] for b in day["script"]["beats"][:3]] == ["Guess what this is.", "A condom case.", "Not a wallet."]
    assert files["_autoedit_state/agents/chosen/2026-12-29.json"]["from_bank"] == "phone"                   # ошибка дня не мешает другим
    assert set(files[f"_autoedit_state/{bank.MEMORY}"]["used"]) == {"guess", "phone"}
    assert [x[0] for x in log] == ["✅", "❌", "✅"] and "было «Old hook»" in log[0] and "нет «nosuch»" in log[1]
    assert "_autoedit_state/agents/chosen/2026-12-28.json" not in files


def test_a_picked_script_may_speak(monkeypatch):
    """01.01 «Включи тот голос»: критик шутку, выбранную руками, не видел — голос ей даёт «:voice»."""
    from planner import voice
    log, files = _pick(monkeypatch, "2026-12-27=guess:voice 2026-12-28=phone 2026-12-29=soundon:voice")
    of = lambda d: files[f"_autoedit_state/agents/chosen/2026-12-{d}.json"]["script"]                        # noqa: E731
    st = voice.settings(CFG)
    assert "с голосом" in log[0] and "с голосом" not in log[1] + log[2]                                     # «Turn the sound on» — герой щелчок
    assert [voice.decide(of(d), st, set(), dt.date(2026, 12, d))[0] for d in (27, 28, 29)] == [True, False, False]
    assert [voice.needed(of(d), st) for d in (27, 28, 29)] == [True, False, False]
    assert not voice.decide(of(27), st, {"2026-12-26"}, dt.date(2026, 12, 27))[0]                           # не два дня подряд — и для него


def test_a_day_with_a_ready_film_gets_a_script_for_a_new_preview(monkeypatch):
    """25.12: ролик на 4 января уже стоял, а у террасы нашлась настоящая концовка. Сценарий пишем, но выходит прежний ролик."""
    log, files = _pick(monkeypatch, "2026-12-26=guess", releases={"2026-12-26": "black"})
    assert log[0].startswith("✅") and "выйдет готовый «black»" in log[0]
    assert files["_autoedit_state/agents/chosen/2026-12-26.json"]["from_bank"] == "guess"


def test_a_named_scene_must_exist():
    with pytest.raises(ValueError, match="сцена moon не собирается"):
        bank.choose(CFG, _state(), DAY, "guess", "moon")


def test_the_next_pick_knows_what_the_last_one_took():
    sc = {"id": "2026-12-27_bank_nice_black", "take": ["H.MOV"], "act3d": "sc_st_lid"}
    got = evening.as_shown(sc, _shots(), dt.date(2026, 12, 27))
    assert got["first_shots"] == ["H#1"] and got["scenes3d"] == ["sc_st_lid"] and got["hooks"] == ["2026-12-27_bank_nice_black:hook"]
