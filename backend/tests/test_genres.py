"""장르를 말하지 않은 반주: 셋을 카드로, 들어 보고 고르기 (2026-12-28 "응 그렇게해주고")."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.project import Note, Project, Track
from app.store.memory import ProjectStore, store
from app.tools import run_tool
from app.tools.genres import FAMILY, TITLE, ranked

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
    assert {c["style"] for c in cards} | {c["style"] for c in r.view["genres"]["more"]} == set(TITLE)  # 나머지도 화면에서 고를 수 있다


@pytest.mark.parametrize("tempo, style", [(140, "trap"), (78, "lofi"), (84, "rnb"), (170, "jpop")])
def test_offers_follow_the_tempo_and_sound_different(tempo, style):
    first = ranked(tune(tempo))[:3]
    assert style in first and not any({a, b} <= f for f in FAMILY for a in first for b in first if a != b)
    assert set(ranked(tune(tempo))) == set(TITLE)


def test_what_is_already_there_matters():
    p = tune(120)
    rock = p.model_copy(update={"tracks": [*p.tracks, Track(id="t2", name="Gtr", program=30, notes=p.tracks[0].notes)]})
    assert not {"rock", "jpop"} & set(ranked(p)[:3]) and {"rock", "jpop"} & set(ranked(rock)[:3])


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
