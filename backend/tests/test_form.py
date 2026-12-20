"""송폼 (app/tools/form.py): 벌스 뒤에 코드 진행 · 멜로디가 다른 프리코러스 · 후렴을 잇는다."""

from statistics import median

import pytest

from app.generate.chords import parse_chord
from app.harmony import analyze
from app.models.project import AudioClip, Note, Project, SampleRef, Track
from app.tools import ToolError, run_tool

PARTS = [{"role": r} for r in ("drums", "bass", "pad", "keys")]


def verse(style: str | None = "pop", bars: int = 8, tempo: float = 100) -> Project:
    """C – G – Am – F 루프에 멜로디 · 드럼 · 베이스 · 패드 · 건반"""
    line = [(67, 64, 67, 72), (67, 71, 67, 62), (69, 72, 69, 64), (69, 65, 69, 67)]
    notes = [Note(pitch=line[b % 4][i], start=b * 4 + i, duration=0.9, velocity=90) for b in range(bars) for i in range(4)]
    p = Project(id="v", tempo=tempo, tracks=[Track(id="t1", name="Melody", program=80, program_set=True, notes=notes)])
    return run_tool(p, "arrange", {"parts": PARTS, "progression": ["C", "G", "Am", "F"], **({"style": style} if style else {})}).project


def between(project: Project, name: str, a: int, b: int) -> list[Note]:
    track = next(t for t in project.tracks if t.name == name)
    return [n for n in track.notes if a * 4 - 0.05 <= n.start < b * 4 - 0.05]


def roots(project: Project, bars: range) -> list[int]:
    chords = analyze(project).chords
    return [next(c.root for c in chords if c.start <= b * 4 + 0.6 < c.end) for b in bars]


@pytest.mark.parametrize("style", [None, "pop", "lofi", "trap"])
def test_chords_change_and_the_melody_climbs(style):
    """ "송폼은 코드진행이 바뀌거나 분위기가 고조되거나 이런게 있는건데" (2026-12-21)"""
    p = verse(style)
    r = run_tool(p, "add_sections", {"style": style} if style else {})
    q = r.project
    pre, chorus = r.data["sections"]
    assert (pre["bars"], chorus["bars"]) == ([9, 12], [13, 20])
    assert roots(q, range(8, 20)) == [parse_chord(c)[0] for c in pre["chords"] + chorus["chords"]]  # 들리는 코드가 말한 코드
    same = sum(a == b for a, b in zip(roots(q, range(8)), roots(q, range(12, 20))))
    assert same <= 4 and chorus["chords"][-1] == "C"
    heights = [median(n.pitch for n in between(q, "Melody", a, b)) for a, b in ((0, 8), (8, 12), (12, 20))]
    assert heights[0] < heights[1] <= heights[2]
    assert not {n.pitch % 12 for n in between(q, "Melody", 8, 20)} - {0, 2, 4, 5, 7, 9, 11}  # 네 마디만 보고 F장조로 읽어 Bb이 나왔다


def test_every_part_keeps_playing_and_the_verse_is_untouched():
    p = verse()
    q = run_tool(p, "add_sections", {"style": "pop"}).project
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
    q = run_tool(am, "arrange", {"parts": PARTS, "progression": ["Am", "F", "Dm", "E"]}).project
    r = run_tool(q, "add_sections", {})
    assert r.data["key"] == "A minor" and r.data["sections"][1]["chords"][-1] == "Am"


def test_another_version_replaces_what_was_added():
    first = run_tool(verse(), "add_sections", {"style": "pop"})
    again = run_tool(first.project, "add_sections", {"style": "pop", "after_bar": first.data["after_bar"], "version": 2})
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
