"""편곡 한 번에 = 오케스트레이션: arrange(계획표) → 순서대로 실행 → 점검.

LLM은 계획표(어떤 파트를 어느 마디에, 장르 · 진행 · 더 꽉 차게 할 구간)만 쓰고, 순서 · 실행 · 점검은 코드가 한다.
한 번에 여러 파트를 LLM이 생성 도구를 하나씩 이어 부르던 때는 (평가 전 기준선, docs/devlog.md v0.3-9)
- 베이스를 드럼보다 먼저 만들어 킥에 못 맞추고, "5마디부터 드럼이랑 베이스도"에서 패드를 지우고,
- "9마디부터 더 꽉 차게"라고 해 놓고 실제로 더 촘촘한지 보지 않았고, 새 트랙이 멜로디 · 다른 트랙과 반음으로 부딪혀도 몰랐다.

실행 순서: 드럼 → 멜로디 → 베이스(킥에 맞추려고 드럼 다음) → 패드 → 반주 → 아르페지오 (위 화음 트랙은 앞 트랙을 피해 높이를 고른다).
멜로디는 새로 짓는 파트라 사용자가 멜로디를 말했을 때만 — 베이스 · 화음은 멜로디와 부딪히지 않게 음을 고르니 멜로디가 먼저.
장르를 말하면 그 장르에 어울리는 베이스 무늬 · 악기와 반주 악기를 기본으로 (재즈 = 워킹 · 어쿠스틱 베이스 · 피아노).
화음 트랙이 둘 넘게 쌓이면 높이를 나눈다 (패드 아래 · 반주 가운데 · 아르페지오 위).
"더 꽉 차게 · 덜어 내게"(lift) 구간은 드럼 밀도를 한 단계 올리거나 내려 그 구간만 다시 깐다.
말이 없으면 앞은 단순하게 · 뒤로 갈수록 파트마다 조금씩 더 치게 한다 (app/arrange/build.py).
그래도 점검에서 "더 꽉 차게"가 안 찼으면 그 구간에만 반주(또는 아르페지오) 한 겹을 더한다 — 코드가 하는 첫 고치기.
점검은 app/arrange/review.py. 결과는 다른 편집처럼 미리보기 → 적용, 파트마다 "다른 버전"은 지금처럼 generate_* 도구로.
나중에 붙일 파트(대선율 · 내 루프)는 ROLES · _run_part에 한 줄씩 더한다.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import replace
from collections.abc import Callable
from functools import partial
from math import log2
from random import Random
from statistics import median
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.json_schema import SkipJsonSchema

from app.arrange.build import LONG, develop, levels, spans
from app.arrange.read import read_song
from app.arrange.review import CLASH_LIMIT, OVERLAP, review as run
from app.generate import funk, jpop, riff, sheet, vary
from app.generate.chords import ARP_STYLES, GENRE_COMP, follow, place
from app.generate.extras import LEAD_BASS, PICKED, SAMPLED
from app.generate.jpop import SHORT, describe, sections
from app.generate.moods import GUITARS, SOUNDS, Sound, pick_sounds
from app.generate.sheet import Part
from app.generate.sheets import SHEETS
from app.generate.stack import ASIDE_SOUND, DARKER, KEYS, LEAD, SYNTHS, TUNE_KINDS, TUNES, WANTED, Wanted
from app.harmony import ChordSpan
from app.harmony.analyze import is_line, melody_ids
from app.harmony.dress import dress
from app.harmony.harmonize import song_chords
from app.harmony.reharm import INTERVALS
from app.harmony.progressions import Mood
from app.models.project import BandPlan, Note, Project, SampleRef, Track
from app.models.sound import role_of
from app.tools import genres
from app.tools.harmony import plan_song
from app.tools.base import Bar, ToolError, ToolResult
from app.tools.loops import LAYER_KO, TrackUse, layers, leading, pushed, settle
from app.tools.instrument import display_name
from app.tools.loops import level as loop_level
from app.tools.samples import ALIKE, FAR, NEAR, NOT_NOTES, ROUGH, SUNG, UNPLAYABLE, VOICE, Character, Pick, SampleInfo, alike, auto_samples, current_library, recommend, unlike, usable
from app.tools.sounds import sound_rows
from app.tools.tracks import MAX_TRACKS
from app.tools.generate import (
    DRUM_STYLES, NEXT_SOUNDS, GenerateBasslineArgs, GenerateChordsArgs, GenerateDrumsArgs, GenerateMelodyArgs, generate_bassline,
    generate_chords, generate_drums, generate_melody,
)

Role = Literal["drums", "melody", "bass", "pad", "keys", "arp"]
ROLES: tuple[Role, ...] = ("drums", "melody", "bass", "pad", "keys", "arp")  # 실행 순서
ROLE_KO = {"drums": "드럼", "melody": "멜로디", "bass": "베이스", "pad": "패드", "keys": "반주", "arp": "아르페지오"}
PATTERN = {"pad": "pad", "keys": "stab", "arp": "arpeggio"}
PART_OF = {"bass": "bass", "pad": "pad", "keys": "keys", "pluck": "arp", "lead": "melody"}  # 소리 역할 → 편곡 파트
STACK = {"pad": "low", "keys": "mid", "arp": "high"}  # 화음 트랙이 둘 넘으면 이 높이로 나눈다
DensityLevel = Literal["low", "mid", "high"]
LEVELS: tuple[DensityLevel, ...] = ("low", "mid", "high")

# 장르마다 어울리는 기본값 (계획에 말이 없을 때만). 생성기는 곡 편성으로 소리를 고르는데, 신스 리드가 있는 곡에서 "재즈풍"이라고
# 해도 신스 베이스가 나왔다 (기준선 L4) — 장르를 말했으면 장르를 먼저 본다
GENRE_BASS_STYLE = {"jazz": "walking", "house": "octave"}
GENRE_BASS = {"jazz": 32, "soul": 33, "funk": 36, "rock": 34, "latin": 32, "house": 38, "trap": 38,
              "lofi": 33}  # 어쿠스틱 · 핑거 · 슬랩 · 피크 · 신스
GENRE_KEYS = {"jazz": 0, "soul": 4, "lofi": 0, "boombap": 4, "rock": 0, "latin": 0, "funk": 4}  # 피아노 · 전자 피아노
# 로파이: 사각파 리드 멜로디 곡에 "로파이 느낌으로"라고 했더니 편성을 전자 음악으로 보고 신스 베이스 · 헤일로 패드 · 전자 피아노가
# 깔려 "진짜 유치한 악기들"이라는 말을 들었다 (2026-11-13). 고음질 녹음이 있는 피아노(Salamander) · 핑거 베이스로,
# 패드는 고음질 녹음이 없어 신스 느낌이 덜한 따뜻한 패드로
GENRE_PAD = {"lofi": 89, "rock": 18}  # 록에 신스 패드가 깔렸다 ([듣기111]) → 록 오르간
LOCKING = ("House Piano", "Keys", "Stab", "Chop Keys", "Soft Keys", "Cut Guitar")  # 아래 장르에서 베이스와 맞물려 치는 화음 악기
LOCKED = {"kpop", "pop", "house", "reggaeton", "afrobeats", "synthpop", "deephouse", "techhouse", "amapiano", "ukgarage"}  # 메인 루프까지 밴드와 맞물려 치고, 덜 닮은 샘플 대신 기본 악기를 쓰는 장르
DARK = {"drill"}  # 분위기를 말하지 않아도 어둡게: "드릴은 좀더 어둡고 공격적인 음악이야" (2026-12-29). 밝게 해 달라고 하면 그 말대로
RECORDED = {"ballad", "acoustic", "traprock", "neosoul"}  # 피아노 · 기타 · 현이 얼굴인 장르: 샘플 하나를 늘려 치지 않고 녹음된 악기로
HANDMADE = {0, 4, 24, 25, 27, 28, 29, 30, 33, 40, 42, 46, 48, 49, 60, 73}
SPARSE_COMP = {"lofi", "trap", "boombap"}  # 반주 리듬이 성긴 장르 (app/generate/chords.py GENRE_COMP)
# 꽉 채우려고 더하는 아르페지오는 16분음표로 (chords.ARP_STYLES 3번째). 8분음표로는 예전 반주(마디당 16음)보다 덜 차서
# 드럼이 촘촘하게 나온 날엔 "더 꽉 차게"가 안 찼다
LIFT_ARP = 3
TAKES = 12
# 기본 악기 패드의 볼륨: 한 트랙씩 음원으로 뽑아 재서 -29 LUFS로. 모두 100이던 때는 소울에서 스트링이 가장 큰 소리였다 (전체보다 4dB만 작음, 2026-12-28)
PAD_BACK = {48: 78, 49: 75, 52: 75, 88: 75, 89: 80, 90: 83, 94: 93}


class PartPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Role = Field(description="drums · melody(새 멜로디 — 멜로디를 만들어 달라고 했을 때만) · bass · pad(길게 누르는 화음) · keys(끊어 치는 반주 · 컴핑) · arp(아르페지오)")
    bars: tuple[Bar, Bar] | None = Field(default=None, description="[시작, 끝] 마디, 끝 포함. 없으면 곡 전체")
    program: int | None = Field(default=None, ge=0, le=127,
                                description="악기(GM). 악기 이름을 말했으면 꼭 넣어 ('피아노 반주' → 0, '전자 피아노' → 4). 말이 없으면 비워 둬")
    bass_style: Literal["root", "root_fifth", "octave", "walking"] | None = Field(
        default=None, description="bass만. 말이 없으면 비워 둬 (장르에 맞춰)")
    density: DensityLevel | None = Field(default=None, description="drums만. 하이햇 밀도. 말이 없으면 비워 둬")
    style: Literal["lofi", "boombap", "house", "trap", "pop", "rock", "funk", "soul", "jazz", "latin"] | None = Field(
        default=None, description="drums만. 드럼 장르가 전체 style과 다를 때만")  # 모델이 파트 안에 넣는 일이 있어 받아 준다 (기준선 L4)
    height: Literal["low", "mid", "high"] | None = Field(default=None, description="pad · keys · arp만. 말이 없으면 비워 둬")
    tone: Character | None = Field(default=None, description="style이 kpop · trap · pop · rnb일 때 pad · keys · arp(메인 루프)만. 이 곡에 어울리는 소리의 성격 — 같은 패드 · 벨이라도 수십 가지라 가장 가까운 샘플을 고른다")

    @model_validator(mode="after")
    def _check(self) -> "PartPlan":
        if self.bars and self.bars[0] > self.bars[1]:
            raise ValueError("bars는 [시작, 끝] 순서여야 해요 (시작 <= 끝).")
        return self


class LiftPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bars: tuple[Bar, Bar] = Field(description="[시작, 끝] 마디, 끝 포함")
    energy: Literal["higher", "lower"] = Field(description="higher = 더 꽉 차게 · 세게, lower = 덜어 내게 · 조용하게")


class ArrangeArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    parts: list[PartPlan] = Field(min_length=1, max_length=8, description="깔 파트들. 순서는 상관없다 (코드가 드럼 → 멜로디 → 베이스 → 화음 순으로)")
    style: Literal["lofi", "boombap", "house", "trap", "pop", "rock", "funk", "soul", "jazz", "latin", "jpop", "kpop", "rnb", "drill", "melodic", "rage", "plugg", "jersey", "reggaeton", "afrobeats", "kpop_hiphop", "synthpop", "ballad", "acoustic", "trapsoul", "neosoul", "deephouse", "techhouse", "amapiano", "ukgarage", "traprock", "hiphop"] | None = Field(
        default=None, description="장르. 말이 없으면 비워 둬 (다섯 역할을 다 넣고 비워 두면 어울리는 장르 셋을 카드로 보여 주고 사용자가 고른다). jpop = J-POP 밴드 (drums · bass · keys · arp · pad를 다 넣으면 기타 넷 · 피아노 · 스트링까지 구간마다 다르게). funk = 펑크 밴드 (다섯 역할을 다 넣으면 슬랩 베이스 · 클라비넷 · 커팅 기타 · 브라스가 한 그루브로). kpop(하우스 · UK 개러지) · pop · rnb도 다섯 역할을 다 넣으면 한 그루브로 짠 밴드. "
                                  "힙합의 갈래: trap = 트랩, melodic = 멜로딕 트랩(재즈 화음을 치는 두 손 피아노), rage = 레이지, plugg = 플러그, drill, boombap, jersey = 저지 클럽, lofi. 힙합이라고만 하고 갈래를 말하지 않았으면 hiphop — 갈래 셋을 카드로 보여 준다. "
                                  "K-POP의 갈래: kpop_hiphop = 힙합 댄스, synthpop, ballad, acoustic(팝도 이 셋). R&B의 갈래: trapsoul, neosoul. 하우스의 갈래: deephouse, techhouse, amapiano, ukgarage. traprock = 록 기타 + 트랩 드럼. "
                                  "갈래를 말했으면 그 이름, 팝 · K-POP · R&B · 하우스라고만 했으면 pop · kpop · rnb · house (갈래 셋이 카드로 나온다)")
    ask: SkipJsonSchema[bool] = Field(default=False, description="LLM이 부른 것인가 (agent/loop.py가 적는다). 큰 장르 이름만 말했으면 갈래를 카드로 묻는다")
    mood: list[Mood] | None = Field(default=None, min_length=1, max_length=3, description=(
        "사용자가 말한 분위기에 가까운 것 (suggest_chords의 mood와 같게). style이 kpop · trap · pop · rnb면 메인 루프 · 건반 · 패드의 악기와 메인 루프의 멜로디가 이 분위기를 따른다. "
        "분위기를 말하지 않았으면 비워 둬"))
    picked: bool = Field(default=False, description="사용자가 깔 파트를 하나하나 집어 말했거나('드럼이랑 베이스, 패드만') 어떤 파트를 빼 달라고 했을 때만 true. false면 코드가 빠진 파트를 채운다")
    hook: str | None = Field(default=None, max_length=80, description="메인 루프의 멜로디. 비워 두면 샘플팩의 멜로디 미디에서 곡에 맞는 것을 고르고, 없으면 새로 짓는다. 사용자가 미디 이름을 말했으면 그 이름 일부, 샘플팩 멜로디 말고 새로 지어 달라고 했으면 new")
    progression: list[str] | None = Field(
        default=None, min_length=1, max_length=16, description='사용자가 말한 코드 진행. 없으면 비워 둬 — 곡의 코드를 따른다')
    bars_per_chord: Literal[0.5, 1, 2, 4] = Field(default=1, description="progression에서 한 코드의 마디 수")
    lift: list[LiftPlan] | None = Field(default=None, max_length=4, description="더 꽉 차게 · 덜어 내게 할 구간. 말이 없으면 비워 둬")
    given: list[TrackUse] | None = Field(
        default=None, max_length=8, description="곡에 이미 있는 트랙이 무엇인지 (드럼 · 베이스 말고). 사용자가 한 말이 먼저, 없으면 곡 정보의 음 모양을 보고 정한다. "
        "메인 루프가 없는 곡이면 밴드(kpop · trap · pop · rnb)가 메인 루프를 새로 짓는다")


def review(project: Project, new_ids: set[str], wanted: list):  # noqa: ANN201
    # app.arrange는 app.tools를 불러서(악기 이름), 여기서 맨 위에 부르면 app.arrange를 먼저 부를 때 순환 import가 된다
    return run(project, new_ids, wanted)


def _new_ids(before: Project, after: Project) -> list[str]:
    old = {t.id for t in before.tracks}
    return [t.id for t in after.tracks if t.id not in old]


def _segments(bars: tuple[int, int], lifts: list[LiftPlan]) -> list[tuple[tuple[int, int], str | None]]:
    """파트 범위를 lift 구간으로 쪼갠다: [((시작, 끝), None | higher | lower)]."""
    cuts = sorted({bars[0], bars[1] + 1, *(b for lf in lifts for b in (lf.bars[0], lf.bars[1] + 1) if bars[0] < b <= bars[1])})
    out = []
    for a, b in zip(cuts, cuts[1:]):
        energy = next((lf.energy for lf in lifts if lf.bars[0] <= a and b - 1 <= lf.bars[1]), None)
        out.append(((a, b - 1), energy))
    return out


def _shift(level: DensityLevel, energy: str | None) -> DensityLevel:
    i = LEVELS.index(level)
    return LEVELS[min(2, i + 1)] if energy == "higher" else LEVELS[max(0, i - 1)] if energy == "lower" else level


ROOM = 10  # 마디당 햇. 더 꽉 차게 할 구간이 있으면 바탕은 이보다 성기게 (8분 햇쯤)


def _hats(project: Project, ids: set[str], bars: tuple[int, int]) -> float:
    """마디당 햇 · 라이드 수"""
    lo, hi = (bars[0] - 1) * project.beats_per_bar, bars[1] * project.beats_per_bar
    return sum(n.pitch in (42, 44, 46, 51, 53) and lo <= n.start < hi for t in project.tracks if t.id in ids for n in t.notes) / (bars[1] - bars[0] + 1)


def _drums(project: Project, part: PartPlan, args: ArrangeArgs, song_bars: int) -> ToolResult:
    """드럼. lift 구간이 걸치면 처음엔 범위 전체를 깔고, lift 구간만 밀도를 바꿔 같은 트랙들에 다시 깐다."""
    bars = part.bars or (1, song_bars)
    style = part.style or args.style
    lifted = [(seg, e) for seg, e in _segments(bars, args.lift or []) if e]

    def lay(on: Project, density: str | None, at: tuple[int, int], ids: list[str] | None, enough, sign: int) -> tuple[ToolResult, float]:
        """장르에 맞는 순서로 보다가 햇이 enough인 첫 연주. 없으면 가장 꽉 찬(sign 1) · 성긴(-1) 연주. (결과, 마디당 햇)"""
        tries = []
        for version in range(1, 16):
            r = generate_drums(on, GenerateDrumsArgs(style=style, density=density, bars=at, track_ids=ids, version=version))
            assert r.project is not None
            tries.append((r, _hats(r.project, set(ids or _new_ids(on, r.project)), at)))
            if enough(tries[-1][1]):
                break
        return max(tries, key=lambda x: sign * x[1])

    # 구간을 더 꽉 차게 할 자리를 남긴다: 바탕이 이미 16분 햇이면 더 채울 수가 없었다
    room = lifted and part.density is None and any(e == "higher" for _, e in lifted)
    first = lay(project, None, bars, None, lambda h: h <= ROOM, -1)[0] if room else \
        generate_drums(project, GenerateDrumsArgs(style=style, density=part.density, bars=part.bars))
    if not lifted:
        return first
    assert first.project is not None
    made = _new_ids(project, first.project)
    out, lines = first.project, [first.summary]
    for seg, energy in lifted:
        level = _shift(part.density or "mid", energy)
        was = _hats(first.project, set(made), bars)
        up = energy == "higher"
        again = lay(out, level, seg, made, lambda h: h > was * 1.1 if up else h < was * 0.9, 1 if up else -1)[0]
        assert again.project is not None
        out = again.project
        lines.append(f"{seg[0]}~{seg[1]}마디는 하이햇 {'촘촘하게' if level == 'high' else '단순하게' if level == 'low' else '보통'}")
    return ToolResult(project=out, changed_notes=sum(len(t.notes) for t in out.tracks if t.id in made),
                      summary=" · ".join(lines), checks=first.checks)


def _run_part(project: Project, part: PartPlan, args: ArrangeArgs, song_bars: int, height: str | None,
              version: int = 1) -> ToolResult:
    if part.role == "drums":
        return _drums(project, part, args, song_bars)
    res = _melodic(project, part, args, height, version)
    if part.program is not None:  # 사용자가 악기를 말했으면 그 악기 (장르 기본 악기는 내 샘플로 바꾼다)
        return res
    assert res.project is not None
    new = _new_ids(project, res.project)
    out, mine = auto_samples(res.project, new, args.style)
    if part.role == "pad" and args.style and any(p.role in ("keys", "arp") for p in args.parts):  # 화음이 패드뿐이면 물리지 않는다
        out = out.model_copy(update={"tracks": [t.model_copy(update={"volume": PAD_BACK.get(t.program, t.volume)}) if t.id in new and not t.sample else t for t in out.tracks]})
    return res.model_copy(update={"project": out, "summary": res.summary + mine})


def _take(project: Project, part: PartPlan, args: ArrangeArgs) -> int:
    """곡마다 다른 화음 모양 · 아르페지오에서 시작한다 (늘 버전 1이라 장르가 같으면 음이 똑같았다, [듣기110]). 다시 깔면 달라진다.
    건반은 같이 까는 베이스가 장르 리듬을 칠 때만 — 이미 있던 베이스는 버전 1이라야 따라 친다"""
    if not args.style or (part.role == "keys" and all(p.role != "bass" for p in args.parts)):
        return 0
    r = Random(f"{project.id}:{project.version}:{part.role}")
    return len(ARP_STYLES) * r.randrange(4) + r.choice((0, 1, 4, 5)) if part.role == "arp" else r.randrange(TAKES)  # 아르페지오는 8분음표인 것만


def _melodic(project: Project, part: PartPlan, args: ArrangeArgs, height: str | None, version: int) -> ToolResult:
    if part.role == "melody":
        return generate_melody(project, GenerateMelodyArgs(
            program=part.program, progression=args.progression, bars_per_chord=args.bars_per_chord, bars=part.bars, genre=args.style,
        ))
    if part.role == "bass":
        return generate_bassline(project, GenerateBasslineArgs(
            style=part.bass_style or GENRE_BASS_STYLE.get(args.style or "", "root"),
            program=part.program if part.program is not None else GENRE_BASS.get(args.style or ""),
            progression=args.progression, bars_per_chord=args.bars_per_chord, bars=part.bars, genre=args.style,
        ))
    program = part.program
    if program is None:
        program = {"keys": GENRE_KEYS, "pad": GENRE_PAD}.get(part.role, {}).get(args.style or "")
    return generate_chords(project, GenerateChordsArgs(
        pattern=PATTERN[part.role], height=part.height or height, program=program,  # type: ignore[arg-type]
        progression=args.progression, bars_per_chord=args.bars_per_chord, bars=part.bars, style=args.style,
        version=version + (_take(project, part, args) if version != LIFT_ARP else 0),
    ))


def _fill_lifts(project: Project, args: ArrangeArgs, parts: list[PartPlan], new_ids: set[str],
                wanted: list) -> tuple[Project, list[dict], list[str]]:
    """점검에서 "더 꽉 차게" 구간이 안 찼으면 그 구간에만 반주(없으면) · 아르페지오를 더한다. 이미 둘 다 있으면 그대로 (점검에 남음)."""
    rows: list[dict] = []
    made: list[str] = []
    used = {p.role for p in parts}
    for lf in review(project, new_ids, wanted).lifts:
        if lf.ok or lf.energy != "higher":
            continue
        # 로파이 · 트랩 · 붐뱁 반주는 일부러 성기게(두 마디에 네 번쯤) 쳐서 더해도 안 찬다 → 8분음표 아르페지오부터
        order = ("arp", "keys") if args.style in SPARSE_COMP else ("keys", "arp")
        role: Role | None = next((r for r in order if r not in used), None)
        if role is None:
            continue
        part = PartPlan(role=role, bars=lf.bars)
        try:
            res = _run_part(project, part, args, 0, STACK[role], LIFT_ARP if role == "arp" else 1)
        except ToolError:
            continue
        assert res.project is not None
        ids = _new_ids(project, res.project)
        project = res.project
        made += ids
        new_ids |= set(ids)
        used.add(role)
        rows.append({"role": role, "bars": f"{lf.bars[0]}~{lf.bars[1]}마디", "ok": True, "auto": True,
                     "summary": f"{lf.bars[0]}~{lf.bars[1]}마디가 드럼만으로는 꽉 차지 않아 그 구간에만 더했어요 — {res.summary}",
                     "tracks": [t.name for t in project.tracks if t.id in ids]})
    return project, rows, made


def _score(report) -> tuple[int, float, int]:  # noqa: ANN001
    return len(report.problems), round(report.clash_beats, 2), len(report.overlaps)


def _fix(project: Project, args: ArrangeArgs, song_bars: int, done: list[dict], new_ids: list[str], wanted: list,
         report):  # noqa: ANN001, ANN202
    """고치기 (점검 → 고치기 → 다시 점검): 점검에 걸리면 새로 깐 화음 트랙을 다른 높이 · 보이싱으로 다시 깔아 보고 가장 덜 걸리는 것을 남긴다.
    생성기가 음을 고를 때 이미 부딪힘을 피하지만 남는 게 많았다 — "드럼 · 베이스 · 반주"를 허밍 노래 40곡에 깔면 15~21곡,
    저장소 샘플 MIDI 8곡 중 5~6곡이 점검에 걸렸다(반음 부딪힘 · 반주가 멜로디 음역에 겹침, 2026-11-26).
    LLM에 맡기지 않는 건 결과가 매번 같고 숫자로 잴 수 있어서. 사용자가 높이를 말한 파트는 보이싱만 바꾼다. 화음 트랙 뒤쪽부터."""
    lines: list[str] = []
    for d in reversed([d for d in done if d["part"].role in PATTERN]):
        if not report.problems:
            break
        part: PartPlan = d["part"]
        heights = [part.height] if part.height else ["low", "mid", "high"]
        best = (_score(report), project, d["ids"], report, None, None, d["height"], 1)
        base = project.model_copy(update={"tracks": [t for t in project.tracks if t.id not in d["ids"]]})
        others = [i for i in new_ids if i not in d["ids"]]
        for h in heights:
            for version in (1, 2, 4, 5) if args.style else (1, 2):  # 3은 꽉 채우는 아르페지오 (LIFT_ARP)
                if (h, version) == (d["height"] or part.height, 1):
                    continue  # 처음 깐 것
                try:
                    res = _run_part(base, part, args, song_bars, h, version)
                except ToolError:
                    continue
                assert res.project is not None
                ids = _new_ids(base, res.project)
                r = review(res.project, set(others + ids), wanted)
                if _score(r) < best[0]:
                    best = (_score(r), res.project, ids, r, res.summary, res.checks, h, version)
        if best[4] is None:
            continue
        before = report
        _, project, ids, report, summary, checks, h, version = best
        new_ids[:] = [i for i in new_ids if i not in d["ids"]] + ids
        d.update(ids=ids, height=h, summary=summary, checks=checks)
        how = {"low": "낮게", "mid": "가운데로", "high": "높게"}.get(h or "", "")
        lines.append(f"{ROLE_KO[part.role]}가 점검에 걸려 {how + ' · ' if how else ''}{'다른 보이싱으로 ' if version > 1 else ''}다시 깔았어요"
                     f" (부딪힘 {before.clash_beats:.1f} → {report.clash_beats:.1f}박, 걸린 것 {len(before.problems)} → {len(report.problems)})")
    if report.problems:
        project, report, line = _drop_rubs(project, done, new_ids, wanted, report)
        lines += [line] if line else []
    return project, report, lines


def _drop_rubs(project: Project, done: list[dict], new_ids: list[str], wanted: list, report, chords: list[ChordSpan] = ()):  # noqa: ANN001, ANN202
    """그래도 걸리면 새 화음 트랙에서 다른 트랙(멜로디 · 베이스)과 반음으로 오래 부딪히는 음만 뺀다 — 점검과 같은 잣대(겹침 0.5박 · 단2/단9).
    다시 깔아도 안 풀리는 건 화음 음 자체가 멜로디와 반음이라서였다(허밍 노래: 멜로디 D 위에 Eb 화음). 같은 자리에 두 음 넘게 남을 때만 뺀다.
    chords: 코드에 적힌 장7도(maj7의 7음 · 단9의 9음)는 색이라 빼지 않는다."""
    spans = [(c.start, c.end, {(c.root + i) % 12 for i in INTERVALS.get(c.quality, ())}) for c in chords if c.root is not None]

    def color(n: Note, o: Note) -> bool:
        at = max(n.start, o.start) + .06
        return abs(n.pitch - o.pitch) % 12 == 11 and any(a <= at < z and {n.pitch % 12, o.pitch % 12} <= tones for a, z, tones in spans)

    harm = {i for d in done if d["part"].role in PATTERN for i in d["ids"]}
    others = [(t.name, n) for t in project.tracks if t.id not in harm and t.tonal for n in t.notes]
    dropped: dict[tuple[str, str], int] = {}  # (화음 트랙, 부딪힌 트랙) → 뺀 음 수 — 답이 다른 부딪힘과 섞어 말하지 않게 짝을 적는다
    tracks = []
    for t in project.tracks:
        if t.id not in harm:
            tracks.append(t)
            continue
        at: dict[float, int] = {}
        for n in t.notes:
            at[n.start] = at.get(n.start, 0) + 1
        keep = []
        for n in sorted(t.notes, key=lambda n: (n.start, n.pitch)):
            rub = next((name for name, o in others if abs(n.pitch - o.pitch) % 12 in (1, 11)
                        and min(n.start + n.duration, o.start + o.duration) - max(n.start, o.start) >= OVERLAP and not color(n, o)), None)
            if rub and at[n.start] > 2:
                at[n.start] -= 1
                dropped[(t.name, rub)] = dropped.get((t.name, rub), 0) + 1
                continue
            keep.append(n)
        tracks.append(t.model_copy(update={"notes": keep}))
    if not dropped:
        return project, report, None
    fixed = project.model_copy(update={"tracks": tracks})
    after = review(fixed, set(new_ids), wanted)
    if _score(after) >= _score(report):
        return project, report, None
    by_track: dict[str, list[str]] = {}
    for (h, o), k in dropped.items():
        by_track.setdefault(h, []).append(f"{o}({k}개)")
    # 이유를 먼저 쓴다 — 뒤에 이유를 붙이면 답이 남은 다른 문제(원래 패드와 음역 겹침)를 이유로 바꿔 말했다
    what = " / ".join(f"{', '.join(v)}가 반음으로 부딪혀서 {h}의 그 음 {sum(k for (hh, _), k in dropped.items() if hh == h)}개를 뺐어요"
                      for h, v in by_track.items())
    return fixed, after, f"{what} (부딪힘 {report.clash_beats:.1f} → {after.clash_beats:.1f}박)"


def _build(song: Project, project: Project, args: ArrangeArgs, done: list[dict], song_bars: int) -> tuple[Project, str | None]:
    """구간마다 연주가 자라게. lift를 말했으면 그 말대로 두고, 마디 · 밀도 · 베이스 무늬를 말한 파트는 건드리지 않는다."""
    level = [] if args.lift else levels(song, song_bars)
    if not level:
        return project, None
    free = [d for d in done if d["part"].bars is None]
    # 화음이 패드뿐이면 쉬지 않는다 — 앞이 멜로디 · 베이스만 남아 비어 보인다
    if not (any(d["part"].role in ("keys", "arp") for d in done) or any(t.role in ("pad", "keys", "pluck") for t in read_song(song).melodic)):
        level = [max(1, x) for x in level]
    ids = lambda role, ok=lambda p: True: {i for d in free if d["part"].role == role and ok(d["part"]) for i in d["ids"]}
    walks = GENRE_BASS_STYLE.get(args.style or "") == "walking"
    pads, drums, bass = ids("pad"), ids("drums", lambda p: p.density is None), ids("bass", lambda p: p.bass_style is None and not walks)
    if song_bars < LONG:
        drums, bass = set(), set()
    out = develop(project, level, pads, drums, bass)
    before = {t.id: t.notes for t in project.tracks}
    changed = {t.id for t in out.tracks if t.notes != before[t.id]}
    what = [text for i, text in ((pads, "패드"), (drums, "드럼"), (bass, "베이스")) if i & changed]
    if not what:
        return project, None
    return out, f"{spans({b + 1 for b, x in enumerate(level) if x < 2})}는 단순하게, 뒤로 갈수록 {' · '.join(what)}가 조금씩 더 치게 했어요"


def _review_for_llm(report) -> dict:  # noqa: ANN001
    """문제 기준 아래 반음 부딪힘은 이름을 바꿔 보낸다 — "clashes"로 보내면 걸린 것으로 세어 "두 가지가 걸렸어요"라고 했다."""
    data = report.data()
    if report.clash_beats <= CLASH_LIMIT:
        data["짧게 스치는 곳 (문제 아님)"] = data.pop("clashes")
    return data


def _bars_text(part: PartPlan, song_bars: int) -> str:
    a, b = part.bars or (1, song_bars)
    return "전체" if (a, b) == (1, song_bars) else f"{a}~{b}마디"


BAND_KEYS = 30  # 디스토션 기타
# 파트를 따로 깔지 않고 한 덩어리로 짜는 장르: (이름, 짜는 함수, 역할에 악기를 말했을 때 남길 트랙)
BANDS = {"jpop": ("J-POP 밴드", jpop.band, {"keys": "Piano", "arp": "Clean Guitar"}), "funk": ("펑크 밴드", funk.band, {"keys": "Clav"}),
         **{style: (s.title, partial(sheet.band, s), {}) for style, s in SHEETS.items()}}  # 힙합(trap) · 팝도: "둘 다 새 밴드로" ([듣기88])
BORROW = {"jpop": "rock", "kpop": "house", "rnb": "soul", "drill": "trap", "reggaeton": "latin", "afrobeats": "latin", "melodic": "trap", "rage": "trap", "plugg": "trap", "jersey": "house",
          "kpop_hiphop": "trap", "trapsoul": "trap", "traprock": "trap", "neosoul": "soul", **dict.fromkeys(("synthpop", "ballad", "acoustic"), "pop"), **dict.fromkeys(("deephouse", "techhouse", "amapiano", "ukgarage"), "house")}  # 파트를 따로 만드는 도구(멜로디 · 드럼 무늬 …)에 없는 장르가 빌리는 장르


def _score_of(style: str, grooves: dict[str, str]) -> sheet.Sheet:
    mine = vary.fresh(SHEETS[style], grooves)
    return vary.unplugged(mine, grooves["strum"]) if "strum" in grooves else mine


def _player(style: str, grooves: dict[str, str]) -> Callable[..., list[Track]]:
    """그 장르의 밴드가 이 곡의 리듬으로"""
    return partial(sheet.band, _score_of(style, grooves)) if style in SHEETS else partial(BANDS[style][1], seeds=grooves)


def face_of(plan: BandPlan) -> str:
    """메인 루프를 어느 장르의 손으로 치나 (riff.played_like). 대개 그 장르, 두 손 피아노나 기타를 고른 곡은 다른 장르"""
    return plan.grooves.get("face", plan.style)


BAND_NOTE = ("이 밴드는 소리 · 크기 · 좌우 자리까지 정해서 깔았으니 set_sounds를 이어서 부르지 않아도 돼요 (사용자가 바꿔 달라고 하면 list_sounds부터). "
             "답에는 편성과 구간을 한두 문장으로")


LOOP_TRACK = "Main Loop"
ANSWER_VOLUME = 122  # 그때 앱 기본 악기의 볼륨: 짧은 두 음을 음원으로 뽑아 재니 샘플보다 4 ~ 5dB 작았다
ANSWER = "Answer"  # 노래가 쉬는 자리에 답하는 악기가 목소리가 아닐 때의 트랙 이름
LAYER_ROLE = {"top": "lead", "mid": "keys", "low": "pad"}  # 올린 루프를 나눈 층이 맡는 역할
LAYER_DB = {"mid": -4, "low": 3}  # 얼굴이 묻히지 않게 — 사람 루프 334개의 스템 크기(화음 -6, 패드 -9dB)에 맞춘 값


def _mood(args: ArrangeArgs) -> int | None:
    """LLM이 건반 · 패드에 적은 밝기"""
    said = {p.role: p for p in args.parts}
    return next((p.tone.bright for r in ("keys", "pad") if (p := said.get(r)) and p.tone and p.tone.bright), None)


def _split(track: Track, style: str, new_id: Callable[[], str]) -> list[Track]:
    """올린 루프를 층마다 다른 악기로 (loops.layers). 원래 트랙은 곡의 얼굴인 맨 위 층이 되고, 소리는 그 장르의 메인 루프 · 건반 · 패드."""
    voice, parts = riff.VOICES[style], {p.role: p for p in SHEETS[style].parts}
    out = []
    for name, notes in layers(track).items():
        program, pan = (voice.program, voice.pan) if name == "top" else (parts[LAYER_ROLE[name]].program, {"mid": -14, "low": 0}[name])
        t = track.model_copy(update={"notes": notes, "program": program, "program_set": True, "pan": track.pan or pan})
        if out:
            t = t.model_copy(update={"id": new_id(), "name": f"{track.name} · {LAYER_KO[name]}"})
        trim = LAYER_DB[name] if out else 0  # 40·log10 페이더 (frontend player.ts)
        out.append(t.model_copy(update={"volume": min(127, round(loop_level(t) * 10 ** (trim / 40)))}))
    return out


def _with_rest(project: Project, args: ArrangeArgs) -> ArrangeArgs:
    """반주를 통째로 까는데 LLM이 빠뜨린 파트를 더한다. "어둡게 · 잔잔하게"에서 메인 루프(arp)를 빼 버려 "멜로디는 있는데 메인루프가 없네??" ([듣기98]),
    "반주 전부"가 드럼 · 베이스 · 패드뿐이라 "왜 드럼 베이스 패드만 까는거야?" (2026-12-28). 파트를 집어 말했으면(picked) 그대로"""
    said = {p.role for p in args.parts}
    spans = {p.bars for p in args.parts}
    if not args.style or args.picked or not {"drums", "bass"} <= said or not said & {"pad", "keys"} or len(spans) > 1:
        return args
    if args.lift and args.style not in BANDS:  # 처음부터 다 깔면 더 꽉 채울 것이 없다 — 그 구간의 화음 한 겹은 _fill_lifts가 더한다
        return args
    # 이미 있는 자리는 채우지 않는다: 같은 역할의 트랙(패드 위에 패드를 또 깔아 겹쳤다), 올린 루프(메인 루프 · 화음까지 치면 건반), 받쳐 주는 코드(패드)
    loops = [t for t in project.tracks if t.use == "loop"]
    taken = {role_of(t) for t in project.tracks if t.notes} | ({"arp"} if loops else set())
    taken |= ({"keys"} if any(not is_line(t) for t in loops) else set()) | ({"pad"} if any(t.use == "chords" for t in project.tracks) else set())
    mood = _mood(args)
    tone = Character(bright=mood) if mood and args.style in SHEETS else None
    rest = [PartPlan(role=r, bars=args.parts[0].bars, tone=tone if r == "arp" else None) for r in ("keys", "arp", "pad") if r not in said | taken]  # type: ignore[arg-type]
    return args.model_copy(update={"parts": [*args.parts, *rest]}) if rest else args


def _want(role: str, args: ArrangeArgs) -> Character | None:
    """이 역할에 바라는 소리 성격: 장르의 기본 성격 위에 LLM이 적은 것을 덮는다. 둘 다 없으면 None"""
    usual = riff.VOICES[args.style].tone if role == "arp" else next((p.tone for p in SHEETS[args.style].parts if p.role == role), {})  # type: ignore[index]
    if "어두움" in (args.mood or []) and role != "bass":
        usual = {**usual, "bright": 1}  # 샘플팩의 어두운 루프는 1.5kHz 위가 다른 단조 루프보다 3dB 작다
    said = next((p.tone.model_dump(exclude_none=True) for p in args.parts if p.role == role and p.tone), {})
    return Character(**{**usual, **said}) if usual or said else None


def _sound(part: Part | riff.Voice | Sound) -> str:
    """이 파트의 소리 이름 (app/tools/samples.py prints)"""
    return part.sample or str(part.program)


def _pack_layers(project: Project, made: dict[str, str], args: ArrangeArgs) -> Project:
    """나눈 층(트랙 id → 층)의 소리를 샘플팩에서"""
    style = args.style
    wish = {"top": _sound(riff.VOICES[style]), **{k: next(_sound(p) for p in SHEETS[style].parts if p.role == LAYER_ROLE[k]) for k in ("mid", "low")}}
    for i, name in made.items():
        t = next(t for t in project.tracks if t.id == i)
        if picks := recommend(t, project.tempo, alike(wish[name], t), None, project, style, LAYER_ROLE[name], _want({"top": "arp"}.get(name, LAYER_ROLE[name]), args), wish[name]):  # type: ignore[arg-type]
            t = t.model_copy(update={"sample": SampleRef(id=picks[0].sample.id, name=picks[0].sample.name, leveled=True)})
            project = project.model_copy(update={"tracks": [t if x.id == i else x for x in project.tracks]})
    return project


SAMPLE_VOLUME = {LOOP_TRACK: 84, "Counter": 70, "Vox": 96}  # 루프는 신스를 쌓은 곡에서 멜로디가 전체보다 9dB쯤 작던 [듣기125]의 평균
BRIEF = {"피치카토", "피아노", "벨", "하프"}  # 금방 꺼지는 악기: 길게 누르는 가락이 비어 들린다
GUN = re.compile(r"gun ?shot|총소리", re.I)  # 총소리는 드럼처럼 이름으로 찾는다: 소리로는 샘플팩의 총소리가 15등이었다
SHOT = 3.0  # 박
DUSKY = 780  # Hz. 드릴의 가락 · 화음은 치는 높이에서 소리의 중심이 이 아래인 샘플로 (화면의 믹싱이 한 번 더 깎는다). 사람이 만든 드릴 가락 음원 55개는 가운데 499, 넷 중 셋이 686 아래 ("멜로디 악기가 너무 밝은 톤이야", 2026-12-29)
STAND_INS = ("48", "45", "0", "11")  # 고른 악기와 닮은 어두운 샘플이 없을 때: 스트링 · 피치카토 · 피아노 · 벨을 닮은 것으로
FEW, ROOMY, MOST = 5, 4, 7  # 자리가 하나도 없을 때 · 다 비었을 때 더하는 수 · 가장 많을 때. 보통 곡(빈자리 10 ~ 40%)이 예닐곱이 되게 — "알앤비랑 트랩은 좋다"([듣기125])가 여섯이었다
BARE = 3  # 신스를 쌓지 않는 장르(드릴)는 이만큼 적게
SYNTHS_AT_LEAST = 2  # "신스도 여러개들어가고 그런데요즘 노래는" (2026-12-29)
ASIDE = .2  # 앱이 지은 대선율 · 답하는 악기는 다섯 곡에 하나쯤 ("일단 멜로디가 다별로야", 2026-12-29. 보컬 찹은 "둘다 좋은데"라 없애지는 않는다)
FLOORS = ("81", "88", "89", "90", "95")  # 신스 · 신스 패드
REAL = ("0", "24", "27", "40", "56", "73")  # 피아노 · 기타 · 바이올린 · 트럼펫 · 플루트
SUITED = 8  # 신스 층의 샘플은 가장 맞는 이만큼 가운데 곡마다 하나
PLENTY = 20  # 연주할 수 있는 샘플이 이만큼 있어야 샘플 소리로만 채운다 (몇 개뿐이면 악기가 거의 다 빠진다)
REESE = 1.3  # 리드 베이스는 이만큼 닮은 베이스 샘플 가운데 아무거나
CLOSEST = 3  # 바라는 성격에 가까운 이만큼 가운데 곡마다 하나 (늘 1등만 쓰면 드릴 열 곡 중 다섯이 같은 메인 루프 소리였다, 2026-12-29)
BASSES = 6  # 베이스는 이만큼
LEAD_BACK = 10 ** (5 / 40)  # 화면은 리드로 적힌 샘플을 5dB 작게 튼다 (instruments.ts MY_SAMPLE_LUFS) — 루프 자리에 오면 거의 안 들렸다


def _crowd(track: Track, others: list[Track]) -> float:
    """이 악기가 다른 악기에 얼마나 가리나 (0 ~ 1): 세 반음 안에서 다른 악기가 울리는 음. 같이 치면 1, 울리는 중에 들어가면 반.
    같은 순간에 치기만 하는 것은 세지 않는다 — 길게 받치는 악기가 마디 첫 박에 같이 시작한다고 늘 빠졌다"""
    hidden = 0.0
    for n in track.notes:
        there = [o for t in others for o in t.notes if abs(o.pitch - n.pitch) <= 3 and o.start < n.start + n.duration - .1 and n.start < o.start + o.duration - .1]
        hidden += max((1.0 if abs(o.start - n.start) < .1 else .5 for o in there), default=0.0)
    return hidden / len(track.notes)


def _fit_layers(project: Project, tracks: list[Track], args: ArrangeArgs) -> list[Track]:
    """가락 · 화음 악기를 이 곡에 맞는 수만큼만 남긴다. "악기 더하고 뺴고도 곡에 맞게 해야지" (2026-12-29)
    사람이 만든 361곡은 두 개에서 일곱 개까지 고루 있어(가운데 넷, 드릴은 셋) 정해 둘 수가 없다.
    - 몇 개: 멜로디와 메인 루프가 비운 자리가 많을수록 많이. 신나거나 웅장하면 하나 더, 잔잔하면 하나 덜
    - 무엇을: 신스 층을 곡마다 몇 개 (app/generate/stack.py), 남는 자리는 이미 있는 악기에 덜 가리는 것부터"""
    sheet = SHEETS[args.style]  # type: ignore[index]
    asked = {p.role for p in args.parts if p.program is not None}
    spare = {p.name for group in sheet.extra for p in group if p.name != LEAD_BASS.name} | {p.name for p in sheet.parts if p.role == "color" or args.style == "drill" and p.role == "pad" and "pad" not in asked or p.role == "arp" and "arp" not in asked}  # 팝의 커팅 기타
    maybe = [t for t in tracks if t.tonal and t.name in spare]
    tunes = melody_ids(project)
    kept = [t for t in [*project.tracks, *tracks] if t.tonal and t not in maybe and role_of(t) != "bass" and t.name != LEAD_BASS.name]
    busy = [t for t in kept if t.id in tunes or t.name == LOOP_TRACK or t.use == "loop"]
    slots = max(1, round(max((n.start for t in kept for n in t.notes), default=0) * 2))
    room = 1 - min(1.0, len({round(n.start * 2) for t in busy for n in t.notes}) / slots)
    moods = set(args.mood or [])
    r = Random(f"{project.id}:{project.version}:layers")
    want = FEW + round(room * ROOMY) + r.choice((-1, 0, 0, 1)) + bool(moods & {"신남", "웅장함"}) - ("잔잔함" in moods) - BARE * (args.style not in SYNTHS)
    left = max(0, max(2, min(MOST, want)) - sum(t.id not in tunes for t in kept))
    # 신스 층은 사람 곡에 들어 있는 비율대로: 덜 가리는 것부터 고르면 드문드문 치는 벨만 늘 이기고, 일부러 겹쳐 쌓는 코드 신스는 떨어졌다
    color = {p.name for p in sheet.parts if p.role == "color"}
    odds = sorted(((r.random() / (WANTED[t.name].share if t.name in WANTED else ASIDE), t) for t in maybe if t.name in WANTED or t.name in color), key=lambda x: x[0])
    least = sorted(odds, key=lambda x: (x[1].name not in WANTED, x[0]))[:SYNTHS_AT_LEAST] if args.style in SYNTHS else []
    chosen = [t for luck, t in odds if luck < 1 and t not in [x for _, x in least]]
    r.shuffle(chosen)
    chosen = [*(t for _, t in least), *chosen][:left]
    taste = {t.id: r.random() * .5 + (t.name in WANTED or t.name in color) for t in maybe}  # 비슷하게 맞으면 곡마다 다른 것. 뽑히지 않은 신스는 맨 나중에
    while len(chosen) < left and len(chosen) < len(maybe):
        chosen.append(min((t for t in maybe if t not in chosen), key=lambda t: _crowd(t, [*kept, *chosen]) + taste[t.id]))
    return [t for t in tracks if t not in maybe or t in chosen]


def _make_way(tracks: list[Track], others: list[Track], style: str | None = None) -> list[Track]:
    """신스 층이 멜로디 · 건반 · 패드와 반음으로 부딪히는 음은 그때 울리는 가까운 음으로 옮기고, 없으면 뺀다 (건반의 7음과 신스의 근음이 48박 중 25박 부딪혔다)"""
    # 두 손 건반이 7 · 9음까지 쥐면 패드가 비킨다 (패드의 7음과 피아노의 근음이 같은 높이에서 4 ~ 12박 붙었다)
    moving = {*WANTED, *(["Pad"] if style in SHEETS and riff.VOICES[style].hands else [])}
    heard = [n for t in [*others, *(t for t in tracks if t.name not in moving)] if t.tonal and t.name != "Gunshot" for n in t.notes]
    out = {}
    for t in tracks:
        if t.name not in moving:
            continue
        notes: list[Note] = []
        for n in t.notes:
            now = [o for o in heard if min(o.start + o.duration, n.start + n.duration) - max(o.start, n.start) > (.45 if t.name == "Pad" else .1)]  # 스치는 멜로디까지 피하면 패드가 다 빠진다
            clear = lambda p: not any((p - o.pitch) % 12 in (1, 11) for o in now)  # noqa: B023, E731
            taken = {m.pitch for m in notes if abs(m.start - n.start) < .05}
            spots = [n.pitch] if clear(n.pitch) else [p for p in range(n.pitch - 6, n.pitch + 7) if p % 12 in {o.pitch % 12 for o in now} and clear(p)]
            if free := [p for p in spots if p not in taken]:
                notes.append(n.model_copy(update={"pitch": min(free, key=lambda p: abs(p - n.pitch))}))  # noqa: B023
        heard += notes
        out[t.id] = t.model_copy(update={"notes": notes})
    return [out.get(t.id, t) for t in tracks]


def _synth(track: Track, want: Wanted, used: set[str], r: Random) -> SampleInfo | None:
    """이 신스 층에 어울리는 샘플: 커지고 꺼지는 시간이 맞는 것 가운데 밝기가 사람 곡의 층에 가깝고 좌우로 넓은 것"""
    middle = median(n.pitch for n in track.notes)
    fits = []
    for s in current_library():
        if s.kind not in want.kinds or not s.tone or s.root is None or s.id in used or abs(s.root - middle) > 14 or s.tone.noise > ROUGH or s.fx or VOICE.search(s.name) or NOT_NOTES.search(s.name):
            continue
        heard, voice = s.tone.at(middle - s.root), unlike(s, "voice") or 9
        if not want.slow[0] <= heard["slow"] <= want.slow[1] or not want.long[0] <= heard["long"] <= want.long[1]:
            continue
        if want.synth and (min(voice, *(unlike(s, k) or 9 for k in REAL)) < min(unlike(s, k) or 9 for k in FLOORS) or (unlike(s, "11") or 9) < 1):  # 비브라폰을 그대로 흉내 낸 벨도 뺀다
            continue
        off = abs(log2(max(60, heard["bright"]) / want.hz))
        if off > want.within:
            continue
        fits.append((off - max(-20, s.tone.width) / 40, s.id, s))
    return r.choice(sorted(fits, key=lambda f: f[:2])[:SUITED])[2] if fits else None


def _heard_hz(sample: SampleInfo, track: Track) -> float:
    """이 트랙이 치는 높이에서 들리는 밝기 (소리의 중심)"""
    return sample.tone.at(median(n.pitch for n in track.notes) - sample.root)["bright"] if sample.tone and sample.root is not None else float("inf")


def _dusky(track: Track, options: list[tuple[list[SampleInfo], str]], seek: Callable[[list[SampleInfo], str], list[Pick]]) -> list[Pick]:
    """어두운 샘플 고르기: 앞선 후보 묶음부터 DUSKY 아래인 것. 어디에도 없으면 첫 묶음에서 쓸 수 있는 것의 어두운 절반"""
    for pool, like in options:
        if picks := seek([s for s in pool if _heard_hz(s, track) <= DUSKY], like):
            return picks
    picks = sorted(seek(*options[0]), key=lambda p: _heard_hz(p.sample, track))
    return picks[:max(3, len(picks) // 2)]


def _plenty() -> bool:
    return sum(bool(s.tone) and s.kind not in UNPLAYABLE for s in current_library()) >= PLENTY


def _tune_sound(track: Track, style: str, moods: list[str], others: list[Track], seed: str) -> Track | None:
    """메인 루프를 신스 샘플로 (stack.py TUNES). 어울리는 것이 없으면 None"""
    if style not in TUNES or not _plenty() or not track.notes:
        return None
    r, want = Random(seed), TUNES[style]
    want = replace(want, hz=round(want.hz * (DARKER if "어두움" in moods else 1)))
    used, kind = _taken(others), r.choices([*TUNE_KINDS], [*TUNE_KINDS.values()])[0]
    kind = kind if kind in want.kinds else want.kinds[0]
    best = _synth(track, replace(want, kinds=(kind,)), used, r) or _synth(track, want, used, r)
    volume = round(SAMPLE_VOLUME[LOOP_TRACK] * (LEAD_BACK if best and best.kind == "lead" else 1))
    return track.model_copy(update={"sample": SampleRef(id=best.id, name=best.name, leveled=True), "volume": min(127, volume)}) if best else None


def loop_sound(project: Project, track_id: str, style: str) -> Project:
    """메인 루프를 다른 악기로 이어 치는 트랙(2절)도 샘플팩의 닮은 소리로, 드릴은 어두운 것으로. 늘 앱 기본 나일론 기타였다 (2026-12-29)"""
    t = next(t for t in project.tracks if t.id == track_id)
    if not _plenty() or not t.notes or style in RECORDED or t.program in {SOUNDS[n].program for n in GUITARS}:
        return project
    used = {x.sample.id for x in project.tracks if x.sample}
    if tuned := _tune_sound(t, style, project.band.moods if project.band else [], project.tracks, f"{project.id}:{t.name}"):
        return project.model_copy(update={"tracks": [tuned if x.id == track_id else x for x in project.tracks]})
    seek = lambda pool, like: [p for p in usable(recommend(t, project.tempo, pool, like=like)) if p.sample.id not in used]  # noqa: E731
    like = str(t.program)
    picks = _dusky(t, [(alike(k, t), k) for k in dict.fromkeys((like, *STAND_INS))], seek) if style == "drill" else seek(alike(like, t, NEAR if style in LOCKED else ALIKE), like)
    r = Random(f"{project.id}:{t.name}")
    if best := r.choice(picks[:CLOSEST]).sample if picks else _synth(t, LEAD, used, r):
        volume = min(127, round(SAMPLE_VOLUME[LOOP_TRACK] * (LEAD_BACK if best.kind == "lead" else 1)))
        t = t.model_copy(update={"sample": SampleRef(id=best.id, name=best.name, leveled=True), "volume": volume})
    return project.model_copy(update={"tracks": [t if x.id == track_id else x for x in project.tracks]})


def _taken(tracks: list[Track]) -> set[str]:
    """다른 파트가 쓰는 샘플. 벨이 하나 있으면 다른 벨도 — 벨 둘이 같은 높이에서 다른 음을 울려 서로 부딪혔다 ([듣기127])"""
    used, bells = {t.sample.id for t in tracks if t.sample}, {s.id for s in current_library() if s.kind == "bell"}
    return used | bells if used & bells else used


def _pack_sounds(project: Project, ids: set[str], args: ArrangeArgs, dressed: dict[str, str], two: bool) -> Project:
    """요즘 장르는 소리가 장르를 정한다(808 · 신스): 연주표의 악기와 닮은 소리를 샘플팩 → 앱 기본 원샷 순으로 고른다. 악기를 말한 파트는 그대로."""
    said = {p.role for p in args.parts if p.program is not None}
    extra = {p.name: p for group in SHEETS[args.style].extra for p in group}  # type: ignore[index]
    wish = {p.name: _sound(p) for p in (*SHEETS[args.style].parts, *extra.values()) if p.kind != "drum" and p.role not in said}  # type: ignore[index]
    if "arp" not in said:
        wish[LOOP_TRACK] = _sound(riff.VOICES[args.style])  # type: ignore[index]
    wish |= {track: _sound(SOUNDS[sound]) for track, sound in dressed.items()}
    out, _ = auto_samples(project, [t.id for t in project.tracks if t.id in ids and t.is_drum], args.style)
    color = {*extra, *(p.name for p in SHEETS[args.style].parts if p.role == "color")}  # type: ignore[index]
    roles = {**{p.name: p.role for p in SHEETS[args.style].parts if p.role in ("pad", "keys", "arp") or p.role == "bass" and p.tone}, LOOP_TRACK: "arp"}  # type: ignore[index]
    pack = _plenty()
    for t in out.tracks:
        # 기타는 여러 번 친 녹음이라 팩 소리 사이에 있어도 진짜로 들린다 ([듣기139] · [듣기141]). 더하는 기타만 "닮은" 신스 · 건반 · 벨이 대신 쳐서 아르페지오 소리가 별로였다 ([듣기157], 2027-01-01)
        guitar = dressed.get(t.name) in GUITARS or t.name in extra and not t.is_drum and 24 <= t.program <= 30
        if args.style in RECORDED and t.program in HANDMADE and not t.is_drum or t.id in ids and guitar:
            if pack and guitar and t.name in extra and t.program == 25 and args.style not in RECORDED:
                out = out.model_copy(update={"tracks": [x.model_copy(update={"volume": PICKED}) if x.id == t.id else x for x in out.tracks]})
            continue
        plain = out.model_copy(update={"tracks": [x for x in out.tracks if x.name not in color]})  # 색깔 소리가 다른 파트의 소리를 바꾸지 않게
        near = NEAR if args.style in LOCKED and t.name in (*LOCKING, LOOP_TRACK) else ALIKE  # 없으면 앱 기본 악기로
        sung = wish.get(t.name) == "voice"
        pool = alike(wish[t.name], t, SUNG if sung else near) if t.id in ids and t.name in wish and t.notes else []
        if sung:
            pool = [s for s in pool if s.kind == "lead"]
        elif t.name in extra:  # 대선율과 같은 스트링 샘플이 겹쳤다
            pool = [s for s in pool if s.id not in _taken(out.tracks)]
        elif t.name == "Vox":  # 짧게 답하는 소리라 바로 울려야 한다: 플루트 자리에 천천히 커지는 패드가 뽑혔다
            pool = [s for s in pool if s.tone and s.tone.attack <= .08 and (unlike(s, wish["Vox"]) or 9) <= (NEAR if args.style in LOCKED else ALIKE)]
        if t.name in WANTED and t.id in ids and pack:
            best = _synth(t, WANTED[t.name], _taken(out.tracks), Random(f"{project.id}:{project.version}:{t.name}"))
            made = [t.model_copy(update={"sample": SampleRef(id=best.id, name=best.name, leveled=True), "volume": WANTED[t.name].volume})] if best else []  # 어울리는 샘플이 없으면 뺀다
            out = out.model_copy(update={"tracks": [y for x in out.tracks for y in (made if x.id == t.id else [x])]})
            continue
        if t.name == "Counter" and t.id in ids and pack and (args.style in TUNES or two) and (best := _synth(t, ASIDE_SOUND, _taken(out.tracks), Random(f"{project.id}:{project.version}:{t.name}"))):  # type: ignore[arg-type]
            t = t.model_copy(update={"sample": SampleRef(id=best.id, name=best.name, leveled=True), "volume": round(SAMPLE_VOLUME[t.name] * (LEAD_BACK if best.kind == "lead" else 1))})
            out = out.model_copy(update={"tracks": [t if x.id == t.id else x for x in out.tracks]})
            continue
        if t.name == LEAD_BASS.name and t.id in ids and (reese := [s for s in current_library() if s.kind == "bass" and (unlike(s, wish[t.name]) or 9) <= REESE]):
            # 낮게 녹음된 거친 베이스를 한두 옥타브 올려 치는 자리라 음역(REACH)은 보지 않는다
            best = Random(f"{project.id}:{project.version}:{t.name}").choice(reese)
            t = t.model_copy(update={"sample": SampleRef(id=best.id, name=best.name, leveled=True)})
            out = out.model_copy(update={"tracks": [t if x.id == t.id else x for x in out.tracks]})
            continue
        if t.name == "Gunshot" and t.id in ids and (guns := [s for s in current_library() if GUN.search(s.name) and s.kind != "loop"]):
            best = Random(f"{project.id}:{project.version}:{t.name}").choice(guns)
            shots = [n.model_copy(update={"pitch": best.root or n.pitch, "duration": max(n.duration, min(SHOT, out.bar_count * out.beats_per_bar - n.start))}) for n in t.notes]  # 녹음된 높이 그대로, 끝까지 울리게. 곡 끝을 넘으면 한 마디가 늘어 뒤 구간이 밀린다
            t = t.model_copy(update={"sample": SampleRef(id=best.id, name=best.name, leveled=True), "notes": shots})
            out = out.model_copy(update={"tracks": [t if x.id == t.id else x for x in out.tracks]})
            continue
        if t.name == LOOP_TRACK and two:  # 두 손 건반은 샘플 하나를 늘려 치지 않고 고음질 녹음으로
            continue
        if t.name == LOOP_TRACK and t.id in ids and "arp" not in said and (tuned := _tune_sound(t, args.style, args.mood or [], out.tracks, f"{project.id}:{project.version}:{t.name}")):  # type: ignore[arg-type]
            out = out.model_copy(update={"tracks": [tuned if x.id == t.id else x for x in out.tracks]})
            continue
        want = _want(roles[t.name], args) if t.name in roles else None
        seek = lambda p, like, t=t, want=want, plain=plain: usable(recommend(t, out.tempo, p, None, out if t.name in color else plain, args.style, want=want, like=like))  # noqa: E731
        if args.style == "drill" and pool and pack and roles.get(t.name) != "bass":
            options = [(pool, wish[t.name]), *((alike(k, t), k) for k in STAND_INS if t.name in (LOOP_TRACK, "Counter"))]
            if t.name == LOOP_TRACK and median(n.duration for n in t.notes) < .75:  # 달리는 가락에 천천히 커지는 소리는 뭉갠다
                options = [([s for s in p if s.tone and s.tone.attack <= .1] or p, k) for p, k in options]
            picks = _dusky(t, options, seek)
        else:
            picks = seek(pool, wish.get(t.name))
        if pack and not picks and wish.get(t.name) == "808":  # 음을 길게 끌면 샘플이 먼저 꺼진다고 다 떨어져 기본 신스 베이스가 남았다. 808은 원래 스스로 꺼지는 소리다
            picks = recommend(t, out.tempo, pool, None, plain, args.style, want=want, like="808")
        if t.name == "Bass" and picks:  # 닮은 베이스가 넷인데 낮게 녹음됐다고 점수가 깎여 K-POP · 하우스는 늘 같은 소리였다 (2026-12-29)
            picks = [*picks[:1], *(p.model_copy(update={"score": picks[0].score}) for p in recommend(t, out.tempo, [s for s in pool if s.kind == "bass" and "808" not in s.name], None, plain, args.style) if p.sample.id != picks[0].sample.id)]
        if picks:
            few = picks if sung else [p for p in picks[:BASSES if t.name == "Bass" or roles.get(t.name) == "bass" else CLOSEST] if p.score >= picks[0].score - FAR] if t.name in roles or t.name in extra or t.name == "Bass" else picks[:1]  # 목소리는 쓸 만한 것 가운데 아무거나
            best = (Random(f"{project.id}:{project.version}:{t.name}").choice(few)).sample
            loud = SAMPLED if t.name in extra else SAMPLE_VOLUME.get(t.name, t.volume) if t.name in dressed else t.volume  # 악기마다 맞춘 볼륨은 기본 음원 것이고, 샘플은 이미 서로 크기를 맞춰 튼다
            loud = min(127, round(loud * (LEAD_BACK if best.kind == "lead" else 1)))
            t = t.model_copy(update={"sample": SampleRef(id=best.id, name=best.name, leveled=True), "volume": loud})
            out = out.model_copy(update={"tracks": [t if x.id == t.id else x for x in out.tracks]})  # 다음 트랙이 같은 샘플을 고르지 않게
        elif pack and t.id in ids and t.name == LOOP_TRACK and "arp" not in said and (best := _synth(t, LEAD, {x.sample.id for x in out.tracks if x.sample}, Random(f"{project.id}:{project.version}:{t.name}"))):
            t = t.model_copy(update={"sample": SampleRef(id=best.id, name=best.name, leveled=True), "volume": min(127, round(SAMPLE_VOLUME[LOOP_TRACK] * (LEAD_BACK if best.kind == "lead" else 1)))})
            out = out.model_copy(update={"tracks": [t if x.id == t.id else x for x in out.tracks]})
        elif pack and t.id in ids and roles.get(t.name) == "keys" and t.name in wish and t.notes and (best := _synth(t, KEYS, _taken(out.tracks), Random(f"{project.id}:{project.version}:{t.name}"))):
            t = t.model_copy(update={"sample": SampleRef(id=best.id, name=best.name, leveled=True), "volume": min(127, round(t.volume * (LEAD_BACK if best.kind == "lead" else 1)))})
            out = out.model_copy(update={"tracks": [t if x.id == t.id else x for x in out.tracks]})
        elif pack and t.id in ids and not t.is_drum and (t.name in extra or t.name == "Vox"):
            # 샘플팩이 있는데 닮은 샘플이 없으면 뺀다: 샘플 사이에 기본 악기가 섞이면 "너무 촌스러워 악기 소리가" ([듣기116], 2026-12-29)
            out = out.model_copy(update={"tracks": [x for x in out.tracks if x.id != t.id]})
    return out


def band_mark(project: Project, ids: list[str]) -> str:
    """이 트랙들 음표의 지문"""
    notes = [[(n.pitch, n.start, n.duration, n.velocity) for n in t.notes] for t in project.tracks if t.id in ids]
    return hashlib.sha1(json.dumps(notes).encode()).hexdigest()[:12]


def continue_band(project: Project, kinds: list[str], chords: list[ChordSpan], start: float, end: float, gain: float = 1.0, loop: bool = True,
                  tune: tuple[riff.Riff, riff.Under] | None = None, grow: tuple[str, str] | None = None) -> Project:
    """곡을 깐 밴드가 start~end박을 kinds(곡 처음부터 마디마다)대로 친다. loop가 False면 앱이 지은 메인 루프는 쉰다. tune: 이 구간에서 대신 칠 메인 루프. 그 자리에 있던 밴드 연주는 바뀐다. 지운 트랙은 다시 만들지 않는다.
    grow: (구간, 씨앗) — 이 구간에서 다르게 칠 반주만 다시 친다 (vary.grown)"""
    plan = project.band
    assert plan is not None
    others = project.model_copy(update={"tracks": [t for t in project.tracks if t.id not in plan.tracks.values()]})
    play, tracks = _player(plan.style, plan.grooves), plan.tracks
    if grow:
        base = _score_of(plan.style, plan.grooves)
        new = vary.grown(base, grow[0], kinds[round(start / jpop.BAR)], grow[1])
        play, tracks = partial(sheet.band, new), {p.name: plan.tracks[p.name] for p, was in zip(new.parts, base.parts) if p != was and p.name in plan.tracks}
        if not tracks:
            return project
    made = {t.name: t for t in play(others, chords, kinds, [*(r for r in ROLES if r != "melody"), "color", "extra"], lambda: "x")}
    if plan.riff:
        line, under = tune or (plan.riff, plan.under)
        made[LOOP_TRACK] = riff.play(face_of(plan), line if loop else [], others, chords, kinds, "x", under)
    mine = {i: made.get(name, Track(id=i, name=name)).model_copy(update={"id": i}) for name, i in tracks.items()}  # 이 구간들에서 쉬는 파트는 비운다
    mine = {t.id: t for t in _make_way(list(mine.values()), [t for t in project.tracks if t.id not in mine], face_of(plan))}
    inside = lambda n: start - 0.05 <= n.start < end - 0.05
    here, rest = [], {}
    for t in project.tracks:
        rest[t.id] = [n for n in t.notes if t.id not in mine or not inside(n)]
        notes = [n for n in t.notes if inside(n)]
        if t.id in mine:
            notes = [n.model_copy(update={"duration": round(min(n.duration, end - n.start), 4),
                                          "velocity": n.velocity if t.is_drum else max(1, min(120, round(n.velocity * gain)))})
                     for n in mine[t.id].notes if inside(n)]
        here.append(t.model_copy(update={"notes": notes}))
    part = project.model_copy(update={"tracks": here})
    harmony = [t.id for t in here if t.id in mine and not t.is_drum and role_of(t) != "bass"]
    part, _, _ = _drop_rubs(part, [{"part": PartPlan(role="pad"), "ids": harmony}], list(mine), [], review(part, set(mine), []), chords)
    return project.model_copy(update={"tracks": [
        t.model_copy(update={"notes": sorted([*rest[t.id], *new.notes], key=lambda n: (n.start, n.pitch))}) if t.id in mine else t
        for t, new in zip(project.tracks, part.tracks)]})


def _with_band(project: Project, args: ArrangeArgs, guitar: bool) -> ToolResult | None:
    """BANDS의 장르: 새 멜로디 → 밴드 → 무늬 · 밀도 · 높이를 따로 말한 파트(말한 대로 생성기로). 밴드로 못 깔면 None."""
    own = [p for p in args.parts if p.role != "melody" and (p.density or p.bass_style or p.height or p.style)]
    tune = [p for p in args.parts if p.role == "melody"]
    rest = [p for p in args.parts if p not in own and p not in tune]
    if project.beats_per_bar != 4 or not rest:
        return None
    borrowed = args.model_copy(update={"style": BORROW.get(args.style or "", args.style)})
    bars = read_song(project).bars
    steps = []
    song = project
    for p in tune:
        steps.append((p, _run_part(song, p, borrowed, bars, None)))
        song = steps[-1][1].project
    song = song if args.progression else plan_song(song, args.style, args.mood)
    band = _band(song, args.model_copy(update={"parts": rest}), guitar=guitar)  # 빠뜨린 루프를 더할 때는 루프만
    if band is None:
        return None
    out = band.project
    for p in own:
        steps.append((p, _run_part(out, p, borrowed, read_song(out).bars, None)))
        out = steps[-1][1].project
    if not steps:
        return band
    rows = [{"role": p.role, "bars": _bars_text(p, bars), "ok": True, "summary": r.summary} for p, r in steps]
    view = band.view["arrange"]
    return band.model_copy(update={
        "project": out, "summary": " · ".join([band.summary, *(r.summary for _, r in steps)]),
        "changed_notes": band.changed_notes + sum(r.changed_notes for _, r in steps),
        "data": {**band.data, "parts": [*band.data["parts"], *rows]}, "view": {"arrange": {**view, "parts": [*view["parts"], *rows]}},
        "checks": [c for _, r in steps for c in r.checks]})


def struck(tracks: list[Track]) -> set[float]:
    """반주(킥 · 백비트 · 베이스 · 건반 · 커팅 기타)가 네 마디 안에서 치는 자리(박)"""
    band = [t for t in tracks if t.name in ("Kick", "Clap", "Bass", "Log Bass", *LOCKING)]
    return {round(n.start * 4) / 4 % 16 for t in band for n in t.notes}


def _band(project: Project, args: ArrangeArgs, guitar: bool = True) -> ToolResult | None:
    """BANDS의 밴드를 구간마다 한 번에 (app/generate/jpop.py · funk.py). 코드를 못 읽으면 None. guitar=False면 팝의 메인 루프만, 커팅 기타 없이."""
    title, _, solo = BANDS[args.style]  # type: ignore[index]
    bars = read_song(project).bars
    if not bars:
        return None
    try:
        chords, _, _ = follow(project, 0.0, bars * 4.0, args.progression, args.bars_per_chord)
    except ValueError:
        return None
    if not any(c.root is not None for c in chords):
        return None
    chords = pushed(chords, leading(project))
    if args.style in SHEETS and not args.progression:  # 말한 진행은 그대로
        laid = project.band.chords if project.band and project.band.style == args.style and not {"drums", "bass"} <= {p.role for p in args.parts} else []
        if laid and laid[-1][1] >= chords[-1].end - .1:  # 파트 하나만 다시 깔 때는 이미 깐 코드를 따른다
            chords = [c for a, z, name in laid for c in place([name], a, z, z - a)]
        else:
            chords = dress(chords, song_chords(project).key, [n for t in project.tracks if t.tonal for n in t.notes], f"{project.id}:{project.version}", args.style)  # type: ignore[arg-type]
    kinds = sections(project, bars)
    if bars >= SHORT and set(kinds) == {"chorus"} and (level := levels(project, bars)):  # 높낮이가 고른 긴 곡: 앞은 덜고 뒤로 갈수록 채운다
        kinds = ["verse" if x < 2 else "pre" if x < 3 else "chorus" for x in level]
    for lf in args.lift or []:
        for b in range(lf.bars[0] - 1, min(bars, lf.bars[1])):
            kinds[b] = "chorus" if lf.energy == "higher" else "verse"
    used = {t.id for t in project.tracks}
    free = (f"t{i}" for i in range(1, 999) if f"t{i}" not in used)
    rows, new, done, tune, under, skipped, borrowed = [], [], [], [], [], [], ""
    felt = pick_sounds(args.mood or [], args.style, f"{project.id}:{project.version}:{args.style}", args.style in LOCKED) if args.style in SHEETS else {}  # type: ignore[arg-type]
    if args.style in DARK and not {"밝음", "어두움"} & set(args.mood or []):  # 말하지 않은 어두움은 멜로디에만. 악기까지 끌면 피아노로 쏠린다
        args = args.model_copy(update={"mood": [*(args.mood or []), "어두움"]})
    loops = [t for t in project.tracks if t.use == "loop"]
    said = {p.role for p in args.parts}
    whole = {"drums", "bass"} <= said
    before = project.band if project.band and project.band.style == args.style else None
    grooves = dict(before.grooves) if before else {}
    if args.style in BANDS:
        seed = f"{project.id}:{project.version}:{'·'.join(args.mood or [])}"
        seed = vary.pick(SHEETS[args.style], seed, jpop._Band(project, chords, kinds).tune) if args.style in SHEETS else seed
        grooves |= dict.fromkeys([*said, *(["lock"] if whole or not before else []), *(["color"] if whole else []), *(["extra"] if whole and not args.picked else [])], seed)  # 드럼만 다시 깔면 킥은 베이스와 맞물린 채로
    if args.style in SHEETS:
        free_choice = {p.role for p in args.parts if p.program is None}
        if "arp" in free_choice:
            grooves["face"] = riff.played_like(args.style, felt["arp"], args.style in LOCKED)  # type: ignore[arg-type]
        if "keys" in said:
            grooves.pop("strum", None)
            if "keys" in free_choice and felt["keys"] == "어쿠스틱 기타" and args.style not in RECORDED:
                grooves["strum"] = seed
    face = grooves.get("face", args.style)
    band = _player(args.style, grooves)  # type: ignore[arg-type]
    two = args.style in SHEETS and riff.VOICES[face].hands  # type: ignore[index]
    for part in sorted(args.parts, key=lambda p: ROLES.index(p.role)):
        if loops and whole and part.program is None and (part.role == "arp" or part.role == "keys" and args.style in SHEETS and not all(is_line(t) for t in loops)):
            skipped.append(ROLE_KO[part.role])  # 올린 루프가 이미 그 자리에서 친다 — 얼굴 둘이 다투지 않게
            continue
        guitars = args.style in SHEETS and any(p.role == "keys" and 24 <= p.program <= 31 for p in SHEETS[args.style].parts)  # type: ignore[index]  # 어쿠스틱 팝 · 트랩 록
        if part.role == "keys" and two and not guitars and not loops and part.program is None and any(p.role == "arp" for p in args.parts):
            continue  # 메인 루프의 두 손 건반이 화음까지 친다. 기타가 얼굴인 장르는 기타도 같이
        tracks = band(project, chords, kinds, [part.role], lambda: next(free))
        if part.role == "arp" and args.style in SHEETS and part.program is None and not loops:
            low = SOUNDS[felt["arp"]].low if felt and not two else None
            pack = {s.name: s.phrase for s in current_library() if s.phrase} if args.hook != "new" else {}
            named = args.hook if args.hook and args.hook != "new" else None
            if named and not (pack := {n: x for n, x in pack.items() if named.lower() in n.lower()}):
                raise ToolError(f"샘플팩에 '{named}' 이름의 멜로디 미디가 없어요.", code="unknown_phrase")
            key = song_chords(project).key
            if found := riff.borrow(face, project, chords, kinds, key, pack, None if named else args.mood, bool(named)):  # type: ignore[arg-type]
                borrowed, tune, under = found
            tune = tune or riff.compose(face, project, chords, kinds, key,  # type: ignore[arg-type]
                                args.mood, low, struck([*project.tracks, *new, *tracks]) if args.style in LOCKED else None, felt.get("arp") in BRIEF)
            tracks = [*(tracks if args.style == "pop" and guitar else []), riff.play(face, tune, project, chords, kinds, next(free), under)]  # 팝의 커팅 기타는 가락이 아니라 그루브
        if part.program is not None and part.role != "drums" and part.program not in {t.program for t in tracks if t.name != solo.get(part.role)}:
            kept = solo.get(part.role)  # 악기를 말한 파트는 그 악기로
            tracks = [t.model_copy(update={"program": part.program}) for t in tracks if not kept or t.name == kept]
        if part.bars:
            lo, hi = (part.bars[0] - 1) * 4 - .5, part.bars[1] * 4 - .3
            tracks = [t.model_copy(update={"notes": [n for n in t.notes if lo <= n.start < hi]}) for t in tracks]
        tracks = [t for t in tracks if t.notes]
        if tracks:
            new += tracks
            rows.append({"role": part.role, "bars": _bars_text(part, bars), "ok": True, "summary": " · ".join(t.name for t in tracks), "tracks": [t.name for t in tracks]})
            done.append({"part": part, "ids": [t.id for t in tracks]})
    if not new:
        return None
    if whole and args.style in SHEETS and (len(set(kinds)) == 1 or bars >= LONG):  # 구간이 있는 짧은 곡에서는 넣고 빼지 않게 두지 않는다
        new += [t for t in band(project, chords, kinds, ["color"], lambda: next(free)) if t.notes]
    if whole and not args.picked and args.style in SHEETS:
        new += [t for t in band(project, chords, kinds, ["extra"], lambda: next(free)) if t.notes]
    if args.style in SHEETS and whole and not args.picked:
        new = [t for t in _make_way(_fit_layers(project, new, args), project.tracks, face) if t.notes]
        rows = [r for r in rows if {t.name for t in new} & set(r["tracks"])]
    # 분위기에 맞춰 고른 악기: 트랙 이름 → 악기. 사용자가 악기를 말한 파트는 그대로
    said = {p.role for p in args.parts if p.program is not None}
    part_of = {p.name: p.role for p in SHEETS[args.style].parts if p.role in felt and p.name != "Vox" and p.kind != "drum" and not (p.role == "keys" and args.style in RECORDED)} if felt else {}  # type: ignore[index]
    part_of = {n: r for n, r in part_of.items() if r != "arp"} | ({LOOP_TRACK: "arp", "Vox": "reply"} if felt else {})
    dressed = {t.name: felt[part_of[t.name]] for t in new if part_of.get(t.name, "") not in {"", *said}}
    loud = {LOOP_TRACK: "loop", "Counter": "counter"}
    new = [t.model_copy(update={"program": (sound := SOUNDS[dressed[t.name]]).program, "program_set": True, "volume": getattr(sound, loud[t.name]) if t.name in loud else ANSWER_VOLUME if t.name == "Vox" and sound.sample != "voice" else t.volume})
           if t.name in dressed else t for t in new]
    if "strum" in grooves:  # 훑고 뜯는 통기타는 쇠줄로, 크기도 연주표(vary.unplugged)대로
        new = [t.model_copy(update={"program": 25}) if dressed.get(t.name) == "어쿠스틱 기타" and part_of[t.name] == "keys" else t for t in new]
    if two:  # 화음과 왼손까지 치는 만큼 크다: 멜로디만 칠 때의 볼륨으로는 전체보다 3.5dB밖에 작지 않았다. 전자 피아노는 반대로 8dB 묻혔다
        new = [t.model_copy(update={"volume": round(t.volume * (1.15 if t.program == 4 else .92))}) if t.name == LOOP_TRACK else t for t in new]
    alone = {g.track_id for g in args.given or [] if g.one_player}
    cut = {t.id: _split(t, args.style, lambda: next(free)) for t in loops if t.id not in alone} if whole and args.style in SHEETS else {}
    cut = {i: made for i, made in cut.items() if made}
    if len(project.tracks) + len(new) + sum(len(made) - 1 for made in cut.values()) > MAX_TRACKS:
        raise ToolError(f"트랙이 {MAX_TRACKS}개를 넘어요. 쓰지 않는 트랙을 지우고 다시 해 주세요.", code="too_many_tracks")
    quiet = {t.id: loop_level(t) for t in loops if whole and loop_level(t) != t.volume}
    quiet = {i: v for i, v in quiet.items() if i not in cut}
    old = [x for t in project.tracks for x in cut.get(t.id, [t.model_copy(update={"volume": quiet[t.id]}) if t.id in quiet else t])]
    out = project.model_copy(update={"tracks": [*old, *new]})
    ids = {t.id for t in new}
    if args.style in SHEETS:
        out = _pack_sounds(out, ids, args, dressed, two)
        new = [t for t in new if any(x.id == t.id for x in out.tracks)]
        ids = {t.id for t in new}
        dressed = {k: v for k, v in dressed.items() if k in {t.name for t in new} and not (k == LOOP_TRACK and args.style in TUNES and _plenty() and not two and v not in GUITARS)}  # 메인 루프는 분위기의 악기 대신 신스 샘플
        out = _pack_layers(out, {x.id: name for i, made in cut.items() for x, name in zip(made, layers(next(t for t in loops if t.id == i)))}, args)
    strumming = {t.id for t in new if "strum" in grooves and dressed.get(t.name) == "어쿠스틱 기타" and part_of[t.name] == "keys"}
    # 통기타가 치는데 이름이 Electric Piano면 헷갈린다. 밴드 안의 이름(BandPlan.tracks)은 그대로
    out = out.model_copy(update={"tracks": [t.model_copy(update={"name": "Strum Guitar"}) if t.id in strumming else t for t in out.tracks]})
    shown = {t.id: f"'{t.sample.name}'" if t.sample else display_name(t.program) for t in out.tracks}
    out, report, fixed = _drop_rubs(out, done, list(ids), [], review(out, ids, []), chords)
    if report.problems and tune:  # 건반의 9음이 지은 메인 루프와 부딪히면 건반 쪽을 뺀다
        out, report, more = _drop_rubs(out, [d for d in done if d["part"].role != "arp"], list(ids), [], report, chords)
        fixed = " · ".join(x for x in (fixed, more) if x) or None
    laid = ids_of = {t.name: t.id for t in new}
    if project.band and project.band.style == args.style:
        laid = {**project.band.tracks, **laid}
    out = out.model_copy(update={"band": BandPlan(style=args.style, tracks=laid, grooves=grooves, moods=args.mood or (before.moods if before else []), hook=borrowed or (before.hook if before and not tune else None), riff=tune or (project.band.riff if project.band else []), under=under if tune or not project.band else project.band.under, mark=band_mark(out, list(laid.values())),  # type: ignore[arg-type]
                                                  chords=[(c.start, c.end, c.name) for c in chords if c.root is not None])})
    if "Vox" in ids_of and dressed.get("Vox", "보컬") != "보컬":  # 벨 · 기타가 치는데 이름이 Vox면 헷갈린다. 밴드 안의 이름(BandPlan.tracks)은 그대로
        out = out.model_copy(update={"tracks": [t.model_copy(update={"name": ANSWER}) if t.id == ids_of["Vox"] else t for t in out.tracks]})
    # 밴드는 일부러 겹쳐 친다(기타 둘 · 스트링과 호른) — 음역 겹침은 문제로 세지 않는다
    report = replace(report, overlaps=[], problems=[x for x in report.problems if x not in report.overlaps])
    tail = "점검: 크게 부딪히는 곳 없음" if not report.problems else "점검에서 걸린 것: " + " / ".join(report.problems)
    return ToolResult(
        project=out, changed_notes=sum(len(t.notes) for t in new), changed_settings=True,
        summary=f"{title}로 깔았어요: {', '.join(t.name for t in out.tracks if t.id in ids)} · {describe(kinds)}"
                + (f" · 메인 루프({LOOP_TRACK})는 샘플팩의 멜로디 미디 '{borrowed}'를 이 곡의 조에 맞췄어요" if borrowed else f" · 메인 루프({LOOP_TRACK})를 새로 지었어요" if tune else "")
                + (f" · {' · '.join(args.mood or [])} 분위기로 고른 악기: {', '.join(f'{ANSWER if t == "Vox" and name != "보컬" else "Strum Guitar" if ids_of[t] in strumming else t} = {name}' for t, name in dressed.items())}" if dressed else "")
                + "".join(f" · 화음이 겹쳐 큰 '{t.name}' 볼륨을 {t.volume} → {quiet[t.id]}로 낮췄어요" for t in loops if t.id in quiet)
                + "".join(f" · 올린 루프 '{made[0].name}'에 여러 악기의 음이 합쳐져 있어 {len(made)}악기로 나눴어요 ("
                          + ", ".join(f"{LAYER_KO[k]} {shown[x.id]}" for x, k in zip(made, layers(next(t for t in loops if t.id == i)))) + ")" for i, made in cut.items())
                + (f" · 메인 루프가 치는 자리라 {' · '.join(skipped)}는 뺐어요" if skipped else "") + f"{f' · {fixed}' if fixed else ''}. {tail}",
        data={"parts": [{k: v for k, v in r.items() if k != "tracks"} for r in rows], "sections": describe(kinds), "review": _review_for_llm(report), "note": BAND_NOTE},
        view={"arrange": {"style": title, "progression": args.progression, "parts": rows,
                          "lift": [{"bars": list(lf.bars), "energy": lf.energy} for lf in args.lift or []],
                          "problems": report.problems, "kick_lock": None, "rub_beats": 0, "fixes": []}},
    )


def _no_genre(project: Project, args: ArrangeArgs) -> bool:
    """장르를(힙합 · 팝 · 하우스처럼 큰 이름이면 갈래를) 말하지 않고 반주를 통째로 부탁했나 → 카드로 고르게 (3/4박자는 장르 연주가 없어 그대로 깐다)"""
    known = project.band.style if project.band else None
    broad = args.style in (None, "hiphop") or args.ask and args.style in genres.KINDS and known not in genres.KINDS[args.style]
    said = {p.role for p in args.parts}
    whole = {"drums", "bass"} <= said and len(said & {"keys", "arp", "pad"}) >= 2  # LLM이 하나(arp)를 빠뜨리면 카드 없이 팝 드럼이 깔렸다 (2027-01-02)
    return broad and not args.picked and whole and project.beats_per_bar == 4


def arrange(project: Project, args: ArrangeArgs) -> ToolResult:
    if _no_genre(project, args):
        return genres.offer(project, args.model_dump(mode="json", exclude_none=True, exclude={"ask"}), lambda p, a: arrange(p, ArrangeArgs.model_validate(a)))
    if args.style == "hiphop":
        args = args.model_copy(update={"style": "trap"})
    if project.band and not args.picked and {"drums", "bass"} <= {p.role for p in args.parts if not p.bars}:  # 카드로 깐 밴드 위에 또 깔려 드럼 · 베이스가 두 벌이었다 (2027-01-01)
        old = set(project.band.tracks.values())
        project = project.model_copy(update={"tracks": [t for t in project.tracks if t.id not in old], "band": None})
    song, seen = settle(project, args.given, guess=True)
    done = _arrange(song, args)
    if not seen:
        return done
    data = {**(done.data or {}), "given": seen, "tell": "올린 트랙을 무엇으로 봤는지 답에 한 문장으로 말하고, 다르면 말해 달라고 해 줘"}
    return done.model_copy(update={"summary": f"{done.summary} · {' · '.join(seen)}", "data": data})


def _arrange(project: Project, args: ArrangeArgs) -> ToolResult:
    for lf in args.lift or []:
        if lf.bars[0] > lf.bars[1]:
            raise ToolError("lift의 bars는 [시작, 끝] 순서여야 해요.", code="invalid_args")
    guitar = args.picked or any(p.role == "arp" for p in args.parts)  # 빠뜨린 루프를 더할 때는 루프만
    args = _with_rest(project, args)
    genre = DRUM_STYLES.get(args.style) or BANDS[args.style][0] if args.style else None
    if args.style in BANDS:  # 따로 깐 파트로는 "그냥 록" · "펑크가아닌데"였다 (2026-12-23)
        if done := _with_band(project, args, guitar):
            return done
    project = project if args.progression else plan_song(project, args.style, args.mood)
    if args.style == "jpop":
        band = [p.model_copy(update={"program": BAND_KEYS}) if p.role == "keys" and p.program is None else p for p in args.parts]
        args = args.model_copy(update={"parts": band})
    args = args.model_copy(update={"style": BORROW.get(args.style, args.style)})  # type: ignore[arg-type]
    song = read_song(project)
    song_bars = song.bars
    parts = sorted(args.parts, key=lambda p: ROLES.index(p.role))
    # 화음 트랙이 곡에 이미 있는 것과 합쳐 둘 넘으면 높이를 나눈다 (있는 패드 위에 아르페지오 → 아르페지오는 위로)
    harmonic = sum(1 for t in song.melodic if t.role in ("pad", "keys", "pluck")) + sum(1 for p in parts if p.role in PATTERN)
    out = project
    new_ids: list[str] = []
    rows, failed = [], []
    done: list[dict] = []  # 깐 파트마다 {part, row, ids, height, summary, checks} — 고치기에서 다시 깔 때 바뀐다
    for part in parts:
        height = STACK.get(part.role) if harmonic >= 2 else None
        if part.role == "arp" and melody_ids(out):  # 위로 올리면 멜로디와 같은 높이에서 다툰다 — 멜로디를 비킨 자리 그대로
            height = None
        try:
            res = _run_part(out, part, args, song_bars, height)
        except ToolError as e:
            failed.append(f"{ROLE_KO[part.role]}: {e.message}")
            rows.append({"role": part.role, "bars": _bars_text(part, song_bars), "ok": False, "summary": e.message})
            continue
        assert res.project is not None
        made = _new_ids(out, res.project)
        out = res.project
        new_ids += made
        rows.append({"role": part.role, "bars": _bars_text(part, song_bars), "ok": True, "summary": res.summary})
        done.append({"part": part, "row": rows[-1], "ids": made, "height": height, "summary": res.summary, "checks": res.checks})
    if not new_ids:
        raise ToolError("계획한 파트를 하나도 깔지 못했어요 — " + " / ".join(failed), code="arrange_failed")
    wanted = [(tuple(lf.bars), lf.energy) for lf in args.lift or []]
    # 고치기 (코드가 하는 것): "더 꽉 차게"가 드럼 밀도만으로 안 됐으면 그 구간에만 화음 한 겹을 더한다.
    # 멜로디가 앞쪽에 몰린 곡은 9~16마디 하이햇을 촘촘하게 해도 박당 음 수가 앞보다 적었다 (브라우저 확인)
    out, extra_rows, extra_ids = _fill_lifts(out, args, parts, set(new_ids), wanted)
    rows += extra_rows
    new_ids += extra_ids
    report = review(out, set(new_ids), wanted)  # type: ignore[arg-type]
    # shortcut: 꽉 채우려고 더한 화음(_fill_lifts)은 고치기에서 다시 깔지 않는다 — 그쪽이 점검에 자주 걸리면 done에 넣기
    out, report, fixes = _fix(out, args, song_bars, done, new_ids, wanted, report)
    out, built = _build(project, out, args, done, song_bars)
    if built:
        report = review(out, set(new_ids), wanted)  # type: ignore[arg-type]
    checks = [c for d in done for c in d["checks"]]
    for d in done:
        d["row"].update(summary=d["summary"], tracks=[t.name for t in out.tracks if t.id in d["ids"]])
    walking = any(p.role == "bass" and (p.bass_style or GENRE_BASS_STYLE.get(args.style or "")) == "walking" for p in parts)
    # 워킹 베이스는 킥을 따르지 않는다 (4분음표로 걸음). 장르 베이스는 반주 자리 + 1 · 3박 킥이라(bass_notes) 비율이 17~53%로
    # 낮게 나와 에이전트가 "킥에 맞춰 움직여요"라고 틀리게 말했다 — 둘 다 문제처럼 읽히지 않게 뺀다
    if walking or args.style in GENRE_COMP:
        report.kick_lock = None
    plan = " → ".join(f"{ROLE_KO[r['role']]}({r['bars']})" for r in rows if r["ok"] and not r.get("auto"))
    head = f"계획대로 깔았어요: {plan}" + (f" · 장르 {genre}" if genre else "")
    for r in rows:
        if r.get("auto"):
            head += f" · {r['bars']}가 드럼만으로는 꽉 차지 않아 그 구간에만 {ROLE_KO[r['role']]}를 더했어요"
    if failed:
        head += " · 못 깐 파트: " + " / ".join(failed)
    for line in [*fixes, *([built] if built else [])]:
        head += f" · {line}"
    # 문제 기준(CLASH_LIMIT) 아래라도 짧게 스치는 곳이 있으면 "없음"이라 하지 않는다 (에이전트는 세부 목록을 보고 말해서 앞뒤가 안 맞았다)
    rub = f" (짧게 스치는 반음 합쳐 {report.clash_beats:.1f}박)" if report.clashes else ""
    tail = (f"점검: 크게 부딪히는 곳 · 겹치는 음역 없음{rub}" if not report.problems
            else ("고친 뒤에도 남은 것: " if fixes else "점검에서 걸린 것: ") + " / ".join(report.problems))
    if report.kick_lock is not None:
        tail += f" · 베이스가 킥과 같이 친 비율 {report.kick_lock:.0%}"
    said = {p.role for p in args.parts if p.program is not None}  # 사용자가 악기를 말한 파트는 그대로
    choose = [t.id for t in out.tracks if t.id in new_ids and t.notes and (t.is_drum or PART_OF.get(role_of(t) or "") not in said)]
    return ToolResult(
        project=out,
        changed_notes=sum(len(t.notes) for t in out.tracks if t.id in new_ids),
        changed_settings=True,
        summary=f"{head}. {tail}",
        data={"parts": [{k: v for k, v in r.items() if k != "tracks"} for r in rows], "review": _review_for_llm(report),
              # 후보를 결과에 바로 준다: 안내문에만 적었더니 장르 10곡 모두 악기를 안 고르고 끝냈다 (2026-12-23)
              **({"sounds": sound_rows(out, choose), "next": NEXT_SOUNDS} if choose else {}),
              # 고쳐 놓고도 답에서 말하지 않고, 이미 해 본 "반주 옥타브 옮기기"를 남은 문제의 해법으로 제안했다 (브라우저, 2026-11-26)
              **({"fixes": fixes, "note": "점검에 걸려 코드가 이미 고쳤어요(fixes). 답은 이 순서로: 고친 것을 fixes 그대로 한 문장(예: '리드와 반음으로 부딪히던 반주 음 13개를 뺐어요'), "
                  "남은 것이 있으면 새 문장으로 '다만 … 남았어요' — 남은 것을 고친 이유처럼 '그래서'로 잇지 마. "
                  "고친 것과 review의 남은 부딪힘은 따로라 섞지 마. 새 화음 트랙의 높이 · 옥타브 · 보이싱은 "
                  "이미 바꿔 봤으니 남은 문제의 해법으로 제안하지 마 (남은 음역 겹침은 원래 트랙과의 겹침)"} if fixes else {})},
        view={"arrange": {
            "style": genre, "progression": args.progression,
            "parts": rows, "lift": [{"bars": list(lf.bars), "energy": lf.energy} for lf in args.lift or []],
            "problems": report.problems, "kick_lock": report.kick_lock, "rub_beats": round(report.clash_beats, 1) if report.clashes else 0,
            "fixes": fixes,
        }},
        checks=checks,
    )
