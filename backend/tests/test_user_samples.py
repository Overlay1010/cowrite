"""내 샘플(원샷) — 트랙 역할 · 추천 · use_sample 도구 · 화면 API · 채팅에 샘플팩 넘기기."""

import pytest

from app.agent import get_llm
from app.agent.prompt import system_prompt
from app.main import app
from app.models.project import Note, Project, SampleRef, Track
from app.tools import ToolError, run_tool
from app.tools.samples import Character, Hit, SampleInfo, Tone, auto_samples, drum_prints, library, recommend, recommend_drum, role_of

from tests.conftest import sounds_like
from tests.test_agent import FakeLLM, calls, lofi, say, upload_lofi  # noqa: F401 (lofi는 fixture)


def info(name, kind, root, length=1.0, sustained=False, brightness=0.5, drum=None):
    return SampleInfo(id=name.lower().replace(" ", "-"), name=name, kind=kind, root=root, length=length,
                      sustained=sustained, brightness=brightness, drum=drum)


PACK = [
    info("Dark 808 C1", "bass", 24, length=2.5, brightness=0.1),
    info("Sub Bass F2", "bass", 41, length=1.5, brightness=0.2),
    info("Warm Pad C3", "pad", 48, length=6, sustained=True, brightness=0.3),
    info("Glass Pad C5", "pad", 72, length=6, sustained=True, brightness=0.9),
    info("Short Pad A3", "pad", 57, length=0.8, brightness=0.5),
    info("Dusty Keys C4", "keys", 60, length=2.0, brightness=0.25),
    info("Bright Keys C4", "keys", 60, length=2.0, brightness=0.85),
    info("Pluck E4", "pluck", 64, length=0.6, brightness=0.6),
    info("Bell A5", "bell", 81, length=3.0, brightness=0.9),
    info("Keys Chord Cmin", "chord", 60, length=2.0),
    info("Melody Loop 140 Am", "loop", 57, length=6.9),
    info("Kick 01", "drum", None, length=0.4, brightness=0.1, drum="kick"),
    info("Kick Punchy", "drum", None, length=0.3, brightness=0.3, drum="kick"),
    info("Clap 02", "drum", None, length=0.3, brightness=0.7, drum="clap"),
    info("Closed Hat", "drum", None, length=0.1, brightness=0.9, drum="hat"),
]


def track(lofi, name):
    return next(t for t in lofi.tracks if t.name == name)


def test_track_roles_in_lofi(lofi):
    assert [role_of(t) for t in lofi.tracks] == [None, "bass", "keys", "pad", "lead"]


def test_roles_from_note_shape_when_name_and_program_say_nothing():
    chords = [Note(pitch=p, start=b * 4, duration=4) for b in range(4) for p in (60, 64, 67)]
    arp = [Note(pitch=60 + (i % 4) * 4, start=i * 0.25, duration=0.25) for i in range(32)]
    assert role_of(Track(id="a", name="Track 1", notes=chords)) == "pad"
    assert role_of(Track(id="b", name="Track 2", notes=arp)) == "pluck"


def test_recommend_matches_role_and_range(lofi):
    tempo = lofi.tempo
    assert recommend(track(lofi, "Bass"), tempo, PACK)[0].sample.kind == "bass"
    pad = recommend(track(lofi, "Pad"), tempo, PACK)
    assert pad[0].sample.name == "Warm Pad C3"  # 길게 끄는 패드 · 음역이 가까움 (Glass Pad는 두 옥타브 위)
    assert pad.index(next(p for p in pad if p.sample.name == "Short Pad A3")) > 0  # 짧은 패드는 뒤로
    keys = recommend(track(lofi, "Rhodes"), tempo, PACK)
    assert keys[0].sample.kind == "keys"
    # 코드 원샷 · 루프 · 드럼은 음 하나짜리 악기가 아니라 어느 역할에도 안 고른다
    for t in lofi.tracks:
        assert not {p.sample.kind for p in recommend(t, tempo, PACK)} & {"chord", "loop", "drum"}


def test_prefer_darker_or_brighter_reorders(lofi):
    rhodes = track(lofi, "Rhodes")
    assert recommend(rhodes, lofi.tempo, PACK, "darker")[0].sample.name == "Dusty Keys C4"
    assert recommend(rhodes, lofi.tempo, PACK, "brighter")[0].sample.name == "Bright Keys C4"


def test_use_sample_without_a_pack_says_how_to_add_one(lofi):
    with pytest.raises(ToolError) as e:
        run_tool(lofi, "use_sample", {"track_ids": ["t2"]})
    assert e.value.code == "no_samples" and "내 샘플팩" in e.value.message


def test_use_sample_picks_explains_and_keeps_notes(lofi):
    with library(PACK):
        r = run_tool(lofi, "use_sample", {"track_ids": ["t4"]})  # Pad
    pad = track(r.project, "Pad")
    assert pad.sample == SampleRef(id="warm-pad-c3", name="Warm Pad C3", leveled=True) and pad.notes == track(lofi, "Pad").notes
    assert pad.program == track(lofi, "Pad").program  # 샘플이 없는 곳에서 들릴 악기는 그대로
    assert r.changed_settings and "Warm Pad C3" in r.summary and "다른 후보" in r.summary


def test_different_by_name_and_none(lofi):
    with library(PACK):
        first = run_tool(lofi, "use_sample", {"track_ids": ["t3"], "prefer": "darker"}).project
        other = run_tool(first, "use_sample", {"track_ids": ["t3"], "different": True}).project
        named = run_tool(lofi, "use_sample", {"track_ids": ["t3"], "sample": "bright keys"}).project
        removed = run_tool(first, "use_sample", {"track_ids": ["t3"], "sample": "none"})
    assert track(first, "Rhodes").sample.name == "Dusty Keys C4"
    assert track(other, "Rhodes").sample.name not in ("Dusty Keys C4", None)
    assert track(named, "Rhodes").sample.name == "Bright Keys C4"
    assert track(removed.project, "Rhodes").sample is None and "돌렸어요" in removed.summary


def test_use_sample_rejects_unknown_names_and_unfitting_packs(lofi):
    with library(PACK):
        with pytest.raises(ToolError) as e:
            run_tool(lofi, "use_sample", {"track_ids": ["t2"], "sample": "violin"})
        assert e.value.code == "unknown_sample"
    with library([s for s in PACK if s.kind != "bass"]), pytest.raises(ToolError) as e:
        run_tool(lofi, "use_sample", {"track_ids": ["t2"]})
    assert e.value.code == "no_fitting_sample"


def test_set_instrument_takes_the_sample_off(lofi):
    with library(PACK):
        sampled = run_tool(lofi, "use_sample", {"track_ids": ["t3"]}).project
    r = run_tool(sampled, "set_instrument", {"track_ids": ["t3"], "program": track(sampled, "Rhodes").program})
    assert track(r.project, "Rhodes").sample is None and r.changed_settings  # 같은 번호여도 샘플을 뺐으니 바뀜


def test_prompt_shows_the_pack_and_the_track_sample(lofi):
    with library(PACK):
        sampled = run_tool(lofi, "use_sample", {"track_ids": ["t4"]}).project
        text = system_prompt(sampled)
    assert "원샷 15개" in text and "(드럼: 킥 2 · 클랩 1 · 닫힌 하이햇 1)" in text and "Warm Pad C3(패드)" in text and "내 샘플 'Warm Pad C3'" in text
    assert "사용자가 넣은 샘플팩" not in system_prompt(lofi)  # 샘플팩이 없으면 그 부분이 없다


# ---------- API ----------

def as_json(samples):
    return [s.model_dump() for s in samples]


def test_track_sample_endpoint_and_history_text(client):
    pid = upload_lofi(client)
    pad = PACK[2].model_dump()
    r = client.post(f"/api/v1/projects/{pid}/tracks/t4/sample", json={"sample": pad})
    assert r.status_code == 200 and r.json()["note"] == "Pad 소리를 내 샘플 'Warm Pad C3'(으)로 바꿨어요"
    assert next(t for t in r.json()["project"]["tracks"] if t["id"] == "t4")["sample"]["name"] == "Warm Pad C3"
    r = client.post(f"/api/v1/projects/{pid}/tracks/t4/sample", json={"sample": None})
    assert r.json()["note"].startswith("Pad에서 내 샘플을 빼고")


def test_recommend_endpoint_lists_melodic_tracks(client):
    pid = upload_lofi(client)
    r = client.post(f"/api/v1/projects/{pid}/samples/recommend", json={"samples": as_json(PACK)})
    picks = r.json()
    assert set(picks) == {"t1", "t2", "t3", "t4", "t5"}
    assert picks["t4"][0]["name"] == "Warm Pad C3" and picks["t4"][0]["reason"] and picks["t4"][0]["pitch"] is None


def test_recommend_endpoint_lists_drum_samples_by_used_lane(client):
    pid = upload_lofi(client)
    picks = client.post(f"/api/v1/projects/{pid}/samples/recommend", json={"samples": as_json(PACK)}).json()["t1"]
    kicks = [p["name"] for p in picks if p["pitch"] == 36]
    assert sorted(kicks) == ["Kick 01", "Kick Punchy"]
    assert [p["name"] for p in picks if p["pitch"] == 42] == ["Closed Hat"]
    assert not any(p["name"] in ("Warm Pad C3", "Melody Loop 140 Am") for p in picks)  # 드럼 원샷만


def test_drum_recommend_seed_changes_only_the_order_of_ties():
    hats = [info(f"Hat {i:02}", "drum", None, drum="hat") for i in range(20)]
    named = [p.sample.name for p in recommend_drum(42, hats)]
    assert named == sorted(named)  # seed 없으면 이름 순 (use_sample 결과가 매번 같게)
    one, two = ([p.sample.name for p in recommend_drum(42, hats, seed=s)] for s in ("a", "b"))
    assert one != named and one != two and sorted(one) == named
    assert one == [p.sample.name for p in recommend_drum(42, hats, seed="a")]  # 같은 곡이면 늘 같다
    snare_lane = [p.sample.name for p in recommend_drum(38, [info("Clap", "drum", None, drum="clap"), info("Zed Snare", "drum", None, drum="snare")], seed="a")]
    assert snare_lane == ["Zed Snare", "Clap"]  # 딱 맞는 역할이 먼저


def test_snare_lane_takes_a_real_snare_before_a_rimshot():
    pack = [info("Rimshot - Delivery", "drum", None, drum="snare"), info("Clap", "drum", None, drum="clap"),
            info("Snare - Love", "drum", None, drum="snare")]
    for seed in "abcdefgh":  # 같은 1등이라 무작위로 림샷이 뽑히던 것 (2026-12-10)
        assert [p.sample.name for p in recommend_drum(38, pack, seed=seed)] == ["Snare - Love", "Rimshot - Delivery", "Clap"]
    assert recommend_drum(37, pack, seed="a")[0].sample.name == "Rimshot - Delivery"  # 사이드 스틱 레인엔 림샷


def test_drums_are_picked_by_sound_not_by_name():
    """같은 역할이면 무작위로 뽑아 거꾸로 돌린 하이햇이 열린 햇 자리에 왔다 ([듣기106])"""
    kits, sounds = drum_prints()
    hit = lambda name, role, like, **more: info(name, "drum", None, drum=role).model_copy(update={"hit": sounds[like].model_copy(update=more)})  # noqa: E731
    kit = lambda program: Track(id="t1", name="Drums", program=program, is_drum=True)  # noqa: E731
    kicks = [hit("Lofi Kick 1", "kick", kits["25"]["36"]), hit("a", "kick", kits["26"]["36"]), hit("Trap Kick", "kick", kits["28"]["36"])]
    for seed in "abcdef":
        assert recommend_drum(36, kicks, seed=seed, track=kit(26), genre="lofi")[0].sample.name == "a"
        assert recommend_drum(36, kicks, seed=seed, track=kit(25))[0].sample.name == "Lofi Kick 1"
    hats = [hit("Open Hat", "openhat", kits["26"]["46"], attack=.22), hit("b", "openhat", kits["26"]["46"], center=7000)]
    assert recommend_drum(46, hats, seed="a", track=kit(26))[0].sample.name == "b"  # 늦게 커지는 소리는 뒤로
    snares = [hit("c", "snare", "snare_soft", fade=.02), hit("d", "snare", "snare_soft", fade=.09)]  # 이름에 Rim이 없어도
    assert recommend_drum(37, snares, seed="a")[0].sample.name == "c" and recommend_drum(38, snares, seed="a", track=kit(24))[0].sample.name == "d"


def test_every_kit_lane_has_a_drum_print():
    kits, sounds = drum_prints()
    assert all(s in sounds for lanes in kits.values() for s in lanes.values()) and all(isinstance(h, Hit) for h in sounds.values())


def test_chat_passes_the_pack_to_the_tools(client):
    llm = FakeLLM(calls(("use_sample", {"track_ids": ["t2"]})), say("베이스를 내 샘플로 바꿨어요."))
    app.dependency_overrides[get_llm] = lambda: llm
    try:
        pid = upload_lofi(client)
        r = client.post(f"/api/v1/projects/{pid}/chat", json={"message": "베이스 내 샘플로", "samples": as_json(PACK)})
    finally:
        app.dependency_overrides.clear()
    body = r.json()
    assert body["steps"][0]["ok"], body["steps"]
    assert next(t for t in body["preview"]["tracks"] if t["id"] == "t2")["sample"]["name"] in ("Dark 808 C1", "Sub Bass F2")
    assert "사용자가 넣은 샘플팩" in llm.calls[0][0]["content"]


# ---------- 드럼 레인 ----------

def test_drums_get_a_sample_per_lane_and_keep_the_kit_elsewhere(lofi):
    # lofi 드럼: 36 킥 · 38 스네어 · 39 클랩 · 42 닫힌 햇 · 46 열린 햇 · 탐 · 49 크래시
    with library(PACK):
        r = run_tool(lofi, "use_sample", {"track_ids": ["t1"]})
    drums = track(r.project, "Drums")
    picked = {p: s.name for p, s in drums.drum_samples.items()}
    assert picked[36] == "Kick 01" and picked[39] == "Clap 02" and picked[42] == "Closed Hat"
    assert picked[38] == "Clap 02"  # 스네어 샘플이 없으면 클랩으로 대신
    assert not {46, 43, 45, 48, 49, 50} & set(picked)  # 맞는 샘플이 없는 레인은 킷 소리 그대로
    assert drums.notes == track(lofi, "Drums").notes and drums.program == track(lofi, "Drums").program
    assert "킥 'Kick 01'" in r.summary and "킷 소리 그대로" in r.summary


def test_only_the_lanes_asked_for_then_another_then_off(lofi):
    with library(PACK):
        kick = run_tool(lofi, "use_sample", {"track_ids": ["t1"], "pitches": [35, 36]}).project
        other = run_tool(kick, "use_sample", {"track_ids": ["t1"], "pitches": [36], "different": True}).project
        off = run_tool(other, "use_sample", {"track_ids": ["t1"], "sample": "none"})
    assert {p: s.name for p, s in track(kick, "Drums").drum_samples.items()} == {36: "Kick 01"}
    assert track(other, "Drums").drum_samples[36].name == "Kick Punchy"
    assert track(off.project, "Drums").drum_samples == {} and "킷 소리로 돌렸어요" in off.summary


def test_kit_or_builtin_sound_replaces_the_lane_sample(lofi):
    with library(PACK):
        sampled = run_tool(lofi, "use_sample", {"track_ids": ["t1"]}).project
    lane = run_tool(sampled, "set_drum_sound", {"track_id": "t1", "pitches": [36], "sound": "default"})
    assert 36 not in track(lane.project, "Drums").drum_samples and lane.changed_settings  # 고른 소리가 같아도 샘플을 뺐으니 바뀜
    kit = run_tool(sampled, "set_instrument", {"track_ids": ["t1"], "program": 25})
    assert track(kit.project, "Drums").drum_samples == {}


def test_drum_pack_without_fitting_roles_is_an_error_but_other_tracks_still_change(lofi):
    hats_only = [s for s in PACK if s.drum == "hat" or s.kind == "pad"]
    with library(hats_only):
        with pytest.raises(ToolError) as e:
            run_tool(lofi, "use_sample", {"track_ids": ["t1"], "pitches": [36]})
        assert e.value.code == "no_fitting_sample" and "닫힌 하이햇 1" in e.value.message
        r = run_tool(lofi, "use_sample", {"track_ids": ["t1", "t4"], "pitches": [36]})  # 패드는 바뀌고 킥은 못 바꿨다고 알림
    assert track(r.project, "Pad").sample is not None and "맞는 드럼 샘플이 없어요" in r.summary


def test_drum_sample_endpoint(client):
    pid = upload_lofi(client)
    kick = next(s for s in PACK if s.name == "Kick 01").model_dump()
    r = client.post(f"/api/v1/projects/{pid}/tracks/t1/drum-sample", json={"pitch": 36, "sample": kick})
    assert r.status_code == 200 and r.json()["note"] == "Drums 킥 소리를 내 샘플 'Kick 01'(으)로 바꿨어요"
    assert next(t for t in r.json()["project"]["tracks"] if t["id"] == "t1")["drum_samples"] == {"36": {"id": "kick-01", "name": "Kick 01", "leveled": False}}
    r = client.post(f"/api/v1/projects/{pid}/tracks/t1/drum-sample", json={"pitch": 36, "sample": None})
    assert r.json()["note"] == "Drums 킥에서 내 샘플을 빼고 킷 소리로 돌렸어요"


def test_picking_the_current_kit_removes_my_drum_samples(client):
    pid = upload_lofi(client)
    url = f"/api/v1/projects/{pid}/tracks/t1"
    for pitch, name in ((36, "Kick 01"), (42, "Closed Hat")):
        client.post(f"{url}/drum-sample", json={"pitch": pitch, "sample": next(s for s in PACK if s.name == name).model_dump()})
    kit = next(t for t in client.get(f"/api/v1/projects/{pid}").json()["tracks"] if t["id"] == "t1")["program"]
    r = client.post(f"{url}/instrument", json={"program": kit})
    assert r.status_code == 200 and r.json()["note"] == "Drums에서 내 샘플 2개를 빼고 킷 소리로 돌렸어요"
    assert next(t for t in r.json()["project"]["tracks"] if t["id"] == "t1")["drum_samples"] == {}
    assert client.post(f"{url}/instrument", json={"program": kit}).json()["note"] is None  # 샘플이 없으면 그대로


# ---------- 루프 리듬 → 하이햇 ----------

from app.tools.samples import Groove  # noqa: E402

# 140 BPM 2마디 하이햇 루프: 8분음표, 뒷박을 살짝 당겨 치고(0.49) 약하게, 마지막에 열린 햇
HAT_LOOP = info("Hat Loop 140", "loop", None, length=3.4).model_copy(update={"groove": Groove(
    bpm=140, beats=8, hits=[(round(i * 0.5 - (0.01 if i % 2 else 0), 3), 80 if i % 2 else 115, 1 if i == 15 else 0) for i in range(16)],
)})


def test_groove_from_loop_makes_a_hats_track_with_the_loop_feel(lofi):
    with library([*PACK, HAT_LOOP]):
        r = run_tool(lofi, "groove_from_loop", {"sample": "hat loop"})
    hats = r.project.tracks[-1]
    assert hats.is_drum and hats.name == "Hats" and r.changed_notes == len(hats.notes)
    starts = sorted(n.start for n in hats.notes)
    assert starts[:3] == [0.0, 0.49, 1.0] and len(hats.notes) == 16 * 8  # 16마디 곡 = 2마디 루프 8번, 당겨 친 0.49 그대로
    assert {n.velocity for n in hats.notes} == {80, 115} and sum(n.pitch == 46 for n in hats.notes) == 8
    assert "8번 되풀이" in r.summary and "격자에 맞추지 않음" in r.summary


def test_groove_into_an_existing_drum_track_replaces_only_the_hats(lofi):
    with library([HAT_LOOP]):
        r = run_tool(lofi, "groove_from_loop", {"track_id": "t1", "bars": [1, 4]})  # 리듬 있는 루프가 하나뿐이라 이름 없이
    before, after = track(lofi, "Drums"), track(r.project, "Drums")
    assert [n for n in after.notes if n.pitch not in (42, 44, 46)] == [n for n in before.notes if n.pitch not in (42, 44, 46)]
    assert sorted(n.start for n in after.notes if n.pitch in (42, 46) and n.start < 16)[:2] == [0.0, 0.49]
    assert [n for n in after.notes if n.start >= 16 and n.pitch in (42, 46)] == [n for n in before.notes if n.start >= 16 and n.pitch in (42, 46)]


def test_groove_needs_a_loop_and_asks_when_there_are_several(lofi):
    with library(PACK), pytest.raises(ToolError) as e:
        run_tool(lofi, "groove_from_loop", {})
    assert e.value.code == "no_loops"
    other = HAT_LOOP.model_copy(update={"id": "other", "name": "Shaker Loop 90"})
    with library([HAT_LOOP, other]), pytest.raises(ToolError) as e:
        run_tool(lofi, "groove_from_loop", {})
    assert e.value.code == "ambiguous_sample" and "Shaker Loop 90" in e.value.message
    with library([HAT_LOOP]):
        assert "Hat Loop 140(루프 · 리듬 140 BPM)" in system_prompt(lofi)


# ---------- 루프를 오디오로 ----------

def test_add_loop_makes_an_audio_track_that_fits_the_song_tempo(lofi):
    with library([*PACK, HAT_LOOP]):
        r = run_tool(lofi, "add_loop", {"sample": "hat loop"})
    loop = r.project.tracks[-1]
    assert loop.audio is not None and loop.notes == [] and not loop.is_drum and r.changed_settings
    assert (loop.audio.sample.name, loop.audio.bpm, loop.audio.beats, loop.audio.start, loop.audio.end) == ("Hat Loop 140", 140, 8, 0, 64)
    assert "타격마다 잘라" in r.summary and "음높이는 그대로" in r.summary and "MIDI로 내보내면 빠져요" in r.summary  # 리듬 루프(음 높이 없음)
    melodic = HAT_LOOP.model_copy(update={"id": "m", "name": "Keys Loop 140", "root": 60})
    with library([melodic]):
        m = run_tool(lofi, "add_loop", {})
    assert "40% 느리게" in m.summary and "8.8반음 낮게" in m.summary and "키와 어긋날" in m.summary
    assert role_of(loop) is None
    with library([HAT_LOOP]):
        assert "오디오 루프 'Hat Loop 140' · 140 BPM · 1~16마디 · 음표 없음" in system_prompt(r.project)


def test_audio_tracks_stay_out_of_midi_but_count_for_song_length(lofi):
    from app.midi_io.convert import midi_bytes_to_project, project_to_midi_bytes
    with library([HAT_LOOP]):
        r = run_tool(lofi, "add_loop", {"bars": [17, 20]})  # 곡(16마디) 뒤에 4마디
    assert r.project.bar_count == 20
    back = midi_bytes_to_project(project_to_midi_bytes(r.project))
    assert [t.name for t in back.tracks] == [t.name for t in lofi.tracks]  # 오디오 트랙은 MIDI에 없다


def test_add_loop_needs_a_loop_with_tempo(lofi):
    with library(PACK), pytest.raises(ToolError) as e:
        run_tool(lofi, "add_loop", {})
    assert e.value.code == "no_loops"


def test_new_tracks_are_laid_with_my_samples_and_a_redo_fills_new_lanes(lofi):
    # "내가 가진 샘플로 확실하게, 드럼 소리라던지" (2026-12-06): 말하지 않아도 새로 까는 트랙은 샘플팩 소리로
    with library(PACK):
        drums = run_tool(lofi, "generate_drums", {"style": "pop"})
        bass = run_tool(lofi, "generate_bassline", {})
    made = [t for t in drums.project.tracks if t.id not in {x.id for x in lofi.tracks}]
    lanes = {p: s.name for t in made for p, s in t.drum_samples.items()}
    assert {lanes[p] for p in (35, 36) if p in lanes} <= {"Kick 01", "Kick Punchy"} and any(p in lanes for p in (35, 36))
    assert any(lanes.get(p) == "Closed Hat" for p in (42, 44))
    assert "소리는 내 샘플로" in drums.summary
    new_bass = next(t for t in bass.project.tracks if t.id not in {x.id for x in lofi.tracks})
    assert new_bass.sample is not None and new_bass.sample.name in {"Dark 808 C1", "Sub Bass F2"}
    assert f"'{new_bass.sample.name}'" in bass.summary

    # 다시 깔면 고른 샘플은 그대로, 새로 생긴 레인만 채운다
    kick = next(t for t in made if t.drum_samples)
    with library(PACK):
        redo = run_tool(drums.project, "generate_drums", {"track_id": kick.id, "version": 2})
    again = next(t for t in redo.project.tracks if t.id == kick.id)
    assert all(again.drum_samples[p] == s for p, s in kick.drum_samples.items())

    # 샘플팩이 없거나 맞는 종류가 없으면 예전처럼 킷 · GM 악기
    plain = run_tool(lofi, "generate_drums", {"style": "pop"})
    assert not any(t.drum_samples for t in plain.project.tracks) and "내 샘플" not in plain.summary
    with library([s for s in PACK if s.kind != "bass"]):
        no_bass = run_tool(lofi, "generate_bassline", {})
    assert all(t.sample is None for t in no_bass.project.tracks)
    with library(PACK):  # 악기를 말했으면 그 악기 그대로
        organ = run_tool(lofi, "generate_chords", {"program": 16})
    assert all(t.sample is None for t in organ.project.tracks if t.id not in {x.id for x in lofi.tracks})


def test_arrange_swaps_the_genre_default_instrument_for_my_sample_but_keeps_a_named_one(lofi):
    # 로파이 반주의 기본 악기(피아노)는 장르가 고른 것 — 사용자가 말한 악기가 아니라 내 샘플로 (브라우저 [듣기15], 2026-12-06)
    song = lofi.model_copy(update={"tracks": [t for t in lofi.tracks if t.name in ("Rhodes", "Lead")]})
    with library(PACK):
        auto = run_tool(song, "arrange", {"style": "lofi", "parts": [{"role": "bass"}, {"role": "keys"}]})
        named = run_tool(song, "arrange", {"style": "lofi", "parts": [{"role": "keys", "program": 16}]})
    made = [t for t in auto.project.tracks if t.id not in {x.id for x in song.tracks}]
    assert made and all(t.sample is not None for t in made)
    assert all(t.sample is None for t in named.project.tracks if t.id not in {x.id for x in song.tracks})


def test_a_percussion_layer_comes_only_from_my_percussion_samples(lofi):
    # "샘플팩 퍼커션으로 한 겹 더" (2026-12-06): 퍼커션 원샷이 있으면 Perc 트랙(레인 63)을 그 샘플로, 없으면 깔지 않는다
    conga = info("Perc Conga", "drum", None, length=0.3, brightness=0.5, drum="perc")
    with library([*PACK, conga]):
        r = run_tool(lofi, "generate_drums", {"style": "pop"})
    perc = next(t for t in r.project.tracks if t.name == "Perc")
    assert {n.pitch for n in perc.notes} == {63} and perc.drum_samples[63].name == "Perc Conga"
    assert all(n.start % 4 >= 0.5 for n in perc.notes)  # 마디 첫 박은 킥 자리라 비운다
    assert "퍼커션 'Perc Conga'" in r.summary
    with library(PACK):
        plain = run_tool(lofi, "generate_drums", {"style": "pop"})
    assert not any(n.pitch == 63 for t in plain.project.tracks for n in t.notes)


def stem(set_name, role, bpm, hits, beats=8.0):
    """소리별로 나뉜 드럼 루프 하나 (브라우저 analyze.ts grooveOf가 보내는 이름표)."""
    return info(f"{set_name} {role}", "loop", None, length=beats * 60 / bpm).model_copy(update={"groove": Groove(
        bpm=bpm, beats=beats, hits=[(b, 100, 1 if role == "openhat" else 0) for b in hits], role=role, set=set_name)})


def test_my_split_drum_loop_lays_its_rhythm_with_my_one_shots(lofi):
    # "요즘 실제 연주자 말고 DJ로 전자드럼, 힙합 장르" (2026-12-06): 샘플팩의 나뉜 드럼 루프에서 소리마다 치는 자리를 읽어 그대로
    beat = [stem("Bounce Drum Loop - 84 BPM", "kick", 84, [0, 0.75, 2.5, 4, 6.5]),
            stem("Bounce Drum Loop - 84 BPM", "snare", 84, [1, 3, 5, 7]),
            stem("Bounce Drum Loop - 84 BPM", "hat", 84, [i * 0.5 for i in range(16)])]
    with library([*PACK, *beat]):
        r = run_tool(lofi, "generate_drums", {"style": "boombap"})
    made = {t.name: t for t in r.project.tracks if t.id not in {x.id for x in lofi.tracks}}
    assert sorted(n.start for n in made["Kick"].notes if n.start < 8) == [0, 0.75, 2.5, 4, 6.5]
    assert sorted(n.start for n in made["Snare"].notes if n.start < 8) == [1, 3, 5, 7]
    assert made["Kick"].drum_samples[36].name in {"Kick 01", "Kick Punchy"}  # 소리는 내 원샷
    assert "내 드럼 루프 'Bounce Drum Loop - 84 BPM'의 리듬" in r.summary and r.checks == []

    # 두 배 템포 세트(트랩 168)는 박을 반으로 — 84 곡에서 같은 시간에 같은 자리
    fast = [s.model_copy(update={"groove": s.groove.model_copy(update={"bpm": 168.0, "set": "Fast 168",
                                                                       "hits": [(b * 2, v, o) for b, v, o in s.groove.hits], "beats": 16.0})})
            for s in beat]
    with library([*PACK, *fast]):
        half = run_tool(lofi, "generate_drums", {"style": "trap"})
    kick = next(t for t in half.project.tracks if t.name == "Kick")
    assert sorted(n.start for n in kick.notes if n.start < 8) == [0, 0.75, 2.5, 4, 6.5]

    # 드러머 장르(록) · 템포가 먼 세트 · 킥이 없는 세트는 예전처럼
    with library([*PACK, *beat]):
        rock = run_tool(lofi, "generate_drums", {"style": "rock"})
        far = run_tool(lofi.model_copy(update={"tempo": 120.0}), "generate_drums", {"style": "boombap"})
    assert "내 드럼 루프" not in rock.summary and "내 드럼 루프" not in far.summary
    with library([*PACK, *beat[1:]]):
        assert "내 드럼 루프" not in run_tool(lofi, "generate_drums", {"style": "boombap"}).summary

    # 장르 폴더가 맞는 세트를 먼저 (템포가 조금 더 멀어도)
    trap = [s.model_copy(update={"groove": s.groove.model_copy(update={"set": "Trap Set", "genre": "trap"})}) for s in beat]
    lofi_set = [s.model_copy(update={"groove": s.groove.model_copy(update={"set": "Lofi Set", "genre": "lofi", "bpm": 90.0})}) for s in beat]
    with library([*PACK, *trap, *lofi_set]):
        assert "'Lofi Set'" in run_tool(lofi, "generate_drums", {"style": "lofi"}).summary


def test_loop_genre_guesses_from_tempo_and_snare_spots_when_the_folder_says_nothing():
    from app.generate.drums import BACKBEAT, loop_genre
    # 힙합 팩은 장르 폴더가 없어 70세트 중 58세트가 장르 모름이었다 (2026-12-10)
    half = [stem("Fast 145", "kick", 145, [0, 2.75, 4]), stem("Fast 145", "snare", 145, [2, 6])]
    back = [stem("Slow 88", "kick", 88, [0, 2.5]), stem("Slow 88", "clap", 88, [1, 3, 5, 7])]
    assert loop_genre(half) == "trap" and loop_genre(back) == BACKBEAT
    assert loop_genre([stem("Mid 115", "kick", 115, [0]), stem("Mid 115", "snare", 115, [1, 3])]) is None  # 어느 쪽도 아니면 모름
    said = [s.model_copy(update={"groove": s.groove.model_copy(update={"genre": "pop"})}) for s in half]
    assert loop_genre(said) == "pop"  # 폴더에 적힌 장르가 먼저


def test_half_time_loops_are_only_for_trap(lofi):
    """팝 100 BPM에 스네어가 3박에만 나오는 루프가 뽑혀 "팝은 너무 트랩같은데??" (2026-12-20)."""
    from app.generate.drums import loop_drums
    half = [stem("A Half 100", "kick", 100, [0, 2.75, 4]), stem("A Half 100", "snare", 100, [2, 6]), stem("A Half 100", "hat", 100, [0, 1])]
    back = [stem("B Back 108", "kick", 108, [0, 2.5]), stem("B Back 108", "clap", 108, [1, 3, 5, 7]), stem("B Back 108", "hat", 108, [0, 1])]
    fast = [stem("C Fast 200", "kick", 200, [0, 4]), stem("C Fast 200", "snare", 200, [2, 6]), stem("C Fast 200", "hat", 200, [0, 2])]  # 반으로 읽으면 2 · 4박
    # 두 마디에 한 번만 치는 스네어 · 햇이 없는 세트도 안 쓴다 (172 BPM J-POP, [듣기82])
    slow = [stem("D Slow 100", "kick", 100, [0]), stem("D Slow 100", "snare", 100, [3]), stem("D Slow 100", "hat", 100, [0, 1])]
    bare = [s.model_copy(update={"groove": s.groove.model_copy(update={"set": "E Bare"})}) for s in back[:2]]
    song = lofi.model_copy(update={"tempo": 100.0})
    picked = lambda style, sets: {made[1].loop for v in range(1, 5) if (made := loop_drums(song, 0, 16, style, v, sets))}
    for style in ("pop", "house", "boombap", "lofi"):
        assert picked(style, [*half, *back]) == {"B Back 108"}
        assert picked(style, [*half, *slow, *bare]) == set()  # 그것뿐이면 드러머 연주 · 패턴으로
    assert picked("pop", fast) == {"C Fast 200"}
    assert "A Half 100" in picked("trap", [*half, *back])


def test_auto_pick_avoids_effects_and_follows_genre(lofi):
    """실제 샘플팩에서 효과음 · 타악기가 반주로, 808이 로파이 베이스로, 총 장전 소리가 햇으로 뽑히던 것 (2026-12-15)."""
    rhodes, bass, pad = (track(lofi, n) for n in ("Rhodes", "Bass", "Pad"))
    root = sum(rhodes.pitch_range) // 2
    keys = [info("Temple Impact", "keys", root, 4.7), info("FX - Skid", "keys", root, 3), info("KEYS Soft", "keys", root + 9, 3)]
    assert recommend(rhodes, lofi.tempo, keys)[0].sample.name == "KEYS Soft"
    assert len(recommend(rhodes, lofi.tempo, keys)) == 3  # 빼지는 않는다
    tones = [info("KEYS Bright", "keys", root, 3, brightness=0.9), info("KEYS Warm", "keys", root, 3, brightness=0.2)]
    assert recommend(rhodes, lofi.tempo, tones, genre="lofi")[0].sample.name == "KEYS Warm"
    low = sum(bass.pitch_range) // 2
    lows = [info("808 Long", "bass", low, 3, brightness=0), info("BASS Moog", "bass", low, 3, brightness=0.1)]
    assert recommend(bass, lofi.tempo, lows, genre="lofi")[0].sample.name == "BASS Moog"
    assert recommend(bass, lofi.tempo, lows, genre="trap")[0].sample.name == "808 Long"
    mid = sum(pad.pitch_range) // 2
    pads = [info("PAD Swell", "pad", mid, 12), info("PAD Blip", "pad", mid, 0.6)]
    assert recommend(pad, lofi.tempo, pads)[0].score - recommend(pad, lofi.tempo, pads)[1].score >= 20
    hats = [info("Gun Cock", "drum", None, drum="hat"), info("Hihat (Lock)", "drum", None, drum="hat")]
    kicks = [info("Kick (Super)", "drum", None, drum="kick"), info("Lofi Kick 1", "drum", None, drum="kick")]
    for seed in "abcdef":
        assert recommend_drum(42, hats, seed=seed)[0].sample.name == "Hihat (Lock)"
        assert recommend_drum(36, kicks, seed=seed, genre="lofi")[0].sample.name == "Lofi Kick 1"


def test_new_samples_play_at_heard_loudness_and_old_songs_keep_theirs():
    """새로 고른 멜로디 · 화음 샘플만 들리는 크기로 (leveled). 예전 곡의 저장 파일에는 표시가 없어 그대로다."""
    old = Track.model_validate({"id": "t1", "name": "Lead", "sample": {"id": "a", "name": "Old"}})
    assert old.sample.leveled is False
    lead = info("LEAD New C4", "lead", 60, length=2.0, sustained=True)
    song = Project(id="p", name="p", tracks=[Track(id="t1", name="Lead", program=80, program_set=True, notes=[Note(pitch=72, start=i, duration=0.9) for i in range(8)])])
    with library([lead]):
        picked, _ = auto_samples(song, ["t1"])
        asked = run_tool(song, "use_sample", {"track_ids": ["t1"], "sample": "LEAD New C4"}).project
    assert picked.tracks[0].sample.leveled and asked.tracks[0].sample.leveled


def toned(name, kind, root=60, **t):
    return info(name, kind, root, length=8, sustained=True).model_copy(
        update={"tone": Tone(**{"attack": .1, "decay": 5, "hz": 400, "noise": .02, "motion": 3, "width": -6, **t})})


def test_character_picks_the_nearest_playable_sound():
    chord = Track(id="p", name="Pad", program=89, notes=[Note(pitch=60, start=b, duration=4, velocity=80) for b in (0, 4, 8)])  # 120 BPM: 2초
    pads = [toned("PAD Dark", "pad", hz=200), toned("PAD Bright", "pad", hz=900), toned("PAD Slow", "pad", hz=100, attack=4),
            toned("PAD Short", "pad", hz=90, decay=.3), info("PAD Old", "pad", 60, 8, True)]
    first = lambda **want: recommend(chord, 120, pads, want=Character(**want))[0].sample.name  # noqa: E731
    assert first(bright=1) == "PAD Dark" and first(bright=5) == "PAD Bright"  # 더 어두워도 2초 안에 안 커지는 · 꺼지는 패드는 아니다
    assert {p.sample.name for p in recommend(chord, 120, pads, want=Character(bright=1))} == {p.name for p in pads}  # 후보는 그대로 다 돌려준다
    assert recommend(chord, 120, pads)[0].sample.name not in ("PAD Slow", "PAD Short")  # 성격을 안 적어도
    old = [s.model_copy(update={"tone": None}) for s in pads]  # 아직 다시 분석하지 않은 샘플
    assert recommend(chord, 120, old, want=Character(bright=1)) == recommend(chord, 120, old)


def test_character_is_heard_at_the_played_pitch():
    high = Track(id="p", name="Pad", program=89, notes=[Note(pitch=60, start=0, duration=4, velocity=80)])
    low_root, same = toned("PAD Low", "pad", 48, hz=300), toned("PAD Same", "pad", 60, hz=400)  # 한 옥타브 올려 치면 300 → 600Hz
    assert recommend(high, 120, [low_root, same], want=Character(bright=5))[0].sample.name == "PAD Low"


def test_arrange_takes_character_from_the_genre_then_the_llm():
    like = lambda name, **t: toned(name, "pad").model_copy(update={"tone": sounds_like("95", **t)})  # noqa: E731
    pack = [like("PAD Dark", hz=200, motion=5), like("PAD Bright", hz=900, motion=3), toned("PLUCK A", "pluck", 72)]
    tune = Project(id="c", name="c", tempo=142, tracks=[Track(id="m", name="Melody", program=81, notes=[
        Note(pitch=p, start=i * 2, duration=1.5, velocity=90) for i, p in enumerate([72, 75, 79, 75, 72, 70, 67, 72] * 2)])])

    def pad(tone=None):
        parts = [{"role": r} for r in ("drums", "bass", "keys", "arp")] + [{"role": "pad", **({"tone": tone} if tone else {})}]
        with library(pack):
            done = run_tool(tune, "arrange", {"style": "trap", "parts": parts})
        return next(t for t in done.project.tracks if t.name == "Pad").sample.name

    assert pad() == "PAD Dark" and pad({"bright": 5, "moving": 1}) == "PAD Bright"
    with pytest.raises(ToolError):
        pad({"bright": 9})


def test_opposite_moods_do_not_share_a_sound_when_every_box_is_filled():
    """LLM은 여섯 칸을 다 채운다 — 똑같이 세었더니 밝은 K-POP과 어두운 K-POP의 패드가 같았다 (Haiku 10곡, 2026-12-26)"""
    chord = Track(id="p", name="Pad", program=89, notes=[Note(pitch=60, start=0, duration=4, velocity=80)])
    pads = [toned("PAD Dark", "pad", hz=200, motion=8, width=-9), toned("PAD Middle", "pad", hz=450, motion=4, width=0),
            toned("PAD Bright", "pad", hz=700, motion=2, width=-12)]
    bright = Character(bright=5, long=4, moving=3, rough=1, slow=3, wide=4)
    dark = Character(bright=1, long=4, moving=2, rough=3, slow=3, wide=4)
    assert recommend(chord, 120, pads, want=bright)[0].sample.name == "PAD Bright"
    assert recommend(chord, 120, pads, want=dark)[0].sample.name == "PAD Dark"
    song = Project(id="s", name="s", tempo=120, tracks=[chord, chord.model_copy(update={"id": "q", "sample": SampleRef(id="pad-dark", name="PAD Dark")})])
    assert recommend(chord, 120, pads, project=song, want=dark)[0].sample.name != "PAD Dark"  # 다른 트랙이 쓰는 소리는 피한다


def test_rock_keeps_its_own_drums(lofi):
    """샘플 드럼과 견줘 들어 보고 앱 드럼을 기본으로 ("록은 아직 가쪽이 괜찮은거같아", [듣기113]). 말하면 샘플로 바꿀 수 있다. 2 · 4박에 햇이 없는 연주는 안 고른다"""
    from app.generate.grooves import _limps, candidates
    assert candidates("rock", 136) and not any(_limps(g) for g in candidates("rock", 136))
    with library([info("Boom", "drum", None, drum="kick"), info("Tik", "drum", None, drum="perc")]):
        made = run_tool(lofi, "arrange", {"style": "rock", "parts": [{"role": "drums"}, {"role": "bass"}, {"role": "keys"}]}).project
        new = [t for t in made.tracks if t.id not in {x.id for x in lofi.tracks}]
        kick = next(t for t in new if t.name.startswith("Kick"))
        asked = run_tool(made, "use_sample", {"track_ids": [kick.id]}).project
    assert not any(t.drum_samples for t in new) and "Perc" not in {t.name for t in new}
    assert next(t for t in asked.tracks if t.id == kick.id).drum_samples
