"""Вечерний запуск ИИ-агентов (задание 17.12 §4): сценарист → проверки кода → критик → (≤ 1 доработка)
→ `_autoedit_state/agents/chosen/<завтра>.json`. Раз в 14 дней — разведчик.

    python -m agents.evening --mode evening    # по расписанию: работает, только если agents.enabled или agents.shadow
    python -m agents.evening --mode measure    # этап 1: по одному реальному вызову сценариста, критика и разведчика
    python -m agents.evening --mode scout      # только разведчик (+ профиль стиля референсов)
    python -m agents.evening --mode style      # только профиль стиля референсов (без Claude, бесплатно)
    python -m agents.evening --mode calibrate  # подбор порога склеек на наших роликах (без Claude)
    python -m agents.evening --pick "2026-12-27=nice@fountain 2026-12-28=dressed"   # сценарии из запаса, выбранные руками

Любой сбой агента не роняет утренний ролик: нет файла chosen — утром работает шаблон daily_format.
Отчёт — work/agents_report.md (без ID файлов Диска и без ключей: репозиторий публичный).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"
sys.path.insert(0, str(ROOT))

from agents import bank, critic, formats as fm, llm, writer  # noqa: E402
from agents import checks as chk  # noqa: E402
from agents import scenes as scenes_mod  # noqa: E402
from agents import similarity as sim  # noqa: E402
from audio import live_voice  # noqa: E402
from planner import first as first_mod  # noqa: E402
from planner import problem, scheme, voice  # noqa: E402


def inventory(shots: list[dict], recent_files: set) -> dict:
    """{цвет: {мир: {need: (свежих дублей, всех дублей, самый длинный план, с)}}} — по файлам, как монтажёр."""
    from agents.beats import NEEDS
    from agents.caster import EDGE, case_big
    out: dict = {}
    for colour in ("cognac", "black"):
        for w in fm.WORLDS:
            row = {}
            for nd, test in NEEDS.items():
                if nd == "any":
                    continue
                ok = [s for s in shots if s["shot"]["vision"].get("color") == colour
                      and s["shot"]["vision"].get("world") == w and s["shot"]["vision"].get("focus_ok") is not False
                      and case_big(s) and test(s)]
                files = {s["file"]["name"] for s in ok}
                if files:
                    # длина бита не больше годного плана: самый длинный план вида (без краёв дубля), с
                    longest = max(s["shot"]["dur"] - 2 * EDGE for s in ok)
                    row[nd] = (len(files - recent_files), len(files), round(longest, 1))
            if row:
                out.setdefault(colour, {})[w] = row
    return out


def recent_patterns(archive: list[dict], last: int) -> list[dict]:
    """Последние ролики как паттерны (правило 03.12: полные тексты прошлых хуков сценаристу не показываем)."""
    out = []
    for r in [x for x in archive if not x.get("deleted")][-last:]:
        out.append({"date": r.get("date"), "format": r.get("format"), "mechanic": r.get("hook_mechanic"),
                    "hook_pattern": sim.construction(r.get("hook") or ""),
                    "structure": r.get("structure") or [],
                    "caption_pattern": sim.construction(sim.first_line(r.get("caption_tt") or ""))[:70],
                    "published": any((r.get("published") or {}).values())})
    return out


def hook_words(archive: list[dict], last: int, top: int = 12) -> list[tuple[str, int]]:
    """Слова, которые чаще всего были в хуках и первых строках подписей последних роликов (без слов продукта).
    Сценарист видит только слова и счёт, не тексты (правило 03.12), — чтобы не строить хук вокруг того же."""
    from collections import Counter
    c = Counter()
    for r in [x for x in archive if not x.get("deleted")][-last:]:
        words = set(sim.norm((r.get("hook") or "") + " " + sim.first_line(r.get("caption_tt") or "")).split())
        c.update(w for w in words if len(w) > 2 and w not in sim.FUNC
                 and w not in {"condom", "condoms", "case", "cases", "plaire"})
    return [(w, n) for w, n in c.most_common(top) if n >= 2]


def owner_view(archive: list[dict], last: int = 30) -> dict:
    """Решения владельца во вкладке публикаций: сколько роликов формата/механики опубликовано (последние 30)."""
    rec = [x for x in archive if not x.get("deleted")][-last:]
    by: dict = {}
    for r in rec:
        k = r.get("format") or "studio3d"
        a, b = by.get(k, (0, 0))
        by[k] = (a + bool(any((r.get("published") or {}).values())), b + 1)
    return {f"format {k}": f"published {a} of {b}" for k, (a, b) in sorted(by.items())}


def load_state(drive, cfg: dict, day: dt.date | None = None) -> dict:
    from analyze import drive as _d  # noqa: F401 — тот же модуль, что передан
    from scripts.make_videos import load_shots
    st = cfg["drive"]["state"]
    from planner import visible as vis
    from qc import inside
    if hasattr(drive, "soon"):                           # всё, что ниже читается по очереди, — сразу (analyze/drive)
        for name in ("clips_index.json", "3d_library/manifest.json", "used.json", vis.MEMORY, inside.MAP, "editor_lessons.json",
                     "agents/trends.json", "agents/reference_notes.json", "agents_budget.json", bank.MEMORY, "calendar.json"):
            drive.soon("read_json", f"{st}/{name}")
    scheme.use(cfg)                                      # с чего ролик может начаться — как утром
    first_mod.use(cfg)                                       # и первая секунда (бриф 01.01.2027)
    index = drive.read_json(f"{st}/clips_index.json", {})
    shots = load_shots(index, cfg) if index else []
    try:                                                 # 3D-сцены, которые бывают серединой ролика, — те же, что утром
        from planner import story
        from render3d.library_plan import daily_clips
        bc = (cfg.get("3d") or {}).get("blender") or {}
        story.use(daily_clips(drive.read_json(f"{st}/3d_library/manifest.json", {}) or {}, bool(bc.get("twin"))) if bc.get("use_library", True) else {})
    except Exception as e:                               # noqa: BLE001 — без библиотеки сцены дня целиком из съёмки
        print(f"  3D-библиотека вечером недоступна: {type(e).__name__}", flush=True)
    # планы, где утренняя проверка «чехол в кадре» чехла не нашла, — вечером не берём: тень 20–21.12 — вечером
    # кадров «хватало», утром монтаж их отбрасывал, и сценарий агентов не вставал (0 из 3)
    used = drive.read_json(f"{st}/used.json", {"days": []}) or {"days": []}
    if day:                                              # сценарий пишем заранее — готовые фильмы до этого дня ещё не вышли
        try:
            from planner import release
            was = used.get("days") or []
            used = {**used, "days": release.in_order([*was, *release.ahead(cfg, was, index, shots, day, release.AtOnce(drive, cfg))])}
        except Exception as e:                           # noqa: BLE001 — без них вечер работает как раньше
            print(f"  готовые ролики рядом с {day} не учтены: {type(e).__name__}", flush=True)
    no_case = vis.remembered_bad(drive.read_json(f"{st}/{vis.MEMORY}", {}), dt.datetime.now(dt.timezone.utc).date())
    if voice.live(voice.settings(cfg)):                  # какие шутки запаса начитаны живым голосом
        live_voice.load(drive, cfg)
    n_all = len(shots)
    # Блок 1: карта кадров «внутри видно / движение» (её считает утренний монтаж) — для проверки хука-доказательства.
    # По её меткам чехол в плане виден (≥ 90 % кадров) — план годен, даже если цветовой детектор раньше его не
    # нашёл (тест 21.12: IMG_1955 — чёрный чехол на фоне чёрных часов, «чехол виден 0 %»)
    if (cfg.get("qc") or {}).get("gates"):              # как утром: ворота выключены — и вечер их не требует
        try:
            inside.merge(shots, (drive.read_json(f"{st}/{inside.MAP}", {}) or {}).get("shots") or {})
            no_case = {i for i in no_case
                       if not any(s["shot"]["id"] == i and (inside.seen_share(s["shot"].get("inside")) or 0)
                                  >= vis.MIN_SEEN for s in shots)}
        except Exception:                                # noqa: BLE001 — без карты вечер проверяет как раньше
            pass
    shots = [s for s in shots if s["shot"]["id"] not in no_case]
    try:
        raw = drive._run("cat", f"{drive.REMOTE}{st}/archive/index.jsonl", missing_ok=True) or ""
    except Exception:                                    # noqa: BLE001
        raw = ""
    archive = sorted((json.loads(x) for x in raw.splitlines() if x.strip()), key=lambda r: (r.get("date", ""), r.get("id", "")))
    return {"shots": shots, "archive": archive, "no_case": n_all - len(shots),
            "used": used,
            "lessons": drive.read_json(f"{st}/editor_lessons.json", {}),
            "trends": drive.read_json(f"{st}/agents/trends.json", {}),
            "ref_notes": drive.read_json(f"{st}/agents/reference_notes.json", {}),
            "budget": drive.read_json(f"{st}/agents_budget.json", {}),
            "bank": drive.read_json(f"{st}/{bank.MEMORY}", {}) or {},
            "calendar": drive.read_json(f"{st}/calendar.json", None),
            "stats": read_stats(drive, cfg, archive)}


def read_stats(drive, cfg: dict, archive: list[dict]) -> dict:
    """Блок 3: выгрузки статистики TikTok / Instagram из папки Диска «Статистика» (кладёт владелец) → stats.json.
    Только чтение папки владельца; нет файлов — пусто, сценарист работает как раньше."""
    from agents import stats
    st = cfg["drive"]["state"]
    try:
        res = stats.collect(drive, cfg, archive, WORK)
    except Exception as e:                               # noqa: BLE001 — статистика не роняет вечер
        print(f"  статистика: не прочиталась ({str(e)[:80]})", flush=True)
        return {}
    if res.get("files"):
        print(f"  статистика: файлов {len(res['files'])}, постов {res['posts']}, наших роликов найдено "
              f"{len(res['matched'])}", flush=True)
        try:
            drive.write_json(f"{st}/{stats.OUT}", res)
        except Exception:                                # noqa: BLE001
            pass
    return res


def make_brief(cfg: dict, state: dict, day: dt.date) -> tuple[dict, dict]:
    from agents import lessons as lessons_mod
    from agents import scout
    days = state["used"].get("days", [])
    recent_files = set()
    by_id = {s["file"].get("id"): s["file"]["name"] for s in state["shots"]}
    for d in days:
        if d.get("date", "") >= (day - dt.timedelta(days=4)).isoformat():
            recent_files |= {by_id.get(str(x).split("#")[0]) for x in d.get("shots", [])} - {None}
    opts = fm.options(cfg, state["shots"], days, day, state.get("near"))
    last = int((cfg.get("agents") or {}).get("archive_last", 30))
    pain = bank.problem_turn(cfg, state.get("bank") or {}, days, day)
    # первая секунда — кошелёк (planner/problem): день выпал на него — агенты видят отдохнувшие начала, в остальные дни их как будто нет
    openers, calm = problem.offer(days, day, pain, state.get("bank")), problem.scenes(opts["scenes"])
    if openers and calm:
        opts = {**opts, "scenes": calm}
    brief = {"date": day.isoformat(), "weekday": day.strftime("%A"), "allowed": opts["allowed"], "openers": openers if calm else [],
             "hook_words": hook_words(state["archive"], last),
             "problem": pain,                            # каждый второй — с проблемы зрителя
             "need_studio3d": opts["need_studio3d"], "blocked": opts["blocked"], "avoid_world": opts["avoid_world"],
             # что показать завтра: сцены (agents/scenes); дубли не просмотрены — места из разрешённых, без дубля
             "scenes": opts["scenes"] or scenes_mod.plain(opts["allowed"], fm.WORLD_EN),
             "closers": closers(state["archive"]), "middles": middles(state["archive"]), "inventory": inventory(state["shots"], recent_files),
             "recent": recent_patterns(state["archive"], last),
             "lessons": lessons_mod.rates((state["lessons"] or {}).get("items") or []),
             "trends": scout.hints(state["trends"], state["ref_notes"]),
             "owner": owner_view(state["archive"], last),
             # Блок 3: цифры из выгрузок владельца (TikTok / Instagram) — лучшие и слабые ролики паттернами
             "results": (state.get("stats") or {}).get("brief") or [],
             # Блок 2 (21.12): в ролике дня хук + до 2 надписей — сценарист пишет столько, монтажёр больше не покажет
             "sparse_text": bool((cfg.get("block2") or {}).get("enabled"))}
    return brief, opts


def closers(archive: list[dict]) -> list[str]:
    """Развязки последних роликов: сценарист их не повторяет (это не хуки — их показывать можно)."""
    real = [r for r in archive if r.get("origin") != "test"]
    got = [(r.get("on_screen") or [""])[-1] for r in real[-chk.CLOSERS:] if len(r.get("on_screen") or []) >= 3 and not r.get("deleted")]
    return list(dict.fromkeys(t.replace(" / ", " ").strip() for t in got if t and t.strip()))[-10:]


def middles(archive: list[dict]) -> list[str]:
    """Вторые строки последних роликов — сценарист не повторяет и их."""
    real = [r for r in archive if r.get("origin") != "test"]
    return [r["on_screen"][1].replace(" / ", " ").strip() for r in real[-chk.MIDDLES:] if len(r.get("on_screen") or []) >= 3 and r["on_screen"][1]]


def critic_lines(archive: list[dict], last: int = 12) -> list[str]:
    return [f"- {r['date']} | {r.get('format') or '-'} | {r.get('mechanic') or '-'} | {r['hook_pattern']} | "
            f"{' → '.join(r['structure'])}" for r in recent_patterns(archive, last)]


TRIES = 12                # столько раз примеряем к съёмке строки одного кандидата


def settle(raw: dict, cfg: dict, state: dict, brief: dict, day: dt.date, i: int) -> tuple[list[str], dict, dict, str]:
    """Кандидат теми из своих строк, что проходят проверки кода: одна длинная фраза — не повод терять весь сценарий (23.12:
    так выбывали два из трёх). → (причины, кандидат, сценарий, почему не как написано)."""
    limits = next((x.get("room") for x in brief["scenes"] if x["id"] == str(raw.get("scene") or "").strip()), None)
    first, tries = None, 0
    for w in writer.wordings(raw, limits):
        c = problem.settled(writer.expand(w, cfg, brief["scenes"]), brief.get("openers"))
        errs, sc = chk.check(c, writer.to_script(c, cfg, day, i), cfg, state["shots"], brief["allowed"], state["archive"])
        if not errs:
            return [], c, sc, "; ".join(first[0][:2]) if first else ""
        first = first or (errs, c, sc)
        tries += errs[0].startswith("нет кадров")
        if tries >= TRIES:
            break
    return (*first, "")


def run_writer_critic(client, spend: llm.Spend, cfg: dict, state: dict, day: dt.date, batch: bool,
                      log: list[str]) -> dict:
    """→ запись chosen (или с winner = None и причиной)."""
    from analyze.vision import VisionError  # noqa: F401
    brand = json.loads((ROOT / "brand.json").read_text(encoding="utf-8"))
    brief, opts = make_brief(cfg, state, day)
    state = {**state, "openers": brief["openers"]}
    log.append(f"Разрешено на {day}: {len(brief['allowed'])} сочетаний формат/цвет/мир; "
               f"заблокировано ротацией: {', '.join(brief['blocked']) or 'нет'}"
               + ("; нужен studio3d (не было неделю)" if brief["need_studio3d"] else ""))
    if opts["scenes"]:
        for x in (state.get("stats") or {}).get("starts") or []:
            log.append(f"Статистика, {x}")
        log.append("Сцены на завтра: " + ", ".join(f"{x['id']} ({x['color']})" for x in opts["scenes"]))
        if early := [x["id"] for x in opts["scenes"] if x.get("early")]:
            log.append("Первая секунда: отдохнули только перчатки — взяты самые давние сцены из жизни: " + ", ".join(early))
    if first_mod.why():
        log.append(f"Первая секунда: сценарий по старым правилам — {first_mod.why()}")
    out = {"date": day.isoformat(), "created": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "winner": None, "script": None, "candidates": [], "eliminated": [], "shoot": opts["shoot"],
           "ideas_for_editor": [], "critic": None, "refined": False}
    if not brief["allowed"]:
        out["why"] = "ни один формат не выполним — завтра шаблон daily_format"
        return out
    t0 = time.time()
    res, via = writer.write(client, spend, cfg, brand, brief, batch=batch)
    log.append(f"Сценарист: кандидатов {len(res.get('candidates') or [])} за {time.time() - t0:.0f} с ({via})")
    out["ideas_for_editor"] = res.get("ideas_for_editor") or []
    passed = []
    for i, c in enumerate(res.get("candidates") or []):
        errs, c, sc, why = settle(c, cfg, state, brief, day, i)
        if why:
            log.append(f"{sc['id']}: взяты его запасные строки " + " → ".join(f"«{b['on_screen']}»" for b in sc["beats"][:3]) + f" (как написано — {why})")
        out["candidates"].append({"id": sc["id"], "format": c.get("format"), "color": c.get("color"),
                                  "world": c.get("world"), "hook": sc["hook"]["text"][0],
                                  "mechanic": c.get("hook_mechanic"), "passed": not errs, "errors": errs[:6],
                                  "script": sc, "raw": c.get("as_written") or c})
        if errs:
            out["eliminated"].append(f"{sc['id']}: " + "; ".join(errs[:4]))
        else:
            passed.append((c, sc))
    log.append(f"Проверки кода: прошли {len(passed)} из {len(out['candidates'])}")
    # запас готовых сценариев (agents/bank): до двух — к критику вместе с кандидатами сценариста, в том же вызове
    b_cfg = bank.settings(cfg)
    stock = bank.offer(cfg, state, day, bank.where(brief["allowed"]), int(b_cfg.get("per_day", 2)), opts["scenes"]) if b_cfg else []
    for c, sc in stock:
        out["candidates"].append({"id": sc["id"], "format": c["format"], "color": c["color"], "world": c["world"],
                                  "hook": sc["hook"]["text"][0], "mechanic": c["hook_mechanic"], "passed": True,
                                  "errors": [], "script": sc, "raw": c})
        passed.append((c, sc))
    if stock:
        out["bank_offered"] = [sc["bank"] for _, sc in stock]
        log.append("Из запаса — к критику: " + ", ".join(f"«{sc['bank']}»" for _, sc in stock))
    if brief["problem"] is not None:                     # чей сегодня день: роликов с проблемы или остальных (bank.problem_turn)
        own = [x for x in passed if bool(x[1].get("problem")) == brief["problem"]]
        log.append(("Сегодня очередь ролика, который начинается с проблемы" if brief["problem"] else "Прошлый ролик начинался с проблемы — сегодня другой")
                   + (f": к критику {len(own)} из {len(passed)}" if own else " — таких сценариев нет, выбираем из всех"))
        passed = own or passed
    if brief["openers"]:                                 # и чья первая секунда: кошелька — если под него есть что показать
        own = [x for x in passed if x[1].get("opener")]
        log.append("Первая секунда — кошелёк: начала " + ", ".join(problem.name(x["id"]) for x in brief["openers"])
                   + (f"; к критику {len(own)} из {len(passed)}" if own else " — ни один сценарий под них не встал, ролик обычный"))
        passed = own or passed
    if not passed:
        out["why"] = "все кандидаты выбыли на проверках кода — завтра шаблон daily_format"
        return out
    t0 = time.time()
    dec, via = critic.judge(client, spend, cfg, [s for _, s in passed], critic_lines(state["archive"]), batch=batch)
    log.append(f"Критик: " + (f"победитель {dec['winner']}" if dec["winner"] else f"лучший {dec.get('best') or '—'}")
               + f" — {dec['total']} из 21 за {time.time() - t0:.0f} с ({via})")
    out["critic"] = {k: dec.get(k) for k in ("winner", "best", "total", "weak", "asks", "scores", "why")}
    best = dec["winner"] or dec.get("best")
    if not best or (not dec["winner"] and not dec["asks"]):
        out["why"] = dec["why"]
        return out
    c_win, s_win = next((c, s) for c, s in passed if s["id"] == best)
    if dec["asks"] and not s_win.get("bank"):            # не больше одной доработки сценария в день (§6)
        try:
            c2 = writer.refine(client, spend, cfg, brand, brief, c_win, dec["asks"], batch=batch)
            if c2:
                errs2, c2, s2, _ = settle(c2, cfg, state, brief, day, int(s_win["id"].split("_ai")[1].split("_")[0]) - 1)
                if errs2:
                    log.append("Доработка не прошла проверки кода — " + ("берём кандидата как есть: " if dec["winner"]
                                                                        else "") + "; ".join(errs2[:3]))
                elif dec["winner"]:
                    c_win, s_win, out["refined"] = c2, s2, True
                    log.append("Доработка сценариста принята")
                else:
                    # исходный кандидат был ниже порога: доработку оценивает критик (одна повторная оценка)
                    dec2, via2 = critic.judge(client, spend, cfg, [s2], critic_lines(state["archive"]), batch=batch)
                    log.append(f"Доработка: критик {dec2['total']} из 21 ({via2})")
                    out["critic_refined"] = {k: dec2.get(k) for k in ("winner", "total", "weak", "scores", "why")}
                    if dec2["winner"]:
                        c_win, s_win, out["refined"], dec = c2, s2, True, dec2
                        log.append("Доработка прошла порог — берём её")
        except (llm.AgentOff, llm.AgentFailed) as e:
            log.append(f"Доработка не сделана: {e}")
    if not dec["winner"]:
        out["why"] = dec["why"] + (" (доработка не помогла)" if out.get("critic_refined") else "")
        return out
    s_win = {**s_win, "critic_scores": {k: (v or {}).get("score") for k, v in dec["scores"][dec["winner"]].items()
                                        if k in critic.CRITERIA},
             "novelty_score": ((dec["scores"][dec["winner"]].get("novelty") or {}).get("score"))}
    s_win = voice.judged(s_win, dec["scores"][dec["winner"]])                  # озвучить ли: решает утренняя сборка (planner/voice)
    out.update(winner=s_win["id"], script=s_win)
    return out


MAX_ATTEMPTS = 2          # попыток сценария на один день без победителя (ручной запуск + вечер); --force — ещё


def attempts_of(chosen: dict) -> int:
    """Сколько раз уже писали сценарий на этот день (записи до 18.12 без поля — одна попытка)."""
    return int(chosen.get("attempts") or 1)


def report(out: dict, spend: llm.Spend, log: list[str], scout_res: dict | None, mode: str) -> str:
    L = [f"# ИИ-агенты: {('замер (этап 1)' if mode == 'measure' else 'вечерний запуск')} — сценарий на {out.get('date')}", ""]
    L += [f"- {x}" for x in log]
    L += ["", "## Расход", "", "| агент | модель | режим | вход | кэш чтение | кэш запись | выход | поиски | $ |",
          "|---|---|---|---|---|---|---|---|---|"]
    for r in spend.rows:
        L.append(f"| {r['who']} | {r['model']} | {r['via']} | {r['input_tokens']} | {r['cache_read_input_tokens']} | "
                 f"{r['cache_creation_input_tokens']} | {r['output_tokens']} | {r['web_search_requests']} | {r['usd']:.4f} |")
    L += ["", spend.summary(), ""]
    if out.get("script"):
        sc = out["script"]
        L += ["## Победитель", "", f"**{sc['id']}** · формат {sc.get('format')} · {sc.get('color')} · "
              + (f"сцена {sc['scene']} · " if sc.get("scene") else f"мир {sc.get('world') or 'студия → улица'} · ")
              + (f"{out['critic']['total']} из 21" if out.get("critic") else "без критика")
              + (f" · из запаса «{sc['bank']}»" if sc.get("bank") else "")
              + (" · после доработки" if out.get("refined") else ""), "",
              f"Хук ({sc['hook'].get('mechanic')}): «{sc['hook']['text'][0]}»", ""]
        L += [f"{b['n']}. {b['role']} [{(b.get('shot_need') or {}).get('need', 'луп')}, {b['beats'][1] - b['beats'][0] + 1} долей]"
              + (f": «{b['on_screen']}»" if b.get("on_screen") else "") for b in sc["beats"]]
        L += ["", "TikTok:", "```", (sc.get("captions") or {}).get("tiktok", ""), "```", "Instagram:", "```",
              (sc.get("captions") or {}).get("instagram", ""), "```", f"Закреплённый: {(sc.get('captions') or {}).get('pinned_comment', '')}", ""]
    else:
        L += ["## Победителя нет", "", out.get("why") or "—", ""]
    if out.get("critic"):
        L += ["## Оценки критика", "", "| кандидат | " + " | ".join(critic.CRITERIA) + " | сумма |",
              "|---|" + "---|" * (len(critic.CRITERIA) + 1)]
        for cid, row in (out["critic"].get("scores") or {}).items():
            L.append(f"| {cid} | " + " | ".join(str((row.get(k) or {}).get("score", "")) for k in critic.CRITERIA)
                     + f" | {critic.total(row)} |")
        for cid, row in (out["critic"].get("scores") or {}).items():
            L += [f"", f"**{cid}**: " + "; ".join(f"{k} — {(row.get(k) or {}).get('why', '')}" for k in critic.CRITERIA)]
        if out["critic"].get("asks"):
            L += ["", "Просьбы критика: " + "; ".join(out["critic"]["asks"])]
        cr = out.get("critic_refined") or {}
        for cid, row in (cr.get("scores") or {}).items():
            L += ["", f"После доработки — **{cid}**: {critic.total(row)} из 21 (" + ", ".join(
                f"{k} {(row.get(k) or {}).get('score', '')}" for k in critic.CRITERIA) + ")"]
    if out.get("candidates"):
        L += ["", "## Кандидаты", ""]
        for c in out["candidates"]:
            L.append(f"- {c['id']} — {c['format']}, {c['color']}, {c['world']}, {c['mechanic']}: «{c['hook']}» — "
                     + ("прошёл проверки кода" if c["passed"] else "выбыл: " + "; ".join(c["errors"][:3])))
    if out.get("shoot"):
        L += ["", "## Для форматов не хватает кадров — снять", ""] + [f"- {x}" for x in out["shoot"][:12]]
    if out.get("ideas_for_editor"):
        L += ["", "## Идеи сценариста для монтажёра (пока не умеет)", ""] + [f"- {x}" for x in out["ideas_for_editor"][:8]]
    if scout_res:
        L += ["", "## Разведчик", ""]
        L += [f"- {r.get('mechanic')} · {r.get('structure')} · {r.get('technique')} — {r.get('note')} "
              f"({'умеем' if r.get('can_do') else 'не умеем'}; {r.get('source')})" for r in scout_res.get("recipes") or []]
        if scout_res.get("editor_todo"):
            L += ["", "Доработки монтажёра (решает владелец):"] + [f"- {x}" for x in scout_res["editor_todo"]]
        L.append(f"\nReference: новых разобрано {scout_res.get('reference_new', 0)}, всего в кэше "
                 f"{scout_res.get('reference_total', 0)}")
        lk = scout_res.get("links") or {}
        if lk.get("total"):
            L.append(f"Ссылки links.txt: всего {lk['total']}, новых разобрано {lk.get('new', 0)}")
        L += [f"- {x}" for x in lk.get("lines") or []]
        if scout_res.get("errors"):
            L += ["", "Ошибки разведчика: " + "; ".join(scout_res["errors"])]
    return "\n".join(L) + "\n"


def style_mode(mode: str, cfg: dict, days: int = 10) -> int:
    """mode: style — профиль стиля референсов; mode: calibrate — порог склеек на наших роликах. Без Claude.
    Отчёт — work/style_report.md (в ветку autoedit-reports как agents/style.md): только числа, без имён файлов и
    ссылок владельца."""
    import os

    from agents import style_profile
    from analyze import drive
    WORK.mkdir(exist_ok=True)
    today = dt.datetime.now(dt.timezone.utc).date()
    try:
        if mode == "calibrate":
            log: list[str] = []
            res = style_profile.calibrate(cfg, drive, days, log)
            if res.get("samples"):
                drive.write_json(f"{cfg['drive']['state']}/{style_profile.CALIB}", res)
            md = style_profile.calibrate_report(res) + "".join(f"\n- {x}" for x in log)
        else:
            md = style_profile.run_style_mode(cfg, drive, today)
    except Exception as e:                               # noqa: BLE001 — отчёт о сбое вместо падения
        md = f"# Стиль референсов\n\nСбой: {type(e).__name__}: {str(e)[:300]}\n"
    (WORK / "style_report.md").write_text(md, encoding="utf-8")
    print(md, flush=True)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as fh:
            fh.write(md)
    return 0


def shadow_window(ac: dict, today: dt.date) -> bool:
    """Окно тени: agents.shadow и не позже agents.shadow_until (последний вечер, UTC)."""
    until = ac.get("shadow_until")
    return bool(ac.get("shadow")) and (not until or today.isoformat() <= str(until))


def shadow_on(ac: dict, today: dt.date) -> bool:
    """Тень (этап 2): включена владельцем и не закончилась, агенты ролик дня не делают."""
    return shadow_window(ac, today) and not ac.get("enabled")


def holiday_shadow(ac: dict, today: dt.date, holiday) -> bool:
    """Этап 3 включён (владелец 21.12), но завтра праздничный слот — ролик дня делает праздничный план; в окне тени
    сценарий агентов всё равно пишем и собираем ролик для сравнения (тень до 28.12, владелец 21.12 «Да»)."""
    return bool(holiday) and bool(ac.get("enabled")) and shadow_window(ac, today)


def active(ac: dict, today: dt.date) -> bool:
    return bool(ac.get("enabled")) or shadow_on(ac, today)


MORNING_H = 6             # с этого часа UTC идёт ролик дня (daily.yml, 06:17): раньше — ещё «вчерашний вечер»
AHEAD = "ahead_day.txt"   # в work: на какой день впереди собрать ролик сразу за вечерним запуском (agents_evening.yml)


def target_day(now: dt.datetime) -> dt.date:
    """На какой день сценарий. Вечером — на завтра. Расписание GitHub опаздывает на часы: 22.12 «вечер» начался в
    01:27, сценарий ушёл на 23-е, а ролик 22-го остался без сценария. До утреннего ролика — это всё ещё сценарий
    на сегодня."""
    return now.date() + dt.timedelta(days=0 if now.hour < MORNING_H else 1)


def beside(state: dict, day: dt.date, chosen: dict) -> dict:
    """Соседние дни, сценарий которых уже написан, а ролика ещё нет (опоздавший вечер, запуск вручную): этот их не
    повторяет. chosen — {дата: chosen/<дата>.json}. Их хуки и подписи — в архив для проверок похожести, их форматы и
    цвет сценаристу не предлагаются (formats.options, near)."""
    recs, near = [], {"formats": set(), "colors": []}
    # вышел — только настоящий ролик: тестовые прогоны (origin test) ложатся в архив датой запуска, и 22.12 из-за них
    # «ролик дня уже был» — сценарий на 23-е взял тот же чёрный чехол
    done = {r.get("date") for r in state["archive"] if r.get("origin") != "test"} \
        | {d.get("after") or d.get("date") for d in state["used"].get("days", [])}
    for k in (-1, 1):                                    # сначала вчерашний: его цвет важнее
        dd = (day + dt.timedelta(days=k)).isoformat()
        ch = chosen.get(dd) or {}
        sc = ch.get("script")
        if not sc or dd in done:
            continue
        who = next((c for c in ch.get("candidates") or [] if c.get("id") == ch.get("winner")), {})
        recs.append({"id": sc.get("id"), "date": dd, "hook": ((sc.get("hook") or {}).get("text") or [""])[0],
                     "caption_tt": ((sc.get("captions") or {}).get("tiktok") or ""), "format": who.get("format"),
                     "hook_mechanic": who.get("mechanic"), "structure": []})
        near["formats"] |= {who.get("format")} - {None}
        near["colors"] += [sc["color"]] if sc.get("color") else []
    return {**state, "archive": state["archive"] + recs, "near": near} if recs else state


def keeps_old(prev: dict | None, out: dict) -> bool:
    """Переписывали готовый сценарий (--force), а новый без победителя — старый не затираем."""
    return bool((prev or {}).get("winner") and not out.get("winner"))


def morning_stock(drive, cfg: dict, day: dt.date) -> dict | None:
    """Утром сценария на сегодня нет (вечер не сработал или остался без победителя) — берём из запаса, без API.
    → запись chosen (она же ложится на Диск) или None: дальше шаблон daily_format."""
    if not (bank.settings(cfg) or {}).get("fallback"):
        return None
    st, log = cfg["drive"]["state"], []
    path = f"{st}/agents/chosen/{day.isoformat()}.json"
    prev = drive.read_json(path, None) or {}
    state = beside(load_state(drive, cfg, day), day,
                   {d: drive.read_json(f"{st}/agents/chosen/{d}.json", None)
                    for d in ((day + dt.timedelta(days=k)).isoformat() for k in (-1, 1))})
    out = bank.fallback(cfg, state, day, {**prev, "date": day.isoformat(), "winner": None, "script": None,
                                          "why": prev.get("why") or "вечером сценарий не написан"}, log)
    for x in log:
        print("  " + x, flush=True)
    if not out.get("winner"):
        return None
    drive.write_json(path, out)
    drive.write_json(f"{st}/{bank.MEMORY}", bank.remember(state.get("bank") or {}, None, out["script"], day))
    return out


def picks(text: str) -> list[tuple[dt.date, str, str | None]]:
    """«2026-12-27=nice@fountain 2026-12-28=dressed» → [(день, сценарий запаса, сцена | None)] по датам."""
    out = []
    for part in text.replace(",", " ").split():
        day, _, what = part.removesuffix(":voice").partition("=")
        name, _, scene = what.partition("@")
        if not name:
            raise ValueError(f"«{part}»: нужно ДАТА=сценарий или ДАТА=сценарий@сцена")
        out.append((dt.date.fromisoformat(day), name, scene or None))
    return sorted(out)


def aloud(text: str) -> set[dt.date]:
    """Дни, где у сценария стоит «:voice» — голос выбран руками: 2026-12-27=nice@fountain:voice."""
    return {dt.date.fromisoformat(x.partition("=")[0]) for x in text.replace(",", " ").split() if x.endswith(":voice")}


def as_shown(sc: dict, shots: list[dict], day: dt.date) -> dict:
    """Ролика ещё нет, но его дубль и 3D-середина уже заняты: запись дня для памяти, чтобы следующий день их не повторил."""
    ids = [s["shot"]["id"] for s in shots if s["file"]["name"] in (sc.get("take") or [])][:1]
    return {"date": day.isoformat(), "shots": ids, "segments": ids, "first_shots": ids, "hooks": [f"{sc['id']}:hook"],
            **({"first": {"opener": sc["opener"], "place": sc.get("scene") or ""}} if sc.get("opener") else {}),       # planner/problem
            "scenes3d": [sc["act3d"]] if sc.get("act3d") else [], "tr3d": []}


def by_morning(drive, cfg: dict, days: list[dict], index: dict, shots: list[dict], today: dt.date, day: dt.date,
               skip=()) -> list[dict]:
    """Память роликов (used.json → days), какой она будет утром этого дня, если всё выйдет по плану: вышедшее, назначенные
    ролики (config.releases; и те, что выйдут вскоре после, — release.ahead) и сценарии, что уже ждут своей даты
    (chosen/<дата>.json). Для превью будущего дня и выбора руками:
    24.12 превью на 29-е посмотрело сегодняшнюю память и взяло чужой дубль — свой «отдыхал» после фильма, а к 29-му отдохнул бы.
    skip — дни, сценарий которых сейчас меняют."""
    from planner import release
    drive = release.AtOnce(drive, cfg)
    out, last = [*days, *release.ahead(cfg, days, index, shots, day, drive)], release.seen(drive, cfg)
    have = {str(d.get("after") or d.get("date")) for d in out} | {d.isoformat() for d in skip}
    want = {dd: f"{cfg['drive']['state']}/agents/chosen/{dd.isoformat()}.json" for k in range((day - today).days)
            if (dd := today + dt.timedelta(days=k)).isoformat() not in have}
    if hasattr(drive, "soon"):
        for at in want.values():
            drive.soon("read_json", at)
    for dd, at in want.items():
        sc = (drive.read_json(at, None) or {}).get("script")
        if sc:
            out.append(last(dd, sc.get("id")) or as_shown(sc, shots, dd))
    return release.in_order(out)


def pick(drive, cfg: dict, wanted: list[tuple[dt.date, str, str | None]], voiced=()) -> list[str]:
    """Сценарии из запаса, выбранные руками, — на названные дни: без критика и без API. Вечерний запуск такой день уже не
    переписывает (победитель есть). На дне уже стоит готовый ролик (config.releases) — сценарий для нового превью взамен:
    старый выходит, пока строку не сменили. Одно не встало — остальные всё равно ставим. voiced — дни, где ролик озвучиваем
    (aloud): критик шутку не видел, его оценку заменяет выбор руками. → строки отчёта."""
    from planner import release
    st, log = cfg["drive"]["state"], []
    state = load_state(drive, cfg, max(d for d, _, _ in wanted))
    mem, days = state.get("bank") or {}, list(state["used"].get("days") or [])
    try:                                                 # и сценарии соседних дней, выбранные раньше: их дубли уже заняты
        days = by_morning(drive, cfg, days, {}, state["shots"], dt.datetime.now(dt.timezone.utc).date(),
                          max(d for d, _, _ in wanted), skip=[d for d, _, _ in wanted])
    except Exception as e:                               # noqa: BLE001 — без них выбор работает как раньше
        print(f"  сценарии соседних дней не учтены: {type(e).__name__}", flush=True)
    for day, name, scene in wanted:
        try:
            sc = bank.choose(cfg, {**state, "bank": mem, "used": {"days": days}}, day, name, scene)
        except ValueError as e:
            log.append(f"❌ {day}: {e}")
            continue
        if day in voiced and not (sc.get("voice") or {}).get("ban"):
            sc = {**sc, "voice": {**(sc.get("voice") or {}), "hand": True}}
        path = f"{st}/agents/chosen/{day.isoformat()}.json"
        was = ((drive.read_json(path, None) or {}).get("script") or {}).get("hook") or {}
        drive.write_json(path, {"date": day.isoformat(), "created": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                                "winner": sc["id"], "script": sc, "candidates": [], "eliminated": [], "critic": None,
                                "refined": False, "from_bank": sc["bank"], "picked": True, "attempts": 1})
        mem, days = bank.remember(mem, None, sc, day), [*days, as_shown(sc, state["shots"], day)]
        drive.write_json(f"{st}/{bank.MEMORY}", mem)
        log.append(f"✅ {day}: {sc['color']}, сцена {sc.get('scene') or '—'}{', середина в 3D' if sc.get('act3d') else ''}"
                   + (", с голосом: " if (sc.get("voice") or {}).get("hand") else ": ")
                   + " → ".join(f"«{b['on_screen']}»" for b in sc["beats"][:3])
                   + (f" (было «{was['text'][0]}»)" if was.get("text") else "")
                   + (f"; выйдет готовый «{release.due(cfg, day)}», пока его строку в releases не заменить" if release.due(cfg, day) else ""))
    return log


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["evening", "measure", "scout", "style", "calibrate"], default="evening")
    ap.add_argument("--days", type=int, default=10, help="calibrate: сколько последних дней роликов взять")
    ap.add_argument("--day", help="дата сценария (по умолчанию завтра по UTC)")
    ap.add_argument("--no-batch", action="store_true", help="без пакетного режима (дороже вдвое)")
    ap.add_argument("--force", action="store_true", help="писать сценарий, даже если на этот день он уже есть")
    ap.add_argument("--pick", default="", help="сценарии из запаса руками: «ДАТА=id@сцена ДАТА=id:voice» (:voice — озвучить) — без API")
    a = ap.parse_args(argv)
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    if a.pick.strip():
        from analyze import drive
        from planner import ahead
        WORK.mkdir(exist_ok=True)
        log = pick(drive, ahead.load(drive, cfg), picks(a.pick), aloud(a.pick))
        md = "# ИИ-агенты: сценарии из запаса, выбранные руками\n\n" + "".join(f"- {x}\n" for x in log)
        (WORK / "agents_report.md").write_text(md, encoding="utf-8")
        print(md, flush=True)
        return int(any(x.startswith("❌") for x in log))
    ac = cfg.get("agents") or {}
    if a.mode in ("style", "calibrate"):
        return style_mode(a.mode, cfg, a.days)
    if a.mode == "evening" and not active(ac, dt.datetime.now(dt.timezone.utc).date()):
        print("ИИ-агенты выключены (config.agents.enabled = false, тени нет или она закончилась) — вечерний запуск "
              "ничего не делает")
        return 0
    from analyze import drive
    from planner import ahead
    WORK.mkdir(exist_ok=True)
    cfg = ahead.load(drive, cfg)
    now_ = dt.datetime.now(dt.timezone.utc)
    day = dt.date.fromisoformat(a.day) if a.day else target_day(now_)
    st = cfg["drive"]["state"]
    early = False                                        # сценарий на день впереди: ролик на сегодня уже готов (planner/ahead)
    if a.mode == "evening" and not a.force:
        from planner import release
        if release.due(cfg, day):
            print(f"{day}: ролик дня — готовый «{release.due(cfg, day)}» — сценарий не пишем, не платим")
            # готовый ролик ещё не лёг в папку дня — эта ночь для него: следом пойдёт обычная сборка и положит его
            is_out = not a.day and (drive.read_json(f"{st}/manifests/{day.isoformat()}.json", None) or {}).get("items")
            go = ahead.next_day(drive, cfg, day) if is_out else None
            if not go:
                return 0
            (day, a.force), early = go, True
            print(f"Собираю заранее: первый свободный день — {day}" + (", по прежнему сценарию ролик уже собирали — пишу новый" if a.force else ""), flush=True)
        # сценарий на этот день уже написан (запуск вручную раньше расписания) — второй раз не платим
        have = drive.read_json(f"{st}/agents/chosen/{day.isoformat()}.json", None)
        if have and have.get("winner") and not a.force:
            print(f"Сценарий агентов на {day} уже есть ({have['winner']}) — вечерний запуск ничего не делает")
            if early:
                (WORK / AHEAD).write_text(day.isoformat(), encoding="utf-8")
            return 0
        if have and not a.force and attempts_of(have) >= MAX_ATTEMPTS:
            print(f"Сценарий агентов на {day} уже пробовали {attempts_of(have)} раза без победителя — больше не "
                  "платим (--force, чтобы попробовать ещё); утром шаблон daily_format")
            return 0
    state = load_state(drive, cfg, day)
    if a.mode == "evening":
        around = [(day + dt.timedelta(days=k)).isoformat() for k in (-1, 1)]
        state = beside(state, day, {d: drive.read_json(f"{st}/agents/chosen/{d}.json", None) for d in around})
    print(f"Годных планов: {len(state['shots'])}; в архиве {len(state['archive'])} роликов", flush=True)
    if state.get("no_case"):
        print(f"Без чехла по утренней проверке — не беру: {state['no_case']} планов", flush=True)
    spend = llm.Spend(cfg, state["budget"])
    log: list[str] = []
    if state.get("near"):
        log.append(f"У соседнего дня сценарий уже есть (формат {', '.join(sorted(state['near']['formats']))}; цвет "
                   f"{', '.join(state['near']['colors'])}) — этот его не повторяет")
    if state.get("no_case"):
        log.append(f"Без чехла по утренней проверке «чехол в кадре» — вечером не беру: {state['no_case']} планов")
    client = llm.make_client()
    out: dict = {"date": day.isoformat()}
    holiday = None
    scout_res = None
    rc = 0
    try:
        if a.mode in ("evening", "measure"):
            from planner import xmas
            holiday = xmas.phase_for(day, xmas.clipped(state["calendar"] or xmas.DEFAULT_CALENDAR,
                                                       (cfg.get("holiday") or {}).get("xmas_2026_last_day")))
            if a.mode == "evening" and holiday and ac.get("enabled") \
                    and not holiday_shadow(ac, dt.datetime.now(dt.timezone.utc).date(), holiday):
                log.append(f"{day} — праздничный слот (planner/xmas.py главный) — сценарий агентов не пишем")
            else:
                if holiday:
                    log.append(f"{day} — праздничный слот: утром ролик делает праздничный план, сценарий агентов — "
                               "только для сравнения (тень)")
                try:
                    out = run_writer_critic(client, spend, cfg, state, day, not a.no_batch, log)
                except (llm.AgentOff, llm.AgentFailed) as e:
                    log.append(f"Сценарист/критик не сработали: {e} — завтра шаблон daily_format")
                    out = {"date": day.isoformat(), "winner": None, "why": str(e)}
                prev = drive.read_json(f"{st}/agents/chosen/{day.isoformat()}.json", None)
                if early and a.force:                    # по прежнему ролик уже собирали (ahead.next_day): запасным он не будет
                    prev = {**(prev or {}), "winner": None}
                if a.mode == "evening" and not (prev or {}).get("winner"):
                    out = bank.fallback(cfg, state, day, out, log)     # лучше запас, чем одинаковый шаблон
                if problem.live() and out.get("script"):               # чем начинается и сколько начал осталось
                    log.append(problem.tell(out["script"], state["used"].get("days"), day, state.get("bank")))
                if a.mode == "evening" and bank.settings(cfg):
                    drive.write_json(f"{st}/{bank.MEMORY}", bank.remember(
                        state.get("bank") or {}, out.get("bank_offered"),
                        (prev if keeps_old(prev, out) else out).get("script"), day))
                out["attempts"] = (attempts_of(prev) if prev else 0) + 1
                if keeps_old(prev, out):
                    log.append(f"Новый сценарий не вышел ({out.get('why') or 'нет победителя'}) — остаётся прежний "
                               f"{prev['winner']}")
                    log += [f"Новый кандидат ({c['format']}, {c['color']}, {c['world']}): «{c['hook']}» — "
                            + ("прошёл проверки кода" if c["passed"] else "выбыл: " + "; ".join(c["errors"][:3]))
                            for c in out.get("candidates") or []]
                    out = prev
                drive.write_json(f"{st}/agents/chosen/{day.isoformat()}.json",
                                 {k: v for k, v in out.items() if k != "candidates"} |
                                 {"candidates": [{k: v for k, v in c.items() if k != "raw"} for c in out.get("candidates") or []]})
        from agents import scout
        # разведчик — раз в 14 дней (§2.4); в замере — только если пора (первый замер 17.12 его уже сделал)
        if a.mode == "scout" or (a.mode in ("evening", "measure") and scout.due(cfg, state["trends"], day)):
            try:
                scout_res = scout.run(client, spend, cfg, drive, dt.datetime.now(dt.timezone.utc).date(), WORK)
            except Exception as e:                       # noqa: BLE001 — разведчик не нужен для ролика дня
                log.append(f"Разведчик не сработал: {type(e).__name__}: {str(e)[:120]}")
            # профиль стиля референсов (бриф 20.12, часть A) — вместе с разведчиком, без Claude
            try:
                from agents import style_profile
                lk = (scout_res or {}).get("links_state")
                style_profile.refresh(cfg, drive, dt.datetime.now(dt.timezone.utc).date(), log,
                                      links=(lk or {}).get("links"), link_state=(lk or {}).get("state"))
            except Exception as e:                       # noqa: BLE001 — профиль не нужен для ролика дня
                log.append(f"Профиль стиля не обновился: {type(e).__name__}: {str(e)[:120]}")
    except Exception as e:                               # noqa: BLE001 — сбой агента не роняет утренний ролик
        log.append(f"Сбой агентов: {type(e).__name__}: {str(e)[:200]}")
        rc = 0
    finally:
        if spend.rows:
            drive.write_json(f"{st}/agents_budget.json", spend.data)
        now_d = dt.datetime.now(dt.timezone.utc).date()
        if early and out.get("winner"):                  # следом workflow соберёт по нему ролик (videos.yml, preview:agents:<дата>)
            (WORK / AHEAD).write_text(day.isoformat(), encoding="utf-8")
        elif out.get("winner") and a.mode == "evening" and (shadow_on(ac, now_d) or holiday_shadow(ac, now_d, holiday)):
            # тень (§5 этап 2): workflow соберёт по этому сценарию ролик для сравнения в Done/_agents_TEST
            (WORK / "agents_shadow_day.txt").write_text(day.isoformat(), encoding="utf-8")
        md = report(out, spend, log, scout_res, a.mode)
        (WORK / "agents_report.md").write_text(md, encoding="utf-8")
        print(md, flush=True)
        import os
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as fh:
                fh.write(md)
    return rc


if __name__ == "__main__":
    sys.exit(main())
