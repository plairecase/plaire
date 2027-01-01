"""Блок 3 (критик 21.12): статистика TikTok / Instagram в систему — без токенов публикации.

Владелец кладёт в папку Диска «Статистика» (config drive.stats) выгрузку статистики постов (CSV или XLSX из
Meta Business Suite / TikTok Studio) или свою таблицу с колонками Description, Date, Views (+ по желанию Likes,
Shares, Saves, Average watch time, Watched full video) — заголовки на английском или русском.
Вечерний запуск агентов читает папку (только чтение), сопоставляет строки с нашими роликами по подписи и дате и
пишет _autoedit_state/stats.json. Сценарист видит, какие форматы и механики хуков набирают просмотры и досмотры —
паттерны и цифры из файлов владельца, без полных текстов прошлых хуков (правило 03.12).

Ничего не выдумывается: нет файла — нет строки «результаты»; цифры только из выгрузки.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import re
import statistics
from pathlib import Path

FOLDER = "Статистика"
OUT = "stats.json"
GROUP = 5                    # роликов в группе, меньше — это ещё не вывод (бриф 01.01.2027 §11)
AGE_D, SETTLED_D = 7, 3      # сравниваем цифры через столько дней после выхода (ближе всего к неделе), раньше трёх — рано
# заголовки выгрузок (TikTok Studio, Meta Business Suite; английский и русский интерфейс) → поле
COLS = {
    "date": ("publish time", "post time", "date posted", "posted", "create time", "время публикации",
             "дата публикации", "date"),
    "caption": ("description", "caption", "video title", "title", "post description", "описание", "подпись",
                "название видео"),
    "views": ("views", "total views", "video views", "plays", "total play", "просмотры", "просмотры видео"),
    "reach": ("reach", "accounts reached", "охват"),
    "likes": ("likes", "total likes", "отметки «нравится»", "лайки"),
    "comments": ("comments", "total comments", "комментарии"),
    "shares": ("shares", "total shares", "репосты", "поделились"),
    "saves": ("saves", "add to favorites", "favorites", "сохранения", "в избранное"),
    "watch_s": ("average watch time", "avg. watch time", "average time watched", "среднее время просмотра"),
    "full": ("watched full video", "completion rate", "full video watched", "досмотрели", "просмотрели полностью"),
    "link": ("permalink", "link", "video link", "ссылка"),
}
NUM = ("views", "reach", "likes", "comments", "shares", "saves", "watch_s", "full")


def _norm(h: str) -> str:
    return re.sub(r"\s+", " ", (h or "").strip().lower().replace("\ufeff", ""))


def _num(v) -> float | None:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace("\u00a0", "").replace(" ", "")
    if not s or s in ("-", "—"):
        return None
    pct = s.endswith("%")
    s = s.rstrip("%s")
    # «1,204» и «12,345,678» — тысячи; «4,2» — десятичная запятая (русский интерфейс)
    s = s.replace(",", ".") if re.fullmatch(r"\d+,\d{1,2}|\d+,\d{4,}", s) else s.replace(",", "")
    m = re.match(r"^(\d+(?:\.\d+)?)([kKmMкК]?)$", s)
    if not m:
        return None
    x = float(m.group(1)) * {"k": 1e3, "к": 1e3, "m": 1e6}.get(m.group(2).lower(), 1.0)
    return x / 100.0 if pct else x


def columns(headers: list[str]) -> dict[str, str]:
    """Поле → заголовок файла (точное совпадение, потом «начинается с»)."""
    hs = {_norm(h): h for h in headers if h}
    out = {}
    for field, names in COLS.items():
        hit = next((hs[n] for n in names if n in hs), None) or next(
            (hs[h] for n in names for h in hs if h.startswith(n)), None)
        if hit and hit not in out.values():
            out[field] = hit
    return out


def rows_of(name: str, data: bytes) -> list[dict]:
    """Строки файла выгрузки (CSV с любым разделителем или XLSX) как словари заголовок → значение."""
    if name.lower().endswith((".xlsx", ".xlsm")):
        try:
            import openpyxl
        except Exception:                                 # noqa: BLE001
            return []
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        out = []
        for ws in wb.worksheets:
            it = ws.iter_rows(values_only=True)
            head = None
            for r in it:
                cells = ["" if c is None else str(c) for c in r]
                if head is None:
                    if len(columns(cells)) >= 2:          # строка заголовков (над ней бывает название отчёта)
                        head = cells
                    continue
                out.append(dict(zip(head, r)))
        return out
    text = data.decode("utf-8-sig", errors="replace")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    return list(csv.DictReader(io.StringIO(text), dialect=dialect))


def parse(name: str, data: bytes) -> list[dict]:
    """Посты файла: {platform, date, caption, views, …} — только то, что в файле есть."""
    rows = rows_of(name, data)
    if not rows:
        return []
    col = columns(list(rows[0].keys()))
    if "caption" not in col or not ({"views", "reach", "likes"} & set(col)):
        return []
    low = name.lower()
    plat = "tiktok" if "tiktok" in low or "тикток" in low else ("instagram" if any(
        w in low for w in ("instagram", "insta", "meta", "инстаграм")) else "")
    out = []
    for r in rows:
        cap = str(r.get(col["caption"]) or "").strip()
        if not cap:
            continue
        p = {"platform": plat, "caption": cap[:300], "file": name}
        if "date" in col and r.get(col["date"]) not in (None, ""):
            p["date"] = str(r.get(col["date"]))[:19]
        if "link" in col and r.get(col["link"]):
            link = str(r.get(col["link"]))
            p["platform"] = p["platform"] or ("tiktok" if "tiktok.com" in link else
                                             "instagram" if "instagram.com" in link else "")
        for f in NUM:
            if f in col:
                v = _num(r.get(col[f]))
                if v is not None:
                    p[f] = v
        out.append(p)
    return out


def _key(text: str) -> str:
    first = (text or "").strip().split("\n")[0]
    first = re.sub(r"(#\w+|https?://\S+|plaire\.eu)", " ", first.lower())
    return re.sub(r"[^a-z0-9]+", " ", first).strip()[:48]


def match(posts: list[dict], archive: list[dict]) -> list[dict]:
    """Пост → наш ролик (id архива): первая строка подписи совпадает (без тегов и сайта), ролик не позже поста."""
    by = {}
    for r in archive:
        for cap in (r.get("caption_tt"), r.get("caption_ig")):
            k = _key(cap or "")
            if len(k) >= 12:
                by.setdefault(k, []).append(r)
    out = []
    for p in posts:
        k = _key(p["caption"])
        cands = by.get(k) or [r for kk, rs in by.items() if len(k) >= 12 and (kk.startswith(k) or k.startswith(kk))
                              for r in rs]
        d = (p.get("date") or "")[:10]
        cands = [r for r in cands if not d or (r.get("date") or "") <= d] or cands
        if cands:
            r = cands[-1]
            out.append({**p, "video": r.get("id"), "video_date": r.get("date"), "format": r.get("format"),
                        "mechanic": r.get("hook_mechanic"), "hook": r.get("hook") or "",
                        **({"voice": bool(r["voice"].get("on"))} if r.get("voice") else {}), **({"pace": r["pace"]} if r.get("pace") else {}),
                        # первая секунда (planner/first): начало по новым правилам или по старым; записи нет — ролик старше правил
                        "start": "new" if (r.get("first") or {}).get("on") else "old",
                        **({k: r["first"].get(k) for k in ("inside_at_s", "place", "hook_kind", "length_s", "opener") if k != "opener" or r["first"].get(k)} if r.get("first") else {}),
                        **({"promote": True} if r.get("purpose") == "promote" else {})})
    return out


def brief_lines(matched: list[dict], top: int = 3) -> list[str]:
    """Для сценариста: лучшие и слабые ролики по просмотрам — формат, механика, паттерн хука и цифры из файлов."""
    from agents import similarity as sim
    rows = [m for m in matched if m.get("views")]
    if len(rows) < 2:
        return []
    rows.sort(key=lambda m: -m["views"])

    def line(m):
        bits = [f"{m['views']:.0f} views"]
        if m.get("watch_s"):
            bits.append(f"{m['watch_s']:.1f} s avg watch")
        if m.get("full") is not None and m.get("full") <= 1:
            bits.append(f"{m['full']:.0%} watched to the end")
        if m.get("shares"):
            bits.append(f"{m['shares']:.0f} shares")
        if m.get("saves"):
            bits.append(f"{m['saves']:.0f} saves")
        return (f"- {m.get('video_date') or '?'} {m.get('platform') or ''} | {m.get('format') or '-'} | "
                f"{m.get('mechanic') or '-'} | hook pattern «{sim.construction(m.get('hook') or '')}»"
                + (" | read aloud by a voice" if m.get("voice") else "") + (f" | {m['pace']} music" if m.get("pace") else "") + " → "
                + ", ".join(bits))
    best = rows[:top]
    worst = [m for m in rows[-top:] if m not in best]
    out = ["Best:"] + [line(m) for m in best]
    if worst:
        out += ["Weakest:"] + [line(m) for m in worst]
    return out


def _age(m: dict) -> int | None:
    """Сколько дней ролик уже вышел, когда владелец выгрузил цифры."""
    try:
        return (dt.date.fromisoformat(str(m["taken"])[:10]) - dt.date.fromisoformat(str(m.get("date"))[:10])).days
    except (KeyError, ValueError):
        return None


def starts(matched: list[dict]) -> list[str]:
    """Старое начало ролика против нового (planner/first): медианы среднего времени просмотра и досмотра, по площадкам. Один ролик —
    одна строка: цифры через неделю после выхода или ближайшие к ней; рекламные ролики не в счёт. Новые ролики короче, и досмотр
    вырастет уже от этого — главное здесь секунды. Меньше GROUP роликов в группе — так и говорим, без вывода."""
    got: dict = {}
    for m in matched:
        age = _age(m)
        if m.get("promote") or m.get("watch_s") is None or age is None or age < SETTLED_D:
            continue
        key = (m.get("platform") or "", m.get("start") or "old", m.get("video"))
        if key not in got or abs(age - AGE_D) < abs(_age(got[key]) - AGE_D):
            got[key] = m
    out, ru = [], lambda v, n=1: f"{v:.{n}f}".replace(".", ",")                       # noqa: E731
    for plat in sorted({k[0] for k in got}):
        rows = {s: [m for (p, x, _), m in got.items() if (p, x) == (plat, s)] for s in ("old", "new")}
        if not rows["new"]:
            continue
        bits = []
        for s, name in (("old", "старое начало"), ("new", "новое начало")):
            full = [m["full"] for m in rows[s] if m.get("full") is not None and m["full"] <= 1]
            bits.append(f"{name} — " + (f"{ru(statistics.median(m['watch_s'] for m in rows[s]))} с в среднем"
                                        + (f", досмотр {ru(100 * statistics.median(full))} %" if full else "") + f" (роликов {len(rows[s])})"
                                        if rows[s] else "роликов нет"))
        few = min(len(x) for x in rows.values()) < GROUP
        out.append(f"{plat or 'площадка не названа'}: " + "; ".join(bits) + (f" — рано судить, нужно хотя бы {GROUP} в каждой группе" if few else ""))
    return out


def collect(drive, cfg: dict, archive: list[dict], work: Path) -> dict:
    """Папка «Статистика» на Диске → stats.json (посты, сопоставленные с роликами). Папки нет — пусто."""
    folder = (cfg.get("drive") or {}).get("stats") or FOLDER
    files = [f for f in drive.list_files(folder, missing_ok=True)
             if f["Name"].lower().endswith((".csv", ".xlsx", ".xlsm"))]
    posts = []
    for f in files:
        try:
            path = drive.download(folder, f["Name"], work / "stats" / f["Name"], size=f.get("Size"),
                                  file_id=f.get("ID"))
            posts += [{**p, **({"taken": str(f["ModTime"])[:10]} if f.get("ModTime") else {})} for p in parse(f["Name"], path.read_bytes())]
        except Exception as e:                            # noqa: BLE001 — битый файл не роняет вечер
            print(f"  статистика: {f['Name']} не прочитался ({str(e)[:80]})", flush=True)
    matched = match(posts, archive)
    return {"v": 1, "files": sorted(f["Name"] for f in files), "posts": len(posts),
            "matched": [{k: v for k, v in m.items() if k != "hook"} for m in matched],
            "brief": brief_lines(matched), "starts": starts(matched)}
