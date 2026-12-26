"""Тесты валидатора текстов. Запуск: python3 -m unittest discover -s tests"""
import unittest

from qc import text_check as tc
from qc.text_check import check_bank, check_caption, check_item, check_screen, split_phrase


class Screen(unittest.TestCase):
    def ok(self, t, role="screen"):
        self.assertEqual(check_screen(t, role), [], t)

    def bad(self, t, role="screen"):
        self.assertNotEqual(check_screen(t, role), [], t)

    def test_good_examples(self):
        for t in ["Introducing Plaire.", "Stop keeping condoms in your wallet.",
                  "Holds 2. Feels like nothing.", "Eco-leather. Magnetic. Ultra-slim.",
                  "Carrying a condom case while clubbing >", "POV: no more crushed wrappers",
                  "€29 · Free EU shipping · plaire.eu", "Underrated case", "Holds two."]:
            self.ok(t)

    def test_forbidden(self):
        for t in ["Genuine leather.", "Real leather feel", "Leather-look case", "Snap closure",
                  "Discreet packaging", "Best-selling case", "The #1 case", "Sold out soon",
                  "Limited stock", "Rated by you", "Read the reviews"]:
            self.bad(t)

    def test_unverified(self):
        for t in ["Vegan and waterproof", "Handmade in Italy", "20% off today", "Big sale",
                  "Lifetime warranty", "Free returns"]:
            self.bad(t)

    def test_facts(self):
        self.bad("Only €25")
        self.bad("Holds 3")
        self.bad("Holds three condoms")
        self.bad("30-day returns")
        self.bad("Free delivery")
        self.bad("Free shipping worldwide")
        self.bad("Leather case")
        self.ok("14-day returns")
        self.ok("Free shipping to all EU countries")

    def test_form(self):
        self.bad("one two three four five six seven")
        self.bad("Wow!")
        self.bad("Nice case 🔥")
        self.bad("BEST CASE")
        self.ok("PLAIRE — ECO-LEATHER CASE", role="eyebrow")
        self.bad("#condomcase")


class Split(unittest.TestCase):
    def test_split_keeps_limit(self):
        s = split_phrase("Tell me you're prepared without telling me")
        self.assertGreater(len(s), 1)
        for part in s:
            self.assertEqual(check_screen(part), [], part)

    def test_short_not_split(self):
        self.assertEqual(split_phrase("Introducing Plaire."), ["Introducing Plaire."])


class Item(unittest.TestCase):
    def test_native_no_eyebrow(self):
        self.assertNotEqual(check_item({"style": "native", "screens": ["Hi there"], "eyebrow": "X"}), [])

    def test_native_max_two_screens(self):
        self.assertNotEqual(check_item({"style": "native", "screens": ["a b", "c d", "e f"]}), [])


class Caption(unittest.TestCase):
    """Владелец 26.12: «в описании добавляй, что кейс можно купить на сайте или ссылка в описании. Только оформи это красиво!»"""
    TT = ("Do your condoms match your bag?\n\nThe Plaire condom case. Eco-leather, holds two.\n"
          "Shop at plaire.eu or tap the link in bio.\n\n#plaire #condomcase #datenight")

    def test_good(self):
        for k in ("tiktok", "instagram"):
            self.assertEqual(check_caption(self.TT, k), [])

    def test_sound_line_ignored(self):
        self.assertEqual(check_caption(self.TT + "\n[sound: Track, 120 BPM, from 12s]", "tiktok"), [])

    def test_bad(self):
        for bad in (self.TT + " #fyp", self.TT.replace("plaire.eu", "our site"), self.TT.replace("link in bio", "link"),
                    self.TT.replace("condom case", "case"), self.TT.replace("\n\n", "\n"), self.TT.replace("bag?", "bag? €19 only."),
                    "Nice case. plaire.eu #plaire #condomcase #x", self.TT.replace("#datenight", "#datenight\nsecond line"),
                    self.TT.replace("Do your condoms match your bag?", "Where are the condoms?")):
            self.assertNotEqual(check_caption(bad, "tiktok"), [], bad)

    def test_short_caption_lays_out_any_text(self):
        from scripts.publish import short_caption
        out = short_caption("Slim condom case. Holds 2.\nFree EU shipping\nLink in bio — plaire.eu\n#condomcase #plaire #a #b #fyp")
        self.assertEqual(check_caption(out, "tiktok"), [])
        hook, shop, tags = out.split("\n\n")
        self.assertEqual((hook, tags), ("Slim condom case.", "#plaire #condomcase #a"))
        self.assertEqual(len(shop.splitlines()), 2)
        self.assertEqual(short_caption(out), out)                          # публикация зовёт ту же функцию — вид тот же
        for t in ("#fyp", "#foryou", "#viral"):                            # запрещены (brand.json, владелец 18.12)
            self.assertNotIn(t, short_caption(f"Slim condom case. plaire.eu #plaire {t} #edc"))
            self.assertNotIn(t, short_caption(out + " " + t))

    def test_words_the_owner_changed_in_the_tab_stay(self):
        from scripts.publish import short_caption
        mine = "My own first line.\n\nOnly two left in black.\nplaire.eu\n\n#plaire #condomcase #edc"
        self.assertEqual(short_caption(mine), mine)

    def test_every_shop_line_is_true_and_short(self):
        for a in tc.WHAT:
            for b in tc.SHOP:
                b = b.format(site="plaire.eu")
                self.assertEqual(tc._common_errors(f"{a} {b}"), [])
                self.assertIn("condom case", a.lower())
                self.assertLessEqual(max(len(a), len(b)), 50)

    def test_shop_lines_differ_and_do_not_repeat_the_first_line(self):
        hooks = ["Do your condoms match your bag?", "We need to talk.", "Your condoms are served.", "Hear me out.", "It's not a ring.",
                 "Red flag or green flag?", "Turn the sound on.", "New year, new me."]
        self.assertGreater(len({tuple(tc.shop_lines(h)) for h in hooks}), 5)
        self.assertNotIn("mini wallet", tc.shop_lines("A condom case that looks like a mini wallet.")[0])


class Bank(unittest.TestCase):
    def test_texts_json_passes(self):
        self.assertEqual(check_bank(), [])


if __name__ == "__main__":
    unittest.main()


def test_hook_needs_benefit_fix01():
    from qc import text_check as t
    assert t.check_item({"kind": "hook", "style": "premium", "screens": ["Small case. Calm mind."]})
    assert not t.check_item({"kind": "hook", "style": "premium", "screens": ["Your wallet crushes condoms."]})
    assert not t.check_item({"kind": "hook", "style": "premium", "purpose": "promote", "screens": ["Introducing Plaire."]})
