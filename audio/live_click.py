"""Щелчок магнита на каждом закрытии чехла — настоящий, вовремя и громче музыки.

Владелец 22.12: «при каждом закрытии чехла — щелчок, и слегка громче: иногда его перебивает музыка».
• Звук вырезается при запуске из ролика владельца, где чехол закрывают (config.json → real_click), под ним — вес
  створки (audio.physics.snap); в репозиторий и в папку SFX ничего не пишем.
• Где щёлкать (place): каждое закрытие, которое видит зритель, — по карте кадров, снятой глазами (qc/seen), у новых
  дублей — по карте плана (qc/inside); точный миг — по звуку самого дубля. Закрытия нет — щелчка нет (22.12: магнит
  звучал бы на раскрытом чехле). Такой щелчок (`shut`) не выбрасывают ни лимит звуков, ни соседний «вжух».
• Насколько громко (over_music): по самой музыке в этот миг. Треки владельца отличаются по громкости на 13 дБ, а щелчок
  стоял на одном уровне: на тихом треке — на 7 дБ громче музыки, на громких — на 3–7 дБ тише неё (замер 22.12).
• Так же — от музыки — и главный удар 3D-сцены (audio/scene_sound, `accent`): он стоит ровно на бите, и трек его глушил.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from audio import physics

NAME = "real_magnet_click.wav"
GAIN = -7.0                                               # дБ: ролик без музыки; с музыкой громкость считает over_music
DENSER = 6.0                                              # дБ: звук стал плотнее — приземления 3D остаются как были
MOVE = 2                                                  # кадров створка ещё движется в кадре до щелчка
TWICE = 0.3                                               # с: чужой «click» ближе — то же событие, лишний
# громче музыки: полоса, где живёт сам щелчок и где его перекрывают тарелки и хлопки; окно 30 мс
BAND, WIN, NEAR_S = (2000, 9000), 0.03, 0.6
OVER_HIT, OVER_NOW = 3.0, 10.0                            # дБ над самым громким ударом рядом / над музыкой в этот миг
DIP_DB, DIP_HOLD, DIP_REL = 5.0, 0.045, 0.040             # музыка уступает щелчку на ~0,1 с — «волны» не слышно
WAS, UNDER = -28.0, 13.0                                  # дБ: не тише прежнего уровня и громкости музыки − 13
PEAK_MAX = 6.0                                            # дБFS: пик, на который хватило бы громкости; выше — не просим
PEAK = -5.5                                               # дБFS: пик щелчка в готовом ролике. Выше потолка его прижал бы
#                                                           ограничитель, весь щелчок сразу (превью на 30.12: вместо +3 дБ — 0)
LOW_HZ = 600                                              # ниже — вес створки: телефон его почти не играет
TAP_BAND, TAP_PEAK, TAP_UNDER = (400, 5000), 1.0, 14.0    # стук кожи: полоса, пик до лимитера, не тише музыки − 14 дБ
ROOM_MAX = 8.0                                               # на сколько дБ удар сцены уступает место под потолком (под голосом)
HOP = 48                                                  # 1 мс
FLOOR = 10.0                                              # щелчок громче обычного фона плана во столько раз
SECOND = 1.6                                              # и громче любого другого резкого звука плана
EDGE = 0.10                                               # с, ближе к краям плана не ищем: удар склейки, начало записи
NEAR = 0.40                                               # с, вокруг известного момента закрытия ищем его звук


def find(path: Path, a: float, b: float) -> float | None:
    """Момент щелчка в звуке видео между секундами a и b. None — тишина, музыка, голос или щелчков несколько."""
    x = physics.load(path)
    if x is None:
        return None
    m = x[int(max(a, 0) * physics.SR):int(b * physics.SR)].mean(1)
    if len(m) < int(0.4 * physics.SR):
        return None
    hi = physics._band(m, 1500, 12000)
    e = np.sqrt((hi[:len(hi) // HOP * HOP].reshape(-1, HOP) ** 2).mean(1))
    edge = int(EDGE * 1000)
    w = e[edge:len(e) - edge]
    if len(w) < 100 or w.max() < 1e-4:
        return None
    k = int(w.argmax())
    rest = np.concatenate([w[:max(k - 90, 0)], w[k + 90:]])
    if w[k] < FLOOR * np.median(w) or (len(rest) and w[k] < SECOND * rest.max()):
        return None
    # начало удара — первая миллисекунда, где звук уже в половину пика
    while k > 0 and w[k - 1] > 0.5 * w[k]:
        k -= 1
    return round(max(a, 0) + (k + edge) / 1000, 3)


def loud(path: Path, t: float) -> float:
    """Громкость резкого звука у секунды t в той же полосе, что и find: пик по миллисекундам. Нет звука — 0."""
    x = physics.load(path)
    if x is None:
        return 0.0
    m = x[int(max(t - 0.1, 0) * physics.SR):int((t + 0.1) * physics.SR)].mean(1)
    if len(m) < HOP:
        return 0.0
    hi = physics._band(m, 1500, 12000)
    return float(np.sqrt((hi[:len(hi) // HOP * HOP].reshape(-1, HOP) ** 2).mean(1)).max())


def build(src: Path, at: float, out: Path) -> bool:
    """Щелчок из видео src у секунды at + вес створки под ним → wav. False — резкого звука там нет."""
    real = physics.recorded_click(src, at)
    if real is None:
        return False
    write(real, out)
    return True


def write(real: np.ndarray, out: Path) -> None:
    """Настоящий щелчок → готовый звук. Плотнее при том же пике и тембре: выше 500 Гц на ~6 дБ больше энергии. Раньше
    почти вся она была в низком ударе створки (118 Гц), а телефон его не воспроизводит (замер 22.12)."""
    low = physics.snap(np.random.default_rng(7), metal=0.0)
    y = np.zeros(max(len(real), len(low)))
    y[:len(low)] += 0.30 * low
    y[:len(real)] += 0.80 * np.tanh(3.0 * real) / np.tanh(3.0)
    y = np.tanh(2.5 * y / np.abs(y).max())
    y = 0.89 * y / np.abs(y).max()
    physics.write(np.stack([y, y], 1), Path(out))


def _hidden(props: dict, f: float) -> bool:
    """Кадр f закрыт 3D-слоем: сцена гибрида или 3D-переход — что делают руки под ним, зритель не видит."""
    for st in props.get("stages") or []:
        if st["from"] <= f < st["from"] + st["durationInFrames"]:
            return True
    for tl in props.get("threeD") or []:
        fade = tl.get("fade") or 0
        if tl.get("type") != "light_line" and tl["from"] + fade <= f < tl["from"] + tl["durationInFrames"] - fade:
            return True
    return False


def closings(props: dict, segments: list, fps: int, path_of=None, shot_of=None, log=print) -> tuple[list[dict], set]:
    """Все закрытия чехла, которые видит зритель: [{"t" — секунда ролика, "clip", "name", "by"}], и номера клипов, про
    которые ничего не известно (нет карты кадров). path_of(имя) → файл исходника, shot_of(id) → план индекса."""
    from qc import claims, seen
    from render import slowmo
    clips = props.get("clips") or []
    by_file = {sg.out: sg for sg in segments if getattr(sg, "out", "")}
    found, unknown = [], set()
    for k, cl in enumerate(clips):
        sg = by_file.get(cl.get("src")) or (segments[k] if len(segments) == len(clips) else None)
        if cl.get("act") and cl.get("shut") is not None:            # середина истории в 3D: чехол закрывается сам
            found.append({"t": round(cl["from"] / fps + cl["shut"], 3), "clip": k, "name": cl["lib3d"], "by": "по движению створки в 3D"})
            continue
        if sg is None or cl.get("lib3d") or cl.get("freeze"):       # в остальных 3D-клипах створку не закрывают; стоп-кадр стоит
            continue
        t0, t1 = cl["from"] / fps, (cl["from"] + cl["durationInFrames"]) / fps
        back = bool(getattr(sg, "reverse", False))
        src = segments[0] if back and getattr(segments[0], "out", "") else sg     # луп — первый клип задом наперёд
        slow = getattr(src, "slow", 1.0) or 1.0
        a = slowmo.window(src.src_start, src.src_dur, slow)[0] if slow < 0.999 else src.src_start
        z = t0 - (cl.get("startFrom") or 0) / fps                   # где на таймлайне начало файла клипа

        def screen(x: float) -> float:
            u = (x - a) / slow
            return z + (sg.src_dur - u if back else u)

        lo, hi = sorted(a + (z + sg.src_dur - t if back else t - z) * slow for t in (t0, t1))
        xs, by = (seen.opens if back else seen.shuts)(sg.name), "по кадру закрытия"
        if xs is None:
            shot = shot_of(sg.shot_id) if shot_of else None
            mv = claims.moves(shot, lo, hi) if shot else None
            if mv is None:
                unknown.add(k)
                continue
            xs, by = [x for x, how in mv if how == ("open" if back else "close")], "по карте кадров"
        for x in xs:
            if not lo <= x <= hi:
                continue
            how, at = by, None
            raw, y = seen.base(sg.name), seen.as_source(sg.name, x)
            if path_of and not back and sg.name in (raw, f"{raw}{seen.SLOW}.mp4"):     # в звуке задом наперёд щелчок слышен до удара
                try:
                    at = find(path_of(raw), y - NEAR, y + NEAR)
                    at = None if at is None else seen.as_take(sg.name, at)
                except Exception as e:                    # noqa: BLE001 — без звука исходника хватает кадра
                    log(f"  щелчок магнита: звук {sg.name} не прочитан ({type(e).__name__})")
            if at is not None and lo <= at <= hi:
                x, how = at, "по звуку закрытия"
            t = screen(x)
            if t0 + MOVE / fps <= t <= t1 - 1 / fps and not _hidden(props, t * fps):
                found.append({"t": round(t, 3), "clip": k, "name": sg.name, "by": how})
    return sorted(found, key=lambda x: x["t"]), unknown


def place(cues: list[dict], props: dict, segments: list, fps: int, path_of, shot_of=None, log=print) -> int:
    """Щелчок — на каждом закрытии, которое видит зритель, и ни одного мимо. → сколько закрытий.

    Прежние магниты живых кадров (их ставит монтаж на глаз) заменяются; своё остаётся у 3D: приземление перехода
    (t3d) и финал-сцены. Дубль без карты кадров — как раньше: по звуку закрытия, не слышно — где стоял."""
    shut, unknown = closings(props, segments, fps, path_of, shot_of, log)
    clips = props.get("clips") or []

    def clip_at(t: float) -> int | None:
        return next((k for k in range(len(clips) - 1, -1, -1)
                     if clips[k]["from"] / fps - 1e-6 <= t < (clips[k]["from"] + clips[k]["durationInFrames"]) / fps), None)

    out = []
    for c in cues:
        if any(c["kind"] in ("click", "tick") and not c.get("t3d") and abs(c["t"] - x["t"]) < TWICE for x in shut):
            continue
        if c["kind"] != "magnet":
            out.append(c)
            continue
        if c.get("t3d") or _hidden(props, c["t"] * fps):           # приземление чехла в 3D — не закрытие
            out.append({**c, "gain_db": c.get("gain_db", -6) - DENSER})
            continue
        k = clip_at(c["t"])
        if k is None or k in unknown:
            if k is not None and len(segments) == len(clips):
                sg, t0 = segments[k], clips[k]["from"] / fps
                try:
                    at = None if getattr(sg, "reverse", False) else \
                        find(path_of(sg.name), sg.src_start, sg.src_start + sg.src_dur)
                except Exception as e:                    # noqa: BLE001
                    log(f"  щелчок магнита: звук {sg.name} не прочитан ({type(e).__name__})")
                    at = None
                if at is not None:
                    log(f"  щелчок магнита: {c['t']:.2f} → {t0 + at - sg.src_start:.2f} с — по звуку закрытия в {sg.name}")
                    c["t"] = round(t0 + at - sg.src_start, 3)
                else:
                    log(f"  щелчок магнита: в звуке {sg.name} закрытия не слышно — остаётся на {c['t']:.2f} с")
            out.append({**c, "gain_db": GAIN, "live": True, "shut": True, "force": True})
            continue
        if not any(x["clip"] == k for x in shut):
            log(f"  щелчок магнита: на {c['t']:.2f} с чехол не закрывают — без щелчка")
    for x in shut:
        out.append({"t": x["t"], "kind": "magnet", "gain_db": GAIN, "force": True, "live": True, "shut": True})
        log(f"  щелчок магнита: {x['t']:.2f} с — {x['by']} в {x['name']}")
    if not shut and not unknown:
        log("  щелчок магнита: чехол в ролике не закрывают")
    cues[:] = out
    return len(shut)


class _Band:
    """Громкость звука в полосе band (щелчка): окно WIN с секунды t, дБ."""

    def __init__(self, x: np.ndarray, band: tuple = BAND):
        b = physics._band(x if x.ndim == 1 else x.mean(1), *band)
        self.p, self.w = np.concatenate([[0.0], np.cumsum(b ** 2)]), int(WIN * physics.SR)

    def at(self, t: float) -> float:
        i = min(max(int(round(t * physics.SR)), 0), max(len(self.p) - 1 - self.w, 0))
        return float(10 * np.log10((self.p[min(i + self.w, len(self.p) - 1)] - self.p[i]) / self.w + 1e-12))

    def hit(self, t: float) -> float:
        """Самый громкий удар рядом (±NEAR_S), сам миг t не в счёт."""
        end = (len(self.p) - 1) / physics.SR - WIN
        ts = [t + d for d in np.arange(-NEAR_S, NEAR_S, 0.01) if not -0.045 < d < 0.12]
        return max((self.at(x) for x in ts if 0 <= x <= end), default=-120.0)


def _dip(n: int, t: float) -> np.ndarray:
    """Уступка музыки щелчку: −DIP_DB за 6 мс, держится, пока он звучит, и плавно назад."""
    s = np.arange(n) / physics.SR - t
    e = np.where(s < 0, np.clip(1 + s / 0.006, 0, 1), np.exp(-np.maximum(s - DIP_HOLD, 0) / DIP_REL))
    return 1 - (1 - 10 ** (-DIP_DB / 20)) * e


def _dense(x: np.ndarray, amp: float, limit: float, at: float) -> np.ndarray | None:
    """Щелчок той же громкости, но без пика выше limit (после усиления amp): сначала легче вес створки, потом мягко
    срезаются сами пики. None — и так влезает."""
    y = x * amp
    if np.abs(y).max() <= limit:
        return None
    own, low = _Band(y).at(at), np.stack([physics._band(y[:, k], 5, LOW_HZ) for k in range(y.shape[1])], 1)
    z = next((z for z in (y - k * low for k in (0.5, 0.75, 1.0)) if np.abs(z).max() <= limit), y - low)
    if np.abs(z).max() > limit:
        for drive in np.arange(0.0, 12.1, 0.5):
            q = limit * np.tanh(z * 10 ** (drive / 20) / limit)
            if _Band(q).at(at) >= own - 0.2:
                break
        z = q
    return z / amp


def _room(whole: np.ndarray, x: np.ndarray, t: float, g: float, up: float, share: float = 1.0) -> float:
    """Удар сцены под голосом — не громче места под потолком пиков (whole — что звучит вместе с ним, up — усиление готового звука, share —
    какую долю потолка можно занять): иначе ограничитель прижал бы на ударе и музыку с голосом (проба 31.12: музыка проседала на
    0,6 дБ). Тише g − ROOM_MAX не делаем."""
    from audio import voice as v
    i = max(int(round(t * physics.SR)), 0)
    y, top = whole[i:i + len(x)], share * 10 ** ((v.PEAK - up) / 20)
    for k in np.arange(0.0, ROOM_MAX, 0.5):
        if v._tops(y + x[:len(y)] * 10 ** ((g - k) / 20)).max(initial=0.0) <= top:
            return round(float(g - k), 1)
    return round(g - ROOM_MAX, 1)


def over_music(cues: list[dict], music: np.ndarray, sfx_dir: Path, target: float = -14.0,
               log=print, more: dict | None = None, voice: np.ndarray | None = None,
               room: float | None = None) -> tuple[list[dict], np.ndarray]:
    """Щелчок на закрытии и главный удар 3D-сцены слышно поверх любого трека: громкость — от музыки в этот миг, музыка
    на 0,1 с уступает. Удар сцены — вровень с ударом музыки (+ over), щелчок — громче.
    voice — дорожка голоса (audio/voice): щелчок громче и его, а музыка под голосом уступает только щелчку, больше ничему.
    room — голос ещё не сведён (audio/voice.together): удару сцены вместе с музыкой — только эта доля потолка, остальное голосу.
    → (звуки с новой громкостью, музыка с уступками — вместе с голосом, если он есть)."""
    whole = music if voice is None else music + voice
    click = lambda c: bool(c.get("shut") and c.get("file") and not c.get("layer"))         # noqa: E731
    if not any(click(c) or c.get("accent") is not None for c in cues):
        return cues, whole
    loud = physics.lufs(whole)
    if loud < -60:
        return cues, whole
    quiet = loud if voice is None else physics.lufs(music)
    band, low, out, dips = _Band(whole), None, [], np.ones(len(music))
    up: dict[float, float] = {}
    for c in cues:
        tap = c.get("accent") is not None                                                 # главный удар 3D-сцены
        x = physics.load(Path(sfx_dir) / c["file"]) if tap or click(c) else None
        if x is None or not np.abs(x).max() > 0:
            out.append(c)
            continue
        top = -20 * np.log10(np.abs(x).max()) - (target - loud)
        if tap:
            low = low or _Band(music, TAP_BAND)
            t = c["t"] + float(c["accent"])
            own = max(_Band(x, TAP_BAND).at(float(c["accent"]) + d) for d in np.arange(-0.01, 0.03, 0.005))
            now = max(low.at(t + d) for d in np.arange(-0.02, 0.07, 0.01))
            need = max(low.hit(t), now - (DIP_DB if voice is None else 0.0), quiet - TAP_UNDER) \
                + float(c.get("over") or 0.0) - own
            g, what = round(float(min(need, top + TAP_PEAK, c.get("most_db", 99.0))), 1), "удар сцены"
            if voice is not None:
                g = _room(whole if room is None else music, x, c["t"], g, target - loud, room or 1.0)
        else:
            own = _Band(np.pad(x.mean(1), (0, 2 * int(WIN * physics.SR))))
            lead = max(np.arange(0, min(len(x) / physics.SR, 0.5), 0.002), key=own.at)    # удар внутри файла
            t = c["t"] + float(lead)
            now = max(band.at(t + d) for d in np.arange(-0.02, 0.07, 0.01))               # удар музыки в тот же миг
            need = max(band.hit(t) + OVER_HIT, now - DIP_DB + OVER_NOW) - own.at(lead)
            floor = max(WAS, loud - UNDER) - own.at(lead)
            g, what = round(float(min(max(need, floor) + (more or {}).get(c["t"], 0.0), top + PEAK_MAX)), 1), "щелчок"
            tight = _dense(x, 10 ** (g / 20), 10 ** ((PEAK - (target - loud)) / 20), float(lead))
            if tight is not None:                                                         # свой файл — под этот трек
                c = {**c, "wav": f"{Path(c['file']).stem}_{round(c['t'] * 1000)}.wav"}
                physics.write(tight, Path(sfx_dir) / c["wav"])
            up[c["t"]] = g - float(c.get("gain_db", GAIN))
        if voice is None or not tap:
            dips = np.minimum(dips, _dip(len(music), t))
        out.append({**c, "gain_db": g})
        log(f"  {what} на {t:.2f} с: музыка {loud:.1f} LUFS → {g:+.1f} дБ")
    out = [{**c, "gain_db": round(c["gain_db"] + up.get(c["t"], 0.0), 1)} if c.get("layer") and c.get("shut") else c
           for c in out]                                  # подложенный низкий удар — вместе со своим щелчком
    bed = music * dips[:, None]
    return out, bed if voice is None else bed + voice


def lacks(clicks: list[dict]) -> dict:
    """Щелчки, которые в готовом звуке не громче удара музыки на OVER_HIT: {секунда: сколько дБ не хватило}."""
    return {c["t"]: OVER_HIT - c["over"] for c in clicks if c["over"] < OVER_HIT - 0.3}


def heard(path: Path, cues: list[dict]) -> list[dict]:
    """Проверка по готовому звуку ролика: на сколько дБ щелчок громче самого громкого удара музыки рядом."""
    shut = [c for c in cues if c.get("shut") and not c.get("layer")]
    x = physics.load(path) if shut else None
    if x is None:
        return []
    b, out = _Band(x), []
    for c in shut:
        at = max(np.arange(c["t"] - 0.01, c["t"] + 0.06, 0.004), key=b.at)
        out.append({"t": c["t"], "over": round(b.at(at) - b.hit(at), 1)})
    return out
