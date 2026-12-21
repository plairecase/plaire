"""Звуки earshot для библиотеки SFX (бриф 20.12, часть C) — только вручную, workflow «Библиотека звуков (earshot)».

earshot (github.com/Leonxlnx/earshot) ставится из git по закреплённому коммиту (`config.json sfx_earshot.commit`),
только базовая установка: без extra `listen`, без torch, не из PyPI. Лицензия на этом коммите (README, раздел
Licence): код — MIT; звуки, которые он делает, свободны для любого использования, в том числе коммерческого, без
указания автора; выученные звуки — из записей CC0 / public domain.

Что делает:
1. считает имеющиеся SFX по видам (`audio/mix.classify`, годные для склейки — без серий «x2» и «charge…»); вид,
   которого и так много (≥ `skip_if_have`), пропускает;
2. на каждый оставшийся вид — 6–10 вариантов (слова и дизайны earshot), имена `es_<вид>_<id earshot>_<n>.wav`;
   номер продолжает уже существующие (в SFX и в _earshot_preview), зерно = номер — повторный запуск даёт новые дубли;
3. громкость ~−16 LUFS (momentary max, как меряет earshot), пики ≤ −1 dBFS, тишина в начале — до 10 мс;
4. проверяет `classify()` на каждом имени (вид из имени = задуманный) и что подбор SFX его не отбросит;
5. `--upload`: кладёт в `SFX/_earshot_preview` на Диске (только новые файлы, без перезаписи и удаления) и печатает
   список. Утренний прогон подпапку не видит; понравившиеся владелец переносит в SFX сам.

    python scripts/make_sfx_earshot.py --out work/earshot [--kinds pop,magnet] [--n 8] [--upload]
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from audio import mix  # noqa: E402

# слова (как просит владелец) и дизайны earshot (`earshot sounds`); варианты вида раздаются по кругу
RECIPES: dict[str, list[dict]] = {
    "whoosh": [{"want": "a short soft whoosh for a cut"}, {"sound": "whoosh/soft"}, {"sound": "whoosh/fast"},
               {"sound": "whoosh/airy"}, {"sound": "swoosh/out"}],
    "shutter": [{"want": "a crisp camera shutter"}, {"sound": "camera/shutter"}],
    "pop": [{"want": "a soft pop when a word appears"}, {"sound": "pop/soft"}, {"sound": "pop/bubble"},
            {"sound": "pop/pluck"}],
    "click": [{"want": "a small soft click"}, {"sound": "tick/soft"}, {"sound": "click/trackpad"},
              {"sound": "tock/wood"}, {"sound": "tap/tone"}],
    "magnet": [{"want": "a leather case snapping shut with a magnet"}, {"sound": "lock/latch"},
               {"sound": "leather/grab"}, {"sound": "book/close"}, {"sound": "thump/book"}],
    "rise": [{"want": "a short riser, 0.6 seconds", "args": ["--dur", "0.6"]}, {"sound": "rise/breath"},
             {"sound": "rise/reverse"}, {"sound": "swoosh/in"}],
    "hit": [{"want": "a soft impact for a logo landing"}, {"sound": "thump/appear"}, {"sound": "hit/drop"},
            {"sound": "boom/short"}, {"sound": "slam/title"}],
    "flicker": [{"want": "a quick bright light flicker"}, {"sound": "shine/air"}, {"sound": "shine/glint"},
                {"sound": "sparkle/burst"}, {"sound": "glitch/short"}],
}
# подбор SFX (audio/mix.pick) отбрасывает для всех видов, кроме rise, «нарастания» и серии — в имени их быть не должно
RISKY = ("charge", "riser", "build", "keyboard", "crash", "swell")
SR = 48000


def usable(name: str) -> bool:
    low = name.lower()
    return not any(w in low for w in RISKY) and not re.search(r"x\s?\d", low)


def have_by_kind(names: list[str]) -> dict[str, int]:
    """Сколько годных звуков каждого вида уже есть (как их увидит подбор)."""
    out: dict[str, int] = {}
    for n in names:
        k = mix.classify(n)
        if k and (k == "rise" or usable(n)):
            out[k] = out.get(k, 0) + 1
    return out


def safe_id(sound_id: str, kind: str) -> str:
    """«shine/air» → «shine-air»: латиница, цифры и дефисы; без слов, которые подбор отбрасывает, и без «x2»."""
    s = re.sub(r"[^a-z0-9]+", "-", (sound_id or "earshot").lower()).strip("-") or "earshot"
    if kind != "rise":
        for w in RISKY:
            s = s.replace(w, "")
    s = re.sub(r"x(?=\s?\d)", "x-", s)
    return re.sub(r"-{2,}", "-", s).strip("-") or "earshot"


def es_name(kind: str, sound_id: str, n: int) -> str:
    return f"es_{kind}_{safe_id(sound_id, kind)}_{n}.wav"


def next_numbers(names: list[str]) -> dict[str, int]:
    """Максимальный номер es_<вид>_…_<n> по виду — новые варианты продолжают нумерацию (имена не повторяются)."""
    out: dict[str, int] = {}
    for n in names:
        m = re.match(r"^es_([a-z]+)_.+_(\d+)\.wav$", n.lower())
        if m:
            out[m.group(1)] = max(out.get(m.group(1), 0), int(m.group(2)))
    return out


def lufs_max(x, sr: int = SR) -> float:
    """Momentary-max LUFS (K-взвешивание, окна 400 мс) — функцией самого earshot, чтобы число совпадало с его отчётом."""
    from earshot.gallery import lufs_max as es_lufs

    return float(es_lufs(x, sr))


def finish(path: Path, target_lufs: float = -16.0, peak_dbfs: float = -1.0, lead_ms: float = 10.0) -> dict:
    """Громкость к target (momentary max), пик не выше peak_dbfs (тогда чуть тише), тишина в начале — до lead_ms."""
    import numpy as np
    import soundfile as sf

    x, sr = sf.read(str(path), dtype="float32", always_2d=True)
    a = np.abs(x).max(axis=1)
    pk = float(a.max()) if a.size else 0.0
    if pk <= 1e-6:
        raise ValueError("тишина")
    first = int(np.argmax(a >= pk * 10 ** (-40 / 20)))        # первый звук: −40 дБ от пика
    x = x[max(0, first - int(sr * lead_ms / 1000)):]
    lu = lufs_max(x, sr)
    g = 10 ** ((target_lufs - lu) / 20) if np.isfinite(lu) else 1.0
    lim = 10 ** (peak_dbfs / 20) / float(np.abs(x).max())
    g = min(g, lim)
    x = (x * g).astype(np.float32)
    sf.write(str(path), x, sr, subtype="PCM_16")
    return {"lufs": round(lufs_max(x, sr), 1), "peak_dbfs": round(20 * float(np.log10(np.abs(x).max())), 1),
            "dur_s": round(x.shape[0] / sr, 2)}


def make_one(earshot: str, recipe: dict, out: Path, seed: int) -> str:
    """Один дубль earshot → файл out; → id дизайна, который earshot взял (для имени)."""
    cmd = [earshot, "make"]
    if recipe.get("want"):
        cmd.append(recipe["want"])
    if recipe.get("sound"):
        cmd += ["--sound", recipe["sound"]]
    cmd += ["-o", str(out), "--seed", str(seed), "--lufs", "-16", "--json", *recipe.get("args", [])]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if r.returncode != 0 or not out.exists():
        raise RuntimeError((r.stderr or r.stdout).strip()[-300:])
    try:
        info = json.loads(r.stdout)
    except json.JSONDecodeError:
        info = {}
    return str(info.get("sound") or recipe.get("sound") or "earshot")


def generate(kinds: list[str], n: int, out_dir: Path, start: dict[str, int], earshot: str, cfg: dict) -> list[dict]:
    ec = cfg.get("sfx_earshot") or {}
    out_dir.mkdir(parents=True, exist_ok=True)
    made = []
    for kind in kinds:
        recs = RECIPES[kind]
        k0 = start.get(kind, 0)
        for i in range(n):
            num = k0 + i + 1
            rec = recs[i % len(recs)]
            tmp = out_dir / f"_tmp_{kind}_{num}.wav"
            try:
                sid = make_one(earshot, rec, tmp, seed=num)
                name = es_name(kind, sid, num)
                tmp.replace(out_dir / name)
                info = finish(out_dir / name, float(ec.get("lufs", -16)), float(ec.get("peak_dbfs", -1)),
                              float(ec.get("lead_silence_ms", 10)))
                ok = mix.classify(name) == kind and (kind == "rise" or usable(name))
                made.append({"kind": kind, "name": name, "sound": sid, "want": rec.get("want"), **info,
                             "classify_ok": ok})
                print(f"  {name}: {sid}, {info['dur_s']} с, {info['lufs']} LUFS, пик {info['peak_dbfs']} dBFS"
                      + ("" if ok else "  ← classify не совпал!"), flush=True)
            except Exception as e:                       # noqa: BLE001 — один дубль не роняет остальные
                tmp.unlink(missing_ok=True)
                print(f"  {kind} #{num}: не вышло — {str(e)[:200]}", flush=True)
    return made


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "work" / "earshot"))
    ap.add_argument("--kinds", default="", help="виды через запятую; пусто — все из KINDS, кроме тех, которых много")
    ap.add_argument("--n", type=int, default=0, help="вариантов на вид (6–10; 0 — из config)")
    ap.add_argument("--upload", action="store_true", help="положить в SFX/_earshot_preview на Диске")
    ap.add_argument("--earshot", default=shutil.which("earshot") or "earshot")
    a = ap.parse_args(argv)
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    ec = cfg.get("sfx_earshot") or {}
    n = max(6, min(10, a.n or int(ec.get("variants", 8))))
    existing: list[str] = []
    if a.upload:
        from analyze import drive
        assert ec.get("preview_folder", drive.SFX_PREVIEW) == drive.SFX_PREVIEW
        existing = [f["Name"] for f in drive.list_files(cfg["drive"]["sfx"])]
        preview = [f["Name"] for f in drive.list_files(drive.SFX_PREVIEW, missing_ok=True)]
    else:
        preview = []
    have = have_by_kind(existing)
    print("Уже есть в SFX (годных для подбора): " + ", ".join(f"{k} {have.get(k, 0)}" for k in mix.KINDS), flush=True)
    if a.kinds.strip():
        kinds = [k.strip() for k in a.kinds.split(",") if k.strip() in RECIPES]
    else:
        lim = int(ec.get("skip_if_have", 10))
        kinds = [k for k in mix.KINDS if have.get(k, 0) < lim]
        skipped = [k for k in mix.KINDS if k not in kinds]
        if skipped:
            print(f"Пропускаю (своих уже ≥ {lim}): {', '.join(skipped)}", flush=True)
    out = Path(a.out)
    made = generate(kinds, n, out, next_numbers(existing + preview), a.earshot, cfg)
    bad = [m for m in made if not m["classify_ok"]]
    (out / "earshot_list.json").write_text(json.dumps(made, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nГотово: {len(made)} звуков, виды: {', '.join(kinds)}; classify не совпал: {len(bad)}", flush=True)
    if bad:
        print("Не загружаю: имя не даёт задуманный вид — " + ", ".join(m["name"] for m in bad), flush=True)
        return 1
    if a.upload and made:
        from analyze import drive
        drive.upload_sfx_preview(out)
        print(f"\nНа Диске, в {drive.SFX_PREVIEW} (послушай и перенеси понравившиеся в SFX):", flush=True)
        for m in made:
            print(f"- {m['name']} — {m['sound']}, {m['dur_s']} с", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
