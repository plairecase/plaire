"""Похожесть роликов (раздел 7 задания): хуки, конструкции, подписи, структуры, вид, первый кадр, хэштеги.

Все метрики — код, без модели. Эмбеддинги (sentence-transformers all-MiniLM-L6-v2) и spaCy подключаются, если
установлены (в GitHub Actions — да); без них работают TF-IDF по символьным 3–5-граммам и словарная замена
существительных — пороги для этого режима калибруются отдельно (config.json agents.similarity).
"""
from __future__ import annotations

import math
import re
from collections import Counter
from functools import lru_cache

STOP_BRAND = {"condom", "condoms", "case", "cases", "plaire"}
FUNC = set("""a an the and or but if so of to in on at by for with from as is are was were be been it its it's this that
these those you your you're yours i me my we our us they them their he she his her not no don't doesn't can't won't
do does did just only very too more most all any one two 2 than then there here what who why how when where up out
off over under again like into about yet still ever never always""".split())


def norm(text: str, drop_brand: bool = True) -> str:
    t = text.lower().replace("’", "'")
    t = re.sub(r"https?://\S+|#\w+|@\w+|[^\w\s'€]", " ", t)
    words = [w for w in t.split() if not (drop_brand and w in STOP_BRAND)]
    return " ".join(words)


# ------------------------------------------------------------ TF-IDF по символьным n-граммам (без sklearn)
def _grams(text: str, lo: int = 3, hi: int = 5) -> Counter:
    t = f" {text} "
    c: Counter = Counter()
    for n in range(lo, hi + 1):
        for i in range(len(t) - n + 1):
            c[t[i:i + n]] += 1
    return c


class Tfidf:
    """Корпус задаёт IDF (архив + банк); косинус двух текстов."""

    def __init__(self, corpus: list[str]):
        docs = [set(_grams(norm(x))) for x in corpus if x.strip()]
        self.n = max(1, len(docs))
        df: Counter = Counter()
        for d in docs:
            df.update(d)
        self.idf = {g: math.log((1 + self.n) / (1 + c)) + 1 for g, c in df.items()}

    def vec(self, text: str) -> dict:
        g = _grams(norm(text))
        v = {k: (1 + math.log(c)) * self.idf.get(k, math.log(1 + self.n) + 1) for k, c in g.items()}
        n = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {k: x / n for k, x in v.items()}

    def sim(self, a: str, b: str) -> float:
        va, vb = self.vec(a), self.vec(b)
        if len(va) > len(vb):
            va, vb = vb, va
        return round(sum(x * vb.get(k, 0.0) for k, x in va.items()), 4)


SHORT_FORMS = {"what's", "who's", "where's", "how's", "there's", "here's", "let's", "isn't", "aren't", "wasn't", "they're",
               "we're", "i'm", "you've", "i've"}


def shared(a: str, b: str) -> bool:
    """Есть ли у двух строк общее по смыслу: слово не служебное, а если строка из одного-двух слов — ещё хотя бы одно
    общее. На размеченных парах (agents/calibration/pairs.json) ни один повтор из-за этого не потерян."""
    wa, wb = (set(norm(x, False).split()) for x in (a, b))
    both = wa & wb
    short = min(len(norm(x).split()) for x in (a, b)) <= 2
    return wa == wb or (bool(both - FUNC - SHORT_FORMS) and (len(both) >= 2 or not short))


# ------------------------------------------------------------ эмбеддинги (если есть sentence-transformers)
@lru_cache(maxsize=1)
def _model():
    try:
        from sentence_transformers import SentenceTransformer
        return SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    except Exception:                                    # noqa: BLE001 — нет пакета/сети: только TF-IDF
        return None


def has_embeddings() -> bool:
    return _model() is not None


@lru_cache(maxsize=4096)
def _emb(text: str):
    m = _model()
    return None if m is None else m.encode(norm(text), normalize_embeddings=True)


def emb_sim(a: str, b: str) -> float | None:
    ea, eb = _emb(a), _emb(b)
    if ea is None or eb is None:
        return None
    return round(float((ea * eb).sum()), 4)


# ------------------------------------------------------------ конструкция хука: существительные → <X>
@lru_cache(maxsize=1)
def _nlp():
    try:
        import spacy
        return spacy.load("en_core_web_sm", disable=["ner", "lemmatizer"])
    except Exception:                                    # noqa: BLE001
        return None


def construction(text: str) -> str:
    """«Your wallet crushes condoms.» → «your <X> <V> <X>». С spaCy: NOUN/PROPN → <X>, ADJ → <A>, VERB → <V>;
    без него — все незнакомые слова (не служебные) → <X>."""
    t = text.lower().replace("’", "'")
    nlp = _nlp()
    out: list[str] = []
    if nlp is not None:
        for tok in nlp(t):
            if tok.is_punct:
                if tok.text in ".?!" and out and out[-1] != "|":
                    out.append("|")
                continue
            tag = {"NOUN": "<X>", "PROPN": "<X>", "ADJ": "<A>", "VERB": "<V>", "NUM": "<N>"}.get(tok.pos_)
            w = tag or tok.text
            if not (w == "<X>" and out and out[-1] == "<X>"):
                out.append(w)
    else:
        for w in re.findall(r"[\w']+|[.?!]", t):
            if w in ".?!":
                if out and out[-1] != "|":
                    out.append("|")
                continue
            w2 = w if w in FUNC else "<X>"
            if not (w2 == "<X>" and out and out[-1] == "<X>"):
                out.append(w2)
    while out and out[-1] == "|":
        out.pop()
    return " ".join(out)


# ------------------------------------------------------------ структура, вид, хэштеги, первый кадр
def levenshtein(a: list, b: list) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def pack_diff(a: dict, b: dict) -> int:
    keys = set(a) | set(b)
    return sum(1 for k in keys if a.get(k) != b.get(k))


def hashtags(text: str) -> list[str]:
    return sorted({h.lower() for h in re.findall(r"#\w+", text)})


def phash(img) -> str:
    """pHash 64 бит (DCT 32×32 → 8×8 без постоянной составляющей) кадра BGR/серого."""
    import cv2
    import numpy as np
    g = img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    d = cv2.dct(np.float32(cv2.resize(g, (32, 32), interpolation=cv2.INTER_AREA)))[:8, :8]
    flat = d.flatten()[1:]
    bits = (d.flatten() > np.median(flat)).astype(int)
    return f"{int(''.join(map(str, bits)), 2):016x}"


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


FACT_WORDS = {"eco", "leather", "eco-leather", "ultra", "slim", "ultra-slim", "holds", "hidden", "magnetic",
              "magnet", "closure", "cognac", "brown", "midnight", "black", "free", "eu", "shipping", "returns",
              "14-day", "day", "14", "2", "two"}


def caption_core(caption: str) -> str:
    """Подпись для сравнения новизны: первая строка без хэштегов, сайта и обязательных фактов бренда
    (eco-leather, holds 2, ultra-slim, цвет, доставка) — их требует короткий формат описания, это не повтор."""
    words = re.sub(r"[^\w\s'€-]", " ", first_line(caption).lower()).split()
    return " ".join(w for w in words if w not in FACT_WORDS and w.strip("-") not in FACT_WORDS)


def first_line(caption: str) -> str:
    """Первая строка подписи без хэштегов и plaire.eu: в однострочных описаниях (с 18.12) общий хвост
    «plaire.eu #plaire …» иначе делал бы все подписи похожими."""
    line = (caption or "").strip().split("\n")[0]
    return re.sub(r"\s+", " ", re.sub(r"(?i)#\w+|\bplaire\.eu\b", " ", line)).strip()
