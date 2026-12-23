"""J-POP 밴드 (app/generate/jpop.py): "jpop은 너가 전에 만든게 훨씬나은데 저건 그냥 록이야" (2026-12-23)."""

import pytest

from app.arrange.review import review
from app.models.project import Note, Project, Track
from app.tools import run_tool

PARTS = [{"role": r} for r in ("drums", "bass", "keys", "arp", "pad")]


WHITE = [60 + 12 * o + s for o in range(2) for s in (0, 2, 4, 5, 7, 9, 11)]


def song(heights: list[int | None]) -> Project:
    """네 마디마다 시작 음 (C 음계의 몇 번째). None은 멜로디가 쉼"""
    notes = [Note(pitch=WHITE[h + step], start=i * 16 + k * 2.0, duration=1.5, velocity=90)
             for i, h in enumerate(heights) if h is not None for k, step in enumerate((0, 2, 4, 2, 3, 2, 1, 0))]
    return Project(id="jp", tempo=170, tracks=[Track(id="t1", name="Melody", program=80, notes=notes)])


def lay(p: Project, parts=PARTS, **more):
    r = run_tool(p, "arrange", {"style": "jpop", "parts": parts, **more})
    return r, {t.name: t.notes for t in r.project.tracks}


def spots(notes, bar):
    return {round((n.start - bar * 4) * 2) / 2 for n in notes if bar * 4 - .1 <= n.start < bar * 4 + 3.9}


def test_band_changes_with_the_melody():
    """벌스는 클린 기타 · 피아노, 후렴에서 디스토션 기타 · 호른 · 오픈햇. 후렴 앞은 반 마디 멈춘다."""
    r, t = lay(song([None, 0, 0, 3, 7, 7]))
    assert "인트로 1~4 · 벌스 5~12 · 프리 13~16 · 후렴 17~24마디" in r.summary
    verse, stop, chorus = range(4, 12), 15, 17
    assert not any(spots(t["Dist Guitar L"], b) for b in verse) and all(spots(t["Clean Guitar"], b) for b in verse)
    assert {1.5, 3.0, 3.5} <= spots(t["Dist Guitar L"], chorus) and len(spots(t["Dist Guitar L"], chorus)) <= 4  # 8분음표로 밀지 않는다
    assert not spots(t["Clean Guitar"], chorus) and spots(t["Horn"], chorus)
    assert {n.pitch for n in t["Hats"] if n.start >= 64} == {46}
    assert not any(61.6 < n.start < 62.9 for k in ("Kick", "Snare", "Bass", "Piano", "Dist Guitar L") for n in t[k])
    assert all(t[k] and min(n.start for n in t[k]) < 1 for k in ("Dist Guitar L", "Piano", "Bass"))  # 멜로디가 없는 인트로도 친다


def test_short_song_keeps_every_part_from_start_to_end():
    """짧은 곡에서는 넣고 빼지 않는다. 곡 길이도 그대로."""
    p = song([0, 7, 0, 7])
    r, t = lay(p)
    assert "구간 없이" in r.summary and r.project.bar_count == p.bar_count == 16
    assert all(spots(t[k], b) for k in ("Dist Guitar L", "Clean Guitar", "Piano", "Bass", "Kick") for b in range(16))


def test_parts_programs_and_lift_are_followed():
    _, t = lay(song([0, 0, 0, 0]), [{"role": "keys", "program": 0}, {"role": "bass", "bars": [5, 16]}])
    assert "Dist Guitar L" not in t and t["Piano"] and min(n.start for n in t["Bass"]) >= 15.4 and "Kick" not in t
    r, t = lay(song([0, 0, 0, 0]), lift=[{"bars": [1, 8], "energy": "lower"}])
    assert "벌스 1~8 · 후렴 9~16마디" in r.summary and min(n.start for n in t["Dist Guitar L"]) >= 31


@pytest.mark.parametrize("heights", [[None, 0, 0, 3, 7, 7], [0, 0, 0, 0]])
def test_band_does_not_rub(heights):
    p = song(heights)
    r, _ = lay(p)
    assert review(r.project, {t.id for t in r.project.tracks} - {"t1"}, []).clash_beats <= 4
    assert "sounds" not in r.data  # 소리까지 정해서 깐다
