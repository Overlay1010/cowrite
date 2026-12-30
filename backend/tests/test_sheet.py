"""연주표 틀 (app/generate/sheet.py · sheets.py): "더많은 장르가있는데 이걸 다 할순없나???" (2026-12-23)."""

import re
from random import Random

import pytest

from app.arrange.review import review
from app.generate.jpop import sections
from app.generate.chords import place
from app.generate.guitar import OPEN, grip, play
from app.generate.sheet import LOUD, band
from app.generate.sheets import SHEETS
from app.harmony.harmonize import harmonize
from app.models.project import Note, Project, Track
from app.tools import run_tool, samples
from tests.conftest import sounds_like

LOW, HIGH = ((0, 60), (.75, 62), (1.5, 64), (2.5, 62)), ((0, 72), (.75, 74), (1.5, 76), (2.5, 74))
ROLES = ["drums", "bass", "keys", "arp", "pad"]


def song(tempo=124, bars=24):
    """낮은 여덟 마디 → 올라가는 네 마디 → 높은 후렴, 마지막 네 마디는 내려오며 끝난다"""
    notes = [Note(pitch=p + (b % 4 == 1) * 2 + (4 if 8 <= b < 12 else 0) - (7 if b > bars - 4 else 0), start=b * 4 + s, duration=.5, velocity=90)
             for b in range(bars) for s, p in (LOW if b < 12 else HIGH)]
    return Project(id="sheet", tempo=tempo, tracks=[Track(id="t1", name="Melody", program=81, notes=notes)])


def lay(style, project=None):
    p = project or song()
    ids = iter(range(100, 999))
    tracks = band(SHEETS[style], p, harmonize(p).chords, sections(p, p.bar_count), ROLES, lambda: f"t{next(ids)}")
    return p, {t.name: t for t in tracks}


def steps(track, bar):
    return {round((n.start - bar * 4) * 4) for n in track.notes if bar * 4 - .1 <= n.start < bar * 4 + 3.9}


@pytest.mark.parametrize("style", SHEETS)
def test_every_row_is_one_bar_of_known_marks(style):
    marks = {"drum": set(LOUD), "line": set("RO3579>rtfs"), "chord": set("xog"), "arp": set("123456"), "guitar": set("BDU#Tt123Ph")}
    for part in SHEETS[style].parts:
        for rows in part.rows.values():
            for row in rows:
                assert len(row) == 16 and set(row) <= marks[part.kind] | set(".-"), (part.name, row)
        assert part.rows["all"]
        re.compile(part.sample)


@pytest.mark.parametrize("style", SHEETS)
def test_every_part_plays_in_every_section_and_stays_in_the_song(style):
    p, t = lay(style)
    assert sections(p, 24)[::4] == ["verse", "verse", "pre", "chorus", "chorus", "chorus"]  # 내려오며 끝나도 후렴
    if style == "traprock":  # 기타 넷은 벌스와 후렴에서 번갈아 나온다 (2026-12-30): 어느 구간에나 한 대는 친다
        t["Guitars"] = Track(id="g", name="Guitars", notes=[n for name in ("Clean Guitar", "Strum Guitar", "Dist Guitar L", "Dist Guitar R") for n in t.pop(name).notes])
    for name, track in t.items():
        assert max(n.start + n.duration for n in track.notes) <= 96.01, name
        if name not in ("Drum FX", "Clean Guitar"):  # 크래시는 구간 첫 박, 기타는 멜로디가 쉴 때만
            assert all(any(b * 4 <= n.start + .1 < b * 4 + 16 for n in track.notes) for b in range(0, 24, 4)), name


def test_genres_have_their_own_groove():
    _, k = lay("kpop")
    assert steps(k["Kick"], 14) == {0, 4, 8, 12} and steps(k["Kick"], 0) == {0, 10}  # 후렴은 박마다, 벌스는 투스텝
    assert {n.pitch for n in k["Hats"].notes if round(n.start % 1, 1) == .5} == {46, 42}
    _, h = lay("trap", song(142))
    assert steps(h["Clap"], 13) == {8} and steps(h["Kick"], 12) <= steps(h["808"], 12)  # 3박 클랩, 808은 킥 자리
    assert min(b.start - a.start for a, b in zip(h["Hats"].notes, h["Hats"].notes[1:])) < .2  # 롤
    _, slow = lay("trap", song(71))
    assert steps(slow["Clap"], 12) == {4, 12}  # 71로 적힌 트랩은 142와 같은 비트


@pytest.mark.parametrize("style", SHEETS)
def test_voicings_do_not_rub(style):
    p, t = lay(style)
    full = p.model_copy(update={"tracks": [*p.tracks, *t.values()]})
    held = [n for x in t.values() if x.name in ("Electric Piano", "Pad", "House Piano", "Keys") for n in x.notes]
    assert not [1 for a in held for b in held if b.pitch - a.pitch == 1 and min(a.start + a.duration, b.start + b.duration) - max(a.start, b.start) > .3]
    assert review(full, {x.id for x in t.values()}, []).clash_beats < 12  # 도구는 여기서 멜로디와 부딪히는 음을 더 뺀다


def test_tool_lays_new_genres_with_pack_sounds():
    # "이름으로 찾으면 안되고 어울리는걸 찾아야지" (2026-12-28): 이름은 거짓말이고 소리가 맞다
    pack = [samples.SampleInfo(id=f"s{i}", name=n, kind=k, root=r, length=6, sustained=True, brightness=.3, drum=d, tone=t)
            for i, (n, k, r, d, t) in enumerate([("s01", "keys", 60, None, sounds_like("90")), ("PAD Liar", "pad", 60, None, sounds_like("4")), ("s03", "keys", 60, None, sounds_like("0")),
                                                 ("s04", "lead", 72, None, sounds_like("pluck")), ("s05", "keys", 60, None, sounds_like("89")), ("Kick A", "drum", None, "kick", None)])]
    parts = [{"role": r} for r in ROLES]
    with samples.library(pack):
        k = run_tool(song(), "arrange", {"style": "kpop", "parts": parts})
        r = run_tool(song(84), "arrange", {"style": "rnb", "parts": [{"role": "keys", "program": 0}, {"role": "pad"}]})
    t = {x.name: x for x in k.project.tracks}
    assert "K-POP 밴드" in k.summary and k.project.chord_plan.color.startswith("K-POP: ") and "sounds" not in k.data
    assert t["Pad"].sample.name in ("s01", "s05") and t["Bass"].sample is None and all(x.sample is None or x.sample.name != "PAD Liar" for x in t.values() if x.program not in (4, 5))  # 닮은 것이 없으면 기본 악기
    assert t["Kick"].drum_samples[36].name == "Kick A"
    t = {x.name: x for x in r.project.tracks}
    assert t["Electric Piano"].program == 0 and t["Electric Piano"].sample is None and t["Pad"].sample  # 말한 악기는 그대로
    assert run_tool(song(), "arrange", {"style": "rnb", "parts": parts}).project.tracks[-1].sample is None  # 팩이 없어도 깔린다
    waltz = song().model_copy(update={"time_signature": (3, 4)})
    assert run_tool(waltz, "arrange", {"style": "kpop", "parts": parts}).project  # 4/4가 아니면 가까운 장르로


def test_trap_rock_guitars_play_like_guitars():
    """기타소리가 "가짜같은데" (2026-12-30): 뜯은 줄은 이어 울리고, 같은 줄은 겹치지 않고, 스트럼은 줄을 차례로 훑는다"""
    p = song(150)
    p = run_tool(p, "arrange", {"style": "traprock", "parts": [{"role": r} for r in ("drums", "bass", "keys", "arp", "pad")]}).project
    t = {x.name: x for x in p.tracks}
    clean = sorted(t["Clean Guitar"].notes, key=lambda n: n.start)
    assert not [1 for i, a in enumerate(clean) for b in clean[i + 1:] if abs(a.pitch - b.pitch) <= 2 and b.start < a.start + a.duration - .01]
    strum = sorted(t["Strum Guitar"].notes, key=lambda n: n.start)
    assert len({n.start for n in strum}) == len(strum)  # 한꺼번에 누르지 않는다
    for left in ("Dist Guitar L", "Dist Guitar R"):
        roots = sorted(t[left].notes, key=lambda n: n.start)[:3]
        assert roots[2].pitch - roots[0].pitch == 12  # 근음 · 5음 · 옥타브


def test_guitar_grips_are_the_ones_people_play():
    """ "통기타연주법도따로있는데" (2026-12-30): 카포 없이 짚으면 기타 코드표 그대로"""
    book = {"G": "320003", "C": "x32010", "Am": "x02210", "Em": "022000", "D": "xx0232", "E": "022100", "A": "x02220", "Dm": "xx0231",
            "F": "133211", "Bm": "x24432", "Cmaj7": "x32000", "G7": "320001", "Am7": "x02010", "D7": "xx0212"}
    for name, frets in book.items():
        assert "".join("x" if p is None else str(p - o) for p, o in zip(grip(place([name], 0, 4, 4)[0], 0), OPEN)) == frets, name


def test_acoustic_guitar_picks_and_strums():
    chords = place(["C", "G"], 0, 8, 4)
    hit = lambda cells: play(cells, chords, 0, 80, 100, 8, {0, 2, 4, 5, 7, 9, 11}, Random(1))  # noqa: E731
    down, up = hit([(0, "D", 1)]), hit([(0, "U", 1)])
    assert [n.pitch for n in down[:5]] == sorted(n.pitch for n in down[:5]) and len({n.start for n in down[:5]}) == 5  # 굵은 줄부터 차례로
    assert [n.pitch for n in up[:3]] == sorted((n.pitch for n in up[:3]), reverse=True)  # 올려칠 때는 가는 줄부터
    held = [n for n in down if n.start < 1]
    assert all(n.start + n.duration <= 4 for n in held) and any(n.start == 4 or abs(n.start - 4) < .1 for n in down)  # 코드가 바뀌면 새로 짚는다
    muted = hit([(0, "D", 1), (1, "#", 1)])
    assert all(n.start + n.duration <= 1.01 for n in muted if n.start < .5) and all(n.velocity <= 24 for n in muted if 1 <= n.start < 1.5)
    before, after = hit([(0, "h", 1)])[:2]
    assert 1 <= after.pitch - before.pitch <= 2 and after.velocity < before.velocity and after.start - before.start < .25

