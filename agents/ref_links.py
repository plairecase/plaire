"""Ссылка вместо файла в Reference (бриф 20.12, часть B).

Владелец пишет ссылки в `Reference/links.txt` на Диске — по одной в строке; хвост « style» (или « стиль») —
ролик идёт ещё и в профиль стиля (agents/style_profile). Пустые строки и строки с «#» пропускаются.

Ролик по ссылке качаем yt-dlp (версия закреплена в requirements.txt): до 720p, mp4, без субтитров и комментариев,
во временную папку; после разбора файл удаляется — ни на Диск, ни в репозиторий он не попадает. Обходов блокировок,
чужих cookies и прокси нет: не скачалось — в отчёте строка «Не смог скачать…, положи файл в Reference вручную»,
ссылка помечается failed, следующая попытка не раньше чем через 7 дней, всего не больше 3 попыток.

Чужие ролики — только для анализа: в наш монтаж не попадает ни кадр, ни звук, ни текст из них.

Состояние ссылок — `_autoedit_state/agents/reference_links.json` (ключ — нормализованная ссылка без меток
отслеживания): статус, число попыток, дата последней. Отчёт публичный (ветка autoedit-reports), поэтому в нём
ссылка названа номером строки в links.txt и сайтом, а полная ссылка — только в этом файле на Диске.
"""
from __future__ import annotations

import datetime as dt
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

LINKS_FILE = "links.txt"
STATE = "agents/reference_links.json"
RETRY_DAYS = 7
MAX_TRIES = 3
STYLE_WORDS = ("style", "стиль")
# метки отслеживания и «откуда поделились»: на сам ролик не влияют
TRACKING = {"fbclid", "gclid", "dclid", "msclkid", "igshid", "igsh", "si", "feature", "is_from_webapp",
            "sender_device", "sender_web_id", "share_app_id", "share_link_id", "share_item_id", "share_author_id",
            "_r", "_t", "_d", "lang", "mibextid", "ref", "ref_src", "ref_url", "s", "t", "pp", "xmt", "rdt",
            "u_code", "preview_pb", "timestamp", "user_id", "tt_from", "source", "social_sharing", "app",
            "utm", "list", "index", "start_radio", "ab_channel", "embeds_referring_euri", "img_index"}
# соцсети, где весь хвост «?…» — метки: ролик задан путём
QUERY_FREE = ("tiktok.com", "instagram.com", "facebook.com", "fb.watch", "x.com", "twitter.com", "pinterest.com",
              "pin.it", "threads.net", "vimeo.com", "snapchat.com")
URL_RE = re.compile(r"^(?:https?://)?(?:[\w-]+\.)+[a-z]{2,}(?:[/?#]\S*)?$", re.I)


class FetchFailed(RuntimeError):
    pass


def _host_is(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def normalize_url(url: str) -> str:
    """Один ролик — один ключ: без меток отслеживания, без «www.»/«m.», без якоря и слэша на конце.
    YouTube приводится к youtube.com/watch?v=ID (youtu.be и shorts — тот же ролик)."""
    u = url.strip().strip("<>\"'")
    if not re.match(r"^[a-z][a-z0-9+.-]*://", u, re.I):
        u = "https://" + u
    sp = urlsplit(u)
    scheme = "https" if sp.scheme.lower() in ("http", "https") else sp.scheme.lower()
    host = (sp.hostname or "").lower()
    for pre in ("www.", "m.", "mobile."):
        if host.startswith(pre):
            host = host[len(pre):]
    path = re.sub(r"/{2,}", "/", sp.path or "")
    q = parse_qsl(sp.query, keep_blank_values=False)
    if host == "youtu.be" and path.strip("/"):
        host, q, path = "youtube.com", [("v", path.strip("/").split("/")[0])], "/watch"
    elif _host_is(host, "youtube.com"):
        host = "youtube.com"
        m = re.match(r"^/(?:shorts|live|embed)/([\w-]+)", path)
        if m:
            q, path = [("v", m.group(1))], "/watch"
        else:
            q = [(k, v) for k, v in q if k == "v"]
    elif any(_host_is(host, d) for d in QUERY_FREE):
        q = []
    else:
        q = [(k, v) for k, v in q if k.lower() not in TRACKING and not k.lower().startswith(("utm_", "share_", "fb_"))]
    if len(path) > 1:
        path = path.rstrip("/")
    return urlunsplit((scheme, host, path, urlencode(sorted(q)), ""))


def site(url: str) -> str:
    return (urlsplit(url).hostname or "?").lower()


def parse_links(text: str) -> list[dict]:
    """links.txt → [{url (нормализованная), raw, line, style}], без повторов (пометка style объединяется)."""
    out: dict[str, dict] = {}
    for no, line in enumerate((text or "").splitlines(), start=1):
        s = line.strip().lstrip("\ufeff")
        if not s or s.startswith("#"):
            continue
        parts = s.split()
        url = next((p for p in parts if URL_RE.match(p)), None)
        if not url:
            continue
        rest = [p.lower().strip(".,;:()[]") for p in parts if p is not url]
        style = any(w in STYLE_WORDS for w in rest)
        key = normalize_url(url)
        if key in out:
            out[key]["style"] = out[key]["style"] or style
            continue
        out[key] = {"url": key, "raw": url, "line": no, "style": style}
    return list(out.values())


def may_try(entry: dict | None, today: dt.date) -> bool:
    """Можно ли качать сейчас: новая или уже скачанная ссылка — да; после сбоя — не чаще раза в 7 дней, ≤ 3 попыток."""
    if not entry or entry.get("status") != "failed":
        return True
    if int(entry.get("tries") or 0) >= MAX_TRIES:
        return False
    last = entry.get("last_try")
    return not last or (today - dt.date.fromisoformat(last)).days >= RETRY_DAYS


def mark(state: dict, link: dict, today: dt.date, ok: bool, error: str = "") -> dict:
    e = dict(state.get(link["url"]) or {})
    e.update({"site": site(link["url"]), "line": link.get("line"), "style": bool(link.get("style")),
              "last_try": today.isoformat()})
    if ok:
        e.update({"status": "ok", "tries": 0, "error": ""})
    else:
        e.update({"status": "failed", "tries": int(e.get("tries") or 0) + 1, "error": error[:160]})
    state[link["url"]] = e
    return e


def fail_line(link: dict, entry: dict) -> str:
    left = MAX_TRIES - int(entry.get("tries") or 0)
    tail = (f"следующая попытка через {RETRY_DAYS} дней" if left > 0 else "больше не пробую")
    return (f"Не смог скачать ссылку из строки {link.get('line')} в links.txt ({site(link['url'])}), положи файл в "
            f"Reference вручную ({tail})")


def ytdlp_cmd(url: str, out_dir: Path, max_height: int = 720, max_mb: int = 200, max_dur_s: int = 600) -> list[str]:
    """Команда yt-dlp: ≤ 720p, mp4, без субтитров, комментариев, обложек и описаний; без cookies и прокси."""
    h = int(max_height)
    fmt = (f"bv*[height<={h}][ext=mp4]+ba[ext=m4a]/b[height<={h}][ext=mp4]/bv*[height<={h}]+ba/b[height<={h}]"
           f"/wv*+ba/w")
    return [sys.executable, "-m", "yt_dlp", "--no-playlist", "--no-cookies", "--no-write-subs",
            "--no-write-auto-subs", "--no-write-comments", "--no-write-info-json", "--no-write-description",
            "--no-write-thumbnail", "--no-embed-subs", "--no-embed-thumbnail", "--no-embed-metadata",
            "--no-progress", "--quiet", "--no-warnings", "--socket-timeout", "30", "--retries", "2",
            "--max-filesize", f"{int(max_mb)}M", "--match-filter", f"duration <=? {int(max_dur_s)}",
            "-f", fmt, "-S", f"res:{h},ext:mp4:m4a", "--merge-output-format", "mp4",
            "-o", str(out_dir / "ref.%(ext)s"), "--", url]


def fetch(url: str, out_dir: Path, cfg: dict | None = None, timeout: int = 300) -> Path:
    """Скачать ролик по ссылке во временную папку → путь к mp4. Не вышло — FetchFailed (коротко, без ссылки)."""
    rc = (cfg or {}).get("reference_links") or {}
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = ytdlp_cmd(url, out_dir, int(rc.get("max_height", 720)), int(rc.get("max_mb", 200)),
                    int(rc.get("max_duration_s", 600)))
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as e:
        raise FetchFailed(f"нет ответа {timeout} с") from e
    except FileNotFoundError as e:
        raise FetchFailed("yt-dlp не установлен") from e
    got = sorted((p for p in out_dir.glob("ref.*") if p.suffix.lower() in (".mp4", ".mkv", ".webm", ".mov")),
                 key=lambda p: p.stat().st_size, reverse=True)
    if r.returncode != 0 or not got:
        err = (r.stderr or r.stdout or "").strip().splitlines()
        msg = next((x for x in reversed(err) if "ERROR" in x), err[-1] if err else f"код {r.returncode}")
        if not got and r.returncode == 0:
            msg = "ролик длиннее предела или больше лимита размера — пропущен"
        raise FetchFailed(re.sub(r"https?://\S+", "<ссылка>", msg)[:200])
    return got[0]


def load(drive, cfg: dict) -> tuple[list[dict], dict, str | None]:
    """(ссылки из links.txt, состояние, ошибка чтения)."""
    st = cfg["drive"]["state"]
    try:
        text = drive.read_text(f"{cfg['drive']['reference']}/{LINKS_FILE}", "")
    except Exception as e:                               # noqa: BLE001 — нет файла/Диск занят: без ссылок
        return [], drive.read_json(f"{st}/{STATE}", {}) or {}, f"links.txt не прочитался: {type(e).__name__}"
    return parse_links(text), drive.read_json(f"{st}/{STATE}", {}) or {}, None


def save(drive, cfg: dict, state: dict) -> None:
    drive.write_json(f"{cfg['drive']['state']}/{STATE}", state)
