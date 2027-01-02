"""도구 목록과 실행 진입점. LLM 단계에서는 tool_specs()를 넘기고, 호출이 오면 run_tool()로 실행한다."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from app.models.project import Project
from app.tools.base import Tool, ToolError, ToolResult
from app.tools.edits import (
    AdjustVelocityArgs,
    QuantizeArgs,
    RestyleMelodyArgs,
    ShiftOctaveArgs,
    SwingArgs,
    TransposeArgs,
    adjust_velocity,
    quantize,
    restyle_melody,
    shift_octave,
    swing,
    transpose,
)
from app.tools.drums import SetDrumSoundArgs, set_drum_sound
from app.tools.hats import VaryHatsArgs, vary_hats
from app.tools.harmony import (
    AnalyzeHarmonyArgs,
    ApplyChordsArgs,
    ChooseChordsArgs,
    SuggestChordsArgs,
    SuggestReharmonizationArgs,
    analyze_harmony,
    apply_chords,
    choose_chords,
    suggest_chords,
    suggest_reharmonization,
)
from app.tools.feel import HumanizeArgs, VelocityRampArgs, humanize, velocity_ramp
from app.tools.info import ProjectInfoArgs, get_project_info
from app.tools.instrument import SetInstrumentArgs, set_instrument
from app.tools.mix import SetMixArgs, set_mix
from app.tools.notes import CopyBarsArgs, DeleteNotesArgs, SetLengthArgs, copy_bars, delete_notes, set_length
from app.tools.tempo import SetTempoArgs, set_tempo
from app.tools.generate import (
    AddTrackArgs, GenerateBasslineArgs, GenerateChordsArgs, GenerateDrumsArgs, GenerateMelodyArgs, add_track, generate_bassline,
    generate_chords, generate_drums, generate_melody,
)
from app.tools.samples import AddLoopArgs, GrooveFromLoopArgs, UseSampleArgs, add_loop, groove_from_loop, use_sample
from app.tools.tracks import DeleteTrackArgs, DuplicateTrackArgs, delete_track, duplicate_track
from app.tools.suggest import SuggestInstrumentsArgs, suggest_instruments
from app.tools.arrange import ArrangeArgs, arrange
from app.tools.form import AddSectionsArgs, ShapeSectionsArgs, add_sections, shape_sections
from app.tools.sounds import ListSoundsArgs, SetSoundsArgs, list_sounds, set_sounds
from app.tools.play import PlaySectionsArgs, ReadRhythmArgs, play_sections, read_rhythm

TOOLS: dict[str, Tool] = {
    t.name: t
    for t in [
        Tool(
            "get_project_info",
            "템포 · 박자 · 마디 수와 트랙별 id · 이름 · 드럼 여부 · 음 개수 · 음역을 읽는다. "
            "편집 전에 트랙 id를 확인할 때 쓴다. 프로젝트는 바꾸지 않는다.",
            ProjectInfoArgs,
            get_project_info,
        ),
        Tool(
            "analyze_harmony",
            "곡의 조성(키)과 마디별 코드 이름 · 로마숫자 · 화성 기능(토닉 · 서브도미넌트 · 도미넌트 …)을 분석해 읽는다. "
            "키 · 코드 · 코드 진행 · 화성을 물으면 음을 보고 짐작하지 말고 이 도구를 부른다. 프로젝트는 바꾸지 않는다.",
            AnalyzeHarmonyArgs,
            analyze_harmony,
        ),
        Tool(
            "suggest_reharmonization",
            "지금 코드 진행을 분석해 색깔이 다른 대리코드 진행 3개(가볍게 · 재지하게 · 색다르게)를 계산한다. "
            "멜로디와 세게 부딪히는 대리코드는 이미 뺐다. 제안은 화면에 카드로 나오고, 프로젝트는 바꾸지 않는다.",
            SuggestReharmonizationArgs,
            suggest_reharmonization,
        ),
        Tool(
            "apply_chords",
            "suggest_reharmonization의 제안 하나(style)대로 같은 범위의 건반 · 패드 · 베이스 음을 새 코드로 바꾼다. "
            "리듬 · 세기는 그대로, 멜로디 · 드럼은 바꾸지 않는다. 범위는 제안할 때와 같게 준다.",
            ApplyChordsArgs,
            apply_chords,
        ),
        Tool(
            "suggest_chords",
            "화음 트랙이 없는 멜로디에 붙일 코드 진행 후보의 마디별 코드와 멜로디와의 관계를 알려 준다. mood(와 style)를 주면 그 분위기 · 장르의 실제 곡에 많은 진행을, "
            "안 주면 색(기본 · 어둡게 · 밝게 · 세련되게 · 애틋하게)마다 계산한 것을. "
            "사용자가 반주의 분위기 · 느낌을 말했을 때 먼저 부른다. 프로젝트는 바꾸지 않는다. 이미 화음 트랙이 있으면 suggest_reharmonization.",
            SuggestChordsArgs,
            suggest_chords,
        ),
        Tool(
            "choose_chords",
            "suggest_chords 후보 중 하나를 곡의 코드로 정한다. 소리는 안 나고, 이어서 arrange · generate_chords · generate_bassline이 까는 트랙이 이 코드를 따른다.",
            ChooseChordsArgs,
            choose_chords,
        ),
        Tool(
            "transpose",
            "고른 음을 반음 단위로 올리거나 내린다. 드럼 트랙은 건너뛴다.",
            TransposeArgs,
            transpose,
        ),
        Tool(
            "shift_octave",
            "고른 음을 옥타브 단위로 올리거나 내린다. 드럼 트랙은 건너뛴다.",
            ShiftOctaveArgs,
            shift_octave,
        ),
        Tool(
            "quantize",
            "음 시작 위치를 격자에 맞춰 박자를 정리한다. 길이는 그대로 (quantize_ends로 끝도 맞출 수 있음).",
            QuantizeArgs,
            quantize,
        ),
        Tool(
            "adjust_velocity",
            "음 세기(velocity)를 곱하기 · 더하기 · 고정값으로 바꾼다. 결과는 1~127.",
            AdjustVelocityArgs,
            adjust_velocity,
        ),
        Tool(
            "swing",
            "격자의 뒷박(두 칸 중 두 번째)에 있는 음을 늦춰 스윙감을 준다. 앞박과 길이는 그대로.",
            SwingArgs,
            swing,
        ),
        Tool(
            "restyle_melody",
            "멜로디 리듬을 장르로: 그 장르 반주가 당겨 치는 자리로 멜로디 음을 반 박 당긴다 (음 높이 · 순서 그대로).",
            RestyleMelodyArgs,
            restyle_melody,
        ),
        Tool(
            "set_tempo",
            "곡 템포(BPM)를 바꾼다. 음표의 박 위치는 그대로라 마디는 안 바뀌고 빠르기만 달라진다.",
            SetTempoArgs,
            set_tempo,
        ),
        Tool(
            "set_instrument",
            "트랙의 악기(General MIDI 악기 번호)를 바꾼다. 음은 그대로고 소리만 달라진다. 드럼 트랙은 건너뛴다.",
            SetInstrumentArgs,
            set_instrument,
        ),
        Tool(
            "use_sample",
            "트랙 소리를 사용자가 넣은 샘플팩의 원샷(내 샘플)으로 바꾼다. 음은 그대로. sample을 비우면 트랙 역할(베이스 · 패드 · 건반 · 플럭 · 멜로디)과 "
            "음역에 어울리는 샘플을 골라 이유 · 다른 후보와 함께 알려 준다. \"내 샘플 · 샘플팩 · 내 소리로\"일 때 쓴다 (GM 악기는 set_instrument).",
            UseSampleArgs,
            use_sample,
        ),
        Tool(
            "list_sounds",
            "트랙과 드럼 소리(킥 · 스네어 · 클랩 · 하이햇 …)마다 지금 소리와 고를 수 있는 후보 — 내 샘플팩의 이름 · 길이 · 밝기, 기본 악기 — 를 본다. "
            "set_sounds로 악기를 고르기 전에 부른다. 프로젝트는 바꾸지 않는다.",
            ListSoundsArgs,
            list_sounds,
        ),
        Tool(
            "set_sounds",
            "여러 트랙 · 드럼 소리의 악기를 한 번에 바꾼다. list_sounds에서 이 곡의 장르 · 분위기에 맞게 직접 고른 것을 그대로 넣는다. 음은 그대로.",
            SetSoundsArgs,
            set_sounds,
        ),
        Tool(
            "groove_from_loop",
            "사용자 샘플팩의 루프(하이햇 · 드럼 루프)에 녹음된 리듬 — 치는 자리 · 세기 · 열린 햇 — 을 하이햇 MIDI로 옮겨 곡 길이만큼 되풀이한다. "
            "격자에 맞추지 않아 루프의 그루브가 그대로 남는다. \"내 루프 리듬으로 · 루프처럼 · 이 루프 그루브로 하이햇\"일 때.",
            GrooveFromLoopArgs,
            groove_from_loop,
        ),
        Tool(
            "add_loop",
            "사용자 샘플팩의 루프 파일을 오디오 트랙으로 그대로 깐다 (소리 그대로 · 곡 템포에 맞춰 재생 속도를 바꿈 · 음은 못 고침). "
            "\"루프를 그대로 깔아줘 · 루프 소리 그대로 · 오디오로\"일 때. 리듬만 옮겨 MIDI로 고칠 수 있게 하려면 groove_from_loop.",
            AddLoopArgs,
            add_loop,
        ),
        Tool(
            "delete_notes",
            "고른 음을 지운다 (트랙 · 마디 · 음 번호로 범위를 정함). 곡 전체를 한 번에 지울 수는 없다.",
            DeleteNotesArgs,
            delete_notes,
        ),
        Tool(
            "set_length",
            "고른 음의 길이를 바꾼다: 곱하기(스타카토 = 0.5), 같은 길이로 맞추기, 레가토(다음 음까지 이어지게). 드럼은 건너뛴다.",
            SetLengthArgs,
            set_length,
        ),
        Tool(
            "copy_bars",
            "마디 범위를 다른 마디로 복사한다. times로 여러 번 이어 붙여 반복할 수 있다. 기본은 붙일 자리의 음을 지우고 넣는다.",
            CopyBarsArgs,
            copy_bars,
        ),
        Tool(
            "humanize",
            "사람이 친 것처럼 음 시작 위치와 세기를 조금씩 무작위로 흔든다 (퀀타이즈의 반대).",
            HumanizeArgs,
            humanize,
        ),
        Tool(
            "velocity_ramp",
            "범위 처음부터 끝까지 세기를 점점 바꾼다 (크레셴도 · 디크레셴도 · 페이드 인/아웃).",
            VelocityRampArgs,
            velocity_ramp,
        ),
        Tool(
            "set_mix",
            "트랙 전체의 볼륨(페이더)과 좌우 위치(팬)를 바꾼다. 곡 전체에만 걸리고 마디 범위는 정할 수 없다 (\"9마디부터 약하게\"처럼 마디가 붙으면 adjust_velocity). 음 세기는 그대로.",
            SetMixArgs,
            set_mix,
        ),
        Tool(
            "duplicate_track",
            "트랙을 복사해 새 트랙을 만든다. 옥타브를 옮기거나 악기를 바꿔 겹치기(더블링)에 쓴다. 결과에 새 트랙 id가 나온다.",
            DuplicateTrackArgs,
            duplicate_track,
        ),
        Tool(
            "generate_chords",
            "곡의 코드(분석 결과)나 사용자가 말한 진행(progression)을 따라 새 트랙에 화음을 깐다. "
            "pattern pad = 길게 누르는 패드, stab = 리듬으로 끊어 치는 반주, arpeggio = 한 음씩 펼치기. "
            "악기 · 음역은 말이 없으면 곡에 맞춰 고른다. 결과에 새 트랙 id와 버전이 나온다. "
            "\"다른 버전\"은 track_id(만든 트랙)와 version(앞 버전 + 1)으로 같은 트랙을 다시 만든다.",
            GenerateChordsArgs,
            generate_chords,
        ),
        Tool(
            "generate_bassline",
            "곡의 코드(분석 결과)나 사용자가 말한 진행(progression)을 따라 새 트랙에 베이스라인을 만든다. "
            "코드가 바뀌면 근음, 드럼 킥이 있으면 킥에 맞춰 치고, 다음 코드로 이어 주는 음을 넣는다. "
            "style로 근음 · 근음+5음 · 옥타브 · 워킹. 결과에 새 트랙 id와 버전이 나온다. "
            "\"다른 버전\"은 track_id(만든 트랙)와 version(앞 버전 + 1)으로 같은 트랙을 다시 만든다.",
            GenerateBasslineArgs,
            generate_bassline,
        ),
        Tool(
            "generate_melody",
            "곡의 코드(분석 결과)나 사용자가 말한 진행(progression)을 따라 새 트랙에 멜로디 한 줄을 새로 짓는다. "
            "실제 곡 2만6천 곡의 멜로디 통계(박마다 코드음 비율 · 음 움직임 · 마디 리듬)로 음을 고르고, 8마디마다 묻고 답하며 2마디 동기를 되풀이한다. "
            "실제 곡과 똑같은 8음 조각은 만들지 않는다. 음역은 다른 트랙 위쪽. 결과에 새 트랙 id와 버전이 나온다. "
            "\"다른 버전\"은 track_id(만든 트랙)와 version(앞 버전 + 1)으로 같은 트랙을 다시 만든다. 있는 멜로디의 리듬만 장르로 바꾸는 건 restyle_melody.",
            GenerateMelodyArgs,
            generate_melody,
        ),
        Tool(
            "generate_drums",
            "장르 드럼을 깐다 (로파이 · 붐뱁 · 하우스 · 트랩 · 팝 · 록 · 펑크 · 소울 · 재즈 · 라틴). 하우스 · 트랩 말고는 실제 드러머 연주"
            "(Groove MIDI)에서 곡 템포에 맞는 루프를 찾아 쓴다. 기본은 부분마다 따로 트랙(Kick · Snare · Hats · Drum FX) — "
            "트랙마다 킷을 따로 고를 수 있다. 스타일마다 어울리는 킷과 소리 조합(808 · 909 · 일렉 · 어쿠스틱을 섞어서)을 고르고, "
            "4마디마다 필인 · 크래시를 넣는다. 결과에 새 트랙 id와 버전이 나온다. "
            "다시 만들기는 track_id(한 부분) 또는 track_ids(여러 트랙) — \"다른 버전\"이면 version + 1, 버전마다 연주(패턴)나 소리 조합이 바뀐다 (무엇이 바뀌었는지는 결과에 나온다).",
            GenerateDrumsArgs,
            generate_drums,
        ),
        Tool(
            "arrange",
            "여러 파트(드럼 · 멜로디 · 베이스 · 패드 · 반주 · 아르페지오)를 계획표대로 한 번에 깐다. 순서는 코드가 정한다 (드럼 → 멜로디 → 킥에 맞춘 베이스 → 화음, "
            "멜로디는 새로 만들어 달라고 했을 때만 — 곡에 이미 멜로디가 있으면 넣지 않는다. "
            "화음 트랙이 쌓이면 높이를 나눔). 장르를 주면 장르에 맞는 베이스 · 반주 소리, lift 구간은 드럼을 더 촘촘하게 · 단순하게. "
            "깐 뒤 트랙끼리 점검(반음 부딪힘 · 음역 겹침 · lift 구간이 실제로 더 촘촘한지)해 결과에 적는다. 파트 하나만이면 generate_* 도구.",
            ArrangeArgs,
            arrange,
        ),
        Tool(
            "add_sections",
            "지금 곡을 벌스로 두고 뒤에 프리코러스 · 후렴 · 2절 · 브리지 · 아웃트로를 이어 붙인다 (송폼). 구간마다 코드 진행이 바뀌고 멜로디가 높아지며 후렴에서 풀린다. "
            "드럼 · 베이스 · 화음 · 멜로디가 지금 트랙 · 소리 그대로 이어 친다 (새 트랙을 만들지 않음). 화음 트랙이 있어야 한다 — 없으면 arrange로 먼저 깐다. "
            "2절(second)은 벌스부터 후렴까지를 한 바퀴 더 하고 벌스 멜로디만 조금 바꾼다. "
            "3절(third)은 2절처럼 한 바퀴 더, 맨 앞 후렴(hook)은 1절보다 먼저 나오는 후렴. 처음부터 끝까지인 곡은 whole로 곡마다 다른 짜임. "
            "브리지(bridge)는 새 진행 뒤 마지막 후렴(앞 후렴을 다시, 반주는 조금 다르게), 아웃트로(outro)는 후렴 끝 반주를 한 번 더 하고 으뜸화음을 길게 끝낸다. "
            "인트로(intro)는 곡 맨 앞에 드럼 없이 메인 루프 · 기타만 4마디. "
            "\"다른 버전\"은 after_bar(결과에 나온 값)와 version + 1.",
            AddSectionsArgs,
            add_sections,
        ),
        Tool(
            "shape_sections",
            "이은 구간을 다듬는다: 구간 안에서 악기가 빠졌다 들어오거나 건반이 코드만 치게 하고(scenes), 사용자가 말하면 뒤 네 마디의 코드를 바꾸고(halves), 구간이 바뀌는 자리마다 넘기는 소리(크래시 · 탐 · 멈춤 · 커지는 소리 · 쿵)를 고른다. "
            "add_sections 결과의 scenes · joints를 보고 이어서 한 번 부르고, 이미 만든 곡에서 한 자리만 바꿀 때도 쓴다. 이미 비우거나 멈춘 자리를 다시 이어 치게는 못 한다.",
            ShapeSectionsArgs,
            shape_sections,
        ),
        Tool(
            "read_rhythm",
            "구간마다 코드 이름과, 멜로디 · 반주 · 베이스 · 킥 · 스네어 · 하이햇이 치는 자리를 16분음표 칸으로 읽는다 (x = 침, 드럼은 o = 여린 장식음 · + = 오픈햇). "
            "play_sections로 리듬을 짜기 전에 부른다. 프로젝트는 바꾸지 않는다.",
            ReadRhythmArgs,
            read_rhythm,
        ),
        Tool(
            "play_sections",
            "구간마다 킥 · 스네어 · 하이햇 · 베이스의 리듬을 직접 짜서 바꾸고, 패드가 쉬는 마디 · 세기와 건반 높이를 정한다. 리듬은 마디마다 문자열 하나, "
            "한 글자가 16분음표 한 칸(4/4면 16글자, 네 칸이 한 박). 코드 · 멜로디 · 트랙은 그대로 두고, 음 높이는 코드에 맞춰 알아서 붙는다.",
            PlaySectionsArgs,
            play_sections,
        ),
        Tool(
            "add_track",
            "음이 없는 빈 트랙을 하나 만든다 (악기 · 드럼 킷은 고를 수 있음). 음을 지어 넣지는 않는다.",
            AddTrackArgs,
            add_track,
        ),
        Tool(
            "delete_track",
            "트랙을 통째로 지운다 (트랙 목록에서 빠짐). 음만 지우고 트랙은 남기려면 delete_notes.",
            DeleteTrackArgs,
            delete_track,
        ),
        Tool(
            "suggest_instruments",
            "곡 전체를 읽어 비어 있는 자리(없는 역할 · 빈 높이 · 소리 성격)를 찾고, 자리마다 어울리는 악기 후보 · 내 샘플을 이유와 함께 알려 준다. "
            "프로젝트는 바꾸지 않는다 — 사용자가 고르면 결과의 '만들기' 도구로 깐다. \"다른 추천\"이면 version + 1.",
            SuggestInstrumentsArgs,
            suggest_instruments,
        ),
        Tool(
            "set_drum_sound",
            "드럼 트랙에서 소리 하나(레인)만 다른 소리로 바꾼다 (예: 탐만 808 탐으로). 같은 역할의 소리끼리만. 킷 전체는 set_instrument.",
            SetDrumSoundArgs,
            set_drum_sound,
        ),
        Tool(
            "vary_hats",
            "깔린 하이햇을 다시 만들지 않고 손본다: 닫힌 햇을 마디마다 다른 자리에서 한두 개씩 비우거나(space), "
            "열린 햇을 더하거나(more, 닫힌 햇은 그대로) 닫힌 햇을 열린 햇으로 바꾸거나(swap) 줄인다(fewer). 마디 첫 박 · 롤은 그대로. 같은 요청을 다른 자리로면 version + 1.",
            VaryHatsArgs,
            vary_hats,
        ),
    ]
}


def tool_specs() -> list[dict[str, Any]]:
    return [t.spec() for t in TOOLS.values()]


def run_tool(project: Project, name: str, args: dict[str, Any] | None = None) -> ToolResult:
    """이름과 인자(dict)로 도구를 실행한다. 인자가 틀리면 어디가 틀렸는지 담아 ToolError."""
    tool = TOOLS.get(name)
    if tool is None:
        raise ToolError(f"없는 도구예요: {name}. 쓸 수 있는 도구: {', '.join(TOOLS)}", code="unknown_tool")
    try:
        parsed = tool.args_model.model_validate(args or {})
    except ValidationError as e:
        problems = "; ".join(
            f"{'.'.join(map(str, err['loc'])) or '인자'}: {err['msg'].removeprefix('Value error, ')}"
            for err in e.errors()
        )
        hint = ""
        if any(err["type"] in ("less_than_equal", "greater_than_equal") for err in e.errors()):
            hint = " 한 번에 넣을 수 있는 범위를 넘었어요. 나눠서 여러 번 불러 같은 결과를 낼 수 있으면 그렇게 하고, 아니면 다른 값으로 바꾸지 말고 사용자에게 알려 주세요."
        raise ToolError(f"{name} 인자가 올바르지 않아요 — {problems}.{hint}", code="invalid_args") from e
    return tool.fn(project, parsed)
