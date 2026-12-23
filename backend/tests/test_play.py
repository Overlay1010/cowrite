"""구간마다 연주 짜기 (app/tools/play.py): 리듬은 부른 쪽이 적고, 음 높이 · 세기는 코드가 맡는다."""

from statistics import mean, median

import pytest

from app.models.project import Note, Project, Track
from app.tools import ToolError, run_tool
from tests.test_form import between, verse

KICK, BASS = "x.....x.x...o...", "x-----5---x---> "[:15] + "."


@pytest.fixture(scope="module")
def song() -> Project:
    return run_tool(verse(), "add_sections", {"sections": ["pre", "chorus", "second", "bridge", "outro"], "style": "house"}).project


def play(p: Project, *plays: dict):
    return run_tool(p, "play_sections", {"plays": list(plays)})


def grid(p: Project, name: str, bar: int, pitches=None) -> str:
    on = {round((n.start - (bar - 1) * 4) * 4) for n in between(p, name, bar - 1, bar) if pitches is None or n.pitch in pitches}
    return "".join("x" if i in on else "." for i in range(16))


def test_read_shows_where_everything_hits(song):
    d = run_tool(song, "read_rhythm", {}).data
    assert d["steps_per_bar"] == 16 and [(s["section"], s["nth"]) for s in d["sections"][:4]] == [("verse", 1), ("pre", 1), ("chorus", 1), ("verse", 2)]
    first = d["sections"][0]
    assert first["chord_names"][:4] == ["C", "G", "Am", "F"] and first["melody"][0] == "x...x...x...x..."
    assert first["kick"][1] == grid(song, "Kick", 2) and len(first["bass"]) == 8
    assert any("same_as" in s for s in d["sections"])  # 되풀이되는 구간은 한 번만 적는다


def test_rhythm_is_played_as_written_and_nothing_else_moves(song):
    r = play(song, {"section": "chorus", "kick": [KICK, "x...x...x...x.x."], "bass": [BASS]})
    q = r.project
    for bar in (13, 15, 33, 49):  # 후렴 셋 모두
        assert grid(q, "Kick", bar) == KICK.replace("o", "x") and grid(q, "Kick", bar + 1) == "x...x...x...x.x."
        assert grid(q, "Bass", bar) == "x.....x...x...x."
    kick = between(q, "Kick", 12, 13)
    assert kick[-1].velocity < kick[0].velocity  # o는 여리게
    assert between(q, "Bass", 12, 13)[0].duration == 1.5  # -는 계속 누름
    for t in song.tracks:
        now = next(x for x in q.tracks if x.id == t.id)
        if t.name not in ("Kick", "Bass"):
            assert now.notes == t.notes, t.name
        else:
            assert between(q, t.name, 0, 12) == between(song, t.name, 0, 12)
    assert play(q, {"section": "chorus", "kick": [KICK, "x...x...x...x.x."], "bass": [BASS]}).project.tracks == q.tracks  # 다시 불러도 쌓이지 않는다


def test_bass_pitches_follow_the_chords(song):
    q = play(song, {"section": "verse", "bass": ["x...5...x...x.>."]}).project
    names = run_tool(q, "read_rhythm", {}).data["sections"][0]["chord_names"]
    assert names[:4] == ["C", "G", "Am", "F"]
    bass = between(q, "Bass", 0, 8)
    assert [n.pitch % 12 for n in bass if n.start % 4 == 0] == [0, 7, 9, 5] * 2
    assert not {n.pitch % 12 for n in bass} - {0, 2, 4, 5, 7, 9, 11}
    assert max(abs(a.pitch - b.pitch) for a, b in zip(bass, bass[1:])) < 12


def test_pad_rests_and_comes_back(song):
    q = play(song, {"section": "verse", "nth": 1, "pad": [0]}, {"section": "pre", "pad": [1, 1, 2, 3]}, {"section": "chorus", "pad": [3]}).project
    assert not between(q, "Pad", 0, 8) and between(q, "Pad", 20, 28)  # 2절 벌스는 그대로
    pre = [between(q, "Pad", b, b + 1) for b in range(8, 12)]
    assert len(pre[0]) == 2 < len(pre[3])
    loud = [mean(n.velocity for n in ns) for ns in pre]
    assert loud == sorted(loud) and loud[0] < loud[-1]
    back = play(q, {"section": "verse", "nth": 1, "pad": [2]}).project  # 지운 뒤에도 곡의 코드로 되살아난다
    assert {n.pitch % 12 for n in between(back, "Pad", 0, 1)} <= {0, 4, 7} and between(back, "Pad", 7, 8)


def test_keys_change_shape_not_chords(song):
    q = play(song, {"section": "verse", "keys": "mid"}).project
    old, new = between(song, "Chords", 0, 8), between(q, "Chords", 0, 8)
    assert [(n.start, n.velocity) for n in old] == [(n.start, n.velocity) for n in new] or len(new) <= len(old)
    for b in range(8):
        assert {n.pitch % 12 for n in between(q, "Chords", b, b + 1)} == {n.pitch % 12 for n in between(song, "Chords", b, b + 1)}
    assert abs(median(n.pitch for n in new) - 62) <= 4


def test_the_last_chord_stays_and_same_rhythm_is_told(song):
    q = play(song, {"section": "outro", "kick": ["x..............."], "bass": ["x---------------"]}).project
    assert between(q, "Bass", 59, 60) == between(song, "Bass", 59, 60)
    r = play(song, {"section": "verse", "kick": [KICK]}, {"section": "chorus", "kick": [KICK]})
    assert "킥" in r.data["verse_and_chorus_still_same"]
    assert play(song, {"section": "verse", "kick": [KICK], "bass": ["x-------x-------"]}).data is None


def test_three_four_and_plain_loops_use_bars():
    waltz = Project(id="w", tempo=90, time_signature=(3, 4), tracks=[
        Track(id="k", name="Kick", is_drum=True, notes=[Note(pitch=36, start=b * 3, duration=0.25, velocity=100) for b in range(8)]),
        Track(id="c", name="Piano", program_set=True, notes=[Note(pitch=p, start=b * 3, duration=3, velocity=80) for b in range(8) for p in (60, 64, 67)])])
    assert run_tool(waltz, "read_rhythm", {}).data["steps_per_bar"] == 12
    q = play(waltz, {"bars": [5, 8], "kick": ["x.....o..o.."]}).project
    assert len(between(q, "Kick", 0, 3)) == 4 and len([n for n in q.tracks[0].notes if n.start >= 12]) == 12


@pytest.mark.parametrize("plays, code", [
    ([{"section": "chorus", "kick": ["x..."]}], "bad_rhythm"),
    ([{"bars": [99, 100], "kick": [KICK]}], "out_of_range"),
    ([{"section": "chorus", "nth": 9, "kick": [KICK]}], "no_section"),
    ([{"section": "chorus", "kick": ["hello"]}], None),
    ([{"section": "chorus"}], None),
])
def test_bad_calls_say_why(song, plays, code):
    with pytest.raises(ToolError) as e:
        run_tool(song, "play_sections", {"plays": plays})
    assert code is None or e.value.code == code
    with pytest.raises(ToolError) as e:
        run_tool(verse(), "play_sections", {"plays": [{"section": "chorus", "kick": [KICK]}]})
    assert e.value.code == "no_form"


def test_pad_only_songs_keep_their_chords():
    p = verse()
    only = p.model_copy(update={"tracks": [t for t in p.tracks if t.name != "Chords"]})
    with pytest.raises(ToolError) as e:
        play(only, {"bars": [1, 8], "pad": [0]})
    assert e.value.code == "only_pad"


def test_drums_keep_the_players_touch(song):
    kit = next(t for t in song.tracks if t.name == "Snare")
    human = [Note(pitch=39, start=b * 4 + s, duration=0.2, velocity=v) for b in range(60) for s, v in ((1.03, 100 + b % 3), (2.29, 25), (3.02, 96))]
    p = song.model_copy(update={"tracks": [t.model_copy(update={"notes": human}) if t.id == kit.id else t for t in song.tracks]})
    assert run_tool(p, "read_rhythm", {}).data["sections"][0]["snare"][0] == "....x....o..x..."
    rows = ["....x.......x.x.", "................"]
    q = play(p, {"section": "chorus", "snare": rows}).project
    bar = between(q, "Snare", 12, 13)
    assert [(round(n.start % 4, 3), n.velocity) for n in sorted(bar, key=lambda n: n.start)][:3] == [(1.03, 100), (2.29, 25), (3.02, 96)]  # 자리 · 세기 · 장식음 그대로
    assert not between(q, "Snare", 13, 14)  # 통째로 쉬라면 장식음도 쉰다
    assert play(q, {"section": "chorus", "snare": rows}).project.tracks == q.tracks
