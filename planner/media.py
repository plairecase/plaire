"""Нарезка выбранных отрезков в клипы для Remotion: 1080×1920, 30 к/с, SDR Rec.709, без звука.

Цвет и свет исходников не меняем. Единственная техническая нормализация — HDR (HLG/PQ) → SDR.
"""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

W, H = 1080, 1920

TONEMAP = {
    # HLG/PQ → линейный свет → BT.709 с выбранным тонмаппингом
    "mobius": "zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=mobius:desat=0,"
              "zscale=t=bt709:m=bt709:r=tv,format=yuv420p",
    "hable": "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,"
             "zscale=t=bt709:m=bt709:r=tv,format=yuv420p",
    "clip": "zscale=t=bt709:m=bt709:p=bt709:r=tv,format=yuv420p",
}


def band_crop(src: Path, t: float) -> str:
    """Однотонная тёмная полоса сверху/снизу кадра (например, синяя плашка в исходнике) → обрезать.
    Возвращает фильтр crop=… или пустую строку.
    Клипы 3D-библиотеки (src/lib3d/…) — без плашек: тёмный пол и фон тёмной сцены принимались за полосу и
    срезались до 40 % высоты, остаток растягивался на 9:16 — чехол во весь кадр, «почти чёрный кадр» (тест 17.12)."""
    import numpy as np

    if Path(src).parent.name == "lib3d":
        return ""

    res = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(src), "-frames:v", "1",
                          "-vf", "scale=270:480", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, timeout=60)
    if res.returncode != 0 or len(res.stdout) != 270 * 480:
        return ""
    g = np.frombuffer(res.stdout, np.uint8).reshape(480, 270).astype(float)
    def band(rows):
        n = 0
        for r in rows:
            if g[r].std() < 6 and g[r].mean() < 70:
                n += 1
            else:
                break
        return n
    top, bot = band(range(0, 200)), band(range(479, 280, -1))
    if top < 6 and bot < 6:
        return ""
    top, bot = (top + 2) / 480, (bot + 2) / 480
    return f"crop=iw:ih*{1 - top - bot:.4f}:0:ih*{top:.4f},"


def crop_filter(bbox: list) -> str:
    """Заполнить 9:16; если исходник шире — центр кадра по чехлу."""
    cx = (bbox[0] + bbox[2] / 2) if bbox and bbox[2] > 0 else 0.5
    return (f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={W}:{H}:x='max(0,min(iw-{W},iw*{cx:.3f}-{W}/2))':y='(ih-{H})/2'")


def zoom_filter(zoom) -> str:
    """Кадрирование по чехлу (fix-01 §7): окно 1/z кадра → обратно в 1080×1920."""
    z, x0, y0 = zoom or (1.0, 0.0, 0.0)
    if z <= 1.0:
        return ""
    return (f",crop=trunc(iw/{z}/2)*2:trunc(ih/{z}/2)*2:trunc(iw*{x0}):trunc(ih*{y0}),"
            f"scale={W}:{H}:flags=lanczos")


def crop_zoom_filter(bbox: list, zoom) -> str:
    """Заполнение 9:16 и кадрирование одной операцией: окно 1/z берётся из исходника в полном разрешении
    (из 4K крупный план остаётся резким), потом — ровно 1080×1920."""
    z, x0, y0 = zoom or (1.0, 0.0, 0.0)
    if z <= 1.0:
        return crop_filter(bbox)
    cx = (bbox[0] + bbox[2] / 2) if bbox and bbox[2] > 0 else 0.5
    zw, zh = int(round(W * z / 2)) * 2, int(round(H * z / 2)) * 2
    return (f"scale={zw}:{zh}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={zw}:{zh}:x='max(0,min(iw-{zw},iw*{cx:.3f}-{zw}/2))':y='(ih-{zh})/2',"
            f"crop={W}:{H}:{int(round(zw * x0))}:{int(round(zh * y0))}")


LEAD_S, TIE = 0.06, 0.05             # сколько исходника берём до начала, с; насколько граница кадров сдвинута от половины шага


def seek(start: float, fps: int, speed: float = 1.0) -> tuple[float, str, str]:
    """Куда перемотать исходник и как разложить кадры, чтобы на кадре k клипа стоял кадр исходника, ближайший к
    start + k / fps → (секунда для -ss, фильтр в начало цепочки, фильтр частоты кадров). Перемотка прямо на start теряла
    кадр чуть раньше него: первое место в клипе пустовало, и план начинался с одного кадра, показанного дважды."""
    if speed < 0.999:                                    # слоумо само ставит первый кадр в ноль
        return start, "", f"fps={fps}"
    at = round(max(0.0, start - LEAD_S), 3)
    if speed > 1.001:                                    # быстрее снятого (planner/scheme): кадры те же, идут чаще
        return at, f"setpts=(PTS-({start - at - TIE / fps:.5f})/TB)/{speed:.4f},", f"fps={fps}:start_time=0"
    return at, f"setpts=PTS-({start - at - TIE / fps:.5f})/TB,", f"fps={fps}:start_time=0"


def first_frame(start: float, fps: int) -> int:
    """Номер кадра исходника (той же частоты), с которого начинается клип, нарезанный от start."""
    return max(0, math.ceil(start * fps + 0.5 - TIE - 1e-6) - 1)


def cut(src: Path, start: float, dur: float, out: Path, fps: int, crf: int, hdr: bool,
        bbox: list, tonemap: str = "mobius", stabilize: bool = False, reverse: bool = False,
        zoom=None, quality: dict | None = None, info: dict | None = None, exposure: float | None = None,
        speed: float = 1.0) -> Path:
    """Отрезок → клип 1080×1920. stabilize: двухпроходная стабилизация vidstab (дрожащая ручная съёмка).
    quality (config.json → quality, движки этапа A): стабилизация с проверкой кропа и кэшем, шумоподавление
    тёмных шумных планов с проверкой цвета; что применено — в info. Без quality — как до 15.12.
    speed < 1 (слоумо, render/slowmo): dur — длина клипа, из исходника берётся dur × speed с, настоящими кадрами
    (исходник 60 fps → 30 fps вдвое медленнее)."""
    if quality is not None:
        return _cut_q(src, start, dur, out, fps, crf, hdr, bbox, tonemap, stabilize, reverse, zoom, quality,
                      info if info is not None else {}, exposure, speed)
    out.parent.mkdir(parents=True, exist_ok=True)
    tms = [TONEMAP[tonemap] + ","] if hdr else [""]
    if hdr:
        tms.append("")                                   # запасной путь без zscale
    err = ""
    at, lead, rate = seek(start, fps, speed)
    for tm in tms:
        base = f"{_slow(speed)}{lead}{tm}{band_crop(src, start + dur * speed / 2)}{crop_zoom_filter(bbox, zoom)},{rate}"
        stab = ""
        if stabilize:
            trf = out.with_suffix(".trf")
            det = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{at:.3f}", "-i", str(src),
                                  "-t", f"{dur:.3f}", "-vf", f"{base},vidstabdetect=shakiness=6:accuracy=12:result={trf}",
                                  "-f", "null", "-"], capture_output=True, text=True, timeout=300)
            if det.returncode == 0 and trf.exists():
                stab = (f",vidstabtransform=input={trf}:smoothing=15:optzoom=1:zoomspeed=0.2:interpol=bicubic,"
                        f"unsharp=5:5:0.5:3:3:0.0")
            else:
                stab = ",deshake=rx=48:ry=48"            # запасной встроенный стабилизатор
        # tpad: если исходник кончился раньше плана — держим последний кадр (никаких чёрных кадров)
        vf = f"{base}{stab}{',reverse' if reverse else ''},tpad=stop_mode=clone:stop_duration=1,format=yuv420p,setsar=1"
        cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{at:.3f}", "-i", str(src), "-t", f"{dur:.3f}",
               "-vf", vf, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
               "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709",
               "-colorspace", "bt709", "-movflags", "+faststart", str(out)]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        except subprocess.TimeoutExpired:
            err = "нарезка дольше 5 минут"
            continue
        out.with_suffix(".trf").unlink(missing_ok=True)
        if res.returncode == 0:
            return out
        err = res.stderr[-400:]
    raise RuntimeError(f"нарезка {src.name} {start:.2f}+{dur:.2f}: {err}")


def _slow(speed: float) -> str:
    """Растяжение времени настоящими кадрами (до fps): кусок исходника × 1/speed."""
    return f"setpts=(PTS-STARTPTS)/{speed:.4f}," if speed < 0.999 else ""


def _cut_q(src: Path, start: float, dur: float, out: Path, fps: int, crf: int, hdr: bool, bbox: list,
           tonemap: str, stabilize: bool, reverse: bool, zoom, q: dict, info: dict, exposure,
           speed: float = 1.0) -> Path:
    from render import clean
    out.parent.mkdir(parents=True, exist_ok=True)
    tms = [TONEMAP[tonemap] + ","] if hdr else [""]
    if hdr:
        tms.append("")                                   # запасной путь без zscale
    err = ""
    at, lead, rate = seek(start, fps, speed)
    for tm in tms:
        base = f"{_slow(speed)}{lead}{tm}{band_crop(src, start + dur * speed / 2)}{crop_zoom_filter(bbox, zoom)},{rate}"
        stab, dn = "", ""
        info.clear()
        info.update(stabilized=False, denoised=False)
        if stabilize:
            stab, si = clean.stabilize(src, at, dur, base, float(q.get("stabilize_max_crop", 0.03)), fps)
            info["stabilized"] = bool(stab)
            info.update({k: v for k, v in si.items() if k in ("crop", "why", "cache", "smooth", "turn")})
        if q.get("denoise"):
            info["noise"] = clean.noise_level(src, start, dur, base)
            info["exposure"] = exposure
            if clean.want_denoise(info["noise"], exposure, q):
                dn = clean.denoise_filter(dur)
        sharpen = f",{clean.SHARPEN}" if stab and not dn else ""   # после шумоподавления резкость не добавляем
        vf = (f"{base}{dn}{stab}{sharpen}{',reverse' if reverse else ''},"
              f"tpad=stop_mode=clone:stop_duration=1,format=yuv420p,setsar=1")
        cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{at:.3f}", "-i", str(src), "-t", f"{dur:.3f}",
               "-vf", vf, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
               "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709",
               "-colorspace", "bt709", "-movflags", "+faststart", str(out)]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        except subprocess.TimeoutExpired:
            err = "нарезка дольше 5 минут"
            continue
        if res.returncode != 0:
            err = res.stderr[-400:]
            continue
        if dn:
            de = clean.delta_e(clean.mean_lab(out, 0.0, dur), clean.mean_lab(src, start, dur, base + stab + ","))
            info["de"] = de
            if de is not None and de > float(q.get("denoise_max_de", 2.0)):
                q2 = {**q, "denoise": False}             # цвет ушёл — без шумоподавления
                _cut_q(src, start, dur, out, fps, crf, hdr, bbox, tonemap, stabilize, reverse, zoom, q2, info,
                       exposure, speed)
                info["why_denoise"] = f"ΔE {de} > {q.get('denoise_max_de', 2.0)} — без шумоподавления"
                return out
            info["denoised"] = True
        return out
    raise RuntimeError(f"нарезка {src.name} {start:.2f}+{dur:.2f}: {err}")


def trim_frames(clip: Path, a: int, b: int, out: Path, crf: int, hold_start: int = 0, fps: int = 30) -> Path:
    """Кадры [a, b) готового клипа — точно по кадрам (луп-разбег и первый план режутся из одного куска).
    hold_start — сколько кадров держать первый кадр в начале (разбег короче лупа)."""
    hold = f"start_mode=clone:start={int(hold_start)}:" if hold_start > 0 else ""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip),
                    "-vf", f"trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS,"
                           f"tpad={hold}stop_mode=clone:stop_duration=1",
                    "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p",
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                    "-movflags", "+faststart", str(out)], check=True, timeout=300)
    return out


def reverse_head(clip: Path, dur: float, out: Path, crf: int) -> Path:
    """Первые dur секунд готового клипа задом наперёд (для бесшовного лупа)."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-t", f"{dur:.3f}",
                    "-vf", "reverse,tpad=stop_mode=clone:stop_duration=1", "-t", f"{dur:.3f}",
                    "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-pix_fmt", "yuv420p",
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                    "-movflags", "+faststart", str(out)], check=True, timeout=300)
    return out


def hdr_compare(src: Path, t: float, out: Path) -> Path:
    """Отладка: один кадр HDR-исходника тремя способами рядом (mobius | hable | clip)."""
    import cv2
    import numpy as np

    tiles = []
    for name, tm in TONEMAP.items():
        p = out.with_name(f"_{name}.jpg")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(src), "-frames:v", "1",
                        "-vf", f"{tm},scale=360:-2", str(p)], check=True)
        img = cv2.imread(str(p))
        cv2.putText(img, name, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
        tiles.append(img)
    h = min(i.shape[0] for i in tiles)
    cv2.imwrite(str(out), np.hstack([i[:h] for i in tiles]))
    return out


def fg_extent(src: Path, start: float, end: float, hdr: bool, n: int = 5) -> tuple[float, float] | None:
    """Где по вертикали в кадре предмет (чехол, руки) — по отличию от фона по краям кадра.
    Объединение по n кадрам плана. Возвращает (верх, низ) в долях высоты или None, если фон пёстрый."""
    import cv2
    import numpy as np

    tops, bots, read = [], [], 0
    for i in range(n):
        t = start + (end - start) * (i + 0.5) / n
        vf = (TONEMAP["mobius"] + "," if hdr else "") + "scale=270:480"
        res = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(src), "-frames:v", "1",
                              "-vf", vf, "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, timeout=60)
        if res.returncode != 0 or len(res.stdout) != 270 * 480 * 3:
            continue
        read += 1
        img = np.frombuffer(res.stdout, np.uint8).reshape(480, 270, 3)
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(np.float32)
        # фон по строкам из левой и правой полос: студийный градиент сверху вниз — не помеха
        strips = np.concatenate([lab[:, :14], lab[:, -14:]], axis=1)          # 480×28×3
        bg_row = np.median(strips, axis=1)                                    # 480×3
        k = 31
        pad = np.pad(bg_row, ((k // 2, k // 2), (0, 0)), mode="edge")
        bg_row = np.stack([np.convolve(pad[:, c], np.ones(k) / k, "valid") for c in range(3)], axis=1)
        resid = np.linalg.norm(strips - bg_row[:, None, :], axis=2)
        if np.median(resid) > 10:                            # пёстрый фон по краям — не измерить
            continue
        mask = (np.linalg.norm(lab - bg_row[:, None, :], axis=2) > 28).astype(np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        if mask.mean() > 0.7:
            continue
        rows = np.where(mask.mean(axis=1) > 0.04)[0]
        if len(rows):
            tops.append(rows[0] / 480)
            bots.append(rows[-1] / 480)
    if not read:                                         # «не измерить» запоминается надолго — сбой чтения им не считаем
        raise RuntimeError("ни один кадр не прочитался")
    if not tops:
        return None
    return round(float(min(tops)), 3), round(float(max(bots)), 3)


def scene_light(clip: Path) -> dict:
    """Фон, свет и зерно реального плана рядом с 3D (инструкция 3D, раздел 4).

    Берём последний кадр клипа: фон — медиана кольца по краю кадра; свет — с какой стороны фон ярче
    (слева/справа/сверху); тёплый — если фон уходит в жёлтый (b* в Lab); зерно — шум на ровном фоне.
    """
    import cv2
    import numpy as np
    cap = cv2.VideoCapture(str(clip))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, n - 2))
    ok, fr = cap.read()
    cap.release()
    if not ok:
        return {}
    h, w = fr.shape[:2]
    ring = np.zeros((h, w), bool)
    bh, bw = int(h * 0.12), int(w * 0.12)
    ring[:bh], ring[-bh:], ring[:, :bw], ring[:, -bw:] = True, True, True, True
    bgr = np.median(fr[ring], axis=0)
    lab = cv2.cvtColor(fr, cv2.COLOR_BGR2LAB)
    L = lab[..., 0].astype(float)
    left, right = L[:, :bw].mean(), L[:, -bw:].mean()
    top, bottom = L[:bh].mean(), L[-bh:].mean()
    x = -1.0 if left > right + 4 else (1.0 if right > left + 4 else -0.4)
    y = 1.0 if top >= bottom - 2 else 0.5
    warm = float(np.median(lab[..., 2][ring])) - 128 > 5
    gray = cv2.cvtColor(fr, cv2.COLOR_BGR2GRAY).astype(float)
    hp = gray - cv2.GaussianBlur(gray, (0, 0), 2)
    sigma = float(np.median(np.abs(hp[ring]))) * 1.4826
    grain = round(min(0.15, max(0.03, sigma / 30)), 3)
    lum = float(np.median(L[ring])) / 255
    return {"bg": "#%02x%02x%02x" % (int(bgr[2]), int(bgr[1]), int(bgr[0])), "lum": round(lum, 3),
            "light": {"x": x, "y": y, "warm": bool(warm)}, "grain": grain}


def blurred_still(clip: Path, out: Path, idx: int | None = None, scale: float = 1.0, dy: float = 0.0,
                  sharp: bool = False, erase: str | None = None) -> dict:
    """Кадр реального плана (по умолчанию последний), размытый ~40 px, — фон 3D в том же мире (раздел 2, п. 6).
    scale / dy — наезд и сдвиг плана в ролике в этот момент: размытый чехол на фоне лежит ровно под реальным
    (иначе на посадке 3D видна «вторая» размытая копия чехла в другом месте).
    sharp — записать резкий кадр 1080×1920 (размытие, наезд и свет рисует Remotion по ходу перехода).
    erase — цвет чехла: стереть настоящий чехол с фона (заливка окружающим фоном), чтобы 3D-чехол «взлетал»
    с места, а не отклеивался от своего резкого двойника, и садился на пустое место (владелец 04.12)."""
    import cv2
    import numpy as np
    cap = cv2.VideoCapture(str(clip))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, min(n - 1, n - 2 if idx is None else idx)))
    ok, fr = cap.read()
    cap.release()
    if not ok:
        raise RuntimeError(f"нет кадра в {clip.name}")
    if scale != 1.0 or dy:
        fr = cv2.resize(fr, (1080, 1920), interpolation=cv2.INTER_AREA)
        M = np.float32([[scale, 0, 540 * (1 - scale)], [0, scale, 960 * (1 - scale) + dy]])
        fr = cv2.warpAffine(fr, M, (1080, 1920), borderMode=cv2.BORDER_REPLICATE)
    if sharp and fr.shape[:2] != (1920, 1080):
        fr = cv2.resize(fr, (1080, 1920), interpolation=cv2.INTER_AREA)
    if erase:
        fr = cv2.resize(fr, (1080, 1920), interpolation=cv2.INTER_AREA) if fr.shape[:2] != (1920, 1080) else fr
        fr = erase_case(fr, erase)
    sharp_fr = fr
    h, w = fr.shape[:2]
    small = cv2.resize(fr, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), 10)                 # 10 px на 1/4 ≈ 40 px в кадре
    big = cv2.resize(small, (w, h), interpolation=cv2.INTER_CUBIC)
    # немного светлее и спокойнее: 3D-чехол должен читаться на фоне (тёмный чехол на сером терялся)
    big = cv2.addWeighted(big, 0.82, np.full_like(big, 235), 0.18, 0)
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), sharp_fr if sharp else big, [cv2.IMWRITE_JPEG_QUALITY, 92])
    L = cv2.cvtColor(big, cv2.COLOR_BGR2LAB)[..., 0]
    return {"lum_top": round(float(L[int(h * 0.12):int(h * 0.3)].mean()) / 255, 3)}


def erase_case(fr, color: str):
    """Чехол (маска analyze.pose3d.case_mask) закрашивается фоном — только на ровном фоне (студийная бумага):
    плавная заливка нормированной свёрткой (цвет и градиент света вокруг, без полос). На пёстром фоне (улица,
    чехол в руках) не трогаем — пустые руки с пятном хуже, чем размытый чехол. Нет маски — кадр как есть."""
    import cv2
    import numpy as np
    from analyze import pose3d
    m, _ = pose3d.case_mask(fr, color)
    if m is None or m.sum() < 500:
        return fr
    m = cv2.dilate(m.astype(np.uint8) * 255, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (101, 101)))
    ring = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (121, 121))) & ~m
    # пёстрый фон = мелкая фактура (верхние частоты светлоты) или разные цвета вокруг; свет и тень на бумаге —
    # плавные и бесцветные (замер 04.12: студия 0.7–1.5 / ≤ 1.6, улица у фонтана 8.3 / 25)
    lab = cv2.cvtColor(fr, cv2.COLOR_BGR2LAB).astype(np.float32)
    hp = float(np.abs(lab[..., 0] - cv2.GaussianBlur(lab[..., 0], (0, 0), 12))[ring > 0].mean())
    if hp > 3 or float(lab[ring > 0][:, 1:].std(axis=0).max()) > 5:
        return fr                                          # фон пёстрый — не стираем
    h, w = fr.shape[:2]
    sm = cv2.resize(fr, (w // 8, h // 8), interpolation=cv2.INTER_AREA).astype(np.float32)
    keep = (cv2.resize(m, (w // 8, h // 8), interpolation=cv2.INTER_NEAREST) == 0).astype(np.float32)
    # заливка от краёв внутрь: всё шире свёртка, каждый раз дозаполняем, где набралось достаточно соседей
    fill = sm * keep[..., None]
    done = keep.copy()
    for sg in (3, 6, 12, 24, 48):
        num = cv2.GaussianBlur(sm * keep[..., None], (0, 0), sg)
        den = cv2.GaussianBlur(keep, (0, 0), sg)
        ok = (den > 0.02) & (done == 0)
        fill[ok] = num[ok] / den[ok, None]
        done[ok] = 1
    if done.min() == 0:
        return fr
    fill = cv2.GaussianBlur(np.where(keep[..., None] > 0, sm, fill), (0, 0), 4)
    fill = cv2.resize(fill, (w, h), interpolation=cv2.INTER_CUBIC)
    fill += np.random.default_rng(0).normal(0, 1.2, fill.shape).astype(np.float32)   # зерно, без «пластика»
    a = cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), 14)[..., None]
    return np.clip(fill * a + fr.astype(np.float32) * (1 - a), 0, 255).astype(np.uint8)
