"""Монтажёр по сценарию (раздел 11): сценарий + подобранные кадры → план монтажа для композиции Video.

Монтажёр ничего не выбирает случайно и не меняет тексты: биты, тексты, раскладка, анимация, 3D-переход и
режим звука приходят из сценария. Если что-то не встаёт (текст не успевают прочитать, нет кадра, ролик
не из целых тактов) — план не собирается, причина возвращается (на этапе 3 — критику).

Сетка: «бит» сценария — одна доля трека, приведённая к 0.38–0.66 с (медленный трек — восьмые, быстрый —
половинные), без музыки — темп из `pace`. Склейки ровно на долях.
"""
from __future__ import annotations

import contextlib
import io
import math
from functools import lru_cache

from agents import caster
from agents.beats import BEATS, LOOP_ALIASES, TYPES, LAYOUTS, PACES, SFX, TEXT_ANIMS, reading_s, screen_lines, unknown
from planner.templates import Plan, Segment, bbox, beat_step, brand, framing, frames, seg
from planner.worlds import COMPAT, TRANS3D, _transition, v
from planner import block2 as block2_mod
from planner import media, rows, tune
from planner import story as story_mod
from qc import claims as claims_mod
from qc import numbers

DUR_S = (6.0, 15.0)
MUSIC_S = 11.5       # столько музыки ищем под ролик по сценарию: самый длинный — 11.1 с (с 3D-перебивкой)


class ScriptError(ValueError):
    """Сценарий нельзя смонтировать как есть (причина — для критика / отчёта)."""


# 3D-библиотека Blender (этап E): какой готовый план подходит к 3D-биту
LIB3D = {"light_line": ("light_sweep",), "hero_reveal": ("turntable", "hero_push", "float_spin")}
# план по смыслу надписи бита / подсказке сценария (QC 16.12: «текст не про то, что в кадре»):
# «тонкий» — поворот на ребро, «магнит / открытие / внутри» — створка открывается; иначе — по очереди из LIB3D
LIB3D_BY_TEXT = (("edge_reveal", ("slim", "thin", "flat", "pocket", "тонк")),
                 ("open_reveal", ("magnet", "open", "inside", "holds", "closure", "откр", "магнит")))


def lib3d_pick(lib: dict, kind: str, color: str, dur_s: float, key: str, text: str = "",
               hint: str = "") -> tuple[str, dict] | None:
    """Клип библиотеки нужного цвета не короче бита; выбор детерминирован (без случайности):
    сначала по смыслу надписи бита, потом по подсказке сценария, иначе по id сценария."""
    def ok(cid: str) -> bool:
        e = lib.get(cid)
        return bool(e) and e.get("frames", 0) / e.get("fps", 30) >= dur_s + 0.05
    if kind == "hero_reveal":
        for src in (text.lower(), hint.lower()):
            for shot, words in LIB3D_BY_TEXT:
                if any(w in src for w in words) and ok(f"{shot}_{color}"):
                    return f"{shot}_{color}", lib[f"{shot}_{color}"]
    opts = [(f"{s}_{color}", lib[f"{s}_{color}"]) for s in LIB3D.get(kind, ()) if ok(f"{s}_{color}")]
    if not opts:
        return None
    return opts[sum(map(ord, key)) % len(opts)]


def on_beat(e: dict, st: float, dur_s: float, beat: float, more: float = 0.0, after: float = 0.0) -> float:
    """Сдвинуть начало куска 3D-сцены так, чтобы её удар (accent, секунда клипа: чехол упал, лёг) пришёлся на бит музыки
    внутри куска — не на саму склейку. Нет удара или не помещается — начало прежнее. more — на сколько секунд хвост сцены
    можно продлить (render/stretch); after — сколько после удара стоит карточка конца: не хватает — удар раньше."""
    L = e.get("frames", 75) / e.get("fps", 30)
    ks = range(1, round(dur_s / beat)) if e.get("accent") and beat else ()
    opts = [(k * beat, float(e["accent"]) - k * beat) for k in ks]
    opts = [x for x in opts if -1e-6 <= x[1] <= L + more - dur_s + 1e-6]
    opts = [x for x in opts if x[0] + after <= dur_s + 1e-6] or opts[:1]
    return round(max(0.0, min((x for _, x in opts), key=lambda x: abs(x - st))), 3) if opts else st


def lib3d_segment(cid: str, e: dict, dur_s: float, color: str, beat: float = 0.0, more: float = 0.0,
                  after: float = 0.0) -> Segment:
    """Отрезок клипа библиотеки: с ~12 % длины (камера и свет уже в движении), длина — как у бита; beat — секунд между
    ударами музыки: у сцены с ударом (accent) он попадает в бит; more, after — см. on_beat."""
    L = e.get("frames", 75) / e.get("fps", 30)
    st = round(max(0.0, min(L - dur_s, 0.12 * L)), 3)
    if e.get("shot") == "open_reveal":                   # створка открывается на 25–80 % клипа — бит кончается
        st = round(max(0.0, min(L - dur_s, 0.86 * L - dur_s)), 3)   # уже открытым чехлом (видно окошко)
    elif e.get("shot") in ("dark_macro_edge", "dark_macro_open", "dark_reveal"):
        # тёмные планы раскрываются к концу (ребро целиком, створка открыта, чехол освещён) — берём хвост:
        # начало почти чёрное (QC 16.12: «кадр почти полностью чёрный, кейс — узкая полоска»)
        st = round(max(0.0, L - dur_s), 3)
    elif e.get("shot") == "dark_macro_logo":             # наезд: в начале слово PLAIRE целиком, в конце — «LAIR»
        st = 0.0
    elif e.get("end_at"):                                # сцена Plaire: бит кончается, когда действие завершено
        st = round(max(0.0, min(L - dur_s, float(e["end_at"]) * L - dur_s)), 3)   # (чехол сел, створка открыта)
        st = on_beat(e, st, dur_s, beat, more, after)
    return Segment(file_id="lib3d", name=f"lib3d/{e['file']}", shot_id=f"lib3d:{cid}", src_start=st,
                   src_dur=round(dur_s, 3), hdr=False, bbox=[0.0, 0.0, 1.0, 1.0], locked=True, color=color,
                   shake=0.0)


def act3d(chosen: list[dict], i: int, t: float, clips: list, segments: list, screens: list, sfx: list, fps: int, unit: float) -> None:
    """Середина истории в 3D (planner/story: closers): «внутри» и щелчок — один кусок сцены на два бита. Куски стыкуются кадр в
    кадр, щелчок стоит в долю музыки, надписи — плоские, над чехлом."""
    ch, c, sg = chosen[i], clips[-1], segments[-1]
    b, e = ch["beat"], ch["lib3d"][1]
    if ch["act"] == "open_inside":
        nx = chosen[i + 1]
        hit = frames(t + ch["dur"] + float(e["shut"]) - nx["src_start"], fps)            # кадр ролика, на котором щелчок
        first = round(float(e["shut"]) * fps) - (hit - c["from"])
    elif not chosen[i - 1].get("act"):                     # «внутри» показали руки, в 3D — только закрытие (planner/scheme)
        first = round(float(e["shut"]) * fps) - (frames(t + float(e["shut"]) - ch["src_start"], fps) - c["from"])
    else:
        first = media.first_frame(segments[-2].src_start, fps) + clips[-2]["durationInFrames"]
    # чуть раньше кадра и чуть длиннее: нарезка берёт ровно эти кадры, ни один на стыке не пропал и не повторился
    sg.src_start = round((max(0, first) - 0.3) / fps, 4) if first > 0 else 0.0
    sg.src_dur = round((c["durationInFrames"] + 0.1) / fps, 4)
    c["act"] = True if i == 1 or chosen[i - 1].get("act") else "shut"      # shut — сцена только под щелчок: перед ней склейка
    if e.get("matte"):
        c["mask"] = e["matte"]
    click = (round(float(e["shut"]) * fps) - max(0, first)) / fps
    if ch["act"] == "close_click":
        c["shut"] = round(click, 3)
        sfx.append({"t": round(c["from"] / fps + click, 3), "kind": "magnet", "gain_db": -5})
    if b.get("on_screen"):
        at = frames(t + (ch.get("wait") or 0.0), fps)
        screens.append({"from": at, "durationInFrames": c["from"] + c["durationInFrames"] - at, "text": b["on_screen"], "eyebrow": None,
                        "animateIn": True, "role": b["role"], "shot": ch["shot"]["shot"]["id"], "layout": "L1", "anim": "reveal",
                        "beatFrames": round(unit * fps),
                        "top": next((s["top"] for s in screens if s.get("top") in story_mod.TOPS), 300)})   # одна высота с хуком


def to_frames(clips: list[dict], segments: list, fps: int) -> None:
    """Куски — в целых кадрах ролика. Склейка встаёт на ближайший кадр к доле, и место на ленте бывает на кадр длиннее куска
    в секундах: последний кадр показывали дважды. Куски одного дубля подряд — ещё и кадр в кадр: следующий начинается
    там, где кончился прошлый (закрытие стоит под щелчок — двигаем то, что до него)."""
    for k in range(len(clips) - 1, -1, -1):
        n, sg = clips[k]["durationInFrames"], segments[k]
        if k + 1 < len(clips) and clips[k + 1].get("same") and segments[k + 1].name == sg.name:
            x = round(segments[k + 1].src_start - n / fps, 4)
            if x >= 0 and abs(x - sg.src_start) <= 1.5 / fps:                     # дальше — пропуск действия, он нарочно
                sg.src_start = x
        sg.src_dur = max(sg.src_dur, round((n + 0.1) / fps, 4))


def grid_unit(beats: list | None, pace: str) -> tuple[float, float]:
    """→ (длина бита сценария, BPM трека)."""
    if beats and len(beats) > 4:
        ib = beat_step(beats)
        u = ib
        while u > 0.66:
            u /= 2
        while u < 0.38:
            u *= 2
        return u, 60.0 / ib
    bpm = PACES.get(pace, 104)
    return 60.0 / bpm, bpm


def validate(script: dict, unit: float, carded: bool = False) -> list[str]:
    """Ошибки сценария при такой длине доли. carded — вместо лупа будет карточка конца: его длина не важна (22.12:
    на треках от 128 BPM сценарий выбывал из-за «луп короче 0.5 с», хотя лупа в ролике нет)."""
    errs = unknown(script)
    # луп Apple (a_hard_stop_loop) проверяется как обычный луп — так же, как его собирает build()
    beats = [({**b, "role": "loop", **LOOP_ALIASES[b["role"]]} if b.get("role") in LOOP_ALIASES else b)
             for b in (script.get("beats") or [])]
    if not beats:
        return ["нет битов"]
    k = 1
    for b in beats:
        a_, b_ = b["beats"]
        if a_ != k or b_ < a_:
            errs.append(f"бит {b['n']}: доли {a_}–{b_}, ожидалось начало с {k}")
        k = b_ + 1
        if b["role"] not in BEATS:
            errs.append(f"бит {b['n']}: неизвестная роль «{b['role']}»")
        d = (b_ - a_ + 1) * unit
        txt = b.get("on_screen") or ""
        if txt and b["role"] != "loop":
            lay = b.get("layout") or (script.get("visual_pack") or {}).get("layout") or "L1"
            nl = screen_lines(txt, "L1" if (b is beats[0] and lay == "L5") else lay, script.get("type_px") if lay == "L1" else None)
            if nl > 2:                                   # обновление 01 §2: читаемость, а не счёт слов
                errs.append(f"бит {b['n']}: «{txt}» — {nl} строки на экране в {lay}, максимум 2 (сократить в сценарии)")
            if d + 1e-6 < reading_s(txt):
                errs.append(f"бит {b['n']}: «{txt}» читается {reading_s(txt):.2f} с, а бит {d:.2f} с — сократить текст")
        if d + 1e-6 < BEATS.get(b["role"], {}).get("min_s", 0.5) and not (
                carded and b is beats[-1] and b["role"] == "loop"):
            errs.append(f"бит {b['n']} ({b['role']}) короче {BEATS[b['role']]['min_s']} с")
    n = k - 1
    if n % 4 and not script.get("story"):                  # цепочка считает такты трека сама (planner/story.layouts)
        errs.append(f"{n} долей — не целое число тактов")
    total = n * unit
    if not DUR_S[0] <= total <= DUR_S[1]:
        errs.append(f"длина {total:.1f} с вне {DUR_S[0]:.0f}–{DUR_S[1]:.0f} с")
    elif script.get("max_s") and total > script["max_s"] + 1e-6:
        # формат дня (06.12): на медленном треке 16 долей = 10+ с, планы по 2.6 с и долгий луп — вяло
        errs.append(f"длина {total:.1f} с > {script['max_s']:.0f} с — медленный трек")
    hook = " / ".join(script["hook"]["text"]) if isinstance(script["hook"]["text"], list) else script["hook"]["text"]
    if (beats[0].get("on_screen") or "") != hook:
        errs.append("текст бита 1 ≠ хук (хук целиком на кадре 0)")
    if beats[-1]["role"] == "loop" and beats[-1].get("match_to", 1) != 1:
        errs.append("луп сводится только к биту 1")
    # владелец 04.12: «непонятно, что за продукт и для чего» — первые две надписи называют продукт
    kw = (brand().get("product") or {}).get("keyword", "condom case").split()[0].lower()      # «condom»
    first = " ".join((b.get("on_screen") or "") for b in beats[:2]).lower()
    # праздничный план (docs/xmas-2026.md 3.2): «condom case» на экране ИЛИ в описании TikTok
    said = ((script.get("captions") or {}).get("tiktok") or "").lower()
    if script.get("locked_text") and ("condom case" in said or "#condomcase" in said):
        pass
    elif script.get("type", "premium_product") in TYPES and kw not in first:
        errs.append(f"в первых двух надписях нет слова «{kw}» — зритель не поймёт, что это за продукт и зачем")
    return errs


PUSH_END = 1.04     # плавный наезд камеры за план (владелец 16.12: «слишком сильный зум», было 1.07)


def energize(clips: list[dict], three: list[dict], unit: float, fps: int, screens: list[dict] | None = None,
             boxes: list | None = None) -> None:
    """Энергичность без дёрганья (владелец 06.12: «больше энергичности» → «слишком дёрганное»): скачки-наезды
    и толчки кадра в такт убраны; вместо них — непрерывный плавный наезд камеры ×1.07 за каждый план (кадр всё
    время живой). Наезд не заводит чехол на надпись (меньше, если места нет). Не трогает луп (последний кадр =
    кадр 0) и медленный показ детали. Склейки — переходы zoom_blur / zoom_spin со звуком (build)."""
    for k, c in enumerate(clips):
        if c.get("role") == "loop" or c.get("freeze") or c.get("detailPull") or c.get("cutaway"):
            continue
        s0, s1 = c.get("pushIn") or [1.0, 1.0]
        E = PUSH_END
        if screens and boxes and k < len(boxes) and boxes[k] and not c.get("under"):
            E = min(E, _push_room({**c, "pushIn": [s0, s0]}, c["durationInFrames"] - 1, boxes[k], screens, 10.0))
        if s0 * E > s1:
            c["pushIn"] = [s0, round(s0 * E, 3)]


@lru_cache(maxsize=4096)
def _rows(text: str, size: int | None) -> int:
    """Сколько строк займёт обычная надпись — по настоящей ширине букв, как её ставит браузер: «Spot the difference.» —
    20 знаков, но одна строка, а счёт по 17 знаков отдавал ей две, и над краем монитора она не вставала (27.12)."""
    return max(1, screen_lines(text, "L1", size))


def _block(sc: dict) -> int:
    """Высота блока надписи, px (по числу строк раскладки)."""
    layout, own = sc.get("layout", "L1"), len(sc["text"].split(" / "))
    # крупный хук (planner/rows.hooks) уже разбит на строки, которые помещаются
    lines = (own if (sc.get("size") or 0) > rows.BIG else _rows(sc["text"], sc.get("size")) if layout == "L1"
             else max(1, own, math.ceil(len(sc["text"]) / (10 if layout == "L2" else 17))))
    line_h = {"L2": 190, "L3": 80, "L4": 96}.get(layout) or round(100 * (sc.get("size") or 92) / 92)
    return lines * line_h + (48 if layout == "L4" else 0)


def _push_room(c: dict, at: int, box: tuple[float, float], screens: list[dict], want: float) -> float:
    """Насколько можно наехать в кадре at, чтобы чехол не залез на надпись (зазор 30 px). Масштаб — от центра
    кадра: верх чехла выше центра уходит вверх, низ ниже центра — вниз."""
    s0, s1 = c.get("pushIn") or [1.0, 1.0]
    s = s0 + (s1 - s0) * at / max(1, c["durationInFrames"])
    off = c.get("offsetY", 0)
    top, bot = (y * 1920 - 960 for y in box)
    a = c["from"] + at
    J = want
    for sc in screens:
        if not sc.get("text") or not sc["from"] - 2 <= a < sc["from"] + sc["durationInFrames"]:
            continue
        t0 = sc.get("top", 300)
        t1 = t0 + _block(sc)
        if t0 < 960 + top * s + off and top < 0:          # надпись над чехлом: верх чехла не выше низа надписи
            J = min(J, (t1 + 30 - 960 - off) / (top * s))
        elif t0 > 960 + bot * s + off and bot > 0:        # надпись под чехлом
            J = min(J, (t0 - 30 - 960 - off) / (bot * s))
    return J


PLAIN_WORLDS = ("studio_paper", "gloves")   # ровный фон: кадр можно сдвинуть вниз, сверху — поле его цвета


def _place_text(sc: dict, shot: dict, clips: list[dict], clip_idx: int, world: str, box=None):
    """Текст не ложится на чехол (как в планировщике fix-03): сверху; не помещается — под чехлом;
    иначе кадр сдвигается вниз."""
    layout = sc.get("layout", "L1")
    top, bot = box or bbox(shot)
    if layout == "L5":                                    # «субтитры» — низ безопасной зоны
        sc["top"] = 1100 if bot * 1920 < 1080 else max(300, int(top * 1920) - 200)
        return
    block = _block(sc)
    base = 330 if layout == "L3" else 300
    need_top = (base + block + 30) / 1920 + 0.04
    sc["top"] = base
    if top >= need_top:
        return
    y_below = int(bot * 1920 + 40)
    if y_below + block <= 1248:
        sc["top"] = y_below
        clips[clip_idx]["noPunch"] = True               # наезд посреди плана растит чехол вниз — на надпись под ним
        return
    c = clips[clip_idx]
    shift_px, scale, room = 0.0, 1.0, False
    for _ in range(16):
        scale = 1 + 2 * shift_px / 1920 + 0.02
        room = 0.5 + (top - 0.5) * scale + shift_px / 1920 >= need_top
        if room or scale > 1.12:                          # 16.12: было 1.35 — «зум»
            break
        shift_px += 30
    fill = False
    # поле над сдвинутым кадром — только на ровном фоне (бумага, перчатки). Мир — у самого плана: у смешанного
    # ролика (праздники, MIX) мир сценария None, и сдвиг с полем не делался (ролик 20.12 x20a: «case, holds 2»
    # на краю открытого чехла). 22.12: мир плана — всегда главный: в ролике «дом» бывает план в перчатках
    world = ((shot.get("shot") or {}).get("vision") or {}).get("world") or world
    if not room and world in PLAIN_WORLDS:
        sh = min((need_top - top) * 1920, (0.97 - bot) * 1920)
        if sh > 40:
            scale, shift_px, fill, room = 1.0, sh, True, True
    if not room:
        # 22.12: места наезд не дал, а кадр оставался увеличенным на 14–19 % («слишком сильный зум»), чехол — под
        # надписью. Такой кадр не трогаем; где под надписью меньше чехла, туда её и ставим
        low = TEXT_LOW - block
        under = lambda t0: max(0.0, min(t0 + block, bot * 1920) - max(t0, top * 1920))   # noqa: E731
        sc["top"] = low if under(low) < 0.6 * under(base) else base
        return
    c["offsetY"] = round(shift_px)
    c["pushIn"] = [round(scale * c["pushIn"][0], 3), round(scale * c["pushIn"][1], 3)]
    c["roomFor"] = "text"
    if fill:
        c["fill"] = True


TEXT_GAP = 30               # зазор надпись ↔ чехол, px (как в _place_text и _push_room)
TEXT_LOW = 1248             # низ безопасной зоны для надписи (интерфейс платформ ниже)


CARD_H = 354                # карточка конца: логотип 126 + «The condom case» 10 + 54 + кнопка 22 + 86 + сайт 8 + 48 px (EndFrame.tsx)
CARD_K = (1.0, 0.82)        # размер карточки: обычный; меньше — если иначе она ложится на чехол
CARD_TOP = (270, 285)       # верх карточки: обычное место 285; ради чехла — выше, но не выше безопасной зоны (270)
STRONG_DROP = 2.5           # раскладка на сильные доли может уступить прежней по баллу кадров (повтор дубля стоит 6–8)
LIGHT_INK = "#F5F4F0"       # «ink» светлой надписи у сцен Blender (render3d/blender_scenes)
CARD_SLIDE_S = 0.6          # за сколько картинка съезжает вниз, освобождая верх (ровный фон)
CARD_NUDGE = 90             # на столько px картинка съезжает охотнее, чем карточка становится меньше
CARD_LOOKS = 8              # во стольких кадрах под карточкой смотрим, где чехол (settle_card)
CARD_HALF = 190             # половина ширины строк карточки под логотипом, px
CARD_WIDE = 290             # то же, когда в них стоят цена и доставка (end_card.price)
CARD_COVER = 0.003          # чехол закрыл больше этой доли карточки — брак (card_covered)


def text_room(text: str, box: tuple[float, float], world: str | None, layout: str = "L1") -> bool:
    """Надписи хватает места рядом с чехлом (box — доли кадра ролика) — как её ставит _place_text: над ним, под ним или
    со сдвигом кадра на ровном фоне."""
    top, bot = box
    block, base = _block({"text": text, "layout": layout}), 330 if layout == "L3" else 300
    need = (base + block + TEXT_GAP) / 1920 + 0.04
    if top >= need or int(bot * 1920 + 40) + block <= TEXT_LOW:
        return True
    return world in PLAIN_WORLDS and need - top <= 0.97 - bot


def win_box(s: dict, a: float, b: float) -> tuple[float, float]:
    """Верх и низ чехла в кадре ролика за кусок [a, b] исходника: путь, снятый глазами (qc/seen.span), нет его —
    рамка всего плана."""
    from qc import seen
    sp = seen.span(s["file"]["name"], a, b)
    if sp is None:
        return bbox(s)
    z, _, y0 = framing(s)
    return sp if z == 1.0 else (max(0.0, (sp[0] - y0) * z), min(1.0, (sp[1] - y0) * z))


def card_spot(top: float, bot: float, plain: bool = False) -> tuple[int, float, int] | None:
    """Место карточки конца — (верх в px, размер, сдвиг кадра вниз в px): логотип и сайт над чехлом (top, bot — px
    ролика), нет места — под ним; не встаёт обычная — чуть меньше; чехол на весь кадр, а фон ровный (plain) — картинка
    съезжает вниз; чуть-чуть съехать лучше, чем мельчить кнопку. None — места нет нигде."""
    shift = math.ceil(CARD_TOP[0] + CARD_H + TEXT_GAP - top)
    slid = (CARD_TOP[0], 1.0, shift) if plain and bot + shift <= 0.97 * 1920 else None
    for k in CARD_K:
        up = min(CARD_TOP[1], int(top - TEXT_GAP - CARD_H * k))
        if up >= CARD_TOP[0]:
            return up, k, 0
        low = max(CARD_TOP[1], int(bot) + TEXT_GAP)
        if low + CARD_H * k <= TEXT_LOW:
            return low, k, 0
        if slid and shift <= CARD_NUDGE:
            return slid
    return slid


def _set_card(ef: dict, c: dict, spot: tuple[int, float, int] | None, fps: int) -> None:
    """Поставить карточку. spot None (чехол на весь кадр) — обычное место, затемнение гуще; сдвиг — плавный, пока
    появляется логотип (ClipLayer.tsx: slide), поле сверху — цвета верхнего края кадра (make_videos.fill_colors)."""
    if c.pop("slide", None) and not c.get("offsetY"):
        c.pop("fill", None)
    ef["top"], ef["size"], shift = spot or (CARD_TOP[1], 1.0, 0)
    ef["deep"] = spot is None
    if shift:
        c["slide"] = {"at": max(0, ef["from"] - c["from"] - round(0.2 * fps)), "frames": round(CARD_SLIDE_S * fps),
                      "px": shift}
        c["fill"] = True


def drop_card(props: dict) -> None:
    """Карточка конца не нужна (у ролика своя финал-сцена с логотипом) — убрать вместе со сдвигом кадра под неё;
    надпись, которая уходила до карточки, снова стоит до конца плана (репетиция 22.12: режиссёру уходило «исчезает
    раньше конца плана», хотя на экране она была)."""
    ef = props.get("endFrame") or {}
    if ef.get("card") and props.get("clips"):
        for s in props.get("screens") or []:
            if s["from"] + s["durationInFrames"] == ef["from"]:
                s["durationInFrames"] += ef.get("durationInFrames") or 0
        c = props["clips"][-1]
        if c.pop("slide", None) and not c.get("offsetY"):
            c.pop("fill", None)
    props["endFrame"] = None


def on_screen(y: float, c: dict, sg) -> float:
    """Высота y (доля кадра исходника 9:16) → px ролика: кадрирование плана, худший наезд, запас на кроп
    стабилизации, сдвиг кадра."""
    z, _, y0 = sg.zoom or (1.0, 0.0, 0.0)
    z = max(1.0, z)
    y0 = y0 if z > 1.0 else 0.0
    scale = max(c.get("pushIn") or [1.0, 1.0]) * (1.04 if sg.stabilize else 1.0)
    return 960 + (((y - y0) * z) * 1920 - 960) * scale + float(c.get("offsetY") or 0)


def place_card(plan, sg, box) -> str | None:
    """Карточка конца — не на чехле (репетиция 22.12, Done/_xmas_TEST/44: логотип лёг на раскрытый чехол). box — верх и
    низ чехла в исходнике за секунды карточки. Места нет ни над, ни под чехлом — остаётся сверху, затемнение гуще."""
    ef, clips = plan.props.get("endFrame") or {}, plan.props.get("clips") or []
    if not box or not ef.get("card") or not clips:
        return None
    at = card_spot(*(on_screen(y, clips[-1], sg) for y in box), plain=(sg.world or "") in PLAIN_WORLDS)
    _set_card(ef, clips[-1], at, plan.props.get("fps") or 30)
    if at is None:
        return "карточка конца: над и под чехлом места нет — логотип поверх чехла, затемнение гуще"
    return "карточка конца под чехлом — сверху он" if at[0] > CARD_TOP[1] else None


def settle_card(props: dict, sg, read) -> str | None:
    """Карточка конца — по настоящему краю чехла: его место на кадрах нарезанного плана (пятно цвета) и камера, с
    которой план идёт в рендер. Рамка из разметки приблизительная, а наезд и проезд поднимают чехол к строкам (26.12,
    проба на 4 января: на 35 и ещё на 59 px — угол чехла закрыл «plaire.eu»). Только на ровном фоне: на улице пятно цвета
    ненадёжно, там место чехла снято глазами (qc/seen → place_card). read(клип, кадр) → кадр BGR."""
    from planner import visible
    from planner.motion import pose
    ef, clips, fps = props.get("endFrame") or {}, props.get("clips") or [], props.get("fps") or 30
    if not ef.get("card") or ef.get("fixed") or not clips or (sg.world or "") not in PLAIN_WORLDS:
        return None
    c = clips[-1]
    f0, last = max(0, ef["from"] - c["from"]), c["durationInFrames"] - 1
    look = sorted({round(f0 + (last - f0) * i / CARD_LOOKS) for i in range(CARD_LOOKS + 1)})
    got = []
    for f in look:
        box = visible.extent(visible.blob(read(c, f), sg.color))
        if box:
            k, off = pose(c, f, fps)
            got.append([960 + (y * 1920 - 960) * k + off for y in box])
    if len(got) < 0.6 * len(look):
        return f"чехол по кадрам не найден ({len(got)} из {len(look)}) — место прежнее"
    top, bot = min(y[0] for y in got), max(y[1] for y in got)
    _set_card(ef, c, card_spot(top, bot, plain=True), fps)
    px = (c.get("slide") or {}).get("px")
    return f"чехол по кадрам {top:.0f}–{bot:.0f} px, карточка {ef['top']}–{ef['top'] + CARD_H * ef['size']:.0f} px" \
        + (f", картинка съезжает на {px} px" if px else "") + (", места нет — затемнение гуще" if ef.get("deep") else "")


def card_covered(frames: list, ef: dict | None, color: str) -> list[str]:
    """Готовый файл: чехол не заходит на логотип, кнопку и сайт. frames — кадры последней секунды (BGR). На тринадцати
    роликах 26.12 сработало на одном — том самом, где угол чехла закрыл «plaire.eu» (12–34 % строки), у остальных ноль."""
    from planner import visible
    if not (ef or {}).get("card") or ef.get("deep") or color not in ("cognac", "black"):
        return []                                             # deep — места нет, кадр под карточкой нарочно притушен
    y0, y1, half = ef["top"], ef["top"] + CARD_H * ef["size"], (CARD_WIDE if ef.get("ship") else CARD_HALF) * ef["size"]
    most = 0.0
    for m in filter(lambda x: x is not None, (visible.blob(fr, color) for fr in frames)):
        h, w = m.shape[:2]
        most = max(most, float(m[int(y0 / 1920 * h):int(y1 / 1920 * h), int((540 - half) / 1080 * w):int((540 + half) / 1080 * w)].mean()))
    return [f"чехол заходит на карточку конца ({100 * most:.1f} % её места)"] if most > CARD_COVER else []


def on_case(sc: dict, at: float, box: tuple[float, float], c: dict) -> bool:
    """Надпись с верхом at (px) ляжет на чехол: box — верх и низ чехла в кадре ролика (0…1), c — клип (сдвиг, наезд)."""
    scale, off = max(c.get("pushIn") or [1.0, 1.0]), float(c.get("offsetY") or 0)
    top, bot = (960 + (y * 1920 - 960) * scale + off for y in box)
    return at < bot + TEXT_GAP and at + _block(sc) + TEXT_GAP > top


def level(placed: list[tuple[dict, tuple[float, float], dict]], wanted=()) -> bool:
    """Одна высота для всех надписей ролика (владелец 23.12: «пусть он будет на одной высоте») — вне истории, где её
    считает planner/story: первая из высот, на которой ни одна надпись не ложится на свой чехол. placed — [(надпись, верх и
    низ чехла в кадре, клип)], wanted — высоты, о которых просил режиссёр. Такой высоты нет — каждая стоит, где стояла."""
    from planner.story import TOPS
    for top in dict.fromkeys([*wanted, *TOPS, *sorted(s["top"] for s, *_ in placed)]):
        if all(top + _block(s) <= TEXT_LOW and not on_case(s, top, box, c) for s, box, c in placed):
            for s, *_ in placed:
                s["top"] = top
            return True
    return False


def clear_text(plan, k: int, sg, box) -> str | None:
    """Надпись не на чехле — по кадрам того отрезка, что попал в ролик (visible.case_box: 4 к/с, после сдвига
    «чехол в кадре»). _place_text ставит надпись по замеру всего дубля (5 кадров), а чехол в отрезке поворачивается
    и поднимается (ролик 20.12 x20a: угол открытого чехла касался «case, holds 2»). Чехол залезает на надпись →
    надпись под чехол, если там есть место; иначе на ровном фоне — кадр ниже, сверху поле его цвета; иначе —
    замечание в отчёт. → текст замечания или None."""
    if not box:
        return None
    p = plan.props
    clips = p.get("clips") or []
    if k >= len(clips):
        return None
    c = clips[k]
    if c.get("lib3d") or c.get("matteWanted") or c.get("role") in ("loop", "card") or c.get("level"):
        return None                                     # level — история: место надписи посчитано по пути чехла (planner/story)
    f0, f1 = c["from"], c["from"] + c["durationInFrames"]
    scs = [x for x in p.get("screens") or [] if f0 <= x["from"] < f1 and x.get("text") and not x.get("stage")
           and not x.get("behind") and x.get("layout") != "L5"]
    if not scs:
        return None
    out = []
    for sc in scs:
        off = float(c.get("offsetY") or 0)
        top_s, bot_s = on_screen(box[0], c, sg), on_screen(box[1], c, sg)
        t0 = int(sc.get("top") or 300)
        block = _block(sc)
        base = 330 if sc.get("layout") == "L3" else 300     # как в _place_text
        if t0 >= bot_s + TEXT_GAP or t0 + block + TEXT_GAP <= top_s:
            continue                                    # надпись над или под чехлом — с зазором
        low = t0 > (top_s + bot_s) / 2                  # надпись стоит ниже середины чехла
        if low and bot_s + TEXT_GAP + block <= TEXT_LOW:
            sc["top"] = int(round(bot_s + TEXT_GAP))    # низ чехла на неё залез — ниже, если влезает
            c["noPunch"] = True
            out.append(f"надпись «{sc['text'][:24]}» ниже — чехол в плане опускается")
            continue
        if t0 > base and base + block + TEXT_GAP <= top_s:
            # репетиция 22.12: режиссёр сдвинул «Shuts with a click» вниз, план сменился — легла на тиснение
            sc["top"] = base
            out.append(f"надпись «{sc['text'][:24]}» над чехлом — под ним места нет")
            continue
        if low:
            out.append(f"надпись «{sc['text'][:24]}» касается чехла (места под ним нет)")
            continue
        # надпись над чехлом, чехол поднимается в неё
        if bot_s + 40 + block <= TEXT_LOW:
            sc["top"] = int(round(bot_s + 40))
            c["noPunch"] = True                         # наезд посреди плана растит чехол вниз — на надпись
            out.append(f"надпись «{sc['text'][:24]}» под чехол — чехол в плане поднимается до неё")
            continue
        need = t0 + block + TEXT_GAP - top_s            # на сколько опустить кадр
        room = 0.97 * 1920 - bot_s                      # низ чехла остаётся в кадре
        if (sg.world or "") in PLAIN_WORLDS and need <= room:
            c["offsetY"] = int(round(off + need))
            c["fill"], c["roomFor"] = True, "text"
            out.append(f"кадр ниже на {int(round(need))} px (поле сверху) — чехол в плане поднимается до надписи "
                       f"«{sc['text'][:24]}»")
        else:
            out.append(f"надпись «{sc['text'][:24]}» касается чехла: чехол в плане поднимается, места нет")
    return "; ".join(out) or None


TEXT_X = (90, 990)            # ширина надписи раскладок L1–L3 (brand.safe_zone_9x16.side) — для доли под чехлом


def _text_behind(sc: dict, shot: dict, segm, clips: list[dict], c_before: dict, d: float, st: dict) -> None:
    """«Текст за чехлом» (движки качества, этап C §4.2): хук ставится так, что низ последней строки надписи
    заходит за верх чехла; маску чехла потом делает SAM 2.1 (render/matte.py). Подходит только крупный спокойный план
    хука ≤ 3 с без детального наезда. Обычная раскладка (текст не на чехле) сохраняется в fallback — если маска
    не получится, make_videos вернёт её (apply_fallback)."""
    lay = sc.get("layout", "L1")
    c = clips[-1]
    top, bot = bbox(shot)
    block = _block(sc)
    why = None
    if lay not in st.get("layouts", ("L1", "L2", "L3")):
        why = f"раскладка {lay}: мелкий шрифт за чехлом читается как обрезанный (QC 16.12)"
    elif d > st.get("max_s", 3.0):
        why = f"план хука {d:.1f} с > {st.get('max_s', 3.0):.0f} с"
    elif c_before.get("detailPull"):
        why = "наезд на деталь"
    elif bot - top < st.get("case_h_min", 0.22):
        why = f"чехол мелкий ({bot - top:.0%} высоты)"
    elif (getattr(segm, "shake", None) or 0) > st.get("shake_max", 0.006):
        why = "план трясётся"
    line_h = {"L2": 190, "L3": 84}.get(lay) or round(104 * (sc.get("size") or 92) / 92)      # высота строки как в MotionText (L1 92/104, L3 70/84)
    new_top = int(top * 1920 - block + 0.2 * line_h)    # за чехлом — только низ последней строки (~20 % её высоты)
    if not why and new_top < 260:
        why = "над чехлом нет места под надпись"
    if why:
        sc["behindSkip"] = why
        return
    c["fallback"] = {k: c.get(k) for k in ("offsetY", "pushIn", "roomFor", "fill")}
    sc["topFallback"] = sc["top"]
    for k in ("offsetY", "roomFor", "fill"):
        c.pop(k, None)
    c["pushIn"] = list(c_before["pushIn"])
    sc["top"], sc["behind"] = new_top, True
    # ширина последней строки — по ней меряем, насколько чехол заходит на буквы (render/matte.text_depth)
    last = sc["text"].split(" / ")[-1]
    # ширина ≈ 0.42 × высота строки на знак (замер по кадрам теста 16.12); L1 — от левого поля, L2/L3 — по центру
    width = min(TEXT_X[1] - TEXT_X[0], int(len(last) * 0.42 * line_h))
    x0 = TEXT_X[0] if lay == "L1" else 540 - width // 2
    sc["textRect"] = [x0, new_top, x0 + width, new_top + block, line_h]
    c["matteWanted"] = True
    if segm is not None:
        segm.locked = True                              # надпись поставлена по этому кадру — отрезок не сдвигаем


def apply_fallback(props: dict) -> None:
    """Маска не получилась: хук и луп — обычная раскладка (текст не на чехле), без «текста за чехлом»."""
    for sc in props.get("screens") or []:
        if sc.pop("behind", None):
            sc["top"] = sc.pop("topFallback", sc["top"])
            sc.pop("textRect", None)
    base = None
    for c in props.get("clips") or []:
        fb = c.pop("fallback", None)
        c.pop("matteWanted", None)
        c.pop("matte", None)
        if fb is None:
            continue
        for k, v in fb.items():
            if v is None:
                c.pop(k, None)
            else:
                c[k] = v
        base = base or c
    if base:
        for c in props.get("clips") or []:
            if c.get("role") == "loop" and c.pop("loopOfBehind", None):
                p0 = base["pushIn"][0]
                c["pushIn"] = [round(p0 * 1.04, 3), p0] if c.get("freeze") else [p0, p0]
                c.update(frame_of(base))


SNAP_F = 6                  # наезд на долю внутри дубля (planner/story), кадров
HOOK_REVEAL = {"type": "punch", "frames": 10, "reveal": True}           # отъезд на старте хука (ClipLayer: punch 1.12 → 1)
REVEAL_F, REVEAL_BY = (9, 20), 0.17                     # известен миг открытия — отъезд садится на него и сильнее


def reveal(opens: float | None, fps: int) -> dict:
    """Старт хука: камера отъезжает от чехла и встаёт ровно тогда, когда видно, что внутри (владелец 24.12: «давай добавим
    сильный хук вначале ролика»)."""
    return {**HOOK_REVEAL, "frames": min(REVEAL_F[1], max(REVEAL_F[0], round(opens * fps))), "by": REVEAL_BY} if opens else dict(HOOK_REVEAL)


def frame_of(c: dict) -> dict:
    """Кадрирование плана, которое луп повторяет за кадром 0: сдвиг под текст и поле цвета фона над ним
    (без поля сдвинутый план открывает чёрное сверху)."""
    return {k: c[k] for k in ("offsetY", "fill", "roomFor") if k in c}


CARD_S = (1.2, 2.2)          # карточка конца, с: меньше — не прочесть кнопку (она встаёт на 0.65 с); больше — затянуто
CARD_SHARE = 0.3             # и не больше 30 % ролика (проверка «финал» в make_videos)
CTA_AT = 0.2                 # кнопка с призывом — через столько после логотипа (EndFrame.tsx), с ней и мягкий «поп»


def card_units(script: dict, unit: float, spread: bool = False) -> tuple[dict, float]:
    """Луп (последний бит «loop») → доли последнему биту; карточка конца — хвост этого бита: сколько лупа было,
    но в пределах CARD_S и CARD_SHARE и так, чтобы надпись бита успевала читаться. → (сценарий, длина карточки, с;
    0 — места нет, ролик без карточки).
    spread — доли лупа по одной последним битам с конца (хук не трогаем): длинного дубля для последнего бита нет
    (тест 21.12: запасной studio3d_black — «нет кадра для бита 3 (open_inside)»)."""
    beats = [dict(b) for b in script["beats"]]
    units = lambda b: b["beats"][1] - b["beats"][0] + 1          # noqa: E731
    total = sum(units(b) for b in beats) * unit
    loop_s = 0.0
    if len(beats) > 2 and (beats[-1]["role"] == "loop" or beats[-1]["role"] in LOOP_ALIASES):
        lu = units(beats.pop())
        loop_s = lu * unit
        body = beats[1:] if spread else beats[-1:]
        for i in range(lu):
            b = body[-1 - (i % len(body))]
            b["beats"] = [b["beats"][0], b["beats"][1] + 1]
        k = 1
        for b in beats:
            u = units(b)
            b["beats"] = [k, k + u - 1]
            k += u
    last = beats[-1]
    txt = last.get("on_screen") or ""
    keep = max(BEATS.get(last["role"], {}).get("min_s", 0.5), reading_s(txt) if txt else 0.0)
    room = units(last) * unit - keep
    card_s = min(max(loop_s, CARD_S[0]), CARD_S[1], CARD_SHARE * total, room)
    card_s = round(card_s, 3) if card_s >= CARD_S[0] - 1e-6 else 0.0
    if card_s:
        # надпись бита видна только до карточки: утверждение надписи (щелчок, магнит) — в этом куске
        # (тест 21.12, _agents_TEST/9: щелчок магнита попал под логотип, когда надписи уже не было)
        last["card_s"] = card_s
    return {**script, "beats": beats}, card_s


def _arrange(ctx, script: dict, unit: float, bpm: float, mode: str, track) -> tuple:
    """Раскладка битов и подбор кадров без цепочки planner/story (праздничные ролики, locked_text, звук без музыки, база
    без дубля «открыли → закрыли»). → (сценарий, подбор, карточка с, замечания: стиль, 3D-перебивка; снятые надписи:
    без доказательства, лишние; сколько склеек сдвинуто на сильные доли)."""
    if not script.get("_xmas") and not script.get("locked_text"):
        script = block2_mod.fit_bars(script, unit)            # медленный или быстрый трек — на такт короче или длиннее
    # бриф 20.12, часть A4: длина планов к профилю референсов — только при style.enabled_bonus (иначе bias = None)
    sb_note = None
    sb = getattr(ctx, "style_bias", None)
    if sb and sb.get("avg_shot_s"):
        from planner import style_bias
        script, sb_note = style_bias.retime(script, unit, sb["avg_shot_s"], sb.get("shot_clamp", 0.3), validate)
    # Блок 1 (21.12): бит доказательства — хук открывает чехол, внутри видно ≥ 1 с в первые 3 с (planner/proof)
    gates = getattr(ctx, "gates", None)
    if gates and not script.get("_xmas"):
        from planner import proof as proof_mod

        def min_u(b):
            txt = (b.get("on_screen") or "") if b.get("role") != "loop" else ""
            need_s = max(BEATS.get(b["role"], {}).get("min_s", 0.5), reading_s(txt) if txt else 0.0)
            return max(1, math.ceil(need_s / unit - 1e-9))
        script, why_p = proof_mod.reshape(script, unit, ctx.shots, min_u,
                                          keep_loop=bool(getattr(ctx, "end_card", None)))
        if why_p and not gates.get("relaxed"):
            raise ScriptError("бит доказательства: " + why_p)
    carded = bool(getattr(ctx, "end_card", None)) and not script.get("_xmas") and not script.get("locked_text")
    errs = validate(script, unit, carded)
    if errs:
        raise ScriptError("; ".join(errs))
    # конец ролика (владелец 21.12 «Добавь конец»): луп убираем, его доли — последнему биту, а последние
    # 1.0–1.6 с этого бита — карточка поверх живого кадра (логотип + сайт, без наезда)
    card_s, script_nc = 0.0, None
    if carded:
        script_nc = script
        script, card_s = card_units(script, unit)
    # Блок 2 (21.12): хук + до 2 надписей, каждая ≥ 1.5 с; тексты слово в слово, лишние биты — без надписи.
    # До подбора кадров: снятая надпись-утверждение больше не требует своего куска дубля
    b2 = getattr(ctx, "block2", None)
    b2_dropped: list[str] = []

    def few(sc_: dict) -> dict:
        if not b2 or sc_.get("_xmas") or sc_.get("locked_text"):
            return sc_
        sc2, dr_ = block2_mod.few_texts(sc_, unit, b2["texts_max"], b2["text_min_s"])
        b2_dropped[:] = dr_
        return sc2
    script = few(script)
    colors = [script["color"]] if script.get("color") else ["black", "cognac"]
    if not script.get("color") and ctx.avoid_color in colors:
        colors.remove(ctx.avoid_color)
        colors.append(ctx.avoid_color)

    def unseen(cast_: dict) -> list[dict]:
        """Биты, где надпись утверждает то, чего в этом куске дубля не видно по кадрам (щелчок, магнит, «внутри»)."""
        if not gates or gates.get("relaxed"):
            return []
        return [ch for ch in cast_["chosen"] if ch["shot"]["shot"].get("inside") and any(
            not claims_mod.shot_ok(c_, ch["shot"]["shot"], ch["src_start"],
                                   ch["src_start"] + ch["dur"] - (ch["beat"].get("card_s") or 0.0))
            for c_ in claims_mod.of_beat(ch["beat"]))]

    cast = caster.cast(script, ctx.shots, ctx, unit, colors)
    if not cast["ok"] and script_nc is not None:
        # последний бит с долями лупа длинный — доли лупа по одной последним битам, карточка — сколько влезет
        sc_b, cs_b = card_units(script_nc, unit, spread=True)
        sc_b = few(sc_b)
        cast_b = caster.cast(sc_b, ctx.shots, ctx, unit, colors)
        if cast_b["ok"]:
            script, card_s, cast = sc_b, cs_b, cast_b
    # Блок 2: склейки — на сильные доли такта (ролик начинается на первой доле, Beat This!). Берём первую раскладку,
    # под которую кадры есть и они не хуже прежних; нет такой — как было
    snapped = 0
    if b2 and mode == "music" and track is not None and getattr(track, "grid", "") == "beat_this" \
            and not script.get("_xmas") and not script.get("locked_text"):
        for sc_s, n_ in block2_mod.strong_layouts(script, unit, 60.0 / bpm, CARD_S[0] if card_s else 0.0):
            with contextlib.redirect_stdout(io.StringIO()):              # пробные подборы в журнал не пишем
                cast_s = caster.cast(sc_s, ctx.shots, ctx, unit, colors)
            if cast_s["ok"] and not unseen(cast_s) and (
                    not cast["ok"] or cast_s["score"] >= cast["score"] - STRONG_DROP):
                script, cast, snapped = sc_s, cast_s, n_
                card_s = float(script["beats"][-1].get("card_s") or 0.0)
                break
    if not cast["ok"]:
        raise ScriptError("нет кадров: " + cast["why"])
    claims_off: list[str] = []
    if gates and not gates.get("relaxed"):
        # Блок 1 (тест 21.12, _agents_TEST/8): надпись про щелчок / магнит / «внутри» на куске дубля, где этого не
        # видно по кадрам, — до рендера, как и бит доказательства: другой трек (другие длины битов) или запасной
        # сценарий; «не публиковать» — только когда не вышло ничего
        bad_ = unseen(cast)
        if bad_ and card_s and script_nc is not None:
            # щелчок ушёл под карточку: доли лупа — нескольким последним битам, а не одному
            sc_b, cs_b = card_units(script_nc, unit, spread=True)
            sc_b = few(sc_b)
            cast_b = caster.cast(sc_b, ctx.shots, ctx, unit, colors)
            if cast_b["ok"] and not unseen(cast_b):
                script, card_s, cast, bad_, snapped = sc_b, cs_b, cast_b, [], 0
            else:
                few(script)                              # список снятых надписей — снова от выбранного сценария
        # хук без доказательства и тексты владельца (праздничные, locked_text) не режем — сценарий не подходит целиком
        if bad_ and (bad_[0] is cast["chosen"][0] or script.get("_xmas") or script.get("locked_text")
                     or script.get("bank")):             # без развязки шутки нет — другой трек или запасной сценарий
            raise ScriptError(f"надпись ↔ кадр: «{bad_[0]['beat'].get('on_screen')}» — "
                              f"{bad_[0]['shot']['file']['name']} — в этом куске дубля не видно")
        # 22.12: одна такая надпись выбрасывала весь сценарий агентов, и второй день подряд выходил шаблон.
        # Хук с доказательством на месте — снимаем только надпись, которую показать нечем
        for ch in bad_:
            claims_off.append(f"«{ch['beat'].get('on_screen')}» — {ch['shot']['file']['name']}")
            ch["beat"] = {k_: v_ for k_, v_ in ch["beat"].items() if k_ != "text_anim"} | {"on_screen": None}
        if bad_:
            off_ = {ch["beat"]["n"] for ch in bad_}
            script = {**script, "beats": [({**b_, "on_screen": None} if b_["n"] in off_ else b_)
                                          for b_ in script["beats"]]}
    # 3D-перебивка (planner/cutaway): короткая сцена Blender без надписи перед последним битом
    cut_note = None
    if mode == "music" and track is not None:
        from planner import cutaway
        script, cast, cut_note = cutaway.insert(script, cast, unit, bpm, ctx)
        have, room = sum(c["dur"] for c in cast["chosen"]), getattr(track, "room_s", None)
        if cast.get("loop"):
            have += (cast["loop"]["beats"][1] - cast["loop"]["beats"][0] + 1) * unit
        if room and have > room + 0.05:                       # короткий звук по кругу не играет (владелец 19.12)
            raise ScriptError(f"длина {have:.1f} с > {room:.1f} с музыки — короткий трек")
    return script, cast, card_s, sb_note, cut_note, claims_off, b2_dropped, snapped


def _tuned(ctx, script: dict, track, pace: str) -> tuple[tuple, float, float] | None:
    """Цепочка под музыку (planner/tune): по долям и ударам отбираем лучшие куски трека, по кадрам — из них. Трек дальше
    играет с выбранного. → (цепочка, шаг сетки, BPM); None — карты ударов нет или цепочка не собирается ни на чём."""
    ctx.story["tune"], sc = None, story_mod.shape(script)
    if sc is None:
        return None
    card, text_min, rated = bool(getattr(ctx, "end_card", None)), float((getattr(ctx, "block2", None) or {}).get("text_min_s") or 0.0), []
    real = story_mod.want_real(ctx, sc.get("color"))
    ready = tune.asked(track, ctx.tune)
    if not ready:
        raise ValueError(f"музыка не того характера: в треке нет куска {ctx.tune.get('only')}")
    for i, p in ready:
        t = tune.of(p, ctx.tune)
        unit, bpm = grid_unit(p.beats, pace)
        lay = story_mod.layouts(sc, unit, bpm, text_min, real, card, False, t, ctx.story.get("voice")) if t else []
        if lay:
            rated.append((-lay[0][0], i, p, t, unit, bpm))
    if not rated:
        return None
    best, why = None, None
    for _, _, p, t, unit, bpm in sorted(rated, key=lambda x: x[:2])[:tune.BEST]:
        ctx.story["tune"] = t
        try:
            told = story_mod.build(ctx, script, unit, bpm)
        except ValueError as e:
            why = why or e
            continue
        if told is None:
            break
        if p.room_s and story_mod.length(told[1]["chosen"]) > p.room_s + 0.05:
            continue
        if best is None or told[1]["score"] > best[0] + 1e-6:
            best = (told[1]["score"], told, unit, bpm, p, t)
    ctx.story["tune"] = best[-1] if best else None
    if best is None:
        if why:
            raise why
        return None
    tune.use(track, best[4])
    return best[1:4]


def build(ctx, script: dict, track=None, motion_on: bool = False) -> Plan:
    fps = ctx.fps
    script = numbers.script(script)                        # владелец 22.12: «Не надо цифры!» — числа словами
    if getattr(ctx, "block2", None):
        script = rows.script(script)                       # строки рвутся по смыслу, размер у надписей ролика один
    # луп Apple (a_hard_stop_loop) = обычный луп с резкой остановкой
    script = {**script, "beats": [({**b, "role": "loop", **LOOP_ALIASES[b["role"]]} if b.get("role") in LOOP_ALIASES else b)
                                  for b in (script.get("beats") or [])]}
    vp = script.get("visual_pack") or {}
    audio = script.get("audio") or {}
    mode = audio.get("mode") or vp.get("audio_mode") or "music"
    pace = vp.get("pace") or vp.get("pacing") or "medium"
    unit, bpm = grid_unit(track.beats if (track and mode == "music") else None, pace)
    told = None
    if getattr(ctx, "story", None) is not None and mode == "music" and track is not None \
            and getattr(ctx, "gates", None) and not ctx.gates.get("relaxed"):
        # владелец 22.12: «Надо придумать логическую цепочку видео… И видео должны тоже идти по логике» — один дубль по
        # порядку действия, в конце закрытый чехол с логотипом (planner/story)
        try:
            got_ = _tuned(ctx, script, track, pace) if getattr(ctx, "tune", None) else None
            told, unit, bpm = got_ or (story_mod.build(ctx, script, unit, bpm), unit, bpm)
        except ValueError as e:
            raise ScriptError(f"одна история: {e}") from None
    if told:
        script, cast, card_s, cut_note = told
        errs = validate(script, unit, True)
        if errs:
            raise ScriptError("; ".join(errs))
        have, room = story_mod.length(cast["chosen"]), getattr(track, "room_s", None)
        if room and have > room + 0.05:                       # короткий звук по кругу не играет (владелец 19.12)
            raise ScriptError(f"длина {have:.1f} с > {room:.1f} с музыки — короткий трек")
        vp, sb_note, claims_off, b2_dropped, snapped = script.get("visual_pack") or {}, None, [], [], 0
    else:
        script, cast, card_s, sb_note, cut_note, claims_off, b2_dropped, snapped = _arrange(ctx, script, unit, bpm, mode, track)
    card, b2 = getattr(ctx, "end_card", None), getattr(ctx, "block2", None)
    C, W = cast["color"], cast["world"]
    layout0 = vp.get("layout", "L1")
    anim = vp.get("text_anim", "reveal")
    if layout0 not in LAYOUTS or anim not in TEXT_ANIMS:
        raise ScriptError(f"неизвестная раскладка/анимация {layout0}/{anim}")
    calm = pace in ("slow", "medium")
    clips, segments, screens, sfx, chosen3, zone_notes, placed, asked = [], [], [], [], [], [], [], []
    t = 0.0
    for i, ch in enumerate(cast["chosen"]):
        b, s, d = ch["beat"], ch["shot"], ch["dur"]
        t += ch.get("lead") or 0.0                          # до чехла — кошелёк: его кадры встанут перед рендером (planner/problem)
        if ch.get("lib3d"):                                 # сцена Blender: чистые склейки, у клипа своя камера
            segments.append(story_mod.pack_segment(*ch["lib3d"], d, C, 60.0 / bpm) if ch.get("pack")
                            else lib3d_segment(*ch["lib3d"], d, C, 60.0 / bpm))
            clips[-1].pop("transitionOut", None)
            clips.append({"src": "", "from": frames(t, fps), "durationInFrames": frames(t + d, fps) - frames(t, fps),
                          "pushIn": [1.0, 1.0], "role": b["role"], "n": b["n"], "lib3d": ch["lib3d"][0],
                          "cutaway": True, **({"pack": True} if ch.get("pack") else {}),
                          "transitionIn": {"type": "cut", "frames": 0}})
            chosen3.append((s, b["role"], round(d / unit)))
            if ch.get("act"):
                act3d(cast["chosen"], i, t, clips, segments, screens, sfx, fps, unit)
                if script.get("type_px") and b.get("on_screen"):
                    screens[-1]["size"] = script["type_px"]
            if not (ch.get("act") and clips[-2].get("act")):  # второй бит сцены — тот же кусок дальше, склейки нет
                sfx.append({"t": round(max(0.0, t - 0.08), 2), "kind": "whoosh", "gain_db": -13,
                            "prefer": ("soft", "swish", "air", "slide")})
            t += d
            continue
        # владелец 04.12: «переходы профессиональнее, под TikTok» — в спокойном темпе вместо голой склейки
        # наезд сквозь склейку (zoom_blur); склейка по-прежнему на доле. Свайп (whip) с CameraMotionBlur
        # давал на склейке чёрную полосу со «ступеньками» (проверка 04.12) — не ставим.
        # Склейку, которую закрывает 3D-переход, planner/worlds.py потом заменит на cut.
        # 06.12: «переходы качественнее и энергичнее, с SFX» — радиальный смаз; у половины роликов с поворотом
        # (zoom_spin), выбор по id сценария — без случайности, у двух роликов дня обычно разные
        zstyle = vp.get("cut_style") or ("zoom_spin" if sum(map(ord, script["id"])) % 2 else "zoom_blur")
        # владелец 17.12 вечер: «больше MOTION» — склейки чередуются: наезд сквозь склейку ↔ рывок камеры вбок
        # (whip_blur, сторона чередуется), чтобы переходы не были одинаковыми
        if calm and i > 0 and i % 2 == 0 and not b.get("transition_in"):
            zstyle = "whip_blur"
        tin = b.get("transition_in") or (zstyle if calm else "punch")
        if i > 0 and clips[-1].get("cutaway"):
            tin = "cut"
        same = ch.get("join") == "take"                     # тот же дубль дальше (planner/story): место не меняется
        if same:
            tin = "cut"
        tr = None
        if i == 0 and not cast.get("loop") and not ch.get("preroll"):
            # владелец 17.12: хук — реальный кадр без 3D, и он не должен стоять. Первые кадры — отъезд камеры
            # 112 % → 100 % (быстро в начале, мягкая посадка): ролик стартует с движения. Без лупа — иначе шов
            # конец → кадр 0 прыгал бы по масштабу. Посадка за 0.33 с — к надписи кадр уже в покое
            tr = reveal(ch.get("opens"), fps) if not ch.get("lead") else {"type": "cut", "frames": 0}
        if i > 0:
            tr = {"cut_on_beat": {"type": "cut", "frames": 0}, "cut": {"type": "cut", "frames": 0},
                  "punch": {"type": "punch", "frames": 4}, "zoom": {"type": "zoom", "frames": 6},
                  "whip": {"type": "whip", "frames": 6},
                  "zoom_blur": {"type": "zoom_blur", "frames": 7},
                  "zoom_spin": {"type": "zoom_spin", "frames": 7},
                  "whip_blur": {"type": "whip_blur", "frames": 7, "dir": 1 if (i // 2) % 2 else -1}}.get(
                tin, {"type": "cut", "frames": 0})
        ov = tr["frames"] / fps if tr and tr["type"] in ("zoom", "whip") else 0.0
        segments.append(seg(s, max(s["shot"]["start"] + (0.0 if ch.get("frame") or ch.get("home") else caster.EDGE),
                                   ch["src_start"] - ov), d + ov))
        segments[-1].slow = ch.get("speed") or 1.0
        if (b.get("shot_need") or {}).get("align") or (b.get("shot_need") or {}).get("case_optional") \
                or (i == 0 and ch.get("preroll")) or ch.get("proof") or ch.get("claim_win") or ch.get("locked"):
            # посадка 3D / луп-разбег / план без чехла по сценарию / хук-доказательство (отрезок — по карте кадров) /
            # надпись про щелчок, магнит, «внутри» — кусок, где это видно по кадрам (Блок 1)
            segments[-1].locked = True
        push = {"punch_in": [1.0, 1.10], "static": [1.0, 1.0], "push_in": [1.0, 1.04],
                "pull_out": [1.06, 1.0]}.get(b.get("motion") or "push_in", [1.0, 1.04])
        clip = {"src": "", "from": frames(t - ov, fps), "durationInFrames": frames(t + d, fps) - frames(t - ov, fps),
                "pushIn": list(push), "role": b["role"], "n": b["n"], **({"opens": ch["opens"]} if ch.get("opens") else {})}
        if motion_on and BEATS[b["role"]].get("detail_pull"):
            # медленный показ на реальном кадре (§4.1): кроп на деталь 1.45× → весь чехол за план, кривая move
            clip["pushIn"], clip["detailPull"] = [1.45, 1.0], True
        if ch.get("frame"):
            # одна история: крупность и место надписи посчитаны вместе (planner/story.frame)
            k_in, off_, at_ = ch["frame"]
            clip["pushIn"] = [k_in, k_in]
            clip["level"] = True
            if ch.get("under"):                             # вопрос прочли — и его закрывает раскрытая створка
                clip["under"] = frames(ch["under"], fps)
            if off_:
                clip["offsetY"], clip["roomFor"] = off_, "text"
            if same:
                # склейка внутри дубля: кадр в долю наезжает (или отъезжает), место и действие те же
                p_ = cast["chosen"][i - 1]
                jump = ch["src_start"] - p_["src_start"] - p_["dur"] > story_mod.JUMP_S
                tr = {"type": "snap", "frames": SNAP_F, **({"jump": True} if jump else {})}
                clip["same"] = True
        if ch.get("pack"):
            clip["pack"] = True
        if tr:
            clip["transitionIn"] = tr
            if tr["type"] in ("zoom", "whip"):
                clips[-1]["transitionOut"] = tr
                if tr["type"] == "whip":                    # свайп — с настоящим размытием движения (§4.3)
                    clip["camera"] = {"motionBlur": 6}
                    clips[-1].setdefault("camera", {})["motionBlur"] = 6
            elif tr["type"] in ("zoom_blur", "zoom_spin", "whip_blur"):
                # разгон в наезд / рывок до склейки
                clips[-1]["transitionOut"] = {"type": tr["type"], "frames": 5,
                                              **({"dir": tr["dir"]} if "dir" in tr else {})}
        clips.append(clip)
        chosen3.append((s, b["role"], round(d / unit)))
        kind = SFX.get(b.get("sfx"), None) if "sfx" in b else BEATS[b["role"]]["sfx"]
        # владелец 04.12 (2): магнит — на закрытии; открытие/показ внутри — без звука (было «перебор SFX»)
        vs = s["shot"]["vision"]
        closing = b["role"] == "close_click" or vs.get("action") == "close" or (
            vs.get("start_state") in ("open", "closing") and vs.get("end_state") == "closed")
        # чехол закрывают в этом куске — слышно магнит, в каком бы бите это ни было (репетиция 22.12: под «Shuts with
        # a click» в бите feature щелчка не было вовсе); место — по карте кадров, не на глаз
        src0 = ch["src_start"]
        shut = next((x - src0 for x, how in claims_mod.moves(s["shot"], src0, src0 + d) or [] if how == "close"), None)
        if kind == "magnet" and not closing and shut is None:
            kind = None
        zcut = i > 0 and mode == "music" and tr is not None and tr["type"] in ("zoom_blur", "zoom_spin", "whip_blur")
        if zcut and kind == "whoosh":
            kind = None                                     # «вжух» склейки-наезда ниже заменяет «вжух» бита
        if kind:
            at = t + ((d * 0.55 if shut is None else shut) if kind == "magnet" else 0.0)
            sfx.append({"t": round(at, 2), "kind": kind, "gain_db": -5 if kind == "magnet" else -9,
                        "prefer": ("soft", "swish", "air", "slide") if kind == "whoosh" else None})
        if shut is not None and kind != "magnet":
            sfx.append({"t": round(t + shut, 2), "kind": "magnet", "gain_db": -5})
        if zcut or (i > 0 and mode == "music" and not kind and not same):
            if zcut:
                # наезд сквозь склейку: «вжух» разгоняется в склейку и мягкий низкий удар ровно на склейке
                # (06.12: «переходы энергичнее, с SFX»). 16.12: «SFX перегружен» — обязательный «вжух» только на
                # каждой второй склейке (на остальных — если есть место), удар — один на ролик (audio.mix.pick)
                nz = sum(1 for c_ in sfx if c_.get("zcut"))
                sfx.append({"t": round(max(0.0, t - 0.2), 2), "kind": "whoosh", "gain_db": -8, "force": nz % 2 == 0,
                            "zcut": True, "prefer": ("swoosh", "swhoosh", "sweep", "whoosh", "swish", "air")})
                if nz == 0:
                    sfx.append({"t": round(t, 2), "kind": "hit", "gain_db": -15, "force": True,
                                "prefer": ("808", "end hit", "hit", "impact")})
            else:
                sfx.append({"t": round(max(0.0, t - 0.08), 2), "kind": "whoosh", "gain_db": -13,
                            "prefer": ("soft", "swish", "air", "slide")})
        txt = b.get("on_screen")
        if txt:
            lay = b.get("layout") or layout0
            if i == 0 and lay == "L5":
                lay = "L1"                                  # «субтитры» не на хуке
            if b2:
                lay = "L1"                                  # Блок 2: одна раскладка, без плашек и «субтитров»
            t_in = t + (ch.get("wait") or 0.0) - (ch.get("lead") or 0.0)             # вопрос стоит и над кошельком
            screens.append({"from": frames(t_in, fps), "durationInFrames": frames(t + d, fps) - frames(t_in, fps),
                            "text": txt, "eyebrow": None, "animateIn": i > 0, "role": b["role"],
                            "shot": s["shot"]["id"], "layout": lay,
                            "anim": "none" if i == 0 else ("reveal" if b2 else (b.get("text_anim") or anim)),
                            "beatFrames": round(unit * fps),
                            **({"size": script["type_px"]} if script.get("type_px") and lay == "L1" else {})})
            if b.get("accent"):
                screens[-1]["stress"] = b["accent"]
            if ch.get("type") and lay == "L1":              # хук — самыми крупными буквами, каким хватило места
                screens[-1]["size"], screens[-1]["text"] = ch["type"]
            c_before = {**clips[-1], "pushIn": list(clips[-1]["pushIn"])}
            # чехол — там, где он в этом куске, пока видна надпись (до карточки конца)
            box_ = win_box(s, src0, src0 + d - (b.get("card_s") or 0.0))
            if ch.get("frame") and ch["frame"][2] is not None:
                screens[-1]["top"] = at_ = ch["frame"][2]
                # наезд — от края надписи, который смотрит на чехол: чехол от неё отъезжает, а не поднимается к ней
                clips[-1]["pivot"] = at_ + (_block(screens[-1]) if at_ in story_mod.TOPS else 0)
            else:
                _place_text(screens[-1], s, clips, len(clips) - 1, W, box_)
            # правка режиссёра (задание 17.12 §2.3, move_text): надпись бита — в указанную зону безопасной области
            zone = b.get("text_zone")
            if zone in ("top", "bottom") and ch.get("frame"):
                zone_notes.append(f"бит {b.get('n')}: место надписи посчитано вместе с крупностью кадра — просьба режиссёра не нужна")
            elif zone in ("top", "bottom"):
                want_ = 300 if zone == "top" else max(300, TEXT_LOW - _block(screens[-1]))
                if on_case(screens[-1], want_, box_, clips[-1]):
                    # репетиция 22.12 (Done/_agents_TEST/15): «bottom» режиссёра положил «Two stay flat inside» на чехол
                    zone_notes.append(f"бит {b.get('n')}: надпись не {'сверху' if zone == 'top' else 'снизу'} (просил режиссёр) "
                                      "— там чехол")
                else:
                    screens[-1]["top"] = want_
                    asked.append(want_)
            if i == 0 and getattr(ctx, "text_behind", None) and not ch.get("lead"):
                _text_behind(screens[-1], s, segments[-1], clips, c_before, d, ctx.text_behind)
            if not ch.get("frame") and not screens[-1].get("behind"):
                placed.append((screens[-1], box_, clips[-1]))
        t += d
    to_frames(clips, segments, fps)
    tuned = (getattr(ctx, "story", None) or {}).get("tune") if told else None
    if tuned:                                               # склейки — под характер музыки (planner/tune)
        tune.dress(clips, sfx, tuned["rules"], str(script.get("id") or ""))
    if b2 and placed:
        level(placed, asked)

    # луп: живой разбег дубля бита 1 прямо перед его кадром 0 (последний кадр ролика = первый)
    hard_stop = None
    loop = cast.get("loop")
    first = cast["chosen"][0]["shot"]
    if loop:
        ld = (loop["beats"][1] - loop["beats"][0] + 1) * unit
        pre = cast["chosen"][0]["preroll"]
        if pre >= ld - 1e-6:
            lp = seg(first, segments[0].src_start - ld, ld)
            lp.shot_id = first["shot"]["id"] + "#loop"
            segments.append(lp)
            clips.append({"src": "", "from": frames(t, fps), "durationInFrames": frames(t + ld, fps) - frames(t, fps),
                          "pushIn": list(clips[0]["pushIn"][:1] * 2), "preroll": True, "freeze": False, "holdStart": 0,
                          "transitionIn": {"type": "cut", "frames": 0}, "role": "loop", **frame_of(clips[0])})
        else:
            # дубль короткий: обратный ход первого плана, стоп-кадр кадра 0 (как в спокойном монтаже)
            segments[0].src_dur = round(max(segments[0].src_dur, ld + 0.05), 3)
            lp = seg(first, segments[0].src_start, ld)
            lp.shot_id, lp.reverse = first["shot"]["id"] + "#loop", True
            segments.append(lp)
            clips.append({"src": "", "from": frames(t, fps), "durationInFrames": frames(t + ld, fps) - frames(t, fps),
                          "pushIn": [round(clips[0]["pushIn"][0] * 1.04, 3), clips[0]["pushIn"][0]], "freeze": True,
                          "transitionIn": {"type": "cut", "frames": 0}, "role": "loop", **frame_of(clips[0])})
        if loop.get("hard_stop"):
            # резкая остановка (§4.3): жёсткая склейка, 0.3 с без SFX, музыка −6 дБ
            hard_stop = (round(t, 3), round(t + 0.3, 3))
            sfx = [c for c in sfx if not hard_stop[0] - 0.1 <= c["t"] <= hard_stop[1]]
        elif mode == "music":
            sfx.append({"t": round(max(0.0, t - 0.08), 2), "kind": "whoosh", "gain_db": -13,
                        "prefer": ("soft", "swish", "air", "slide")})
        if clips[0].get("matteWanted"):                    # луп повторяет кадр хука — маска и у него
            clips[-1]["matteWanted"], clips[-1]["loopOfBehind"] = True, True
        segments[0].locked = True                          # луп повторяет кадр 0 — первый отрезок не сдвигаем
        h = screens[0] if screens and screens[0]["from"] == 0 else None
        if h:
            screens.append({**h, "from": frames(t, fps), "durationInFrames": frames(t + ld, fps) - frames(t, fps),
                            "animateIn": ld >= 0.8, "anim": "reveal" if ld >= 0.8 else "none", "holdEnd": True,
                            "role": "loop"})
        chosen3.append((first, "loop", round(ld / unit)))
        t += ld
    total = round(t, 3)
    end_frame = None
    if card_s:
        f0 = frames(total - card_s, fps)
        sc_ = screens[-1] if screens else None
        if sc_ and sc_["from"] < f0 < sc_["from"] + sc_["durationInFrames"]:
            sc_["durationInFrames"] = f0 - sc_["from"]          # надпись последнего бита уходит до карточки
        end_frame = {"from": f0, "durationInFrames": frames(total, fps) - f0, "color": "white", "card": True,
                     "scrim": True, "eyebrow": "", "price": "", "shipping": "", "site": card.get("site") or "",
                     "logo": card.get("logo"), "logoAspect": card.get("aspect"), "what": card.get("what") or None, "cta": card.get("cta") or None,
                     **{k: card[k] for k in ("cost", "ship") if card.get(k)}}
        last_ = cast["chosen"][-1]
        end_ = last_["src_start"] + last_["dur"]
        if last_.get("lib3d"):
            # сцена Blender (planner/story): верх пустой нарочно, цвет логотипа — по замеру сцены (ink), тень не нужна
            end_frame.update(top=CARD_TOP[0], size=1.0, deep=False, scrim=False, fixed=True,
                             color="white" if last_["lib3d"][1].get("ink") == LIGHT_INK else "ink")
        else:
            c_, (y0_, y1_) = clips[-1], win_box(last_["shot"], end_ - card_s, end_)
            k_ = max(c_.get("pushIn") or [1.0, 1.0])
            _set_card(end_frame, c_, card_spot(*(960 + (y * 1920 - 960) * k_ + float(c_.get("offsetY") or 0)
                                                 for y in (y0_, y1_)),
                                               plain=v(last_["shot"]).get("world") in PLAIN_WORLDS), fps)
        # один мягкий «поп» — с кнопкой, а без неё с логотипом (склейки нет: под карточкой тот же план)
        sfx.append({"t": round(f0 / fps + (CTA_AT if end_frame["cta"] else 0.0), 2), "kind": "pop", "gain_db": -12, "force": True,
                    "card": True})

    # 3D-переход из визуального пакета (или без него); не встал — обычная склейка, причина в отчёт
    three, trans_used, notes = [], None, ([sb_note] if sb_note else []) + zone_notes + ([cut_note] if cut_note else [])
    if claims_off:
        notes.append("надпись ↔ кадр: снята, в базе нет куска, где это видно, — " + "; ".join(claims_off))
    if b2_dropped:
        notes.append("Блок 2: без надписи (лишние или короче 1.5 с) — " + "; ".join(f"«{x}»" for x in b2_dropped))
    if b2 and mode == "music" and track is not None and getattr(track, "grid", "") == "beat_this":
        on_, all_ = block2_mod.strong_share([c["from"] / fps for c in clips[1:]], track.beats, track.downbeats)
        notes.append(f"Блок 2: склеек на сильных долях {on_} из {all_} (Beat This!; сдвинуто {snapped})")
    kind3 = vp.get("transition_3d")
    model = ctx.models.get(C)
    if kind3 and kind3 not in TRANS3D:
        notes.append(f"3D-переход {kind3} ещё не реализован — склейка")
    elif kind3 and not model:
        notes.append(f"нет 3D-модели цвета {C} — склейка")
    elif kind3:
        roles = [c["role"] for c in clips]
        # 3D-бит (hero reveal / линия света) уже занимает свой план — переход не ставим на его склейки
        is3d = [bool(BEATS.get(r_, {}).get("three")) and bool(script.get("allow_3d_beats")) for r_ in roles]
        after3d = [is3d[k_] or (k_ > 0 and is3d[k_ - 1]) for k_ in range(len(roles))]
        # хук-доказательство: 3D-переход не садится на его склейку (полёт закрыл бы «внутри видно»)
        ctx.proof_hook = bool(cast["chosen"] and cast["chosen"][0].get("proof"))
        tl = _transition(kind3, ctx, chosen3, clips, roles, after3d, [], screens, unit, fps, model, C)
        why_ab = dict(getattr(ctx, "trans3d_why", None) or {})
        if not tl and getattr(ctx, "trans3d_last", False) and TRANS3D[kind3]["poses"] == "AB":
            # владелец 16.12 «добавь 3D»: на последнем подборе кадров склейки «закрыт → закрыт» так и нет —
            # «падение сверху» (нужен только закрытый чехол в плане B) вместо ролика без 3D
            tl = _transition("t_drop_in", ctx, chosen3, clips, roles, after3d, [], screens, unit, fps,
                             model, C)
            if tl:
                notes.append(f"3D-переход {kind3}: нет склейки «закрыт → закрыт» — взят t_drop_in")
                kind3 = "t_drop_in"
        if tl:
            three.append(tl)
            trans_used = kind3
            # звук перехода (владелец 04.12 (2)): «вжух» на перелёте (тихий разгон + основной перед склейкой) и
            # магнитный щелчок, когда чехол встаёт в позу B; прочие звуки внутри перехода убираем
            f0, f1 = tl["from"] / fps, (tl["from"] + tl["durationInFrames"]) / fps
            cut_t = clips[tl["clipB"]]["from"] / fps
            sfx[:] = [x for x in sfx if not (f0 - 0.3 <= x["t"] <= f1 + 0.3)]
            sfx += [{"t": round(f0 + 0.03, 2), "kind": "whoosh", "gain_db": -12, "force": True, "t3d": True,
                     "prefer": ("soft", "air")},
                    {"t": round(max(f0, cut_t - 0.15), 2), "kind": "whoosh", "gain_db": -5, "force": True, "t3d": True,
                     "prefer": ("swoosh", "swhoosh", "swish", "sweep")},
                    {"t": round(f1 - 0.03, 2), "kind": "magnet", "gain_db": -6, "force": True, "t3d": True}]
            # надпись плана B садится вместе с чехлом (planner/motion: landOn — кадр, где 3D уже в позе B)
            land_f = tl["from"] + tl["durationInFrames"] - 1 - tl.get("fade", 0)
            # надпись плана A уходит вместе со взлётом чехла (первые 40 % перехода, до вспышки) — хуку хватает
            # времени на чтение и на быстром треке (06.12: «время чтения ❌» у хука 1.53 с при норме 1.55)
            a_end = tl["from"] + max(tl.get("fade", 0), round(0.4 * tl["durationInFrames"]))
            # t_drop_in: склейка уже на tl.from + fade — надпись A кончается на ней, а не висит над планом B
            # (16.12 x18a: «исчезает раньше конца плана» — надпись A тянулась на 6 кадров в план B)
            for sc in screens if kind3 != "t_drop_in" else []:
                if sc["from"] + sc["durationInFrames"] == tl["from"] + tl.get("fade", 0) and sc["from"] < tl["from"]:
                    sc["durationInFrames"] = a_end - sc["from"]
            for sc in screens:
                if sc["from"] == tl["from"] + tl["durationInFrames"] - tl.get("fade", 0) and sc.get("text"):
                    sc["landOn"] = land_f
            if kind3 == "t_push_through":                 # влёт в кожу — приземления нет, магнит не к месту
                sfx[:] = [x for x in sfx if not (x.get("force") and x["kind"] == "magnet")]
        else:
            why_d = getattr(ctx, "trans3d_why", None) or {}
            fmt = lambda w: ", ".join(f"{k} — {n}" for k, n in w.items()) or "склеек нет"   # noqa: E731
            notes.append(f"3D-переход {kind3} не встал: нет склейки, где чехол закрыт в конце A и начале B"
                         f" ({fmt(why_ab)})" + (f"; запасной t_drop_in тоже ({fmt(why_d)})"
                                                 if getattr(ctx, "trans3d_last", False) else ""))
    if vp.get("energy", True):
        boxes = [bbox(x) for x, _, _ in chosen3]
        if told:                                            # чехол — там, где он в этом куске, пока видна надпись
            boxes = [None if ch.get("lib3d") else
                     win_box(ch["shot"], ch["src_start"] + (ch.get("wait") or 0.0), ch["src_start"] + ch["dur"])
                     for ch in cast["chosen"]]
        energize(clips, three, unit, fps, screens, boxes)
    mstyle = vp.get("motion_style") or ("apple" if script.get("type") == "premium_product" else "native")
    # 3D-биты Apple (§5): hero reveal / линия света поверх реального плана того же бита (нет модели — виден план)
    for k, c in enumerate(clips):
        sc3 = BEATS.get(c.get("role"), {}).get("three")
        if not sc3 or not motion_on or mstyle != "apple":
            continue                                       # свет «край → заполнение» — приём apple, native на реальном плане
        if getattr(ctx, "hybrid_on", False):
            # гибрид: 3D — сцены хука и финала и одна вставка; остальные биты — реальные кадры (владелец 16.12:
            # «середина — реальные кадры и 3D-вставки»; тест x16a: 3D-бит + вставка оставили 1 реальный план из 5)
            notes.append(f"3D-бит {c['role']}: гибрид — реальный план (3D в сценах гибрида)")
        elif getattr(ctx, "trans3d_only", False) and not script.get("allow_3d_beats"):
            # владелец 30.11 и 03.12: 3D-модель только в переходах — бит идёт на реальном плане
            notes.append(f"3D-бит {c['role']}: 3D только в переходах (config edit.three_d) — на реальном плане")
        elif k == 0:
            notes.append(f"3D-бит {c['role']} не первым: первый кадр organic — реальный")
        elif not model:
            notes.append(f"нет 3D-модели цвета {C} — бит {c['role']} на реальном плане")
        elif k < len(segments) and (lp := lib3d_pick(
                getattr(ctx, "lib3d", None) or {}, sc3, C, segments[k].src_dur, script.get("id", ""),
                text=" ".join(str(sc.get("text") or "") for sc in screens if sc["from"] == c["from"]),
                hint=str(script.get("shot_hint") or ""))):
            # фотореалистичный план из Blender вместо Three.js поверх реального (свет, тени, фактура кожи)
            cid, e3 = lp
            segments[k] = lib3d_segment(cid, e3, segments[k].src_dur, C)
            for key_ in ("offsetY", "zoom"):
                c.pop(key_, None)
            c["lib3d"] = cid
            notes.append(f"3D-бит {c['role']}: Blender «{cid}»")
        else:
            three.append({"type": sc3, "model": model, "tune": ctx.tunes.get(C) if hasattr(ctx, "tunes") else None,
                          "from": c["from"], "durationInFrames": c["durationInFrames"], "fade": 0})
            # склейка на долю без кросс-фейда: под 3D лежит другой дубль — 3 кадра растворения его «мигают»
            if sc3 == "hero_reveal":
                # пружина smooth без перелёта: 75 % отъезда ≈ 0.43 длительности — до этого надписи нет
                for sc in screens:
                    if sc["from"] == c["from"]:
                        sc["enterAfter"] = round(0.43 * c["durationInFrames"])

    # Блок 4: слоумо ×2 одного бита с действием — после 3D: не под 3D-слоем и не Blender-план (render/slowmo: 60 fps — настоящие кадры, иначе RIFE)
    sm = getattr(ctx, "slowmo", None)
    if sm and not script.get("_xmas") and not told:       # в цепочке куски дубля посчитаны до кадра
        k_sl, what_sl = slow_pick(cast, clips, three, sm["speed"])
        if k_sl is not None:
            segments[k_sl].slow = sm["speed"]
            notes.append(f"Блок 4: слоумо ×{1 / sm['speed']:.0f} — {what_sl}")

    for sc in screens:                                     # цвет текста по зоне текста плана; уточнит make_videos
        sh = next(x for x, _, _ in chosen3 if x["shot"]["id"] == sc["shot"])
        lum = sh["shot"]["metrics"].get("text_luma") or sh["shot"]["metrics"].get("luma_top") or 0.5
        sc["color"] = "ink" if lum > 0.55 else "white"
        sc["plate"] = sc.get("layout") == "L4"
        if any(l["from"] == sc["from"] and l["type"] in ("hero_reveal", "light_line") for l in three):
            sc["color"] = "ink"                            # Apple-3D: светлый фон бумага → камень

    # Apple-style motion текста (docs/apple-motion.md): только при включённом флаге или в тесте
    text_motion = []
    if motion_on and screens:
        from planner import motion as motion_mod
        text_motion = motion_mod.assign(screens, mstyle, unit, fps, ctx.rng, script.get("beats"),
                                        avoid=getattr(ctx, "avoid_motion", None), uniform=bool(b2))

    plan = Plan("script", "premium", {
        "template": "script", "style": "premium", "fps": fps, "durationInFrames": frames(total, fps),
        "clips": clips, "screens": screens, "textColor": "white", "endFrame": end_frame, "threeD": three,
        "textAnim": "reveal", "textMode": "script"}, segments, sfx,
        f"{script['id']}:hook", total, C, first["shot"]["id"])
    plan.purpose = script.get("purpose", "organic")
    plan.bpm = round(bpm, 1)
    plan.unit = unit                                       # длина доли сетки, с (посадки motion)
    plan.script = script
    plan.audio_mode = mode
    plan.text_ids = []
    plan.world = W
    plan.notes = notes
    plan.block2 = bool(b2)                                 # Блок 2: мало текста, одна система шрифта, SFX на событиях
    plan.motion_style = mstyle if motion_on else None
    plan.duck = [hard_stop] if hard_stop else None
    plan.text_motion = text_motion
    plan.signature = "|".join(["script", script["id"]] + [f"{sg.shot_id}@{sg.src_start:.1f}" for sg in segments])
    plan.uses3d = bool(three)
    plan.three = {"transition": trans_used, "segment": [l["type"] for l in three if l["type"] in ("hero_reveal", "light_line")] or None, "model": C,
                  "share": round(sum(l["durationInFrames"] for l in three) / fps / max(total, 0.1), 2),
                  "transitions": len(three), "endcard": None}
    guests = {ch["shot"]["shot"]["id"] for ch in cast["chosen"] if ch.get("guest")}
    plan.shots = [{"shot": s["shot"]["id"], "file": s["file"]["name"], "role": r, "world": v(s).get("world"),
                   "guest": s["shot"]["id"] in guests,
                   "hands": v(s).get("hands"), "color": v(s)["color"], "inside": bool(v(s).get("shows_inside")),
                   "both": bool(v(s).get("both_colors_in_frame")), "dur": round(nb * unit, 3), "three": None}
                  for s, r, nb in chosen3]
    plan.cast = [{"n": ch["beat"]["n"], "role": ch["beat"]["role"], "need": ch["need"], "shot": ch["shot"]["shot"]["id"],
                  "file": ch["shot"]["file"]["name"], "in": ch["src_start"], "out": round(ch["src_start"] + ch["dur"], 3),
                  "fresh_overlap": ch["fresh_overlap"], "size": bool(v(ch["shot"]).get("shows_size"))}
                 for ch in cast["chosen"]]
    plan.missing = []
    if op := cast["chosen"][0].get("opener") if told else None:
        plan.opener = {"id": op["id"], "s": op["s"], "frame": op["frame"], "mark": op["mark"], "segment": seg(op["shot"], op["at"], op["s"])}
    plan.checks = checks(plan, unit)
    if tuned:
        plan.tuned = tuned
        plan.extra = tune.extra(cast["chosen"], clips, tuned, fps, 60.0 / bpm, cast.get("shut"))
    return plan


SLOW_MIN_S = 1.2           # бит короче — середина куска (0.6 с) слишком коротка для действия


def slow_pick(cast: dict, clips: list[dict], three: list[dict], speed: float) -> tuple[int | None, str]:
    """Блок 4: какой бит идёт слоумо — один, с действием: надпись про щелчок / магнит (кадры это показывают),
    закрытие, открытие. Не хук (окно доказательства), не посадка 3D, не бит с карточкой, не под 3D-слоем.
    Середина куска (кусок × speed) должна показывать утверждение надписи по карте кадров. → (индекс, описание)."""
    best = None
    for k, ch in enumerate(cast["chosen"]):
        b, s_ = ch["beat"], ch["shot"]
        if k == 0 or k >= len(clips) or ch.get("proof") or ch.get("preroll") or b.get("card_s") \
                or (b.get("shot_need") or {}).get("align") or ch["dur"] < SLOW_MIN_S - 1e-6:
            continue
        c = clips[k]
        c0, c1 = c["from"], c["from"] + c["durationInFrames"]
        if c.get("lib3d") or any(l["from"] < c1 and l["from"] + l["durationInFrames"] > c0 for l in three):
            continue
        txt = b.get("on_screen") or ""
        cl = claims_mod.claims(txt)
        vs = s_["shot"].get("vision") or {}
        if any(x in ("click", "shut", "magnet") for x in cl):
            rank = 0
        elif b["role"] == "close_click" or vs.get("action") == "close":
            rank = 1
        elif vs.get("action") == "open":
            rank = 2
        else:
            continue
        part = ch["dur"] * speed
        a = ch["src_start"] + (ch["dur"] - part) / 2
        if s_["shot"].get("inside") and any(x in claims_mod.BY_FRAMES and not claims_mod.shot_ok(
                x, s_["shot"], a, a + part) for x in cl):
            continue                                        # в середине куска щелчка не видно — без слоумо
        key = (rank, -ch["dur"], k)
        if best is None or key < best[0]:
            best = (key, k, f"бит {k + 1} «{txt or b['role']}»")
    return (best[1], best[2]) if best else (None, "")


def checks(plan: Plan, unit: float) -> dict:
    fps = plan.props["fps"]
    shots = [x for x in plan.shots if x["role"] != "loop"]
    # Блок 1: хук-доказательство (чехол открывается, внутри видно) берётся из любого мира — смена места после
    # него задумана (владелец 19.12: можно мешать уличные и студийные); единство мира — по остальным битам
    if (getattr(plan, "script", None) or {}).get("proof") == "hook" and len(shots) > 2:
        shots = shots[1:]
    # план из другого места, потому что в мире сценария нужного действия нет (agents/caster: guest), — задуман: место и
    # руки сверяем по остальным битам; остальных нет — ролик по сути смешанный (владелец 16.12: «можешь мешать»)
    own = [x for x in shots if not x.get("guest")]
    total = sum(x["dur"] for x in plan.shots if x in (own or shots) or x["role"] == "loop") or 1
    worlds = [x["world"] for x in own or shots]
    main = max(set(worlds), key=worlds.count)
    # a_match_cut_pair по замыслу переносит чехол в другой мир — это не нарушение единства мира
    share = sum(x["dur"] for x in plan.shots if (x in (own or shots) or x["role"] == "loop")
                and (x["world"] == main or x["role"] == "a_match_cut_pair")) / total
    hands = [x["hands"] for x in own if x["hands"] in ("bare", "gloves")]
    colors = [x["color"] for x in shots if x["color"] in ("black", "cognac")]
    # у свайпа/наезда с перекрытием склейка — в конце перекрытия (план B начат раньше на frames)
    cuts = [c["from"] + ((c.get("transitionIn") or {}).get("frames", 0)
                         if (c.get("transitionIn") or {}).get("type") in ("zoom", "whip") else 0)
            for c in plan.props["clips"][1:]]
    on_grid = all(abs(f / fps / unit - round(f / fps / unit)) * unit * fps <= 1.01 for f in cuts)
    reading = all(sc["durationInFrames"] / fps + 1e-6 >= reading_s(sc["text"]) or sc.get("role") == "loop"
                  for sc in plan.props["screens"])
    mixed = bool((getattr(plan, "script", None) or {}).get("mix")) or not own    # 16.12: смесь миров — намеренно
    return {"world": main, "world_share": round(share, 2), "mixed": mixed,
            "world_consistency": mixed or (share >= 0.75 - 1e-3 and sum(1 for a, b in zip(worlds, worlds[1:]) if a != b) <= 1),
            "hands_consistency": mixed or sum(1 for a, b in zip(hands, hands[1:]) if a != b) <= 1,
            "color_consistency": bool((getattr(plan, "script", None) or {}).get("mix")) or len(set(colors)) <= 1,
            "reading_time_ok": reading, "cuts_on_beats": on_grid, "whole_bars": True,
            "first_cut_s": round(cuts[0] / fps, 2) if cuts else None,
            "max_shot_s": round(max(x["dur"] for x in shots), 2),
            "price_on_screen": False, "3d_share": plan.three["share"],
            "3d_share_ok": plan.three["share"] <= 0.3 + 1e-6}
