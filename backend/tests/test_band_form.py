"""밴드로 깐 곡에 구간을 이으면 그 밴드가 이어서 친다 ("둘 다 새 밴드로", 2026-12-23)."""

import pytest

from app.models.project import Note, Project, Track
from app.tools import run_tool
from app.tools.arrange import BANDS

ALL = [{"role": r} for r in ("drums", "bass", "keys", "arp", "pad")]
BEAT = {"pre2": "nokick", "bridge": "light", "last": "full", "outro": "light", "gap": ["verse2", "chorus2"]}  # 비워 두면 곡마다 다르다 (form.py BEATS)
WHOLE = ["pre", "chorus", "second", "bridge", "outro"]


def loop(style="pop", parts=ALL, bars=8, **more):
    line = [(67, 64, 67, 72), (67, 71, 67, 62), (69, 72, 69, 64), (69, 65, 69, 67)]
    notes = [Note(pitch=line[b % 4][i], start=b * 4 + i, duration=.9, velocity=90) for b in range(bars) for i in range(4)]
    p = Project(id="bf", tempo=112, tracks=[Track(id="t1", name="Melody", program=81, program_set=True, notes=notes)])
    return run_tool(p, "arrange", {"style": style, "parts": parts, "progression": ["C", "G", "Am", "F"], **more}).project


def bar(t, a, b):
    return [n for n in t.notes if a * 4 - .05 <= n.start < b * 4 - .05]


def by(p):
    return {t.name: t for t in p.tracks}


@pytest.mark.parametrize("style", BANDS)
def test_the_same_band_plays_the_whole_song(style):
    p = loop(style)
    r = run_tool(p, "add_sections", {"sections": WHOLE, "style": style, "beat": BEAT})
    q, sec = r.project, by(r.project)
    assert [x.kind for x in q.song_form] == ["verse", "pre", "chorus"] * 2 + ["bridge", "chorus", "outro"] and q.bar_count == 60
    assert [(t.id, t.name, t.program, t.sample) for t in q.tracks if not t.name.startswith(("Main Loop · ", "Swell", "Riser", "Impact"))] == [(t.id, t.name, t.program, t.sample) for t in p.tracks]
    assert "부르지 마" in r.data["next"] and "벌스답게 덜고" in r.summary
    low = next(n for n in ("808", "Log Bass", "Bass") if n in sec)
    step = 2 if style == "drill" else 1  # 드릴은 두 마디가 한 묶음, 덜어 낸 브리지에서는 둘째 마디에 킥이 없다
    for name in ("Kick", low):
        for a, b in ((0, 8), (8, 12), (12, 20), (40, 48), (48, 56)):
            assert all(bar(sec[name], x, x + step) for x in range(a, b, step)), (name, a)
    beats = lambda name, a, b: {round((n.start % 4) * 4) for n in bar(sec[name], a, b)}
    assert any(beats(n, 0, 8) != beats(n, 12, 20) or len(bar(sec[n], 0, 8)) != len(bar(sec[n], 12, 20)) for n in ("Kick", "Hats", low))
    for t in (t for t in q.tracks if t.name not in ("Main Loop", "Hats", "Drum FX", "Swell", "Riser", "Impact")):  # 앞 셋은 마지막 후렴에서 더 채우고, 효과음은 자리마다 다르다
        first, last = bar(t, 12, 20), bar(t, 48, 56)
        if t.is_drum or t.name in ("Pad", "Melody", low):  # 마지막 후렴의 뼈대는 앞 후렴 그대로, 반주는 달라질 수 있다 (test_links)
            assert [n.pitch for n in first] == [n.pitch for n in last] and all(abs(x.start + 144 - y.start) < .01 for x, y in zip(first, last)), t.name
        assert bool(first) == bool(last), t.name
    assert bar(sec["Melody"], 12, 20) and bar(sec["Melody"], 0, 8) == by(p)["Melody"].notes


def test_edited_verse_and_deleted_tracks_are_left_alone():
    p = loop()
    bass = by(p)["Bass"]
    mine = p.model_copy(update={"tracks": [t.model_copy(update={"notes": t.notes[:-1]}) if t.id == bass.id else t for t in p.tracks if t.name != "Cut Guitar"]})
    r = run_tool(mine, "add_sections", {"style": "pop"})
    assert "그대로 벌스로 두고" in r.summary and "Cut Guitar" not in by(r.project)
    for t in mine.tracks:
        assert sorted(bar(by(r.project)[t.name], 0, 8), key=lambda n: (n.start, n.pitch)) == sorted(t.notes, key=lambda n: (n.start, n.pitch))
    assert bar(by(r.project)["Bass"], 12, 20)


def test_own_tracks_follow_the_new_chords_too():
    p = loop(parts=[{"role": "drums"}, {"role": "bass"}])
    q = run_tool(p, "generate_chords", {"pattern": "pad", "program": 48}).project
    own = next(t for t in q.tracks if t.id not in {x.id for x in p.tracks})
    r = run_tool(q, "add_sections", {"style": "pop"}).project
    assert all(bar(next(t for t in r.tracks if t.id == i), 12, 20) for i in (own.id, by(p)["Bass"].id))


def test_what_was_said_about_a_part_wins():
    p = by(loop(parts=[{"role": "drums", "density": "high"}, {"role": "bass", "bass_style": "walking"}, {"role": "keys"}]))
    assert "Keys" in p and "Clap" not in p  # 건반은 밴드, 드럼은 말한 밀도로
    assert len({round(n.start % 4) for n in p["Bass"].notes}) == 4 and len(p["Bass"].notes) >= 32


def test_new_melody_comes_with_the_band():
    r = run_tool(Project(id="new", tempo=124), "arrange", {"style": "kpop", "progression": ["F", "G", "Em", "Am"], "parts": [{"role": "melody", "bars": [1, 8]}, *ALL]})
    t = by(r.project)
    assert "K-POP 밴드" in r.summary and {"House Piano", "Main Loop", "Kick"} <= set(t) and r.project.band.style == "kpop"
    assert {x["role"] for x in r.data["parts"]} == {"melody", "drums", "bass", "keys", "arp", "pad"}


def test_flat_long_song_still_grows():
    """멜로디 높낮이가 고른 긴 곡도 앞은 덜고 뒤로 갈수록 채운다"""
    t = by(loop(bars=32))
    assert len(bar(t["Kick"], 0, 8)) < len(bar(t["Kick"], 24, 32))


def test_every_section_has_its_own_drums():
    """"드럼도 그럴거 아니야 지금 약간 계속 똑같은것만 치는데" (2026-12-24)"""
    for style in ("trap", "kpop", "pop", "rnb"):
        q = by(run_tool(loop(style), "add_sections", {"sections": WHOLE, "style": style, "beat": BEAT}).project)
        kick, hats = q["Kick"], q["Hats"]
        cells = lambda t, a, b: tuple(sorted((round((n.start - a * 4) * 4), n.pitch) for n in bar(t, a, b)))  # noqa: E731
        assert len({cells(kick, a, a + 4) for a in (0, 8, 12, 40)}) == 4, style  # 벌스 · 프리 · 후렴 · 브리지
        assert not bar(kick, 28, 32) and bar(kick, 8, 12)  # 2절 프리는 1절과 다르게: 킥 없이
        assert not any(23.5 * 4 - .05 <= n.start < 24 * 4 - .05 for t in q.values() if t.is_drum for n in t.notes)  # 2절 벌스: 두 박 멈췄다
        assert bar(kick, 24, 25) and cells(kick, 12, 19) == cells(kick, 48, 55)
        assert len(bar(kick, 40, 44)) < len(bar(kick, 44, 48)) and bar(hats, 40, 44)  # 브리지는 비었다가 찬다
        if style != "kpop":  # K-POP 후렴은 처음부터 뒷박이 오픈햇
            assert sum(n.pitch == 46 for n in bar(hats, 48, 56)) > sum(n.pitch == 46 for n in bar(hats, 12, 20))


def test_llm_chooses_the_beat_too():
    r = run_tool(loop("trap"), "add_sections", {"sections": WHOLE, "style": "trap", "beat": {"verse2": "play", "pre2": "play", "bridge": "rest", "last": "play", "outro": "play", "gap": ["chorus"]}})
    q = by(r.project)
    starts = lambda t, a, b: [round(n.start - a * 4, 1) for n in bar(t, a, b)]  # noqa: E731
    assert starts(q["Kick"], 28, 32) == starts(q["Kick"], 8, 12) and starts(q["Hats"], 48, 56) == starts(q["Hats"], 32, 40)
    assert not any(bar(t, 40, 48) for t in q.values() if t.is_drum) and not bar(q["Hats"], 15.5, 16) and bar(q["Hats"], 23.5, 24)
    assert "후렴 끝 두 박 멈춤" in r.summary and "브리지 앞 절반 쉼" in r.summary


def test_a_long_song_leaves_the_main_loop_alone_somewhere():
    """앱의 64마디 곡은 112초 가운데 104초가 같은 악기로 이어졌다. 들은 실제 곡은 대개 두세 번 메인만 남는다 (2026-12-30)"""
    where, laid = set(), loop("trap")
    for k in range(1, 6):
        p = run_tool(laid, "add_sections", {"sections": WHOLE, "style": "trap", "version": k}).project
        q = by(p)
        quiet = {a for a in range(0, 56, 4) if not any(bar(t, a, a + 4) for t in p.tracks if t.is_drum or t.name in ("808", "Bass", "Counter"))}
        assert quiet <= {20, 24, 40, 44} and all(bar(q["Melody"], a, a + 4) or bar(q["Main Loop"], a, a + 4) or any(bar(t, a, a + 4) for n, t in q.items() if n.startswith("Main Loop · ")) for a in quiet)
        where.add(frozenset(quiet))
    assert len(where) >= 2  # 곡마다 다르게
    short = by(run_tool(laid, "add_sections", {"sections": ["pre", "chorus"], "style": "trap"}).project)
    assert all(bar(short["Kick"], a, a + 4) for a in range(0, 20, 4))  # 짧은 곡에서는 넣고 빼지 않는다
