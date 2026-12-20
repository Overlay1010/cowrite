"""멜로디에 코드 붙이기 (app/harmony/harmonize.py)."""

from app.harmony.harmonize import harmonize, is_line, needs_harmony, song_chords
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
    got = {c: harmonize(p, color=c) for c in ("기본", "어둡게", "밝게", "세련되게")}
    assert {a.key.name for a in got.values()} == {"C major"}
    assert [c.name for c in got["기본"].chords] == names(p)
    minor = {c: sum(x.quality.startswith("m") and x.quality != "maj7" for x in a.chords) / len(a.chords) for c, a in got.items()}
    assert minor["어둡게"] > minor["기본"] >= minor["밝게"]
    for a in got.values():
        assert all(x.function not in ("부속", "차용") for x in (a.chords[0], a.chords[-1]))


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
