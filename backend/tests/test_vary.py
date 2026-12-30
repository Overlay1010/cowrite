"""곡마다 다른 반주 리듬 (app/generate/vary.py): "kpop뿐만아니라 다른 장르곡이나 분위기도 계속 똑같이만들면안되니까" (2026-12-28)."""

import pytest

from app.generate.sheet import LOUD
from app.generate.sheets import SHEETS
from app.generate.vary import _read, _write, fresh
from app.tools import run_tool
from tests.test_sheet import song, steps

SEEDS = ("lock", "drums", "bass", "keys", "arp", "pad", "color")
BAND = [{"role": r} for r in ("drums", "bass", "keys", "arp", "pad")]


def rolled(style, k):
    return {p.name: p for p in fresh(SHEETS[style], dict.fromkeys(SEEDS, f"s{k}")).parts}


def spots(row, marks=None):
    return {i for i, ch, _, _ in _read(row) if not marks or ch in marks}


def by(p):
    return {t.name: t for t in p.tracks}


@pytest.mark.parametrize("style", SHEETS)
def test_songs_get_their_own_rhythm_but_keep_the_bones(style):
    table = {p.name: p for p in SHEETS[style].parts}
    songs = [rolled(style, k) for k in range(40)]
    bass = next(p.name for p in SHEETS[style].parts if p.role == "bass")
    assert len({s[bass].rows["all"] for s in songs}) >= 15 and len({s["Hats"].rows["all"] for s in songs}) >= 6
    for s in songs:
        for name, part in s.items():
            for kind, rows in part.rows.items():
                assert all(len(r) == 16 for r in rows)
                if part.kind == "drum":
                    assert set("".join(rows)) <= {*LOUD, ".", "-"}
                if kind in ("stop", "fill") and part.kind == table[name].kind:
                    assert rows == table[name].rows[kind]
        for a, b in zip(s["Kick"].rows["all"], table["Kick"].rows["all"]):
            assert (0 in spots(a)) == (0 in spots(b)) and (not {0, 4, 8, 12} <= spots(b) or {0, 4, 8, 12} <= spots(a))  # 하우스의 네 박 킥은 그대로
        back = "Clap" if "Clap" in table else "Snare"
        assert [spots(r) & {4, 8, 12} for r in s[back].rows["all"]] == [spots(r) & {4, 8, 12} for r in table[back].rows["all"]]
        alone = lambda x: sum(len(spots(k) - spots(b)) for k, b in zip(*(x[n].rows.get("verse", x[n].rows["all"]) for n in ("Kick", bass))))  # noqa: E731
        assert alone(s) <= alone(table)  # 킥은 베이스와 맞물린 채로


@pytest.mark.parametrize("style", SHEETS)
def test_songs_do_not_share_their_notes(style):
    """"리듬만이 문제가아니라 멜로디랑 음 리듬도 달라져야지" (2026-12-28): 같은 노래 · 같은 말이어도 음의 순서가 다르다"""
    songs = [by(run_tool(song().model_copy(update={"id": f"s{i}"}), "arrange", {"style": style, "parts": BAND}).project) for i in range(8)]

    def kinds(name):
        return len({tuple(n.pitch for x in (name if isinstance(name, tuple) else (name,)) if x in t for n in t[x].notes if n.start < 16) for t in songs if any(x in t for x in (name if isinstance(name, tuple) else (name,)))})
    keys = tuple(p.name for p in SHEETS[style].parts if p.role == "keys")[:9 if style == "traprock" else 1]  # 트랩 록은 기타 넷이 번갈아 나와 한데 센다
    bass = next(p.name for p in SHEETS[style].parts if p.role == "bass")
    keys += ("Strum Guitar",)  # 건반 자리를 통기타가 맡은 곡. 두 손 건반이 화음까지 치는 곡은 건반 반주가 따로 없다
    assert kinds("Main Loop") == 8 and kinds(bass) >= 5 and kinds(keys) >= min(5, sum(any(k in t for k in keys) for t in songs))
    assert style == "drill" or kinds("Pad") >= 3  # 드릴은 패드가 없는 곡도 있다 (arrange._thin)
    assert len({t["Main Loop"].program for t in songs}) >= 2


def test_drill_bass_holds_then_splits_at_the_end():
    """"드릴베이스는 좀더 마지막에 쪼갠다니까 다른노랠좀 들어봐" ([듣기144], 2026-12-30): 첫 마디는 끌고, 둘째 마디 끝에서 짧은 음을 몰아 친다"""
    shapes = set()
    for k in range(40):
        bass = rolled("drill", k)["808"].rows
        for first, last in zip(bass["all"][::2], bass["all"][1::2]):
            assert not set(first) & set("O357tfs") and len(spots(last) - set(range(8))) >= 3
            assert max(held for i, _, held, _ in _read(last) if i >= 8) <= 4
        assert all(spots(row) & {12, 13, 14, 15} for row in bass["verse"][1::2])
        shapes.add(bass["all"][1:4:2])
    assert len(shapes) >= 30


def test_no_seed_plays_the_table_as_written():
    for sheet in SHEETS.values():
        assert fresh(sheet, {}) == sheet  # 예전에 깐 곡을 이어도 리듬이 바뀌지 않는다
        assert all(_write(_read(r)) == r for p in sheet.parts for rows in p.rows.values() for r in rows)


def test_made_again_plays_something_else_and_new_sections_go_on_with_it():
    first = run_tool(song(), "arrange", {"style": "trap", "parts": BAND}).project
    same = run_tool(song(), "arrange", {"style": "trap", "parts": BAND}).project
    other = run_tool(song().model_copy(update={"version": 7}), "arrange", {"style": "trap", "parts": BAND}).project
    assert by(first)["808"].notes == by(same)["808"].notes != by(other)["808"].notes
    q = run_tool(first, "add_sections", {"sections": ["second"], "style": "trap", "verse_end": 8}).project
    n = song().bar_count
    kick, new = by(first)["Kick"], by(q)["Kick"]
    shapes = {frozenset(steps(kick, b)) for b in range(n)}
    late = [frozenset(steps(new, b)) for b in range(n + 1, q.bar_count) if steps(new, b)]
    assert late and sum(x in shapes for x in late) >= len(late) * .6


def test_drums_alone_stay_locked_to_the_old_bass():
    laid = run_tool(song(), "arrange", {"style": "trap", "parts": BAND}).project
    laid = laid.model_copy(update={"version": 5})
    drums = {t.id for t in laid.tracks if t.is_drum}
    bare = laid.model_copy(update={"tracks": [t for t in laid.tracks if t.id not in drums]})
    again = run_tool(bare, "arrange", {"style": "trap", "parts": [{"role": "drums"}], "picked": True}).project
    a, b = by(laid), by(again)
    assert [n.start for n in a["Kick"].notes] == pytest.approx([n.start for n in b["Kick"].notes], abs=.02) and a["Hats"].notes != b["Hats"].notes


@pytest.mark.parametrize("style", ["kpop", "pop"])
def test_dance_grooves_stay_locked(style):
    """건반 · 기타 · 베이스가 저마다 다른 자리를 쳐서 "kpop pop 록 이상해" ([듣기111]). 건반은 킥 · 베이스 · 기타와 같은 자리에서 친다"""
    names, forms = ("House Piano", "Bass") if style == "kpop" else ("Keys", "Bass", "Cut Guitar"), set()
    for k in range(20):
        keys, *band = ([spots(row) for row in rolled(style, k)[n].rows["all"]] for n in names)
        for b in range(4):
            assert len(keys[b % len(keys)] - {0, 4, 8, 12}.union(*(v[b % len(v)] for v in band))) <= 2
        forms.add(str([keys, *band]))
    assert len(forms) >= 5


@pytest.mark.parametrize("style", ["kpop", "pop", "trap", "rnb"])
def test_vocal_chops_differ_from_song_to_song(style):
    """마디 끝마다 반 박 간격 두 음이 모든 노래에 나왔다 ([듣기112])"""
    shapes = [(p.reply, bool(p.rows)) for p in (rolled(style, k)["Vox"] for k in range(20))]
    assert len(set(shapes)) >= 4 and any(not on for _, on in shapes)
