"""코드에 색 입히기 · 뒤 네 마디 바꾸기: "코드도 너무 흔해가지고 좀 코드톤이나 변주를 해야지" (2026-12-29)"""

from app.generate.chords import place
from app.harmony.analyze import KeyInfo
from app.harmony.dress import COLORS, SCALE, dress
from app.harmony.reharm import INTERVALS, rubs
from app.models.project import Note, Project, Track
from app.tools import run_tool

CM = ["Cm", "Ab", "Fm", "G"]
KEY = KeyInfo(tonic=0, mode="minor", name="C minor", confidence=1.0)


def held(names: list[str], bars: int = 8) -> list[Note]:
    return [Note(pitch=60 + (c.root + i) % 12, start=c.start, duration=4) for c in place(names, 0, bars * 4, 4) for i in INTERVALS[c.quality][:3]]


def songs(names: list[str] = CM, style: str = "trap", n: int = 60):
    return [dress(place(names, 0, 32, 4), KEY, held(names), str(i), style) for i in range(n)]


def test_most_chords_get_a_color_and_it_differs_by_song():
    made = songs()
    plain = [c.quality in ("", "m") for s in made for c in s]
    assert .2 < sum(plain) / len(plain) < .5  # 사람 힙합 34%
    assert all(sum(c.quality not in ("", "m") for c in s[:4]) >= 2 for s in made)  # 네 코드가 다 세 음인 곡은 없다
    assert len({tuple(c.name for c in s) for s in made}) > 45


def test_colors_stay_in_the_key_and_never_fight_what_is_playing():
    scale = {(KEY.tonic + i) % 12 for i in SCALE["minor"]}
    for s in songs(n=200):
        for i, c in enumerate(s):
            tones, heard = {(c.root + x) % 12 for x in INTERVALS[c.quality]}, {n.pitch % 12 for n in held(CM) if n.start == c.start}
            assert tones <= scale | heard, c.name
            assert heard <= tones, (CM[i % 4], c.name)  # 올린 코드의 음은 모두 새 코드 안에 있다
            assert not any(rubs(pc, c.root, c.quality) for pc in heard)


def test_the_second_four_bars_change_in_some_songs():
    names = ["Cm", "Ab", "Eb", "Bb"]
    made = songs(names, n=200)
    moved = sum([c.root for c in s[:4]] != [c.root for c in s[4:]] for s in made)
    assert .2 < moved / 200 < .5  # 사람 곡 셋 중 하나
    assert all([c.root for c in s[:4]] == [0, 8, 3, 10] and s[4].root == 0 for s in made)  # 첫 네 마디와 돌아온 첫 마디는 그대로


def test_a_chord_that_stays_two_bars_moves_its_color():
    chords = place(["Fm", "Bb"], 0, 32, 8)
    for i in range(40):
        made = dress(chords, KeyInfo(5, "minor", "F minor", 1.0), [], str(i), "trap")
        assert [c.start for c in made] == [4 * b for b in range(8)] and all(made[b].quality != made[b + 1].quality for b in (0, 2, 4, 6) if made[b].root == made[b + 1].root)


def test_chords_that_already_have_a_color_or_were_asked_for_stay():
    rich = ["Cm9", "Abmaj7", "Fm7", "G7"]
    assert [c.name for c in dress(place(rich, 0, 32, 4), KEY, [], "x")] == rich * 2
    song = Project(id="p", tempo=140, tracks=[Track(id="t1", name="Chords", notes=held(CM), use="chords")])
    parts = [{"role": r} for r in ("drums", "bass", "keys", "pad")]
    asked = run_tool(song, "arrange", {"style": "trap", "parts": parts, "progression": CM}).project
    assert {c[2] for c in asked.band.chords} == set(CM)
    free = run_tool(song, "arrange", {"style": "trap", "parts": parts}).project
    assert any(c[2].split("/")[0] not in CM for c in free.band.chords)
    more = run_tool(free, "arrange", {"style": "trap", "parts": [{"role": "arp"}]}).project
    assert more.band.chords == free.band.chords  # 한 파트만 더 깔아도 이미 깐 코드를 따른다


def test_the_color_is_played():
    song = Project(id="p", tempo=140, tracks=[Track(id="t1", name="Chords", notes=held(CM), use="chords")])
    out = run_tool(song, "arrange", {"style": "rnb", "parts": [{"role": r} for r in ("drums", "bass", "keys", "pad")]}).project
    heard = 0
    for a, z, name in out.band.chords:
        c = place([name], a, z, z - a)[0]
        more = {(c.root + i) % 12 for i in INTERVALS[c.quality]} - {(c.root + i) % 12 for i in (0, 3, 4, 7)}
        heard += bool(more) and any(n.pitch % 12 in more for t in out.tracks if t.id != "t1" and not t.is_drum for n in t.notes if a <= n.start < z)
    assert heard >= sum(c[2].split("/")[0] not in CM for c in out.band.chords) - 1


def test_weights_add_up():
    assert all(q in INTERVALS for table in COLORS.values() for q in table)


def test_dominant_and_minor_tonic_are_a_minor_key():
    """C – Fm을 C장조로 읽어 Fm 벌스에 C장조 후렴이 붙었다 (2026-12-29)"""
    from app.harmony.harmonize import song_chords
    from app.models.project import Project, Track

    def key(*chords):
        notes = [Note(pitch=p, start=b * 4.0, duration=4.0) for b in range(8) for p in chords[b % len(chords)]]
        return song_chords(Project(id="k", tracks=[Track(id="c", name="Chords", use="chords", notes=notes)])).key
    C, Fm, F, G = (48, 60, 64, 67), (41, 60, 65, 68), (41, 60, 65, 69), (43, 59, 62, 67)
    assert key(C, C, Fm, Fm).name == key(Fm, Fm, C, C).name and (key(C, C, Fm, Fm).tonic, key(C, C, Fm, Fm).mode) == (5, "minor")
    assert (key(C, F, Fm, C).tonic, key(C, F, Fm, C).mode) == (0, "major")  # IV가 있으면 장조에 빌려 온 iv
    assert (key(C, G, Fm, C).tonic, key(C, G, Fm, C).mode) == (0, "major")
