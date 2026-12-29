"""인트로 (add_sections intro)와 트랩 록의 기타: "악기를 봐야해 어떻게 연주하고 어떤형식인지" (2026-12-30)"""

import pytest

from app.tools import ToolError, run_tool
from tests.test_vary import BAND, by, song


def _rock(k=0):
    return run_tool(song(150).model_copy(update={"id": f"i{k}"}), "arrange", {"style": "traprock", "parts": BAND}).project


def _starts(track, a, z):
    return {round(n.start - a, 3) for n in track.notes if a - .05 <= n.start < z - .05}


def test_intro_is_the_loop_and_guitar_alone_then_the_same_song():
    plain = run_tool(_rock(), "add_sections", {"sections": ["pre", "chorus"], "style": "traprock"}).project
    r = run_tool(_rock(), "add_sections", {"sections": ["intro", "pre", "chorus"], "style": "traprock"})
    led = r.project
    assert [p.kind for p in led.song_form] == ["intro", "verse", "pre", "chorus"] and led.bar_count == plain.bar_count + 4
    early = {t.name for t in led.tracks if any(n.start < 15.9 for n in t.notes)}
    assert "Main Loop" in early <= {"Main Loop", "Clean Guitar", "Strum Guitar"}
    for t in plain.tracks:  # 뒤는 네 마디 밀렸을 뿐 그대로
        late = [n for n in next(x for x in led.tracks if x.id == t.id).notes if n.start >= 15.9]
        assert [n.pitch for n in late] == [n.pitch for n in t.notes] and all(abs(n.start - 16 - m.start) < .01 for n, m in zip(late, t.notes))
    assert "29~32마디 프리코러스" in r.summary and r.data["after_bar"] == 28


def test_a_song_with_an_intro_goes_on():
    once = run_tool(_rock(), "add_sections", {"sections": ["pre", "chorus"], "style": "traprock"}).project
    once = run_tool(once, "add_sections", {"sections": ["second"], "style": "traprock"}).project
    led = run_tool(_rock(), "add_sections", {"sections": ["intro", "pre", "chorus"], "style": "traprock"}).project
    both = run_tool(led, "add_sections", {"sections": ["second"], "style": "traprock"}).project
    assert [p.kind for p in both.song_form] == ["intro", "verse", "pre", "chorus", "verse", "pre", "chorus"] and both.bar_count == once.bar_count + 4
    kick, late = by(once)["Kick"], by(both)["Kick"]
    assert len(kick.notes) == len(late.notes)
    for bad in ({"sections": ["intro"]}, {"sections": ["second"], "after_bar": 3}):
        with pytest.raises(ToolError):
            run_tool(led, "add_sections", bad)


def test_intro_needs_something_to_play_and_works_without_a_band():
    alone = run_tool(song(), "arrange", {"parts": [{"role": "pad"}]}).project
    out = run_tool(alone, "add_sections", {"sections": ["intro"]}).project
    assert [p.kind for p in out.song_form] == ["intro", "verse"] and out.bar_count == alone.bar_count + 4
    with pytest.raises(ToolError):
        run_tool(song(), "add_sections", {"sections": ["intro"]})


def test_trap_rock_picks_in_the_verse_and_rings_in_the_hook():
    ways = set()
    for k in range(8):
        p = run_tool(_rock(k), "add_sections", {"sections": ["pre", "chorus"], "style": "traprock"}).project
        t, (a, z) = by(p), next(((x.start - 1) * 4, x.end * 4) for x in p.song_form if x.kind == "chorus")
        wall = [n for n in t["Dist Guitar L"].notes if a <= n.start < z]
        assert len({n.start for n in wall}) >= 8 and by(p)["Dist Guitar L"].program == 30
        verse = tuple(tuple(sorted(_starts(t[n], 0, 16))) if n in t else () for n in ("Clean Guitar", "Strum Guitar", "Dist Guitar L"))
        assert any(verse) and {"Clean Guitar", "Strum Guitar"} <= t.keys()  # 벌스에도 기타가 있다
        ways.add(verse)
    assert len(ways) >= 4  # 치는 방법이 곡마다 다르다
