"""샘플팩의 멜로디 미디 · 여러 겹의 신스 · 올린 멜로디에 이어지는 구간 (2026-12-29)"""

import pytest

from app.generate.motif import follow_up
from app.generate.stack import WANTED
from app.generate.chords import place
from app.harmony.harmonize import song_chords
from app.midi_io.convert import project_to_midi_bytes
from app.midi_io.phrase import phrase_of
from app.models.project import Note, Project, Track
from app.tools import run_tool, samples
from app.tools.base import ToolError
from app.tools.samples import SampleInfo

ALL = [{"role": r} for r in ("drums", "bass", "keys", "arp", "pad")]
HOOK = [(0, 69), (1, 72), (1.5, 74), (2.5, 76), (4, 69), (5, 72), (5.5, 74), (6.5, 67)]
CHORDS = [(57, 60, 64), (53, 57, 60)]


def midi(hook=True, chords=True, drums=False) -> bytes:
    notes = [Note(pitch=p, start=s + 8 * r, duration=.5) for r in range(2) for s, p in HOOK] if hook else []
    notes += [Note(pitch=p, start=8 * i, duration=8) for i, c in enumerate(CHORDS) for p in c] if chords else []
    return project_to_midi_bytes(Project(id="m", tempo=120, tracks=[Track(id="t1", name="Kick" if drums else "Synth", is_drum=drums, notes=notes)]))


def info(name="Night - 120 BPM A Min", data=None) -> SampleInfo:
    return SampleInfo(id=name, name=name, kind="phrase", length=0, brightness=0, phrase=phrase_of(data or midi(), name))


def lay(style="trap", sid="s0", **more):
    chords = [(62, 65, 69), (58, 62, 65), (60, 65, 69), (60, 64, 67)]  # Dm Bb F C
    song = Project(id=sid, tempo=120, tracks=[Track(id="t1", name="Chords", notes=[Note(pitch=p, start=4 * b, duration=4) for b in range(8) for p in chords[b % 4]], use="chords")])
    return run_tool(song, "arrange", {"style": style, "parts": ALL, **more})


def test_melody_is_read_out_of_a_mixed_midi():
    phrase = phrase_of(midi(), "Night - 120 BPM A Min")
    assert phrase and (phrase.tempo, phrase.tonic, phrase.mode) == (120, 9, "minor")
    assert [(at / 4, p) for at, _, p in phrase.notes[:8]] == HOOK  # 화음은 빼고 멜로디만, 음 그대로
    assert phrase_of(midi(hook=False), "Pad - A Min") is None
    assert phrase_of(midi(chords=False, drums=True), "Beat") is None


def test_pack_melody_becomes_the_hook_in_the_key_of_the_song():
    with samples.library([info()]):
        r = lay()
        fresh = lay(hook="new")
        named = lay(hook="night")
        with pytest.raises(ToolError):
            lay(hook="없는 이름")
    line = r.project.band.riff
    assert "Night" in r.summary and "Night" not in fresh.summary and "Night" in named.summary
    assert [b[2] - a[2] for a, b in zip(line[:8], line[1:8])] == [b[1] - a[1] for a, b in zip(HOOK, HOOK[1:])]  # 모양 그대로
    assert (line[0][2] - 69) % 12 == 5  # 라단조의 라 → 레단조의 레


def test_synths_are_stacked_differently_and_stay_out_of_the_way():
    made = [lay("rnb", f"s{i}").project for i in range(8)]
    stacks = [frozenset(t.name for t in p.tracks if t.name in WANTED) for p in made]
    assert sum(map(bool, stacks)) >= 6 and len(set(stacks)) >= 4
    for p in made:
        synth = [n for t in p.tracks if t.name in WANTED for n in t.notes]
        others = [n for t in p.tracks if t.name in ("Main Loop", "Pad", "Electric Piano") for n in t.notes]
        rub = [1 for a in synth for b in others if (a.pitch - b.pitch) % 12 in (1, 11) and min(a.start + a.duration, b.start + b.duration) - max(a.start, b.start) > .11]
        assert not rub


def test_synths_go_on_through_the_sections():
    p = next(q for q in (lay("trap", f"s{i}").project for i in range(8)) if any(t.name in WANTED for t in q.tracks))
    q = run_tool(p, "add_sections", {"sections": ["pre", "chorus"], "style": "trap"}).project
    end = max(n.start for t in p.tracks for n in t.notes)
    for t in q.tracks:
        if t.name in WANTED:
            assert any(n.start > end + 16 for n in t.notes)


def test_chorus_grows_out_of_the_uploaded_melody():
    """통계로 새로 지은 후렴은 올린 멜로디와 상관이 없었다"""
    verse = [Note(pitch=p, start=s + 8 * r, duration=.5) for r in range(4) for s, p in HOOK]
    key = song_chords(Project(id="k", tempo=120, tracks=[Track(id="t1", name="L", notes=[*verse, *(Note(pitch=p, start=8 * i, duration=8) for i, c in enumerate(CHORDS * 2) for p in c)])])).key
    from random import Random
    spans = place(["F", "G", "Am", "Am"], 32, 64, 4)
    out = follow_up(verse, "chorus", 32, 64, spans, key, (74, 81), 4, Random(1))
    assert [n.start - 32 for n in out[:8]] == [s for s, _ in HOOK]  # 리듬은 올린 멜로디
    first, third = ([(n.start % 8, n.pitch) for n in out if a <= n.start < a + 8] for a in (32, 48))
    assert len(set(first) & set(third)) >= 4  # 되풀이된다
    assert sum(n.pitch for n in out) / len(out) > sum(p for _, p in HOOK) / len(HOOK)  # 벌스보다 높다
    assert out[-1].pitch % 12 in {9, 0, 4} and max(n.start + n.duration for n in out) <= 64


def test_api_reads_phrases(client):
    files = [("files", ("Night - 120 BPM A Min.mid", midi(), "audio/midi")), ("files", ("x.mid", b"broken", "audio/midi"))]
    r = client.post("/api/v1/samples/phrases", files=files)
    assert r.status_code == 200 and r.json()[0]["tonic"] == 9 and r.json()[1] is None
