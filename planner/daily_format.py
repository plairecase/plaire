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
from qc.text_check import short_caption

HOOKS = ["Your condoms deserve better.", "Condoms can look stylish.", "Condoms, carried right.",
         "Your wallet crushes condoms.", "Stop carrying condoms loose.", "A better place for condoms.",
         "Your condoms need a case."]
HOOK_ACCENT = {"Your condoms deserve better.": "better", "Condoms can look stylish.": "stylish",
               "Condoms, carried right.": "right", "Your wallet crushes condoms.": "crushes",
               "Stop carrying condoms loose.": "loose", "A better place for condoms.": "better",
               "Your condoms need a case.": "case"}
# 22.12 «чтобы видео имело смысл»: в ролике одной историей под каждый хук — свой ответ (чехол открыт, внутри два) и своя
# последняя строка на щелчок (planner/story.shape); факты и подписи шаблона остаются для описания. 26.12 — как у
# маркетолога: вещь названа, в конце польза, а не поговорка
STORY_LINES = {"Your condoms deserve better.": ("A condom case.", "Much better."),
               "Condoms can look stylish.": ("In an eco-leather case.", "Soft and slim."),
               "Condoms, carried right.": ("In a condom case.", "And in style."),
               "Your wallet crushes condoms.": ("Get a condom case.", "Wallets are for cash."),
               "Stop carrying condoms loose.": ("Get a condom case.", "Everything in place."),
               "A better place for condoms.": ("The condom case.", "Shuts with a click."),
               "Your condoms need a case.": ("Here it is. Holds two.", "Slim. Magnetic. Ready.")}
FACTS = ["Looks like a mini wallet.", "Ultra-slim eco-leather.", "{colour} eco-leather.", "Hidden magnetic closure."]
PAYOFFS = ["Holds two.", "Two condoms. One slim case.", "Holds two. Hidden magnet."]
COLOURS = {"cognac": ("Cognac Brown", "🤎", "COGNAC BROWN"), "black": ("Midnight Black", "🖤", "MIDNIGHT BLACK")}
PACKS = [  # два разных визуальных пакета дня (отличаются в 4 полях)
    {"layout": "L1", "text_anim": "reveal", "pace": "slow"},
    {"layout": "L1", "text_anim": "words", "pace": "medium"},
]
TT = ["{hook_l} {emoji} {colour_l} eco-leather condom case, holds two. plaire.eu #plaire #condomcase #edc",
      "{fact_l} {emoji} a slim condom case in {colour_l} eco-leather. plaire.eu #plaire #condomcase #mensstyle",
      "{payoff_l} {emoji} {colour_l} condom case, looks like a mini wallet. plaire.eu #plaire #condomcase #giftforhim"]
IG = ["{hook} {colour} eco-leather condom case, holds two. Free EU shipping. plaire.eu #plaire #condomcase #edc",
      "{fact} A condom case that looks like a mini wallet. plaire.eu #plaire #condomcase #mensaccessories",
      "{payoff} {colour} eco-leather condom case. Free EU shipping. plaire.eu #plaire #condomcase #giftforhim"]
PINNED = ["Black or cognac for you? 👇", "Quiet click or loud click? 👇", "Wallet, pocket or bag? 👇",
          "Which colour would you carry? 👇", "Work bag or weekend bag? 👇", "Team black or team cognac? 👇",
          "Would you gift one? 👇", "Rate the design from one to ten 👇", "Tag someone who needs one 👇",
          "First thing you noticed? 👇", "Jeans pocket or jacket pocket? 👇", "Which detail sold it? 👇"]
# 06.12: «исправь все ошибки» — подписи повторялись (≥ 0.8 с последними 10 роликами): вместо 3 шаблонов —
# сочетания разных частей; только факты бренда (eco-leather, holds two, ultra-slim, hidden magnetic closure, mini wallet)
TT_BODY = ["{colour_l} eco-leather condom case, holds two, hidden magnetic closure",
           "a slim condom case in {colour_l} eco-leather that holds two",
           "a {colour_l} condom case that looks like a mini wallet",
           "ultra-slim {colour_l} condom case, closes with a hidden magnet",
           "two condoms, one ultra-slim condom case in {colour_l}",
           "this condom case looks like a mini wallet and holds two",
           "{colour_l} eco-leather condom case with room for two",
           "a hidden magnet keeps this {colour_l} condom case shut"]
# описания всегда короткие (владелец 18.12): одна строка + plaire.eu + ровно 3 хэштега, первый #plaire
TT_TAGS = ["#plaire #condomcase #edc", "#plaire #condomcase #mensstyle",
           "#plaire #condomcase #minimalstyle", "#plaire #condomcase #pocketessentials"]
IG_BODY = ["{colour} eco-leather condom case — ultra-slim, holds two, hidden magnetic closure.",
           "A condom case that looks like a mini wallet. Holds two.",
           "{colour} eco-leather condom case with a hidden magnetic closure and room for two.",
           "An ultra-slim condom case in {colour} eco-leather. Holds two.",
           "This condom case looks like a mini wallet and closes with a hidden magnet. {colour}.",
           "Holds two. An ultra-slim {colour} eco-leather condom case with a hidden magnet."]
IG_TAIL = ["Free EU shipping. plaire.eu", "Ships free across the EU. plaire.eu",
           "14-day returns. plaire.eu", "plaire.eu"]
IG_TAGS = ["#plaire #condomcase #everydaycarry", "#plaire #condomcase #mensaccessories",
           "#plaire #condomcase #designobjects", "#plaire #condomcase #minimalstyle"]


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
               "*Holds two*.", "*Ultra-slim*.", "*Discreet*.", "*Eco-leather*."]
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
    tt = [f"{l} {{emoji}} {b}. plaire.eu {t}" for b, l, t in itertools.product(TT_BODY, lead_tt, TT_TAGS)]
    ig = [f"{l} {b} {tl} {t}" for b, tl, l, t in itertools.product(IG_BODY, IG_TAIL, lead_ig, IG_TAGS)]
    rot = lambda xs, k: xs[k % len(xs):] + xs[:k % len(xs)]                      # noqa: E731
    # короткая форма (владелец 21.12: хук + plaire.eu + 3 тега; «condom case» несёт #condomcase)
    uniq = lambda xs: [x for x in dict.fromkeys(xs) if "condom case" in x.lower() or "#condomcase" in x.lower()]  # noqa: E731
    return {"tiktok": uniq(short_caption(x.format(**fmt)) for x in rot(tt, seed * 7)),
            "instagram": uniq(short_caption(x.format(**fmt)) for x in rot(ig, seed * 11)),
            "pinned_comment": rot(PINNED, seed * 5)}


def _low(s: str) -> str:
    return s[:1].lower() + s[1:].rstrip(".")


# 09.12, владелец: «ролики повторяются уже 5 дней, один к одному» — в студии на цвет всего 2–3 дубля, и формат
# брал только их. Теперь мир чередуется: у каждого цвета — студия и второй мир (коньяк — улица с руками, чёрный —
# перчатки); в один день один ролик в студии, другой — во втором мире, назавтра наоборот. Каркас тот же.
# Во втором мире третий бит — то, что там есть: открытый чехол изнутри или открытие рукой (магнит).
# «story» (09.12): где нет двух закрытых планов (чёрный в перчатках) — без 3D: открывают → внутри → закрывают.
WORLDS = {"cognac": [("studio_paper", "open_inside"), ("gloves", "open_inside"), ("street_hands", "open_action"),
                     ("street_hands", "open_inside")],
          "black": [("studio_paper", "open_inside"), ("gloves", "open_inside"), ("gloves", "story"),
                    ("gloves", "open_action")]}
STORY = ("open_action", "open_inside", "close_click")
WORLD_NAMES = {"studio_paper": "студия", "street_hands": "улица, руки", "gloves": "перчатки"}


def _usable(shots, colour: str, world: str, need: str, min_dur: float = 1.3) -> int:
    from agents.beats import NEEDS
    from agents.caster import case_big
    test = NEEDS[need]
    files = {s["file"]["id"] for s in shots
             if s["shot"]["vision"].get("color") == colour and s["shot"]["vision"].get("world") == world
             and s["shot"]["vision"].get("focus_ok") is not False and s["shot"]["dur"] >= min_dur and test(s)
             and case_big(s)}
    return len(files)


def worlds_for(colour: str, shots) -> list[tuple[str, str]]:
    """Миры цвета, где есть и закрытый план, и третий бит (по индексу клипов); студия — всегда (запасной)."""
    out = []
    for w, need in WORLDS[colour]:
        if any(x[0] == w for x in out):
            continue
        needs = STORY if need == "story" else ("hero_closed", need)
        if shots is None or w == "studio_paper" or all(_usable(shots, colour, w, x) for x in needs):
            out.append((w, need))
    return out


def last_world_use(shots, history) -> dict:
    """(цвет, мир) → номер последнего запуска в used.json, где были кадры этого мира (по id файлов в "shots")."""
    fw = {}
    for s in shots or []:
        v = s["shot"]["vision"]
        fw.setdefault(s["file"]["id"], (v.get("color"), v.get("world")))
    out = {}
    for di, d in enumerate(history or []):
        for sh in d.get("shots", []):
            key = fw.get(str(sh).split("#")[0])
            if key:
                out[key] = di
    return out


def pick_world(colour: str, opts: list, rot: int, last: dict):
    """Мир, который дольше всех не показывали (09.12 «4 видео уже 5 раз»); при равенстве — по очереди дня."""
    order = opts[rot % len(opts):] + opts[:rot % len(opts)]
    return min(order, key=lambda o: last.get((colour, o[0]), -1))


def scripts_for(day: dt.date, shots=None, history=None, world_of: dict | None = None) -> list[dict]:
    """Два сценария дня в закреплённом формате (коньяк, чёрный). shots — годные планы индекса: по ним
    выбирается мир (студия / второй мир цвета); history — дни used.json: мир, который давно не показывали,
    идёт первым (чтобы ручной запуск и ежедневный не повторяли друг друга); без shots — студия.
    world_of — цвет → (мир, третий бит): мир задан (запасной вариант того же цвета), без своих запасных."""
    # второй запуск за день (ручной) — другие хук, факт и 3D-переход, чем у утреннего
    n = day.toordinal() + sum(1 for d in history or [] if d.get("date") == day.isoformat())
    last = last_world_use(shots, history) if shots is not None else {}
    out = []
    for i, colour in enumerate(("cognac", "black")):
        name, emoji, eyebrow = COLOURS[colour]
        opts = worlds_for(colour, shots) if shots is not None else [("studio_paper", "open_inside")]
        world, need3 = (world_of or {}).get(colour) or pick_world(colour, opts, n + i, last)
        hook = HOOKS[(2 * n + i) % len(HOOKS)]
        fact = FACTS[(n + 2 * i) % len(FACTS)].format(colour=name)
        payoff = PAYOFFS[(n + i) % len(PAYOFFS)]
        if need3 == "open_action":                               # открытие рукой — факт про магнит
            payoff = "Hidden magnetic closure."
            if "magnet" in fact.lower():
                fact = "Ultra-slim eco-leather."
        if "magnet" in fact.lower() and "magnet" in payoff.lower():
            payoff = "Holds two."                                # один факт — один раз
        # открытый чёрный чехол в студии — один короткий дубль (≈ 2.8 с): на медленном треке 6 долей не влезали
        # (06.12 чёрный не собрался ни на одном треке) — у чёрного открытый план 4 доли, луп 4 доли (16 долей)
        short = colour == "black"
        if short and len(payoff.split()) > 4:
            payoff = "Holds two."
        # пять 3D-переходов по кругу: у двух роликов дня разные, назавтра — следующие (владелец 06.12)
        trans = DAILY3D[(2 * n + i) % len(DAILY3D)]
        pack = PACKS[(n + i) % 2]
        k = (n + i) % len(TT)
        fmt = dict(hook=hook, hook_l=_low(hook), fact=fact, fact_l=_low(fact), payoff=payoff, payoff_l=_low(payoff),
                   colour=name, colour_l=name.lower(), emoji=emoji)
        story = need3 == "story"
        if story:                                                # внутри — «Holds two», закрывают — магнит
            fact, payoff = "Holds two.", "Hidden magnetic closure."
            fmt.update(fact=fact, fact_l=_low(fact), payoff=payoff, payoff_l=_low(payoff))
            trans = None
        tag = {"studio_paper": "studio3d", "street_hands": "street3d", "gloves": "gloves3d"}[world]
        tag = "gloves_story" if story else tag
        sc = {
            "id": f"{day.isoformat()}_{tag}_{colour}", "type": "premium_product", "purpose": "organic",
            "series": None, "brief_id": "daily_studio3d", "world": world, "color": colour,
            "max_s": 9.0,                     # 16 долей ≤ 9 с (трек ≥ 107 BPM); медленнее — другой трек
            "structure": ("a_introducing_open(open) → a_fact_single(inside) → close_click → a_hard_stop_loop" if story
                          else f"a_introducing_open → a_fact_single → {'open_inside' if need3 == 'open_inside' else 'slow_open'} → a_hard_stop_loop"),
            "angle": (f"История ({WORLD_NAMES[world]}): открывают, внутри, закрывают на магнит." if story else
                      f"Закреплённый формат ({WORLD_NAMES[world]}): 3D-переход между двумя закрытыми планами, "
                      "открытый чехол."),
            "hook": {"text": [hook], "mechanic": "question" if hook.endswith("?") else "bold_claim"},
            "story_lines": list(STORY_LINES[hook]),
            "beats": [
                {"n": 1, "beats": [1, 4], "role": "a_introducing_open",
                 "shot_need": {"need": STORY[0] if story else "hero_closed"}, "on_screen": hook, "layout": pack["layout"]},
                {"n": 2, "beats": [5, 8], "role": "a_fact_single",
                 "shot_need": {"need": STORY[1] if story else "hero_closed"}, "on_screen": fact},
                {"n": 3, "beats": [9, 12] if short else [9, 14],
                 "role": "close_click" if story else ("open_inside" if need3 == "open_inside" else "slow_open"),
                 "shot_need": {"need": STORY[2] if story else need3}, "on_screen": payoff},
                {"n": 4, "beats": [13, 16] if short else [15, 16], "role": "a_hard_stop_loop", "match_to": 1}],
            "audio": {"mode": "music"},
            # склейка-наезд: радиальный смаз или смаз с поворотом — у двух роликов дня разные (06.12)
            "visual_pack": {**pack, "transition_3d": trans, "audio_mode": "music", "motion_style": "apple",
                            "cut_style": ("zoom_blur", "zoom_spin")[(n + i) % 2]},
            "facts_used": ["Eco-leather", "Holds 2", "Ultra-slim", "Hidden magnetic closure"],
            "captions": {"structure": "one_liner", "tiktok": short_caption(TT[k].format(**fmt)), "instagram": short_caption(IG[k].format(**fmt)),
                         "pinned_comment": PINNED[(n + i) % len(PINNED)]},
            "captions_options": caption_options(fmt, 2 * n + i),
            "cover": cover_block(colour, 2 * n + i),
        }
        if world_of:
            pass                                         # запасной сам: дальше — цепочка того, кто его позвал
        elif world != "studio_paper":                    # кадров во втором мире не хватило — тот же день в студии
            sc["fallback"] = next(x for x in scripts_for(day, None) if x["color"] == colour)
        else:
            # студия не встала (коньяк 30.12, предпросмотр: «один и тот же план нужен двум битам») — тот же цвет
            # в другом мире раньше ролика другого цвета: иначе после праздников каждый день выходил бы чёрный
            alt = [o for o in opts if o[0] != "studio_paper"]
            if alt:
                sc["fallback"] = next(x for x in scripts_for(day, shots, history, world_of={colour: alt[0]})
                                      if x["color"] == colour)
        out.append(sc)
    return out
