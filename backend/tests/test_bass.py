import pytest

from app.generate.bass import ROOT_LOW, bass_program, kick_hits
from app.generate.check import SCALES
from app.generate.chords import GENRE_COMP, comp_feel, second_spots
from app.harmony import analyze
from app.models.project import Note, Project, Track
from app.tools import ToolError, run_tool

from tests.test_harmony import make_samples, song
from tests.test_reharm import AM, C, F, G, project


def bass_of(p, **args):
    r = run_tool(p, "generate_bassline", args)
    return r, r.project.tracks[-1]


def with_kicks(p: Project, beats: list[float], kit: int = 0) -> Project:
    drums = Track(id="d", name="Drums", is_drum=True, program=kit, notes=[Note(pitch=36, start=b, duration=0.25) for b in beats])
    return p.model_copy(update={"tracks": [*p.tracks, drums]})


def keys_only():
    p = song(C, AM, F, G)
    return p.model_copy(update={"tracks": [p.tracks[0]]})


def at(track, beat):
    return next(n for n in track.notes if abs(n.start - beat) < 1e-6)


@pytest.mark.parametrize("style", ["root", "root_fifth", "octave", "walking"])
def test_every_chord_starts_on_its_root_in_the_bass_register(style):
    p = keys_only()
    r, bass = bass_of(p, style=style)
    assert r.checks == [] and bass.name == "Bass"
    for chord in analyze(p).chords:
        first = at(bass, chord.start)
        assert first.pitch % 12 == chord.root and ROOT_LOW <= first.pitch <= 47
    assert all(n.pitch < 60 for n in bass.notes)


def test_root_style_sits_in_e1_to_d_sharp_2():
    _, bass = bass_of(keys_only())
    roots = [n.pitch for n in bass.notes if n.pitch % 12 in (0, 9, 5, 7)]
    assert roots and all(28 <= q <= 39 for q in roots)


def test_bass_locks_to_the_kick():
    # 킥 0 · 1.5 · 2.5 (마디마다): 베이스도 그 자리에 친다. 어긋난 킥(1.47)은 16분음표 격자로
    kicks = [b * 4 + o for b in range(4) for o in (0, 1.47, 2.5)]
    r, bass = bass_of(with_kicks(keys_only(), kicks))
    assert r.checks == [] and sorted({n.start % 4 for n in bass.notes}) == [0, 1.5, 2.5]
    assert all(n.duration <= 2 for n in bass.notes)


def test_genre_bass_also_plays_the_comp_spots_and_keys_keep_the_genre_rhythm():
    """장르를 주면 킥 자리에 더해 그 장르 반주가 치는 자리도 치고, 반주가 다음 코드를 당겨 치는 7.5박엔 다음 근음(F)을 당긴다.
    그러면 반주는 장르 리듬(소울 당겨 치기)을 그대로 치면서 치는 자리가 모두 베이스와 겹친다 (2026-11-29)."""
    r = run_tool(with_kicks(keys_only(), [b * 4 for b in range(4)]), "generate_bassline", {"genre": "soul"})
    bass = r.project.tracks[-1]
    assert r.checks == [] and {0, 1.5, 2.5, 4, 5.5, 7.5} <= {n.start for n in bass.notes}
    assert at(bass, 7.5).pitch % 12 == 5 and "반주와 같은 리듬(소울 당겨 치기)" in r.summary
    # 라인: 같이 치는 자리 사이가 비면 다음 음 바로 앞에 짧고 약한 음 (반주는 치지 않는 자리), 근음만 되풀이하지 않음
    line = [n for n in bass.notes if n.velocity < at(bass, 0).velocity]
    assert line and all(n.duration <= 0.5 for n in line)
    assert len({n.pitch for n in bass.notes if n.start < 4}) > 1
    k = run_tool(r.project, "generate_chords", {"pattern": "stab", "style": "soul"})
    keys = k.project.tracks[-1]
    assert {n.start for n in keys.notes} <= {n.start for n in bass.notes}
    assert 8 not in {n.start for n in keys.notes} and "소울 당겨 치기" in k.summary  # 7.5박에서 당겨 친 F를 끈다


def test_other_versions_keep_bass_and_keys_on_the_same_spots():
    """"다른 버전"에도 반주 · 베이스가 같은 자리 — 소울 반주 2번 리듬 · 베이스 쿵 - 따 쿵으로 바꿔 27~83%로 떨어졌다.
    LLM이 베이스 다른 버전에 장르를 빼먹어도 깔린 반주 리듬에서 장르를 읽는다 (팝 · 소울은 여섯 자리 중 다섯이 같다)."""
    for genre in ("soul", "pop"):
        p = with_kicks(keys_only(), [b * 4 for b in range(4)])
        p = run_tool(p, "generate_bassline", {"genre": genre}).project
        bass_id = p.tracks[-1].id
        p = run_tool(p, "generate_chords", {"pattern": "stab", "style": genre}).project
        keys_id = p.tracks[-1].id
        for tool, args in (("generate_chords", {"pattern": "stab", "style": genre, "track_id": keys_id, "version": 2}),
                           ("generate_bassline", {"track_id": bass_id, "version": 2})):
            q = run_tool(p, tool, args).project
            bass, keys = (next(t for t in q.tracks if t.id == i) for i in (bass_id, keys_id))
            if genre == "soul":  # 팝 건반은 풀어 치기 · 대답이 있어 베이스보다 자리가 많다 — 첫 박 · 둘째 자리만 같이
                assert {n.start for n in keys.notes} <= {n.start for n in bass.notes}, (genre, tool)
            else:
                front, back = second_spots(p, genre)
                assert {n.start for n in keys.notes if n.start % 8 in (0, front, 4, 4 + back)} <= {n.start for n in bass.notes}, (genre, tool)


def test_other_version_leaves_the_kick_for_a_set_rhythm():
    p = with_kicks(keys_only(), [b * 4 for b in range(4)])
    made, first = bass_of(p)
    assert sorted({n.start % 4 for n in first.notes}) == [0]  # 버전 1: 킥(마디 첫 박)에
    r, redone = bass_of(made.project, track_id=first.id, version=2)
    assert redone.id == first.id and len(r.project.tracks) == len(made.project.tracks) and "버전 2" in r.summary and r.checks == []
    assert sorted({n.start % 4 for n in redone.notes}) == [0, 1.5, 2.5]  # 킥(마디 첫 박)이 아닌 "쿵 - 따 쿵"


def test_dense_kicks_fall_back_to_a_rhythm():
    p = with_kicks(keys_only(), [i * 0.25 for i in range(64)])  # 16분음표마다 킥
    assert kick_hits(p, 0, 16) == []


def test_short_last_note_leads_into_the_next_root():
    # 버전 4(당겨서): 마디 끝 4분음표(3박)가 다음 근음의 반음 · 온음 옆 음계 음
    p = keys_only()
    _, bass = bass_of(p, version=4)
    chords = analyze(p).chords
    scale = {(analyze(p).key.tonic + i) % 12 for i in SCALES[analyze(p).key.mode]}
    for c, nxt in zip(chords, chords[1:]):
        lead = at(bass, c.end - 1)
        assert 1 <= abs(lead.pitch - at(bass, nxt.start).pitch) <= 2 and lead.pitch % 12 in scale


def test_walking_walks_toward_the_next_root():
    p = project("fl_style_loose")
    r, bass = bass_of(p, style="walking")
    assert r.checks == [] and all(n.duration == 1 for n in bass.notes)
    leaps = [abs(a.pitch - b.pitch) for a, b in zip(bass.notes, bass.notes[1:])]
    assert max(leaps) <= 7 and 0 not in leaps  # 크게 뛰거나 같은 음을 되풀이하지 않는다


def test_slash_chord_plays_its_bass_note():
    drums = with_kicks(Project(id="p", tracks=[]), [b * 4 for b in range(4)])
    r, bass = bass_of(drums, progression=["C/E", "F", "G", "C"])
    assert at(bass, 0).pitch % 12 == 4 and at(bass, 4).pitch % 12 == 5 and r.checks == []


def test_bass_sound_fits_the_band():
    def band(*programs, kit=None):
        tracks = [Track(id=f"t{i}", name="x", program=prog, program_set=True) for i, prog in enumerate(programs, 1)]
        if kit is not None:
            tracks.append(Track(id="d", name="Drums", is_drum=True, program=kit))
        return Project(id="p", tracks=tracks)

    assert bass_program(band(0)) == 33  # 피아노 → 핑거 베이스
    assert bass_program(band(40, 42)) == 32  # 현악 → 어쿠스틱(콘트라) 베이스
    assert bass_program(band(81, kit=25)) == 38  # 신스 → 신스 베이스
    # 스타일마다 다른 소리: 근음+5음 피크 · 옥타브 슬랩 · 워킹 콘트라베이스, 신스 곡 옥타브는 신스 베이스 2
    assert [bass_program(band(0), s) for s in ("root_fifth", "octave", "walking")] == [34, 36, 32]
    assert bass_program(band(81, kit=25), "octave") == 39


def test_changing_style_changes_an_auto_sound_but_keeps_a_chosen_one():
    made, bass = bass_of(keys_only())
    assert bass.program == 33
    _, walking = bass_of(made.project, track_id=bass.id, style="walking", version=2)
    assert walking.program == 32  # 생성기가 고른 핑거 → 워킹엔 콘트라베이스
    chosen, fretless = bass_of(keys_only(), program=35)
    _, again = bass_of(chosen.project, track_id=fretless.id, style="walking", version=2)
    assert again.program == 35  # 사용자가 고른 프렛리스는 그대로


def test_no_chords_no_bass():
    with pytest.raises(ToolError) as e:
        run_tool(with_kicks(Project(id="p", tracks=[]), [0, 4]), "generate_bassline", {})
    assert e.value.code == "no_chords"


@pytest.mark.parametrize("style", ["root", "root_fifth", "octave", "walking"])
@pytest.mark.parametrize("name", [n.removesuffix(".mid") for n in make_samples.SAMPLES])
def test_bass_on_every_sample_passes_the_checks(name, style):
    r, _ = bass_of(project(name), style=style)
    assert r.checks == [], r.checks[:5]


def test_bars_without_kicks_still_get_a_rhythm():
    # 드럼 없는 인트로(1~4마디) 뒤 5마디부터 킥: 인트로도 쿵 - 따 쿵으로 (마디마다 2박 하나만 치고 쉬지 않게)
    p = song(C, AM, F, G, C, AM, F, G)
    p = with_kicks(p.model_copy(update={"tracks": [p.tracks[0]]}), [b * 4 + o for b in range(4, 8) for o in (0, 2)])
    r, bass = bass_of(p)
    assert r.checks == []
    assert sorted({n.start % 4 for n in bass.notes if n.start < 16}) == [0, 1.5, 2.5]  # 인트로: 정해 둔 리듬
    assert sorted({n.start % 4 for n in bass.notes if n.start >= 16}) == [0, 2]  # 킥 자리


def test_pad_after_a_new_bass_stays_above_the_old_bass():
    # 베이스를 하나 더 깔면 원래 Bass가 가장 낮은 트랙이 아니게 되어 멜로디로 읽혔고, 패드가 원래 베이스 높이로 내려왔다
    p = project("lofi_groove")
    alone = run_tool(p, "generate_chords", {}).project.tracks[-1]
    after = run_tool(bass_of(p)[0].project, "generate_chords", {}).project.tracks[-1]
    assert min(n.pitch for n in after.notes) == min(n.pitch for n in alone.notes)


def test_each_song_gets_its_own_genre_rhythm():
    """장르가 같으면 곡이 달라도 베이스 · 반주가 늘 같은 리듬이었다 ([듣기110]). 두 마디를 모두 치고, 같은 곡은 늘 같다"""
    songs = [keys_only().model_copy(update={"id": f"s{i}"}) for i in range(20)]
    for genre in GENRE_COMP:
        feels = [comp_feel(p, genre) for p in songs]
        assert len(set(feels)) >= (1 if genre == "funk" else 4) and feels == [comp_feel(p, genre) for p in songs]
        assert all(any(o < 4 for o, _ in f) and any(o >= 4 for o, _ in f) and all(0 <= o < 8 for o, _ in f) for f in feels)


def test_comp_changes_through_the_phrase_and_answers_the_melody_with_the_bass_along(monkeypatch):
    """두 마디 리듬을 곡 내내 되풀이했더니 "코드만 뚝딱뚝딱 같은 리듬으로 친다" (2026-12-04): 4마디 묶음 3마디에 당겨 치기를 더하고,
    묶음 끝 마디에 멜로디가 길게 끌면 그 빈 곳을 채운다. 멜로디만 있는 곡에서도 반주 · 베이스가 같은 자리."""
    from app.generate.chords import comp_grid

    monkeypatch.setattr("app.generate.chords.FEELS", {})  # 장르마다 첫 리듬으로
    tune = [Note(pitch=72 + i % 3, start=b * 4 + i, duration=1, velocity=90) for b in range(8) if b % 4 != 3 for i in range(4)]
    tune += [Note(pitch=72, start=b * 4, duration=4, velocity=90) for b in (3, 7)]  # 4 · 8마디는 온음표로 끈다
    p = Project(id="tune", tracks=[Track(id="t1", name="Melody", program=73, notes=tune)])
    bars = lambda grid: [tuple(round(h - b * 4, 2) for h, _ in grid if b * 4 <= h < b * 4 + 4) for b in range(8)]  # noqa: E731
    rhythm = bars(comp_grid(p, "pop", 0, 32))
    # 정박 멜로디라도 장르 리듬(팝 1 · 2.5 · 3.5박)은 그대로 — 센박 하나로 바꿨더니 팝 · 로파이 · 트랩 반주가 다 1 · 3박이 됐다
    # ("장르대로 달라야 할 거 아니야", 2026-12-07). 센박 근처에 장르 자리가 없는 반 마디만 센박을 더한다 (트랩 둘째 마디 3박)
    assert rhythm[0] == rhythm[1] == (0, 1.5, 2.5) and 3.5 in rhythm[2] and len(rhythm[3]) > 3 and 1.0 in rhythm[3]
    trap = bars(comp_grid(p, "trap", 0, 32))
    assert trap[0] == (0, 2.5) and trap[1] == (0, 2) and len({rhythm[0], trap[0], bars(comp_grid(p, "lofi", 0, 32))[1]}) == 3
    assert len(set(rhythm[:4])) >= 3
    # 앞 반 마디만 노래해도, 엇박 멜로디여도 장르 리듬 그대로
    half = Project(id="half", tracks=[Track(id="t1", name="Melody", program=73,
                                            notes=[Note(pitch=72, start=b * 4 + i, duration=1) for b in range(4) for i in (0, 1)])])
    assert bars(comp_grid(half, "pop", 0, 16))[0] == (0, 1.5, 2.5)
    swung = Project(id="swung", tracks=[Track(id="t1", name="Melody", program=73,
                                              notes=[Note(pitch=72, start=b * 4 + i + 0.5, duration=0.5) for b in range(4) for i in range(4)])])
    assert bars(comp_grid(swung, "pop", 0, 16))[0] == (0, 1.5, 2.5)
    p = run_tool(p, "generate_bassline", {"genre": "pop"}).project
    assert bars(comp_grid(p, "pop", 0, 32)) == rhythm  # 베이스를 깐 뒤에도 같은 자리


def test_bass_reads_the_genre_of_the_answering_keys(monkeypatch):
    """덜 치고 대답하는 건반(로파이 · 팝 · 트랩)에서도 장르를 읽는다 — 베이스 다른 버전에 장르를 빼먹어도 같은 장르로."""
    from app.generate.bass import _comp_genre

    monkeypatch.setattr("app.generate.chords.FEELS", {})  # 다른 리듬끼리는 두 장르가 같은 자리일 수 있다
    tune = [Note(pitch=72 + (i * 5 + b) % 8, start=b * 4 + i, duration=1) for b in range(16) for i in (0, 1, 2)]
    for genre, tempo in (("lofi", 85), ("pop", 100), ("trap", 140)):
        for version in (1, 2, 3):
            p = Project(id="p", tempo=tempo, tracks=[Track(id="t1", name="Melody", program=73, notes=tune)])
            p = run_tool(p, "generate_chords", {"pattern": "stab", "style": genre, "version": version}).project
            assert _comp_genre(p, 0, 64, 4) == genre, (genre, version)
