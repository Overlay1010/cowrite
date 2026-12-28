"""장르가 같아도 곡마다 다르게: "리듬만이 문제가아니라 멜로디랑 음 리듬도 달라져야지" (2026-12-28)"""

import pytest

from app.models.project import Note, Project, Track
from app.tools import run_tool

TUNE = [Note(pitch=p, start=b * 4 + s, duration=.9, velocity=90) for b in range(8) for s, p in zip((0, 1, 1.5, 3), ((72, 74, 76, 79), (69, 72, 74, 72))[b % 2])]
PARTS = [{"role": r} for r in ("drums", "bass", "keys", "arp", "pad")]


def lay(style: str, name: str):
    p = Project(id=name, tempo=110, tracks=[Track(id="t1", name="Melody", program=80, notes=TUNE)])
    out = run_tool(p, "arrange", {"style": style, "parts": PARTS}).project
    return {t.name: tuple((round(n.start * 4), n.pitch) for n in t.notes) for t in out.tracks if not t.is_drum and t.name != "Melody"}, out.chord_plan.color


@pytest.mark.parametrize("style", ["jpop", "funk", "house", "lofi", "rock", "soul", "jazz", "boombap", "latin", "kpop", "trap", "pop", "rnb"])
def test_songs_of_a_genre_differ_in_notes_and_chords(style):
    songs = [lay(style, f"s{i}") for i in range(6)]
    assert songs[0] == lay(style, "s0")  # 같은 곡은 늘 같다
    names = [n for n in songs[0][0] if n != "Vox"]
    assert len({color for _, color in songs}) >= 2
    for name in names:
        assert len({tracks.get(name) for tracks, _ in songs}) >= (2 if style == "jpop" else 3), name
