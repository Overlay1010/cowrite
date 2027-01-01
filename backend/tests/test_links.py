"""구간이 바뀔 때: 효과음 · 멈춤 · 심벌이 곡마다 자리마다 다르고, 메인 루프도 다른 멜로디로 (2026-12-29 "송폼바꿀때 fx들어가는게 다똑같고 멜로딘지 메인루픈지 계속 똑같이 반복되네")."""

import pytest

from app.generate import scenes
from app.generate.chords import parse_chord, place
from app.generate.extras import PICKED
from app.generate.links import link
from app.generate.moods import other_loop
from app.harmony import ChordSpan
from app.harmony.analyze import KeyInfo
from app.harmony.dress import dress
from app.harmony.harmonize import song_chords
from app.harmony.voicing import apply_progression
from app.models.phrase import Phrase
from app.models.project import Note, Project, Track
from app.tools import form, run_tool, samples
from app.tools.base import ToolError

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
    assert set().union(*into) == {"crash", "toms", "rise", "swell", "hit"} and .4 < sum("crash" in w for w in into) / len(into) < .8
    assert len(set(into)) >= 20  # 정해 둔 조합에서 뽑지 않는다: "응 너무 규칙적이라서" (2026-12-30)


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
        monkeypatch.setattr(form, "link", lambda *_, fx=fx: frozenset({fx}))
        with samples.library([]):
            q = run_tool(song(), "add_sections", {"sections": ["pre", "chorus"], "style": "kpop"}).project
        t = next(t for t in q.tracks if t.name == name)
        assert [round(n.start + n.duration * ends, 2) for n in t.notes] == [32, 48] and t.sample.id.startswith("builtin:")


def test_every_turn_of_a_long_song_is_marked_in_another_way():
    """2절은 1절 드럼을 베껴 심벌이 늘 같거나 없었다: "송폼 바뀔때 변화가 크래쉬나 fx같은게있아도좋을거같아" (2026-12-30)"""
    plain, repeated = 0, 0
    for i in range(6):
        q = run_tool(song(i), "add_sections", {"sections": ["pre", "chorus", "second", "bridge", "outro"], "style": "kpop"}).project
        fx = [t for t in q.tracks if t.name in ("Drum FX", *form.FX_TRACKS.values())]
        def at(p, q=q, fx=fx):
            e = (p.start - 1) * 4
            hits = frozenset((t.name, n.pitch) for t in fx if t.is_drum for n in t.notes if e - 4 <= n.start < e + .05)
            long = frozenset((t.name, 0) for t in fx if not t.is_drum for n in t.notes if abs(n.start - e) < .1 or abs(n.start + n.duration - e) < .1)
            still = not any(e - 1.9 < n.start < e - .05 for t in q.tracks if t.is_drum for n in t.notes)
            return hits | long | ({("stop", 0)} if still else set())
        ways = [at(p) for p in q.form[1:]]
        plain += sum(not w for w in ways)
        turns = [at(p) for p in q.form if p.kind == "chorus"]
        repeated += sum(a == b for a, b in zip(turns, turns[1:]))
        assert all(n.velocity >= 100 for t in fx if t.name == "Drum FX" for n in t.notes if n.pitch == 49 and any(n.start == (p.start - 1) * 4 for p in q.form))
    assert plain <= 9 and repeated <= 1  # 여섯 곡 서른여섯 자리쯤 가운데


def test_drums_told_to_rest_stay_out():
    q = run_tool(song(1), "add_sections", {"sections": ["pre", "chorus", "second"], "style": "kpop", "beat": {"verse2": "rest"}}).project
    second = next(p for p in q.form[1:] if p.kind == "verse")
    a = (second.start - 1) * 4
    assert not [n for t in q.tracks if t.is_drum for n in t.notes if a - .05 <= n.start < a + 8]


def test_llm_mixes_each_turn():
    """넘기는 소리도 LLM이 자리마다 섞는다: "이것도 규칙으로한거야?" (2026-12-30)"""
    plan = [["crash", "toms"], [], ["rise", "crash"], ["hit"], ["toms"], ["crash", "toms", "hit"], [], ["stop", "hit"], ["crash"]]
    for i in range(3):
        laid = run_tool(song(i), "add_sections", {"sections": ["intro", "pre", "chorus", "second", "bridge", "outro"], "style": "kpop"})
        rows = laid.data["joints"]
        assert [r["bar"] for r in rows] == [p.start for p in laid.project.form[1:]] and "shape_sections" in laid.data["next"]
        assert [r["to"] for r in rows] == ["벌스", "프리코러스", "후렴", "2절 벌스", "2절 프리코러스", "2절 후렴", "브리지", "마지막 후렴", "아웃트로"]
        q = laid.project
        for _ in range(2):  # 다시 골라도 겹치지 않는다
            r = run_tool(q, "shape_sections", {"scenes": [], "joints": [{"bar": row["bar"], "sounds": said} for row, said in zip(rows, plan)]})
            q = r.project
        for row, said in zip(rows, plan):
            e = (row["bar"] - 1) * 4
            drum = [n for t in q.tracks if t.name == "Drum FX" for n in t.notes]
            on = {
                "crash": sum(n.pitch == 49 and abs(n.start - e) < .05 for n in drum), "toms": any(n.pitch in (43, 45, 47, 48) and e - 4 <= n.start < e for n in drum),
                "rise": sum(abs(n.start + n.duration - e) < .1 for t in q.tracks if t.name == "Riser" for n in t.notes), "hit": sum(abs(n.start - e) < .1 for t in q.tracks if t.name == "Impact" for n in t.notes),
                "swell": sum(abs(n.start + n.duration - e) < .1 for t in q.tracks if t.name == "Swell" for n in t.notes)}
            assert {w for w, x in on.items() if x} == set(said) - {"stop"} and max(on.values()) <= 1, (i, row, on)
            if "stop" in said:
                assert not any(e - 1.9 < n.start < e - .05 for t in q.tracks if t.is_drum for n in t.notes)
        assert "두 박 멈췄다 + 쿵" in r.summary and "소리 없이" in r.summary


def test_one_turn_changes_and_the_rest_stays():
    laid = run_tool(song(2), "add_sections", {"sections": ["pre", "chorus", "second"], "style": "kpop"}).project
    bar = laid.form[-1].start
    q = run_tool(laid, "shape_sections", {"scenes": [], "joints": [{"bar": bar, "sounds": []}]}).project
    far = lambda p: [(t.name, n.pitch, n.start) for t in p.tracks for n in t.notes if n.start < (bar - 5) * 4 and n.start + n.duration < (bar - 1) * 4 - .5]  # noqa: E731
    assert far(q) == far(laid)
    with pytest.raises(ToolError, match="구간이 시작하는 마디"):
        run_tool(laid, "shape_sections", {"scenes": [], "joints": [{"bar": bar + 1, "sounds": ["crash"]}]})


def test_a_song_without_a_band_gets_only_what_was_said():
    chords = [Note(pitch=k, start=4 * b, duration=4) for b in range(8) for k in CHORDS[b % 4]]
    p = Project(id="plain", tempo=120, tracks=[Track(id="t1", name="Chords", notes=chords, use="chords"),
                                               Track(id="d", name="Drums", is_drum=True, notes=[Note(pitch=k, start=b, duration=.2) for b in range(32) for k in (36, 42)])])
    r = run_tool(p, "add_sections", {"sections": ["pre", "chorus"]})
    assert "joints" not in r.data and not any(t.name in form.FX_TRACKS.values() for t in r.project.tracks)
    bar = r.project.form[-1].start
    q = run_tool(r.project, "shape_sections", {"scenes": [], "joints": [{"bar": bar, "sounds": ["stop", "crash", "hit"]}]}).project
    drums, e = [n for t in q.tracks if t.id == "d" for n in t.notes], (bar - 1) * 4
    assert any(n.pitch == 49 and n.start == e for n in drums) and not [n for n in drums if e - 1.9 < n.start < e - .05] and any(t.name == "Impact" for t in q.tracks)


def looped(i=0, style="melodic"):
    """네 마디 루프를 두 번 도는 올린 피아노"""
    notes = [Note(pitch=p + 12 * (k > 0), start=4 * b + at, duration=1.4) for b in range(8) for k, (at, p) in enumerate([(0, CHORDS[b % 4][0] - 12), *((0, p) for p in CHORDS[b % 4]), (1.5, CHORDS[b % 4][2]), (2.5, CHORDS[b % 4][1])])]
    p = Project(id=f"h{i}", tempo=140, tracks=[Track(id="t1", name="Piano", notes=notes)])
    return run_tool(p, "arrange", {"style": style, "parts": [{"role": r} for r in ("drums", "bass", "keys", "pad")], "given": [{"track_id": "t1", "use": "loop", "one_player": True}]}).project


def half(p, bar, late):
    a = (bar - 1 + 4 * late) * 4
    return {(t.name, round((n.start - a) * 4), n.pitch) for t in p.tracks if not t.is_drum and t.name not in form.FX_TRACKS.values() for n in t.notes if a - .05 <= n.start < a + 15.95}


def test_uploaded_main_keeps_its_own_chords():
    """앱이 알아서 메인을 새 코드로 옮기지 않는다: "너무 이상해" · "그것도 이상해" ([듣기153] · [듣기154], 2026-12-30)"""
    r = run_tool(looped(), "add_sections", {"sections": ["pre", "chorus", "second", "bridge", "outro"], "style": "melodic", "loop": {"melody": [], "gap": [], "chorus": "play"}})
    q = r.project
    main = lambda a: {(round((n.start - a) * 4), n.pitch) for t in q.tracks if t.use == "loop" for n in t.notes if a - .05 <= n.start < a + 31.9}  # noqa: E731
    assert main(48) == main(0) and "halves" not in r.data
    assert q.band.chords[-1][1] == q.form[-1].end * 4 and all(abs(x[1] - y[0]) < .01 for x, y in zip(q.band.chords, q.band.chords[1:]))


def test_llm_picks_where_the_second_half_goes():
    r = run_tool(looped(), "add_sections", {"sections": ["pre", "chorus", "second"], "style": "melodic"})
    first, again = (p.start for p in r.project.form if p.kind == "chorus")
    q = run_tool(r.project, "shape_sections", {"scenes": [], "halves": [{"bar": first, "chords": ["Dm7", "E7", "Am", "Am"]}, {"bar": again, "chords": []}]}).project
    assert all(x.notes == y.notes for x, y in zip(r.project.tracks, q.tracks) if x.is_drum)  # 드럼은 그대로 (사람 곡도 앞뒤가 93% 같다)
    named = [n for a, _, n in q.band.chords if (first + 3) * 4 - .6 <= a < (first + 7) * 4]
    assert named[:2] == ["Dm7", "E7"] and "Am" in named
    a, b = half(q, again, 0), half(q, again, 1)
    assert len(a & b) / max(len(a), len(b)) > .85  # 빈 목록이면 앞 네 마디를 한 번 더
    low = [n.pitch % 12 for t in q.tracks if t.name == "808" for n in t.notes if (first + 3) * 4 - .1 <= n.start < (first + 4) * 4 - .6]
    assert low and low[0] == 2
    stopped = run_tool(r.project, "shape_sections", {"scenes": [], "joints": [{"bar": first + 8, "sounds": ["stop"]}]}).project
    end = (first + 7) * 4
    filled = run_tool(stopped, "shape_sections", {"scenes": [], "halves": [{"bar": first, "chords": ["Dm7", "E7", "Am", "Am"]}]}).project
    gone = lambda p: [t.name for t in p.tracks if t.tonal and t.name not in form.FX_TRACKS.values() and any(end - 1.95 <= n.start < end - .05 for n in t.notes)]  # noqa: E731
    assert gone(q) and not gone(filled)  # 멈춰 둔 자리는 코드를 바꿔도 비어 있다
    with pytest.raises(ToolError, match="뒤 네 마디 코드를 바꿀 수 없어요"):
        run_tool(r.project, "shape_sections", {"scenes": [], "halves": [{"bar": 1, "chords": []}]})
    with pytest.raises(ToolError, match="모르는 코드"):
        run_tool(r.project, "shape_sections", {"scenes": [], "halves": [{"bar": first, "chords": ["뭐지"]}]})


def test_thinned_bridge_still_changes_chords():
    """LLM이 브리지를 덜라고만 하면 코드까지 그대로 돌아 반복으로 들렸다 (2026-12-30)"""
    r = run_tool(looped(), "add_sections", {"sections": ["chorus", "bridge"], "style": "melodic", "loop": {"bridge": "thin"}})
    row = next(x for x in r.data["sections"] if x["kind"] == "bridge")
    low = [parse_chord(c)[0] for c in row["chords"]]
    assert low[:4] != [9, 5, 0, 7]


def groups(p, bar, end=None):
    ids = {t.id for t in p.tracks if t.use == "loop"} | set(p.band.tracks.values())
    return scenes.playing(p, ids, (bar - 1) * 4, (end or bar) * 4)


def test_parts_leave_and_come_back_inside_a_section():
    """송폼이 바뀔 때만 달라지고 구간 안은 다 같이 내내 쳤다: "나오고 들어가고 건반 코드만치고 드럼 나왔다가들어갔다가" (2026-12-30)"""
    r = run_tool(looped(), "add_sections", {"sections": ["pre", "chorus", "second"], "style": "melodic"})
    assert {row["section"] for row in r.data["scenes"]} >= {"벌스", "후렴"} and "scenes" in r.data["next"]
    q = run_tool(r.project, "shape_sections", {"scenes": [{"start_bar": 15, "end_bar": 16, "out": ["kick", "snare", "hats"]}, {"start_bar": 18, "end_bar": 18, "out": ["bass", "main"]}],
                                               "joints": [{"bar": 17, "sounds": ["crash"]}]})
    drums = {"kick", "snare", "hats"}
    assert "15~16마디 킥 · 스네어 · 햇 쉼" in q.summary and "18~18마디 베이스 · 메인 쉼" in q.summary
    p = q.project
    assert not drums & groups(p, 15, 16) and {"bass", "main"} <= groups(p, 15, 16) and drums <= groups(p, 13, 14) and drums <= groups(p, 17)
    assert not {"bass", "main"} & groups(p, 18) and {"bass", "main"} <= groups(p, 19)
    ringing = [t.name for t in p.tracks if t.use == "loop" for n in t.notes if n.start < 68 and n.start + n.duration > 68.1]
    assert not ringing  # 울리던 음도 멈춘다
    assert any(n.pitch == 49 and abs(n.start - 64) < .05 for t in p.tracks if t.is_drum for n in t.notes)  # 돌아오는 자리의 크래시
    again = run_tool(p, "shape_sections", {"scenes": [], "halves": [{"bar": 13, "chords": ["Dm7", "E7", "Am", "Am"]}]}).project
    assert not {"bass", "main"} & groups(again, 18)  # 코드를 바꿔도 비운 자리는 비어 있다


def test_main_without_its_melody():
    """"그냥 원래치던거에서 멜로디만빼면되잖아 건반은 코드만치는거면" (2026-12-30)"""
    p = run_tool(looped(), "add_sections", {"sections": ["pre", "chorus"], "style": "melodic", "loop": {"chorus": "play", "gap": [], "melody": [], "swap": []}}).project
    q = run_tool(p, "shape_sections", {"scenes": [{"start_bar": 13, "end_bar": 16, "chords_only": True}]}).project
    main = lambda x: [n for t in x.tracks if t.use == "loop" for n in t.notes]  # noqa: E731
    gone = [n for n in main(p) if n not in main(q)]
    assert all(n in main(p) for n in main(q))  # 남은 음은 박자 · 길이 · 세기까지 그대로
    assert {round(n.start - 48, 1) % 4 for n in gone} == {1.5, 2.5} and all(48 <= n.start < 64 for n in gone)  # 혼자 친 멜로디만 빠진다


def test_left_hand_octaves_stay_octaves():
    """새 코드로 옮긴 왼손이 A1+G#2처럼 붙어 탁했다: "너무 이상해" ([듣기153], 2026-12-30)"""
    notes = [Note(pitch=p, start=4 * b, duration=4) for b, r in enumerate((33, 29, 36, 31)) for p in (r, r + 12, r + 27, r + 31, r + 36)]
    p = Project(id="oct", tracks=[Track(id="t1", name="Piano", notes=notes)])
    old, new = (place(c, 0, 16, 4) for c in (["Am", "F", "C", "G"], ["Dm7", "E7", "Amaj7", "Bm7"]))
    moved = apply_progression(p, old, new)[0].tracks[0].notes
    for b in range(4):
        low = sorted(n.pitch for n in moved if abs(n.start - 4 * b) < .1)[:2]
        assert low[1] - low[0] == 12, low


def test_scenes_outside_the_song_or_silent_are_refused():
    p = run_tool(looped(), "add_sections", {"sections": ["chorus"], "style": "melodic"}).project
    for bad, why in (({"start_bar": 15, "end_bar": 40, "out": ["kick"]}, "안에 있지 않아요"), ({"start_bar": 9, "end_bar": 12, "out": list(scenes.GROUPS)}, "통째로 조용해져요")):
        with pytest.raises(ToolError, match=why):
            run_tool(p, "shape_sections", {"scenes": [bad]})


def test_new_chords_are_sung_by_another_instrument():
    """"코드를바꿀거면 멜로디를 다른걸하거나 다른악기를 써야지" (2026-12-30)"""
    laid, seen = looped(), {}
    for turn in ("new", "vary"):
        tune = Phrase(tempo=140, tonic=9, mode="minor", notes=[(16 * b + at, 2, p) for b in range(4) for at, p in ((2, 81), (6, 84), (10, 81), (12, 79))])
        pack = [samples.SampleInfo(id="m1", name="MELODY 1", kind="phrase", length=8, brightness=.5, phrase=tune)]
        with samples.library(pack):
            q = run_tool(laid, "add_sections", {"sections": ["pre", "chorus", "bridge"], "style": "melodic", "loop": {"pre": turn, "bridge": turn, "chorus": "play", "gap": [], "swap": []}}).project
        main, other = (t for t in q.tracks if t.use == "loop")
        at = lambda t, kind: [n for p in q.form if p.kind == kind for n in t.notes if (p.start - 1) * 4 - .05 <= n.start < p.end * 4 - .05]  # noqa: B023, E731
        assert main.id == "t1" and other.program != main.program
        for kind in ("pre", "bridge"):
            assert not at(main, kind) and len({n.start for n in at(other, kind)}) == len(at(other, kind)) > 4  # 한 줄로
        assert at(main, "chorus") and not at(other, "chorus") and not at(other, "verse")
        seen[turn] = {round(n.start, 2) for n in at(other, "pre")}
    assert seen["new"] != seen["vary"] <= {round(n.start + 32, 2) for n in laid.tracks[0].notes}  # vary는 메인이 치던 박자 그대로


def test_the_other_instrument_is_not_always_a_guitar():
    assert len({other_loop([], "melodic", f"s{i}", [0, 38, 89], 0) for i in range(30)}) >= 3  # 60곡 모두 나일론 기타였다


def backing(p, kind, nth, names):
    """그 구간에서 반주가 치는 자리와 음 (구간의 첫 박부터)"""
    part = [x for x in p.form if x.kind == kind][nth]
    a, z = (part.start - 1) * 4, part.end * 4
    return {t.name: {(round((n.start - a) * 4), n.pitch) for n in t.notes if a - .05 <= n.start < z - .05} for t in p.tracks if t.name in names}


def test_backing_grows_when_a_section_comes_back():
    """기타 · 벨이 한 마디 무늬로 곡 내내 되풀이했다 ([듣기156] "일단 2가 더괘챀ㅎ은데 아쉬워", 2026-12-31)"""
    changed = 0
    for i in range(6):
        laid = looped(i)
        q = run_tool(laid, "add_sections", {"sections": ["pre", "chorus", "second", "bridge"], "style": "melodic"}).project
        names = {n for n, t in q.band.tracks.items() if n not in ("Pad", "808") and not next(x for x in q.tracks if x.id == t).is_drum} if q.band else set()
        first, last = backing(q, "chorus", 0, names), backing(q, "chorus", 2, names)
        changed += any(first[n] != last[n] for n in first if first[n])
        assert backing(q, "chorus", 0, {"Kick", "808", "Pad"}) == backing(q, "chorus", 2, {"Kick", "808", "Pad"})  # 뼈대는 그대로
    assert changed >= 4


def test_backing_the_user_changed_is_not_rewritten():
    laid = looped()
    name, i = next((n, i) for n, i in laid.band.tracks.items() if n in ("Steel Guitar", "Pizzicato", "Vibraphone", "Synth Bell", "Air Pad"))
    mine = laid.model_copy(update={"tracks": [t.model_copy(update={"notes": t.notes[:-1]}) if t.id == i else t for t in laid.tracks]})
    q = run_tool(mine, "add_sections", {"sections": ["pre", "chorus", "second", "bridge"], "style": "melodic"}).project
    assert backing(q, "chorus", 0, {name}) == backing(q, "chorus", 2, {name})


def test_lifted_chorus_keeps_the_uploaded_main():
    said = lambda last: run_tool(looped(), "add_sections", {"sections": ["pre", "chorus", "second", "bridge"], "style": "melodic",  # noqa: E731
                                 "loop": {"pre": "vary", "chorus": "play", "chorus2": "play", "bridge": "vary", "last": last, "melody": [], "gap": [], "swap": []}}).project
    plain, lifted = said("play"), said("lift")
    assert plain.tracks[0].notes == lifted.tracks[0].notes  # 사람이 친 메인은 그대로
    other = next(t.name for t in lifted.tracks if t.use == "loop" and t.id != "t1")
    main, over = backing(lifted, "chorus", 2, {"Chords", lifted.tracks[0].name})[lifted.tracks[0].name], backing(lifted, "chorus", 2, {other})[other]
    assert over and {(at, p % 12) for at, p in over} <= {(at, p % 12) for at, p in main} and not backing(plain, "chorus", 2, {other})[other]


def test_added_guitar_stays_a_recorded_guitar():
    tone = samples.Tone(attack=.01, decay=2.4, hz=500, noise=.02, motion=1, width=-5)
    pack = [samples.SampleInfo(id=f"{i:024x}", name=f"LEAD {i}", kind=k, length=4, brightness=.5, root=60, tone=tone) for i, k in enumerate(("lead", "keys", "pluck", "bell") * 20)]
    seen, drums = [], []
    with samples.library(pack):
        for i in range(24):
            tracks = song(i, "reggaeton").tracks
            seen += [t for t in tracks if t.name == "Steel Guitar"]
            drums += [t for t in tracks if t.is_drum]
    assert seen and all(t.sample is None and t.program == 25 and t.volume == PICKED for t in seen)  # "닮은" 신스가 기타 아르페지오를 쳤다 ([듣기157])
    assert all(t.volume != PICKED for t in drums if t.program == 25)  # 808 킷도 25번이라 타악기까지 작아졌다


def test_added_steel_guitar_is_picked_like_a_hand():
    """숫자 줄로 찍으면 같은 음을 바로 또 치고(35%) 다음 음까지 울리지 않았다. 사람 통기타 384줄은 1% · 91%"""
    seen = 0
    for i in range(24):
        for t in song(i, "melodic").tracks:
            if t.name != "Steel Guitar":
                continue
            seen += 1
            notes = sorted(t.notes, key=lambda n: (n.start, n.pitch))
            pairs = [(a, b) for a, b in zip(notes, notes[1:]) if .1 < b.start - a.start <= 2]
            assert sum(a.pitch == b.pitch for a, b in pairs) < .1 * len(pairs)
            assert sum(a.start + a.duration > b.start - .1 for a, b in pairs) > .7 * len(pairs)
    assert seen


def test_last_chord_of_a_loop_is_not_an_ending():
    """Cm7 – Ab을 되풀이하면 Ab으로 끝난다고 Ab장조로 읽었다"""
    def read(chords: list[tuple[int, ...]]) -> str:
        notes = [Note(pitch=p, start=i * 4, duration=4, velocity=90) for i, c in enumerate(chords) for p in c]
        return song_chords(Project(id="k", tracks=[Track(id="t", name="Piano", program=0, notes=notes)])).key.name
    cm, ab = (48, 60, 63, 67, 70), (44, 60, 63, 68)
    assert read([cm, ab] * 4) == "C minor"


def test_uploaded_left_hand_keeps_its_chord():
    """왼손이 근음을 치는 메인 밑에서 뒤 네 마디의 코드를 바꾸면 808이 다른 근음을 친다"""
    chords = [ChordSpan(i * 4, i * 4 + 4, r, r, "", "m", "", "", 1) for i, r in enumerate((8, 1, 6, 8) * 2)]
    key = KeyInfo(1, "minor", "C# minor", 1, [])
    left = [Note(pitch=24 + c.root, start=c.start, duration=4, velocity=90) for c in chords]
    roots = lambda notes: [[c.root for c in dress(chords, key, notes, str(s), "melodic")] for s in range(40)]  # noqa: E731
    assert any(r != [8, 1, 6, 8] * 2 for r in roots([])) and all(r == [8, 1, 6, 8] * 2 for r in roots(left))
