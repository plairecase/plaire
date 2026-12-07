"""Закреплённый формат ежедневных роликов (владелец 04.12: «студийные видео с 3D-переходами очень хорошие —
закрепи такой формат»; образцы — Done/2026-12-04/4, 8, 11, 12).

Каждый день — два сценария (коньяк и чёрный), один и тот же каркас:
  1–4   хук в студии, чехол закрыт (в хуке — слово «condoms»: продукт понятен сразу)
        → 3D-переход на склейке: один из пяти (поворот, ребро, кувырок, спираль, подброс — worlds.DAILY3D)
  5–8   факт в студии, чехол закрыт (3D садится на него)
  9–14  открытый чехол — «Holds 2» (что внутри); у чёрного 9–12 (его открытый дубль короткий)
  15–16 резкая остановка → луп на кадр 0; у чёрного 13–16
Цвету через день достаётся другой переход; хуки, факты и подписи идут по кругу по дате — без случайного выбора,
два ролика дня отличаются раскладкой анимации текста, темпом, обложкой (covers/, рецепт) и переходом (≥ 3 поля визуального пакета).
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
    {"layout": "L1", "text_anim": "reveal", "pace": "slow"},
    {"layout": "L1", "text_anim": "words", "pace": "medium"},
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
          "Which colour would you carry? 👇", "Be honest: where are yours right now? 👇", "Team black or team cognac? 👇",
          "Would you gift one? 👇", "Rate the design from 1 to 10 👇", "Tag someone who needs one 👇",
          "First thing you noticed? 👇", "Jeans pocket or jacket pocket? 👇", "Which detail sold it? 👇"]
# 06.12: «исправь все ошибки» — подписи повторялись (≥ 0.8 с последними 10 роликами): вместо 3 шаблонов —
# сочетания разных частей; только факты бренда (eco-leather, holds 2, ultra-slim, hidden magnetic closure, mini wallet)
TT_BODY = ["{colour_l} eco-leather condom case, holds 2, hidden magnetic closure",
           "a slim condom case in {colour_l} eco-leather that holds 2",
           "a {colour_l} condom case that looks like a mini wallet",
           "ultra-slim {colour_l} condom case, closes with a hidden magnet",
           "two condoms, one ultra-slim condom case in {colour_l}",
           "this condom case looks like a mini wallet and holds 2",
           "{colour_l} eco-leather condom case with room for 2",
           "a hidden magnet keeps this {colour_l} condom case shut"]
TT_TAGS = ["#condomcase #plaire #edc #everydaycarry", "#condomcase #plaire #mensstyle #minimalstyle",
           "#condomcase #plaire #minimalstyle #designobjects", "#condomcase #plaire #pocketessentials #edc"]
IG_BODY = ["{colour} eco-leather condom case — ultra-slim, holds 2, hidden magnetic closure.",
           "A condom case that looks like a mini wallet. Holds 2.",
           "{colour} eco-leather condom case with a hidden magnetic closure and room for two.",
           "An ultra-slim condom case in {colour} eco-leather. Holds 2.",
           "This condom case looks like a mini wallet and closes with a hidden magnet. {colour}.",
           "Holds 2. An ultra-slim {colour} eco-leather condom case with a hidden magnet."]
IG_TAIL = ["Free EU shipping · 14-day returns\nLink in bio — plaire.eu",
           "Ships free across the EU, 14 days to return.\nplaire.eu — link in bio",
           "Link in bio: plaire.eu\nFree shipping in the EU · returns within 14 days",
           "Shop at plaire.eu (link in bio).\n14-day returns, free EU shipping"]
IG_TAGS = ["#condomcase #everydaycarry #mensaccessories", "#condomcase #mensaccessories #minimalstyle",
           "#condomcase #designobjects #edc", "#condomcase #pocketessentials #minimalstyle"]


# Обложки v3 (docs/covers-v3.md §6): текст пишет сценарий, рендер его не придумывает. «*слово*» — акцент,
# « / » — перенос. Фразы — прежние утверждённые строки обложек и факты сайта; критик (covers.build.pick_text)
# берёт первый вариант, которого нет в последних 30 обложках.
COVER_TEXTS = ["Not in your / *wallet* anymore.", "Finally, a / *proper* case.", "Wallets *crush*. / This doesn't.",
               "Keep them / *flat*.", "A *home* for / your condoms.", "*Discreet* / by design.",
               "Carry two, / *quietly*.", "The *slim* / condom case.", "Eco-leather, / *ultra-slim*.",
               "Looks like / a *wallet*.", "No more *crushed* / wrappers.", "Your *wallet* / deserves better.",
               "Ready when / it *matters*.", "Everyday carry, / *upgraded*.", "Small case. / Big *relief*.",
               "*Prepared*, / not obvious.", "Soft / *eco-leather*.", "A *grown-up* / condom case.",
               "Pocket-ready / *protection*.", "Two condoms. / One *case*.", "Forget / the *tin*.",
               "*Holds 2*.", "*Ultra-slim*.", "*Discreet*.", "*Eco-leather*."]
COVER_FACTS = ["Eco-leather · Holds 2 · Ultra-slim", "Holds 2 · Hidden magnetic closure",
               "Ultra-slim · Eco-leather", "Looks like a mini wallet · Holds 2",
               "Hidden magnetic closure · Ultra-slim · Holds 2", "Eco-leather · Looks like a mini wallet"]


def cover_block(colour: str, seed: int) -> dict:
    """Блок `cover` сценария: текст, надстрочник, факт (только с сайта) и запасные тексты для критика."""
    name = COLOURS.get(colour, COLOURS["cognac"])[0]
    k = (seed * 5) % len(COVER_TEXTS)
    opts = COVER_TEXTS[k:] + COVER_TEXTS[:k]
    return {"cover_text": opts[0], "cover_options": opts[1:], "cover_eyebrow": f"Condom case · {name}",
            "cover_fact": COVER_FACTS[seed % len(COVER_FACTS)]}


def caption_options(fmt: dict, seed: int) -> dict:
    """Варианты каждой подписи по отдельности (по кругу от seed, без случайности): монтажёр для каждого поля
    берёт первый, что не повторяет ролики дня и последние 10 (qc/captions, похожесть < 0.8)."""
    import itertools
    lead_tt = ["{hook_l}", "{fact_l}", "{payoff_l}"]
    lead_ig = ["{hook}", "{fact}", "{payoff}"]
    tt = [f"{l} {{emoji}} {b}\n{t}" for b, l, t in itertools.product(TT_BODY, lead_tt, TT_TAGS)]
    ig = [f"{l} {b}\n{tl}\n{t}" for b, tl, l, t in itertools.product(IG_BODY, IG_TAIL, lead_ig, IG_TAGS)]
    rot = lambda xs, k: xs[k % len(xs):] + xs[:k % len(xs)]                      # noqa: E731
    uniq = lambda xs: list(dict.fromkeys(xs))                                     # noqa: E731
    return {"tiktok": uniq(x.format(**fmt) for x in rot(tt, seed * 7)),
            "instagram": uniq(x.format(**fmt) for x in rot(ig, seed * 11)),
            "pinned_comment": rot(PINNED, seed * 5)}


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
            "max_s": 9.0,                     # 16 долей ≤ 9 с (трек ≥ 107 BPM); медленнее — другой трек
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
            "facts_used": ["Eco-leather", "Holds 2", "Ultra-slim", "Hidden magnetic closure"],
            "captions": {"structure": "one_liner", "tiktok": TT[k].format(**fmt), "instagram": IG[k].format(**fmt),
                         "pinned_comment": PINNED[(n + i) % len(PINNED)]},
            "captions_options": caption_options(fmt, 2 * n + i),
            "cover": cover_block(colour, 2 * n + i),
        })
    return out
