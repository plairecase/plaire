"""Калибровка порогов похожести (раздел 7): размеченные пары → пороги, при которых повторы ловятся ≥ 90 %,
а разные проходят ≥ 90 %. Режимы: с эмбеддингами (как в Actions) и без них (только TF-IDF)."""
from __future__ import annotations

import json
from itertools import product
from pathlib import Path

from agents import similarity as sim

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work"


def _corpus(recs: list[dict]) -> list[str]:
    data = json.loads((ROOT / "texts.json").read_text(encoding="utf-8"))
    items = data["items"] if isinstance(data, dict) else data
    return [" ".join(t.get("screens") or [t.get("text", "")]) for t in items] + \
        [r["hook"] for r in recs] + [sim.first_line(r["caption_tt"]) for r in recs]


def _fit(rows: list[dict], use_emb: bool) -> dict:
    """Сетка порогов: правило «повтор» = эмб ≥ e или tfidf ≥ t; лучший по сумме чувствительности/специфичности,
    при равенстве — самые строгие (высокие) пороги."""
    es = [x / 100 for x in range(50, 100, 2)] if use_emb else [9.9]
    ts = [x / 100 for x in range(20, 100, 2)]
    best = None
    for e, t in product(es, ts):
        tp = fn = tn = fp = 0
        for r in rows:
            hit = (use_emb and r["emb"] is not None and r["emb"] >= e) or r["tfidf"] >= t
            if r["label"] == "repeat":
                tp, fn = tp + hit, fn + (not hit)
            else:
                fp, tn = fp + hit, tn + (not hit)
        rec, spec = tp / max(1, tp + fn), tn / max(1, tn + fp)
        key = (rec >= 0.9 and spec >= 0.9, rec + spec, e, t)
        if best is None or key > best[0]:
            best = (key, {"emb": e if use_emb else None, "tfidf": t, "recall": round(rec, 3), "specificity": round(spec, 3),
                          "ok": key[0]})
    return best[1]


def run(recs: list[dict], cfg: dict) -> int:
    pairs = json.loads((ROOT / "agents" / "calibration" / "pairs.json").read_text(encoding="utf-8"))
    tf = sim.Tfidf(_corpus(recs))
    emb_on = sim.has_embeddings()
    out, L = {}, ["# Калибровка порогов похожести", "",
                  f"- эмбеддинги all-MiniLM-L6-v2: {'есть' if emb_on else 'нет (только TF-IDF)'}; spaCy: "
                  f"{'есть' if sim._nlp() is not None else 'нет (словарная замена)'}", ""]
    for kind in ("hooks", "captions"):
        rows = []
        for a, b, lab in pairs[kind]:
            rows.append({"a": a, "b": b, "label": lab, "tfidf": tf.sim(a, b), "emb": sim.emb_sim(a, b),
                         "cons_eq": sim.construction(a) == sim.construction(b)})
        th_tf = _fit(rows, False)
        th = _fit(rows, True) if emb_on else None
        out[kind] = {"with_embeddings": th, "tfidf_only": th_tf}
        n_rep = sum(r["label"] == "repeat" for r in rows)
        L += [f"## {kind}: {n_rep} пар «повтор», {len(rows) - n_rep} пар «разные»", ""]
        if th:
            L.append(f"- с эмбеддингами: эмб ≥ **{th['emb']}** или TF-IDF ≥ **{th['tfidf']}** → повторы ловятся "
                     f"{th['recall']:.0%}, разные проходят {th['specificity']:.0%} {'✅' if th['ok'] else '❌'}")
        L.append(f"- только TF-IDF: ≥ **{th_tf['tfidf']}** → повторы {th_tf['recall']:.0%}, разные {th_tf['specificity']:.0%} "
                 f"{'✅' if th_tf['ok'] else '❌'}")
        ce = [r for r in rows if r["cons_eq"]]
        L.append(f"- одинаковая конструкция (<X>): {len(ce)} пар, из них «повтор» {sum(r['label'] == 'repeat' for r in ce)}")
        L += ["", "| метка | эмб | TF-IDF | конструкция = | A | B |", "|---|---|---|---|---|---|"]
        for r in rows:
            L.append(f"| {r['label']} | {r['emb'] if r['emb'] is not None else '—'} | {r['tfidf']} | "
                     f"{'да' if r['cons_eq'] else ''} | {r['a']} | {r['b']} |")
        L.append("")
    WORK.mkdir(exist_ok=True)
    (WORK / "thresholds.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    (WORK / "calibration.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(x for x in L if x.startswith(("#", "- "))))
    return 0
