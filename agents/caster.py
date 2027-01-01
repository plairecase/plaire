"""Подбор кадров (раздел 8): сценарист пишет кадр по смыслу, конкретный план индекса выбирает код.

1. Фильтр по `need`, миру, цвету, рукам, длине ≥ длины бита.
2. Рейтинг: hero_score, свежесть (давно не бывший отрезок выше), непрерывность действия
   (end_state → start_state соседних битов); тот же дубль подряд — минус.
3. Перебор с возвратом: если для бита не нашлось плана — пробуем другие варианты для прошлых битов.
   Нет ни одного варианта — сценарий `infeasible`, причина уходит в список съёмок.

Проверка зрением (п. 3 раздела 8) — на этапе 3, вместе со сценаристом; здесь только код.
"""
from __future__ import annotations

import re

from agents.beats import BEATS, NEEDS
from qc import claims as claims_mod

COMPAT = {"open": {"open", "closing"}, "closed": {"closed", "opening"},
          "opening": {"open", "opening"}, "closing": {"closed", "closing"}}
# действие, ради которого бит берёт план, должно попасть в его кусок (карта кадров), даже если надпись его не называет
ACTION = {"close_click": ("shut",), "open_action": ("click",), "open_inside": ("inside",), "open_shows_2": ("inside",)}
GUEST = 2.0                       # план из другого мира под надпись с доказательством — позади своих
# чехол во весь кадр: надпись или логотип конца легли бы на него (22.12). 2.5 не хватало: репетиция 23.12 взяла
# IMG_1945, хотя у дубля в перчатках место было. Прогон на 24 дня вперёд: логотип на чехле 3 раза, с 3.5 — ни разу
# (на 60 дней — один), дубли со вчерашним роликом не повторяются
CROWD = 3.5
EDGE = 0.15                       # край дубля, который не берём (мигание, рука входит в кадр)
# надпись про размер чехла («Looks like a mini wallet», «Ultra-slim», «Small box»)
SIZE_TEXT = re.compile(r"(?i)\b(mini|slim|small|tiny|size|sized|compact)\b")


def size_text(text: str) -> bool:
    return bool(SIZE_TEXT.search(text or ""))


def v(s: dict) -> dict:
    return s["shot"]["vision"]


def need_of(beat: dict) -> str:
    return (beat.get("shot_need") or {}).get("need") or BEATS.get(beat["role"], {}).get("need", "any")


def case_big(s: dict, min_area: float = 0.03, min_ratio: float = 0.5) -> bool:
    """Чехол — главный в кадре (09.12: под «Ultra-slim eco-leather» стояла сумка, чехол в углу): рамка чехла
    в среднем кадре ≥ 3 % кадра и чехол виден ≥ половины плана. Нет разметки — не отсекаем."""
    bb = v(s).get("case_bbox")
    if isinstance(bb, (list, tuple)) and len(bb) == 4 and float(bb[2]) * float(bb[3]) < min_area:
        return False
    r = v(s).get("case_visible_ratio")
    return not (isinstance(r, (int, float)) and r < min_ratio)


def candidates(beat: dict, shots: list[dict], color: str, world: str | None, dur: float) -> list[dict]:
    sn = beat.get("shot_need") or {}
    need = need_of(beat)
    test = NEEDS.get(need)
    if test is None:
        raise ValueError(f"бит {beat['n']}: неизвестный need «{need}»")
    # хук-доказательство (Блок 1): мир любой — открытие из другого мира лучше хука без доказательства
    w = None if sn.get("any_world") else (sn.get("world") or world)
    proof = need == "open_proof"
    out = []
    mix = bool(sn.get("mix_colors")) and not sn.get("color")
    # владелец 21.12 «научи»: планы, где в кадре оба чехла (IMG_2008 — лучший «герой» библиотеки), не брал ни один
    # бит — ролик подбирал строго свой цвет. Берём их там, где цвета и так мешаются, и в призыв (cta) — «два цвета»
    # в конце; не в хук (цвет ролика) и не в бит, чья надпись называет один цвет (shot_need.color)
    both_ok = (mix or beat.get("role") == "cta") and not sn.get("color")
    # план масштаба (владелец 21.12, IMG_1951: оба чехла среди ключей и часов) — и в ролик одного цвета, если
    # надпись бита про размер и цвет не называет
    size_ok = size_text(beat.get("on_screen") or "") and not sn.get("color")
    color = sn.get("color") or color                    # бит с другим цветом (праздники: «Cognac» → «Black»)
    for s in shots:
        c = v(s).get("color")
        # владелец 16.12: «можешь мешать видео с чехлами разного цвета, уличные и студийные» — оба цвета
        if mix and c in ("black", "cognac"):
            pass
        elif c == "both" and not proof and (both_ok or (size_ok and v(s).get("shows_size"))):
            pass
        elif c != color and not (sn.get("case_optional") and c in (None, "none")):
            continue
        if w and v(s).get("world") != w:
            continue
        if sn.get("hands") and v(s).get("hands") != sn["hands"]:
            continue
        if v(s).get("focus_ok") is False:
            continue
        if not sn.get("case_optional") and not case_big(s):
            continue
        if s["shot"]["dur"] - 2 * EDGE < dur:
            continue
        if not test(s):
            continue
        if proof:
            from qc import inside
            if inside.proof_src(s["shot"], dur, EDGE) is None:
                continue                                 # открытие и 1 с «внутри» не помещаются в бит
        out.append(s)
    return out


def hook_src(s: dict, d: float, need: str) -> float:
    """Где в дубле начнётся хук (для замера движения): доказательство — по карте, иначе — середина дубля."""
    from qc import inside
    if need == "open_proof":
        src = inside.proof_src(s["shot"], d, EDGE)
        if src is not None:
            return src
    st, en = s["shot"]["start"] + EDGE, s["shot"]["end"] - EDGE - d
    return (st + en) / 2 if en > st else st


def hook_moves(s: dict, d: float, need: str) -> bool:
    """Блок 1: хук — только план с измеренным движением (поток первых 1.5 с ≥ FLOW_MIN). Нет карты — не доказано."""
    from qc import inside
    f = inside.hook_flow(s["shot"], hook_src(s, d, need), d)
    return f is not None and f >= inside.FLOW_MIN


def width916(s: dict) -> float | None:
    """Ширина чехла в кадре 9:16 после заполнения (доля), None — нет разметки."""
    try:
        from planner.templates import _geom
        g = _geom(s)
    except Exception:                                    # noqa: BLE001 — разметка неполная
        return None
    return g[0] if g else None


def worn_first(ctx, s: dict) -> bool:
    """Первый план «затёрт»: этот план или этот дубль уже открывал ролик последних дней / этого запуска."""
    return s["shot"]["id"] in ctx.avoid_first or s["file"]["name"] in (getattr(ctx, "first_files", None) or ())


def claim_src(b: dict, s: dict, d: float, prefer: float | None = None) -> float | None:
    """Начало куска дубля, где видно то, что утверждает надпись бита (qc/claims); None — такого куска нет.
    Надпись видна до карточки конца (card_s), поэтому смотрим d − card_s."""
    cl = claims_mod.of_beat(b)
    lo, hi = s["shot"]["start"] + EDGE, s["shot"]["end"] - EDGE - d
    if hi < lo - 1e-6:
        return None
    if not s["shot"].get("inside"):
        return lo if all(claims_mod.shot_ok(c, s["shot"]) for c in cl) else None
    return claims_mod.window(cl, s["shot"], lo, max(lo, hi), d - (b.get("card_s") or 0.0),
                             (lo + hi) / 2 if prefer is None else prefer)


def claim_pool(b: dict, cand: list[dict], shots: list[dict], color: str, world: str | None, d: float) -> list[dict]:
    """Бит с надписью про щелчок / закрытие / магнит / «внутри»: только планы, где это видно по кадрам. В мире ролика
    таких нет — тот же цвет из другого мира (владелец 16.12: «можешь мешать видео с чехлами разного цвета, уличные и
    студийные»). 22.12: «Shuts with a click» — в «доме» чёрный чехол закрывается за краем дубля; сценарий агентов
    из-за этого выбыл целиком. Нигде нет — пул как был (надпись снимет монтаж)."""
    if not claims_mod.of_beat(b) or (b.get("shot_need") or {}).get("align"):
        return cand
    good = [s for s in cand if claim_src(b, s, d) is not None]
    b2 = {**b, "shot_need": {**(b.get("shot_need") or {}), "any_world": True}}
    have = {s["shot"]["id"] for s in good}
    # гости — и когда свои планы есть (22.12): «Shuts with a click» брала тот же дубль, что и хук, хотя в перчатках
    # закрытие снято отдельно; что лучше, решает оценка (гостю −GUEST)
    good += [s for s in candidates(b2, shots, color, world, d)
             if s["shot"]["id"] not in have and s["shot"].get("inside") and claim_src(b, s, d) is not None]
    return good or cand


def clash(a: dict, b: dict) -> bool:
    """Два разных плана одного дубля, которые перекрываются (планы по действиям, qc/seen): тот же момент дважды."""
    x, y = a["shot"], b["shot"]
    return a["file"]["id"] == b["file"]["id"] and x["id"] != y["id"] \
        and min(x["end"], y["end"]) - max(x["start"], y["start"]) > 0.3


def dodge(src: float, lo: float, hi: float, d: float, busy: list, fits) -> float:
    """Начало куска, который не повторяет уже показанные куски этого дубля (busy — [(с, по)]): ближайшее к src место в
    [lo, hi], где подходит надпись (fits). Нет такого — src."""
    def free(x: float) -> bool:
        return not any(x < q - 0.05 and p + 0.05 < x + d for p, q in busy)
    if free(src):
        return src
    opts = [x for p, q in busy for x in (p - d, q) if lo - 1e-6 <= x <= hi + 1e-6 and free(x) and fits(x)]
    return min(opts, key=lambda x: abs(x - src), default=src)


def crowd(b: dict, s: dict, d: float, x: float) -> int:
    """Сколько надписей ляжет на чехол в куске [x, x + d]: надпись бита и логотип карточки конца — по пути чехла,
    снятому глазами (qc/seen.span). Дубль так не размечен — 0 (место решает монтаж)."""
    from planner import script_video as sv
    from qc import seen
    name, cs, txt = s["file"]["name"], b.get("card_s") or 0.0, b.get("on_screen") or ""
    n = 0
    if txt and seen.span(name, x, x + d - cs):
        n += not sv.text_room(txt, sv.win_box(s, x, x + d - cs), v(s).get("world"))
    if cs and seen.span(name, x + d - cs, x + d):
        # 1.04 — обычный наезд за план (script_video: push_in)
        n += sv.card_spot(*(960 + (y * 1920 - 960) * 1.04 for y in sv.win_box(s, x + d - cs, x + d)),
                          plain=v(s).get("world") in sv.PLAIN_WORLDS) is None
    return n


def roomy_src(b: dict, s: dict, d: float, src: float, lo: float, hi: float, fits=lambda x: True) -> float:
    """Начало куска, где надпись и логотип конца не ложатся на чехол: ближайшее к src из подходящих (fits)."""
    best = crowd(b, s, d, src)
    xs = [lo + 0.25 * k for k in range(int(max(0.0, hi - lo) / 0.25) + 1)] + [hi] if best else []
    opts = [(crowd(b, s, d, x), abs(x - src), x) for x in xs if lo - 1e-6 <= x <= hi + 1e-6 and fits(x)]
    return min((o for o in opts if o[0] < best), default=(0, 0, src))[2]


def tight(b: dict, s: dict, d: float, first: bool = False) -> int:
    """Надписей на чехле в лучшем куске плана — для оценки плана."""
    lo, hi = s["shot"]["start"] + EDGE, s["shot"]["end"] - EDGE - d
    hi, cl = max(lo, hi), claims_mod.of_beat(b)
    if first and need_of(b) == "open_proof":
        return crowd(b, s, d, hook_src(s, d, "open_proof"))
    src = (claim_src(b, s, d) if cl else None) or (lo + hi) / 2
    dt = d - (b.get("card_s") or 0.0)
    return crowd(b, s, d, roomy_src(b, s, d, src, lo, hi, lambda x: not s["shot"].get("inside") or all(
        claims_mod.shot_ok(c, s["shot"], x, x + dt) for c in cl)))


def overlap(ctx, s: dict, a: float, b: float) -> float:
    return sum(max(0.0, min(b, y) - max(a, x)) for x, y in ctx.avoid_segments.get(s["file"]["id"], []))


def cast(script: dict, shots: list[dict], ctx, unit: float, colors: list[str]) -> dict:
    """→ {"ok", "why", "color", "world", "score", "chosen": [{"beat", "shot", "src_start", "dur"}]}"""
    from planner.worlds import fresh_start

    # владелец 16.12: «чехол в каждом плане» — планы, где проверка кадров (цвет + CLIP) не нашла чехла, не берём
    bad = getattr(ctx, "bad_shots", None) or set()
    shots = [s for s in shots if s["shot"]["id"] not in bad and not s["shot"].get("scheme")]
    beats = [b for b in script["beats"] if b["role"] != "loop"]
    loop = next((b for b in script["beats"] if b["role"] == "loop"), None)
    loop_s = (loop["beats"][1] - loop["beats"][0] + 1) * unit if loop else 0.0
    world = script.get("world")
    why_all = []
    for C in colors:
        pools, wide, far = [], [], []
        for i, b in enumerate(beats):
            d = (b["beats"][1] - b["beats"][0] + 1) * unit
            sn_b = b.get("shot_need") or {}
            if i and script.get("mix") and getattr(ctx, "hybrid_on", False) and BEATS.get(b["role"], {}).get("three") \
                    and sn_b.get("color") == C:
                # гибрид: 3D-бит рисует реальный план (3D — сцены гибрида), цвет 3D-модели ему не нужен — оба цвета.
                # Иначе чёрный бит 2 брал единственный чёрный студийный дубль хука (предпросмотр x19a 18.12)
                b = {**b, "shot_need": {**{k: x for k, x in sn_b.items() if k != "color"}, "mix_colors": True}}
            cand = candidates(b, shots, C, world, d)
            # владелец 16.12: «можешь мешать … уличные и студийные» — в мире ролика нужного действия нет → тот же цвет из
            # другого мира (22.12: сценарии в коньяке выбывали — «нет кадра для бита 3 (open_inside)»). Хук не трогаем
            roam = bool(i and getattr(ctx, "gates", None) and world and not script.get("_xmas")
                        and not script.get("locked_text"))
            if not cand and roam and claims_mod.of_beat(b):
                # действие, которое называет надпись, из другого мира лучше запасного вида: под «Shuts with a click»
                # вставал закрытый чехол из студии, и надпись снимали (22.12)
                cand = [s for s in candidates({**b, "shot_need": {**sn_b, "any_world": True}}, shots, C, world, d)
                        if claim_src(b, s, d) is not None]
            # запасной вид кадра (shot_need.alt): хук с открытием чехла — нет годного плана (подбор кадров отбросил,
            # «чехла не видно») → обычный показ, а не ролик без хука (тест x16a 17.12)
            for alt in ([] if cand else list((b.get("shot_need") or {}).get("alt") or [])):
                b2 = {**b, "shot_need": {**(b.get("shot_need") or {}), "need": alt, "alt": []}}
                cand = candidates(b2, shots, C, world, d)
                if cand:
                    b = b2
                    break
            b_far = {**b, "shot_need": {**(b.get("shot_need") or {}), "any_world": True}} if roam else b
            other = candidates(b_far, shots, C, world, d) if roam else []
            if not cand and other:
                cand = other
            # хук: все годные планы уже открывали ролики (чёрный «закрыт → закрыт» — один дубль IMG_1384, им
            # начинались все чёрные ролики 17.12) → к ним добавляем запасные виды и любой план, где чехол главный;
            # выбор — по рейтингу (затёртый первый план −6), так что свежий сильный план выигрывает
            if i == 0 and cand and all(worn_first(ctx, s) for s in cand) and need_of(b) != "open_proof":
                sn0 = b.get("shot_need") or {}
                have = {s["shot"]["id"] for s in cand}
                for alt in list(sn0.get("alt") or []) + ["any"]:
                    b2 = {**b, "shot_need": {**sn0, "need": alt, "alt": []}}
                    for s in candidates(b2, shots, C, world, d):
                        if s["shot"]["id"] not in have and not worn_first(ctx, s):
                            have.add(s["shot"]["id"])
                            cand.append(s)
            if i == 0:                                          # кадр владельца без чехла в первом кадре — не хук
                cand = [s for s in cand if not s["shot"].get("no_hook")]
                if getattr(ctx, "gates", None) and not ctx.gates.get("relaxed"):
                    # Блок 1: хук с измеренным движением — жёсткий фильтр, а не бонус к оценке
                    cand = [s for s in cand if hook_moves(s, d, need_of(b))]
            wide.append((b, d, cand))
            have_ = {s["shot"]["id"] for s in cand}
            far.append((b, d, cand + [s for s in other if s["shot"]["id"] not in have_]))
            pools.append((b, d, claim_pool(b, cand, shots, C, world, d) if i and getattr(ctx, "gates", None) else cand))
        empty = [b for b, _, p in pools if not p]
        if empty:
            why_all.append(f"{C}: нет кадра для " + ", ".join(f"бита {b['n']} ({b['role']}: {need_of(b)})" for b in empty))
            continue

        world_of = {x["shot"]["id"]: str(v(x).get("world") or "") for _, _, p_ in pools + wide + far for x in p_}
        # есть бит с надписью про размер, куда план масштаба годен, — до него этот план не тратим (перебор жадный:
        # бит 2 брал план раньше, чем доходил до «Looks like a mini wallet»)
        size_beat = any(size_text(b_.get("on_screen") or "") and any(v(x).get("shows_size") for x in p_)
                        for b_, _, p_ in pools)

        luck: dict = {}                                         # случайная добавка плана — одна на весь перебор

        def score(s, prev, used, first, need=None, text=""):
            sc = v(s).get("hero_score", 0) / 3 + luck.setdefault(s["shot"]["id"], ctx.rng.random() * 0.8)
            # владелец 21.12: «1951 должен остаться. Это показывает размеры чехла» — план масштаба (рядом ключи, часы,
            # духи) ставим под надпись про размер; ролик x21a поставил его под «Condom case, eco-leather»
            if v(s).get("shows_size"):
                sc += 3 if size_text(text) else -3 if size_beat else 0
            # Блок 1 (разбор 21.12): надпись утверждает то, чего план не показывает (коробка, что внутри, магнит,
            # размер) — сильно назад; итог проверяет qc/claims.check по готовому плану
            sc -= 4 * sum(1 for c_ in claims_mod.claims(text) if not claims_mod.shot_ok(c_, s["shot"]))
            if prev is not None:
                a_, b_ = v(prev).get("end_state"), v(s).get("start_state")
                if a_ and b_:
                    sc += 2 if b_ in COMPAT.get(a_, set()) else -3
                if prev["file"]["id"] == s["file"]["id"]:
                    # тот же дубль подряд — скачок на том же фоне (было +0.5 «действие продолжается»; планы по
                    # действиям 22.12 дали выбор — другой дубль лучше); закрытый чехол в обоих планах — та же картинка
                    # второй раз (предпросмотр x19a 18.12: хук и бит 2 — IMG_1384, 4.4 с одного кадра)
                    still = v(prev).get("end_state") == "closed" and v(s).get("start_state") == "closed" \
                        and v(s).get("end_state") == "closed"
                    sc += -8 if still else -7
            # владелец 19.12: «ролик очень сильно похож на прошлый» — предпросмотры 19.12 и 20.12 собрались из тех же
            # 5 дублей в том же порядке. Дубль из роликов последних 2 дней — сильно назад (было −2 / −1: перевешивали
            # бонусы за улицу и смену мира); свежий дубль выигрывает, если он есть
            if s["shot"]["id"] in ctx.recent_shots:
                sc -= 4                                         # был в роликах последних 2 дней
            elif s["file"]["name"] in (getattr(ctx, "recent_files", None) or ()):
                sc -= 3                                         # другой план того же дубля — тоже узнаётся
            if first and worn_first(ctx, s):
                sc -= 6                                         # первый план — не как в последние дни (и не тот же дубль)
            # «3 уникальных видео» (владелец 17.12): дубль, уже взятый роликом этого запуска, — в конец очереди
            sc -= 3 * min(2, (getattr(ctx, "run_files", None) or {}).get(s["file"]["name"], 0))
            if first and v(s).get("world") in (getattr(ctx, "run_hook_worlds", None) or ()):
                sc -= 1.5                                       # хук — из другого мира, чем у ролика перед ним
            if world and v(s).get("world") != world:
                sc -= 1
            if mixed:
                # смесь миров и цветов: соседние планы — разные (студия ↔ улица ↔ перчатки, коньяк ↔ чёрный)
                if prev is not None and v(prev).get("world") != v(s).get("world"):
                    sc += 0.9
                if prev is not None and v(prev).get("color") != v(s).get("color"):
                    sc += 0.6
                if first and v(s).get("color") != C:
                    sc -= 3                                     # хук — цвет ролика (3D, подписи, обложка)
                # владелец 19.12: «используй больше уличных кадров, а то пока очень много студийных» — первый уличный
                # план ролика вперёд, второй — чуть вперёд
                if str(v(s).get("world") or "").startswith("street") \
                        and s["file"]["name"] not in (getattr(ctx, "recent_files", None) or ()):
                    sc += 1.5 if not any(world_of.get(u, "").startswith("street") for u in used) else 0.5
            w9 = width916(s)
            # уроки прошлых проверок + правило монтажёра «первый план — с действием» (agents/lessons)
            from agents.lessons import shot_bonus
            sc += shot_bonus(getattr(ctx, "lessons", None) or {}, v(s), first, w9)
            if first and getattr(ctx, "style_bias", None):
                # бриф 20.12, часть A4 (только при style.enabled_bonus): первый план с движением — как в референсах
                from planner.style_bias import first_motion_bonus
                sc += first_motion_bonus(ctx.style_bias, v(s))
            if w9 is not None and need != "detail_macro":
                if w9 > 0.75:
                    sc -= 2.5                                   # 16.12 «слишком сильный зум»: чехол на весь кадр
                elif 0.3 <= w9 <= 0.6:
                    sc += 0.8                                   # чехол целиком, с воздухом вокруг
            return sc

        best, best_sum = None, 0.0
        mixed = bool(script.get("mix"))
        tight_: dict = {}

        def crowded(i, b, s, d):
            k_ = (i, s["shot"]["id"], need_of(b))
            if k_ not in tight_:
                tight_[k_] = tight(b, s, d, i == 0)
            return tight_[k_]

        def dfs(i, prev, used, acc, total=0.0):
            """Хук — самый сильный из тех, с кем ролик собирается; остальные планы — лучший набор целиком, а не по одному:
            бит 2 забирал дубль, без которого биту 3 оставался только повтор хука (симуляция 22.12)."""
            nonlocal best, best_sum
            if i == len(pools):
                if best is None or total > best_sum:
                    best, best_sum = list(acc), total
                return
            b, d, pool = pools[i]
            # праздничный план (reuse_shots): кадров мало — план можно взять второй раз, но не в соседнем бите
            # и другим куском дубля; свежие планы — в первую очередь
            ok_ = (lambda s: used.count(s["shot"]["id"]) < 2 and (prev is None or prev["shot"]["id"] != s["shot"]["id"])) \
                if reuse else (lambda s: s["shot"]["id"] not in used)
            # дубль, уже показанный раньше в этом ролике (не соседним планом — там продолжение действия), — назад:
            # предпросмотр x19a 19.12 — бит 5 снова взял перчатки IMG_1948 из бита 2, тот же ракурс второй раз
            def seen(s):
                return sum(1 for _, x, _ in acc[:-1] if x["file"]["id"] == s["file"]["id"])
            own = {x["shot"]["id"] for x in wide[i][2]}
            opts = sorted(((score(s, prev, used, i == 0, need_of(b), b.get("on_screen") or "")
                            - 4 * used.count(s["shot"]["id"])
                            - 6 * seen(s) - GUEST * (s["shot"]["id"] not in own)
                            - 6 * any(clash(x, s) for _, x, _ in acc)
                            - CROWD * crowded(i, b, s, d), -k_, s) for k_, s in enumerate(pool) if ok_(s)),
                          key=lambda x: x[:2], reverse=True)[:4 if i < 3 else 2]
            for val, _, s in opts:
                acc.append((b, s, d))
                dfs(i + 1, s, used + (s["shot"]["id"],), acc, total + val)
                acc.pop()
                if i == 0 and best is not None:
                    return

        reuse = bool(script.get("reuse_shots"))
        # хук: сначала — только «незатёртые» планы (тест 17.12: штраф −6 не спас — третий ролик запуска снова
        # открылся IMG_1384); полный набор — только если без затёртого хука сценарий не собрать
        b0, d0, pool0 = pools[0]
        fresh0 = [s for s in pool0 if not worn_first(ctx, s)]
        top = sorted(pool0, key=lambda s: score(s, None, (), True, need_of(b0)), reverse=True)[:5]
        print("  подбор кадров: хук — " + ", ".join(
            f"{s['file']['name']} {score(s, None, (), True, need_of(b0)):+.1f}{' (был первым)' if worn_first(ctx, s) else ''}"
            for s in top), flush=True)
        # план с доказательством надписи занят другим битом — перебор по всем планам (надпись снимет монтаж)
        claimed = any(len(p[2]) != len(w[2]) or p[2] != w[2] for p, w in zip(pools, wide)) and all(p for _, _, p in wide)
        roomy = any(len(f_[2]) > len(w_[2]) for f_, w_ in zip(far, wide))     # один план нужен двум битам → другие миры
        for ps_ in [pools[1:]] + ([wide[1:]] if claimed else []) + ([far[1:]] if roomy else []):
            for hp in ([fresh0, pool0] if fresh0 and len(fresh0) < len(pool0) else [pool0]):
                pools = [(b0, d0, hp)] + list(ps_)
                best = None
                dfs(0, None, (), [])
                if best is not None:
                    break
            if best is not None:
                break
        if best is None:
            why_all.append(f"{C}: кадры есть, но один и тот же план нужен двум битам")
            continue
        chosen = []
        taken: dict = {}
        busy: dict = {}                                         # дубль → уже показанные куски [(с, по)]

        def guest(i, s):
            """План из другого места, чем сценарий: в его мире нужного действия нет (задумано, не ошибка монтажа)."""
            return bool(i and world and v(s).get("world") != world)
        for i, (b, s, d) in enumerate(best):
            st, en = s["shot"]["start"], s["shot"]["end"]
            lo, hi = st + EDGE, en - EDGE - d
            pre = 0.0
            ps = None
            if need_of(b) == "open_proof":
                from qc import inside
                ps = inside.proof_src(s["shot"], d, EDGE)
            if ps is not None:
                # хук-доказательство: отрезок — по карте (открытие в кадре, «внутри» до 2.0 с); луп — разбег перед ним
                if i == 0 and loop and ps - loop_s >= lo - 1e-6:
                    pre = loop_s
                chosen.append({"beat": b, "shot": s, "src_start": ps, "dur": round(d, 3), "preroll": pre,
                               "need": need_of(b), "proof": True, "guest": guest(i, s),
                               "fresh_overlap": round(overlap(ctx, s, ps, ps + d), 2)})
                taken[s["shot"]["id"]] = ps
                busy.setdefault(s["file"]["id"], []).append((ps - pre, ps + d))
                continue
            if i == 0 and loop and hi - loop_s >= lo:
                pre = loop_s                                    # луп = живой разбег того же дубля перед кадром 0
                lo += pre
            mid = (lo + hi) / 2
            # кадр владельца (planner/picks.py): «anchor» — где его момент. end: задом наперёд камера садится на чехол
            # в конце куска — бит кончается посадкой; start: момент в начале (рука лезет в карман)
            align = (b.get("shot_need") or {}).get("align") or s["shot"].get("anchor")
            if align == "start":                                # чехол ещё закрыт в начале дубля (3D садится сюда)
                src = lo
            elif align == "end":                                # чехол уже закрыт в конце дубля (3D взлетает отсюда)
                src = max(lo, hi)
            else:
                src = fresh_start(ctx, s, lo, hi, d, prefer=mid) if hi > lo else lo
            if s["shot"]["id"] in taken and hi > lo:          # второй раз тот же план — другой кусок дубля
                src = lo if taken[s["shot"]["id"]] > mid else hi
            # Блок 1 (тест 21.12): надпись про щелчок/магнит/«внутри» — кусок дубля, где это видно по кадрам
            # (карта qc/inside), ближайший к выбранному; кадр владельца (align) не двигаем
            cl_ = claims_mod.of_beat(b)
            dt = d - (b.get("card_s") or 0.0)                   # надпись видна до карточки конца (script_video)
            by_map = bool(s["shot"].get("inside"))

            def fits(x, cl):
                return by_map and all(claims_mod.shot_ok(c_, s["shot"], x, x + dt) for c_ in cl)
            want = cl_ + [c_ for c_ in ACTION.get(need_of(b), ()) if c_ not in cl_]
            if want and not align and hi > lo and by_map and (
                    {"click", "shut"} & set(want)               # сам момент щелчка — на середину надписи
                    or not fits(src, want)):
                x_ = claims_mod.window(want, s["shot"], lo, hi, dt, src)
                if x_ is None and cl_:
                    x_ = claims_mod.window(cl_, s["shot"], lo, hi, dt, src)
                src = src if x_ is None else x_
            if not align and hi > lo:                           # тот же момент дубля второй раз не показываем
                src = dodge(src, lo, hi, d, busy.get(s["file"]["id"], []), lambda x: not by_map or fits(x, cl_))
            # кусок, где утверждение видно по кадрам, дальше не двигаем («глаз оператора» мог увести с щелчка)
            win_ = bool(want and fits(src, want)) or bool(cl_ and fits(src, cl_))
            if not align:                                       # надпись и логотип в конце — не на чехле (22.12)
                x_ = roomy_src(b, s, d, src, lo, max(lo, hi), lambda x: (not by_map or fits(x, want if win_ else cl_))
                               and dodge(x, lo, hi, d, busy.get(s["file"]["id"], []), lambda _: True) == x)
                if x_ != src:
                    src, win_ = x_, True                        # и «глаз оператора» его дальше не двигает
            taken[s["shot"]["id"]] = src
            busy.setdefault(s["file"]["id"], []).append((src - pre, src + d))
            chosen.append({"beat": b, "shot": s, "src_start": round(src, 3), "dur": round(d, 3), "preroll": pre,
                           "need": need_of(b), "fresh_overlap": round(overlap(ctx, s, src, src + d), 2),
                           "claim_win": win_, "guest": guest(i, s)})
        return {"ok": True, "why": None, "color": C, "world": world or v(chosen[0]["shot"]).get("world"),
                "chosen": chosen, "loop": loop, "score": round(best_sum, 2)}
    return {"ok": False, "why": "; ".join(why_all) or "нет годных планов", "chosen": []}
