"""구간이 바뀔 때: 효과음 · 멈춤 · 심벌이 곡마다 자리마다 다르고, 메인 루프도 다른 멜로디로 (2026-12-29 "송폼바꿀때 fx들어가는게 다똑같고 멜로딘지 메인루픈지 계속 똑같이 반복되네")."""

import pytest

from app.generate.links import link
from app.models.project import Note, Project, Track
from app.tools import form, run_tool, samples

CHORDS = ((57, 60, 64), (53, 57, 60), (55, 60, 64), (55, 59, 62))


def song(i=0, style="kpop"):
    notes = [Note(pitch=p, start=4 * b, duration=4) for b in range(8) for p in CHORDS[b % 4]]
    p = Project(id=f"s{i}", tempo=120, tracks=[Track(id="t1", name="Chords", notes=notes, use="chords")])
    return run_tool(p, "arrange", {"style": style, "parts": [{"role": r} for r in ("drums", "bass", "keys", "arp", "pad")]}).project


def tune(p, start):
    top = {}
    for t in p.tracks:
        for n in t.notes if t.name.startswith("Main Loop") else ():
            if start - .05 <= n.start < start + 15.95:
                at = round((n.start - start) * 4)
                top[at] = max(top.get(at, 0), n.pitch)
    return top


def test_songs_change_sections_in_their_own_way():
    ways = [tuple(link(f"s{i}", b, "chorus" if b % 8 else "verse") for b in (4, 8, 12, 16, 20)) for i in range(40)]
    assert len(set(ways)) >= 25 and ways[0] == tuple(link("s0", b, "chorus" if b % 8 else "verse") for b in (4, 8, 12, 16, 20))
    into = [w for song in ways for w in song]
    assert {w.fx for w in into} == {"swell", "rise", "hit", None} and .3 < sum(w.crash for w in into) / len(into) < .8 and any(w.stop for w in into)


@pytest.mark.parametrize("style", ["kpop", "drill"])
def test_chorus_loop_is_another_tune(style):
    new = 0
    for i in range(6):
        q = run_tool(song(i, style), "add_sections", {"sections": ["pre", "chorus"], "style": style}).project
        verse, chorus = tune(q, 0), tune(q, 48)
        assert verse and chorus
        new += sum(chorus.get(at) == p for at, p in verse.items()) <= len(verse) / 2
    assert new >= 4
    kept = run_tool(song(0, style), "add_sections", {"sections": ["pre", "chorus"], "style": style, "loop": {"chorus": "lift", "gap": [], "swap": []}}).project
    assert {at for at in tune(kept, 0)} == {at for at in tune(kept, 48)}  # 말하면 같은 멜로디를 겹쳐서


def test_effects_land_on_the_new_section(monkeypatch):
    for fx, name, ends in (("swell", "Swell", True), ("rise", "Riser", True), ("hit", "Impact", False)):
        monkeypatch.setattr(form, "link", lambda *_, fx=fx: form.Link(fx=fx))
        with samples.library([]):
            q = run_tool(song(), "add_sections", {"sections": ["pre", "chorus"], "style": "kpop"}).project
        t = next(t for t in q.tracks if t.name == name)
        assert [round(n.start + n.duration * ends, 2) for n in t.notes] == [32, 48] and t.sample.id.startswith("builtin:")
