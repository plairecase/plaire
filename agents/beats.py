"""Биты монтажа (раздел 11): из чего собирается ролик по сценарию.

Сценарист пишет кадр по смыслу (`shot_need.need`), код здесь решает, какие планы индекса подходят.
Каталог битов — роль бита в ролике: какой кадр нужен по умолчанию, какой звук, сколько минимум длится.
"""
from __future__ import annotations

import functools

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


def _open_proof(s):
    """Блок 1 (21.12): по кадрам дубля (qc/inside) видно, как чехол открывается, и потом внутри ≥ 1 с."""
    from qc import inside
    pr = inside.proof(s["shot"].get("inside"))
    return bool(pr and pr["open"])


NEEDS = {
    "any": lambda s: True,
    "open_proof": _open_proof,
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
    # Apple motion (docs/apple-motion.md §5): биты a_*; 3D-биты держат реальный план под 3D (нет модели — виден он)
    "a_introducing_open":  {"need": "hero_closed", "sfx": None, "min_s": 1.0},
    "a_hero_show_footage": {"need": "hero_closed", "sfx": None, "min_s": 2.0, "detail_pull": True},
    "a_hero_show_3d":      {"need": "hero_closed", "sfx": None, "min_s": 2.5, "three": "hero_reveal"},
    "a_detail_light_line": {"need": "hero_closed", "sfx": None, "min_s": 1.5, "three": "light_line"},
    "a_fact_single":       {"need": "any", "sfx": None, "min_s": 1.0},
    "a_type_means_word":   {"need": "any", "sfx": None, "min_s": 1.0},
    "a_context":           {"need": "any", "sfx": None, "min_s": 1.0},
    "a_match_cut_pair":    {"need": "any", "sfx": None, "min_s": 1.0},
}
# луп Apple: резкая остановка (жёсткая склейка, 0.2–0.4 с без SFX, музыка −12 дБ) на кадр, совпадающий с кадром 0
LOOP_ALIASES = {"a_hard_stop_loop": {"hard_stop": True}}
MOTION_STYLES = ("apple", "native")

# звук бита в сценарии → вид SFX в библиотеке (audio/mix.KINDS); None — звук не ставим
SFX = {"magnet_click": "magnet", "click": "click", "magnet": "magnet", "snap": "magnet", "whoosh": "whoosh",
       "swoosh": "whoosh", "rise": "rise", "crinkle": None, "none": None, None: None}

TYPES = ("premium_product", "problem_solution", "gift_behind")
# структуры по типам (обновление 01, раздел 1) — ориентир для планировщика и сценариста
STRUCTURES = {
    "premium_product": ("hero_hook → detail_macro → feature → profile_slim → loop",
                        "3d_reveal → open_inside → close_click → endcard",
                        "question_hook → answer → answer → loop", "light_sweep → feature → loop"),
    "problem_solution": ("problem_hook → reveal_inside → proof → loop", "objection_text → 3 answers → cta",
                         "split_before_after → result_hold", "comment_reply_hook → demo → loop"),
    "gift_behind": ("gift_question → unwrap → reveal → reaction_text",
                    "behind: packing → note → box_closed", "countdown_gift → reveal"),
}
SERIES = ("walletcheck", "packing_order_n")
HASHTAG_POOLS = {
    "premium_product": ("#edc", "#mensaccessories", "#minimalstyle", "#everydaycarry", "#designobjects"),
    "problem_solution": ("#walletcheck", "#lifehack", "#mensstyle", "#pocketessentials"),
    "gift_behind": ("#giftforhim", "#giftideas", "#smallbusiness", "#packingorders"),
}
TYPE_MIN_PER_WEEK = 3                         # каждый тип ≥ 3 из 14 роликов за 7 дней, если выполнимо
LAYOUTS = ("L1", "L2", "L3", "L4", "L5")
TEXT_ANIMS = ("none", "slide_up", "words", "reveal", "type_on")
TRANS3D = (None, "t_spin_match", "t_flip_profile", "t_tumble", "t_spiral", "t_toss", "t_drop_in", "t_open_reveal")   # t_push_through выключен 04.12
AUDIO_MODES = ("music", "sfx_only")          # щелчок магнита — SFX из библиотеки (SFX), живой звук исходника не берём
PACES = {"slow": 96, "medium": 112, "fast": 128}     # темп без музыки, BPM


def unknown(script: dict) -> list[str]:
    """Значения сценария вне допустимых списков (тип, серия, темп, звук) — сценарий не монтируется."""
    vp = script.get("visual_pack") or {}
    audio = script.get("audio") or {}
    mode = audio.get("mode") or vp.get("audio_mode") or "music"
    out = []
    if script.get("type") and script["type"] not in TYPES:
        out.append(f"тип {script['type']} не из списка {TYPES}")
    if script.get("series") and script["series"] not in SERIES:
        out.append(f"серия {script['series']} не из списка {SERIES}")
    if (vp.get("pace") or vp.get("pacing") or "medium") not in PACES:
        out.append(f"темп {vp.get('pace') or vp.get('pacing')} не из {tuple(PACES)}")
    if mode not in AUDIO_MODES:
        out.append(f"звук {mode} не из {AUDIO_MODES}")
    if set(audio) - {"mode", "music_mood", "sfx"}:
        out.append("лишние поля звука: " + ", ".join(sorted(set(audio) - {"mode", "music_mood", "sfx"})))
    return out


def reading_s(text: str) -> float:
    """Время чтения (раздел 4.4): 0.3 с + 0.25 с на слово, минимум 1.0 с."""
    words = len([w for w in text.replace("/", " ").split() if w.strip()])
    return max(1.0, 0.3 + 0.25 * words)


def words_per_screen(text: str) -> int:
    """Слов на одном экране; « / » — перенос строки внутри экрана."""
    return len([w for w in text.replace(" / ", " ").split() if w])


# обновление 01 §2: читаемость вместо «≤ 6 слов» — не больше 2 строк на экран при размере раскладки
# (размеры и ширина как в remotion ScriptText/MotionText; « / » — перенос строки; L5 «субтитры» — по 1–3 слова в такт)
REAL = {"L1": 0.95}     # буквы в кадре уже, чем у этого файла: браузер берёт крупный оптический размер (замер 24.12, 108 надписей: 0.90–0.94)
_LAYOUT_FONT = {"L1": (92, 840, -0.03), "L3": (70, 840, -0.015), "L4": (76, 772, -0.02), "L2": (190, 960, -0.04)}
_FONT_CACHE: dict = {}


@functools.lru_cache(maxsize=16384)                      # одни и те же слова меряют десятки тысяч раз на подбор
def _text_w(s: str, px: int, track: float) -> float:
    try:
        from PIL import ImageFont
        from pathlib import Path
        f = _FONT_CACHE.get(px)
        if f is None:
            path = Path(__file__).resolve().parent.parent / "remotion/public/fonts/TikTokSans-600-normal.ttf"
            f = _FONT_CACHE[px] = ImageFont.truetype(str(path), px)
        return f.getlength(s) + track * px * len(s)
    except Exception:                                    # noqa: BLE001 — без шрифта: средняя ширина знака 0.52 em
        return len(s) * px * (0.52 + track)


def fit_layout(texts: list[str], want: str = "L1", one_font: bool = False) -> str:
    """Раскладка, в которой все надписи — не больше 2 строк. one_font — Блок 2 включён: в ролике всё равно L1
    (planner/block2.type_system). 22.12: сценарий агентов выбыл целиком — «A condom case that stays flat» это 3
    строки в L2, а в L1 — две."""
    if one_font:
        return "L1"
    for lay in (want, "L1", "L3"):
        if all(screen_lines(t or "", "L1" if (i == 0 and lay == "L5") else lay) <= 2 for i, t in enumerate(texts)):
            return lay
    return want


def screen_lines(text: str, layout: str = "L1", size: int | None = None) -> int:
    """Сколько строк займёт надпись (жадный перенос по словам). size — размер, если он не обычный (planner/rows)."""
    if layout == "L5":
        return 1
    px, width, track = _LAYOUT_FONT.get(layout, _LAYOUT_FONT["L1"])
    px = size or px
    if layout == "L2" and len(text) > 9:
        px = 140
    n = 0
    for part in text.split(" / "):
        cur = ""
        n += 1
        for w in part.split():
            cand = f"{cur} {w}".strip()
            if cur and REAL.get(layout, 1.0) * _text_w(cand, px, track) > width:
                n += 1
                cur = w
            else:
                cur = cand
    return n


def screen_rows(text: str, layout: str = "L1", size: int | None = None) -> list[list[tuple[str, float, float]]]:
    """Строки надписи, как их ставит браузер (MotionText, textWrap: balance): строк столько же, сколько у
    screen_lines, но самая широкая — как можно короче. → строки из слов (слово, x от левого края надписи, ширина), px."""
    from itertools import combinations
    px, _, track = _LAYOUT_FONT.get(layout, _LAYOUT_FONT["L1"])
    px = size or px
    gap, out = 0.22 * px, []                              # отступ между словами — как marginRight в MotionText
    for part in text.split(" / "):
        ws = [(w, REAL.get(layout, 1.0) * _text_w(w, px, track)) for w in part.split()]
        if not ws:
            continue
        n = min(screen_lines(part, layout, size), len(ws))
        cuts = min(combinations(range(1, len(ws)), n - 1), key=lambda c: max(
            sum(w for _, w in ws[a:b]) + gap * (b - a - 1) for a, b in zip((0, *c), (*c, len(ws)))))
        for a, b in zip((0, *cuts), (*cuts, len(ws))):
            x, row = 0.0, []
            for w, wd in ws[a:b]:
                row.append((w, round(x, 1), round(wd, 1)))
                x += wd + gap
            out.append(row)
    return out
