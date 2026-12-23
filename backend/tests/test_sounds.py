"""악기 고르기 (app/tools/sounds.py): 후보는 코드가 거르고, 고르는 것은 부른 쪽."""

import pytest

from app.tools import ToolError, run_tool
from app.tools.samples import SampleInfo, library
from tests.test_form import verse


def info(name, kind="drum", drum=None, root=None, length=1.0, bright=0.5):
    return SampleInfo(id=name, name=name, kind=kind, root=root, length=length, brightness=bright, drum=drum)


PACK = [*(info(f"808 {i}", "bass", root=36, length=5) for i in range(30)), *(info(f"BASS {i}", "bass", root=36, length=5) for i in range(30)),
        info("BASS Tiny", "bass", root=36, length=0.05), info("KEYS Mythic", "keys", root=60, length=3), info("FX Impact", "keys", root=60, length=3),
        info("Kick One", drum="kick"), info("Clap One", drum="clap"), info("Snare One", drum="snare")]


@pytest.fixture(scope="module")
def song():
    return verse()


def rows(p):
    with library(PACK):
        return {r["name"]: r for r in run_tool(p, "list_sounds", {}).data["tracks"]}


def tid(p, name):
    return next(t.id for t in p.tracks if t.name == name)


def test_candidates_are_playable_and_named(song):
    r = rows(song)
    assert "Melody" not in r  # 멜로디는 사용자 것
    bass = [s.split(" | ")[0] for s in r["Bass"]["samples"]]
    assert len(bass) == 24 and sum("808" in s for s in bass) == 12 and "BASS Tiny" not in bass  # 도중에 끊기는 소리는 안 보인다
    assert any("실제 녹음" in s for s in r["Bass"]["built_in"]) and [s.split(" | ")[0] for s in r["Chords"]["samples"]] == ["KEYS Mythic"]
    assert r["Kick"]["lanes"][0]["samples"] == ["Kick One"]


def test_picks_are_applied_together_and_notes_stay(song):
    r = rows(song)
    lane = r["Snare"]["lanes"][0]["lane"]
    with library(PACK):
        q = run_tool(song, "set_sounds", {"picks": [
            {"track_id": tid(song, "Bass"), "sound": r["Bass"]["samples"][0]}, {"track_id": tid(song, "Chords"), "sound": "gm:0"},
            {"track_id": tid(song, "Kick"), "lane": "kick", "sound": "Kick One"},
            {"track_id": tid(song, "Snare"), "lane": lane, "sound": r["Snare"]["lanes"][0]["built_in"][0]},
            {"track_id": tid(song, "Hats"), "sound": "kit:32"}]}).project
    t = {x.name: x for x in q.tracks}
    assert t["Bass"].sample.name in {s.name for s in PACK} and t["Chords"].program == 0 and t["Chords"].sample is None
    assert t["Kick"].drum_samples[36].name == "Kick One" and t["Snare"].drum_sounds and t["Hats"].program == 32
    assert [x.notes for x in q.tracks] == [x.notes for x in song.tracks]


@pytest.mark.parametrize("pick, code", [
    ({"track_id": "x", "sound": "gm:0"}, "unknown_track"), ({"sound": "없는 소리"}, "unknown_sound"), ({"sound": "Kick One"}, "unknown_sound"),
    ({"name": "Kick", "sound": "Kick One"}, "no_lane"), ({"name": "Kick", "lane": "clap", "sound": "Clap One"}, "unknown_lane"),
    ({"name": "Kick", "lane": "kick", "sound": "snare_808"}, "unknown_sound"),
])
def test_bad_picks_say_why(song, pick, code):
    pick = {"track_id": tid(song, pick.pop("name", "Bass")), **pick}
    with library(PACK), pytest.raises(ToolError) as e:
        run_tool(song, "set_sounds", {"picks": [pick]})
    assert e.value.code == code


def test_distorted_guitar_plays_power_chords(song):
    """찌그러뜨린 기타는 근음 · 5음 · 옥타브만, 치는 자리는 그대로. 3음이 끼면 뭉개진다 ([듣기79] 록에 기타가 없었다)."""
    assert any(s.startswith("gm:30") for s in rows(song)["Chords"]["built_in"])
    r = run_tool(song, "set_sounds", {"picks": [{"track_id": tid(song, "Chords"), "sound": "gm:30"}]})
    was, now = (next(t for t in p.tracks if t.name == "Chords") for p in (song, r.project))
    assert now.program == 30 and {n.start for n in now.notes} == {n.start for n in was.notes} and r.changed_notes == len(now.notes)
    for s in {n.start for n in now.notes}:
        root, fifth, top = sorted(n.pitch for n in now.notes if n.start == s)
        assert 40 <= root < 52 and fifth - root in (6, 7, 8) and top - root == 12
    p = run_tool(song, "generate_chords", {"program": 30, "pattern": "stab", "style": "rock"}).project.tracks[-1]
    assert min(n.pitch for n in p.notes) >= 40 and len({n.pitch - min(m.pitch for m in p.notes if m.start == n.start) for n in p.notes} - {0, 6, 7, 8, 12}) == 0
