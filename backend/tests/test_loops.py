"""메인 루프: 올린 것이 무엇인지 가리고, 구간마다 그대로 · 새 코드로 · 쉼 (2026-12-24)."""

from collections import Counter
from random import Random
from statistics import median

import pytest

from app.agent.prompt import project_summary
from app.generate.embellish import varied
from app.generate.moods import CHOICES, GUITARS, KEYBOARDS, OPEN, SOUNDS, pick_sounds
from app.generate.riff import VOICES
from app.generate.sheets import SHEETS
from app.models.project import Note, Project, SampleRef, Track
from app.tools import arrange, form, run_tool, samples
from app.tools.arrange import LOCKED, face_of
from app.tools.base import ToolError
from app.tools.loops import candidates, guess_use, layers, repeats
from app.tools.samples import SampleInfo
from tests.conftest import sounds_like

ALL = [{"role": r} for r in ("drums", "bass", "keys", "arp", "pad")]
WHOLE = ["pre", "chorus", "second", "bridge", "outro"]
CHORDS = [(57, 60, 64), (53, 57, 60), (60, 64, 67), (55, 59, 62)]


def up(notes, name="Track 1", **more):
    return Project(id="lp", tempo=140, tracks=[Track(id="t1", name=name, notes=notes, **more)])


def riff(bars=8):
    """화음과 윗소리가 섞인 루프"""
    out = []
    for b in range(bars):
        c = CHORDS[b % 4]
        out += [Note(pitch=p, start=b * 4, duration=1.5, velocity=80) for p in c]
        out += [Note(pitch=c[i % 3] + 12, start=b * 4 + x, duration=.5, velocity=84) for i, x in enumerate((1.5, 2, 2.5, 3.5))]
    return up(out)


def song(bars=8):
    """숨 쉬는 자리가 있는 노래"""
    line = [(69, 72, 71), (69, 67, 65), (67, 72, 76), (74, 71, 67)]
    return up([Note(pitch=line[(b + b // 4) % 4][i], start=b * 4 + i * .75, duration=.7, velocity=88) for b in range(bars) for i in range(3)])


def bars(t, a, z):
    return sorted((round(n.start - a * 4, 2), n.pitch) for n in t.notes if a * 4 - .05 <= n.start < z * 4 - .05)


def by(p):
    return {t.name: t for t in p.tracks}


def whole(p, **loop):
    laid = run_tool(p, "arrange", {"style": "trap", "parts": ALL}).project
    return run_tool(laid, "add_sections", {"sections": WHOLE, "style": "trap", **({"loop": loop} if loop else {})})


def test_guess_from_the_notes():
    block = up([Note(pitch=p, start=b * 4, duration=4) for b in range(8) for p in CHORDS[b % 4]])
    assert [guess_use(p, p.tracks[0]) for p in (riff(), song(), block)] == ["loop", "tune", "chords"]
    short = up([Note(pitch=60 + i * 3, start=b * 4 + i, duration=.5) for b in range(8) for i in range(4)])
    assert repeats(short, short.tracks[0]) == 1 and guess_use(short, short.tracks[0]) == "loop"
    assert "짐작: 메인 루프" in project_summary(riff()) and "확실하지 않음" in project_summary(song())


# 비워 두면 곡마다 다르다 (form.py LOOPS · SWAPS · GAPS). 하나하나가 제대로 되는지 보는 시험은 적어 준다
PLAN = {"pre": "vary", "chorus": "play", "verse2": "play", "pre2": "thin", "chorus2": "play", "bridge": "vary", "last": "lift", "outro": "thin", "swap": ["verse2", "bridge"], "swap_to": 24, "gap": ["chorus", "verse2"], "melody": []}


def test_uploaded_loop_changes_instead_of_dropping_out():
    r = whole(riff(), **PLAN)
    tracks = by(r.project)
    t, guitar = tracks["Track 1"], next(x for n, x in tracks.items() if n.startswith("Track 1 · "))
    first, starts = bars(t, 0, 8), lambda x, a, z: {s for s, _ in bars(x, a, z)}
    for a in range(0, 60, 4):
        assert bool(bars(t, a, a + 4)) != bool(bars(guitar, a, a + 4)) or a in (28, 48, 52)  # 통째로 비는 네 마디도 둘이 같이 치는 데도 없다 (2절 프리만 비우는 곡이 있고, 마지막 후렴은 겹쳐 친다)
    pre = bars(guitar, 8, 12)
    assert not bars(t, 8, 12) and starts(guitar, 8, 12) <= starts(t, 0, 4) and len(starts(guitar, 8, 12)) == len(pre)  # 프리: 코드가 바뀌니 메인은 쉬고 다른 악기가 그 멜로디를
    assert bars(t, 12, 16) == [x for x in bars(t, 0, 4) if x[0] < 14] and bars(t, 32, 36) == bars(t, 0, 4)  # 후렴: 네 마디 끝 두 박만 비었다 다시
    for a in (16, 24, 36):  # 뒤 네 마디는 다 친다
        assert starts(t, a, a + 4) == starts(t, 4, 8)
    assert bars(t, 24, 28) == bars(t, 4, 8)
    assert guitar.program == 24 and guitar.use == "loop" and not bars(t, 20, 24) and not bars(t, 40, 48)  # 2절 앞 절반 · 브리지: 다른 악기로
    assert bars(guitar, 20, 24) == [x for x in bars(t, 0, 4) if x[0] < 14] and starts(guitar, 40, 48) <= starts(t, 0, 8)
    assert not bars(guitar, 0, 8) and not bars(guitar, 12, 20) and not bars(guitar, 24, 28) and not bars(guitar, 32, 40) and not bars(guitar, 56, 60)
    assert not bars(t, 28, 32) and bars(guitar, 28, 32) in ([], pre)
    assert set(first) == set(bars(t, 48, 56)) and starts(guitar, 48, 56) <= starts(t, 48, 56)  # 마지막 후렴: 메인은 그대로, 다른 악기가 그 멜로디를 겹쳐
    assert "Main Loop" not in tracks and "Dark Keys" not in tracks  # 얼굴이 둘이 되지 않게
    chorus = next(x for x in r.data["sections"] if x["kind"] == "chorus")
    assert chorus["loop"] == "play" and len(chorus["chords"]) == 16  # 반 마디마다 바뀌는 루프
    assert "메인 루프 쉼" not in r.summary and "끝 두 박 비움" in r.summary and "loop_note" not in r.data


def test_llm_chooses_each_turn():
    r = whole(riff(), pre="play", chorus="rest", verse2="rest", pre2="thin", chorus2="play", bridge="rest", last="play", outro="rest", swap=[], gap=[], melody=[])
    t = by(r.project)["Track 1"]
    assert bars(t, 8, 11) == bars(t, 0, 3)
    assert not bars(t, 12, 24) and {s for s, _ in bars(t, 24, 28)} == {s for s, _ in bars(t, 4, 8)} and not bars(t, 40, 48) and not bars(t, 56, 59)
    assert 0 < len(bars(t, 28, 32)) < len(bars(t, 8, 12))
    other = [x for x in r.project.tracks if x.use == "loop" and x.id != "t1"]
    assert len(other) == 1 and all(bars(other[0], a, a + 8) and not bars(t, a, a + 8) for a in (32, 48))  # 1절에서 쉰 후렴은 코드가 새것이라, 2절에서도 다른 악기가 친다
    assert "after_bar 8" in r.data["loop_note"]  # 통째로 쉬는 곳이 넷


def test_swapped_sound_is_one_track_and_stays_in_its_range():
    r = whole(riff(), swap=["chorus", "last"], swap_to=73)  # 플루트
    flute = [x for x in r.project.tracks if x.use == "loop" and x.id != "t1"]
    assert len(flute) == 1 and flute[0].program == 73 and min(n.pitch for n in flute[0].notes) >= 55
    assert bars(flute[0], 12, 20) and bars(flute[0], 48, 56) and not bars(flute[0], 32, 40)
    again = run_tool(r.project, "add_sections", {"sections": ["bridge"], "after_bar": 40, "style": "trap", "loop": {"swap": ["bridge"], "swap_to": 73}})
    assert len([x for x in again.project.tracks if x.use == "loop"]) == 2  # 다시 불러도 같은 트랙


def test_said_progression_moves_the_loop():
    laid = run_tool(riff(), "arrange", {"style": "trap", "parts": ALL}).project
    r = run_tool(laid, "add_sections", {"sections": ["chorus"], "style": "trap", "chorus_progression": ["Dm", "Bb", "F", "C"]})
    row = r.data["sections"][0]
    assert row["loop"] in ("vary", "new") and row["chords"][:4] == ["Dm", "Bb", "F", "C"]
    t, other = by(r.project)["Track 1"], next(x for n, x in by(r.project).items() if n.startswith("Track 1 · "))
    assert not bars(t, 8, 16) and {p % 12 for s, p in bars(other, 8, 9) if s == 0} <= {2, 5, 9}
    assert {s for s, _ in bars(other, 8, 9)} <= {s for s, _ in bars(t, 0, 1)}


def test_what_was_said_wins_and_is_told():
    r = run_tool(song(), "arrange", {"style": "trap", "parts": ALL, "given": [{"track_id": "t1", "use": "loop"}]})
    assert "메인 루프로 봤어요" in r.summary and r.data["given"] and "Main Loop" not in by(r.project)
    r = run_tool(song(), "arrange", {"style": "trap", "parts": ALL})
    assert "노래 멜로디로 봤어요" in r.summary and "Main Loop" in by(r.project) and not candidates(r.project)
    with pytest.raises(ToolError):
        run_tool(song(), "arrange", {"parts": ALL, "given": [{"track_id": "t9", "use": "loop"}]})


@pytest.mark.parametrize("style", ["trap", "pop", "kpop", "rnb"])
def test_app_writes_one_hook_for_the_song(style):
    p = run_tool(song(), "arrange", {"style": style, "parts": ALL, "progression": ["Am", "F", "C", "G"]}).project
    q = run_tool(p, "add_sections", {"sections": WHOLE, "style": style, "loop": {**PLAN, "chorus": "vary"}}).project
    hook, tune = by(q)["Main Loop"], by(q)["Track 1"]
    rhythm = lambda a, z: {round(s * 8) for s, _ in bars(hook, a, z)}
    assert rhythm(0, 2) and rhythm(0, 2) == rhythm(12, 14) == rhythm(48, 50) == rhythm(8, 10)
    other = next(x for n, x in by(q).items() if n.startswith("Main Loop · "))
    assert bars(other, 20, 24) and bars(other, 40, 48) and not bars(hook, 20, 24) and 0 < len(bars(hook, 28, 32)) < len(bars(hook, 8, 12)) and set(bars(hook, 12, 20)) < set(bars(hook, 48, 56))
    assert len({n.pitch for n in hook.notes}) >= 3
    rub = sum(max(0, min(a.start + a.duration, b.start + b.duration) - max(a.start, b.start)) for a in hook.notes for b in tune.notes if (a.pitch - b.pitch) % 12 in (1, 11))
    assert rub < 1


def test_hook_comes_back_like_human_loops():
    """리듬만 되풀이하고 음은 마디마다 새로 뽑았더니 "일단 멜로디가 다별로야" (2026-12-29). 사람 루프는 같은 자리에 같은 음이 75% 되돌아온다"""
    back, seen = [], set()
    for style in ("trap", "rnb", "kpop", "pop"):
        for n in range(4):
            made = run_tool(song().model_copy(update={"id": f"hook{n}"}), "arrange", {"style": style, "parts": ALL}).project
            line = made.band.riff
            bars = [{(at % 16, p) for at, _, p in line if at // 16 == b} for b in range(4)]
            back.append(max(sum(len(bars[a] & bars[b]) / len(bars[a] | bars[b]) for a, b in two) / 2 for two in (((0, 1), (2, 3)), ((0, 2), (1, 3)))))
            seen.add(tuple(line))
            assert len({p for _, _, p in line}) >= 3
    assert sum(back) / len(back) > .6
    assert len(seen) == 16  # 곡마다 다르게


def test_only_asked_parts_get_a_hook():
    assert "Main Loop" not in by(run_tool(song(), "arrange", {"style": "trap", "parts": ALL[:2]}).project)


@pytest.mark.parametrize("style, more", [("lofi", {"Chords", "Arp"}), ("jpop", {"Piano", "Dist Guitar L", "Clean Guitar"}), ("funk", {"Clav", "Cut Guitar"}), ("trap", {"Dark Keys", "Main Loop"})])
def test_whole_backing_means_every_part(style, more):
    """"반주 전부 깔아줘는 왜 드럼 베이스 패드만 까는거야?" (2026-12-28)"""
    three = {"style": style, "parts": [{"role": "drums"}, {"role": "bass"}, {"role": "pad"}]}
    assert more <= by(run_tool(song(), "arrange", three).project).keys()
    assert not more & by(run_tool(song(), "arrange", {**three, "picked": True}).project).keys()  # 집어 말했으면 그것만


def test_uploaded_loop_keeps_its_place():
    three = {"style": "lofi", "parts": [{"role": "drums"}, {"role": "bass"}, {"role": "pad"}]}
    made = by(run_tool(riff(), "arrange", three).project)
    assert "Arp" not in made and "Pad" in made
    padded = run_tool(song(), "arrange", {"style": "lofi", "picked": True, "parts": [{"role": "pad"}]}).project
    more = run_tool(padded, "arrange", {"style": "lofi", "parts": [{"role": "drums"}, {"role": "bass"}, {"role": "keys"}]}).project
    assert sum(t.name.startswith("Pad") for t in more.tracks) == 1  # 있는 패드 위에 패드를 또 깔지 않는다


def test_forgotten_hook_is_added_unless_parts_were_picked():
    """Haiku는 "어둡게 · 잔잔하게"에서 arp를 빼 버렸다 — "멜로디는 있는데 메인루프가 없네??" ([듣기98])"""
    parts = [{"role": "drums"}, {"role": "bass"}, {"role": "keys", "tone": {"bright": 2}}, {"role": "pad"}]
    r = run_tool(song(), "arrange", {"style": "trap", "parts": parts})
    assert "Main Loop" in by(r.project) and "메인 루프" in r.summary
    calm = [{"role": "drums", "density": "low"}, {"role": "bass", "bass_style": "root"}, *parts[2:]]
    made = by(run_tool(song(), "arrange", {"style": "pop", "parts": calm}).project)
    assert "Main Loop" in made and "Cut Guitar" not in made
    assert "Main Loop" not in by(run_tool(song(), "arrange", {"style": "trap", "parts": parts, "picked": True}).project)
    assert "Main Loop" not in by(run_tool(riff(), "arrange", {"style": "trap", "parts": parts}).project)  # 올린 루프가 이미 있다
    late = [{**p, "bars": [5, 8]} for p in parts]
    assert min(n.start for n in by(run_tool(song(), "arrange", {"style": "trap", "parts": late}).project)["Main Loop"].notes) >= 15


def _look(notes):
    """(마디당 치는 수, 한 번에 울리는 음, 평균 길이)"""
    on = {n.start for n in notes}
    return len(on) / 8, len(notes) / len(on), sum(n.duration for n in notes) / len(notes)


@pytest.mark.parametrize("style", ["trap", "kpop", "pop", "rnb"])
def test_mood_changes_the_instruments_and_the_hook(style):
    """어두운 힙합과 밝은 힙합이 하이햇 28음만 달랐다 ([듣기100]). 실제 곡처럼 어두우면 길게 한 줄로, 밝으면 짧게 겹쳐 친다."""
    picks = [[pick_sounds([m], style, f"s{i}")["arp"] for i in range(100)] for m in ("어두움", "밝음")]
    assert sum(a != b for a, b in zip(*picks)) >= 40  # 분위기가 아무 일도 안 하면 0. 곡마다 뽑으니 우연히 같은 곡도 있다
    single = lambda p: not VOICES[face_of(p.band)].hands  # noqa: E731  # 두 손 건반은 늘 겹쳐 친다
    looks = {m: [_look(by(p)["Main Loop"].notes) for i in range(20 if style in ("trap", "rnb") else 4)
                 if single(p := run_tool(song().model_copy(update={"id": f"s{i}"}), "arrange", {"style": style, "parts": ALL, "mood": [m]}).project)] for m in ("어두움", "밝음")}  # 곡마다 다르므로 평균으로
    a, b = ([sum(x[k] for x in v) / len(v) for k in range(3)] for v in looks.values())
    assert a[1] == 1 and b[1] > 1.2
    assert a[2] > b[2] or style in ("kpop", "pop")  # 이 둘은 차이가 작아(.44 · .40박) 30곡은 재야 보인다
    # "어두운게 아닌거같은데 너무 밝게 느껴져" ([듣기103]): 반음으로 움직인다 (높이는 상관없다)
    hooks = [by(p)["Main Loop"].notes for i in range(24 if style == "trap" else 10) if single(p := run_tool(song().model_copy(update={"id": f"d{i}"}), "arrange", {"style": style, "parts": ALL, "mood": ["어두움"]}).project)]
    moves = [abs(x.pitch - y.pitch) for h in hooks for x, y in zip(h, h[1:])]
    assert sum(m == 1 for m in moves) / len(moves) > .1  # 사람이 만든 단조 루프는 15 ~ 25%
    plain = by(run_tool(song(), "arrange", {"style": style, "parts": ALL}).project)
    assert plain["Main Loop"].program in {SOUNDS[n].program for n in (*CHOICES["arp"][style], *OPEN["arp"])}


def test_every_genre_is_free_to_pick_other_instruments():
    """ "모든곡에는 자유도를 줘야하는거아니야 우선??" (2026-12-30): 24장르 가운데 18장르가 여덟 곡 모두 팩 소리였고 셋은 늘 피아노였다"""
    for style in SHEETS:
        picks = [pick_sounds(m, style, f"s{i}", style in LOCKED) for m in ([], ["어두움"], ["밝음"], ["잔잔함"]) for i in range(30)]
        assert len({p["arp"] for p in picks}) >= 5 and max(Counter(p["arp"] for p in picks).values()) <= 80, style
        for m in ("어두움", "신남", "몽환", "밝음"):  # 분위기도 틀이 아니다. 테크하우스 "신남"은 백 번 모두 신스 리드였다
            assert max(Counter(pick_sounds([m], style, f"s{i}", style in LOCKED)["arp"] for i in range(100)).values()) <= 92, (style, m)
        assert any(p["arp"] in GUITARS for p in picks), style
        if style in LOCKED:  # 밴드의 리듬에 맞춰 한 줄로 치는 장르는 목록에 없던 두 손 건반을 부르지 않는다
            assert all(p["arp"] in CHOICES["arp"][style] for p in picks if p["arp"] in KEYBOARDS), style


def test_a_picked_guitar_stays_a_guitar_through_the_song():
    """샘플팩이 있어도 뽑힌 기타는 팩 소리로 덮이지 않고, 구간을 이어도 같은 손으로 친다"""
    pack = [SampleInfo(id=f"p{i}", name=f"PLUCK {i}", kind="pluck", root=60, length=2, brightness=.3, tone=sounds_like("24")) for i in range(25)]
    seen = set()
    for i in range(24):
        with samples.library(pack):
            p = run_tool(song().model_copy(update={"id": f"g{i}"}), "arrange", {"style": "rnb", "parts": ALL}).project
            t = by(p)
            strum, loop = t.get("Strum Guitar"), t["Main Loop"]
            guitar = loop.program in {SOUNDS[n].program for n in GUITARS}
            assert not guitar or loop.sample is None
            assert ("strum" in p.band.grooves) >= bool(strum) and (not strum or strum.program == 25 and strum.sample is None)
            if not strum or "strum" in seen:
                continue
            seen.add("strum")
            q = run_tool(p, "add_sections", {"sections": ["pre", "chorus"], "style": "rnb", "verse_end": p.bar_count}).project
            more = next(x for x in q.tracks if x.id == strum.id)
            late = [n for n in more.notes if n.start >= p.bar_count * 4]
            assert more.program == 25 and late and q.band.grooves["face"] == p.band.grooves["face"]
            assert len({n.start for n in late}) > .8 * len(late)  # 줄을 하나씩 훑거나 뜯는다
    assert seen


def test_named_instrument_wins_over_the_mood():
    parts = [{"role": "drums"}, {"role": "bass"}, {"role": "pad"}, {"role": "keys", "program": 19}, {"role": "arp", "program": 105}]
    r = run_tool(song(), "arrange", {"style": "trap", "parts": parts, "mood": ["신남"]})
    made = by(r.project)
    assert made["Bell"].program == 105 and made["Dark Keys"].program == 19 and "Dark Keys =" not in r.summary


def test_moody_hook_goes_on_through_the_sections():
    laid = run_tool(song(), "arrange", {"style": "trap", "parts": ALL, "mood": ["애틋함"]}).project
    q = run_tool(laid, "add_sections", {"sections": WHOLE, "style": "trap"}).project
    hook = by(q)["Main Loop"]
    assert hook.program == by(laid)["Main Loop"].program and max(n.start for n in hook.notes) > 40


def test_band_follows_a_loop_that_comes_in_early():
    """루프가 4박째에 다음 코드로 먼저 넘어가면 808 · 패드도 거기서 바뀐다 (마디선까지 기다려 반음으로 부딪혔다)."""
    notes = []
    for b in range(0, 8, 2):
        for low, start, held in ((50, b * 4, 3), (51, b * 4 + 3, 5)):  # Dm은 세 박, Eb은 한 박 먼저
            notes += [Note(pitch=p, start=start, duration=held) for p in (low, low + (3 if low == 50 else 4), low + 7)]
        notes += [Note(pitch=74, start=b * 4 + x, duration=.4) for x in (1, 1.5, 2)] + [Note(pitch=79, start=b * 4 + 4 + x, duration=.4) for x in (0, .5, 1, 2)]
    q = run_tool(up(notes), "arrange", {"style": "trap", "parts": ALL, "given": [{"track_id": "t1", "use": "loop"}]}).project
    early = [n for t in ("808", "Pad") for n in by(q)[t].notes if n.start < 4 - .05 and n.start + n.duration > 3.2]
    assert early and all(n.pitch % 12 not in (2, 9) and n.start >= 2.9 for n in early)  # Dm의 음이 남아 있지 않다. 파는 Eb의 9음


def test_thick_loop_is_turned_down_unless_volume_was_set():
    ask = {"style": "trap", "parts": ALL, "given": [{"track_id": "t1", "use": "loop"}]}
    r = run_tool(riff(), "arrange", ask)
    assert by(r.project)["Track 1"].volume < 100 and "낮췄어요" in r.summary
    mine = up(riff().tracks[0].notes, volume=110)
    assert by(run_tool(mine, "arrange", ask).project)["Track 1"].volume == 110


def packed_loop(bars=8, **more):
    """루프 팩 MIDI처럼 낮은 음 · 화음 · 빠른 윗가락이 한 트랙에 합쳐진 것"""
    out = []
    for b in range(bars):
        c = CHORDS[b % 4]
        out += [Note(pitch=c[0] - 24, start=b * 4, duration=3.5, velocity=80)]
        out += [Note(pitch=p, start=b * 4, duration=3.5, velocity=80) for p in c]
        out += [Note(pitch=c[i % 3] + 24, start=b * 4 + .5 + i * .5, duration=.4, velocity=84) for i in range(6)]
    return up(out, **more)


def test_loop_with_several_players_gets_several_sounds():
    p = packed_loop()
    parts = layers(p.tracks[0])
    assert {k: len(v) for k, v in parts.items()} == {"top": 48, "mid": 24, "low": 8}
    assert "낮은 음이 한 트랙에 합쳐져 있음" in project_summary(p)
    # 한 악기로 친 것 · 악기를 정해 둔 것은 나누지 않는다
    assert not layers(riff().tracks[0]) and not layers(packed_loop(name="Sad Piano").tracks[0]) and not layers(packed_loop(program_set=True).tracks[0])
    laid = run_tool(p, "arrange", {"style": "trap", "parts": ALL})
    t = by(laid.project)
    mine = [t["Track 1"], t["Track 1 · 화음"], t["Track 1 · 낮은 음"]]
    assert "3악기로 나눴어요" in laid.summary and mine[0].id == "t1" and len({x.program for x in mine}) == 3 and all(x.use == "loop" for x in mine)
    assert mine[1].volume < mine[0].volume  # 화음이 얼굴을 묻지 않게
    assert sorted((n.start, n.pitch) for x in mine for n in x.notes) == sorted((n.start, n.pitch) for n in p.tracks[0].notes)  # 음은 하나도 안 빠진다
    again = run_tool(laid.project, "arrange", {"style": "trap", "parts": ALL}).project
    assert sum(x.use == "loop" for x in again.tracks) == 3
    one = run_tool(p, "arrange", {"style": "trap", "parts": ALL, "given": [{"track_id": "t1", "use": "loop", "one_player": True}]})
    assert "Track 1 · 화음" not in by(one.project) and "나눴어요" not in one.summary


def test_layers_go_through_the_song_together():
    p = packed_loop()
    laid = run_tool(p, "arrange", {"style": "trap", "parts": ALL}).project
    r = run_tool(laid, "add_sections", {"sections": WHOLE, "style": "trap", "loop": PLAN})
    t = by(r.project)
    face, chords = t["Track 1"], t["Track 1 · 화음"]
    guitar = next(x for n, x in t.items() if n == "Track 1 · 나일론 기타")
    assert not bars(face, 20, 24) and bars(guitar, 20, 24) and median(n.pitch for n in guitar.notes) > max(n.pitch for n in chords.notes)  # 다른 악기로 바뀌는 것은 얼굴만
    assert all(bool(bars(chords, a, a + 4)) == (a not in (8, 28, 40, 44)) for a in range(0, 60, 4))  # 코드가 바뀌는 프리 · 브리지에서는 한 사람처럼 다 같이 쉰다
    assert bars(chords, 48, 56) == bars(chords, 12, 20) and len(bars(face, 48, 56)) > len(bars(face, 12, 20))  # 겹치는 것도 얼굴만


VOICE_PACK = [samples.SampleInfo(id=f"v{i}", name=n, kind="lead", root=60, length=s, brightness=.5, tone=t)  # 이름은 엉뚱해도 소리로 찾는다
              for i, (n, s, t) in enumerate((("s01", 1.0, sounds_like("voice")), ("s02", 3.0, sounds_like("voice", attack=1.4, decay=.2)),
                                             ("Vocal Reverse", 3.0, sounds_like("81"))))]


def inside(p):
    """밴드 안의 이름으로 (답하는 악기가 목소리가 아니면 트랙 이름은 Answer)"""
    return {**by(p), **{name: next(t for t in p.tracks if t.id == i) for name, i in p.band.tracks.items()}}


def test_answers_come_from_different_instruments(monkeypatch):
    """늘 보컬이라 "보컬찹은 다똑같은 악기만나와?" ([듣기113])"""
    monkeypatch.setattr(arrange, "ASIDE", 1)  # 평소에는 다섯 곡에 하나쯤 — 나올 때의 악기를 본다
    monkeypatch.setattr(arrange, "SYNTHS_AT_LEAST", 0)
    made = [run_tool(song().model_copy(update={"id": f"s{i}"}), "arrange", {"style": "kpop", "parts": ALL}).project for i in range(12)]
    heard = [inside(p)["Vox"] for p in made if "Vox" in p.band.tracks]
    assert len({t.program for t in heard}) >= 3 and all((t.name == "Vox") == (t.program == 85) for t in heard)


def test_color_sounds_answer_in_the_chorus_and_lead_into_it(monkeypatch):
    monkeypatch.setattr(form, "link", lambda seed, bar, kind, before=(): frozenset({"swell"} if kind == "chorus" else ()))
    with samples.library(VOICE_PACK):  # 대선율 · 보컬이 곡에 안 맞아 빠져도 후렴으로 들어가는 소리는 있다
        monkeypatch.setattr(arrange, "_fit_layers", lambda p, tracks, args: [t for t in tracks if t.name not in ("Counter", "Vox", "Answer")])
        assert "Swell" in by(whole(packed_loop()).project)
    monkeypatch.setattr(arrange, "_fit_layers", lambda p, tracks, args: tracks)  # 여기서는 둘 다 있는 곡을 본다
    with samples.library(VOICE_PACK):
        r = whole(packed_loop())
        sung = whole(song())
    t = inside(r.project)
    for name in ("Counter", "Vox"):
        assert not bars(t[name], 0, 12) and bars(t[name], 12, 20) and not bars(t[name], 40, 48), name  # 벌스 · 프리 · 브리지는 쉰다
        assert t[name].use == "chords"
    swell = t["Swell"]
    assert swell.sample.name == "s02" and [round(n.start + n.duration, 2) for n in swell.notes] == [48, 128, 192]  # 후렴 첫 박에 끝난다
    vox, tune = inside(sung.project)["Vox"], by(sung.project)["Track 1"]
    assert vox.notes and not [1 for v in vox.notes for n in tune.notes if min(v.start + v.duration, n.start + n.duration) - max(v.start, n.start) > .1]  # 노래가 쉴 때만
    plain = whole(song())
    have = {n: x.sample.id for n, x in inside(plain.project).items() if x.sample}
    assert have["808"] == "builtin:808" and (inside(plain.project)["Vox"].name == "Answer" or have["Vox"].startswith("builtin:vocal_")) and have["Swell"] == "builtin:vocal_reverse"  # 샘플팩에 없으면 앱 기본 소리로
    assert (t["Vox"].name == "Answer" or t["Vox"].sample.id == "v0") and t["808"].sample.id == "builtin:808"  # 샘플팩에 있는 소리는 샘플팩에서
    assert by(plain.project)["Track 1"].notes == tune.notes  # 색깔 소리가 멜로디를 바꾸지 않는다


def test_bells_ring_true_and_alone():
    """"k pop 벨소리가 전혀안맞아" ([듣기127]): 코드에 없는 음이 같이 울리는 벨이 메인 루프였고, 다른 벨이 같은 높이에서 다른 음을 쳤다"""
    bell = lambda name, noise: SampleInfo(id=name, name=name, kind="bell", root=72, length=3, brightness=.5, tone=sounds_like("11", noise=noise))  # noqa: E731
    line = Track(id="t1", name="Main Loop", program=11, notes=[Note(pitch=72, start=0, duration=1)])
    with samples.library([bell("clean", .05), bell("rough", .28), bell("other", .02)]):
        assert {s.id for s in samples.alike("11", line)} == {"clean", "other"}
        assert arrange._taken([line]) == set()
        assert arrange._taken([line.model_copy(update={"sample": SampleRef(id="clean", name="clean")})]) >= {"clean", "other"}


def test_the_main_loop_is_a_synth_not_an_imitation():
    """기타 · 벨을 닮은 샘플을 찾으니 밴조 · 현악 흉내가 뽑혔다: "케이팝빼고는 멜로디악기가 너무 촌스러운데" ([듣기129])"""
    from random import Random

    from app.generate.stack import TUNE_KINDS, TUNES
    from app.tools import arrange as A

    track = Track(id="x", name="Main Loop", program=11, notes=[Note(id="n", pitch=72, start=0, duration=1, velocity=90)])
    asked = []

    def pick(track, want, used, r: Random):
        asked.append(want)
        return next((s for s in [SampleInfo(id=f"{k}1", name=k, kind=k, root=60, length=1, brightness=.5) for k in TUNE_KINDS] if s.kind in want.kinds), None)

    patch = pytest.MonkeyPatch()
    try:
        patch.setattr(A, "_plenty", lambda: True)
        patch.setattr(A, "_synth", pick)
        made = [A._tune_sound(track, "trap", [], [], str(i)) for i in range(200)]
        assert {t.sample.name for t in made} == set(TUNE_KINDS)  # 앱이 찍은 피아노도 "너무 별로야" ([듣기130])
        assert all(w.synth and w.within == 1 for w in asked)
        asked.clear()
        assert [A._tune_sound(track, "rnb", ["어두움"], [], str(i)) for i in range(20)] and {w.hz for w in asked} == {round(TUNES["rnb"].hz * .8)}
        assert A._tune_sound(track, "drill", [], [], "0") is None  # 어두운 샘플을 따로 고른다
    finally:
        patch.undo()


def test_the_band_follows_a_chord_the_left_hand_passes_through():
    """왼손이 한 마디 안에서 A → G# → C#m로 지나가는데 마디를 A로 읽어 808이 반음 옆에 머물렀다 (2026-12-30)"""
    notes = []
    for b in range(0, 8, 2):
        for at, long, ps in ((0, 1.5, (45, 57, 61, 64, 68)), (1.5, 1.5, (44, 56, 60, 63, 68)), (3, 5, (37, 49, 56, 64, 68))):
            notes += [Note(pitch=p, start=b * 4 + at, duration=long, velocity=80) for p in ps]
    p = run_tool(up(notes), "arrange", {"style": "melodic", "parts": ALL, "given": [{"track_id": "t1", "use": "loop", "one_player": True}]}).project
    hand, low = p.tracks[0], by(p)["808"]
    rubs = [n for n in low.notes for m in hand.notes if (n.pitch - m.pitch) % 12 in (1, 11) and m.pitch < 52 and min(n.start + n.duration, m.start + m.duration) - max(n.start, m.start) > .3]
    assert not rubs and any(n.pitch % 12 == 8 and abs(n.start % 8 - 1.5) < .2 for n in low.notes)
    assert [round(a, 2) for a, _, _ in p.band.chords[:3]] == [0, 1.5, 3]


def test_the_uploaded_melody_is_sung_differently_when_it_comes_back():
    """"메인이 빠지거나 메인멜로디에 변주를주거나 그런부분이있어야할거같아" ([듣기147], 2026-12-30)"""
    laid = run_tool(riff(), "arrange", {"style": "trap", "parts": ALL}).project
    seen, rests = set(), set()
    for k in range(1, 5):
        a, b = (run_tool(laid, "add_sections", {"sections": WHOLE, "style": "trap", "version": k, "loop": {"swap": [], "gap": [], **more}}).project for more in ({}, {"melody": []}))
        t, u = by(a)["Track 1"], by(b)["Track 1"]
        assert bars(t, 0, 8) == bars(u, 0, 8) and bars(t, 12, 16) == bars(u, 12, 16)  # 1절과 후렴 앞 네 마디는 원래 멜로디
        new, old = set(bars(t, 16, 20)), set(bars(u, 16, 20))
        assert new != old and len(new & old) > len(old) / 2 and {x for x in new if x[1] < 60} == {x for x in old if x[1] < 60}  # 반 넘게 같고 왼손은 그대로
        seen |= {tuple(bars(t, 16, 20)), tuple(bars(t, 36, 40))}
        assert [x for x in range(0, 60, 4) if not bars(t, x, x + 4)] == [8, 28, 40, 44]  # 코드가 바뀌는 프리 · 브리지에서는 다른 악기가 받는다
        other = next(x for n, x in by(a).items() if n.startswith("Track 1 · "))
        quiet = tuple(x for x in (8, 28, 40, 44) if not bars(other, x, x + 4))
        assert quiet in ((), (28,)) and all(any(bars(by(a)[n], x, x + 4) for n in ("Pad", "Air Pad") if n in by(a)) for x in quiet)  # 곡에 따라 2절 프리만 밴드와 패드가
        rests.add(quiet)
    assert len(seen) >= 4 and len(rests) >= 2  # 후렴마다, 곡마다 다르게


def test_the_first_verse_changes_only_after_an_intro_played_it_straight():
    laid = run_tool(riff(), "arrange", {"style": "trap", "parts": ALL}).project
    p = run_tool(laid, "add_sections", {"sections": ["intro", *WHOLE], "style": "trap", "loop": {"swap": [], "gap": []}}).project
    t, lead = by(p)["Track 1"], p.song_form[0].end
    assert bars(t, 0, 4) == bars(t, lead, lead + 4) == bars(riff().tracks[0], 0, 4) and bars(t, lead + 4, lead + 8) != bars(t, 0, 4)


def test_a_varied_piano_does_not_smear():
    """길게 눌러 겹치는 피아노의 변주는 메인이 그 화음에서 치는 음만, 옆 음이 더 뭉치지 않게: "건반 변주가 좀 안맞는거같은데?" ([듣기148])"""
    four = [Note(pitch=p, start=b * 4 + at, duration=1.5, velocity=78) for b, chord in enumerate(((57, 61, 64), (49, 56, 64), (54, 57, 61), (57, 61, 64)))
            for at, p in [(0, chord[0] - 12), *((0, p) for p in chord), (1.5, chord[2] + 12), (2, chord[1] + 12), (2.5, chord[0] + 12), (3, chord[1])]]
    twice = four + [n.model_copy(update={"start": n.start + 16}) for n in four]
    ring = lambda ns: sum(min(x.start + x.duration, y.start + y.duration) - max(x.start, y.start) > .2 for i, x in enumerate(ns) for y in ns[i + 1:] if abs(x.pitch - y.pitch) == 1)  # noqa: E731
    made = set()
    for k in range(20):
        new = [n.model_copy(update={"start": n.start - 16}) for n in varied(twice, [], [], 0, 32, 4, Random(k), .3) if n.start > 15.9]
        for n in new:
            assert any(n.pitch % 12 == m.pitch % 12 and m.start < n.start + n.duration - .1 and m.start + m.duration > n.start + .1 for m in four)
        assert ring(new) <= ring(four)
        made.add(tuple((n.start, n.pitch) for n in new))
    assert len(made) > 5
