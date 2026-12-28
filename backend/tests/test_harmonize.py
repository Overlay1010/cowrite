"""멜로디에 코드 붙이기 (app/harmony/harmonize.py)."""

from app.harmony.harmonize import COLORS, _lean, _suits, harmonize, is_line, loop, needs_harmony, song_chords
from app.harmony.progressions import MOODS, bank
from app.models.project import Note, Project, Track
from app.tools import run_tool


def line(*specs, name="Lead", program=0) -> Track:
    return Track(id=name, name=name, program=program, notes=[Note(pitch=p, start=s, duration=d, velocity=90) for p, s, d in specs])


def song(*tracks: Track) -> Project:
    return Project(id="h", tracks=list(tracks))


def names(p: Project) -> list[str]:
    return [c.name for c in harmonize(p).chords]


def test_simple_melody_gets_primary_chords():
    """C E G | F A C | G B D | C — 마디마다 코드 음을 짚는 멜로디는 I IV V I."""
    tune = line(*[(p, b * 4 + i * 1.0, 1.0) for b, ps in enumerate([(60, 64, 67, 64), (65, 69, 72, 69), (67, 71, 74, 71), (72, 67, 64, 60)])
                  for i, p in enumerate(ps)])
    h = harmonize(song(tune))
    assert h.key.name == "C major" and [c.name for c in h.chords] == ["C", "F", "G", "C"]
    assert [c.roman for c in h.chords] == ["I", "IV", "V", "I"]


def test_minor_riff_stays_in_key():
    """G 단조 멜로디에 조성 밖 코드(E 장조 같은 것)를 붙이지 않는다 — 예전엔 Cymatics Sphinx에 E/G가 붙었다."""
    riff = [(67, 0, 1), (70, 1, 1), (74, 2, 1), (70, 3, 1), (63, 4, 1), (67, 5, 1), (70, 6, 2),
            (72, 8, 1), (75, 9, 1), (79, 10, 1), (75, 11, 1), (74, 12, 1), (67, 13, 1), (70, 14, 2)]
    h = harmonize(song(line(*riff)))
    allowed = {"Gm", "Bb", "Cm", "Dm", "D", "Eb", "F"}
    assert h.key.name == "G minor" and {c.name for c in h.chords} <= allowed
    assert h.chords[0].name == "Gm"


def test_line_detection_ignores_legato_overlap():
    """꾸밈음 · 레가토로 살짝씩 겹치는 멜로디도 한 줄. 같은 순간에 여러 음을 누르는 트랙은 화음."""
    legato = line((67, 0, 0.6), (68, 0.5, 0.3), (67, 0.75, 0.5), (70, 1.0, 1.2), (72, 2.0, 1.0))
    chords = line(*[(p, b * 4.0, 4.0) for b in range(2) for p in (60, 64, 67)], name="Pad", program=89)
    assert is_line(legato) and not is_line(chords)
    assert needs_harmony(song(legato)) and not needs_harmony(song(legato, chords))


def test_same_chords_after_our_bass_is_added():
    """편곡은 베이스를 먼저 깔고 화음을 깐다 — 베이스가 생긴 곡에 다시 붙여도 같은 코드여야 파트끼리 어긋나지 않는다
    (예전엔 베이스가 생긴 뒤 다시 읽어 G 단조 곡 2마디에 G 장조가 깔렸다)."""
    riff = [(67, 0, 1), (70, 1, 1), (74, 2, 1), (70, 3, 1), (63, 4, 1), (67, 5, 1), (70, 6, 2),
            (72, 8, 1), (75, 9, 1), (79, 10, 1), (75, 11, 1), (74, 12, 1), (67, 13, 1), (70, 14, 2)]
    p = song(line(*riff))
    with_bass = run_tool(p, "generate_bassline", {}).project
    assert [(c.start, c.name) for c in song_chords(with_bass).chords] == [(c.start, c.name) for c in harmonize(p).chords]


def test_short_rest_keeps_chord_long_rest_is_no_chord():
    """한 마디보다 짧게 쉬면 앞 코드를 이어 끌고(반주가 반 마디마다 끊기지 않게), 그보다 길면 N.C. (반주 쪽이 앞뒤 진행으로 채움)."""
    tune = line((60, 0, 2), (64, 4, 2), (67, 6, 2), (60, 20, 4))  # 2~4박 쉼(반 마디) · 8~20박 쉼(3마디)
    chords = harmonize(song(tune)).chords
    assert chords[0].start == 0 and chords[0].end >= 4
    assert any(c.root is None and c.start <= 8 and c.end >= 20 for c in chords)


def test_songs_with_harmony_are_read_not_harmonized():
    pad = line(*[(p, b * 4.0, 4.0) for b, ch in enumerate([(60, 64, 67), (57, 60, 64)]) for p in ch], name="Pad", program=89)
    assert [c.name for c in song_chords(song(pad)).chords] == ["C", "Am"]


# 4마디 G 단조 리프를 5~8마디에서 옥타브만 내려 되풀이하는 곡 (Cymatics Sphinx와 같은 꼴, 음은 직접 만든 것)
G, Ab, Bb, D, Eb, F = 67, 68, 70, 74, 75, 65
RIFF = [[G, G, D, Eb, Ab, Bb, G, Ab], [G, F, G, Ab, G, Bb, D, G], [G, Ab, G, G, Bb, Ab, G, G], [G, F, G, Ab, G, Ab, G, G]]


def riff_song(legato: bool = False) -> Project:
    """8분음표 리프. legato면 음마다 다음 음과 살짝 겹치게."""
    notes = [Note(pitch=p - 12 * half, start=(half * 4 + b) * 4 + i * 0.5, duration=0.6 if legato else 0.5, velocity=90)
             for half in (0, 1) for b, bar in enumerate(RIFF) for i, p in enumerate(bar)]
    return song(Track(id="t1", name="Lead", notes=notes))


def test_repeated_phrase_gets_same_chords():
    """옥타브만 바꿔 되풀이하는 4마디에는 같은 코드. 예전엔 이어짐 점수 때문에 Gm Gm Gm Eb / Cm Gm Eb Gm처럼 다르게 붙었다."""
    from app.harmony.harmonize import repeats

    p = riff_song()
    assert repeats(p.tracks[0].notes, 4, 8) == [(4, [0, 4])]
    chords = harmonize(p).chords
    per_bar = [next(c.name for c in chords if c.start <= b * 4 < c.end) for b in range(8)]
    assert per_bar[:4] == per_bar[4:]


def test_legato_melody_counts_as_melody():
    """살짝씩 겹치는 레가토 멜로디도 멜로디 — 예전엔 겹침 비율로 화음 트랙처럼 봐서 반주가 멜로디를 피하지 못했다."""
    from app.harmony.analyze import melody_ids

    p = riff_song(legato=True)
    bass = Track(id="t2", name="Bass", program=33, notes=[Note(pitch=43, start=b * 4.0, duration=4.0, velocity=90) for b in range(8)])
    assert melody_ids(p.model_copy(update={"tracks": [*p.tracks, bass]})) == {"t1"}


def test_legato_riff_keeps_minor_key():
    """레가토로 겹쳐 친 G 단조 리프도 G 단조. 3음 없는 마디(G와 지나가는 Ab만)를 "G"(장3화음)로 이름 붙이고,
    "5"(3음 없음)도 장3화음으로 세어 마지막 코드가 장3화음 I인 G 장조를 골랐다."""
    from app.harmony.analyze import _quality, analyze, family

    assert _quality({0, 1}) == "5" and family("5") is None
    for legato in (False, True):
        key = analyze(riff_song(legato=legato)).key
        assert (key.tonic, key.mode) == (7, "minor")


def test_tune_ending_on_its_tonic_picks_that_key():
    """징글벨 후렴은 B가 가장 많아 음 분포로는 B minor — 노래는 대개 으뜸음으로 끝나서 마지막 음(G)이 으뜸음인 후보 G major로
    (2026-12-04). 나란한조(G minor ↔ Bb major)로는 바꾸지 않는다 — 단조 리프는 3음으로도 끝난다 (test_minor_riff_stays_in_key)."""
    B, D, G, A, C = 71, 74, 67, 69, 72
    bar = lambda *ns: ns  # noqa: E731
    tune = [bar((B, 1), (B, 1), (B, 2)), bar((B, 1), (B, 1), (B, 2)), bar((B, 1), (D, 1), (G, 1.5), (A, 0.5)), bar((B, 4)),
            bar((C, 1), (C, 1), (C, 1.5), (C, 0.5)), bar((C, 1), (B, 1), (B, 1), (B, 0.5), (B, 0.5)), bar((D, 1), (D, 1), (C, 1), (A, 1)),
            bar((G, 4))]
    notes, t = [], 0.0
    for b in tune:
        for pitch, d in b:
            notes.append((pitch, t, d))
            t += d
    h = harmonize(song(line(*notes)))
    assert h.key.name == "G major" and h.chords[0].name == "G" and h.chords[-1].name == "G"


# ---------- 코드 색 고르기 (suggest_chords · choose_chords) ----------


def tune_c() -> Track:
    """C 장조 8마디 — 마디마다 코드 음을 짚는 멜로디 (직접 만든 것)."""
    bars = [(64, 67, 72, 67), (69, 67, 65, 69), (67, 71, 74, 71), (64, 67, 64, 60)] * 2
    return line(*[(p, b * 4 + i * 1.0, 1.0) for b, ps in enumerate(bars) for i, p in enumerate(ps)])


def test_colors_change_only_the_chords():
    """색마다 코드가 다르고(어둡게는 단화음이 더 많다), 조성은 같고, 조성 밖 코드로 시작하거나 끝나지 않는다."""
    p = song(tune_c())
    got = {c: harmonize(p, color=c) for c in COLORS}
    assert {a.key.name for a in got.values()} == {"C major"}
    assert [c.name for c in got["기본"].chords] == names(p)
    minor = {c: sum(x.quality.startswith("m") and x.quality != "maj7" for x in a.chords) / len(a.chords) for c, a in got.items()}
    assert minor["어둡게"] > minor["기본"] >= minor["밝게"]
    for a in got.values():
        assert all(x.function not in ("부속", "차용") for x in (a.chords[0], a.chords[-1]))


def test_wistful_color_goes_four_five_three_six():
    """애틋하게(J-POP): 멜로디가 어느 쪽이든 되면 F – G – Em – Am."""
    p = song(line(*[(n, b * 4 + i * 2.0, 2.0) for b, ns in enumerate([(69, 72), (71, 74), (67, 71), (69, 72)] * 2) for i, n in enumerate(ns)], (72, 32, 4.0)))
    assert [c.name for c in harmonize(p, color="애틋하게").chords][:4] == ["F", "G", "Em", "Am"]


def test_suggest_then_choose_is_followed_by_every_track():
    """고른 코드를 패드 · 베이스 · 반주가 모두 따른다 — 패드를 깐 뒤 코드를 다시 읽어 뒤 트랙이 다른 코드를 치던 것."""
    p = song(tune_c())
    r = run_tool(p, "suggest_chords")
    assert r.project is None and {i["color"] for i in r.data["candidates"]} >= {"기본", "어둡게"}
    chosen = run_tool(p, "choose_chords", {"color": "어둡게"})
    assert chosen.changed_settings and chosen.changed_notes == 0
    want = [(c.start, c.name) for c in harmonize(p, color="어둡게").chords]
    q = run_tool(chosen.project, "arrange", {"parts": [{"role": "bass"}, {"role": "pad"}, {"role": "keys"}]}).project
    assert [(c.start, c.name) for c in song_chords(q).chords] == want
    assert Project.model_validate_json(q.model_dump_json()).chord_plan == q.chord_plan  # 저장했다 열어도


def test_mood_offers_progressions_of_real_songs():
    """분위기를 말하면 그 분위기의 곡에 많은 진행이 나오고(반대 분위기면 후보가 다르다), 고르면 모든 트랙이 그 진행을 친다."""
    p = song(tune_c())
    mode = harmonize(p).key.mode
    first, offered = {}, {}
    for mood in ("잔잔함", "신남"):
        got = run_tool(p, "suggest_chords", {"mood": [mood], "style": "trap"})
        assert got.project is None
        offered[mood] = [c["color"] for c in got.data["candidates"]]
        first[mood] = offered[mood][0]
        assert bank()[first[mood].removeprefix("힙합: ")]["mode"] == mode
    assert offered["잔잔함"] != offered["신남"]
    chosen = run_tool(p, "choose_chords", {"color": first["잔잔함"]}).project
    want = [(c.start, c.name) for c in harmonize(p, color=first["잔잔함"]).chords]
    q = run_tool(chosen, "arrange", {"style": "trap", "parts": [{"role": "drums"}, {"role": "bass"}, {"role": "pad"}, {"role": "arp"}]}).project
    assert q.chord_plan == chosen.chord_plan and [(c.start, c.name) for c in song_chords(q).chords] == want


def test_unknown_color_is_refused():
    import pytest

    from app.tools import ToolError

    for color in ("보라색", "i bVI i Z", "없는장르: i i bVI bVI"):
        with pytest.raises(ToolError):
            run_tool(song(tune_c()), "choose_chords", {"color": color})


def test_every_learned_progression_can_be_laid():
    for name, row in bank().items():
        assert len(loop(name)) == 8 and set(row["moods"]) == set(MOODS)


def test_plan_is_dropped_when_other_chords_are_laid():
    """고른 뒤에 사용자가 말한 다른 진행으로 깔면 깔린 화음을 읽는다."""
    p = run_tool(song(tune_c()), "choose_chords", {"color": "어둡게"}).project
    q = run_tool(p, "generate_chords", {"progression": ["Eb", "Bb", "Ab", "Bb"]}).project
    assert song_chords(q).chords[0].name.startswith("Eb")


def test_choose_chords_refuses_songs_with_harmony():
    import pytest

    from app.tools import ToolError

    pad = line((60, 0, 4), (64, 0, 4), (67, 0, 4), (57, 4, 4), (60, 4, 4), (64, 4, 4), name="Pad", program=89)
    for name, args in (("suggest_chords", {}), ("choose_chords", {"color": "밝게"})):
        with pytest.raises(ToolError) as e:
            run_tool(song(pad), name, args)
        assert e.value.code == "has_harmony"


# ---------- 장르에서 되풀이하는 진행 (2026-12-23) ----------

def _bars(p, color):
    a = harmonize(p, color=color)
    return [next(c.name for c in a.chords if c.start <= b * 4 < c.end) for b in range(p.bar_count)]


def test_genre_color_lays_that_genres_loop():
    """장르를 안 보고 골라 펑크에 Dm11 | Faug | C9가 깔리고 재즈에 ii–V–I가 없었다."""
    jazz = [(74, 0, 1), (70, 1, 1), (67, 2, 1), (74, 3, 1), (76, 4, 1), (70, 5, 1), (67, 6, 1), (64, 7, 1), (69, 8, 3), (72, 11, 1), (69, 12, 4)]
    assert _bars(song(line(*jazz)), "재즈")[:3] == ["Gm7", "C7", "Fmaj7"]
    riff = [(64, 0, .5), (67, .75, .25), (69, 1, .5), (71, 1.75, 1), (69, 4.5, .5), (71, 5, 1), (64, 6, 1),
            (64, 8, .5), (67, 8.75, .25), (73, 9.75, 1), (71, 12.5, .5), (69, 13, 1), (64, 14, 2)]
    assert set(_bars(song(line(*riff)), "펑크")) <= {"Em7", "A7"}


def test_genre_loop_gives_way_when_the_melody_rubs():
    """틀보다 멜로디가 먼저: 코드 음 반음 위를 길게 끌면 그 마디는 다른 코드."""
    tune = [(69, 0, 4), (71, 4, 4), (67, 8, 4), (69, 12, 4), (69, 16, 4), (71, 20, 4), (72, 24, 4), (72, 28, 4)]
    a = harmonize(song(line(*tune)), color="J-POP")
    from app.harmony.reharm import rubs
    assert not [c.name for c in a.chords for p, s, d in tune if c.root is not None and s < c.end and s + d > c.start and rubs(p % 12, c.root, c.quality)]


def test_genre_key_holds_every_melody_note():
    """3음으로 끝나는 F장조를 A단조로 읽어 Bb 멜로디 밑에 G7을 깔았다."""
    tune = [(69, .5, .5), (72, 1, 1), (72, 2, 1.5), (65, 4, 1), (69, 5, 2.5), (74, 8, 1), (70, 9, 1), (67, 10, 1.5), (70, 12, 1), (69, 13, .5), (67, 13.5, 2),
            (69, 16, 1), (72, 17, 2), (65, 20, 1), (69, 21, 2.5), (74, 24, 1), (70, 25, 1), (67, 26, 1.5), (69, 28, 3)]
    a = harmonize(song(line(*tune)), color="소울")
    assert a.key.name == "F major" and "G7" not in [c.name for c in a.chords]


def _sung(bars: list[list[tuple[int, float, float]]], first: int = 0) -> Project:
    """마디마다 (음, 자리, 길이). 사람이 부른 것처럼 0.01박 늦다"""
    return Project(id="s", tracks=[Track(id="t1", name="Melody", notes=[
        Note(pitch=p, start=(first + b) * 4 + s + 0.01, duration=d, velocity=90) for b, bar in enumerate(bars) for p, s, d in bar])])


def _jpop(p: Project) -> list[str]:
    chords = harmonize(p, color="J-POP").chords
    return [next(c.name for c in chords if c.start <= b * 4 + 1e-6 < c.end) for b in range(p.bar_count)]


def test_jpop_loop_starts_where_the_melody_starts():
    """인트로 네 마디 뒤 벌스에서 여덟 마디 틀(I V vi iii IV I IV V)이 시작한다. 1 · 9마디에서만 시작한다고 봐서 틀이 밀렸다
    ("앱이 새로짠건 멜로디랑 안맞아", [듣기84] 2026-12-23)."""
    verse = [[(r, 0, 1.9), (r + t, 2, 1.9)] for r, t in ((60, 4), (67, 4), (69, 3), (64, 3), (65, 4), (60, 4), (65, 4), (67, 4))]
    for first in (0, 4):
        assert _jpop(_sung([*verse, [(72, 0, 3.9)]], first))[first:first + 8] == ["C", "G", "Am", "Em", "F", "C", "F", "G"]


def test_jpop_chord_gives_way_to_a_long_note():
    """길게 부르는 음이 진행의 코드에 없으면 그 마디는 멜로디를 따른다. 반 박 당겨 이어 부르는 음은 다음 코드의 음."""
    long_b = [[(69, 0, 1.9), (65, 2, 1.9)], [(71, 0, 1.9), (67, 2, 1.9)], [(71, 0, 3.9)], [(72, 0, 1.9), (69, 2, 1.9)], [(72, 0, 3.9)]]
    assert _jpop(_sung(long_b))[2] in ("Em", "E", "G")
    pulled = [[(69, 0, 1.9), (65, 2, 1.4), (67, 3.5, 2.4)], [(71, 2, 1.9)], [(67, 0, 1.9), (71, 2, 1.9)], [(72, 0, 1.9), (69, 2, 1.9)], [(72, 0, 3.9)]]
    assert _jpop(_sung(pulled))[:4] == ["F", "G", "Em", "Am"]


def test_jpop_second_chorus_keeps_its_own_third():
    """거의 같은 되풀이에서 솔만 솔#으로 바꿔 부르면 그 마디는 Em이 아니라 E."""
    chorus = lambda g: [[(69, 0, 1.4), (72, 2, 1.9)], [(71, 0, 1.4), (74, 2, 1.9)], [(71, 0, 1.9), (g, 2, .5), (71, 2.5, .5), (76, 3, .9)],  # noqa: E731
                        [(72, 0, 1.4), (69, 2, 1.9)]]
    names = _jpop(_sung([*chorus(67), *chorus(68), [(72, 0, 3.9)]]))
    assert names[2] == "Em" and names[6] == "E"


def test_jpop_loop_starts_at_bar_one_when_its_first_half_rests():
    """1마디 앞쪽만 쉬고 들어오는 노래는 못갖춘마디가 아니다 — 진행을 2마디로 미루지 않는다."""
    verse = [[(r, 0, 1.9), (r + t, 2, 1.9)] for r, t in ((60, 4), (67, 4), (69, 3), (64, 3), (65, 4), (60, 4), (65, 4), (67, 4))]
    verse[0] = verse[0][1:]
    chords = harmonize(_sung([*verse, [(72, 0, 3.9)]]), color="J-POP").chords
    assert [next(c.name for c in chords if c.start <= b * 4 + 2 < c.end) for b in range(8)] == ["C", "G", "Am", "Em", "F", "C", "F", "G"]


def test_other_genres_fit_the_melody_before_repeating():
    """J-POP이 아닌 장르는 앞에서부터 멜로디에 가장 맞는 진행을 고른다. 되풀이하려고 첫 여덟 마디를 덜 맞는 진행으로 바꾸지 않는다 (2026-12-23)."""
    a, b = ((0, ""),) * 8, ((5, ""),) * 8
    def picked(free):
        em = [[1.0, 0.9]] * 16 + [[0.0, 1.0]] * 16
        em = [list(x) for x in em]
        before = [list(x) for x in em]
        _lean(em, [(0, ""), (5, "")], (a, b), None, [[True, True]] * 32, free)
        return [0 if em[u][0] > before[u][0] else 1 for u in (0, 31)]
    assert picked(False) == [0, 1]


def test_genre_loop_gives_way_to_long_notes():
    """길게 부르는 음이 그 장르 진행의 코드에 없으면 그 자리는 진행을 밀지 않는다. 7화음 장르는 7음도 코드 음으로 본다."""
    beat = lambda p: [(Note(pitch=p, start=0, duration=2), 2.0)]  # noqa: E731
    assert not _suits(beat(69), 0, 0, (0, 4, 7)) and _suits(beat(67), 0, 0, (0, 4, 7))
    assert _suits(beat(70), 0, 0, (0, 4, 7, 10))
    assert _suits([(Note(pitch=69, start=0, duration=.5), .5)], 0, 0, (0, 4, 7))  # 지나가는 8분음표


def test_a_sung_note_outside_the_key_picks_the_key_that_has_it():
    """G장조 팝 벌스(파# 한 번)를 음 분포만으로 A단조로 읽어 F 코드를 깔았다 (2026-12-23)"""
    line = [(.5, 62), (.75, 67), (1.25, 67), (1.5, 69), (2, 71), (2.5, 69), (2.75, 67), (4.5, 64), (4.75, 67), (5.25, 69), (5.5, 67), (12.5, 66), (12.75, 69), (13.25, 71), (13.5, 69)]
    p = Project(id="g", tracks=[Track(id="t1", name="Melody", program=81, notes=[Note(pitch=x, start=s, duration=1.5 if s in (5.5, 13.5) else .5) for s, x in line])])
    h = harmonize(p)
    assert h.key.name == "G major" and not any(c.root == 5 for c in h.chords)
