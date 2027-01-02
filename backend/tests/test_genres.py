"""장르를 말하지 않은 반주: 셋을 카드로, 들어 보고 고르기 (2026-12-28 "응 그렇게해주고")."""

import json

import pytest
from fastapi.testclient import TestClient

from app.agent.loop import _run_call
from app.agent.prompt import system_prompt
from app.main import app
from app.models.project import Note, Project, Track
from app.store.memory import ProjectStore, store
from app.tools import run_tool
from app.tools.genres import FAMILY, HIPHOP, KINDS, TITLE, ranked

WHOLE = [{"role": r} for r in ("drums", "bass", "keys", "arp", "pad")]


def tune(tempo: float = 92, id: str = "g1") -> Project:
    line = [69, 72, 76, 74, 72, 71, 69, 64]
    notes = [Note(pitch=line[i % 8], start=float(i), duration=.9, velocity=90) for i in range(32)]
    return Project(id=id, tempo=tempo, tracks=[Track(id="t1", name="Melody", program=80, program_set=True, notes=notes)])


def test_no_genre_offers_three_and_touches_nothing():
    r = run_tool(tune(), "arrange", {"parts": WHOLE})
    cards = r.view["genres"]["options"]
    assert r.project is None and r.changed_notes == 0 and len({c["style"] for c in cards}) == 3
    assert all("드럼" in c["sounds"] for c in cards) and "아직 깔지 않음" in r.summary
    assert "arrange" in run_tool(tune(), "arrange", {"parts": WHOLE, "style": "rnb"}).view  # 장르를 말하면 바로
    assert run_tool(tune(), "arrange", {"parts": WHOLE[:2]}).project is not None  # 집어 말한 파트도 바로
    assert all(run_tool(tune(), "arrange", {"parts": [p for p in WHOLE if p["role"] != r]}).project is None for r in ("keys", "arp", "pad"))  # LLM이 하나를 빠뜨려도 카드 (2027-01-02)
    assert run_tool(tune(), "arrange", {"parts": WHOLE[:4], "picked": True}).project is not None
    assert {c["style"] for c in cards} | {c["style"] for c in r.view["genres"]["more"]} == set(TITLE)  # 나머지도 화면에서 고를 수 있다


def test_hiphop_alone_offers_its_kinds():
    """"힙합안에 장르가 여러개야" (2026-12-29): 힙합이라고만 하면 트랩으로 깔렸다"""
    r = run_tool(tune(), "arrange", {"parts": WHOLE, "style": "hiphop"})
    view = r.view["genres"]
    shown = [c["style"] for c in view["options"]]
    assert r.project is None and len(set(shown)) == 3 and {*shown, *(c["style"] for c in view["more"])} == set(HIPHOP) and "갈래" in r.summary
    assert len({x for i in range(20) for x in ranked(tune(92, f"g{i}"), "hiphop")[:3]}) >= 5  # 곡마다 다른 셋
    drums = run_tool(tune(), "arrange", {"parts": WHOLE[:2], "style": "hiphop"})
    assert drums.project.band.style == "trap"  # 파트만 집어 말했으면 묻지 않고


@pytest.mark.parametrize("style", ["kpop", "pop", "rnb", "house"])
def test_broad_names_offer_their_kinds_only_to_the_llm(style):
    """"힙합뿐만아니라 다른장르도 여러가지있는거아니야??" (2026-12-29): 큰 이름만 말하면 갈래 셋을 카드로. 카드에서 고른 것 · 파트만 말한 것은 바로 깐다"""
    r = _run_call(tune(), "arrange", json.dumps({"parts": WHOLE, "style": style}))[1]
    view = r.view["genres"]
    assert {c["style"] for c in [*view["options"], *view["more"]]} == set(KINDS[style]) and len(view["options"]) == 3 and "ask" not in view["args"] and f"{TITLE[style]}의 갈래" in r.summary
    laid = run_tool(tune(), "arrange", {**view["args"], "style": style}).project
    assert laid.band.style == style
    assert _run_call(laid, "arrange", json.dumps({"parts": WHOLE, "style": style}))[1].changed_notes  # 이미 그 장르로 깐 곡은 다시 묻지 않는다
    assert _run_call(tune(), "arrange", json.dumps({"parts": WHOLE[:2], "style": style}))[1].changed_notes


def test_hiphop_kinds_show_up_without_saying_hiphop():
    """"힙합이라고안해도 이게 다어울릴순있는거잖아" (2026-12-29): 붐뱁은 300곡에 한 번도 안 나왔다"""
    tops = [ranked(tune(t, f"k{i}"))[:3] for t in (90, 145) for i in range(60)]
    assert {x for top in tops for x in top} >= set(HIPHOP) - {"lofi"}
    assert {sum(s in HIPHOP for s in top) for top in tops} >= {1, 2} and max(sum(s in HIPHOP for s in top) for top in tops) == 2


@pytest.mark.parametrize("tempo", [80, 120, 142])
def test_tempo_does_not_pick_the_genre(tempo):
    """80 BPM이면 40곡 모두 R&B · 힙합 · 로파이였다: "bpm으로 장르선택은 말도안되는거아니야??" (2026-12-29)"""
    songs = [ranked(tune(tempo, f"g{i}")) for i in range(30)]
    assert all(set(s) == set(TITLE) and not any({a, b} <= f for f in FAMILY for a in s[:3] for b in s[:3] if a != b) for s in songs)
    shown = [x for s in songs for x in s[:3]]
    assert len(set(shown)) >= 7 and max(map(shown.count, shown)) <= 24
    assert tempo != 80 or "house" not in shown  # 그 리듬이 안 되는 템포만 뺀다


def test_what_is_already_there_matters():
    guitar = lambda p: p.model_copy(update={"tracks": [*p.tracks, Track(id="t2", name="Gtr", program=30, notes=p.tracks[0].notes)]})  # noqa: E731
    count = lambda change: sum(bool({"rock", "jpop"} & set(ranked(change(tune(120, f"g{i}")))[:3])) for i in range(30))  # noqa: E731
    assert count(guitar) > 20 > 8 > count(lambda p: p)


@pytest.fixture
def client():
    return TestClient(app)


def test_cards_swap_instead_of_stacking(client):
    p = store.create(tune())
    offered = run_tool(p, "arrange", {"parts": WHOLE}).view["genres"]
    a, b = (o["style"] for o in offered["options"][:2])
    hear = lambda s, v=p.version: client.post(f"/api/v1/projects/{p.id}/genre", json={"style": s, "args": offered["args"], "version": v})  # noqa: E731
    one, two, again = hear(a).json()["preview"], hear(b).json()["preview"], hear(a).json()["preview"]
    assert one == again and len(one["tracks"]) > 5 and [t["name"] for t in two["tracks"]].count("Melody") == 1
    assert len(two["tracks"]) == len(run_tool(p, "arrange", {**offered["args"], "style": b}).project.tracks)  # 앞 카드 위에 쌓이지 않는다
    assert hear("polka").status_code == 400 and hear(a, p.version + 1).status_code == 409
    done = client.post(f"/api/v1/projects/{p.id}/preview/apply").json()
    assert len(done["tracks"]) == len(one["tracks"]) and hear(b).status_code == 409  # 깐 뒤에 옛 카드를 눌러도 겹쳐 깔지 않는다


def test_earlier_edits_stay_under_the_cards(tmp_path):
    db = tmp_path / "s.db"
    s = ProjectStore(db)
    p = s.create(tune(id="keep"))
    s.set_preview(p.id, p.model_copy(update={"tempo": 100}), "템포 100")
    s.try_preview(p.id, s.under_preview(p.id), p.model_copy(update={"name": "가"}), "힙합")
    later = ProjectStore(db)  # 서버를 다시 켜도
    under, labels = later.under_preview(p.id)
    assert under.tempo == 100 and labels == ["템포 100"] and later.preview(p.id).labels == ["템포 100", "힙합"]


def test_laid_band_is_told_and_never_stacked():
    """카드로 깐 뒤 "끝까지 한 곡으로"에 LLM이 또 깔아 킥 · 스네어 · 베이스가 두 벌씩 쌓였다"""
    p = run_tool(tune(), "arrange", {"parts": WHOLE, "style": "rnb"}).project
    assert "style rnb" in system_prompt(p) and "style rnb" not in system_prompt(tune())
    for style in ("rnb", "trap"):
        q = run_tool(p.model_copy(update={"version": 2}), "arrange", {"parts": WHOLE, "style": style}).project
        names = [t.name for t in q.tracks]
        assert len(names) == len(set(names)) and "Melody" in names and q.band.style == style and set(q.band.tracks.values()) <= {t.id for t in q.tracks}
