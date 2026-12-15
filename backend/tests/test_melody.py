import itertools

import app.tools  # noqa: F401 — 앱과 같은 import 순서 (app.generate로 바로 들어오면 순환 import)
from app.generate.check import check
from app.generate.melody import _chord_at, _tones, copied, melody_notes
from app.models.project import Note, Project

PROGS = [["Am", "F", "C", "G"], ["C", "G", "Am", "F"], ["Dm7", "G7", "Cmaj7", "Cmaj7"],
         ["Em", "C", "G", "D"], ["F", "G", "Em", "Am"], ["Cm", "Ab", "Eb", "Bb"]]


def phrase(ivs, iois, low=60, at=0):
    """음정 · 시작 간격(16분 칸)으로 8음."""
    ps = list(itertools.accumulate(ivs, initial=low))
    qs = list(itertools.accumulate(iois, initial=at))
    return [Note(pitch=p, start=q * 0.25, duration=0.25) for p, q in zip(ps, qs)]


def test_lakh_phrase_is_found_in_any_key_and_place():
    # Lakh 한 곡에만 있는 8음 조각 (2026-12-14 겹침 세기에서 나온 것). 파이썬 hash 계산이 바뀌면 여기서 걸린다
    ivs, iois = [0, 3, 2, 0, 0, 0, 0], [2, 2, 4, 2, 2, 2, 4]
    assert copied(phrase(ivs, iois)) == 1
    assert copied(phrase(ivs, iois, low=67, at=37)) == 1
    assert copied(phrase(ivs, [2, 2, 4, 2, 2, 2, 3])) == 0


def test_melodies_copy_no_lakh_phrase_and_pass_check():
    # 같은 음 무게를 낮추기 전에는 이 판에서 Lakh와 똑같은 8음 조각이 1.15%, 낮춘 뒤 0.62%였다 (2026-12-14)
    for tempo, genre, (k, prog), version in itertools.product(
            (90, 140), (None, "trap", "lofi", "pop", "boombap", "rock"), enumerate(PROGS), (1,)):
        notes, plan = melody_notes(Project(id=f"plag{k}", name="t", tempo=tempo, tracks=[]), 0, 64, None, version, prog, 1, genre)
        assert notes
        assert plan.copied == copied(notes) == 0, (tempo, genre, prog, version)
        assert check(notes, plan.program, plan.chords, plan.key) == [], (tempo, genre, prog, version)


def test_long_or_strong_notes_do_not_rub_the_chord_and_leaps_rarely_chain():
    # [듣기24] 로파이: Cmaj7 위에 F가 2박, 큰 도약 37% ("로파이 빼고는 다들 괜찮은데"). 장르 리듬으로 당기지 않는 장르로 본다
    chained = total = 0
    for genre, (k, prog), version in itertools.product((None, "rock"), enumerate(PROGS), (1, 2)):
        notes, plan = melody_notes(Project(id=f"rub{k}", name="t", tempo=90, tracks=[]), 0, 64, None, version, prog, 1, genre)
        for n in notes:
            tones = _tones(_chord_at(plan.chords, n.start))
            if n.duration >= 0.5 or n.start % 2 == 0:
                assert n.pitch % 12 in tones or (n.pitch - 1) % 12 not in tones, (genre, prog, version, n)
        ivs = [abs(b.pitch - a.pitch) for a, b in zip(notes, notes[1:])]
        chained += sum(a >= 5 and b >= 5 for a, b in zip(ivs, ivs[1:]))
        total += len(ivs) - 1
    assert chained / total < 0.05  # 무게를 안 낮추면 0.087, 낮추면 0.027


def test_tool_makes_a_new_melody_track_and_other_version_changes_it():
    from app.tools import run_tool
    from tests.test_harmony import song
    from tests.test_reharm import AM, C, F, G

    p = song(C, AM, F, G)
    r = run_tool(p, "generate_melody", {})
    new = r.project.tracks[-1]
    assert new.name == "Melody" and new.notes and r.checks == []
    assert len(r.project.tracks) == len(p.tracks) + 1
    again = run_tool(r.project, "generate_melody", {"track_id": new.id, "version": 2})
    assert len(again.project.tracks) == len(r.project.tracks)  # 다른 버전은 같은 트랙을 바꾼다
    assert again.project.tracks[-1].notes != new.notes


def test_arrange_makes_the_melody_before_bass_and_only_when_asked():
    from app.tools import run_tool
    from tests.test_harmony import song
    from tests.test_reharm import AM, C, F, G

    p = song(C, AM, F, G)
    r = run_tool(p, "arrange", {"parts": [{"role": "bass"}, {"role": "melody"}, {"role": "drums"}]})
    assert [x["role"] for x in r.data["parts"]] == ["drums", "melody", "bass"]
    assert any(t.name == "Melody" for t in r.project.tracks)
    plain = run_tool(p, "arrange", {"parts": [{"role": "bass"}]})
    assert not any(t.name == "Melody" for t in plain.project.tracks)


def bars_of(notes, beats=4):
    out = {}
    for n in notes:
        out.setdefault(int(n.start // beats), []).append((round(n.start % beats, 4), n.pitch))
    return out


def test_second_eight_bars_develop_instead_of_copying():
    # "일단 멜로디가 너무 별로야" (2026-12-15) — 9~16마디가 1~8마디와 음까지 똑같았다 (Lakh 멜로디는 가운데값 0%, 4분의 3이 38% 아래)
    for genre, (k, prog) in itertools.product((None, "trap", "lofi", "pop"), enumerate(PROGS)):
        notes, _ = melody_notes(Project(id=f"dev{k}", name="t", tempo=90, tracks=[]), 0, 64, None, 1, prog, 1, genre)
        bars = bars_of(notes)
        same = sum(b in bars and bars.get(b) == bars.get(b - 8) for b in range(8, 16))
        assert same <= 3, (genre, prog, same)
        assert len({tuple(x) for x in bars.values()}) >= 8, (genre, prog)


def test_melody_of_any_length_stays_inside_and_repeats():
    for bars, beats, start in itertools.product((1, 4, 8, 12, 16, 24, 32), (3, 4), (0, 2, 8)):
        p = Project(id="len", name="t", tempo=90, time_signature=(beats, 4), tracks=[])
        end = start + bars * beats
        notes, _ = melody_notes(p, start, end, None, 1, ["Am", "F", "C", "G"])
        assert notes, (bars, beats, start)
        assert all(start - 1e-6 <= n.start and n.start + n.duration <= end + 1e-6 for n in notes), (bars, beats, start)
        assert [n.pitch for n in notes] == [n.pitch for n in melody_notes(p, start, end, None, 1, ["Am", "F", "C", "G"])[0]]
        ends = sorted(notes, key=lambda n: n.start)
        assert all(a.start + a.duration <= b.start + 1e-6 for a, b in zip(ends, ends[1:])), (bars, beats, start)
