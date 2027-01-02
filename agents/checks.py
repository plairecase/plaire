"""Проверки кандидатов сценариста кодом, до критика (задание 17.12 §2.1, «не вызывать модель там, где хватает кода»).

Кандидат выбывает, если:
- (формат, цвет, мир) не из разрешённых на завтра (ротация, кадры) или каркас битов не как у формата;
- в тексте на экране или в подписях есть то, чего нет в brand.json (qc/text_check: цена, числа, скидки, отзывы,
  «leather» без «eco-», запрещённые фразы и хэштеги) или смысл, который владелец убрал (brand.json: banned_meanings);
- не читается: время чтения, ≤ 2 строки, длина роликa, «condom» в первых двух надписях (planner/script_video.validate);
- три строки — не одна история: под строкой не тот кадр, развязка пустая или уже была (story_errors);
- хук или первая строка подписи похожи на ролики из архива (agents/similarity, пороги config.agents.similarity);
  тогда сначала пробуем запасной хук;
- под какой-то бит нет плана: сцена не собирается с этими строками (agents/scenes, подбор planner/story — как утром).
Причина каждого выбывания — в отчёт.
"""
from __future__ import annotations

import contextlib
import io
import random
import re

from agents import formats as fm
from agents import similarity as sim
from qc import numbers

UNIT = 0.5          # оценка доли сетки (трек ≈ 120 BPM); монтажёр потом подбирает трек, на котором всё встаёт


def _recent(archive: list[dict], last: int) -> list[dict]:
    return [r for r in archive if r.get("hook") or r.get("caption_tt")][-last:]


def similar(text: str, others: list[tuple[str, str]], th_tfidf: float, th_emb: float | None,
            corpus: list[str]) -> str | None:
    """Похож ли текст на один из прошлых (дата, текст). → причина или None. У коротких строк много общих буквосочетаний
    («What's your sign?» и «What's in my bag?» — TF-IDF 0.3), поэтому нужно и общее слово по смыслу (sim.shared)."""
    if not text.strip():
        return None
    tf = sim.Tfidf(corpus + [text])
    for day, o in others:
        if not o.strip():
            continue
        t = tf.sim(text, o)
        e = sim.emb_sim(text, o) if th_emb is not None else None
        if (t >= th_tfidf and sim.shared(text, o)) or (e is not None and e >= th_emb):
            return f"«{text}» похож на ролик {day} «{o}» (TF-IDF {t:.2f}" + (f", эмб {e:.2f}" if e is not None else "") + ")"
    return None


def texts_errors(script: dict) -> list[str]:
    from qc import text_check
    errs = []
    screens = [b.get("on_screen") or "" for b in script["beats"] if b.get("on_screen")]
    for i, s in enumerate(screens, 1):
        errs += [f"экран {i} «{s}»: {e}" for e in text_check.check_screen(s.replace(" / ", " "))]
        if numbers.digits(numbers.spell(s)):              # владелец 22.12: «Не надо цифры!»
            errs.append(f"экран {i} «{s}»: цифры на экране — только словами")
    if not any("владелец убрал" in e for e in errs):      # вопрос в первой строке, ответ во второй — смысл один на троих
        errs += [f"экраны вместе: {e}" for e in text_check.meaning(" | ".join(screens))]
    errs += message_errors(script)
    cap = script.get("captions") or {}
    errs += [f"TikTok: {e}" for e in text_check.check_caption(cap.get("tiktok", ""), "tiktok", screens)]
    errs += [f"Instagram: {e}" for e in text_check.check_caption(cap.get("instagram", ""), "instagram", screens)]
    errs += [f"закреплённый комментарий: {e}" for e in text_check._common_errors(cap.get("pinned_comment", ""))
             if not e.startswith("эмодзи")]
    for c_ in ("tiktok", "instagram"):
        first = (cap.get(c_) or "").strip().split("\n")[0].lower()
        if first.startswith("plaire") or "the slim condom case by plaire" in (cap.get(c_) or "").lower():
            errs.append(f"{c_}: подпись начинается с бренда / запрещённая строка")
    return errs


def odd(text: str) -> str:
    """Почему строка странная: сленг, мем, игра слов, пустой приказ зрителю, чехол-человек (brand.json: odd_phrases). "" — обычная."""
    from qc.text_check import brand
    t = re.sub(r"\s+", " ", str(text or "").replace("’", "'").replace("/", " ")).lower()
    return next((p["why"] for p in (brand().get("odd_phrases") or {}).get("patterns") or [] if re.search(p["re"], t)), "")


def message_errors(script: dict) -> list[str]:
    """Владелец 26.12: «убери фразы по типу "baby steps", сделай что-то более адекватное и в тему; используй иногда больше condom
    case, чтобы человек понял, что это кейс для презервативов». Вещь названа на экране словами, а последняя строка —
    сообщение, а не поговорка, которая подошла бы к чему угодно (brand.json: empty_closers)."""
    from planner import story
    from qc.text_check import brand
    if not story.units_ok(script):
        return []
    lines = [_bare(b.get("on_screen") or "") for b in script["beats"][:3]]
    errs = []
    if "condom" in " ".join(lines) and not re.search(r"\bcases?\b|\becoleather\b", " ".join(lines)):
        errs.append("на экране есть «condom», но не сказано, что это чехол: нужно «condom case» (или «case», «eco-leather»)")
    said = [b.get("on_screen") or "" for b in script["beats"][:3]]
    for t in said + [" ".join(said)]:                       # 31.12 «judge me точно странный… делай нормальный текст уже»
        why = odd(t)
        if why:
            errs.append(f"«{t}»: {why} — нужны простые слова, понятные с первого чтения")
            break
    if lines[-1] in brand()["empty_closers"]["lines"]:
        errs.append(f"экран 3 «{script['beats'][2]['on_screen']}»: поговорка, а не сообщение — нужна польза, факт о чехле или выбор")
    return errs


def story_errors(script: dict, archive: list[dict]) -> list[str]:
    """Три строки — одна история (владелец 22.12): каждая — про то, что в кадре в эту секунду, развязка — не вчерашняя."""
    from planner import problem, story
    from qc import claims, seen
    if not story.units_ok(script):
        return []
    errs, (one, two, three) = [], [b.get("on_screen") or "" for b in script["beats"][:3]]
    for name, t in (("вторая", two), ("третья", three)):
        if not t.strip():
            errs.append(f"{name} строка пустая — мысль не закончена")
    if set(claims.claims(two)) & {"shut", "click"}:
        errs.append(f"экран 2 «{two}»: чехол ещё открыт, а строка про закрытие")
    if "inside" in claims.claims(three):
        errs.append(f"экран 3 «{three}»: чехол уже закрыт, а строка про то, что внутри")
    where = " ".join(filter(None, (*map(str, (script.get("place"), *(script.get("see") or ()))), *map(seen.about, script.get("take") or ()), problem.where(script))))
    if script.get("scene"):                                  # сцена выбрана: вещь, которую называет строка, в ней есть
        errs += [f"экран {n} «{t}»: строка называет {x}, а в сцене {script['scene']} этого не видно"
                 for n, t in enumerate((one, two, three), 1) for x in claims.absent(t, where)]
    real = [r for r in archive if r.get("origin") != "test"]                             # пробы зритель не видел
    same = [r.get("date", "?") for r in real[-CLOSERS:] if three.strip() and _bare(three) == _bare((r.get("on_screen") or [""])[-1])]
    if same:
        errs.append(f"экран 3 «{three}»: такая развязка уже была {same[-1]}")
    same = [r.get("date", "?") for r in real[-MIDDLES:] if two.strip() and len(r.get("on_screen") or []) >= 3 and _bare(two) == _bare(r["on_screen"][1])]
    if same:
        errs.append(f"экран 2 «{two}»: такая строка уже была {same[-1]}")
    return errs


CLOSERS = 14        # столько прошлых роликов развязка не повторяется
MIDDLES = 3         # и столько — вторая строка: «Two condoms.» три дня подряд — на вид один ролик


def _bare(t: str) -> str:
    return "".join(ch for ch in str(t or "").replace("/", " ").lower() if ch.isalnum() or ch == " ").strip()


def structure_errors(c: dict, cfg: dict, allowed: list) -> list[str]:
    from agents.writer import UNITS_TOTAL
    cat = fm.catalogue(cfg)
    f = cat.get(c.get("format"))
    if not f:
        return [f"неизвестный формат {c.get('format')}"]
    errs = []
    if c.get("as_written") and not c.get("scene"):
        return [f"сцены «{c['as_written'].get('scene')}» завтра нет"]
    if allowed is not None and (c["format"], c["color"], c["world"]) not in {tuple(a) for a in allowed}:
        errs.append(f"{c['format']} / {c['color']} / {c['world']} не из разрешённых на завтра (ротация или кадры)")
    roles = [b["role"] for b in c.get("beats") or []]
    want = [r for r, _ in f["skeleton"]]
    if roles != want:
        errs.append(f"биты {' → '.join(roles)} не как у формата {c['format']}: {' → '.join(want)}")
    else:
        for b, (r, nds) in zip(c["beats"], f["skeleton"]):
            if nds and b.get("need") not in nds and b.get("need") != "none":
                errs.append(f"бит {r}: вид кадра {b.get('need')} не из {nds}")
    total = sum(max(1, int(b.get("units") or 0)) for b in c.get("beats") or [])
    if total not in UNITS_TOTAL:
        errs.append(f"{total} долей, нужно {UNITS_TOTAL}")
    return errs


def feasible(script: dict, shots: list[dict], unit: float = UNIT, card: bool = False) -> str | None:
    """Соберётся ли сценарий утром: те же правила, что в planner/script_video. card — с карточкой конца: доли лупа
    достаются последним битам, а надпись последнего видна только до карточки (22.12: вечер этого не учитывал, и
    сценарий агентов утром не вставал)."""
    if not any(s["shot"].get("inside") for s in shots):
        return _castable(script, shots, unit, False)
    # Блок 1: утром хук — план, где чехол открывается и внутри видно (planner/proof) — проверяем так же
    from planner import proof
    from planner import script_video as sv
    script, why = proof.reshape(script, unit, shots, lambda b: 1, keep_loop=card)
    if why:
        return "бит доказательства: " + why
    ways = [sv.card_units(script, unit)[0], sv.card_units(script, unit, spread=True)[0]] if card else [script]
    whys = []
    for sc in ways:
        whys.append(_castable(sc, shots, unit, True))
        if whys[-1] is None:
            return None
    return whys[0]


REFIT_LOOP = 2      # луп длиннее не нужен: на его месте карточка конца (1,0–1,6 с), лишние доли достаются кадрам
REFIT_TRIES = 48    # столько раскладок пробуем — от ближайшей к задуманной


def refit(script: dict, shots: list[dict], unit: float = UNIT, card: bool = False) -> dict | None:
    """Другая раскладка долей той же длины ролика, на которой под каждый бит есть кадр. Сценарист раздаёт доли
    на глаз (4-4-4-4, луп 2 с), а дубля такой длины нет — так выбывал каждый второй оплаченный кандидат
    (17–22.12). Роли, тексты и порядок те же, надписи успевают прочитаться. → сценарий или None."""
    from itertools import product
    from planner import script_video as sv
    from planner.proof import FREE_ROLES
    beats = script["beats"]
    was = [b["beats"][1] - b["beats"][0] + 1 for b in beats]
    total = sum(was)
    free = beats[-1]["role"] in FREE_ROLES
    ranges = [range(max(2, u - 3), u + 4) for u in (was[:-1] if free else was)]
    ways = []
    for us in product(*ranges[:-1]):
        for lu in (range(1, min(was[-1], REFIT_LOOP) + 1) if free else (0,)):
            last = total - sum(us) - lu
            if last not in range(2, max(ranges[-1]) + (was[-1] if free else 0) + 1):
                continue
            new = [*us, last] + ([lu] if free else [])
            if new != was:
                ways.append((sum(abs(a - b) for a, b in zip(new, was)), new))
    for _, new in sorted(ways)[:REFIT_TRIES]:
        out, k = [], 1
        for b, u in zip(beats, new):
            out.append({**b, "beats": [k, k + u - 1]})
            k += u
        sc = {**script, "beats": out}
        if sv.validate({**sc, "max_s": None}, UNIT):
            continue
        with contextlib.redirect_stdout(io.StringIO()):                  # пробные подборы в журнал не пишем
            if feasible(sc, shots, unit, card) is None:
                return sc
    return None


COLOUR_WORDS = ("black", "cognac", "brown", "tan ")


def recolour(script: dict, cfg: dict, shots: list[dict], color: str) -> dict | None:
    """Тот же сценарий с чехлом другого цвета: тексты, биты и формат те же, кадры подбирает код. Цвет назван в
    текстах, строки написаны под свою сцену (take: парк, стол с часами — с другим чехлом её не снимали) или под какой-то
    бит нет кадра этого цвета — None."""
    from agents.writer import MAX_S
    cap = script.get("captions") or {}
    said = " ".join([*(b.get("on_screen") or "" for b in script["beats"]), *((script.get("hook") or {}).get("text") or []),
                     *(str(v or "") for v in cap.values())]).lower() + " "
    fmt = fm.catalogue(cfg).get(script.get("format"))
    old = script.get("color")
    if not fmt or not old or old == color or script.get("take") or any(w in said for w in COLOUR_WORDS):
        return None
    unit = max(UNIT, MAX_S / max(b["beats"][1] for b in script["beats"]))
    card = bool((cfg.get("end_card") or {}).get("enabled"))
    here = script.get("world") or "mix"
    for w in sorted(fm.worlds_of(fmt), key=lambda x: x != here):                     # свой мир — первым
        sc = {**{k: v for k, v in script.items() if k not in ("scene", "place", "see")},
              "id": script["id"].replace(f"_{old}", f"_{color}"), "color": color,
              "world": None if w == "mix" else w, "mix": w == "mix"}
        with contextlib.redirect_stdout(io.StringIO()):
            ok = feasible(sc, shots, unit, card) is None
        sc = sc if ok else refit(sc, shots, unit, card)
        if sc:
            return sc
    return None


def _castable(script: dict, shots: list[dict], unit: float, gates: bool) -> str | None:
    from agents import caster
    from planner.templates import Ctx
    ctx = Ctx(shots=shots, texts=[], rng=random.Random(0), fps=30, dissolve=0)
    if gates:
        ctx.gates = {"relaxed": False}
    try:
        r = caster.cast(script, shots, ctx, unit, [script["color"]])
    except Exception as e:                               # noqa: BLE001
        return f"подбор кадров: {e}"
    if not r.get("ok"):
        return "нет кадров: " + (r.get("why") or "?")
    if getattr(ctx, "gates", None):
        # Блок 1: надпись утверждает то, чего подобранный план не показывает (коробка, что внутри, магнит, размер) —
        # подбор кадров уже предпочёл бы годный план; раз взят этот, годного в базе нет
        from qc import claims
        bad = []
        for c in r["chosen"]:
            txt = (c["beat"].get("on_screen") or "").replace(" / ", " ")
            sh = c["shot"]["shot"]
            bad += [f"бит {c['beat']['n']} «{txt}» — {claims.RU[k]}" for k in dict.fromkeys(claims.claims(txt) + claims.of_beat(c["beat"]))
                    if not claims.shot_ok(k, sh, c["src_start"],
                                          c["src_start"] + c["dur"] - (c["beat"].get("card_s") or 0.0))]
        if bad:
            return "надпись ↔ кадр: нет плана, который показывает " + "; ".join(bad)
    return None


def _hook_errs(script: dict) -> list[str]:
    """Ошибки только первого экрана (хука): длина, строки в раскладке, время чтения."""
    from planner import script_video as sv
    errs = texts_errors(script) + [f"монтаж: {e}" for e in sv.validate({**script, "max_s": None}, UNIT)]
    return [e for e in errs if e.startswith("экран 1 ") or e.startswith("монтаж: бит 1:")]


CAPTION_TAGS = ["#edc", "#giftforhim", "#mensaccessories"]


def fresh_captions(script: dict, caps_old: list[tuple[str, str]], sc: dict, corpus: list[str]) -> dict | None:
    """Описание TikTok/Instagram, у которого первая фраза — хук сценария (он уже прошёл проверку новизны); что это и где
    купить, дописывает text_check.short_caption. → {"tiktok", "instagram"}; хук похож на прошлые описания — None."""
    from qc import text_check
    hook = " ".join(script["hook"]["text"]).replace(" / ", " ").strip()
    if hook and hook[-1] not in ".!?":
        hook = hook.rstrip(":;,") + "."
    tag = CAPTION_TAGS[sum(map(ord, script.get("id", ""))) % len(CAPTION_TAGS)]        # без случайности
    text = text_check.short_caption(f"{hook} {tag}")
    if similar(sim.caption_core(text), caps_old, sc.get("caption_tfidf", 0.2), sc.get("caption_emb"), corpus) \
            or text_check.check_caption(text, "tiktok"):
        return None
    return {"tiktok": text, "instagram": text}


def check(c: dict, script: dict, cfg: dict, shots: list[dict] | None, allowed: list | None,
          archive: list[dict]) -> tuple[list[str], dict]:
    """→ (причины выбывания, сценарий — возможно с запасным хуком). Пустой список — кандидат идёт к критику."""
    from planner import rows, script_video as sv, story
    errs = structure_errors(c, cfg, allowed)
    if errs:
        return errs, script
    laid = rows.script if (cfg.get("block2") or {}).get("enabled") else lambda s: s       # строки — как их поставит монтаж
    script = laid(script)
    sc = (cfg.get("agents") or {}).get("similarity") or {}
    last = int((cfg.get("agents") or {}).get("archive_last", 30))
    recent = _recent(archive, last)
    corpus = [r.get("hook", "") for r in archive] + [sim.first_line(r.get("caption_tt", "")) for r in archive]
    hooks_old = [(r.get("date", "?"), r.get("hook", "")) for r in recent]
    caps_old = [(r.get("date", "?"), sim.caption_core(r.get("caption_tt", ""))) for r in recent]
    why_h = similar(script["hook"]["text"][0], hooks_old, sc.get("hook_tfidf", 0.24), sc.get("hook_emb"), corpus)
    notes = []
    if why_h and script.get("hook_backup"):
        alt = script["hook_backup"].strip()
        why_b = similar(alt, hooks_old, sc.get("hook_tfidf", 0.24), sc.get("hook_emb"), corpus)
        if not why_b:
            notes.append(f"основной хук похож на старый ({why_h}) — взят запасной «{alt}»")
            script = laid({**script, "hook": {**script["hook"], "text": [alt]},
                           "beats": [({**b, "on_screen": alt} if i == 0 else b) for i, b in enumerate(script["beats"])]})
            why_h = None
    if why_h:
        errs.append("похожесть хука: " + why_h)
    # основной хук не влезает на экран (слов > 6, 3 строки в раскладке, не успеть прочитать), а запасной влезает —
    # берём запасной, как при похожести (кандидат не теряем из-за длины одной фразы)
    if not why_h and not any("запасной" in n for n in notes) and script.get("hook_backup") and _hook_errs(script):
        alt = script["hook_backup"].strip()
        s2 = laid({**script, "hook": {**script["hook"], "text": [alt]},
                   "beats": [({**b, "on_screen": alt} if i == 0 else b) for i, b in enumerate(script["beats"])]})
        if not _hook_errs(s2) and not similar(alt, hooks_old, sc.get("hook_tfidf", 0.24), sc.get("hook_emb"), corpus):
            notes.append(f"основной хук не влезает на экран ({_hook_errs(script)[0]}) — взят запасной «{alt}»")
            script = s2
    why_c = similar(sim.caption_core((script.get("captions") or {}).get("tiktok", "")), caps_old,
                    sc.get("caption_tfidf", 0.2), sc.get("caption_emb"), corpus)
    if why_c:
        # подпись — не повод терять сценарий: код ставит первой фразой хук (без модели)
        alt = fresh_captions(script, caps_old, sc, corpus)
        if alt:
            notes.append(f"подпись TikTok похожа на старую ({why_c}) — код поставил «{sim.first_line(alt['tiktok'])}»")
            script = {**script, "captions": {**(script.get("captions") or {}), **alt}}
            why_c = None
    if why_c:
        errs.append("похожесть подписи TikTok: " + why_c)
    errs += texts_errors(script) + story_errors(script, archive)
    errs += [f"монтаж: {e}" for e in sv.validate({**script, "max_s": None}, UNIT)]
    from agents import scenes
    if shots is not None and not errs and scenes.on(cfg, shots) and story.units_ok(script):
        why_f = scenes.fits(script, shots)                # тем же подбором, что утром: сцена, темпы, место для надписей
        errs += [why_f] if why_f else []
    elif shots is not None and not errs:
        # утром трек выбирается по темпу: на медленном доля длиннее, бит может не влезть в план —
        # проверяем на самой длинной доле, которую примет монтаж (max_s / число долей), но не короче 0.5 с
        n_units = max(b["beats"][1] for b in script["beats"])
        worst = max(UNIT, (script.get("max_s") or 0) / n_units) if n_units else UNIT
        card = bool((cfg.get("end_card") or {}).get("enabled"))
        why_f = feasible(script, shots, worst, card)
        if why_f:
            new = refit(script, shots, worst, card)
            if new:
                lens = lambda x: "-".join(str(b["beats"][1] - b["beats"][0] + 1) for b in x["beats"])   # noqa: E731
                notes.append(f"длины битов {lens(script)} → {lens(new)}: {why_f}")
                script = new
            else:
                errs.append(why_f)
    script = {**script, "agent": {**(script.get("agent") or {}), "code_notes": notes}}
    # числа — словами (владелец 22.12), но после проверки фактов: «€19» и «50% off» она находит по цифрам
    return errs, script if errs else numbers.script(script)
