"""두 손 건반 (app/generate/hands.py): "내유튜브처럼 건반이좀 재즈틱하게 밀로디코드 다치잖아" (2026-12-29)."""

from statistics import median

import pytest

from app.generate import riff
from app.generate.check import SCALES
from app.generate.hands import flowing
from app.generate.jpop import _Band
from app.harmony import ChordSpan
from app.midi_io.convert import project_to_midi_bytes
from app.midi_io.phrase import phrase_of
from app.models.project import Note, Project, Track
from app.tools import run_tool, samples
from app.tools.arrange import face_of
from app.tools.samples import SampleInfo

WHOLE = [{"role": r} for r in ("drums", "bass", "keys", "arp", "pad")]
TRIADS = ((48, 60, 63, 67), (44, 60, 63, 68), (41, 60, 65, 68), (43, 58, 62, 67))  # Cm – Ab – Fm – Gm


def song(style: str, i: int, tempo: float = 140) -> Project:
    notes = [Note(pitch=p, start=b * 4.0, duration=4.0, velocity=80) for b in range(8) for p in TRIADS[b % 4]]
    for k in range(20):  # 메인 루프에 건반이 뽑힌 곡 (이 장르들도 다섯에 두엇은 다른 악기다, 2026-12-30)
        p = Project(id=f"h{i + 6 * k}", tempo=tempo, tracks=[Track(id="c", name="Chords", program=0, use="chords", notes=notes)])
        p = run_tool(p, "arrange", {"style": style, "parts": WHOLE}).project
        if riff.VOICES[face_of(p.band)].hands:
            break
    return p


def piano(p: Project) -> Track:
    return next(t for t in p.tracks if t.name == "Main Loop")


@pytest.mark.parametrize("style, tempo", [("melodic", 140), ("melodic", 72), ("boombap", 90)])
def test_one_player_plays_melody_chords_and_bass(style, tempo):
    songs = [song(style, i, tempo) for i in range(6)]
    for p in songs:
        t = piano(p)
        assert t.program in (0, 4) and t.sample is None and not any(x.name in ("Soft Keys", "Electric Piano") for x in p.tracks)  # 화음을 두 번 깔지 않는다
        together = [sum(n.start <= x < n.start + n.duration for n in t.notes) for x in (b + .7 for b in range(32))]
        assert 3 <= median(together) <= 8 and max(together) <= 12
        assert min(n.pitch for n in t.notes) < 52 and max(n.pitch for n in t.notes) >= 72
        assert len({n.velocity for n in t.notes}) >= 8
        assert all(n.start + n.duration <= 32.01 for n in t.notes)
        by_key: dict[int, float] = {}
        for n in sorted(t.notes, key=lambda n: n.start):  # 누르고 있는 건반을 다시 누르지 않는다
            assert by_key.get(n.pitch, 0) <= n.start + 1e-3
            by_key[n.pitch] = n.start + n.duration
        held = [n for n in t.notes if n.duration > .5]
        assert sum((n.pitch - 0) % 12 in SCALES["minor"] for n in held) >= .95 * len(held)
    assert len({tuple(n.pitch for n in piano(p).notes[:24]) for p in songs}) == 6
    assert sum(bool({n.pitch % 12 for n in piano(p).notes} - {0, 3, 7, 8, 5, 10}) for p in songs) >= 5  # 세 음짜리 코드를 올려도 9음 같은 색이 들린다
    assert piano(song(style, 0, tempo)).notes == piano(songs[0]).notes


def test_sections_keep_both_hands():
    p = song("melodic", 1)
    q = run_tool(p, "add_sections", {"sections": ["pre", "chorus", "second"], "style": "melodic", "verse_end": 8}).project
    t, end = piano(q), q.bar_count
    fours = [[n.pitch for n in t.notes if a * 4 <= n.start < a * 4 + 16] for a in range(0, end - 4, 4)]
    assert sum(not here for here in fours) == 1  # 메인이 쉬는 네 마디는 곡에 한 곳 ([듣기147])
    assert all(min(here) < 55 and max(here) >= 70 for here in fours if here)  # 어느 구간에서도 왼손만 · 멜로디만 남지 않는다
    assert not any(x.name.startswith("Main Loop ·") for x in q.tracks)  # 두 손 연주를 다른 악기 하나로 옮기지 않는다


# 사람이 두 손으로 친 미디: 첫 박 · 셋째 박 뒤에 화음, 왼손은 근음 · 5음 · 옥타브 (Cm – Ab – Fm – Gm)
TUNE = [(0, 1), (1, 2), (2.5, 3), (3.5, 2)]  # (박, 화음의 몇째 음)


def performed(name: str = "Two Hands - 140 BPM C Min", bass: bool = True, hammer: bool = False) -> SampleInfo:
    notes = [Note(pitch=TRIADS[b][i] + 12, start=4 * b + s, duration=.5) for b in range(4) for s, i in TUNE]
    for b, (root, *upper) in enumerate(TRIADS):
        notes += [Note(pitch=root + i - 12, start=4 * b + s, duration=3.5 - s) for s, i in ((0, 0), (.5, 7), (1.5, 12))] if bass else []
        notes += [Note(pitch=p, start=4 * b + s, duration=2.5 if s else 2) for s in (0, 2.5) for p in upper] if not hammer else []
        notes += [Note(pitch=upper[0], start=4 * b + k / 4, duration=.25) for k in range(16)] if hammer else []
    data = project_to_midi_bytes(Project(id="m", tempo=140, tracks=[Track(id="t1", name="Piano", notes=notes)]))
    return SampleInfo(id=name, name=name, kind="phrase", length=0, brightness=0, phrase=phrase_of(data, name))


def test_only_a_real_two_hand_performance_brings_its_chords():
    whole = performed().phrase
    assert len(whole.under) == 4 * 9 and {root for *_, root in whole.under} == {0, 8, 5, 7}
    assert performed(bass=False).phrase.under == [] and performed(hammer=True).phrase.under == []


def test_the_human_hands_move_to_the_chords_of_the_song():
    """"아직 피아노가 좀어색한거같기도해" (2026-12-29): 앱이 짚던 화음 대신 사람이 친 때 · 모양을 옮긴다"""
    with samples.library([performed()]):
        p = song("melodic", 3, 112)
        q = run_tool(p, "add_sections", {"sections": ["pre", "chorus"], "style": "melodic", "verse_end": 8}).project
    assert p.band.hook and p.band.under and q.band.under == p.band.under
    low = [n for n in piano(p).notes if n.pitch < 70 and n.start < 16]
    assert {round(n.start * 2) / 2 % 4 for n in low} == {0, .5, 1.5, 2.5}  # 왼손 · 화음은 그 사람이 치던 박에
    for bar, root in enumerate((0, 8, 5, 7)):
        assert min((n for n in low if bar * 4 <= n.start < bar * 4 + .3), key=lambda n: n.pitch).pitch % 12 == root
    colors = {(n.pitch - root) % 12 for bar, root in enumerate((0, 8, 5, 7)) for n in piano(p).notes if bar * 4 <= n.start < bar * 4 + .3 and 55 <= n.pitch < 72}
    assert colors & {10, 11, 2, 5}  # 겹친 근음은 7 · 9 · 11음으로
    assert any(n.pitch < 52 for n in piano(q).notes if n.start >= 48)  # 이은 구간에서도 두 손


def test_the_melody_stays_a_tune():
    """"너무 코드톤만" → "너무 스케일만이잖아" → "좀 듣기 편해야지 멜로디처럼" (2026-12-29): 두 마디를 되풀이하고, 한 방향으로 줄줄이 걷지 않고, 덧붙는 음은 두 마디에 둘까지"""
    line = [(0, 4, 72), (4, 4, 74), (8, 8, 79), (18, 4, 75), (24, 8, 72), (34, 4, 70), (40, 4, 82), (46, 6, 77), (56, 8, 74)]  # 네 마디 내내 다른 음
    again = riff._again(line)
    assert [x for x in again if x[0] < 32] == line[:5] and [(a, p) for a, _, p in again if 32 <= a < 56] == [(32, 72), (36, 74), (40, 79), (50, 75)] and again[-1] == (56, 8, 74)
    assert riff._again(again) == again and riff.singable(again) > riff.singable(line)
    chords = [ChordSpan(4.0 * b, 4.0 * b + 4, r, r, "", q, "", "", 1.0) for b, (r, q) in enumerate(((0, "m"), (8, ""), (5, "m"), (7, "m")))]
    z = _Band(Project(id="x", tracks=[]), chords, ["chorus"] * 4)
    sung = [Note(pitch=p, start=at / 4, duration=held / 4) for at, held, p in again]
    for seed in map(str, range(12)):
        out = flowing(sung, z, .25, seed)
        assert [n for n in out if n in sung] == sung and len(out) - len(sung) <= 4
        steps = [b.pitch - a.pitch for a, b in zip(out, out[1:])]
        assert not any(all(1 <= abs(x) <= 2 and (x > 0) == (steps[i] > 0) for x in steps[i:i + 4]) for i in range(len(steps) - 3))
        assert all(n.pitch % 12 in SCALES["minor"] for n in out if n not in sung)
