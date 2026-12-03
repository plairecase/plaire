"""Обновление 01, раздел 2: подписи — UTF-8 без BOM, без обрезки, без повторов."""
from pathlib import Path

from qc import captions as C

PROBE = "Plaire 👀👇🖤 — кириллица, ёЁ, €29 · ü é ñ · #mensstyle\n"


def test_utf8_file_roundtrip_bytes(tmp_path: Path):
    # так make_videos пишет caption_*.txt: utf-8 без BOM; чтение возвращает те же байты и тот же текст
    f = tmp_path / "caption_tiktok.txt"
    f.write_text(PROBE, encoding="utf-8")
    raw = f.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert raw == PROBE.encode("utf-8")
    assert raw.decode("utf-8") == PROBE
    assert "ð" not in raw.decode("utf-8")                       # нет двойного кодирования


def test_graphemes_not_bytes():
    assert C.graphemes("👀") == 1 and len("👀".encode()) == 4
    assert C.graphemes("👍🏽") == 1                               # тон кожи
    assert C.graphemes("🇪🇺") == 1                                # флаг
    assert C.graphemes("é") == 1                           # é из двух кодов
    assert C.graphemes("#mensstyle") == 10
    assert C.too_long({"tiktok": "👀" * 2200}) == []             # 2200 эмодзи = 2200 символов, не 8800 байт
    assert C.too_long({"pinned_comment": "x" * 151})


def test_repeats_found_and_hashtags_ignored():
    a = {"tiktok": "why your wallet makes a bad condom case 👀\n#condomcase #plaire", "pinned_comment": "Wallet or pocket? 👇"}
    b = {"tiktok": "why your wallet makes a bad condom case 👀\n#walletcheck", "pinned_comment": "Black or cognac?"}
    c = {"tiktok": "the condom case that hides in plain sight", "pinned_comment": "Where do you keep yours?"}
    assert C.repeats(a, [b])                                      # тот же текст, другие хэштеги — повтор
    assert not C.repeats(a, [c])
