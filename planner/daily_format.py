"""Закреплённый формат ежедневных роликов (владелец 04.12: «студийные видео с 3D-переходами очень хорошие —
закрепи такой формат»; образцы — Done/2026-12-04/4, 8, 11, 12).

Каждый день — два сценария (коньяк и чёрный), один и тот же каркас:
  1–4   хук в студии, чехол закрыт (в хуке — слово «condoms»: продукт понятен сразу)
        → 3D-переход на склейке: один из пяти (поворот, ребро, кувырок, спираль, подброс — worlds.DAILY3D)
  5–8   факт в студии, чехол закрыт (3D садится на него)
  9–14  открытый чехол — «Holds 2» (что внутри); у чёрного 9–12 (его открытый дубль короткий)
  15–16 резкая остановка → луп на кадр 0; у чёрного 13–16
Цвету через день достаётся другой переход; хуки, факты и подписи идут по кругу по дате — без случайного выбора,
два ролика дня отличаются раскладкой анимации текста, темпом, обложкой и переходом (≥ 3 поля визуального пакета).
Только факты из brand.json; ничего не выдумываем.
"""
from __future__ import annotations

import datetime as dt

from planner.worlds import DAILY3D

HOOKS = ["Your condoms deserve better.", "Where do you keep your condoms?", "Condoms, carried right.",
         "Your wallet crushes condoms.", "Stop carrying condoms loose.", "A home for your condoms.",
         "Your condoms need a case."]
HOOK_ACCENT = {"Your condoms deserve better.": "better", "Where do you keep your condoms?": "condoms",
               "Condoms, carried right.": "right", "Your wallet crushes condoms.": "crushes",
               "Stop carrying condoms loose.": "loose", "A home for your condoms.": "home",
               "Your condoms need a case.": "case"}
FACTS = ["Looks like a mini wallet.", "Ultra-slim eco-leather.", "{colour} eco-leather.", "Hidden magnetic closure."]
PAYOFFS = ["Holds 2.", "Two condoms. One slim case.", "Holds 2. Hidden magnet."]
COLOURS = {"cognac": ("Cognac Brown", "🤎", "COGNAC BROWN"), "black": ("Midnight Black", "🖤", "MIDNIGHT BLACK")}
PACKS = [  # два разных визуальных пакета дня (отличаются в 4 полях)
    {"layout": "L1", "text_anim": "reveal", "pace": "slow", "cover_template": "statement"},
    {"layout": "L1", "text_anim": "words", "pace": "medium", "cover_template": "loop"},
]
TT = ["{hook_l} {emoji} {colour_l} eco-leather condom case, holds 2, hidden magnetic closure\n#condomcase #plaire #edc #everydaycarry",
      "{fact_l} {emoji} a slim condom case in {colour_l} eco-leather — holds 2\n#condomcase #plaire #mensstyle #minimalstyle",
      "{payoff_l} {emoji} {colour_l} condom case that looks like a mini wallet\n#condomcase #plaire #minimalstyle #designobjects"]
IG = ["{hook} {colour} eco-leather condom case — ultra-slim, holds 2, hidden magnetic closure.\n"
      "Free EU shipping · 14-day returns\nLink in bio — plaire.eu\n#condomcase #everydaycarry #mensaccessories",
      "{fact} A condom case that looks like a mini wallet. Holds 2.\n"
      "Free EU shipping · 14-day returns\nLink in bio — plaire.eu\n#condomcase #mensaccessories #minimalstyle",
      "{payoff} {colour} eco-leather condom case, hidden magnetic closure.\n"
      "Free EU shipping · 14-day returns\nLink in bio — plaire.eu\n#condomcase #designobjects #edc"]
PINNED = ["Black or cognac for you? 👇", "Where do yours live right now? 👇", "Wallet, pocket or bag? 👇",
          "Which colour would you carry? 👇"]


def _low(s: str) -> str:
    return s[:1].lower() + s[1:].rstrip(".")


def scripts_for(day: dt.date) -> list[dict]:
    """Два сценария дня в закреплённом формате (коньяк, чёрный)."""
    n = day.toordinal()
    out = []
    for i, colour in enumerate(("cognac", "black")):
        name, emoji, eyebrow = COLOURS[colour]
        hook = HOOKS[(2 * n + i) % len(HOOKS)]
        fact = FACTS[(n + 2 * i) % len(FACTS)].format(colour=name)
        payoff = PAYOFFS[(n + i) % len(PAYOFFS)]
        if "magnet" in fact.lower() and "magnet" in payoff.lower():
            payoff = "Holds 2."                                  # один факт — один раз
        # открытый чёрный чехол в студии — один короткий дубль (≈ 2.8 с): на медленном треке 6 долей не влезали
        # (06.12 чёрный не собрался ни на одном треке) — у чёрного открытый план 4 доли, луп 4 доли (16 долей)
        short = colour == "black"
        if short and len(payoff.split()) > 4:
            payoff = "Holds 2."
        # пять 3D-переходов по кругу: у двух роликов дня разные, назавтра — следующие (владелец 06.12)
        trans = DAILY3D[(2 * n + i) % len(DAILY3D)]
        pack = PACKS[(n + i) % 2]
        k = (n + i) % len(TT)
        fmt = dict(hook=hook, hook_l=_low(hook), fact=fact, fact_l=_low(fact), payoff=payoff, payoff_l=_low(payoff),
                   colour=name, colour_l=name.lower(), emoji=emoji)
        out.append({
            "id": f"{day.isoformat()}_studio3d_{colour}", "type": "premium_product", "purpose": "organic",
            "series": None, "brief_id": "daily_studio3d", "world": "studio_paper", "color": colour,
            "structure": "a_introducing_open → a_fact_single → open_inside → a_hard_stop_loop",
            "angle": "Закреплённый формат: студия, 3D-переход между двумя закрытыми планами, открытый чехол.",
            "hook": {"text": [hook], "mechanic": "question" if hook.endswith("?") else "bold_claim"},
            "beats": [
                {"n": 1, "beats": [1, 4], "role": "a_introducing_open", "shot_need": {"need": "hero_closed"},
                 "on_screen": hook, "layout": pack["layout"]},
                {"n": 2, "beats": [5, 8], "role": "a_fact_single", "shot_need": {"need": "hero_closed"},
                 "on_screen": fact},
                {"n": 3, "beats": [9, 12] if short else [9, 14], "role": "open_inside",
                 "shot_need": {"need": "open_inside"}, "on_screen": payoff},
                {"n": 4, "beats": [13, 16] if short else [15, 16], "role": "a_hard_stop_loop", "match_to": 1}],
            "audio": {"mode": "music"},
            # склейка-наезд: радиальный смаз или смаз с поворотом — у двух роликов дня разные (06.12)
            "visual_pack": {**pack, "transition_3d": trans, "audio_mode": "music", "motion_style": "apple",
                            "cut_style": ("zoom_blur", "zoom_spin")[(n + i) % 2]},
            "cover": {"template": pack["cover_template"], "headline": hook, "accent": HOOK_ACCENT.get(hook, ""),
                      "eyebrow": f"CONDOM CASE · {eyebrow}", "frame_from_beat": 1},
            "facts_used": ["Eco-leather", "Holds 2", "Ultra-slim", "Hidden magnetic closure"],
            "captions": {"structure": "one_liner", "tiktok": TT[k].format(**fmt), "instagram": IG[k].format(**fmt),
                         "pinned_comment": PINNED[(n + i) % len(PINNED)]},
        })
    return out
