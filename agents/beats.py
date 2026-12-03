"""Биты монтажа (раздел 11): из чего собирается ролик по сценарию.

Сценарист пишет кадр по смыслу (`shot_need.need`), код здесь решает, какие планы индекса подходят.
Каталог битов — роль бита в ролике: какой кадр нужен по умолчанию, какой звук, сколько минимум длится.
"""
from __future__ import annotations

import re

# need → проверка плана индекса (shot = запись clips_index: shot["vision"])
def _v(s: dict) -> dict:
    return s["shot"]["vision"]


def _closed_to_open(s):
    v = _v(s)
    return v.get("action") == "open" or (v.get("start_state") in ("closed", "opening")
                                         and v.get("end_state") in ("open", "opening"))


def _open_to_closed(s):
    v = _v(s)
    return v.get("action") == "close" or (v.get("start_state") in ("open", "closing")
                                          and v.get("end_state") in ("closed", "closing"))


NEEDS = {
    "any": lambda s: True,
    "open_shows_2": lambda s: bool(_v(s).get("shows_inside") and _v(s).get("two_visible")),
    "open_inside": lambda s: bool(_v(s).get("shows_inside")),
    "insert": lambda s: _v(s).get("action") == "insert",
    "close_click": _open_to_closed,
    "open_action": _closed_to_open,
    "unwrap": lambda s: _v(s).get("action") == "reveal",
    "hero_turn": lambda s: _v(s).get("action") == "rotate",
    "hero_closed": lambda s: _v(s).get("start_state") == "closed" and _v(s).get("end_state") == "closed",
    "detail_macro": lambda s: _v(s).get("action") == "detail_macro",
    "profile": lambda s: bool(_v(s).get("shows_profile")),
    "in_hand": lambda s: _v(s).get("hands") in ("bare", "gloves"),
    "carry": lambda s: _v(s).get("action") == "carry",
    "street": lambda s: _v(s).get("world") == "street_hands",
    "packaging": lambda s: _v(s).get("setting") == "packaging" or _v(s).get("world") == "packaging",
    "wallet_before": lambda s: _v(s).get("setting") == "wallet_before",
    "pocket": lambda s: _v(s).get("setting") == "pocket_bag",
}

# роль бита → кадр по умолчанию, звук (SFX-вид из audio/mix.KINDS), минимальная длина, с
BEATS = {
    "hero_hook":          {"need": "hero_turn", "sfx": None, "min_s": 1.0},
    "problem_hook":       {"need": "any", "sfx": None, "min_s": 1.0},
    "question_hook":      {"need": "any", "sfx": None, "min_s": 1.0},
    "objection_text":     {"need": "hero_closed", "sfx": None, "min_s": 1.0},
    "gift_question":      {"need": "unwrap", "sfx": None, "min_s": 1.0},
    "reveal_inside":      {"need": "open_inside", "sfx": "magnet", "min_s": 1.0},
    "open_inside":        {"need": "open_inside", "sfx": "magnet", "min_s": 1.0},
    "close_click":        {"need": "close_click", "sfx": "magnet", "min_s": 1.0},
    "slow_open":          {"need": "open_action", "sfx": None, "min_s": 1.2},
    "profile_slim":       {"need": "profile", "sfx": None, "min_s": 1.0},
    "proof_pocket":       {"need": "pocket", "sfx": "whoosh", "min_s": 1.0},
    "detail_macro":       {"need": "detail_macro", "sfx": None, "min_s": 1.0},
    "feature":            {"need": "hero_turn", "sfx": None, "min_s": 1.0},
    "answer":             {"need": "any", "sfx": None, "min_s": 1.0},
    "unwrap":             {"need": "unwrap", "sfx": None, "min_s": 1.0},
    "reveal":             {"need": "open_inside", "sfx": "magnet", "min_s": 1.0},
    "insert":             {"need": "insert", "sfx": None, "min_s": 1.0},
    "packing":            {"need": "packaging", "sfx": None, "min_s": 1.0},
    "split_before_after": {"need": "wallet_before", "sfx": None, "min_s": 1.5},
    "objection_list":     {"need": "hero_closed", "sfx": None, "min_s": 1.5},
    "demo":               {"need": "in_hand", "sfx": None, "min_s": 1.0},
    "result_hold":        {"need": "hero_closed", "sfx": None, "min_s": 1.0},
    "cta":                {"need": "hero_closed", "sfx": None, "min_s": 1.0},
    "reaction_text":      {"need": "hero_closed", "sfx": None, "min_s": 1.0},
    "endcard":            {"need": "hero_closed", "sfx": None, "min_s": 1.0},
    "loop":               {"need": "any", "sfx": "whoosh", "min_s": 0.5},
}

# звук бита в сценарии → вид SFX в библиотеке (audio/mix.KINDS); None — звук не ставим
SFX = {"magnet_click": "magnet", "click": "click", "magnet": "magnet", "snap": "magnet", "whoosh": "whoosh",
       "swoosh": "whoosh", "rise": "rise", "crinkle": None, "none": None, None: None}

TYPES = ("premium_product", "problem_solution", "gift_asmr_behind")
LAYOUTS = ("L1", "L2", "L3", "L4", "L5")
TEXT_ANIMS = ("none", "slide_up", "words", "reveal", "type_on")
TRANS3D = (None, "t_spin_match", "t_flip_profile", "t_push_through", "t_drop_in", "t_open_reveal")
AUDIO_MODES = ("music", "sfx_only")          # "source" (ASMR) — запрещён владельцем 03.12
PACES = {"slow": 96, "medium": 112, "fast": 128}     # темп без музыки, BPM

# владелец 03.12: «больше не надо делать ASMR видео» — ASMR не планируется и не монтируется
# (структуры asmr, темп asmr, серия click_of_the_day, ролик целиком на живом звуке, #asmr)
BANNED = {"structure_words": ("asmr",), "paces": ("asmr",), "series": ("click_of_the_day",),
          "audio_modes": ("source",), "hashtags": ("#asmr",)}


def banned(script: dict) -> list[str]:
    """Нарушения запретов владельца (ASMR) в сценарии."""
    vp = script.get("visual_pack") or {}
    mode = (script.get("audio") or {}).get("mode") or vp.get("audio_mode")
    caps = " ".join(str(v) for v in (script.get("captions") or {}).values()).lower()
    out = []
    if any(w in (script.get("structure") or "").lower() for w in BANNED["structure_words"]):
        out.append("ASMR-структура запрещена (владелец 03.12)")
    if vp.get("pace") in BANNED["paces"]:
        out.append("темп asmr запрещён (владелец 03.12)")
    if script.get("series") in BANNED["series"]:
        out.append(f"серия {script['series']} (ASMR) запрещена (владелец 03.12)")
    if mode in BANNED["audio_modes"]:
        out.append("ролик целиком на живом звуке (ASMR) запрещён — музыка или SFX; живой звук только на отдельных битах")
    for h in BANNED["hashtags"]:
        if re.search(re.escape(h) + r"\b", caps):
            out.append(f"хэштег {h} запрещён (владелец 03.12)")
    return out


def reading_s(text: str) -> float:
    """Время чтения (раздел 4.4): 0.3 с + 0.25 с на слово, минимум 1.0 с."""
    words = len([w for w in text.replace("/", " ").split() if w.strip()])
    return max(1.0, 0.3 + 0.25 * words)


def words_per_screen(text: str) -> int:
    """Слов на одном экране; « / » — перенос строки внутри экрана."""
    return len([w for w in text.replace(" / ", " ").split() if w])
