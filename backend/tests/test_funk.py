"""펑크 밴드 (app/generate/funk.py): "펑크는 펑크가아닌데" (2026-12-23)."""

from app.arrange.review import review
from app.harmony.harmonize import read_chords
from app.models.project import Note, Project, Track
from app.tools import run_tool

PARTS = [{"role": r} for r in ("drums", "bass", "keys", "arp", "pad")]
RIFF = ((0, 64), (.75, 67), (1, 69), (1.75, 71), (2.5, 74), (2.75, 71))


def lay(bars=8, parts=PARTS, last=None, **more):
    notes = [Note(pitch=p, start=b * 4 + s, duration=.25, velocity=90) for b in range(bars) for s, p in RIFF]
    if last:
        notes.append(Note(pitch=last, start=bars * 4 - 1, duration=1, velocity=90))
    p = Project(id="fk", tempo=104, tracks=[Track(id="t1", name="Melody", program=65, notes=notes)])
    r = run_tool(p, "arrange", {"style": "funk", "parts": parts, **more})
    return r, {t.name: t.notes for t in r.project.tracks}


def steps(notes, bar):
    return {round((n.start - bar * 4) * 4) for n in notes if bar * 4 - .1 <= n.start < bar * 4 + 3.9}


def test_band_locks_into_one_groove():
    r, t = lay()
    assert "펑크 밴드" in r.summary and "sounds" not in r.data
    for b in range(8):
        assert 0 in steps(t["Kick"], b) & steps(t["Bass"], b)  # 첫 박은 다 같이
        assert steps(t["Kick"], b) <= steps(t["Bass"], b)  # 킥은 베이스 자리에서만
        ringing = {round((n.start - b * 4) * 4) for n in t["Cut Guitar"] if b * 4 - .1 <= n.start < b * 4 + 3.9 and n.duration > .1}
        stabs = {round((n.start - b * 4) * 4) for n in t["Clav"] if b * 4 - .1 <= n.start < b * 4 + 3.9 and n.velocity > 75}
        assert ringing and stabs and not ringing & stabs  # 서로 빈자리를 채운다
    snare = [n for n in t["Snare"] if n.start < 24]
    assert any(n.velocity < 50 for n in snare) and {round(n.start % 4) for n in snare if n.velocity > 100} == {1, 3}
    assert len(steps(t["Hats"], 0)) >= 14  # 16분
    root = min(n.pitch for n in t["Bass"] if n.start < 1)
    assert {root, root + 12} <= {n.pitch for n in t["Bass"] if n.start < 4}  # 옥타브로 튕긴다


def test_chords_stay_for_whole_bars_and_do_not_rub():
    r, _ = lay()
    chords = [c for c in read_chords(r.project).chords if c.root is not None]
    assert chords and all(c.start % 4 == 0 for c in chords)
    assert review(r.project, {t.id for t in r.project.tracks} - {"t1"}, []).clash_beats <= 2


def test_band_keeps_the_song_length_and_the_asked_instrument():
    r, t = lay(parts=[{"role": "keys", "program": 4}, {"role": "bass"}])
    assert r.project.bar_count == 8 and "Kick" not in t and "Cut Guitar" not in t
    assert next(x for x in r.project.tracks if x.name == "Clav").program == 4
