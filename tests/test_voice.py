"""Озвучка (planner/voice, audio/voice): владелец 31.12 «Я хочу чтобы была voice озвучка, но не на всех видео, а на тех, где агенты
считают самым логичным». Модель в тестах не скачиваем: вместо неё — короткий «голос» из тонов."""
import copy
import datetime as dt
import json
import shutil
from pathlib import Path
from types import SimpleNamespace as NS

import numpy as np
import pytest

from agents import bank, critic, llm, writer
from audio import live_click, physics, voice as sound
from planner import story, tr3d, trial, voice
from tests.test_accents import song, track
from tests.test_story import WHOLE, build, ctx, script, studio, take

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
CFG["voice"]["engine"] = "kokoro"        # ИИ-голос; живой — tests/test_live_voice
ON = {**CFG, "voice": {**CFG["voice"], "enabled": True}}
ST = voice.settings(ON)
DAY = dt.date(2027, 1, 20)
LINES = ["Condoms, but tidy?", "Room for two.", "Now zero drama."]


def speech(sec, seed=1):
    """Похоже на голос по форме: слоги, паузы, основной тон с обертонами."""
    t, rng = np.arange(int(sec * physics.SR)) / physics.SR, np.random.default_rng(seed)
    env = np.clip(np.sin(2 * np.pi * 4.5 * t) + 0.6, 0, 1) * np.minimum(1, np.minimum(t, sec - t) / 0.02)
    return 0.2 * env * sum(np.sin(2 * np.pi * 190 * k * t + rng.uniform(0, 6)) / k for k in range(1, 9))


def said(lens=(1.2, 1.0, 0.9), st=ST, lines=LINES, last=0.93):
    asked = []

    def speak(text, name, speed):
        asked.append((text, name, speed))
        return speech((last if text == st["cta"] else lens[[sound.clean(x, st["say"]) for x in lines].index(text)]) / speed)
    t = voice.Take(list(lines), st, speak)
    t.asked = asked
    return t


def plan(click=4.6, cuts=(0, 2.2, 4.2, 6.4), end=9.0, start2=2.4, more=()):
    """Готовый план: четыре клипа, три надписи, щелчок."""
    f, roles = 30, ("problem_hook", "open_inside", "close_click", "endcard")
    b = [*cuts, end]
    clips = [{"role": r, "from": round(b[k] * f), "durationInFrames": round((b[k + 1] - b[k]) * f), "src": f"c{k}.mp4"} for k, r in enumerate(roles)]
    scs = [{"text": t, "from": round(x * f), "durationInFrames": 45} for t, x in zip(LINES, (0, cuts[1], click - 0.3))]
    scs[1]["motion"] = {"enter": {"start": round((start2 - cuts[1]) * f)}}
    return {"fps": f, "durationInFrames": round(end * f), "clips": clips, "screens": scs}, [{"t": click, "kind": "magnet", "shut": True, "live": True}, *more]


# ---------------------------------------------------------------- когда звучит
def check(got, sfx, total):
    ph = got["phrases"]
    for a, b in zip(ph, ph[1:]):
        assert b["t"] - (a["t"] + a["dur"]) >= voice.GAP_S - 0.002                    # фразы не наезжают друг на друга
    for x in voice.clicks(sfx):
        assert all(x <= p["t"] - 0.1 + 1e-3 or x >= p["t"] + p["dur"] + 0.1 - 1e-3 for p in ph), x       # щелчок — в тишине
    assert ph[-1]["t"] + ph[-1]["dur"] <= total - voice.END_S + 1e-3
    assert voice.START_S[1] <= ph[0]["t"] <= voice.START_S[2]
    assert voice.AFTER_S[0] <= ph[2]["t"] - got["click"] <= voice.AFTER_S[1]


def test_the_voice_stands_around_the_click():
    props, sfx = plan()
    got = voice.timeline(props, sfx, said(), ST)
    check(got, sfx, 9.0)
    assert got["speed"] == 1.0 and [p["text"] for p in got["phrases"]] == LINES
    assert got["phrases"][1]["t"] == pytest.approx(2.45, abs=0.01)                   # вместе с первым словом своей надписи
    assert got["phrases"][2]["t"] == pytest.approx(4.6 + 0.18, abs=0.01)


def test_it_speeds_up_a_little_and_never_more():
    props, sfx = plan(click=4.05, cuts=(0, 2.2, 3.9, 6.4))
    got = voice.timeline(props, sfx, t := said((1.2, 1.68, 0.9)), ST)
    check(got, sfx, 9.0)
    assert 1.0 < got["speed"] <= ST["speed_max"] and max(s for *_, s in t.asked) <= 1.12
    with pytest.raises(ValueError, match="ответ не успевает"):
        voice.timeline(props, sfx, said((1.2, 2.2, 0.9)), ST)


@pytest.mark.parametrize("lens,why", [((2.9, 1.0, 0.9), "вопрос"), ((1.2, 1.0, 4.6), "до конца")])
def test_a_long_phrase_is_refused_not_cut(lens, why):
    props, sfx = plan()
    with pytest.raises(ValueError, match=why):
        voice.timeline(props, sfx, said(lens), ST)


def test_no_other_closing_under_the_words():
    """Второе закрытие (3D-переход со щелчком) под развязкой — голоса нет; виды переходов со щелчком в озвученный ролик не берём."""
    props, sfx = plan(more=[{"t": 5.2, "kind": "magnet", "shut": True, "t3d": True}])
    with pytest.raises(ValueError, match="щелчок на 5.20"):
        voice.timeline(props, sfx, said(), ST)
    assert set(tr3d.clicking()) == {"tr_doors", "tr_open"}


def test_it_says_the_screen_word_for_word():
    props, sfx = plan()
    props["screens"][1]["text"] = "Room for / two of them."
    with pytest.raises(ValueError, match="не те"):
        voice.timeline(props, sfx, said(), ST)
    assert sound.clean("POV: you're / a condom.", {"_note": "x", "POV": "P O V"}) == "P O V: you're a condom."
    assert sound.clean("Stop calling / it a wallet.") == "Stop calling it a wallet."


def finish(props, card=7.4, cta="Link in bio"):
    """Карточка конца: логотип и кнопка с card секунд до конца ролика."""
    f = props["fps"]
    return {**props, "endFrame": {"card": True, "cta": cta, "from": round(card * f), "durationInFrames": props["durationInFrames"] - round(card * f)}}


def test_the_last_words_are_link_in_bio():
    """Владелец 31.12: «пусть под конец голос говорит "link in bio"» — вместе с кнопкой, после развязки, до конца ролика."""
    (props, sfx), last = plan(), CFG["voice"]["cta"]
    assert last == "Link in bio."
    got = voice.timeline(finish(props), sfx, t := said(), ST)
    ph = got["phrases"]
    assert [p["text"] for p in ph] == [*LINES, last] and ph[3]["t"] == pytest.approx(7.4 + 0.2 + voice.CTA_S, abs=0.01)
    assert ph[3]["t"] + ph[3]["dur"] <= 9.0 - voice.CTA_END_S and len(voice.cues(got, t, ST)["phrases"]) == 4
    assert "«Link in bio.»" in voice.line({"on": True, "name": "live", "why": "-", "line": got})
    late = voice.timeline(finish(props, 5.0), sfx, said(), ST)["phrases"]                 # кнопка раньше развязки — ждём её
    assert late[3]["t"] == pytest.approx(late[2]["t"] + late[2]["dur"] + voice.GAP_S, abs=0.01)
    with pytest.raises(ValueError, match="призыв"):
        voice.timeline(finish(props), sfx, said(last=1.7), ST)
    for p, st in ((props, ST), (finish(props, cta=None), ST), (finish(props), {**ST, "cta": ""})):   # нет кнопки или выключен
        got = voice.timeline(p, sfx, t := said(st=st), st)
        assert len(got["phrases"]) == len(voice.cues(got, t, st)["phrases"]) == 3


def test_the_cut_leaves_room_for_the_words():
    """Монтаж знает длину фраз: хук и ответ помещаются, а без голоса длины те же, что и были."""
    t = said((2.6, 1.9, 1.2))
    args = (script(), 0.25, 120.0, 1.5)
    plain, loud_ = story.layouts(*args), story.layouts(*args, voice=t.need())
    assert story.layouts(*args, voice=None) == plain
    (a0, b0), _ = voice.room(t.need())
    fit = lambda ls: [a * 0.25 >= a0 - 0.05 and b * 0.25 >= b0 - 0.05 for _, (a, b, *_r) in ls]                      # noqa: E731
    assert loud_ and all(fit(loud_)) and not all(fit(plain))
    c = ctx([take("a", WHOLE), studio()])
    c.story["voice"] = said().need()
    from planner import script_video
    from tests.test_story import TRACK
    p = script_video.build(c, script(), TRACK, motion_on=True)
    assert voice.fits(p, said(), ST) == "" and p.sfx == script_video.build(c, script(), TRACK, motion_on=True).sfx       # план не тронут


# ---------------------------------------------------------------- кому
def sc(fit=3, use=True, **k):
    return {**script(), "voice": {"use": use, "writer": "", "fit": fit, "why": "реплика"}, **k}


@pytest.mark.parametrize("script_,on", [
    (sc(), True), (sc(2), True), (sc(1), False), (sc(use=False), False), (script(), False),
    ({**sc(use=False), "bank": "phone"}, True), ({**script(), "bank": "soundon", "voice": {"ban": True, "fit": 3}}, False),
    (sc(beats=[{"on_screen": "Condoms?"}, {"on_screen": "Plaire has a case."}, {"on_screen": "Now."}]), False)])
def test_who_gets_a_voice(script_, on):
    got, why = voice.decide(script_, ST, set(), DAY)
    assert got is on and why
    assert voice.needed(script_, ST) is on or "Plaire" in str(script_["beats"])       # движок зря не ставим
    assert not voice.needed(script_, None)


def days(*back, on=True):
    return [{"date": (DAY - dt.timedelta(days=k)).isoformat(), "voice": [{"on": on}]} for k in back]


@pytest.mark.parametrize("mem,ok", [
    ([], True), (days(1), False), (days(-1), False), (days(2, 4), True), (days(2, 4, 6), False), (days(2, 4, 7), True),
    (days(2, -2, -4), False), (days(1, 2, 3, on=False), True), ([{"date": "2027-01-19"}], True)])
def test_not_in_every_video(mem, ok):
    """Четвёртый за неделю и второй подряд — без голоса; считаем и готовые ролики вперёд (release.ahead)."""
    got, why = voice.decide(sc(), ST, voice.dates(mem), DAY)
    assert got is ok and (ok or "озвученн" in why)


def test_a_ready_video_counts_on_its_real_date():
    assert voice.dates([{"date": "2027-01-10", "after": "2027-01-21", "voice": [{"on": True}]}]) == {"2027-01-21"}


def test_the_owner_can_forbid_it():
    for skip in ("2027-01-20", "phone"):
        assert not voice.decide({**sc(), "bank": "phone"}, {**ST, "skip": [skip]}, set(), DAY)[0]


def test_the_click_jokes_are_closed_for_the_voice():
    mute = {e["id"] for e in bank.items() if e.get("voice") is False}
    assert mute == {"soundon", "waitclick", "headphoneson", "taporder"}
    e = next(e for e in bank.items() if e["id"] == "soundon")
    assert bank.script(e, bank.raw(e, CFG, "black", "studio_paper"), CFG, DAY)["voice"] == {"ban": True}


# ---------------------------------------------------------------- агенты: одно поле в тех же вызовах
def test_the_critic_marks_it_apart_from_the_total():
    row = {k: {"score": 2, "why": ""} for k in critic.CRITERIA}
    assert critic.total({**row, "voice_fit": {"score": 3, "why": "x"}}) == critic.total(row) == 14
    got = voice.judged(script(), {**row, "voice_fit": {"score": 3, "why": "спор"}})["voice"]
    assert got == {"fit": 3, "why": "спор"} and "voice" not in voice.judged(script(), row)


def test_the_agents_are_asked_only_when_it_is_on():
    brand = json.loads((ROOT / "brand.json").read_text(encoding="utf-8"))
    for cfg, on in ((CFG, False), (ON, True)):
        cfg = {**cfg, "voice": {**cfg["voice"], "enabled": on}}
        w, c = writer.static_prompt(cfg, brand), critic.params(cfg, [script()], [])
        text, sch = c["system"][0]["text"], json.dumps(c["output_config"])
        assert ("voice" in writer.schema(cfg)["properties"]["candidates"]["items"]["required"]) is on
        assert ("## Voice" in w) is ("voice_fit" in text) is ("voice_fit" in sch) is on and "<!--" not in w + text
    assert llm.section("a\n\n<!-- voice -->\nb\n<!-- /voice -->\n\nc", "voice", False) == "a\n\nc"


def test_the_writer_proposes():
    c = {**bank.raw(bank.items()[0], CFG, "black", "studio_paper"), "voice": {"use": True, "why": "спор"}}
    assert writer.to_script(c, CFG, DAY, 0)["voice"] == {"use": True, "writer": "спор"}


# ---------------------------------------------------------------- выключено и сломалось
def test_off_means_exactly_as_before():
    off = {**CFG, "voice": {**CFG["voice"], "enabled": False}}
    assert voice.settings(off) is None and voice.settings(off, True) and voice.settings(CFG)                  # включено 31.12 по слову владельца
    assert voice.settings({}) is None and not critic.voiced({})
    a, b = build([take("a", WHOLE), studio()]), build([take("a", WHOLE), studio()])
    assert a.props == b.props and a.sfx == b.sfx


def test_no_engine_no_voice_but_a_video(monkeypatch):
    log = []
    monkeypatch.setattr(sound, "ready", lambda: False)
    monkeypatch.setattr(sound, "setup", lambda log_: log_("нет сети") or False)
    assert voice.cast(sc(), ST, set(), DAY, log.append) == (None, "движок голоса не встал") and log
    monkeypatch.setattr(sound, "ready", lambda: True)
    monkeypatch.setattr(sound, "speak", lambda *a: 1 / 0)
    got, why = voice.cast(sc(), ST, set(), DAY)
    assert got is None and "ZeroDivisionError" in why
    monkeypatch.setattr(sound, "speak", lambda *a: speech(1.0))
    got, why = voice.cast(sc(), ST, set(), DAY)
    assert got.need()["lens"] == [1.0] * 3 and "3 из 3" in why


def test_a_broken_download_is_not_used(monkeypatch, tmp_path):
    import io
    monkeypatch.setattr(sound, "HOME", tmp_path)
    monkeypatch.setattr(sound.importlib.util, "find_spec", lambda n: object())
    monkeypatch.setattr(sound.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(b"not a model"))
    log = []
    assert sound.setup(log.append) is False and "сумма" in log[0] and not list(tmp_path.iterdir())


# ---------------------------------------------------------------- музыка под голос
def test_singing_or_loud_music_gets_no_voice():
    y, beats = song()
    from audio import accents
    chart = accents.chart(y, 22050, beats)
    calm, loud_ = {"bpm": 90, "hits": 1.5, "score": -0.8}, {"bpm": 140, "hits": 6.0, "score": 0.9}

    def tr(feel, sings, others=()):
        t = track(chart, feel=feel)
        t.lyrics, t.others = {"vocals": sings}, list(others)
        return t
    assert voice.suits(tr(calm, False)) and not voice.suits(tr(calm, True)) and not voice.suits(tr(loud_, False))
    t = tr(loud_, True, [tr(calm, True), tr(calm, False)])
    assert voice.suits(t) and t.feel == calm and t.lyrics == {"vocals": False}         # играет свой кусок без пения


def test_only_a_few_tracks_are_tried():
    long = {"dur": 60.0, "lyrics": {"words": []}}
    e = {**{f"{i}.mp3": long for i in range(9)}, "sung.mp3": {"dur": 30.0, "lyrics": {"words": [[k * 2.0, k * 2.0 + 1, "x"] for k in range(15)]}},
         "short.mp3": {"dur": 8.0}}
    assert voice.queue(["sung.mp3", "short.mp3", *(f"{i}.mp3" for i in range(9))], e) == [f"{i}.mp3" for i in range(voice.LOOK)]


def tune_music(sec=9.0, level=0.12):
    rng, t = np.random.default_rng(3), np.arange(int(sec * physics.SR)) / physics.SR
    x = level * (np.sin(2 * np.pi * 110 * t) + 0.5 * np.sin(2 * np.pi * 330 * t)) * (0.55 + 0.45 * np.exp(-((t % 0.5) / 0.12)))
    return np.repeat((x + 0.01 * rng.normal(size=len(t)))[:, None], 2, 1)


def test_the_music_is_one_level_from_the_first_frame():
    """Владелец 04.12: «почему музыка волнами, то громче, то тише» — под фразами не ныряет: одно число на весь ролик."""
    m = tune_music()
    phrases = [{"t": t, "x": speech(1.1, k) * g} for t, g, k in ((0.15, 1.0, 0), (2.6, 0.3, 1), (5.2, 2.0, 4))]
    bed, talk = sound.join(m, phrases, -9)
    assert np.allclose(bed, m * 10 ** (-9 / 20))
    got = [sound.loud(talk[int(p["t"] * physics.SR):][:len(p["x"]), 0]) for p in phrases]
    assert max(got) - min(got) < 0.5                                                 # три фразы одной громкости
    assert 8.0 <= np.mean(got) - physics.lufs(bed) <= 10.0
    mix_ = bed + talk
    gain = -14.0 - physics.lufs(mix_)
    assert 20 * np.log10(sound._tops(mix_).max()) + gain <= -2.0                     # общему ограничителю прижимать нечего
    assert np.abs(talk[:int(0.1 * physics.SR)]).max() == 0


def test_evenness_is_measured_outside_the_click():
    m = tune_music()
    a = m.copy()
    a[int(4.0 * physics.SR):int(4.1 * physics.SR)] *= 0.4
    assert sound.even(m, m * 0.7, []) < 0.1 and sound.even(m, a, []) > 3 and sound.even(m, a, [4.0]) < 0.1


def test_other_sounds_stay_under_the_voice(monkeypatch):
    monkeypatch.setattr(physics, "load", lambda p: np.repeat(0.9 * np.random.default_rng(1).normal(size=(physics.SR // 2, 1)) / 4, 2, 1))
    talk = np.repeat(speech(2.0)[:, None], 2, 1)
    whoosh, click = sound.under([{"t": 1, "kind": "whoosh", "file": "a.wav", "gain_db": -6}, {"t": 2, "kind": "magnet", "file": "m.wav", "shut": True, "gain_db": 0}],
                                Path("."), talk, -9)
    x = physics.load("a") * 10 ** (whoosh["gain_db"] / 20)
    assert sound._strong(x, 100) <= sound._strong(talk, 90) - sound.SFX_UNDER + 0.2 and whoosh["gain_db"] <= -15
    assert click["gain_db"] == 0 and "most_db" not in click                         # щелчок не трогаем: он громче всех


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="нужен ffmpeg")
def test_the_finished_sound(tmp_path):
    """Весь путь сведения: ровная музыка (≤ 0,5 дБ), −14 LUFS, пик ≤ −2 dBTP, щелчок громче соседних ударов; без голоса — как раньше."""
    from audio import music
    physics.write(tune_music(20.0), tmp_path / "m.wav")
    hit = np.random.default_rng(2).normal(size=(int(0.03 * physics.SR), 1)) * np.exp(-np.arange(int(0.03 * physics.SR))[:, None] / 200)
    physics.write(np.repeat(0.8 * hit / np.abs(hit).max(), 2, 1), tmp_path / "click.wav")
    tr = music.Track(str(tmp_path / "m.wav"), "m", 120.0, 0.0, [k / 2 for k in range(24)], [k * 2.0 for k in range(6)], room_s=20.0)
    cues = [{"t": 4.6, "kind": "magnet", "file": "click.wav", "gain_db": live_click.GAIN, "force": True, "live": True, "shut": True}]
    phrases = [{"t": t, "x": speech(1.1, k)} for k, t in enumerate((0.15, 2.4, 4.78))]
    plain = music.render(tr, tmp_path / "m.wav", copy.deepcopy(cues), tmp_path, 9.0, tmp_path / "a.wav")
    again = music.render(tr, tmp_path / "m.wav", copy.deepcopy(cues), tmp_path, 9.0, tmp_path / "b.wav", voice=None)
    assert "voice" not in plain and plain == again and (tmp_path / "a.wav").read_bytes() == (tmp_path / "b.wav").read_bytes()
    got = music.render(tr, tmp_path / "m.wav", copy.deepcopy(cues), tmp_path, 9.0, tmp_path / "v.wav", voice={"phrases": phrases, "under_db": -9})
    x = physics.load(tmp_path / "v.wav")
    assert got["voice"]["even"] <= 0.5 and got["voice"]["under_db"] == -9
    assert abs(physics.lufs(x) + 14) < 0.7 and 20 * np.log10(sound._tops(x).max()) <= -1.9
    win = lambda t: np.abs(x[int(t * physics.SR):int((t + 0.04) * physics.SR)]).max()                              # noqa: E731
    assert win(4.6) > 1.2 * max(win(t) for t in (4.0, 4.5, 6.5))


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="нужен ffmpeg")
def test_a_scene_hit_under_the_voice_does_not_press_the_music(tmp_path):
    """Глухой удар открытия приходится на первую фразу: место под потолком пиков делят он и голос, музыка не проседает (проба 31.12)."""
    from audio import music, scene_sound
    physics.write(tune_music(20.0), tmp_path / "m.wav")
    physics.write(scene_sound.opening(0.95, 3), tmp_path / "open.wav")
    tr = music.Track(str(tmp_path / "m.wav"), "m", 120.0, 0.0, [k / 2 for k in range(24)], [k * 2.0 for k in range(6)], room_s=20.0)
    cues = [{"t": 0.0, "kind": "scene", "file": "open.wav", "gain_db": -9.0, "accent": 0.95, "over": 12.0, "force": True}]
    got = music.render(tr, tmp_path / "m.wav", cues, tmp_path, 8.0, tmp_path / "v.wav",
                       voice={"phrases": [{"t": 0.15, "x": speech(1.4)}, {"t": 3.0, "x": speech(1.1, 2)}], "under_db": -9})
    x = physics.load(tmp_path / "v.wav")
    assert got["voice"]["even"] <= 0.5 and 20 * np.log10(sound._tops(x).max()) <= -1.9
    b = physics._band(x.mean(1), 40, 120)                                                                          # удар слышно
    e = lambda t: (b[int((t - 0.02) * physics.SR):int((t + 0.12) * physics.SR)] ** 2).mean()                      # noqa: E731
    assert e(0.97) > 2 * np.median([e(t) for t in np.arange(1.6, 6.5, 0.1)])


# ---------------------------------------------------------------- пробы, метка, отчёт
def test_trials():
    t = trial.parse("try:notawallet@desk,guess:voice")
    assert t == {"voice": True, "pair": False, "jokes": [("notawallet", "desk"), ("guess", None)]}
    assert trial.parse("try:whycase:pair")["pair"] and trial.parse("try:phone@black_desk:calm")["tracks"] == ["calm"]
    with pytest.raises(ValueError):
        trial.parse("try:a,b:calm")                                                  # разная музыка — для одной шутки


def test_the_engine_is_installed_only_when_needed(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "out"))
    monkeypatch.setattr(voice, "live", lambda st: True)
    voice.main(["need", "preview:try:guess:voice"])                                  # говорит человек — движок ИИ не нужен
    assert capsys.readouterr().out.strip() == "need=false" and not (tmp_path / "out").write_text("")
    monkeypatch.setattr(voice, "live", lambda st: False)
    for what, need in (("preview:try:guess:voice", "true"), ("preview:try:guess:calm", "false"), ("preview:agents:2027-01-20", "false"), ("", "false")):
        voice.main(["need", what])                                                   # голос выключен: ролик по дате движка не просит
        assert capsys.readouterr().out.strip() == f"need={need}"
    assert (tmp_path / "out").read_text().splitlines()[0] == "need=true"


def test_the_label_travels_with_the_video(monkeypatch, tmp_path):
    from scripts import publish as pub
    from scripts import youtube
    asked = []

    def http(method, url, **k):
        asked.append((url, dict(k.get("form") or {})))
        if url.endswith("/media") and "is_ai_generated" in k["form"] and refuse:
            raise pub.ApiError("unknown parameter")
        return {"id": "1", "uri": "https://up", "status_code": "FINISHED", "permalink": "https://p"}
    (tmp_path / "v.mp4").write_bytes(b"x")
    monkeypatch.setattr(pub, "http", http)
    monkeypatch.setattr(pub, "ig_conf", lambda: ("t", "https://graph", "u"))
    media = lambda: [f for u, f in asked if u.endswith("/media")]                                                   # noqa: E731
    refuse = False
    assert "ai_label" not in pub.ig_publish(tmp_path / "v.mp4", "x") and "is_ai_generated" not in media()[0]
    asked.clear()
    assert pub.ig_publish(tmp_path / "v.mp4", "x", voice=True)["ai_label"] == "поставлена" and len(media()) == 1
    asked.clear()
    refuse = True
    r = pub.ig_publish(tmp_path / "v.mp4", "x", "https://cover", voice=True)
    assert r["ok"] and "не принял" in r["ai_label"] and [("is_ai_generated" in f, "cover_url" in f) for f in media()] == [(True, True), (False, True)]
    assert sum(u.endswith("/media_publish") for u, _ in asked) == 1                 # дважды не публикуем
    import inspect
    assert "voice" in inspect.signature(youtube.publish).parameters


def test_the_folder_gets_its_mark():
    from planner import release
    assert release.TEXTS["ai_voice"] == voice.MARK == "ai_voice.txt" and "AI-generated content" in voice.LABEL


def test_the_report_and_the_memory():
    props, sfx = plan()
    v = {"on": True, "name": "af_heart", "speed": 1.0, "fit": 3, "why": "критик: 3 из 3 — спор", "line": voice.timeline(props, sfx, said(), ST),
         "mix": {"under_db": -9, "even": 0.1}}
    text = voice.line(v)
    assert "af_heart" in text and "«Room for two.»" in text and "щелчок 4,60 с" in text and "9 дБ тише" in text
    assert voice.brief(v) == {k: v[k] for k in ("on", "name", "speed", "fit", "why")}
    assert voice.line({"on": False, "why": "критик: 1 из 3"}) == "без голоса: критик: 1 из 3"
    from agents import stats
    rec = {"id": "a", "date": "2027-01-20", "caption_tt": "Give your condoms a case.", "voice": voice.brief(v), "pace": "calm"}
    got = stats.match([{"caption": "Give your condoms a case.", "date": "2027-01-21", "views": 10}], [rec])[0]
    assert got["voice"] is True and got["pace"] == "calm"
    assert NS(**got).views == 10
