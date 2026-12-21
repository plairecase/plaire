"""Блок 3: выгрузки статистики TikTok / Instagram → паттерны для сценариста (agents/stats.py)."""
import io

from agents import stats

ARCHIVE = [
    {"id": "2026_12_18_1", "date": "2026-12-18", "format": "tactile_demo", "hook_mechanic": "contrast",
     "hook": "Your wallet is not the place for it.", "caption_tt": "Your wallet is not the place for it.\nplaire.eu #x"},
    {"id": "2026_12_19_1", "date": "2026-12-19", "format": "pocket_reveal", "hook_mechanic": "question",
     "hook": "What fits in a coin pocket?", "caption_tt": "What fits in a coin pocket?\nplaire.eu #y #z"},
]


def test_tiktok_csv_english_headers_and_k_numbers():
    csv_ = ("Video title,Post time,Total views,Total likes,Total shares,Average watch time,Watched full video\n"
            "\"Your wallet is not the place for it. plaire.eu #x\",2026-12-18 19:00,\"1,204\",88,7,4.2,31%\n"
            "\"What fits in a coin pocket? #y\",2026-12-19 19:00,3.4K,120,15,6.1,45%\n")
    posts = stats.parse("tiktok_content.csv", csv_.encode())
    assert [p["platform"] for p in posts] == ["tiktok", "tiktok"]
    assert posts[0]["views"] == 1204 and posts[1]["views"] == 3400 and abs(posts[1]["full"] - 0.45) < 1e-9
    m = stats.match(posts, ARCHIVE)
    assert [x["video"] for x in m] == ["2026_12_18_1", "2026_12_19_1"]
    lines = stats.brief_lines(m)
    assert lines[0] == "Best:" and "pocket_reveal" in lines[1] and "3400 views" in lines[1]
    assert "What fits in a coin pocket" not in "\n".join(lines)       # только паттерн хука (правило 03.12)


def test_instagram_semicolon_csv_russian_headers():
    csv_ = ("Описание;Время публикации;Просмотры;Охват;Сохранения;Ссылка\n"
            "What fits in a coin pocket?;2026-12-19;2 500;1900;12;https://www.instagram.com/reel/x\n")
    posts = stats.parse("export.csv", csv_.encode("utf-8-sig"))
    assert posts[0]["platform"] == "instagram" and posts[0]["views"] == 2500 and posts[0]["saves"] == 12


def test_xlsx_with_title_row_above_headers():
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Content report Dec 2026"])
    ws.append(["Description", "Date posted", "Views", "Likes"])
    ws.append(["Your wallet is not the place for it.", "2026-12-18", 900, 40])
    buf = io.BytesIO()
    wb.save(buf)
    posts = stats.parse("instagram.xlsx", buf.getvalue())
    assert posts == [{"platform": "instagram", "caption": "Your wallet is not the place for it.",
                      "file": "instagram.xlsx", "date": "2026-12-18", "views": 900.0, "likes": 40.0}]


def test_unrelated_file_and_unmatched_posts_give_nothing():
    assert stats.parse("notes.csv", b"a,b\n1,2\n") == []
    posts = [{"caption": "Somebody else's video", "views": 10.0, "platform": "tiktok"}]
    assert stats.match(posts, ARCHIVE) == [] and stats.brief_lines([]) == []


class FakeDrive:
    def __init__(self, files):
        self.files = files

    def list_files(self, folder, missing_ok=False):
        assert folder == "Статистика" and missing_ok
        return [{"Name": n, "Size": len(b)} for n, b in self.files.items()]

    def download(self, folder, name, dest, size=None, file_id=None):
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(self.files[name])
        return dest


def test_collect_reads_owner_folder(tmp_path):
    csv_ = b"Caption,Views\nWhat fits in a coin pocket?,500\nYour wallet is not the place for it.,100\n"
    res = stats.collect(FakeDrive({"tiktok.csv": csv_, "readme.txt": b"x"}), {"drive": {"stats": "Статистика"}},
                        ARCHIVE, tmp_path)
    assert res["files"] == ["tiktok.csv"] and res["posts"] == 2 and len(res["matched"]) == 2
    assert all("hook" not in m for m in res["matched"]) and res["brief"][0] == "Best:"
    assert stats.collect(FakeDrive({}), {"drive": {}}, ARCHIVE, tmp_path)["brief"] == []
