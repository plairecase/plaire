"""Автопостинг Plaire: очередь на Диске → Instagram Reels (сразу), TikTok (черновик в приложении)
и YouTube Shorts (через Make.com, см. scripts/youtube.py).

Отдельно от монтажа: код монтажа не трогает, на Диске работает только с папками
`_publish/queue`, `_publish/done` и файлом `_autoedit_state/publish_tokens.json`.

Очередь пишет вкладка «Plaire — публикации» в Claude (кнопка «Опубликовать»):
`_publish/queue/<id папки ролика>.json` =
  {"id", "title", "file_id", "file_name", "platforms": ["instagram","tiktok"],
   "caption_instagram", "caption_tiktok", "queued_at"}
Результат: `_publish/done/<id>.json` = {"id", "status": "posted"|"error", "results": {...}, "at"}

Команды:
  python -m scripts.publish run        — опубликовать один ролик из очереди (самый ранний)
  python -m scripts.publish run --all  — опубликовать всё из очереди
  python -m scripts.publish check      — только проверить доступы (ничего не публикует)
  python -m scripts.publish tiktok_auth --code "<адрес plaire.eu/?code=…>" — вход TikTok

Секреты (GitHub → Settings → Secrets → Actions): IG_ACCESS_TOKEN, TIKTOK_CLIENT_KEY,
TIKTOK_CLIENT_SECRET, MAKE_YOUTUBE_WEBHOOK; необязательно IG_USER_ID (по умолчанию аккаунт @plairecase).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REMOTE = "gdrive:"
QUEUE = "_publish/queue"
DONE = "_publish/done"
TOKENS = "_autoedit_state/publish_tokens.json"
WORK = Path("work/publish")
IG_USER_DEFAULT = "17841474886345397"   # @plairecase
IG_VER = "v23.0"
TT_REDIRECT = "https://plaire.eu/"
NET = ["--timeout", "60s", "--contimeout", "20s", "--low-level-retries", "10", "--retries", "3"]


def log(msg: str) -> None:
    print(msg, flush=True)


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def mask(value: str | None) -> None:
    if value and os.environ.get("GITHUB_ACTIONS"):
        print(f"::add-mask::{value}", flush=True)


# ---------------- Диск (rclone) ----------------

def rclone(*args: str, input_text: str | None = None, timeout: int = 900) -> str:
    res = subprocess.run(["rclone", *args, *NET], input=input_text, capture_output=True, text=True, timeout=timeout)
    if res.returncode != 0:
        raise RuntimeError(f"rclone {args[0]}: {res.stderr.strip()[-600:]}")
    return res.stdout


def drive_list(folder: str) -> list[dict]:
    try:
        return json.loads(rclone("lsjson", REMOTE + folder, "--files-only") or "[]")
    except RuntimeError as e:
        if "directory not found" in str(e).lower():
            return []
        raise


def drive_read(path: str) -> str | None:
    try:
        return rclone("cat", REMOTE + path)
    except RuntimeError as e:
        if "not found" in str(e).lower():
            return None
        raise


def drive_write(path: str, text: str) -> None:
    rclone("rcat", REMOTE + path, input_text=text)


def drive_delete(path: str) -> None:
    rclone("deletefile", REMOTE + path)


def drive_download_id(file_id: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    rclone("backend", "copyid", REMOTE, file_id, str(dest), timeout=1800)
    if not dest.exists() or dest.stat().st_size == 0:
        raise RuntimeError("видео не скачалось с Диска")
    return dest


# ---------------- HTTP ----------------

class ApiError(RuntimeError):
    pass


def http(method: str, url: str, *, params: dict | None = None, data: bytes | None = None, json_body=None,
         form: dict | None = None, headers: dict | None = None, timeout: int = 300) -> dict:
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    h = dict(headers or {})
    body = data
    if json_body is not None:
        body = json.dumps(json_body).encode()
        h.setdefault("Content-Type", "application/json; charset=UTF-8")
    elif form is not None:
        body = urllib.parse.urlencode(form).encode()
        h.setdefault("Content-Type", "application/x-www-form-urlencoded")
    req = urllib.request.Request(url, data=body, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            j = json.loads(raw)
        except Exception:
            j = {"raw": raw[:500]}
        raise ApiError(f"HTTP {e.code}: {json.dumps(j, ensure_ascii=False)[:600]}") from None
    try:
        return json.loads(raw) if raw.strip() else {}
    except Exception:
        return {"raw": raw[:500]}


# ---------------- Instagram ----------------

def ig_conf() -> tuple[str, str, str]:
    token = (os.environ.get("IG_ACCESS_TOKEN") or "").strip()
    if not token:
        raise ApiError("нет секрета IG_ACCESS_TOKEN")
    mask(token)
    if token.startswith("IG"):
        return token, "https://graph.instagram.com", os.environ.get("IG_USER_ID") or "me"
    return token, "https://graph.facebook.com", os.environ.get("IG_USER_ID") or IG_USER_DEFAULT


def ig_check() -> str:
    token, base, user = ig_conf()
    me = http("GET", f"{base}/{IG_VER}/{user}", params={"fields": "username", "access_token": token})
    lim = http("GET", f"{base}/{IG_VER}/{user}/content_publishing_limit",
               params={"fields": "quota_usage,config", "access_token": token})
    used = (lim.get("data") or [{}])[0].get("quota_usage", "?")
    return f"@{me.get('username', '?')}, публикаций за сутки: {used}"


def cover_public_url(cover_id: str, jid: str) -> str | None:
    """Обложка из папки ролика → JPEG 1080×1920 → `_publish/covers/<id>.jpg` с доступом по ссылке.
    Instagram сам скачивает обложку по публичному адресу (cover_url)."""
    import re
    from PIL import Image
    raw = drive_download_id(cover_id, WORK / f"{jid}_cover_src")
    jpg = WORK / f"{jid}.jpg"
    im = Image.open(raw).convert("RGB")
    if im.size != (1080, 1920):
        im = im.resize((1080, 1920), Image.LANCZOS)
    im.save(jpg, "JPEG", quality=92, optimize=True)
    raw.unlink(missing_ok=True)
    rclone("copyto", str(jpg), f"{REMOTE}_publish/covers/{jid}.jpg")
    jpg.unlink(missing_ok=True)
    link = rclone("link", f"{REMOTE}_publish/covers/{jid}.jpg").strip()
    m = re.search(r"[?&]id=([\w-]+)", link) or re.search(r"/d/([\w-]+)", link)
    if not m:
        raise RuntimeError(f"не понял ссылку на обложку: {link[:120]}")
    return f"https://drive.usercontent.google.com/download?id={m.group(1)}&export=download"


from qc.text_check import short_caption  # noqa: E402


def ig_publish(video: Path, caption: str, cover_url: str | None = None, voice: bool = False) -> dict:
    try:
        return _ig_publish(video, caption, cover_url, voice)
    except ApiError as e:
        if not cover_url:
            raise
        log(f"  Instagram с обложкой не прошёл ({str(e)[:200]}) — публикую без своей обложки")
        r = _ig_publish(video, caption, None, voice)
        r["cover"] = "не принята Instagram"
        return r


def _ig_publish(video: Path, caption: str, cover_url: str | None, voice: bool = False) -> dict:
    token, base, user = ig_conf()
    size = video.stat().st_size
    form = {"media_type": "REELS", "upload_type": "resumable", "caption": caption[:2200],
            "share_to_feed": "true", "access_token": token}
    if cover_url:
        form["cover_url"] = cover_url
    c, label = None, {}
    if voice:
        # голос в ролике — ИИ (planner/voice): ставим метку «AI info» — параметр is_ai_generated (Meta, июнь 2026). Не примет —
        # публикуем без неё и пишем об этом
        try:
            c = http("POST", f"{base}/{IG_VER}/{user}/media", form={**form, "is_ai_generated": "true"})
            label = {"ai_label": "поставлена"}
        except ApiError as e:
            log(f"  Instagram: метку «ИИ» не принял ({str(e)[:200]}) — публикую без неё")
            label = {"ai_label": "Instagram не принял — поставьте её в приложении"}
    if c is None:
        c = http("POST", f"{base}/{IG_VER}/{user}/media", form=form)
    cid, uri = c.get("id"), c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{IG_VER}/{c.get('id')}"
    if not cid:
        raise ApiError(f"Instagram не создал контейнер: {c}")
    log(f"  Instagram: контейнер {cid}, загружаю {size / 1e6:.1f} МБ")
    http("POST", uri, data=video.read_bytes(), timeout=900, headers={
        "Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size),
        "Content-Type": "application/octet-stream"})
    for _ in range(60):   # до 10 минут на обработку
        s = http("GET", f"{base}/{IG_VER}/{cid}", params={"fields": "status_code,status", "access_token": token})
        code = s.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise ApiError(f"Instagram не принял видео: {s.get('status')}")
        time.sleep(10)
    else:
        raise ApiError("Instagram обрабатывает видео дольше 10 минут")
    p = http("POST", f"{base}/{IG_VER}/{user}/media_publish", form={"creation_id": cid, "access_token": token})
    mid = p.get("id")
    link = None
    try:
        link = http("GET", f"{base}/{IG_VER}/{mid}", params={"fields": "permalink", "access_token": token}).get("permalink")
    except ApiError:
        pass
    return {"ok": True, "media_id": mid, "url": link, "cover": "своя" if cover_url else "кадр из видео", **label}


# ---------------- TikTok ----------------

def tt_keys() -> tuple[str, str]:
    k, s = (os.environ.get("TIKTOK_CLIENT_KEY") or "").strip(), (os.environ.get("TIKTOK_CLIENT_SECRET") or "").strip()
    if not k or not s:
        raise ApiError("нет секретов TIKTOK_CLIENT_KEY / TIKTOK_CLIENT_SECRET")
    mask(s)
    return k, s


def load_tokens() -> dict:
    raw = drive_read(TOKENS)
    try:
        return json.loads(raw) if raw else {}
    except Exception:
        return {}


def save_tokens(t: dict) -> None:
    drive_write(TOKENS, json.dumps(t, ensure_ascii=False, indent=1))


def tt_store(resp: dict, tokens: dict) -> str:
    if not resp.get("access_token"):
        raise ApiError(f"TikTok не выдал токен: {resp.get('error_description') or resp.get('error') or resp}")
    mask(resp["access_token"]); mask(resp.get("refresh_token"))
    tokens["tiktok"] = {"refresh_token": resp["refresh_token"], "open_id": resp.get("open_id"),
                        "scope": resp.get("scope"), "updated_at": now()}
    save_tokens(tokens)
    return resp["access_token"]


def tt_auth(code_or_url: str) -> str:
    key, secret = tt_keys()
    code = code_or_url.strip()
    if "code=" in code:
        code = urllib.parse.parse_qs(urllib.parse.urlparse(code).query).get("code", [""])[0]
    if not code:
        raise ApiError("в адресе нет code=…")
    mask(code)
    resp = http("POST", "https://open.tiktokapis.com/v2/oauth/token/", form={
        "client_key": key, "client_secret": secret, "code": code,
        "grant_type": "authorization_code", "redirect_uri": TT_REDIRECT})
    tt_store(resp, load_tokens())
    return "TikTok подключён"


def tt_access() -> str:
    key, secret = tt_keys()
    tokens = load_tokens()
    rt = (tokens.get("tiktok") or {}).get("refresh_token")
    if not rt:
        raise ApiError("TikTok не подключён: запустите действие tiktok_auth")
    mask(rt)
    resp = http("POST", "https://open.tiktokapis.com/v2/oauth/token/", form={
        "client_key": key, "client_secret": secret, "grant_type": "refresh_token", "refresh_token": rt})
    return tt_store(resp, tokens)


def tt_check() -> str:
    at = tt_access()
    u = http("GET", "https://open.tiktokapis.com/v2/user/info/", params={"fields": "display_name"},
             headers={"Authorization": f"Bearer {at}"})
    return f"{(u.get('data') or {}).get('user', {}).get('display_name', '?')}"


def tt_post(video: Path, caption: str) -> dict:
    """Direct Post: ролик сразу появляется в профиле с описанием. Пока приложение TikTok не прошло
    проверку, видимость только «Только я» (SELF_ONLY) — владелец переключает на «Все» в приложении."""
    at = tt_access()
    size = video.stat().st_size
    if size > 64 * 1024 * 1024:
        raise ApiError("видео больше 64 МБ — TikTok-загрузка одним куском не поддерживается")
    info = http("POST", "https://open.tiktokapis.com/v2/post/publish/creator_info/query/",
                headers={"Authorization": f"Bearer {at}"}, json_body={})
    opts = (info.get("data") or {}).get("privacy_level_options") or []
    privacy = "SELF_ONLY" if "SELF_ONLY" in opts or not opts else opts[-1]
    init = http("POST", "https://open.tiktokapis.com/v2/post/publish/video/init/",
                headers={"Authorization": f"Bearer {at}"},
                json_body={"post_info": {"title": caption[:2200], "privacy_level": privacy,
                                         "disable_comment": False, "disable_duet": False, "disable_stitch": False},
                           "source_info": {"source": "FILE_UPLOAD", "video_size": size,
                                           "chunk_size": size, "total_chunk_count": 1}})
    d = init.get("data") or {}
    if not d.get("upload_url"):
        raise ApiError(f"TikTok не дал адрес загрузки: {init.get('error')}")
    log(f"  TikTok: загружаю {size / 1e6:.1f} МБ (Direct Post, {privacy})")
    http("PUT", d["upload_url"], data=video.read_bytes(), timeout=900, headers={
        "Content-Type": "video/mp4", "Content-Range": f"bytes 0-{size - 1}/{size}"})
    status, fail = None, None
    for _ in range(40):
        s = http("POST", "https://open.tiktokapis.com/v2/post/publish/status/fetch/",
                 headers={"Authorization": f"Bearer {at}"}, json_body={"publish_id": d.get("publish_id")})
        sd = s.get("data") or {}
        status, fail = sd.get("status"), sd.get("fail_reason")
        if status == "PUBLISH_COMPLETE":
            break
        if status == "FAILED":
            raise ApiError(f"TikTok не опубликовал видео: {fail}")
        time.sleep(6)
    note = ("в профиле @plaire с видимостью «Только я» — откройте ролик → … → Настройки конфиденциальности → «Все»"
            if privacy == "SELF_ONLY" else "опубликовано")
    return {"ok": True, "publish_id": d.get("publish_id"), "status": status, "privacy": privacy,
            "url": "https://www.tiktok.com/@plaire", "note": note}


def tiktok(video: Path, caption: str) -> dict:
    """По умолчанию черновик во «Входящих» (работает с открытым аккаунтом без проверки приложения).
    TIKTOK_MODE=direct — прямая публикация; до проверки приложения TikTok разрешает её только
    закрытым аккаунтам, поэтому при этой ошибке — автоматически черновик."""
    if (os.environ.get("TIKTOK_MODE") or "inbox").strip().lower() == "direct":
        try:
            return tt_post(video, caption)
        except ApiError as e:
            if "unaudited_client" not in str(e):
                raise
            log("  TikTok: прямая публикация недоступна до проверки приложения — отправляю черновиком")
    return tt_upload(video)


def tt_upload(video: Path) -> dict:
    at = tt_access()
    size = video.stat().st_size
    if size > 64 * 1024 * 1024:
        raise ApiError("видео больше 64 МБ — TikTok-загрузка одним куском не поддерживается")
    init = http("POST", "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/",
                headers={"Authorization": f"Bearer {at}"},
                json_body={"source_info": {"source": "FILE_UPLOAD", "video_size": size,
                                           "chunk_size": size, "total_chunk_count": 1}})
    d = init.get("data") or {}
    if not d.get("upload_url"):
        raise ApiError(f"TikTok не дал адрес загрузки: {init.get('error')}")
    log(f"  TikTok: загружаю {size / 1e6:.1f} МБ")
    http("PUT", d["upload_url"], data=video.read_bytes(), timeout=900, headers={
        "Content-Type": "video/mp4", "Content-Range": f"bytes 0-{size - 1}/{size}"})
    # ждём до 10 минут (100 × 6 с). Видео уже загружено: если TikTok ещё обрабатывает его — это не ошибка,
    # черновик придёт позже (03.12 пришёл после 3 минут, а отчёт написал «ошибка»). Ошибка — только FAILED.
    status = None
    for _ in range(100):
        s = http("POST", "https://open.tiktokapis.com/v2/post/publish/status/fetch/",
                 headers={"Authorization": f"Bearer {at}"}, json_body={"publish_id": d.get("publish_id")})
        status = (s.get("data") or {}).get("status")
        if status in ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE"):
            break
        if status == "FAILED":
            raise ApiError(f"TikTok не принял видео: {(s.get('data') or {}).get('fail_reason')}")
        time.sleep(6)
    if status not in ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE"):
        log(f"  TikTok: видео загружено, TikTok ещё обрабатывает его (статус {status}) — черновик придёт позже")
        return {"ok": True, "publish_id": d.get("publish_id"), "status": status,
                "note": "видео загружено, TikTok ещё обрабатывает — черновик придёт во «Входящие» TikTok; "
                        "откройте приложение и нажмите «Опубликовать» (повторно не отправляйте — будет дубль)"}
    return {"ok": True, "publish_id": d.get("publish_id"), "status": status,
            "note": "черновик во «Входящих» TikTok — откройте приложение и нажмите «Опубликовать»"}


# ---------------- Очередь ----------------

def run(publish_all: bool) -> int:
    files = sorted((f for f in drive_list(QUEUE) if f["Name"].endswith(".json")), key=lambda f: f.get("ModTime", ""))
    if not files:
        log("Очередь пуста.")
        return 0
    jobs = []
    for f in files:
        try:
            jobs.append((f, json.loads(drive_read(f"{QUEUE}/{f['Name']}") or "{}")))
        except Exception as e:
            log(f"⚠️ {f['Name']}: не читается ({e}) — пропускаю")
    jobs.sort(key=lambda x: x[1].get("queued_at") or x[0].get("ModTime", ""))
    if not publish_all:
        jobs = jobs[:1]
    failed = 0
    for f, job in jobs:
        jid = job.get("id") or f["Name"][:-5]
        log(f"▶ {job.get('title') or jid}: {', '.join(job.get('platforms') or [])}")
        results: dict = {}
        try:
            video = drive_download_id(job["file_id"], WORK / f"{jid}.mp4")
        except Exception as e:
            results["download"] = {"ok": False, "error": str(e)}
            video = None
        import re as _re
        moji = _re.compile("[\u00c3\u00c2][\u0080-\u00ff]|\u00f0[\u0080-\u00bf]|\u00e2\u20ac|\ufffd")
        bad_caps = [k for k in ("caption_instagram", "caption_tiktok", "caption_youtube") if moji.search(job.get(k) or "")]
        if bad_caps:
            results["caption"] = {"ok": False, "error": "в описании испорченные символы — исправьте текст во вкладке и опубликуйте снова"}
            log(f"  описание испорчено ({', '.join(bad_caps)}) — не публикую")
            video.unlink(missing_ok=True) if video else None
            video = None
        cover_url, voice = None, bool(job.get("voice"))     # voice: true ставит вкладка, если в папке ролика есть ai_voice.txt
        if video and job.get("cover_id") and "instagram" in (job.get("platforms") or []):
            try:
                cover_url = cover_public_url(job["cover_id"], jid)
                log("  обложка готова")
            except Exception as e:
                log(f"  обложка не подготовилась: {str(e)[:200]}")
        if video:
            for p in job.get("platforms") or []:
                try:
                    if p == "instagram":
                        results[p] = ig_publish(video, short_caption(job.get("caption_instagram") or ""), cover_url, voice)
                    elif p == "tiktok":
                        results[p] = tiktok(video, short_caption(job.get("caption_tiktok") or ""))
                        if voice:                          # в черновик метку по API не передать — ставит человек при публикации
                            results[p]["ai_label"] = "Есть ИИ-голос: включи метку AI-generated content"
                    elif p == "youtube":
                        from scripts import youtube
                        results[p] = youtube.publish(video, short_caption(job.get("caption_youtube") or job.get("caption_tiktok") or ""),
                                                     jid, WORK, voice=voice)
                    else:
                        results[p] = {"ok": False, "error": "неизвестная площадка"}
                except Exception as e:
                    results[p] = {"ok": False, "error": str(e)[:600]}
                log(f"  {p}: {'OK' if results[p].get('ok') else 'ошибка — ' + results[p].get('error', '')}"
                    + (f"; метка ИИ: {results[p]['ai_label']}" if results[p].get("ai_label") else ""))
            video.unlink(missing_ok=True)
        ok = bool(results) and all(r.get("ok") for r in results.values())
        failed += 0 if ok else 1
        drive_write(f"{DONE}/{jid}.json", json.dumps(
            {"id": jid, "status": "posted" if ok else "error", "results": results, "at": now(),
             "platforms": job.get("platforms")}, ensure_ascii=False, indent=1))
        drive_delete(f"{QUEUE}/{f['Name']}")
    return 1 if failed else 0


def tiktok_diag(ids: list[str]) -> int:
    key, secret = tt_keys()
    tokens = load_tokens()
    rt = (tokens.get("tiktok") or {}).get("refresh_token")
    mask(rt)
    resp = http("POST", "https://open.tiktokapis.com/v2/oauth/token/", form={
        "client_key": key, "client_secret": secret, "grant_type": "refresh_token", "refresh_token": rt})
    log(f"Права токена: {resp.get('scope')}")
    at = tt_store(resp, tokens)
    H = {"Authorization": f"Bearer {at}"}
    try:
        u = http("GET", "https://open.tiktokapis.com/v2/user/info/",
                 params={"fields": "open_id,display_name,username,is_verified"}, headers=H)
        log(f"Аккаунт: {json.dumps((u.get('data') or {}).get('user'), ensure_ascii=False)}")
    except ApiError as e:
        log(f"Аккаунт: {e}")
    try:
        ci = http("POST", "https://open.tiktokapis.com/v2/post/publish/creator_info/query/", headers=H, json_body={})
        log(f"creator_info: {json.dumps(ci, ensure_ascii=False)[:800]}")
    except ApiError as e:
        log(f"creator_info: {e}")
    for pid in ids:
        try:
            st = http("POST", "https://open.tiktokapis.com/v2/post/publish/status/fetch/", headers=H,
                      json_body={"publish_id": pid})
            log(f"Статус {pid}: {json.dumps(st, ensure_ascii=False)[:600]}")
        except ApiError as e:
            log(f"Статус {pid}: {e}")
    return 0


def check() -> int:
    bad = 0
    for name, fn in (("Instagram", ig_check), ("TikTok", tt_check)):
        try:
            log(f"{name}: OK — {fn()}")
        except Exception as e:
            bad += 1
            log(f"{name}: НЕТ — {e}")
    hook = (os.environ.get("MAKE_YOUTUBE_WEBHOOK") or "").strip()
    log(f"YouTube (Make): {'OK — вебхук задан' if hook.startswith('https://') else 'НЕТ — добавьте секрет MAKE_YOUTUBE_WEBHOOK'}")
    log(f"Очередь: {len(drive_list(QUEUE))} файл(ов)")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["run", "check", "tiktok_auth", "tiktok_url", "tiktok_diag"])
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--code", default="")
    a = ap.parse_args()
    if a.action == "run":
        return run(a.all)
    if a.action == "check":
        return check()
    if a.action == "tiktok_diag":
        return tiktok_diag([x for x in a.code.split(",") if x.strip()])
    if a.action == "tiktok_url":
        key, _ = tt_keys()
        log("Откройте ссылку, войдите в @plaire и разрешите доступ, потом скопируйте адрес plaire.eu/?code=… :")
        log("https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode({
            "client_key": key, "scope": "user.info.basic,video.upload,video.publish", "response_type": "code",
            "redirect_uri": TT_REDIRECT, "state": "plaire"}))
        return 0
    try:
        log(tt_auth(a.code))
        return 0
    except Exception as e:
        log(f"TikTok: ошибка входа — {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
