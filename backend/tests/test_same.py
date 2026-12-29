"""장르가 같아도 곡마다 다르게: "리듬만이 문제가아니라 멜로디랑 음 리듬도 달라져야지" (2026-12-28)"""

import pytest

from app.generate.sheets import SHEETS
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
    extra = {p.name for group in SHEETS[style].extra for p in group} if style in SHEETS else set()
    if extra:  # 더하는 악기는 곡마다 다르다. 곡이 이미 차 있으면 안 더한다 (arrange._fit_layers)
        mine = [extra & set(tracks) for tracks, _ in songs]
        assert sum(map(bool, mine)) >= 3 and len({frozenset(m) for m in mine}) >= 3
    names = [n for n in songs[0][0] if n != "Vox" and n not in extra]
    assert len({color for _, color in songs}) >= 2
    for name in names:
        mine = [tracks[name] for tracks, _ in songs if name in tracks]  # 대선율은 곡에 안 맞으면 빠진다
        assert len(set(mine)) >= min(len(mine), 2 if style == "jpop" else 3), name


@pytest.mark.parametrize("style", ["trap", "rnb"])
def test_no_fixed_plan_for_the_sections(style):
    """"고정규칙이있으면 계속 같은 음악이나오는거짆아" (2026-12-29): 후렴 코드가 거의 다 IV V iii vi였고, 2절은 늘 같은 악기 · 같은 자리였다"""
    def grow(i):
        laid = run_tool(Project(id=f"s{i}", tempo=110, tracks=[Track(id="t1", name="Melody", program=80, notes=TUNE)]), "arrange", {"style": style, "parts": PARTS}).project
        r = run_tool(laid, "add_sections", {"sections": ["pre", "chorus", "second"], "style": style, "verse_end": 8})
        chords = {x["kind"]: tuple(x["chords"]) for x in r.data["sections"] if "chords" in x}
        assert len(chords["pre"]) == 4 and len(chords["chorus"]) == 8  # 마디에 하나
        other = next((t for t in r.project.tracks if "Loop ·" in t.name), None)
        return chords["pre"], chords["chorus"], other and (other.name, round(min(n.start for n in other.notes)) // 16)
    made = [grow(i) for i in range(6)]
    assert made[0] == grow(0)  # 같은 곡은 늘 같다
    pre, chorus, other = (len(set(x)) for x in zip(*made))
    assert pre >= 3 and chorus >= 4 and other >= 3
