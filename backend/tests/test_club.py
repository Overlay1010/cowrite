"""하우스 · 드릴 · 레게톤 · 아프로비츠 밴드 (app/generate/club.py): "병렬로 진행할순없나??" (2026-12-28)."""

import pytest

from app.generate import riff
from app.generate.chords import place
from app.generate.extras import EXTRAS
from app.generate.hands import _pedal
from app.generate.jpop import _Band
from app.generate.sheet import CLAP, KICK, RIM, SNARE
from app.harmony.harmonize import GENRE_LOOPS
from app.models.project import Note, Track
from app.tools import run_tool
from app.tools.arrange import _dusky, face_of
from app.tools.samples import Pick, SampleInfo, Tone, library
from tests.test_vary import BAND, by, song

BONES = {  # 드럼 음 → 두 마디의 칸. 곡이 달라져도 그 장르로 들리게 하는 자리
    "house": {KICK: ({0, 4, 8, 12},) * 2, CLAP: ({4, 12},) * 2},
    "drill": {CLAP: ({8}, {12})},
    "reggaeton": {KICK: ({0, 4, 8, 12},) * 2, SNARE: ({3, 6, 11, 14},) * 2},
    "afrobeats": {RIM: ({0, 3, 6, 10, 12},) * 2},
    # 갈래 (app/generate/kinds.py)
    **{k: {KICK: ({0, 4, 8, 12},) * 2, CLAP: ({4, 12},) * 2} for k in ("deephouse", "techhouse", "synthpop")},
    "amapiano": {KICK: ({0, 4, 8, 12},) * 2},
    "ballad": {}, "acoustic": {CLAP: ({4, 12},) * 2}, "neosoul": {},
    **{k: {CLAP: ({8},) * 2} for k in ("traprock", "kpop_hiphop")}, "trapsoul": {},
}
HALF = {"drill", "traprock", "kpop_hiphop", "trapsoul"}
COLOR = {"하우스", "드릴", "레게톤", "아프로비츠", "힙합", "R&B", "팝", *GENRE_LOOPS}


def hits(project, pitch, bar):
    return {s % 16 for t in project.tracks if t.is_drum for n in t.notes if n.pitch == pitch and (s := round(n.start * 4 - .1)) // 16 == bar}


@pytest.mark.parametrize("style", BONES)
def test_every_song_keeps_the_beat_of_its_genre(style):
    for k in range(6):
        base = song(142) if style in HALF else song()
        r = run_tool(base.model_copy(update={"id": f"c{k}"}), "arrange", {"style": style, "parts": BAND})
        p = r.project
        assert "Main Loop" in by(p) and p.band.style == style and ("Pad" in by(p) if style != "drill" else {"Dark Keys", "Strum Guitar"} & by(p).keys() or riff.VOICES[face_of(p.band)].hands)  # 두 손 피아노는 화음까지 친다
        last = p.bar_count // 8 * 8 - 8  # 필인이 없는 묶음의 앞 두 마디
        for pitch, bars in BONES[style].items():
            assert tuple(hits(p, pitch, last + b) for b in (0, 1)) == bars, (k, pitch)
        assert p.chord_plan.color.partition(":")[0] in COLOR  # 공용 색으로 떨어지지 않는다


def test_new_genres_turn_every_bar():
    for name in ("하우스", "레게톤", "아프로비츠"):
        assert all(len(text.split()) == 4 for texts in GENRE_LOOPS[name].values() for text in texts)


@pytest.mark.parametrize("chords", [None, ["Cm", "Ab", "Eb", "Bb"]])
def test_drill_is_drill_over_any_chords(chords):
    """"드릴은 좀더 어둡고 공격적인 음악이야" (2026-12-29): 가락에 반음이 있고, 808이 겹쳐 놓은 음으로 미끄러진다.
    "밝은코드여도 좀 uk스럽게": 코드를 밝게 말해도 드럼 · 808은 그대로"""
    turns = 0
    for k in range(6):
        p = run_tool(song(142).model_copy(update={"id": f"d{k}"}), "arrange", {"style": "drill", "parts": BAND, **({"progression": chords} if chords else {})}).project
        loop = [n.pitch for n in by(p)["Main Loop"].notes]
        assert [hits(p, CLAP, b) for b in (0, 1)] == [{8}, {12}]
        turns += any(abs(a - b) == 1 for a, b in zip(loop, loop[1:]))
        low = by(p)["808"].notes
        assert sum(b.start < a.start + a.duration - .04 and a.pitch != b.pitch for a, b in zip(low, low[1:])) >= p.bar_count / 2
    assert turns >= 4  # 사람의 드릴 가락도 넷에 하나는 반음이 거의 없다


def test_drill_has_string_loops_gunshots_and_a_lead_bass():
    """"드릴에는 스트링루프 총소리 이런게많이들어가고 808이랑 리드베이스같이나오는것도 많으니까" (2026-12-29)"""
    strings = guns = leads = 0
    for k in range(12):
        p = run_tool(song(142).model_copy(update={"id": f"g{k}"}), "arrange", {"style": "drill", "parts": BAND}).project
        t = by(p)
        strings += t["Main Loop"].program in (40, 45, 48)
        guns += "Gunshot" in t
        if lead := t.get("Lead Bass"):  # 808과 같은 자리에서 한 옥타브 위
            leads += 1
            assert [(round(n.start * 4), n.pitch - 12) for n in lead.notes] == [(round(n.start * 4), n.pitch) for n in t["808"].notes]
    assert strings >= 6 and 6 <= guns < 12 and 6 <= leads < 12, (strings, guns, leads)


def test_a_ringing_gunshot_does_not_make_the_song_longer():
    """총소리의 울림이 곡 끝을 넘어 8마디가 9마디로 세어지고, 이은 구간이 한 마디씩 밀렸다 (드릴 16곡 중 5곡, 2026-12-30)"""
    gun = SampleInfo(id="gun", name="Gunshot", kind="other", length=2.0, brightness=.5)
    rang = 0
    for k in range(12):
        p = song(142).model_copy(update={"id": f"g{k}"})
        with library([gun]):
            q = run_tool(p, "arrange", {"style": "drill", "parts": BAND}).project
        rang += "Gunshot" in by(q) and by(q)["Gunshot"].sample is not None
        assert q.bar_count == p.bar_count
    assert rang >= 6


def test_slow_trap_rock_strums_still_fit():
    """느린 곡에서 짧은 자리를 훑으면 음 길이가 0보다 작아져 편곡이 멈췄다 (100 BPM 16곡 중 3곡, 2026-12-30)"""
    for k in range(12):
        run_tool(song(100).model_copy(update={"id": f"s{k}"}), "arrange", {"style": "traprock", "parts": BAND})


def test_more_instruments_from_start_to_end():
    """더하는 악기는 곡마다 다르고 처음부터 끝까지 친다. 파트를 집어 말하면 더하지 않는다 (2026-12-29)"""
    picks = set()
    for k in range(6):
        p = run_tool(song().model_copy(update={"id": f"m{k}"}), "arrange", {"style": "reggaeton", "parts": BAND}).project
        mine = [by(p)[x.name] for group in EXTRAS["reggaeton"] for x in group if x.name in by(p)]
        assert mine
        assert all(t.notes[0].start < 8 and t.notes[-1].start > p.bar_count * 4 - 20 for t in mine)
        picks.add(frozenset(t.name for t in mine))
    assert len(picks) >= 4
    p = run_tool(song(), "arrange", {"style": "reggaeton", "parts": BAND[:2], "picked": True}).project
    assert not {x.name for group in EXTRAS["reggaeton"] for x in group} & by(p).keys()


def test_loop_does_not_ring_into_a_chord_it_rubs():
    """메인 루프의 솔이 다음 마디의 내림라장조 코드까지 울려 반음으로 부딪혔다 (2026-12-28)"""
    p = run_tool(song(), "arrange", {"style": "trap", "parts": BAND, "progression": ["Cm", "Ab"], "bars_per_chord": 1}).project
    loop = by(p)["Main Loop"].notes
    chords = p.band.chords
    for n in loop:
        for start, end, _ in chords:
            if n.start < start - .25 and n.start + n.duration > start + .1:  # 넘어간 음
                after = next(c for c in chords if c[0] == start)
                root = {"Cm": 0, "Ab": 8}.get(after[2])
                if root is not None:
                    tones = {root, root + (3 if after[2] == "Cm" else 4), root + 7}
                    assert not any((n.pitch - t) % 12 in (1, 11) for t in tones), (n, after)
    assert riff.VOICES["drill"].half


def test_drill_tune_starts_on_the_one_and_stays_on_the_beat():
    """"멜로디가 드릴답지 않은거같은데" (2026-12-29): 사람이 만든 드릴 가락 27개는 모두 마디 첫 박에서 시작하고 엇박(16분 세 칸 간격)이 거의 없다"""
    tunes = set()
    for k in range(10):
        p = run_tool(song(142).model_copy(update={"id": f"m{k}"}), "arrange", {"style": "drill", "parts": BAND}).project
        assert p.band
        starts = sorted({at for at, _, _ in p.band.riff})
        assert {0, 32} <= set(starts) and 3 not in {b - a for a, b in zip(starts, starts[1:])}
        assert len({n % 12 for _, _, n in p.band.riff}) <= 6 and len(starts) <= 36
        tunes.add(tuple(p.band.riff))
    assert len(tunes) == 10


def test_sound_effects_are_not_notes():
    """총소리의 음 번호를 음정으로 세어 "반음으로 부딪히는 음이 48박"이라며 건반 음을 지웠다 (2026-12-29)"""
    p = song(142)
    gun = p.tracks[0].model_copy(update={"program": 127})
    assert p.tracks[0].tonal and not gun.tonal


def test_drill_tune_sounds_are_dark_where_they_are_played():
    """"멜로디 악기가 너무 밝은 톤이야" (2026-12-29): 녹음된 높이가 아니라 치는 높이에서 어두운 샘플. 높이 칠수록 밝아진다"""
    def sound(name: str, root: int, hz: float) -> SampleInfo:
        return SampleInfo(id=name, name=name, kind="lead", root=root, length=2, brightness=.5, tone=Tone(attack=.01, decay=1, hz=hz, noise=.1, motion=0, width=-20))
    track = Track(id="t", name="Main Loop", program=48, notes=[Note(pitch=72, start=0, duration=2, velocity=90)])
    seek = lambda pool, like: [Pick(sample=s, score=50, reason="") for s in pool if s.name != "못 쓰는 것"]  # noqa: E731
    dark, bright, broken = sound("어두운 것", 60, 350), sound("밝은 것", 60, 500), sound("못 쓰는 것", 60, 300)
    names = lambda *options: [p.sample.name for p in _dusky(track, list(options), seek)]  # noqa: E731
    assert names(([bright, dark], "48")) == ["어두운 것"]  # 350Hz는 한 옥타브 위에서 700, 500Hz는 1000
    assert names(([bright, broken], "40"), ([dark], "48")) == ["어두운 것"]  # 닮은 어두운 소리가 없으면 다음 악기에서
    assert names(([bright], "40"), ([broken], "48")) == ["밝은 것"]  # 어디에도 없으면 기본 악기 대신 가장 어두운 것


def _tunes(p) -> set[str]:
    return {t.name for t in p.tracks if t.tonal} - {"Melody", "808", "Bass", "Lead Bass"}


@pytest.mark.parametrize("style", ["drill", "trap", "afrobeats"])
def test_instruments_are_added_and_left_out_to_fit_the_song(style):
    """"악기 더하고 뺴고도 곡에 맞게 해야지" (2026-12-29): 멜로디가 바쁜 곡은 적게, 빈 곡은 많게. 신나면 더, 잔잔하면 덜"""
    base = song(142) if style == "drill" else song()
    tune = base.tracks[0]
    end = base.bar_count * 4
    sparse = tune.model_copy(update={"notes": [n for n in tune.notes if n.start % 16 < 1]})
    busy = tune.model_copy(update={"notes": [Note(pitch=tune.notes[0].pitch, start=k / 2, duration=.4, velocity=90) for k in range(end * 2)]})

    def count(melody, **more):
        got = [_tunes(run_tool(base.model_copy(update={"id": f"t{k}", "tracks": [melody]}), "arrange", {"style": style, "parts": BAND, **more}).project) for k in range(5)]
        return sum(map(len, got)), len({frozenset(x) for x in got})
    few, many = count(busy)[0], count(sparse)
    assert few + 5 <= many[0] and many[1] >= 3  # 다섯 곡에서 악기 다섯 개 넘게 차이, 곡마다 다른 조합
    assert count(tune, mood=["잔잔함"])[0] < count(tune, mood=["신남"])[0]


def test_left_out_instruments_do_not_come_back():
    for k in range(2):
        p = run_tool(song(142).model_copy(update={"id": f"t{k}"}), "arrange", {"style": "drill", "parts": BAND}).project
        longer = run_tool(p, "add_sections", {"sections": ["second"], "style": "drill", "verse_end": 8}).project
        assert longer.bar_count > p.bar_count and {t for t in _tunes(longer) if "Loop ·" not in t} - {"Swell", "Riser", "Impact"} == _tunes(p)  # 구간을 넘기는 효과음
    said = [{**x, "program": 89} if x["role"] == "pad" else x for x in BAND]
    assert "Pad" in by(run_tool(song(142), "arrange", {"style": "drill", "parts": said}).project)  # 악기를 말한 파트는 빼지 않는다


def test_trap_rock_is_rock_over_trap_drums():
    """"드럼은 트랩드럼으로하고 반주는 록으로하고" (2026-12-29): 좌우 디스토션 기타가 근음 · 5음만, 샘플 말고 녹음된 기타로. 킥마다 808"""
    t = by(run_tool(song(142), "arrange", {"style": "traprock", "parts": BAND}).project)
    left, right = t["Dist Guitar L"], t["Dist Guitar R"]
    assert (left.program, right.program, left.sample, right.sample) == (30, 29, None, None) and left.pan < 0 < right.pan
    assert {round(n.start * 4) for n in left.notes} == {round(n.start * 4 - .05) for n in right.notes}
    for n, m in zip(left.notes, left.notes[1:]):
        assert abs(n.start - m.start) > .1 or abs(n.pitch - m.pitch) in (5, 7)
    assert {round(n.start * 4) for n in t["Kick"].notes} <= {round(n.start * 4) for n in t["808"].notes}


def test_amapiano_bass_is_the_log_drum():
    b = by(run_tool(song(), "arrange", {"style": "amapiano", "parts": BAND}).project)["Log Bass"]
    assert b.sample.id == "builtin:log"


def test_short_grace_notes_do_not_ring_into_the_chord():
    """발라드 · 네오소울: 짧아서 스치게 둔 음까지 두 박을 울려 코드와 부딪혔다 (2026-12-29)"""
    z = _Band(song(), place(["Db"], 0, 16, 16), ["verse"] * 4)
    note = lambda p, t: Note(pitch=p, start=t, duration=.25, velocity=90)  # noqa: E731
    out = _pedal([note(78, 0), note(77, 4)], z)
    assert out[0].duration <= .75 and out[1].duration >= 1.5
