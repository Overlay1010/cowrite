"""송폼 (app/tools/form.py): 벌스 뒤에 코드 진행 · 멜로디가 다른 프리코러스 · 후렴을 잇는다."""

from statistics import median

import pytest

from app.generate.chords import parse_chord
from app.harmony import analyze
from app.models.project import AudioClip, Note, Project, SampleRef, Track
from app.tools import ToolError, run_tool

PARTS = [{"role": r} for r in ("drums", "bass", "pad", "keys")]


def verse(style: str | None = "rock", bars: int = 8, tempo: float = 100) -> Project:
    """C – G – Am – F 루프에 멜로디 · 드럼 · 베이스 · 패드 · 건반"""
    line = [(67, 64, 67, 72), (67, 71, 67, 62), (69, 72, 69, 64), (69, 65, 69, 67)]
    notes = [Note(pitch=line[b % 4][i], start=b * 4 + i, duration=0.9, velocity=90) for b in range(bars) for i in range(4)]
    p = Project(id="v", tempo=tempo, tracks=[Track(id="t1", name="Melody", program=80, program_set=True, notes=notes)])
    return run_tool(p, "arrange", {"parts": PARTS, "picked": style not in ("trap", "pop", "kpop", "rnb"), "progression": ["C", "G", "Am", "F"], **({"style": style} if style else {})}).project


def between(project: Project, name: str, a: int, b: int) -> list[Note]:
    track = next(t for t in project.tracks if t.name == name)
    return [n for n in track.notes if a * 4 - 0.05 <= n.start < b * 4 - 0.05]


def roots(project: Project, bars: range) -> list[int]:
    chords = analyze(project).chords
    return [next(c.root for c in chords if c.start <= b * 4 + 0.6 < c.end) for b in bars]


@pytest.mark.parametrize("style", [None, "rock", "lofi", "pop", "trap", "jpop", "funk", "kpop", "rnb"])
def test_chords_change_and_the_melody_climbs(style):
    """ "송폼은 코드진행이 바뀌거나 분위기가 고조되거나 이런게 있는건데" (2026-12-21)"""
    p = verse(style)
    r = run_tool(p, "add_sections", {"style": style} if style else {})
    q = r.project
    pre, chorus = r.data["sections"]
    assert (pre["bars"], chorus["bars"]) == ([9, 12], [13, 20])
    said = [parse_chord(c) for c in pre["chords"] + chorus["chords"]]  # 들리는 코드가 말한 코드 (G7sus4와 Dm7/G는 같은 음)
    assert [r for r, (_, quality, _) in zip(roots(q, range(8, 20)), said) if quality != "7sus4"] == [r for r, quality, _ in said if quality != "7sus4"]
    same = sum(a == b for a, b in zip(roots(q, range(8)), roots(q, range(12, 20))))
    assert same <= 4 and parse_chord(chorus["chords"][-1])[0] == 0
    heights = [median(n.pitch for n in between(q, "Melody", a, b)) for a, b in ((0, 8), (8, 12), (12, 20))]
    assert heights[0] < heights[1] <= heights[2]
    assert not {n.pitch % 12 for n in between(q, "Melody", 8, 20)} - {0, 2, 4, 5, 7, 9, 11}  # 네 마디만 보고 F장조로 읽어 Bb이 나왔다


def test_every_part_keeps_playing_and_the_verse_is_untouched():
    p = verse()
    q = run_tool(p, "add_sections", {"style": "rock"}).project
    assert [(t.id, t.name, t.program, t.sample) for t in q.tracks] == [(t.id, t.name, t.program, t.sample) for t in p.tracks]
    for t in p.tracks:
        assert [(n.pitch, n.start, n.velocity) for n in between(q, t.name, 0, 8)] == \
            [(n.pitch, n.start, n.velocity) for n in sorted(t.notes, key=lambda n: (n.start, n.pitch)) if n.start < 31.95]
        if t.name != "Drum FX":  # "너무 짧은곡에서 빼고 넣고가있으면 안돼"
            assert between(q, t.name, 8, 12) and between(q, t.name, 12, 20), t.name
    assert len(between(q, "Kick", 12, 20)) == len(between(q, "Kick", 0, 8))
    last = [n for n in between(q, "Snare", 11, 12)]
    assert len(last) == 9 and last[0].velocity < last[-1].velocity  # 프리 끝에서 굴려 넘긴다


def test_minor_song_lands_on_its_own_tonic():
    p = verse()
    am = p.model_copy(update={"tracks": [t.model_copy(update={"notes": []}) for t in p.tracks if t.name == "Melody"]})
    notes = [Note(pitch=x, start=b * 4 + i, duration=0.9) for b in range(8) for i, x in enumerate([(69, 72, 76, 69), (65, 69, 72, 69), (74, 69, 65, 69), (71, 68, 64, 68)][b % 4])]
    am.tracks[0] = am.tracks[0].model_copy(update={"notes": notes})
    q = run_tool(am, "arrange", {"parts": PARTS, "picked": True, "progression": ["Am", "F", "Dm", "E"]}).project
    r = run_tool(q, "add_sections", {})
    assert r.data["key"] == "A minor" and r.data["sections"][1]["chords"][-1] == "Am"


def test_another_version_replaces_what_was_added():
    first = run_tool(verse(), "add_sections", {"style": "rock"})
    again = run_tool(first.project, "add_sections", {"style": "rock", "after_bar": first.data["after_bar"], "version": 2})
    assert again.project.bar_count == first.project.bar_count == 20
    assert again.data["sections"][1]["chords"] != first.data["sections"][1]["chords"]
    assert between(again.project, "Melody", 0, 8) == between(first.project, "Melody", 0, 8)


def test_said_progression_and_only_the_chorus():
    r = run_tool(verse(), "add_sections", {"sections": ["chorus"], "chorus_progression": ["Am", "F", "C", "G"]})
    assert r.project.bar_count == 16 and r.data["sections"][0]["chords"] == ["Am", "F", "C", "G"]
    assert roots(r.project, range(8, 16)) == [9, 5, 0, 7] * 2


def test_refuses_what_it_cannot_do():
    p = verse()
    alone = p.model_copy(update={"tracks": [t for t in p.tracks if t.name in ("Melody", "Bass")]})
    for song, args, code in ((alone, {}, "no_harmony"), (p, {"after_bar": 2}, "too_short"), (p, {"sections": ["pre", "pre"]}, "invalid_args"),
                             (p, {"chorus_progression": ["H9"]}, "unknown_chord")):
        with pytest.raises(ToolError) as e:
            run_tool(song, "add_sections", args)
        assert e.value.code == code


def test_tuned_loops_stop_at_the_verse():
    p = verse()
    clip = AudioClip(sample=SampleRef(id="x", name="Guitar Loop"), bpm=100, beats=16, start=0, end=32)
    r = run_tool(p.model_copy(update={"tracks": [*p.tracks, Track(id="t9", name="Guitar Loop", audio=clip)]}), "add_sections", {})
    assert next(t for t in r.project.tracks if t.id == "t9").audio.end == 32 and "안 나오는 트랙: Guitar Loop" in r.summary


def shape(project: Project, name: str, a: int, b: int) -> list[tuple]:
    return [(n.pitch, round(n.start - a * 4, 3), round(n.duration, 3), n.velocity) for n in between(project, name, a, b)]


def test_second_verse_goes_round_again_with_a_slightly_new_tune():
    """사람 곡의 2절: 코드 · 연주 · 둘째 후렴은 1절 그대로, 벌스 멜로디는 일부 마디만 다르다 (Lakh 343곡)"""
    first = run_tool(verse(), "add_sections", {"style": "rock"}).project
    r = run_tool(first, "add_sections", {"sections": ["second"], "style": "rock"})
    q = r.project
    assert [(p.kind, p.start, p.end) for p in q.song_form] == [
        ("verse", 1, 8), ("pre", 9, 12), ("chorus", 13, 20), ("verse", 21, 28), ("pre", 29, 32), ("chorus", 33, 40)]
    for t in first.tracks:
        assert shape(q, t.name, 0, 20) == shape(first, t.name, 0, 20)
        if t.name != "Melody":
            for x, y in zip(shape(q, t.name, 20, 40), shape(q, t.name, 0, 20), strict=True):
                assert x == pytest.approx(y, abs=0.002), t.name
    assert shape(q, "Melody", 28, 40) == shape(q, "Melody", 8, 20)
    changed = [b + 1 for b in range(8) if shape(q, "Melody", b, b + 1) != shape(q, "Melody", 20 + b, 21 + b)]
    assert changed == [4, 6, 8] == r.data["sections"][0]["changed"]
    assert "4 · 6 · 8째 마디만" in r.summary and "after_bar 20" in r.summary
    assert [x[1:] for x in shape(q, "Melody", 20, 28)] == [x[1:] for x in shape(q, "Melody", 0, 8)]  # 치는 자리 · 세기는 그대로
    assert not {n.pitch % 12 for n in between(q, "Melody", 20, 28)} - {0, 2, 4, 5, 7, 9, 11}
    at_once = run_tool(verse(), "add_sections", {"sections": ["pre", "chorus", "second"], "style": "rock"})
    assert at_once.project.tracks == q.tracks  # 한 번에 불러도 같다
    other = run_tool(q, "add_sections", {"sections": ["second"], "style": "rock", "after_bar": r.data["sections"][0]["after_bar"], "version": 2}).project
    assert other.bar_count == 40 and shape(other, "Melody", 20, 28) != shape(q, "Melody", 20, 28) and shape(other, "Pad", 0, 40) == shape(q, "Pad", 0, 40)


def test_agent_can_read_the_rounds_until_the_song_is_cut():
    q = run_tool(verse(), "add_sections", {"sections": ["pre", "chorus", "second"], "style": "rock"}).project
    assert "21~28마디 2절 벌스" in run_tool(q, "get_project_info", {}).summary
    cut = q.model_copy(update={"tracks": [t.model_copy(update={"notes": [n for n in t.notes if n.start < 95]}) for t in q.tracks]})
    assert cut.song_form == [] and "2절" not in run_tool(cut, "get_project_info", {}).summary


def test_second_verse_needs_a_chorus_first():
    p = verse(bars=16)
    for args, code in (({"sections": ["second"]}, "no_chorus"), ({"sections": ["second", "chorus"]}, "invalid_args")):
        with pytest.raises(ToolError) as e:
            run_tool(p, "add_sections", args)
        assert e.value.code == code
    q = run_tool(p, "add_sections", {"sections": ["second"], "verse_end": 8}).project  # 다른 곳에서 만든 곡
    assert q.bar_count == 32 and [x.kind for x in q.song_form] == ["verse", "chorus"] * 2


def test_bridge_returns_to_the_last_chorus_and_the_outro_ends_on_home():
    """사람 곡의 브리지(Lakh 90곡): 8마디 · 앞 후렴과 다른 진행 · 딸림화음에서 끝남 · 뒤에 같은 후렴. 아웃트로(106곡): 으뜸화음을 길게 끝냄"""
    two = run_tool(verse(), "add_sections", {"sections": ["pre", "chorus", "second"], "style": "rock"}).project
    r = run_tool(two, "add_sections", {"sections": ["bridge", "outro"], "style": "rock"})
    q = r.project
    assert [(p.kind, p.start, p.end) for p in q.song_form][-3:] == [("bridge", 41, 48), ("chorus", 49, 56), ("outro", 57, 60)]
    for t in two.tracks:
        assert shape(q, t.name, 0, 40) == shape(two, t.name, 0, 40)
        assert shape(q, t.name, 48, 56) == shape(q, t.name, 32, 40), t.name  # 마지막 후렴은 앞 후렴 그대로
        assert between(q, t.name, 40, 48), t.name  # 브리지에서도 모든 파트가 친다
    bridge, chorus = roots(q, range(40, 48)), roots(q, range(32, 40))
    assert sum(a == b for a, b in zip(bridge, chorus)) <= 2 and bridge[-1] == 7  # G = C장조의 딸림화음
    assert not {n.pitch % 12 for n in between(q, "Melody", 40, 48)} - {0, 2, 4, 5, 7, 9, 11}
    assert not between(q, "Melody", 56, 60)  # 아웃트로는 멜로디가 쉰다 (사람 곡 57%)
    for name in ("Bass", "Pad", "Chords"):
        last = between(q, name, 59, 60)
        assert last and all(n.start == 236 and n.duration == 4 for n in last) and {n.pitch % 12 for n in last} <= {0, 4, 7}, name
    assert min(n.pitch for n in between(q, "Bass", 59, 60)) % 12 == 0  # 으뜸음 C
    assert {n.pitch for n in between(q, "Kick", 59, 60)} <= {35, 36} and len(between(q, "Hats", 59, 60)) == 0
    assert "41~48마디 브리지" in r.summary and "49~56마디 마지막 후렴" in r.summary and "57~60마디 아웃트로" in r.summary
    assert "49~56마디 마지막 후렴" in run_tool(q, "get_project_info", {}).summary
    at_once = run_tool(verse(), "add_sections", {"sections": ["pre", "chorus", "second", "bridge", "outro"], "style": "rock"}).project
    assert at_once.tracks == q.tracks
    other = run_tool(q, "add_sections", {"sections": ["bridge"], "style": "rock", "after_bar": 40, "version": 2}).project
    assert other.bar_count == 56 and roots(other, range(40, 48)) != bridge


def test_bridge_and_outro_need_a_chorus_and_the_order():
    p = verse(bars=16)
    for args, code in (({"sections": ["bridge"]}, "no_chorus"), ({"sections": ["outro"]}, "no_chorus"),
                       ({"sections": ["outro", "bridge"]}, "invalid_args"), ({"sections": ["chorus", "pre"]}, "invalid_args")):
        with pytest.raises(ToolError) as e:
            run_tool(p, "add_sections", args)
        assert e.value.code == code, args
    q = run_tool(p, "add_sections", {"sections": ["outro"], "verse_end": 8}).project
    assert q.bar_count == 20 and [x.kind for x in q.song_form] == ["verse", "chorus", "outro"]
