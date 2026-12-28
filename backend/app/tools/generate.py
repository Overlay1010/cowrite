"""만들기 도구 (v0.3): add_track · generate_chords (패드 · 끊어 치기 · 아르페지오) · generate_bassline.

곡의 코드(v0.2 분석)나 사용자가 말한 진행을 따라 새 트랙에 음을 깐다. 음은 app/generate의 규칙이 만들고,
LLM은 무늬 · 스타일 · 악기 · 음역 · 범위만 고른다.
만든 음은 app/generate/check.py로 한 번 더 검사해 결과(checks)에 적는다.
"다른 버전"은 같은 트랙(track_id)을 version만 올려 다시 만든다 (새 트랙을 또 쌓지 않게). 지금 음과 똑같이 나오면 다음 버전으로.
"""

from __future__ import annotations

import math
from typing import Any, Callable, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.arrange.review import review
from app.generate.bass import AUTO_SOUNDS, bass_notes
from app.generate.chords import chord_notes, song_end
from app.generate.drums import (
    KIT_STYLES, LOOP_STYLES, PART_NAMES, PARTS, SWING_GRID, DrumPlan, auto_style, drum_notes, loop_drums, perc_notes, track_part,
)
from app.generate.check import check
from app.generate.melody import MelodyPlan, melody_notes
from app.harmony.harmonize import plan_genre
from app.models.project import Note, Project, Track
from app.tools.base import Bar, ToolError, ToolResult
from app.tools.drums import DRUM_SOUNDS
from app.tools.instrument import display_name, kit_name
from app.tools.samples import auto_samples, current_library
from app.tools.tracks import free_name, new_track_id

NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
EPS = 1e-6
NEXT_SOUNDS = ("아직 악기를 고르지 않았어요 — 지금 소리는 임시로 넣은 것이라 장르와 안 맞을 수 있어요. "
               "답하기 전에 sounds의 후보에서 이 곡에 맞는 것을 트랙 · lane마다 골라 set_sounds를 부르세요.")
TRIES = 8  # 다른 버전이 지금 음과 같게 나오면 버전을 올려 이만큼 더 해 본다
PATTERN_KO = {"pad": "패드", "stab": "끊어 치기", "arpeggio": "아르페지오"}
TRACK_NAMES = {"pad": "Pad", "stab": "Chords", "arpeggio": "Arp"}
STYLE_KO = {"root": "베이스라인으로", "root_fifth": "근음 · 5음 베이스로", "octave": "옥타브 베이스로", "walking": "워킹 베이스로"}


def _note_name(pitch: int) -> str:
    return f"{NAMES[pitch % 12]}{pitch // 12 - 1}"


class AddTrackArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, max_length=40, description='새 트랙 이름. 없으면 "Track" (드럼이면 "Drums")')
    program: int | None = Field(default=None, ge=0, le=127, description="악기(General MIDI). 드럼이면 킷 번호. 말이 없으면 비워 둬")
    drums: bool = Field(default=False, description="드럼 트랙 (음 번호가 곧 드럼 소리)")


def add_track(project: Project, args: AddTrackArgs) -> ToolResult:
    new_id = new_track_id(project)
    name = args.name or free_name(project, "Drums" if args.drums else "Track")
    track = Track(
        id=new_id, name=name, is_drum=args.drums, program=args.program or 0, program_set=args.program is not None,
    )
    sound = kit_name(track.program) + " 킷" if args.drums else (display_name(track.program) if args.program is not None else "")
    return ToolResult(
        project=project.model_copy(update={"tracks": [*project.tracks, track]}),
        changed_settings=True,
        summary=f"빈 {'드럼 ' if args.drums else ''}트랙 {name}({new_id})을 만들었어요" + (f" · {sound}" if sound else ""),
    )



class _MakeArgs(BaseModel):
    """만들기 도구가 같이 쓰는 인자: 따라갈 진행 · 범위 · 악기 · 다시 만들기."""

    model_config = ConfigDict(extra="forbid")

    progression: list[str] | None = Field(
        default=None, min_length=1, max_length=16,
        description='사용자가 말한 코드 진행 (예: ["C", "Am", "F", "G"]). 말한 그대로 적어. 없으면 비워 둬 — 곡의 코드를 따른다',
    )
    bars_per_chord: Literal[0.5, 1, 2, 4] = Field(default=1, description="progression에서 한 코드의 마디 수 (\"반 마디씩\" = 0.5)")
    program: int | None = Field(default=None, ge=0, le=127, description="악기(General MIDI). 악기 이름을 말했으면 꼭 넣어 ('하프 아르페지오' → 46). 말이 없으면 비워 둬 — 곡 편성에 맞춰 고른다")
    name: str | None = Field(default=None, max_length=40, description="새 트랙 이름. 없으면 기본 이름")
    bars: tuple[Bar, Bar] | None = Field(default=None, description="[시작, 끝] 마디, 끝 포함. 없으면 곡 전체")
    beats: tuple[float, float] | None = Field(default=None, description="[시작, 끝) 박 — 화면에서 고른 부분. bars와 함께 쓰지 마")
    track_id: str | None = Field(
        default=None, description="다시 만들 트랙 (\"다른 버전\"). 주면 새 트랙 대신 이 트랙의 그 범위 음을 바꾼다. 처음 만들 때는 비워 둬",
    )
    version: int = Field(default=1, ge=1, le=99, description="버전 번호. 처음은 1, \"다른 버전\"이면 앞 결과의 버전 + 1")

    @model_validator(mode="after")
    def _check(self) -> "_MakeArgs":
        if self.bars and self.bars[0] > self.bars[1]:
            raise ValueError("bars는 [시작, 끝] 순서여야 해요 (시작 <= 끝).")
        if self.beats and (self.beats[0] < 0 or self.beats[0] >= self.beats[1]):
            raise ValueError("beats는 [시작, 끝) 순서여야 해요 (0 <= 시작 < 끝).")
        if self.bars and self.beats:
            raise ValueError("bars와 beats는 함께 쓸 수 없어요. 하나만 써요.")
        return self


class GenerateChordsArgs(_MakeArgs):
    pattern: Literal["pad", "stab", "arpeggio"] = Field(
        default="pad",
        description="pad = 코드마다 길게 누르기 (바닥에 깔리는 패드) · stab = 리듬으로 끊어 치기 (반주 · 컴핑) · arpeggio = 한 음씩 펼치기",
    )
    height: Literal["low", "mid", "high"] | None = Field(
        default=None, description="음역. 말이 없으면 비워 둬 — 베이스와 멜로디 사이 빈 곳. low · high는 거기서 반 옥타브쯤 아래 · 위",
    )
    style: Literal["lofi", "boombap", "house", "trap", "pop", "rock", "funk", "soul", "jazz", "latin"] | None = Field(
        default=None, description="장르. 말했을 때만 — 반주 리듬(소울 당겨 치기 · 펑크 16분 …)과 코드 색(소울 · 재즈 · 로파이 · 붐뱁 · 펑크는 7 · 9음)",
    )


class GenerateBasslineArgs(_MakeArgs):
    style: Literal["root", "root_fifth", "octave", "walking"] = Field(
        default="root",
        description="root = 근음 (기본) · root_fifth = 근음과 5음 번갈아 · octave = 근음과 옥타브 위 번갈아 (디스코 · 하우스) · walking = 워킹 베이스 (재즈, 4분음표)",
    )
    genre: Literal["lofi", "boombap", "house", "trap", "pop", "rock", "funk", "soul", "jazz", "latin"] | None = Field(
        default=None, description="장르. 말했을 때만 — 반주가 치는 자리를 같이 친다. 편곡 · 반주를 장르로 깔았으면 \"다른 버전\"에도 같은 장르를 넣어 (빼면 반주와 리듬이 어긋난다)",
    )


def _cross_check(project: Project, track_id: str) -> str:
    """만든 트랙을 곡의 다른 트랙과 점검 (반음 부딪힘 · 음역 겹침, app/arrange/review.py). 걸린 게 있으면 결과 끝에 붙일 말.
    트랙 하나만 만들 때도 본다 — "있는 패드랑 안 부딪히게 아르페지오"에서 패드와 14반음 겹쳐도 몰랐다 (기준선 L6)"""
    problems = review(project, {track_id}).problems
    return f" · 점검에서 걸린 것: {' / '.join(problems)}" if problems else ""


def _make(
    project: Project, args: _MakeArgs, make: Callable[[Project, float, float | None, int | None, int], tuple[list[Note], Any]],
    default_name: str, what: str, key_check: bool = False,
) -> ToolResult:
    """만들기 공통: 범위를 박으로 바꾸고, 다시 만들 트랙이 있으면 그 트랙을 뺀 곡으로 만들어 그 범위만 바꾼다.
    "다른 버전"이 지금 음과 같게 나오면 다음 버전으로. 만든 음은 검사(check)해 결과에 적는다.
    make(곡, 시작, 끝, 악기, 버전) → (음, 계획: program · low · high · chords (· key))."""
    bpb = project.beats_per_bar
    start, end = 0.0, None
    if args.bars:
        start, end = (args.bars[0] - 1) * bpb, args.bars[1] * bpb
    elif args.beats:
        start, end = args.beats
    target = None
    if args.track_id is not None:
        target = next((t for t in project.tracks if t.id == args.track_id), None)
        if target is None or target.is_drum:
            valid = ", ".join(f"{t.id}({t.name})" for t in project.tracks if not t.is_drum)
            raise ToolError(f"다시 만들 수 없는 트랙이에요: {args.track_id}. 쓸 수 있는 트랙: {valid}", code="unknown_track")
    # 다시 만들 때는 그 트랙을 빼고 곡을 읽는다 (앞 버전이 코드 읽기 · 음역 · 소리 고르기에 끼지 않게)
    song = project.model_copy(update={"tracks": [t for t in project.tracks if t is not target]})
    program = args.program if args.program is not None else (target.program if target else None)
    lo, hi = start - EPS, (end if end is not None else float("inf")) - EPS
    old = sorted((n.pitch, n.start) for n in target.notes if lo <= n.start < hi) if target else []
    for version in range(args.version, args.version + TRIES):
        try:
            notes, plan = make(song, start, end, program, version)
        except ValueError as e:
            raise ToolError(
                f"모르는 코드 이름이에요: {e}. \"C · Am7 · F#m7b5 · Bbmaj7 · C/E\"처럼 적어 주세요.", code="unknown_chord",
            ) from None
        if sorted((n.pitch, n.start) for n in notes) != old:
            break
    if not notes:
        raise ToolError(
            "그 범위에서 읽을 코드가 없어요 (드럼만 있거나 음이 없음). 진행을 말해 주면(예: C – Am – F – G) 그대로 깔 수 있어요.",
            code="no_chords",
        )
    checks = check(notes, plan.program, chords=plan.chords, key=plan.key if key_check else None, starts=(start,))
    sound = f"{display_name(plan.program)} · 음역 {_note_name(plan.low)}~{_note_name(plan.high)}" + (f" · {plan.feel}" if plan.feel else "")         + (f" · 버전 {version}" if version > 1 else "")
    source = f"진행 {' – '.join(args.progression)}" if args.progression else "곡의 코드"
    if target is not None:
        kept = [n for n in target.notes if not lo <= n.start < hi]
        track = target.model_copy(update={
            "notes": sorted([*kept, *notes], key=lambda n: (n.start, n.pitch)),
            "program": plan.program, "program_set": True, **({"name": args.name} if args.name else {}),
        })
        out = project.model_copy(update={"tracks": [track if t is target else t for t in project.tracks]})
        return ToolResult(
            project=out,
            changed_notes=len(notes),
            summary=f"{track.name}({track.id}) 트랙을 {source}(코드 {len(plan.chords)}개) {what} 다시 깔았어요 · {sound}"
            + _cross_check(out, track.id),
            checks=checks,
        )
    new_id = new_track_id(project)
    name = args.name or free_name(project, default_name)
    use = "tune" if isinstance(plan, MelodyPlan) else None if 32 <= plan.program <= 39 else "chords"
    track = Track(id=new_id, name=name, program=plan.program, program_set=True, use=use, notes=notes)
    # 악기를 말했으면(program) 그 악기로 — 내 샘플로 덮지 않는다
    out, mine = auto_samples(project.model_copy(update={"tracks": [*project.tracks, track]}), [new_id] if args.program is None else [],
                             getattr(args, "genre", None) or getattr(args, "style", None))
    return ToolResult(
        project=out,
        changed_notes=len(notes),
        summary=f"새 트랙 {name}({new_id})에 {source}(코드 {len(plan.chords)}개)를 {what} 깔았어요 · {sound}{mine}" + _cross_check(out, new_id),
        checks=checks, data=_choose(out, new_id) if args.program is None else None,
    )


def _choose(project: Project, track_id: str) -> dict:
    """악기를 말하지 않고 새로 깐 트랙: 소리 후보와 다음 할 일 (arrange와 같게). 코드가 무작위로 넣은 채 끝났다 ([듣기81] 펑크 · 재즈)."""
    from app.tools.sounds import sound_rows  # 서로 불러서 늦게

    return {"sounds": sound_rows(project, [track_id]), "next": NEXT_SOUNDS}


def generate_chords(project: Project, args: GenerateChordsArgs) -> ToolResult:
    def make(song: Project, start: float, end: float | None, program: int | None, version: int):
        return chord_notes(song, start, end, args.height, program, version, args.pattern, args.progression, args.bars_per_chord,
                           args.style)

    return _make(project if args.progression else plan_genre(project, args.style), args, make, TRACK_NAMES[args.pattern],
                 f"{PATTERN_KO[args.pattern]}로")


def generate_bassline(project: Project, args: GenerateBasslineArgs) -> ToolResult:
    def make(song: Project, start: float, end: float | None, program: int | None, version: int):
        # 다시 만들 때 악기 말이 없고 지금 소리가 생성기가 고른 소리면 스타일에 맞춰 다시 고른다 (핑거로 만든 걸 "워킹으로"
        # 바꾸면 콘트라베이스로). 사용자가 고른 소리(프렛리스 등)는 그대로
        if args.program is None and program in AUTO_SOUNDS:
            program = None
        return bass_notes(song, start, end, args.style, program, version, args.progression, args.bars_per_chord, args.genre)

    # 베이스는 지나가는 음이 있어 코드 밖 대신 음계 밖으로 검사한다 (코드 음이면 음계 밖이어도 된다)
    return _make(project if args.progression else plan_genre(project, args.genre), args, make, "Bass", STYLE_KO[args.style], key_check=True)


class GenerateMelodyArgs(_MakeArgs):
    genre: Literal["lofi", "boombap", "house", "trap", "pop", "rock", "funk", "soul", "jazz", "latin"] | None = Field(
        default=None, description="장르. 말했을 때만 — 그 장르 곡들의 리듬 · 음 움직임, 반주가 당겨 치는 자리로. 편곡 · 반주를 장르로 깔았으면 같은 장르",
    )


def generate_melody(project: Project, args: GenerateMelodyArgs) -> ToolResult:
    def make(song: Project, start: float, end: float | None, program: int | None, version: int):
        return melody_notes(song, start, end, program, version, args.progression, args.bars_per_chord, args.genre)

    return _make(project, args, make, "Melody", "멜로디로", key_check=True)


DRUM_STYLES = {
    "lofi": "로파이", "boombap": "붐뱁", "house": "하우스", "trap": "트랩", "pop": "팝", "rock": "록",
    "funk": "펑크", "soul": "소울", "jazz": "재즈", "latin": "라틴",
}
DENSITY_KO = {"low": "단순하게", "mid": "보통", "high": "촘촘하게"}


class GenerateDrumsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    style: Literal["lofi", "boombap", "house", "trap", "pop", "rock", "funk", "soul", "jazz", "latin"] | None = Field(
        default=None, description="장르. 말이 없으면 비워 둬 — 곡의 템포 · 편성 · 지금 드럼 킷에 맞춰 고른다",
    )
    parts: list[Literal["kick", "snare", "hats", "fx"]] | None = Field(
        default=None, description="만들 부분. kick · snare(클랩 포함) · hats(라이드 포함) · fx(탐 필인 · 크래시). "
        "\"킥만 · 하이햇만\"처럼 말했을 때만, 아니면 비워 둬 (전부)",
    )
    split: bool = Field(default=True, description="부분마다 따로 트랙 (Kick · Snare · Hats · Drum FX). \"드럼 한 트랙으로\"면 false")
    density: Literal["low", "mid", "high"] | None = Field(
        default=None, description="하이햇 밀도. low = 단순하게(4분), high = 촘촘하게(16분). 말이 없으면 비워 둬",
    )
    fills: bool | None = Field(
        default=None, description="필인과 다음 마디 첫 박 크래시. 말이 없으면 비워 둬 (새 구간 앞 · 멜로디가 쉬는 곳에만 — 다시 만들 때도 비워 두면 같은 자리 그대로). "
        "\"필인 넣어줘 · 4마디마다 필인\" = true, \"필인 없이\" = false",
    )
    rolls: bool | None = Field(
        default=None, description="하이햇 롤(32분 · 셋잇단으로 촤라락). 말이 없으면 비워 둬 (트랩만 넣음). \"롤 넣어줘\" = true, \"롤 빼줘\" = false",
    )
    variation: bool = Field(default=True, description="하이햇을 마디마다 조금씩 바꾼다 (16분 끼우기 · 열린 햇). \"마디마다 똑같이\"면 false")
    swing: float | None = Field(default=None, ge=50, le=75, description="8분음표 스윙 %. 말이 없으면 비워 둬 (로파이 57 · 붐뱁 54, 나머지 정박)")
    real_groove: bool = Field(
        default=True, description="실제 드러머 연주에서 찾아 쓴다 (록 · 붐뱁 · 로파이 · 팝 · 펑크 · 소울 · 재즈 · 라틴). "
        "\"기계처럼 · 격자에 딱 맞게 · 찍은 비트로\"면 false",
    )
    name: str | None = Field(default=None, max_length=40, description='새 트랙 이름 (한 트랙일 때). 없으면 "Drums" · 부분 이름')
    bars: tuple[Bar, Bar] | None = Field(default=None, description="[시작, 끝] 마디, 끝 포함. 없으면 곡 전체")
    beats: tuple[float, float] | None = Field(default=None, description="[시작, 끝) 박 — 화면에서 고른 부분. bars와 함께 쓰지 마")
    track_id: str | None = Field(default=None, description="다시 만들 드럼 트랙 하나 (\"하이햇만 다시\" = Hats 트랙). 처음 만들 때는 비워 둬")
    track_ids: list[str] | None = Field(
        default=None, description="다시 만들 드럼 트랙 여러 개 (나눠 만든 드럼 전체를 \"다른 버전\"으로 = 그 트랙들 모두)",
    )
    version: int = Field(default=1, ge=1, le=99, description="버전 번호. 처음은 1, \"다른 버전\"이면 앞 결과의 버전 + 1 (패턴 · 소리 조합이 바뀐다)")

    @model_validator(mode="after")
    def _check(self) -> "GenerateDrumsArgs":
        if self.bars and self.bars[0] > self.bars[1]:
            raise ValueError("bars는 [시작, 끝] 순서여야 해요 (시작 <= 끝).")
        if self.beats and (self.beats[0] < 0 or self.beats[0] >= self.beats[1]):
            raise ValueError("beats는 [시작, 끝) 순서여야 해요 (0 <= 시작 < 끝).")
        if self.bars and self.beats:
            raise ValueError("bars와 beats는 함께 쓸 수 없어요. 하나만 써요.")
        return self


def _fills_ko(plan: DrumPlan, whose: str = "") -> str:
    where = ", ".join(f"{k + 1}마디 끝 — {why}" for k, why in sorted((plan.fill_why or {}).items()))
    crash = f" · 크래시 {' · '.join(str(b + 1) for b in plan.crashes)}마디 첫 박 (묶음 시작)" if plan.crashes else ""
    if plan.fills:
        return f"{whose}필인 {plan.fills}번" + (f" ({where})" if where else "") + crash
    return ("필인 없음 (새 구간도, 멜로디가 쉬는 곳도 없어서)" if plan.fill_why is not None else "필인 없음") + crash


def _drums(project: Project, start: float, end: float, style: str | None, args: "GenerateDrumsArgs", version: int,
           ) -> tuple[list[Note], DrumPlan]:
    """샘플팩에 소리별로 나뉜 드럼 루프가 있고 프로듀서 비트 장르(LOOP_STYLES)면 그 루프의 리듬, 아니면 드러머 연주 · 손으로 쓴 패턴.
    "기계처럼 · 찍은 비트로"(real_groove false) · 롤 · "마디마다 똑같이"는 예전 그대로."""
    chosen = style or auto_style(project)
    if chosen in LOOP_STYLES and args.real_groove and args.rolls is not True and args.variation:
        made = loop_drums(project, start, end, chosen, version, current_library())
        if made is not None:
            return made
    return drum_notes(project, start, end, style, args.density, args.fills, args.swing, version, args.rolls, args.variation,
                      args.real_groove)


def _with_perc(every: list[Note], plan: DrumPlan, project: Project, start: float, end: float, version: int) -> list[Note]:
    """샘플팩에 퍼커션 원샷이 있으면 퍼커션 한 겹 — 그 샘플로 들린다 (auto_samples). "샘플팩 퍼커션으로 한 겹 더" (2026-12-06).
    shortcut: 내장 퍼커션 소리가 없어 샘플팩이 없으면 깔지 않는다 — 내장 콩가 · 셰이커를 넣으면 늘 깔기"""
    if plan.style == "rock" or not any(s.kind == "drum" and s.drum == "perc" for s in current_library()) or any(n.pitch == 63 for n in every):
        return every  # 루프에 퍼커션이 이미 있으면 그대로
    layer = perc_notes(every, plan, start, end, project.beats_per_bar, f"{project.id}:{version}")
    return sorted([*every, *layer], key=lambda n: (n.start, n.pitch))


def _drum_detail(plan: DrumPlan, version: int, sounds: dict[int, str] | None = None) -> str:
    """결과에 적을 소리 · 리듬. sounds: 그 트랙에 들어간 소리만 (Hats 트랙이면 햇 소리만)."""
    mixed = " · ".join(DRUM_SOUNDS[s][0] for s in (plan.palette.sounds if sounds is None else sounds).values())
    sound = f"{kit_name(plan.palette.kit)} 킷" + (f" + {mixed}" if mixed else "")
    if plan.loop is not None:
        feel = f"내 드럼 루프 '{plan.loop}'의 리듬 그대로 (원래 {plan.loop_bpm:g} BPM, 소리별로 나뉜 파일에서 킥 · 스네어 · 햇 자리를 읽음)"
        return f"{sound} · {feel} · {_fills_ko(plan)}" + (f" · 버전 {version}" if version > 1 else "")
    if plan.groove is not None:
        g = plan.groove
        feel = [f"실제 드러머 연주 {g.bars}마디 루프 (Groove MIDI의 {g.drummer} · {g.label} · 원래 {g.bpm}bpm)", DENSITY_KO[plan.density]]
        borrowed = f"같은 장르 다른 연주({plan.fill_from.drummer} · {plan.fill_from.label})의 " if plan.fill_from else "같은 연주의 " if g.fill else ""
        feel.append(_fills_ko(plan, borrowed))
        if g.features["swing"] >= 56:
            feel.append(f"연주의 스윙 {g.features['swing']}%")
        return f"{sound} · {' · '.join(feel)}" + (f" · 버전 {version}" if version > 1 else "")
    feel = [f"패턴 {plan.pattern}", DENSITY_KO[plan.density]]
    feel.append(_fills_ko(plan))
    if plan.swing != 50:
        feel.append(f"스윙 {plan.swing:g}%")
    hats = [w for w, on in (("마디마다 변주", plan.variation), ("롤", plan.rolls)) if on]
    if hats:
        feel.append(f"하이햇 {' · '.join(hats)}")
    return f"{sound} · {' · '.join(feel)}" + (f" · 버전 {version}" if version > 1 else "")


def _lanes_of(part: str | None) -> set[int] | None:
    return PARTS[part] if part else None


def _keep(notes: list[Note], lanes: set[int] | None) -> list[Note]:
    return [n for n in notes if lanes is None or n.pitch in lanes]


def _sounds(plan: DrumPlan, lanes: set[int] | None) -> dict[int, str]:
    return {k: v for k, v in plan.palette.sounds.items() if lanes is None or k in lanes}


def generate_drums(project: Project, args: GenerateDrumsArgs) -> ToolResult:
    """새로: 부분마다 따로 트랙(기본) 또는 한 트랙. 다시: 고른 드럼 트랙마다 그 트랙의 부분(Kick이면 킥만)을 다시 만든다."""
    bpb = project.beats_per_bar
    start, end = 0.0, song_end(project) or 4 * bpb  # 곡에 음이 없으면 4마디
    if args.bars:
        start, end = (args.bars[0] - 1) * bpb, args.bars[1] * bpb
    elif args.beats:
        start, end = args.beats
    ids = [*([args.track_id] if args.track_id else []), *(args.track_ids or [])]
    targets = []
    for tid in dict.fromkeys(ids):
        t = next((x for x in project.tracks if x.id == tid), None)
        if t is None or not t.is_drum:
            valid = ", ".join(f"{x.id}({x.name})" for x in project.tracks if x.is_drum) or "없음"
            raise ToolError(f"다시 만들 수 있는 드럼 트랙이 아니에요: {tid}. 드럼 트랙: {valid}", code="unknown_track")
        targets.append(t)
    style_ko = lambda plan: DRUM_STYLES[plan.style] + (  # noqa: E731
        "" if abs(bpb - 4) < 1e-6 else f" ({project.time_signature[0]}/{project.time_signature[1]} 기본 패턴)")
    bars_n = math.ceil(end / bpb - 1e-9) - int(start // bpb)
    lo, hi = start - EPS, end - EPS
    checks: list[str] = []

    def swing_of(plan: DrumPlan):
        return (plan.swing, SWING_GRID) if plan.swing != 50 else None

    if targets:
        # 다시 만들기: 그 트랙들을 뺀 곡으로. 스타일 말이 없으면 그 트랙의 킷에서 (로파이 킷 → 로파이)
        song = project.model_copy(update={"tracks": [t for t in project.tracks if t not in targets]})
        tracks = {t.id: t for t in project.tracks}
        lines, changed = [], 0
        style = args.style or next((KIT_STYLES[t.program] for t in targets if t.program in KIT_STYLES), None)
        lanes_of = {t.id: _lanes_of(track_part(t.notes)) for t in targets}

        def same(target, every, plan) -> bool:
            lanes = lanes_of[target.id]
            old = sorted((n.pitch, n.start) for n in target.notes if lo <= n.start < hi)
            new = sorted((n.pitch, n.start) for n in _keep(every, lanes))
            return new == old and (plan.palette.kit, _sounds(plan, lanes)) == (target.program, target.drum_sounds)

        # 모든 트랙이 같은 버전 — 한 트랙이라도 지금과 다르면 그 버전 (패턴이 같아도 킷 · 소리 조합이 다르면 다른 버전).
        # 트랙마다 따로 정했더니 3/4에서 햇만 다음 소리 조합으로 넘어가 킷이 섞였다
        for version in range(args.version, args.version + TRIES):
            every, plan = _drums(song, start, end, style, args, version)
            every = _with_perc(every, plan, song, start, end, version)
            if not all(same(t, every, plan) for t in targets):
                break
        for target in targets:
            lanes = lanes_of[target.id]
            notes, sounds = _keep(every, lanes), _sounds(plan, lanes)
            checks += check(notes, plan.palette.kit, drums=True, swing=swing_of(plan), starts=(start,), rolls=plan.rolls,
                            human=plan.groove is not None or plan.loop is not None)
            kept =[n for n in target.notes if not lo <= n.start < hi]
            tracks[target.id] = target.model_copy(update={
                "notes": sorted([*kept, *notes], key=lambda n: (n.start, n.pitch)), "program": plan.palette.kit,
                "program_set": True, "drum_sounds": sounds, **({"name": args.name} if args.name and len(targets) == 1 else {}),
            })
            changed += len(notes)
            lines.append(f"{target.name}({target.id}) 트랙을 {style_ko(plan)} 드럼 {bars_n}마디로 다시 깔았어요 · {_drum_detail(plan, version, sounds)}")
        # 내 샘플을 쓰던 드럼이면 새 버전에 새로 생긴 레인도 내 샘플로 (킷 소리가 섞이지 않게)
        out, mine = auto_samples(project.model_copy(update={"tracks": [tracks[t.id] for t in project.tracks]}),
                                 [t.id for t in targets if t.drum_samples], plan.style)
        return ToolResult(
            project=out, changed_notes=changed, changed_settings=True, summary=" / ".join(lines) + mine, checks=checks,
        )

    every, plan = _drums(project, start, end, args.style, args, args.version)
    every = _with_perc(every, plan, project, start, end, args.version)
    wanted = set(args.parts or PARTS)
    groups = [(p, PARTS[p]) for p in PARTS if p in wanted] if args.split else [(None, set().union(*(PARTS[p] for p in wanted)))]
    out = project
    made = []
    for part, lanes in groups:
        notes = _keep(every, lanes)
        if not notes:  # 비는 부분(3/4의 필인 · 크래시 등)은 트랙을 만들지 않는다
            continue
        new_id = new_track_id(out)
        default = PART_NAMES[part] if part else "Drums"
        name = args.name if args.name and len(groups) == 1 else free_name(out, default)
        track = Track(id=new_id, name=name, is_drum=True, program=plan.palette.kit, program_set=True,
                      drum_sounds=_sounds(plan, lanes), notes=notes)
        out = out.model_copy(update={"tracks": [*out.tracks, track]})
        checks += check(notes, plan.palette.kit, drums=True, swing=swing_of(plan), starts=(start,), rolls=plan.rolls,
                        human=plan.groove is not None or plan.loop is not None)
        made.append(track)
    if not made:
        raise ToolError("그 범위에 드럼을 깔 자리가 없어요.", code="empty_range")
    out, mine = auto_samples(out, [t.id for t in made], plan.style)
    names = " · ".join(f"{t.name}({t.id})" for t in made)
    what = f"새 드럼 트랙 {len(made)}개 {names}" if len(made) > 1 else f"새 드럼 트랙 {names}"
    return ToolResult(
        project=out, changed_notes=sum(len(t.notes) for t in made),
        summary=f"{what}에 {style_ko(plan)} 드럼 {bars_n}마디를 깔았어요 · {_drum_detail(plan, args.version)}"
        + (" · 트랙마다 드럼 킷을 따로 고를 수 있어요" if len(made) > 1 and not mine else "") + mine,
        checks=checks,
    )
