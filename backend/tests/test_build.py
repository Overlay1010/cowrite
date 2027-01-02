"""구간마다 연주가 자라게 (app/arrange/build.py): 말이 없으면 편곡이 스스로, 말했으면 그 말대로."""

import pytest

from app.arrange.build import develop, levels, spans
from app.arrange.sections import bar_energy
from app.models.project import Note, Project, Track
from app.tools.arrange import ArrangeArgs, arrange

ALL = [{"role": "drums"}, {"role": "bass"}, {"role": "pad"}, {"role": "keys"}]


def song(bars: int = 16) -> Project:
    """마디마다 네 음씩 치는 멜로디 하나뿐인 곡"""
    scale = [72, 74, 76, 79]
    notes = [Note(pitch=scale[(b + i) % 4], start=b * 4 + i, duration=0.9) for b in range(bars) for i in range(4)]
    return Project(id="s", tempo=100, tracks=[Track(id="t1", name="Melody", program=80, program_set=True, notes=notes)])


def made(project: Project, name: str) -> Track:
    return next(t for t in project.tracks if t.name.startswith(name))


def bars_of(track: Track, pitches=None) -> set[int]:
    return {int(n.start // 4) + 1 for n in track.notes if pitches is None or n.pitch in pitches}


def heard_in(track: Track) -> set[int]:
    """소리가 나는 마디 (두 마디를 한 번에 누르는 화음도)"""
    return {b + 1 for n in track.notes for b in range(int(n.start // 4), int((n.start + n.duration - .01) // 4) + 1)}


def test_levels_grow_and_the_end_is_full():
    assert levels(song(12), 12) == []
    assert levels(song(16), 16) == [1] * 8 + [2] * 4 + [3] * 4
    assert levels(song(24), 24) == [1] * 8 + [2] * 4 + [3] * 12
    assert levels(song(32), 32) == [0] * 4 + [1] * 4 + [2] * 4 + [3] * 4 + [1] * 8 + [3] * 8  # 다시 단순해져도 패드는 안 빠진다


def test_levels_follow_the_chorus_the_song_already_has():
    p = song(24)
    chorus = [Note(pitch=48, start=b * 4 + i / 2, duration=0.4) for b in range(8, 16) for i in range(8)]
    p.tracks.append(Track(id="t2", name="Guitar", program=27, program_set=True, notes=chorus))
    assert levels(p, 24) == [1] * 8 + [2] * 4 + [3] * 4 + [1] * 8


@pytest.mark.parametrize("style", [None, "lofi", "soul"])
def test_long_songs_build_up_by_themselves(style):
    res = arrange(song(32), ArrangeArgs(parts=ALL, style=style, picked=style is None))
    energy = bar_energy(res.project, 32)
    assert sum(energy[8:16]) / 8 - sum(energy[:8]) / 8 >= 0.07
    assert "1~8 · 17~24마디는 단순하게" in res.summary
    # "그냥 패드 넣고 빼고 같은데" (2026-12-20) — 패드는 5마디에 여리게 들어와 빠지지 않고, 세기 · 음 수가 는다
    pad = made(res.project, "Pad").notes
    assert bars_of(made(res.project, "Pad")) >= {5, 9, 13} and min(n.start for n in pad) >= 15.5
    part = lambda a, b: [n for n in pad if a <= n.start < b]
    loud = [sum(n.velocity for n in x) / len(x) for x in (part(15.5, 31.5), part(31.5, 47.5), part(47.5, 63.5))]
    assert loud[0] < loud[1] < loud[2]


@pytest.mark.parametrize("style", [None, "latin", "lofi", "soul"])
@pytest.mark.parametrize("bars", [16, 24])
def test_short_songs_keep_every_part_in(style, bars, monkeypatch):
    """"너무 짧은곡에서 빼고 넣고가있으면 안돼" (2026-12-21)"""
    args = ArrangeArgs(parts=ALL, style=style, picked=style is None)
    res = arrange(song(bars), args).project
    monkeypatch.setattr("app.tools.arrange.levels", lambda *a: [])
    plain = arrange(song(bars), args).project
    for t in plain.tracks:
        now = next(x for x in res.tracks if x.name == t.name)
        if t.name == "Pad":  # 치는 자리는 그대로, 앞이 여리고 얇다
            assert {n.start for n in now.notes} == {n.start for n in t.notes}
            front, back = ([n for n in now.notes if f(n.start)] for f in (lambda s: s < 31.5, lambda s: s >= bars * 4 - 16.5))
            assert max(n.velocity for n in front) < min(n.velocity for n in back)
        else:
            assert now.notes == t.notes


def test_what_the_user_said_wins():
    whole = {1, 8, 9, 16}
    said = ArrangeArgs(parts=ALL, style="latin", lift=[{"bars": [1, 16], "energy": "higher"}])
    assert whole <= heard_in(made(arrange(song(), said).project, "Pad"))
    ranged = ArrangeArgs(parts=[{"role": "pad", "bars": [1, 16]}, {"role": "keys"}], style="latin")
    assert whole <= heard_in(made(arrange(song(), ranged).project, "Pad"))
    only = ArrangeArgs(parts=[{"role": "bass"}, {"role": "pad"}], style="latin")  # 화음이 패드뿐이면 앞에서도 친다
    assert whole <= heard_in(made(arrange(song(), only).project, "Pad"))


def test_develop_drums_and_bass():
    kit = Track(id="d", name="Kit", is_drum=True, notes=[Note(pitch=42, start=i / 4, duration=0.2) for i in range(256)]
                + [Note(pitch=36, start=b * 4 + s, duration=0.2) for b in range(16) for s in (0, 3)]
                + [Note(pitch=38, start=b * 4 + s, duration=0.2) for b in range(16) for s in (1, 3)])
    low = Track(id="b", name="Bass", notes=[Note(pitch=40, start=i / 2, duration=0.4) for i in range(128)])
    level = [0] * 4 + [1] * 4 + [2] * 4 + [3] * 4
    out = develop(Project(id="x", tracks=[kit, low]), level, set(), {"d"}, {"b"})
    at = lambda i, pitch, bar: [round(n.start - bar * 4, 2) for n in out.tracks[i].notes if n.pitch == pitch and n.start // 4 == bar]
    assert [len(at(0, 42, b)) for b in (0, 7, 8, 15)] == [8, 8, 16, 16]
    assert at(0, 36, 7) == [0] and at(0, 38, 7) == [1, 3, 3.5, 3.75]  # 꽉 차기 바로 앞: 킥은 숨, 스네어 필인 한 번
    assert at(0, 38, 3) == at(0, 38, 11) == at(0, 38, 15) == [1, 3]  # 4마디마다 넣지 않는다
    assert at(0, 36, 12) == [0, 3] and at(0, 36, 13) == [0, 2.5, 3]
    assert at(1, 40, 0) == [0, 2] and len(at(1, 40, 4)) == 8


def test_a_chord_held_into_the_entry_is_struck_there():
    pad = Track(id="p", name="Pad", notes=[Note(pitch=60, start=0, duration=4), Note(pitch=64, start=8, duration=16), Note(pitch=67, start=15.5, duration=4)])
    out = develop(Project(id="x", tracks=[pad]), [0] * 4 + [1] * 4 + [2] * 4 + [3] * 4, {"p"}, set(), set()).tracks[0].notes
    assert [(n.pitch, n.start, n.duration) for n in out] == [(67, 15.5, 4), (64, 16, 8)]


def test_spans():
    assert spans({1, 2, 3, 5, 9, 10}) == "1~3 · 5 · 9~10마디"
