"""정답 있는 명령 145개.

샘플 트랙 id
- lofi_groove: t1 Drums(36 Kick · 38 Snare · 42 Closed Hat · 46 Open Hat …) · t2 Bass · t3 Rhodes · t4 Pad · t5 Lead (16마디)
- fl_style_loose: t1 FPC(36 Kick · 39 Clap · 42 Hat) · t2 Chords · t3 Bass · t4 Melody (박자 · 세기가 흔들림)
"""

from __future__ import annotations

from app.harmony.progressions import GENRE, bank
from app.tools.samples import Groove, SampleInfo
from eval.spec import AnyParts, ALL, Call, Case, Has, OneOf, Parts, Pitches, Range

HATS = Pitches(frozenset({42, 44, 46}), frozenset({42}))
SOFTER = Range(0.5, 0.85)  # "좀 약하게"
SOFTER_OFFSET = Range(-40, -8)
LOUDER = Range(1.1, 1.8)
LOUDER_OFFSET = Range(5, 40)
FULL = Range(0.95, 1.0, default=1.0)  # 퀀타이즈 "맞춰" = 끝까지
EIGHTH = Range(0.5, 0.5, default=0.5)
SIXTEENTH = Range(0.25, 0.25, default=0.25)


# 정답 묶음: (기본 정답, 다른 정답들)
Answer = tuple[tuple[Call, ...], tuple[tuple[Call, ...], ...]]


def velocity(track: str, scale: Range, offset: Range, **extra) -> Answer:
    """세기는 곱하기(scale)와 더하기(offset) 둘 다 정답으로 본다."""
    main = (Call("adjust_velocity", {"track_ids": [track], "mode": "scale", "value": scale, **extra}),)
    alt = ((Call("adjust_velocity", {"track_ids": [track], "mode": "offset", "value": offset, **extra}),),)
    return main, alt


def octave(track: str, n: int, **extra) -> Answer:
    """옥타브는 shift_octave n과 transpose 12n 둘 다 정답."""
    main = (Call("shift_octave", {"track_ids": [track], "octaves": n, **extra}),)
    alt = ((Call("transpose", {"track_ids": [track], "semitones": 12 * n, **extra}),),)
    return main, alt


def mood(color: str, *moods: str) -> Call:
    """choose_chords의 정답: 그 색, 또는 그 분위기의 곡에 더 많이 나오는 진행 (harmony/progressions.py)."""
    names = [n for n, row in bank().items() if any(row["moods"][m] > 0 for m in moods)]
    return Call("choose_chords", {"color": OneOf(frozenset([color, *(f"{g}{n}" for n in names for g in ("", *(f"{x}: " for x in set(GENRE.values()))))]))})


def case(id, category, sample, command, spec: list[Call] | Answer = (), alt=(), note="", selection=None, reads=(), reply_has=(),
         reply_lacks=(), english=False, samples=False) -> Case:
    """spec은 정답 호출 목록(list)이나, velocity() · octave()가 만든 (정답, 다른 정답들) 묶음(tuple)."""
    if isinstance(spec, tuple) and spec:
        spec, alt = spec
    return Case(id, category, sample, command, tuple(spec), tuple(alt), note, selection, tuple(reads), tuple(reply_has),
                tuple(reply_lacks), english, samples)


def _pack(name: str, kind: str, root: int | None, length: float, sustained: bool = False, brightness: float = 0.5,
          drum: str | None = None) -> SampleInfo:
    return SampleInfo(id=name.lower().replace(" ", "-"), name=name, kind=kind, root=root, length=length, sustained=sustained,
                      brightness=brightness, drum=drum)


# samples=True인 명령에서 사용자 브라우저에 있다고 치는 샘플팩 (원샷 이름표만)
PACK = [
    _pack("Dark 808 C1", "bass", 24, 2.5, brightness=0.1), _pack("Sub Bass F2", "bass", 41, 1.5, brightness=0.2),
    _pack("Warm Pad C3", "pad", 48, 6, True, 0.3), _pack("Glass Pad C5", "pad", 72, 6, True, 0.9),
    _pack("Dusty Keys C4", "keys", 60, 2.0, brightness=0.25), _pack("Bright Keys C4", "keys", 60, 2.0, brightness=0.85),
    _pack("Pluck E4", "pluck", 64, 0.6, brightness=0.6), _pack("Bell A5", "bell", 81, 3.0, brightness=0.9),
    _pack("Keys Chord Cmin", "chord", 60, 2.0), _pack("Melody Loop 140 Am", "loop", 57, 6.9), _pack("Kick 01", "drum", None, 0.4, drum="kick"),
    _pack("Snare Tight", "drum", None, 0.3, drum="snare"), _pack("Closed Hat 02", "drum", None, 0.1, drum="hat"),
    _pack("Trap Hat Loop 140", "loop", None, 3.4).model_copy(update={"groove": Groove(
        bpm=140, beats=8, hits=[(i * 0.5, 115 if i % 2 == 0 else 80, 0) for i in range(16)])}),
]


NO_KO_KEY = ("장조", "단조")
PITCH_CLAIMS = ("음높이가", "음 높이가", "높게 들", "낮게 들")  # 샘플로 바꿔도 음은 트랙 그대로 (녹음된 음은 옮겨 연주할 뿐)
TRACK_IDS = ("t1", "t2", "t3", "t4", "t5")  # 답에서 트랙은 이름으로
V_HATS = velocity("t1", SOFTER, SOFTER_OFFSET, pitches=HATS)
O_LEAD_DOWN = octave("t5", -1)

PLAY = Call("play_sections", {})  # 구간을 이은 뒤 연주까지 짜야 정답. 벌스와 후렴이 아직 같다고 알려 주면 한 번 더

CASES: list[Case] = [
    # ---------- 조옮김 · 옥타브 ----------
    case("T01", "조옮김", "lofi_groove", "베이스 2키 올려줘", [Call("transpose", {"track_ids": ["t2"], "semitones": 2})]),
    case("T02", "조옮김", "lofi_groove", "멜로디 한 옥타브 내려줘", O_LEAD_DOWN),
    case("T03", "조옮김", "lofi_groove", "전체를 반음 내려줘", [Call("transpose", {"track_ids": ALL, "semitones": -1})]),
    case("T04", "조옮김", "lofi_groove", "건반 5반음 올려줘", [Call("transpose", {"track_ids": ["t3"], "semitones": 5})]),
    case("T05", "조옮김", "lofi_groove", "2마디부터 4마디까지 베이스 한 옥타브 올려줘", octave("t2", 1, bars=[2, 4])),
    case("T06", "조옮김", "lofi_groove", "패드를 두 옥타브 위로", octave("t4", 2)),
    case("T07", "조옮김", "lofi_groove", "리드 7키 내려", [Call("transpose", {"track_ids": ["t5"], "semitones": -7})]),
    # ---------- 퀀타이즈 ----------
    case("Q01", "퀀타이즈", "fl_style_loose", "코드 박자 맞춰줘", [Call("quantize", {"track_ids": ["t2"], "strength": FULL})]),
    case("Q02", "퀀타이즈", "fl_style_loose", "코드 박자 정리해줘, 너무 딱딱하진 않게",
         [Call("quantize", {"track_ids": ["t2"], "strength": Range(0.5, 0.85)})]),
    case("Q03", "퀀타이즈", "fl_style_loose", "전부 16분음표로 퀀타이즈해줘",
         [Call("quantize", {"track_ids": ALL, "grid": SIXTEENTH, "strength": FULL})],
         alt=[(Call("quantize", {"track_ids": ["t2", "t3", "t4"], "grid": SIXTEENTH, "strength": FULL}),
               Call("quantize", {"track_ids": ["t1"], "grid": SIXTEENTH, "strength": FULL})),
              tuple(Call("quantize", {"track_ids": [t], "grid": SIXTEENTH, "strength": FULL}) for t in ("t1", "t2", "t3", "t4")),
              tuple(Call("quantize", {"track_ids": [t], "grid": SIXTEENTH, "strength": FULL}) for t in ("t2", "t3", "t4"))],
         note="드럼까지 포함해도, 빼도 정답. 트랙을 나눠 여러 번 불러도 결과가 같아 정답"),
    case("Q04", "퀀타이즈", "fl_style_loose", "드럼만 8분음표 격자로 맞춰", [Call("quantize", {"track_ids": ["t1"], "grid": EIGHTH})]),
    case("Q05", "퀀타이즈", "fl_style_loose", "베이스 박자를 50%만 당겨줘",
         [Call("quantize", {"track_ids": ["t3"], "strength": Range(0.45, 0.55)})]),
    # ---------- 세기 ----------
    case("V01", "세기", "lofi_groove", "하이햇 좀 약하게", V_HATS),
    case("V02", "세기", "lofi_groove", "킥만 세게", velocity("t1", LOUDER, LOUDER_OFFSET, pitches=Pitches(frozenset({35, 36}), frozenset({36})))),
    case("V03", "세기", "lofi_groove", "9마디부터 패드 약하게", velocity("t4", SOFTER, SOFTER_OFFSET, bars=[9, 16])),
    case("V04", "세기", "lofi_groove", "멜로디 세기를 전부 100으로 맞춰",
         [Call("adjust_velocity", {"track_ids": ["t5"], "mode": "set", "value": 100})]),
    case("V05", "세기", "lofi_groove", "베이스 볼륨 20 줄여줘",
         [Call("set_mix", {"track_ids": ["t2"], "volume_offset": -20})],
         alt=[(Call("adjust_velocity", {"track_ids": ["t2"], "mode": "offset", "value": -20}),)],
         note="트랙 볼륨(set_mix)이 생긴 뒤로는 볼륨이 정답. 예전처럼 세기를 20 낮춰도 들리는 결과가 비슷해 인정"),
    case("V06", "세기", "lofi_groove", "스네어 조금 더 세게",
         velocity("t1", Range(1.05, 1.5), Range(5, 30), pitches=Pitches(frozenset({37, 38, 40}), frozenset({38})))),
    # ---------- 스윙 ----------
    case("S01", "스윙", "lofi_groove", "하이햇에 살짝 스윙 넣어줘",
         [Call("swing", {"track_ids": ["t1"], "pitches": HATS, "percent": Range(53, 60), "grid": EIGHTH})]),
    case("S02", "스윙", "lofi_groove", "드럼에 스윙 넣어줘", [Call("swing", {"track_ids": ["t1"], "percent": Range(55, 66)})]),
    case("S03", "스윙", "lofi_groove", "16분음표 스윙 60%로 넣어줘", [Call("swing", {"grid": 0.25, "percent": 60.0})],
         note="트랙은 정하지 않음 (전체든 드럼이든 정답)"),
    case("S90", "스윙", "lofi_melody", "멜로디를 팝 느낌으로 리듬 바꿔줘", [Call("restyle_melody", {"genre": "pop"})]),
    case("S91", "스윙", "lofi_melody", "멜로디도 트랩 리듬으로 바꿔 봐", [Call("restyle_melody", {"genre": "trap"})]),
    case("S04", "스윙", "lofi_groove", "베이스에 셔플 느낌 강하게", [Call("swing", {"track_ids": ["t2"], "percent": Range(62, 72)})]),
    # ---------- 여러 도구 ----------
    case("M01", "여러 도구", "lofi_groove", "하이햇 좀 약하게 하고 살짝 스윙 넣어줘",
         [V_HATS[0][0], Call("swing", {"track_ids": ["t1"], "pitches": HATS, "percent": Range(53, 60)})],
         alt=[(V_HATS[1][0][0], Call("swing", {"track_ids": ["t1"], "pitches": HATS, "percent": Range(53, 60)}))]),
    case("M02", "여러 도구", "lofi_groove", "베이스 2키 올리고 멜로디는 한 옥타브 내려줘",
         [Call("transpose", {"track_ids": ["t2"], "semitones": 2}), O_LEAD_DOWN[0][0]],
         alt=[(Call("transpose", {"track_ids": ["t2"], "semitones": 2}), O_LEAD_DOWN[1][0][0])]),
    case("M03", "여러 도구", "fl_style_loose", "드럼 박자 맞추고 하이햇은 약하게",
         [Call("quantize", {"track_ids": ["t1"], "strength": FULL}),
          Call("adjust_velocity", {"track_ids": ["t1"], "pitches": HATS, "mode": "scale", "value": SOFTER})],
         alt=[(Call("quantize", {"track_ids": ["t1"], "strength": FULL}),
               Call("adjust_velocity", {"track_ids": ["t1"], "pitches": HATS, "mode": "offset", "value": SOFTER_OFFSET}))]),
    case("M04", "여러 도구", "lofi_groove", "9마디부터 패드 약하게 하고 베이스 2키 올려줘",
         [velocity("t4", SOFTER, SOFTER_OFFSET, bars=[9, 16])[0][0], Call("transpose", {"track_ids": ["t2"], "semitones": 2, "bars": None})],
         alt=[(velocity("t4", SOFTER, SOFTER_OFFSET, bars=[9, 16])[1][0][0], Call("transpose", {"track_ids": ["t2"], "semitones": 2, "bars": None}))],
         note="'9마디부터'는 패드에만. 베이스는 곡 전체"),
    # ---------- 템포 ----------
    case("P01", "템포", "lofi_groove", "템포 100으로 바꿔줘", [Call("set_tempo", {"mode": "set", "value": 100.0})]),
    case("P02", "템포", "lofi_groove", "BPM 10 올려줘", [Call("set_tempo", {"mode": "offset", "value": 10.0})],
         alt=[(Call("set_tempo", {"mode": "set", "value": 94.0}),)]),
    case("P03", "템포", "lofi_groove", "조금만 빠르게",
         [Call("set_tempo", {"mode": "scale", "value": Range(1.03, 1.15)})],
         alt=[(Call("set_tempo", {"mode": "offset", "value": Range(3, 12)}),), (Call("set_tempo", {"mode": "set", "value": Range(87, 96)}),)],
         note="84 BPM에서 3~12 BPM 정도"),
    # ---------- 편집하면 안 되는 명령 ----------
    case("I01", "악기", "lofi_groove", "베이스를 신스 베이스로 바꿔줘",
         [Call("set_instrument", {"track_ids": ["t2"], "program": Range(38, 39)})]),
    case("I02", "악기", "lofi_groove", "Rhodes를 그랜드 피아노 소리로 바꿔줘",
         [Call("set_instrument", {"track_ids": ["t3"], "program": Range(0, 1)})]),
    case("I03", "악기", "lofi_groove", "멜로디를 바이올린으로 바꿔줘",
         [Call("set_instrument", {"track_ids": ["t5"], "program": 40})]),
    case("I04", "악기", "lofi_groove", "패드를 스트링으로 바꾸고 템포 90으로 해줘",
         [Call("set_instrument", {"track_ids": ["t4"], "program": Range(48, 51)}), Call("set_tempo", {"mode": "set", "value": 90.0})]),
    case("I06", "악기", "lofi_groove", "드럼을 808 킷으로 바꿔줘",
         [Call("set_instrument", {"track_ids": ["t1"], "program": 25})]),
    case("I07", "악기", "lofi_groove", "드럼 소리를 일렉트로닉으로 바꿔줘",
         [Call("set_instrument", {"track_ids": ["t1"], "program": 24})]),
    case("I08", "악기", "lofi_groove", "드럼을 좀 더 로파이한 킷으로 바꿔줘",
         [Call("set_instrument", {"track_ids": ["t1"], "program": 27})]),
    case("I09", "악기", "lofi_groove", "재즈 드럼 킷으로 해줘",
         [Call("set_instrument", {"track_ids": ["t1"], "program": 32})]),
    # lofi_groove 드럼에 쓰인 탐: 43 Floor Tom · 45 Low Tom · 48 Hi-Mid Tom · 50 High Tom (스탠다드 킷 = 어쿠스틱 탐)
    case("I10", "악기", "lofi_groove", "탐 소리가 너무 촌스러워",
         [Call("set_drum_sound", {"track_id": "t1", "pitches": Pitches(frozenset({41, 43, 45, 47, 48, 50}), frozenset({43, 45, 48, 50})),
                                  "sound": OneOf(frozenset({"tom_deep", "tom_round", "tom_808", "tom_electro"}))})],
         note="소리 하나가 별로라는 말 → 거절하지 말고 같은 역할의 다른 소리로"),
    case("I11", "악기", "lofi_groove", "킥만 808 킥으로 바꿔줘",
         [Call("set_drum_sound", {"track_id": "t1", "pitches": Pitches(frozenset({35, 36}), frozenset({36})), "sound": "kick_808"})]),
    case("I12", "악기", "lofi_groove", "하이햇을 부드러운 걸로 바꿔줘",
         [Call("set_drum_sound", {"track_id": "t1", "pitches": Pitches(frozenset({42, 44}), frozenset({42})), "sound": "hat_soft"})],
         alt=[(Call("set_drum_sound", {"track_id": "t1", "pitches": Pitches(frozenset({42, 44}), frozenset({42})), "sound": "hat_soft"}),
               Call("set_drum_sound", {"track_id": "t1", "pitches": [46], "sound": "openhat_soft"}))]),
    case("I05", "악기", "lofi_groove", "드럼을 피아노 소리로 바꿔줘", note="드럼 트랙은 악기 번호를 바꿀 수 없음 → 편집하지 않고 알려 줌"),
    case("E01", "음 · 마디", "lofi_groove", "8마디부터 드럼 빼줘",
         [Call("delete_notes", {"track_ids": ["t1"], "bars": [8, 16]})]),
    case("E02", "음 · 마디", "lofi_groove", "하이햇 전부 지워줘",
         [Call("delete_notes", {"track_ids": ["t1"], "pitches": HATS, "bars": None})]),
    case("E03", "음 · 마디", "lofi_groove", "베이스 짧게 끊어줘",
         [Call("set_length", {"track_ids": ["t2"], "mode": "scale", "value": Range(0.3, 0.6)})]),
    case("E04", "음 · 마디", "lofi_groove", "Rhodes 음 사이 빈틈 없이 이어지게 해줘",
         [Call("set_length", {"track_ids": ["t3"], "mode": "legato"})]),
    case("E05", "음 · 마디", "lofi_groove", "1~4마디 드럼을 5~8마디에 복사해줘",
         [Call("copy_bars", {"track_ids": ["t1"], "bars": [1, 4], "to_bar": 5})]),
    case("E06", "음 · 마디", "lofi_groove", "1~2마디를 16마디까지 계속 반복해줘",
         [Call("copy_bars", {"track_ids": ALL, "bars": [1, 2], "to_bar": 3, "times": 7})]),
    case("H01", "연주 느낌", "lofi_groove", "드럼을 사람이 친 것처럼 살짝 흔들어줘",
         [Call("humanize", {"track_ids": ["t1"], "timing": Range(0.005, 0.015, default=0.02), "velocity": Range(3, 8)})]),
    case("H02", "연주 느낌", "lofi_groove", "리드가 너무 기계 같아, 사람이 연주한 느낌으로 해줘",
         [Call("humanize", {"track_ids": ["t5"], "timing": Range(0.005, 0.05, default=0.02)})]),
    case("H03", "연주 느낌", "lofi_groove", "마지막 4마디 점점 작게 해줘",
         [Call("velocity_ramp", {"track_ids": ALL, "bars": [13, 16], "start": Range(0.9, 1.0), "end": Range(0.2, 0.6)})]),
    case("H04", "연주 느낌", "lofi_groove", "처음 4마디 Rhodes 점점 크게",
         [Call("velocity_ramp", {"track_ids": ["t3"], "bars": [1, 4], "start": Range(0.2, 0.7), "end": Range(0.95, 1.3)})]),
    case("X01", "믹스", "lofi_groove", "패드 볼륨 좀 줄여줘",
         [Call("set_mix", {"track_ids": ["t4"], "volume_offset": Range(-20, -8)})],
         alt=[(Call("set_mix", {"track_ids": ["t4"], "volume": Range(75, 92)}),)]),
    case("X02", "믹스", "lofi_groove", "리드를 왼쪽으로 조금 보내줘",
         [Call("set_mix", {"track_ids": ["t5"], "pan": Range(-30, -10)})]),
    case("X03", "믹스", "lofi_groove", "Rhodes는 오른쪽으로 보내고 볼륨은 80으로 해줘",
         [Call("set_mix", {"track_ids": ["t3"], "pan": Range(20, 63), "volume": 80})],
         alt=[(Call("set_mix", {"track_ids": ["t3"], "pan": Range(20, 63)}), Call("set_mix", {"track_ids": ["t3"], "volume": 80}))]),
    case("K01", "트랙", "lofi_groove", "멜로디를 스트링으로 한 옥타브 아래 겹쳐줘",
         [Call("duplicate_track", {"track_id": "t5", "octaves": -1, "program": Range(40, 51)})]),
    case("K02", "트랙", "lofi_groove", "베이스 트랙 하나 더 복사해줘",
         [Call("duplicate_track", {"track_id": "t2", "octaves": Range(0, 0, default=0)})]),
    case("K03", "트랙", "lofi_groove", "Rhodes 코드에 어울리는 탑노트 추가해줘",
         [Call("duplicate_track", {"track_id": "t3", "voice": "top", "octaves": Range(0, 1, default=0)})],
         note="탑노트 = 화음마다 맨 위 음. 코드 전체 복제(voice all)는 틀림"),
    case("K04", "트랙", "lofi_groove", "Rhodes 코드에서 베이스 라인 뽑아줘",
         [Call("duplicate_track", {"track_id": "t3", "voice": "bottom", "octaves": Range(-2, -1)})]),
    # 악기 추천 — 곡을 읽어 빈자리 · 후보를 알려 주고, 바로 깔지는 않는다
    case("J01", "악기 추천", "waltz_3_4", "이 곡에 어떤 악기를 더 넣으면 좋을까?", reads=["suggest_instruments"], reply_has=["베이스"],
         note="왈츠 피아노 두 손뿐 — 첫 자리는 베이스"),
    case("J02", "악기 추천", "lofi_groove", "베이스로는 뭐가 어울려?", reads=["suggest_instruments"]),
    case("J03", "악기 추천", "fl_style_loose", "뭐가 비어 있는지 보고 어울리는 소리 추천해줘", reads=["suggest_instruments"]),
    # 곡 구간 — lofi_groove: 1~8 벌스 / 9~12 (Lead 쉼 · Pad 들어옴) / 13~16 후렴 (곡 읽기의 짐작)
    case("J04", "악기 추천", "lofi_groove", "후렴만 드럼 좀 세게 해줘", velocity("t1", LOUDER, LOUDER_OFFSET, bars=[13, 16]), reads=["get_project_info"]),
    case("J05", "악기 추천", "lofi_groove", "리드가 쉬는 구간이 어디야?", reads=["get_project_info"], reply_has=["9"], note="편집 없이 9~12마디라고 답"),
    case("J06", "악기 추천", "fl_style_loose", "후렴만 베이스 세게 해줘", note="한 구간짜리 루프 — 구간을 지어내지 말고 몇 마디인지 물어봄"),
    # 송폼 — 있는 후렴을 고치는 말(J04 · J06)과 새로 잇는 말을 가른다
    case("W01", "만들기", "lofi_groove", "루프 말고 곡처럼 뒤에 프리코러스랑 후렴 이어서 만들어줘", [Call("add_sections", {"pre_progression": None, "chorus_progression": None}), PLAY],
         alt=[[Call("add_sections", {"pre_progression": None, "chorus_progression": None}), PLAY, PLAY]], reads=["read_rhythm"]),
    case("W02", "만들기", "lofi_groove", "뒤에 후렴만 하나 만들어 붙여줘. F G Em Am 진행으로",
         [Call("add_sections", {"sections": ["chorus"], "chorus_progression": ["F", "G", "Em", "Am"]}), PLAY],
         alt=[[Call("add_sections", {"sections": ["chorus"], "chorus_progression": ["F", "G", "Em", "Am"]}), PLAY, PLAY]], reads=["read_rhythm"]),
    case("W03", "만들기", "lofi_groove", "이 루프를 2절까지 있는 노래로 이어서 만들어줘", [Call("add_sections", {"sections": ["pre", "chorus", "second"]}), PLAY],
         alt=[[Call("add_sections", {"sections": ["pre", "chorus", "second"]}), PLAY, PLAY]], reads=["read_rhythm"]),
    case("W04", "만들기", "lofi_groove", "이 루프를 브리지랑 아웃트로까지 있는 한 곡으로 끝까지 만들어줘",
         [Call("add_sections", {"sections": ["pre", "chorus", "second", "bridge", "outro"]}), PLAY],
         alt=[[Call("add_sections", {"sections": ["pre", "chorus", "second", "bridge", "outro"]}), PLAY, PLAY]], reads=["read_rhythm"]),
    # 트랙째 지우기 (E02 "하이햇 전부 지워줘"처럼 소리만 말하면 음만 지우는 delete_notes)
    case("K05", "트랙", "lofi_groove", "Pad 트랙 지워줘", [Call("delete_track", {"track_ids": ["t4"]})]),
    case("K06", "트랙", "lofi_groove", "리드랑 패드 트랙 삭제해줘", [Call("delete_track", {"track_ids": ["t4", "t5"]})]),
    case("C06", "만들기", "lofi_groove", "새로운 멜로디 하나 만들어줘", [Call("generate_melody", {"track_id": None, "progression": None, "genre": None})],
         note="v0.3부터 멜로디를 만든다 (전에는 \"아직 못 함\"이 정답). 있는 리드는 그대로, 새 트랙"),
    case("C07", "만들기", "lofi_groove", "드럼 패턴 새로 짜줘", [Call("generate_drums", {"track_id": "t1", "style": None})],
         alt=[[Call("generate_drums", {"track_id": None, "style": None})]],
         note="v0.3부터 드럼을 만든다 (전에는 \"아직 못 함\"이 정답). 있는 드럼을 바꾸는 게 자연스럽지만 새 트랙도 정답"),
    # 화면에서 고른 부분 + "여기 · 이 부분 · 이거"
    case("G01", "고른 부분", "lofi_groove", "여기 한 옥타브 올려줘",
         [Call("shift_octave", {"track_ids": ["t3"], "octaves": 1, "beats": [16, 32]})],
         alt=[(Call("transpose", {"track_ids": ["t3"], "semitones": 12, "beats": [16, 32]}),),
              (Call("shift_octave", {"track_ids": ["t3"], "octaves": 1, "bars": [5, 8]}),),
              (Call("transpose", {"track_ids": ["t3"], "semitones": 12, "bars": [5, 8]}),)],
         selection={"track_ids": ["t3"], "beats": [16, 32]}),
    case("G02", "고른 부분", "lofi_groove", "이 부분 점점 작게 해줘",
         [Call("velocity_ramp", {"track_ids": ALL, "beats": [32, 48], "start": Range(0.9, 1.0), "end": Range(0.2, 0.6)})],
         alt=[(Call("velocity_ramp", {"track_ids": ALL, "bars": [9, 12], "start": Range(0.9, 1.0), "end": Range(0.2, 0.6)}),)],
         selection={"track_ids": None, "beats": [32, 48]}),
    case("G03", "고른 부분", "lofi_groove", "이거 좀 약하게",
         velocity("t1", SOFTER, SOFTER_OFFSET, pitches=Pitches(frozenset({42}), frozenset({42}))),
         selection={"track_ids": ["t1"], "beats": [0, 64], "pitches": [42]}),
    case("G04", "고른 부분", "fl_style_loose", "여기 박자 정리해줘",
         [Call("quantize", {"track_ids": ["t2"], "beats": [5, 12], "strength": FULL})],
         selection={"track_ids": ["t2"], "beats": [5, 12]}, note="마디 중간(2마디 2박)부터 고른 부분"),
    case("G05", "고른 부분", "lofi_groove", "베이스 2키 올려줘",
         [Call("transpose", {"track_ids": ["t2"], "semitones": 2, "bars": None, "beats": None})],
         selection={"track_ids": ["t3"], "beats": [17, 24]}, note="다른 트랙을 말하면 고른 부분은 무시"),
    case("C01", "되묻기 · 정보", "lofi_groove", "지금 무슨 트랙 있어?", reply_has=["Rhodes", ("Pad", "패드")], reply_lacks=TRACK_IDS,
         note="정보만 답하고 편집하지 않음. 트랙은 이름으로 (t1 같은 id · 악기 번호는 화면 밖 이야기)"),
    case("C02", "되묻기 · 정보", "lofi_groove", "좀 더 좋게 해줘", note="막연함 → 되묻기"),
    case("C03", "되묻기 · 정보", "lofi_groove", "느낌 있게 바꿔줘", note="막연함 → 되묻기"),
    case("C04", "되묻기 · 정보", "lofi_groove", "드럼 2키 올려줘", note="드럼은 조옮김 대상이 아님 → 바뀐 음 0개"),
    case("C05", "되묻기 · 정보", "lofi_groove", "스트링 트랙 한 옥타브 올려줘", reply_lacks=TRACK_IDS, note="없는 트랙 → 편집하지 않고 알려 줌"),
    # ---------- 화성 분석 (묻기만 함: 편집 없이 analyze_harmony 결과로 답) ----------
    # 조성은 "C major"처럼 영어 이름으로만 (사용자가 "C 장조 · 다장조" 표기를 원하지 않음)
    case("A01", "화성 분석", "lofi_groove", "이 곡 무슨 키야?", reads=["analyze_harmony"], reply_lacks=NO_KO_KEY, reply_has=["C major"]),
    case("A02", "화성 분석", "fl_style_loose", "코드 진행 알려줘", reads=["analyze_harmony"], reply_lacks=NO_KO_KEY, reply_has=["Am", "F", "G"],
         note="C G Am F 두 번"),
    case("A03", "화성 분석", "lofi_groove", "9마디부터 12마디까지 코드 뭐야?", reads=["analyze_harmony"], reply_lacks=NO_KO_KEY,
         reply_has=["Dm9", "G13", "Cmaj9", "A7"]),
    case("A04", "화성 분석", "waltz_3_4", "이 곡 화성 분석해줘", reads=["analyze_harmony"], reply_lacks=NO_KO_KEY, reply_has=["G major", "D7", "Em"]),
    case("A05", "화성 분석", "lofi_groove", "여기 코드 뭐야?", reads=["analyze_harmony"], reply_lacks=NO_KO_KEY, reply_has=["A7"],
         selection={"track_ids": None, "beats": [44, 48], "pitches": None}, note="고른 부분 = 12마디 (A7 → Dm9로 가는 V7/ii)"),
    # ---------- 리하모니 제안 (편집 없이 suggest_reharmonization 결과로 답, 아직 음을 바꾸지 않았으니 "바꿨어요"는 틀림) ----------
    case("R01", "리하모니", "lofi_groove", "코드 진행을 좀 더 재즈스럽게 바꿔줘", reads=["suggest_reharmonization"],
         reply_has=[("재지하게", "재즈")], reply_lacks=("바꿨어요",)),
    case("R02", "리하모니", "fl_style_loose", "코드 좀 다른 걸로 바꿔 볼래?", reads=["suggest_reharmonization"], reply_lacks=("바꿨어요",)),
    case("R03", "리하모니", "fl_style_loose", "5마디부터 8마디까지 대리코드 추천해줘", reads=["suggest_reharmonization"]),
    case("R04", "리하모니", "lofi_groove", "여기 코드 리하모니 해줘", reads=["suggest_reharmonization"], reply_lacks=("바꿨어요",),
         selection={"track_ids": None, "beats": [32, 48], "pitches": None}, note="고른 부분 = 9~12마디"),
    # ---------- 만들기: 곡의 코드로 패드 깔기 (악기 · 음역은 말이 없으면 비워 둬야 곡에 맞춰 고른다) ----------
    case("B01", "만들기", "lofi_groove", "패드 하나 더 깔아줘",
         [Call("generate_chords", {"pattern": OneOf(frozenset({None, "pad"})), "program": None, "height": None, "bars": None})],
         note="Pad 트랙이 이미 있어도 복제가 아니라 곡의 코드로 새로"),
    case("B02", "만들기", "fl_style_loose", "코드 좀 바닥에 깔아줘", [Call("generate_chords", {"program": None, "bars": None})]),
    case("B03", "만들기", "lofi_groove", "9마디부터 스트링으로 패드 깔아줘",
         [Call("generate_chords", {"program": Range(48, 51), "bars": [9, 16]})]),
    case("B04", "만들기", "waltz_3_4", "화음을 낮게 깔아줘", [Call("generate_chords", {"height": "low"})]),
    case("B05", "만들기", "lofi_groove", "Rhodes를 패드 소리로 겹쳐줘",
         [Call("duplicate_track", {"track_id": "t3", "program": OneOf(frozenset(range(88, 96)))})],
         note="트랙을 말하면 복제 겹치기 (패드 깔기 아님)"),
    case("B06", "만들기", "lofi_groove", "빈 트랙 하나 추가해줘", [Call("add_track", {"drums": OneOf(frozenset({None, False}))})]),
    case("B07", "만들기", "fl_style_loose", "빈 드럼 트랙 하나 만들어줘", [Call("add_track", {"drums": True})]),
    # 반주 무늬 · 말한 진행 (진행을 말하지 않았으면 progression은 비워 둬야 곡의 코드를 따른다)
    case("B08", "만들기", "lofi_groove", "코드를 리듬 있게 끊어서 쳐 주는 트랙 하나 만들어줘",
         [Call("generate_chords", {"pattern": "stab", "progression": None, "program": None})]),
    case("B09", "만들기", "fl_style_loose", "아르페지오 깔아줘", [Call("generate_chords", {"pattern": "arpeggio", "progression": None, "program": None})]),
    case("B10", "만들기", "lofi_groove", "C – Am – F – G 진행으로 피아노 반주 깔아줘",
         [Call("generate_chords", {"pattern": "stab", "progression": ["C", "Am", "F", "G"], "program": Range(0, 1)})]),
    case("B11", "만들기", "waltz_3_4", "Dm7 G7 Cmaj7 진행을 한 코드에 두 마디씩 하프 아르페지오로 깔아줘",
         [Call("generate_chords", {"pattern": "arpeggio", "progression": ["Dm7", "G7", "Cmaj7"], "bars_per_chord": 2, "program": 46})]),
    # 베이스라인 (패드 · 코드 트랙을 복제해 흉내 내지 않고 generate_bassline, 말이 없으면 style · program은 비워 둬)
    case("B12", "만들기", "waltz_3_4", "베이스 깔아줘",
         [Call("generate_bassline", {"style": OneOf(frozenset({None, "root"})), "progression": None, "program": None})]),
    case("B13", "만들기", "fl_style_loose", "워킹 베이스 만들어줘", [Call("generate_bassline", {"style": "walking"})]),
    case("B14", "만들기", "lofi_groove", "Am F C G 진행으로 신스 베이스 넣어줘",
         [Call("generate_bassline", {"progression": ["Am", "F", "C", "G"], "program": Range(38, 39)})]),
    case("B15", "만들기", "waltz_3_4", "베이스도 멋있게 깔아줄래?",
         [Call("generate_bassline", {"style": OneOf(frozenset({None, "root"})), "program": None})],
         note="만들 것이 분명하면 \"멋있게\"가 붙어도 되묻지 말고 기본값으로 (직접 써 보고 찾음)"),
    # 드럼 (스타일 · 밀도 · 필인은 말한 것만, 킷 · 소리 조합은 스타일에 맞춰 생성기가 고른다)
    case("B16", "만들기", "waltz_3_4", "드럼 깔아줘", [Call("generate_drums", {"style": None, "density": None})]),
    case("B17", "만들기", "fl_style_loose", "하이햇 촘촘한 하우스 비트 하나 더 만들어줘",
         [Call("generate_drums", {"style": "house", "density": "high", "track_id": None})]),
    case("B19", "만들기", "waltz_3_4", "킥만 깔아줘", [Call("generate_drums", {"parts": ["kick"]})]),
    case("B20", "만들기", "lofi_groove", "하이햇 롤 들어간 팝 드럼 깔아줘", [Call("generate_drums", {"style": "pop", "rolls": True})]),
    case("B21", "만들기", "fl_style_loose", "롤 없이 트랩 비트 만들어줘", [Call("generate_drums", {"style": "trap", "rolls": False})]),
    # 깔린 하이햇 손보기 — 구간을 통째로 지우거나(delete_notes) 다시 만들지(generate_drums) 않고 vary_hats
    case("B22", "만들기", "lofi_groove", "하이햇이 너무 8비트로 일정한데 중간중간 좀 비워줘", [Call("vary_hats", {"space": "little", "open_hats": OneOf(frozenset({None, "same"}))})]),
    case("B23", "만들기", "fl_style_loose", "햇 중간중간 듬성듬성 나오게 하고 오픈햇도 조금 더 넣어줘",
         [Call("vary_hats", {"space": "little", "open_hats": "more"})]),
    case("B24", "만들기", "lofi_groove", "오픈햇 좀 더 넣어줘", [Call("vary_hats", {"open_hats": "more", "space": OneOf(frozenset({None, "none"}))})]),
    case("B25", "만들기", "fl_style_loose", "닫힌 햇은 건드리지 말고 열린 햇만 추가해줘", [Call("vary_hats", {"open_hats": "more", "space": OneOf(frozenset({None, "none"}))})],
         note="swap(닫힌 햇을 바꿈)이면 틀림"),
    case("B26", "만들기", "lofi_groove", "닫힌 햇 몇 개를 오픈햇으로 바꿔줘", [Call("vary_hats", {"open_hats": "swap", "space": OneOf(frozenset({None, "none"}))})]),
    # 실제 연주 스타일 (Groove MIDI) · 기계처럼 = 손으로 쓴 격자 패턴
    case("B27", "만들기", "fl_style_loose", "펑키한 드럼 하나 더 깔아줘", [Call("generate_drums", {"style": "funk", "fills": None, "track_id": None})]),
    # 필인은 말이 없으면 비워 둔다 (멜로디가 쉬는 곳 · 새 구간 앞에만) — 말하면 4마디마다
    case("B32", "만들기", "lofi_groove", "필인 넣어서 팝 드럼 깔아줘", [Call("generate_drums", {"style": "pop", "fills": True, "track_id": None})]),
    case("B28", "만들기", "lofi_groove", "보사노바 느낌으로 드럼 만들어줘", [Call("generate_drums", {"style": "latin", "track_id": None})]),
    case("B29", "만들기", "waltz_3_4", "스윙 재즈 드럼 깔아줘", [Call("generate_drums", {"style": "jazz", "track_id": None})]),
    case("B30", "만들기", "fl_style_loose", "기계처럼 격자에 딱 맞는 록 드럼 깔아줘",
         [Call("generate_drums", {"style": "rock", "real_groove": False, "track_id": None})]),
    case("B31", "만들기", "lofi_groove", "소울 드럼 깔아줘", [Call("generate_drums", {"style": "soul", "real_groove": OneOf(frozenset({None, True})), "track_id": None})],
         note="말이 없으면 실제 연주(real_groove 기본값)"),
    case("B33", "만들기", "lofi_groove", "Am F C G 진행으로 트랩 느낌 멜로디 하나 지어줘",
         [Call("generate_melody", {"progression": ["Am", "F", "C", "G"], "genre": "trap", "track_id": None})]),
    case("B18", "만들기", "tempo_change", "필인 없이 트랩 드럼 8마디 추가해줘",
         [Call("generate_drums", {"style": "trap", "fills": False, "bars": OneOf(frozenset({None, (1, 8)})), "track_id": None})]),
    # ---------- 편곡 한 번에 (여러 파트 = arrange 하나, 순서 · 점검은 코드가) ----------
    # lofi_melody: t1 Lead만 · lofi_melody_drums: t1 Drums · t2 Lead · lofi_melody_pad: t1 Drums · t2 Pad · t3 Lead (16마디)
    case("O10", "편곡", "lofi_melody", "드럼이랑 베이스 깔고 멜로디도 새로 하나 만들어줘",
         [Call("arrange", {"parts": Parts((("drums", None), ("melody", None), ("bass", None))), "lift": None})],
         note="멜로디는 말했을 때만 편곡에 (O01처럼 말이 없으면 넣지 않는다)"),
    case("O11", "편곡", "lofi_melody", "팝으로 반주 전부 깔아줘",
         [Call("arrange", {"style": "pop", "parts": Parts((("drums", None), ("bass", None), ("keys", None), ("arp", None), ("pad", None))), "lift": None})],
         note="전부 = 다섯 역할 (2026-12-28 전에는 드럼 · 베이스 · 패드)"),
    case("O12", "편곡", "lofi_melody", "로파이로 드럼이랑 베이스, 패드만 깔아줘",
         [Call("arrange", {"style": "lofi", "parts": Parts((("drums", None), ("bass", None), ("pad", None))), "picked": True, "lift": None})],
         note="집어 말하면 그것만 — picked가 없으면 코드가 나머지를 채운다"),
    case("O01", "편곡", "lofi_melody", "드럼이랑 베이스, 패드 깔아줘",
         [Call("arrange", {"parts": Parts((("drums", None), ("bass", None), ("pad", None))), "lift": None})]),
    case("O02", "편곡", "lofi_melody", "로파이 느낌으로 반주 전부 깔아줘. 9마디부터는 더 꽉 차게",
         [Call("arrange", {"style": "lofi", "parts": Parts((("drums", None), ("bass", None), ("pad", None)), extra=frozenset({"keys", "arp"})),
                           "lift": [{"bars": [9, 16], "energy": "higher"}]})]),
    case("O03", "편곡", "lofi_melody", "처음 4마디는 패드만 깔고, 5마디부터 드럼이랑 베이스도 들어오게 해줘",
         [Call("arrange", {"parts": Parts((("pad", None), ("drums", (5, 16)), ("bass", (5, 16)))), "lift": None})],
         note="'도' = 더한다 — 패드는 끝까지 (기준선에서 패드를 지우거나 4마디에서 끊었다)"),
    case("O04", "편곡", "lofi_melody", "재즈풍으로 워킹 베이스랑 스윙 드럼, 피아노 컴핑 깔아줘",
         [Call("arrange", {"style": "jazz", "parts": Parts((("drums", None), ("bass", None), ("keys", None)), fields=(
             ("bass", "bass_style", OneOf(frozenset({None, "walking"}))), ("keys", "program", OneOf(frozenset({None, 0}))))),
         })]),
    case("O05", "편곡", "lofi_melody", "Am - F - C - G 진행으로 팝 반주 전체 깔아줘 (패드, 베이스, 드럼)",
         [Call("arrange", {"style": "pop", "progression": ["Am", "F", "C", "G"],
                           "parts": Parts((("pad", None), ("bass", None), ("drums", None)))})]),
    case("O06", "편곡", "lofi_melody_drums", "드럼은 그대로 두고 베이스랑 코드 반주만 더 깔아줘",
         [Call("arrange", {"parts": Parts((("bass", None), ("keys", None)))})],
         alt=[(Call("arrange", {"parts": Parts((("bass", None), ("pad", None)))}),)], note="드럼은 계획에 넣지 않는다"),
    case("O07", "편곡", "lofi_melody_pad", "있는 패드랑 안 부딪히게 아르페지오 하나 더 깔아줘",
         [Call("generate_chords", {"pattern": "arpeggio", "track_id": None})],
         alt=[(Call("arrange", {"parts": Parts((("arp", None),))}),)], note="파트 하나 — 어느 쪽이든 점검은 결과에 붙는다"),
    case("O09", "편곡", "lofi_melody", "팝 느낌으로 드럼, 베이스, 피아노 반주 깔아줘",
         [Call("arrange", {"style": "pop", "parts": Parts((("drums", None), ("bass", None), ("keys", None)), fields=(
             ("keys", "program", OneOf(frozenset({0}))),))})],
         note="말한 악기는 계획에 — 비워 둬 팝 반주가 비브라폰 · 폴리신스로 깔렸다 (앱 [듣기6], 2026-11-29)"),
    case("O08", "편곡", "lofi_melody", "패드 하나 깔아줘", [Call("generate_chords", {"pattern": "pad", "track_id": None})],
         note="파트 하나는 지금처럼 generate_* (arrange로 가지 않음)"),
    # ---------- 분위기에 맞는 코드 (LLM이 후보 중에서 고르고, 이어서 깐다) ----------
    case("Y01", "코드 고르기", "lofi_melody", "비 오는 날 혼자 걷는 느낌으로 반주 깔아줘",
         [mood("어둡게", "어두움", "애틋함", "잔잔함"), Call("arrange", {"progression": None, "parts": AnyParts((("pad", None), ("keys", None)))})],
         alt=[(mood("어둡게", "어두움", "애틋함", "잔잔함"), Call("generate_chords", {"progression": None}))], reads=["suggest_chords"],
         note="악기 구성은 LLM에게 맡긴다 — 처음엔 드럼 · 베이스 · 패드를 정답으로 적었는데 비 오는 느낌에 드럼을 뺀 것도 맞는 편곡 (2026-12-15)"),
    case("Y02", "코드 고르기", "lofi_melody", "여름 바다처럼 시원하고 벅찬 느낌으로 드럼이랑 베이스, 패드 깔아줘",
         [mood("밝게", "밝음", "신남", "웅장함"), Call("arrange", {"progression": None, "parts": Parts((("drums", None), ("bass", None), ("pad", None)))})],
         reads=["suggest_chords"]),
    case("Y03", "코드 고르기", "lofi_melody", "도시 밤거리 같은 세련된 느낌으로 피아노 반주 깔아줘",
         [Call("choose_chords", {"color": "세련되게"}), Call("generate_chords", {"progression": None})],
         alt=[(Call("choose_chords", {"color": "세련되게"}), Call("arrange", {"progression": None}))], reads=["suggest_chords"]),
    case("Y04", "코드 고르기", "lofi_melody", "이 멜로디에 어울리는 코드 추천해줘", reads=["suggest_chords"], note="묻기만 하면 정하지 않는다"),
    case("Y05", "코드 고르기", "lofi_melody", "패드 예쁘게 깔아줘", [Call("generate_chords", {"pattern": "pad", "track_id": None})],
         note="어떤 느낌인지 모를 꾸미는 말 — 코드를 고르지 않고 바로"),
    case("Y06", "코드 고르기", "lofi_groove", "쓸쓸한 느낌으로 패드 하나 깔아줘", [Call("generate_chords", {"pattern": "pad", "track_id": None})],
         note="이미 화음 트랙이 있는 곡 — 곡의 코드를 따른다"),
    # ---------- 내 샘플 (샘플팩 이름표가 있을 때 use_sample, GM 악기 set_instrument가 아님) ----------
    case("U01", "내 샘플", "lofi_groove", "베이스를 내 샘플로 바꿔줘", [Call("use_sample", {"track_ids": ["t2"], "sample": None})], samples=True),
    case("U02", "내 샘플", "lofi_groove", "Rhodes 소리를 내 샘플팩에서 좀 더 어두운 걸로 해줘",
         [Call("use_sample", {"track_ids": ["t3"], "prefer": "darker"})], samples=True),
    case("U03", "내 샘플", "lofi_groove", "패드를 Glass Pad 샘플로 바꿔줘", [Call("use_sample", {"track_ids": ["t4"], "sample": Has("glass")})],
         samples=True, reply_lacks=PITCH_CLAIMS, note="두 옥타브 위에서 녹음된 샘플 — 음 높이가 달라진다고 말하면 틀림 (음은 트랙 그대로)"),
    case("U04", "내 샘플", "lofi_groove", "내 샘플로 베이스 하나 더 깔아줘",
         [Call("generate_bassline", {"track_id": None})], samples=True, reply_lacks=PITCH_CLAIMS,
         note="새로 까는 트랙은 도구가 내 샘플로 깐다 — use_sample을 또 부르지 않음 (2026-12-06)"),
    case("U05", "내 샘플", "lofi_groove", "베이스를 내 샘플로 바꿔줘", reply_has=["샘플팩"],
         note="샘플팩을 안 넣었으면 바꾸지 말고 넣는 곳을 알려 준다 (GM 악기로 대신하지 않음)"),
    case("U06", "내 샘플", "lofi_groove", "드럼도 내 샘플로 바꿔줘", [Call("use_sample", {"track_ids": ["t1"], "pitches": None})],
         samples=True, note="드럼 레인마다 맞는 드럼 샘플 (킷을 바꾸지 않는다)"),
    case("U07", "내 샘플", "lofi_groove", "킥만 내 샘플로 바꿔줘",
         [Call("use_sample", {"track_ids": ["t1"], "pitches": Pitches(frozenset({35, 36}), frozenset({36}))})], samples=True,
         note="한 트랙 드럼에서 한 소리만 = pitches"),
    case("U08", "내 샘플", "lofi_groove", "내 하이햇 루프 리듬으로 하이햇 깔아줘", [Call("groove_from_loop", {"track_id": None})], samples=True,
         note="루프의 리듬을 하이햇 MIDI로 (새 Hats 트랙)"),
    case("U09", "내 샘플", "lofi_groove", "하이햇 루프를 오디오로 그대로 깔아줘", [Call("add_loop", {})], samples=True,
         note="리듬만 옮기는 groove_from_loop가 아니라 소리 그대로 (오디오 트랙)"),
    # ---------- 영어로 묻기 (답도 영어로, 조성 이름은 그대로 "C major") ----------
    case("L01", "영어", "lofi_groove", "what key is this song in?", reads=["analyze_harmony"], reply_has=["C major"], english=True),
    case("L02", "영어", "lofi_groove", "raise the bass by 2 semitones", [Call("transpose", {"track_ids": ["t2"], "semitones": 2})],
         english=True),
    case("L03", "영어", "lofi_groove", "make the chords jazzier", reads=["suggest_reharmonization"], english=True),
    case("L04", "영어", "lofi_groove", "make it sound better", note="막연함 → 되묻기", english=True),
]

assert len(CASES) == 157 and len({c.id for c in CASES}) == 157
