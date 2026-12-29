"""내 샘플(원샷 WAV) 도구: use_sample, 그리고 트랙에 어울리는 샘플 추천.

소리 파일은 사용자 브라우저에만 있다 (서버 · 저장소에 올리지 않음 — 남의 샘플 라이선스).
브라우저가 파일마다 분석한 이름표(SampleInfo: 종류 · 기준음 · 길이 · 밝기 · 성격)만 명령과 함께 보내 오고,
여기서는 그 이름표로 트랙 역할에 맞는 샘플을 점수로 고른다. 고르는 규칙이 코드에 있어서 LLM은 결과만 전한다.

원샷은 기준음 하나를 재생 속도로 높이고 낮춰 연주한다 (frontend/src/audio/instruments.ts UserSampleVoice).
기준음에서 멀어질수록 소리가 어색해지고 길이도 변해서, 트랙 음역과 기준음이 가까운 샘플을 먼저 고른다.
"""

from __future__ import annotations

import json
import math
import re
from bisect import bisect_left, bisect_right
from contextlib import contextmanager
from contextvars import ContextVar
from functools import cache
from pathlib import Path
from random import Random
from typing import Annotated, Iterator, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.arrange.read import FAMILY_BRIGHTNESS
from app.models.phrase import Phrase
from app.models.project import AudioClip, Note, Project, SampleRef, Track
from app.models.sound import FIT, KIND_KO, STRETCH_MAX, STRETCH_OK, Role, heard_program, role_of
from app.generate.chords import song_end
from app.generate.drums import HIT, _untangle
from app.tools.base import Bar, ToolError, ToolResult
from app.tools.drums import ROLE_NAMES, ROLES
from app.tools.instrument import display_name
from app.tools.tracks import free_name, new_track_id

Kind = Literal["bass", "keys", "pluck", "pad", "lead", "bell", "chord", "loop", "drum", "phrase", "other"]
NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


class Groove(BaseModel):
    """루프에 녹음된 리듬 (frontend/src/samples/analyze.ts grooveOf). hits: [루프 안 박, 세기, 열림 1 · 아님 0]."""

    bpm: float = Field(gt=0, le=400)
    beats: float = Field(gt=0, le=256)
    hits: list[tuple[float, int, int]] = Field(max_length=128)
    role: Literal["kick", "snare", "clap", "hat", "openhat", "tom", "crash", "ride", "perc"] | None = Field(
        default=None, description="소리 하나만 든 루프면 그 역할 (이름 끝 \"… 125 BPM Kick\"), 섞인 루프면 None")
    set: str | None = Field(default=None, max_length=120, description="같은 드럼 루프에서 나뉜 파일끼리 같은 이름")
    genre: str | None = Field(default=None, max_length=20, description="폴더 · 이름에 적힌 장르 (trap · boombap · lofi · house · pop)")


class Tone(BaseModel):
    """소리 성격 (frontend/src/samples/analyze.ts toneOf). 녹음된 음 높이에서 잰 값"""

    attack: float = Field(ge=0, description="커지는 시간(초)")
    decay: float = Field(ge=0, description="꺼지는 시간(초)")
    hz: float = Field(ge=0, description="스펙트럼 중심")
    noise: float = Field(ge=0, le=1, description="배음이 아닌 소리의 비율")
    motion: float = Field(ge=0, description="일렁이는 정도")
    width: float = Field(description="좌우 차이 / 가운데 (dB)")
    finger: list[float] | None = Field(default=None, min_length=16, max_length=16, description="배음 묶음마다의 크기(dB): 울리기 시작할 때 8개, 0.25초 뒤 8개")

    def at(self, semitones: float) -> dict[str, float]:
        """녹음된 음보다 이만큼 높게 칠 때의 성격 (재생 속도로 높이를 바꿔서 시간은 줄고 밝기는 오른다)"""
        speed = 2 ** (semitones / 12)
        return {"bright": self.hz * speed, "slow": self.attack / speed, "long": self.decay / speed,
                "moving": self.motion, "wide": max(-30.0, self.width), "rough": self.noise}


class Hit(BaseModel):
    """드럼 한 번 치는 소리의 특징 (frontend/src/samples/analyze.ts hitOf)"""

    low: float = Field(description="250Hz 아래의 비율")
    body: float = Field(description="120Hz ~ 1kHz의 비율")
    high: float = Field(description="4kHz 위의 비율")
    center: float = Field(ge=0, description="소리가 몰린 곳(Hz)")
    spread: float = Field(description="퍼진 폭(옥타브)")
    flat: float = Field(description="잡음에 가까운 정도(dB)")
    attack: float = Field(ge=0, description="커지는 시간(초)")
    fade: float = Field(ge=0, description="-20dB까지 꺼지는 시간(초)")

    def away(self, other: Hit) -> float:
        """귀에 다르게 들리는 만큼 크기를 맞춘 거리. 같은 역할끼리는 대개 0.5 ~ 2"""
        log = lambda x, low: math.log2(max(low, x))  # noqa: E731
        spots = lambda h: (h.low * 3, h.body * 2, h.high * 3, log(h.center, 20) / .8, h.spread * 1.2, max(-60.0, h.flat) / 14, log(h.attack, .005) / 2, log(h.fade, .01))  # noqa: E731
        return math.dist(spots(self), spots(other))


Level = Annotated[int, Field(ge=1, le=5)]


class Character(BaseModel):
    """바라는 소리 성격. 1 ~ 5, 3이 가운데. 같은 종류의 샘플끼리 견준 자리다"""

    model_config = ConfigDict(extra="forbid")

    bright: Level | None = Field(default=None, description="1 어두움 ~ 5 밝음")
    slow: Level | None = Field(default=None, description="1 바로 울림 ~ 5 천천히 커짐")
    long: Level | None = Field(default=None, description="1 짧게 끊김 ~ 5 여운이 김")
    moving: Level | None = Field(default=None, description="1 잔잔함 ~ 5 일렁임")
    wide: Level | None = Field(default=None, description="1 가운데로 모임 ~ 5 좌우로 넓음")
    rough: Level | None = Field(default=None, description="1 깨끗함 ~ 5 거침 · 숨소리")


class SampleInfo(BaseModel):
    """브라우저가 분석해 보내는 샘플 이름표 (frontend/src/samples/analyze.ts)."""

    id: str = Field(min_length=1, max_length=64)
    name: str = Field(max_length=120)
    kind: Kind
    root: int | None = Field(default=None, ge=0, le=127, description="녹음된 음 (MIDI). 음 높이가 없는 소리면 None")
    length: float = Field(ge=0, le=600, description="들리는 길이(초)")
    sustained: bool = Field(default=False, description="1초 뒤에도 크게 남아 있음 (패드처럼 끌 수 있는 소리)")
    brightness: float = Field(ge=0, le=1, description="0 어두움 ~ 1 밝음")
    tone: Tone | None = Field(default=None, description="소리 성격 (음 하나로 연주하는 소리만)")
    drum: Literal["kick", "snare", "clap", "hat", "openhat", "tom", "crash", "ride", "perc"] | None = Field(
        default=None, description="드럼 원샷이면 역할 (킥 · 스네어 · 클랩 · 닫힌 햇 · 열린 햇 · 탐 · 크래시 · 라이드 · 퍼커션)"
    )
    hit: Hit | None = Field(default=None, description="드럼 원샷만: 소리의 특징")
    fx: Literal["rise", "hit"] | None = Field(default=None, description="구간을 넘길 때 쓰는 소리: rise = 커지다 뚝 끊김, hit = 쿵 하고 꺼짐")
    groove: Groove | None = Field(default=None, description="루프만: 녹음된 리듬")
    phrase: Phrase | None = Field(default=None, description="멜로디 미디만: 네 마디 멜로디 (app/models/phrase.py)")


# 명령 한 번 동안 쓰는 샘플 목록. 도구는 Project만 받으므로 따로 둔다 (app/agent/session.py가 채운다)
_LIBRARY: ContextVar[tuple[SampleInfo, ...]] = ContextVar("sample_library", default=())


@contextmanager
def library(samples: list[SampleInfo] | None) -> Iterator[None]:
    token = _LIBRARY.set(tuple(samples or ()))
    try:
        yield
    finally:
        _LIBRARY.reset(token)


def current_library() -> tuple[SampleInfo, ...]:
    return _LIBRARY.get()


# 앱 기본 원샷 (frontend/src/samples/builtin.ts와 같은 값). 연주표가 바라는 소리가 샘플팩에 없을 때만 쓴다 —
# 내 샘플 목록(current_library)에는 넣지 않는다: "내 샘플로" · 추천 · 샘플팩 요약은 사용자가 넣은 것만 말해야 한다
BUILTIN = (
    SampleInfo(id="builtin:808", name="808 Long", kind="bass", root=24, length=2.99, sustained=True, brightness=0),
    SampleInfo(id="builtin:log", name="Log Drum", kind="bass", root=36, length=1.35, brightness=0),  # 아마피아노의 베이스
    SampleInfo(id="builtin:pluck", name="Pluck", kind="pluck", root=60, length=2.17, brightness=.37),
    SampleInfo(id="builtin:vocal_1", name="Vocal One Shot 1", kind="lead", root=58, length=1.14, brightness=.71),
    SampleInfo(id="builtin:vocal_2", name="Vocal One Shot 2", kind="lead", root=65, length=.96, brightness=.84),
    SampleInfo(id="builtin:vocal_3", name="Vocal One Shot 3", kind="lead", root=71, length=.58, brightness=.63),
    SampleInfo(id="builtin:vocal_reverse", name="Vocal Reverse", kind="lead", root=58, length=2.59, brightness=.55, fx="rise"),
    SampleInfo(id="builtin:riser", name="Noise Riser", kind="other", length=3.0, brightness=.8, fx="rise"),
    SampleInfo(id="builtin:impact", name="Impact", kind="other", length=2.5, brightness=.1, fx="hit"),
)


# ---------- 닮은 소리 ----------
# "이름으로 찾으면 안되고 어울리는걸 찾아야지" (2026-12-28): 파일 이름의 BELL · PAD로 찾았더니 이름을 다르게 붙인 팩에서는 못 찾고,
# 피아노 · 기타는 있어도 안 썼다. 앱 기본 악기의 소리(prints.json, scripts/sound_prints.py)와 샘플의 소리를 견줘 닮은 것을 찾는다.

ALIKE = 1.8  # 이보다 멀면 그 악기 자리에 안 쓴다 (기본 악기로 둔다)
NEAR = 1.15  # K-POP · 팝의 건반 · 기타 · 메인 루프는 이만큼 닮아야: 피아노 자리에 1.7, 커팅 기타 자리에 1.4 떨어진 신스가 들어가 이상했다 ([듣기111])
SUNG = 2.2  # 보컬 찹: 이 안의 짧은 리드 소리는 열에 아홉이 목소리다. 1.8로는 여덟뿐이고 늘 두 샘플만 뽑혔다
REACH = 18  # 반음. 녹음된 음이 트랙 가운데 음에서 이보다 멀면 그 악기로 안 들린다
ROUGH = .2  # 배음이 아닌 소리가 이보다 많으면 코드에 없는 음이 같이 울린다: "벨소리가 전혀안맞아" ([듣기127] K-POP, .28)
SAME = .4  # 거리 차이가 이만큼 안이면 똑같이 닮은 것 — 곡마다 다르게 고른다 (안 그랬더니 여섯 곡이 모두 같은 보컬 샘플이었다)
LIKE = 40  # 점. 거리 1마다 깎는다
UNPLAYABLE = ("loop", "drum", "chord", "phrase")  # 음 하나로 연주할 수 없는 것


def soundprint(tone: Tone) -> list[float] | None:
    """소리를 스무 칸으로: 배음 비율 16 + 커지는 시간 · 꺼지는 시간 · 배음이 아닌 소리 · 일렁임. 크기는 귀에 다르게 들리는 만큼 맞췄다"""
    if tone.finger is None:
        return None
    return [max(-40.0, x) / 20 for x in tone.finger] + [
        math.log2(max(.02, tone.attack)) / 1.5, math.log2(max(.05, tone.decay)) / 1.2, min(tone.noise, .5) * 6, min(tone.motion, 6) / 12]


@cache
def prints() -> dict[str, list[list[float]]]:
    """GM 악기 번호 · 808 · pluck · voice → 그 소리의 지문들"""
    return json.loads(Path(__file__).with_name("prints.json").read_text(encoding="utf-8"))


def unlike(sample: SampleInfo, sound: str) -> float | None:
    """그 악기와 얼마나 다른 소리인가. 못 재면 None"""
    mine = soundprint(sample.tone) if sample.tone and sample.kind not in UNPLAYABLE else None
    refs = prints().get(sound)
    return min(math.dist(mine, r) for r in refs) if mine and refs else None


NOT_NOTES = re.compile(r"\bfx\b|효과음", re.I)  # 악기처럼 음이 잡히는 효과음
VOICE = re.compile(r"vocal|\bvox\b|보컬", re.I)


def alike(sound: str, track: Track, limit: float = ALIKE) -> list[SampleInfo]:
    """이 악기와 닮고 음역도 맞는 소리: 내 샘플팩에서, 없으면 앱 기본 원샷에서. 배음 비율만 보면 808이 피아노 · 하프와 닮았다"""
    middle, near = _middle(track), []
    for s in current_library():
        d = unlike(s, sound)
        if d is None or d > limit or s.fx or s.root is None or abs(s.root - middle) > REACH or sound != "voice" and s.tone.noise > ROUGH:  # type: ignore[union-attr]
            continue
        if sound == "voice" or unlike(s, "voice") >= d and not VOICE.search(s.name):  # type: ignore[operator]  # 피아노 자리에 보컬 원샷이 뽑혔다
            near.append(s)
    return near or [s for s in BUILTIN if s.id.split(":")[1].split("_")[0] == {"voice": "vocal"}.get(sound, sound) and "reverse" not in s.id]


def note_name(pitch: int) -> str:
    return f"{NAMES[pitch % 12]}{pitch // 12 - 1}"


# ---------- 트랙 역할 ----------

ROLE_KO = {"bass": "베이스", "pad": "패드", "keys": "건반 반주", "pluck": "플럭 · 아르페지오", "lead": "멜로디"}

Prefer = Literal["darker", "brighter", "shorter", "longer"]


# 분석은 소리 모양만 보고 종류를 정해서 효과음 · 타악기도 건반 · 플럭으로 읽는다. 이름이 그런 소리면 뒤로 미룬다 — 반주에
# 'Temple Impact', 베이스에 'FX - Movie Impact'가 1등이었다 (실제 샘플팩 4,960개, 2026-12-15). 빼지는 않는다 (이름으로 부르면 쓴다)
NOT_PLAYED = re.compile(
    r"\b(fx|impact|reverse|ambience|bongo|conga|djembe|jamblock|tambourine|timbale?|cowbell|chacha|jingle|gunshot)s?\b", re.I)
NOT_PLAYED_COST = 60
# 장르 취향. 차분한 장르는 어두운 소리부터, 808은 트랩 말고는 뒤로 (로파이 베이스 후보가 전부 808이었다)
MELLOW = {"lofi", "jazz", "soul", "boombap", "rnb", "trapsoul", "neosoul", "ballad", "acoustic", "deephouse"}
MELLOW_BONUS = 30
NO_808 = {"lofi", "jazz", "soul", "boombap", "pop", "rock", "funk", "latin", "house", "kpop", "reggaeton", "afrobeats", "synthpop", "ballad", "acoustic", "neosoul", "deephouse", "techhouse", "amapiano", "ukgarage"}
GENRE_WORDS = {"lofi": re.compile(r"\blo-?fi\b|\bvinyl\b|\bdusty\b", re.I)}


def _taste(sample: SampleInfo, role: str, genre: str | None) -> float:
    value = -NOT_PLAYED_COST if NOT_PLAYED.search(sample.name) else 0.0
    if genre in MELLOW:
        value += MELLOW_BONUS * (1 - sample.brightness)
    if genre in NO_808 and role == "bass" and "808" in sample.name:  # 녹음된 음이 C1이라 멀다고 깎인 BASS보다도 뒤로
        value -= 40
    if (words := GENRE_WORDS.get(genre or "")) and words.search(sample.name):
        value += 10
    return value


class Pick(BaseModel):
    sample: SampleInfo
    score: float
    reason: str


RISE, STAY = 0.4, 0.6  # 패드는 화음 길이의 이만큼 안에 다 커지고, 이만큼은 버텨야 한다


def _middle(track: Track) -> int:
    pitches = sorted(n.pitch for n in track.notes)
    return pitches[len(pitches) // 2]


def _hold_seconds(track: Track, tempo: float) -> float:
    """트랙에서 긴 음(상위 1/4)의 길이(초)."""
    if not track.notes:
        return 0.0
    durations = sorted(n.duration for n in track.notes)
    return durations[len(durations) * 3 // 4] * 60 / tempo


def score(sample: SampleInfo, role: Role, track: Track, tempo: float, prefer: Prefer | None = None,
          genre: str | None = None, like: str | None = None) -> Pick | None:
    far = unlike(sample, like) if like else None
    fit = FIT[role].get(sample.kind, 0.0) if far is None else 1 - far * LIKE / 100  # 소리를 쟀으면 이름 · 종류 말고 닮은 정도로
    if far is None and not fit or sample.root is None:
        return None
    value = 100 * fit
    why = [f"{KIND_KO[sample.kind]} 샘플"]
    if track.notes:
        low, high = track.pitch_range or (sample.root, sample.root)
        stretch = max(abs(low - sample.root), abs(high - sample.root))
        if role == "bass" and far is not None:  # 가끔 옥타브로 뛰는 음 하나 때문에 다른 베이스가 모두 떨어져 늘 같은 샘플이었다 → 열에 여덟 음이 드는 거리
            stretch = sorted(abs(n.pitch - sample.root) for n in track.notes)[int(len(track.notes) * .8)]
        value -= 3 * max(0, stretch - STRETCH_OK) + 6 * max(0, stretch - STRETCH_MAX)
        # 음은 트랙 그대로 연주된다. 녹음된 음에서 멀리 옮길수록 소리 빛깔 · 길이가 달라질 뿐 (그때만 알린다 —
        # "기준음 A5"를 늘 적었더니 LLM이 "리드보다 높게 들릴 수 있어요"라고 틀리게 풀었다)
        if stretch > STRETCH_MAX:
            why.append(f"녹음된 음({note_name(sample.root)})에서 멀리 옮겨 연주해 음색 · 길이가 조금 달라질 수 있음 — 음 높이는 트랙 그대로")
        elif stretch <= STRETCH_OK:
            why.append("트랙 음역과 녹음된 음이 가까움")
    hold = _hold_seconds(track, tempo)
    if role == "pad" and not sample.sustained:
        # 천천히 커지거나 줄어드는 긴 패드(12초)도 sustained가 아니라서, 트랙 음보다 넉넉히 길면 조금만 깎는다
        value -= 10 if sample.length >= 2 * hold > 0 else 30
    if sample.tone and track.notes:
        heard = sample.tone.at(_middle(track) - sample.root)
        # 1.7초 화음에 다 커지는 데 5.4초 걸리는 패드가 1등 묶음에, 0.1초 음에 0.3초 걸리는 플럭이 메인 루프에 있었다
        if heard["slow"] > (RISE * hold if role == "pad" else hold) or role == "pad" and heard["long"] < STAY * hold:
            value -= NOT_PLAYED_COST
            why.append("음 길이에 비해 너무 늦게 커지거나 빨리 꺼짐")
    if hold > sample.length:
        value -= min(20, 10 * (hold - sample.length))
    if track.notes:
        # 샘플이 먼저 끝나 도중에 끊기는 음의 비율(%)만큼 — 0.5초 'BASS Flam'이 로파이 베이스 68음 중 28음을 끊었다 (2026-12-15).
        # 녹음된 음보다 높이 칠수록 빨리 끝난다 (재생 속도로 높이를 바꾸므로)
        cut = sum(n.duration * 60 / tempo > sample.length * 2 ** ((sample.root - n.pitch) / 12) + 0.05 for n in track.notes)
        value -= 100 * cut / len(track.notes)
    why.append(f"길이 {sample.length:.1f}초")
    bonus, said = _prefer(sample, prefer)
    return Pick(sample=sample, score=round(value + bonus + _taste(sample, role, genre), 1), reason=" · ".join([*why, *said]))


def _prefer(sample: SampleInfo, prefer: Prefer | None) -> tuple[float, list[str]]:
    """말로 고른 쪽(어둡게 · 밝게 · 짧게 · 길게)으로 더할 점수와 이유."""
    if prefer == "darker":
        bonus = 40 * (1 - sample.brightness)
    elif prefer == "brighter":
        bonus = 40 * sample.brightness
    elif prefer == "shorter":
        return -8 * min(sample.length, 5), []
    elif prefer == "longer":
        return 8 * min(sample.length, 5), []
    else:
        return 0.0, []
    return bonus, ["어두운 소리" if sample.brightness < 0.4 else "밝은 소리" if sample.brightness > 0.6 else "중간 밝기"]


FAR = 35  # 점. 성격으로 고를 때 1등보다 이만큼 넘게 낮은 소리는 후보가 아니다
CLOSE = 3  # 점 — 다른 트랙까지 본 점수가 1등과 이만큼 안이면 곡마다 순서를 바꾼다 (말로 고른 쪽이 있으면 안 섞음).
# 5로 두고 "빛깔이 비슷하면 -5"까지 했더니 lofi 패드 트랙에서 0.8초짜리 짧은 패드가 길게 끄는 패드와 동점이 돼 1등이 됐다


def _with_neighbors(pick: Pick, track: Track, project: Project, samples: dict[str, SampleInfo]) -> Pick:
    """다른 트랙 보기 (app/arrange): 다른 트랙이 이미 쓰는 샘플은 뒤로, 같은 높이 트랙과 빛깔이 다르면 앞으로."""
    value, why = pick.score, [pick.reason]
    others = [t for t in project.tracks if t.id != track.id and not t.is_drum and t.audio is None]
    owner = next((t for t in others if t.sample and t.sample.id == pick.sample.id), None)
    if owner is not None:
        value -= 15
        why.append(f"{owner.name} 트랙이 이미 씀")
    mine = track.pitch_range
    near = [t for t in others if mine and t.pitch_range and t.pitch_range[0] <= mine[1] and mine[0] <= t.pitch_range[1]]
    if near:
        def bright(t: Track) -> float:
            info = samples.get(t.sample.id) if t.sample else None
            return info.brightness if info else FAMILY_BRIGHTNESS[heard_program(t) // 8]

        around = sum(bright(t) for t in near) / len(near)
        if abs(pick.sample.brightness - around) >= 0.25:
            value += 5
            why.append("같은 높이 트랙과 빛깔이 달라 잘 들림")
    return pick.model_copy(update={"score": round(value, 1), "reason": " · ".join(why)})


def _by_character(picks: list[Pick], track: Track, want: Character, used: set[str]) -> list[Pick]:
    """바라는 성격에 가까운 순서. 음역 · 길이가 안 맞는 것(1등보다 FAR 넘게 낮음)은 빼고, 남은 것끼리 순위로 견준다.
    used: 다른 트랙이 이미 쓰는 샘플"""
    levels = want.model_dump(exclude_none=True)
    asked = {k: (v - 1) / 4 for k, v in levels.items()}
    # LLM은 여섯 칸을 다 채운다. 똑같이 세면 "밝게"가 나머지에 묻혀 밝은 K-POP과 어두운 K-POP이 같은 패드였다 → 뚜렷한 것(1 · 5)과 밝기를 크게
    weight = {k: (.25 + abs(v - 3)) * (3 if k == "bright" else 1) for k, v in levels.items()}
    near = [p for p in picks if p.sample.tone and p.score >= picks[0].score - FAR and p.sample.id not in used]
    if not asked or not near:
        return picks
    middle = _middle(track)
    heard = {p.sample.id: p.sample.tone.at(middle - p.sample.root) for p in near}  # type: ignore[union-attr, operator]
    line = {k: sorted(h[k] for h in heard.values()) for k in asked}

    def away(p: Pick) -> float:
        total = 0.0
        for k, v in asked.items():
            here = heard[p.sample.id][k]
            rank = (bisect_left(line[k], here) + bisect_right(line[k], here) - 1) / 2 / max(1, len(near) - 1)
            total += weight[k] * (rank - v) ** 2
        return total

    first = sorted(near, key=lambda p: (away(p), p.sample.name))
    return first + [p for p in picks if p not in first]


def recommend(track: Track, tempo: float, samples: tuple[SampleInfo, ...] | list[SampleInfo], prefer: Prefer | None = None,
              project: Project | None = None, genre: str | None = None, role: Role | None = None, want: Character | None = None,
              like: str | None = None) -> list[Pick]:
    """이 트랙에 어울리는 순서. like: 닮아야 할 소리 (prints, 없으면 트랙의 지금 악기). role은 이미 정해진 역할 (없으면 트랙을 보고). 같은 점수면 이름 순 (결과가 매번 같게).
    project를 주면 다른 트랙까지 보고, 점수가 비슷한 후보는 곡마다 순서를 바꾼다 (같은 곡이면 늘 같다).
    want를 주면 쓸 수 있는 후보 가운데 그 성격에 가까운 순서 ("나가 더 어울리는데" [듣기97])."""
    role = role or role_of(track)
    if role is None:
        return []
    like = like or str(heard_program(track))
    picks = [p for s in samples if (p := score(s, role, track, tempo, prefer, genre, like))]
    if project is not None:
        by_id = {s.id: s for s in samples}
        picks = [_with_neighbors(p, track, project, by_id) for p in picks]
    ordered = sorted(picks, key=lambda p: (-p.score, p.sample.name))
    if want is not None and ordered and track.notes:
        ordered = _by_character(ordered, track, want, {t.sample.id for t in project.tracks if t.sample and t.id != track.id} if project else set())
        if ordered[0].sample.tone:
            return ordered
    if project is None or prefer is not None or not ordered:
        return ordered
    close = [p for p in ordered if ordered[0].score - p.score <= (SAME * LIKE if unlike(p.sample, like) is not None else CLOSE)]
    Random(f"{project.id}:{track.id}").shuffle(close)
    return close + ordered[len(close):]


# ---------- 드럼 레인 ----------

DRUM_KO = {**ROLE_NAMES, "perc": "퍼커션"}

# 레인 역할마다 쓸 수 있는 드럼 샘플 (1 = 딱 맞음). 스네어 ↔ 클랩, 크래시 ↔ 라이드는 없을 때 대신
DRUM_FIT: dict[str, dict[str, float]] = {
    "kick": {"kick": 1.0}, "snare": {"snare": 1.0, "clap": 0.5}, "clap": {"clap": 1.0, "snare": 0.5},
    "hat": {"hat": 1.0}, "openhat": {"openhat": 1.0}, "tom": {"tom": 1.0},
    "crash": {"crash": 1.0, "ride": 0.4}, "ride": {"ride": 1.0, "crash": 0.4}, "perc": {"perc": 1.0},
}
# 림샷도 스네어로 분류되지만(analyze.ts), 뒷박 스네어(38 · 40)엔 진짜 스네어를, 사이드 스틱(37)엔 림샷을 먼저 —
# 같은 1등이라 무작위로 림샷이 뽑혀 "스네어 자리에 네 번 연속 림샷"이었다 (2026-12-10). 클랩(0.5)보다는 위
RIM_NAME = re.compile(r"\brim(shot)?s?\b|side ?stick", re.I)
SIDE_STICK, OTHER_SNARE = 37, 0.8
# 소리 모양이 짧고 밝으면 카바사 · 총 장전 소리도 닫힌 햇으로 읽는다. 이름에 그 소리가 적힌 샘플이 먼저 — 트랩 햇이 'Gun Cock'이었다
DRUM_NAMES = {
    "kick": r"kick|\bbd\b|킥", "snare": r"snare|rim|\bsd\b|stick|스네어", "clap": r"clap|snap|박수|클랩", "hat": r"hat|\bhh|햇",
    "openhat": r"hat|\bhh|햇", "crash": r"crash|cymbal|크래시|심벌", "ride": r"ride|라이드", "tom": r"tom|탐",
}
NAMELESS = 0.9
RIM_FADE = .03  # 초. 림샷 40개 중 29개가 이 안에 꺼지고, 스네어는 대개 이보다 길다
LATE = {"crash": .25, "ride": .25, "perc": .25}  # 초. 이보다 늦게 커지면 치는 소리가 아니다 — 거꾸로 돌린 하이햇이 열린 햇 자리에 뽑혔다
LATE_HIT, HIT_FAR, HIT_SAME = .13, 20, 12  # 나머지 드럼의 늦음 · 거리 1마다 깎는 점수 · 이 안이면 똑같이 어울림


@cache
def drum_prints() -> tuple[dict[str, dict[str, str]], dict[str, Hit]]:
    """(킷 → 음 번호 → 소리 id, 소리 id → 특징). scripts/drum_prints.mjs가 앱 기본 드럼을 재서 만든다"""
    data = json.loads(Path(__file__).with_name("drum_prints.json").read_text(encoding="utf-8"))
    return data["kits"], {k: Hit(**v) for k, v in data["sounds"].items()}


def _lane_print(track: Track | None, pitch: int) -> Hit | None:
    """이 레인에서 지금 나는 킷 소리의 특징"""
    if track is None:
        return None
    kits, sounds = drum_prints()
    kit = kits.get(str(track.program), kits["0"])
    return sounds.get(track.drum_sounds.get(pitch) or "") or sounds.get(kit.get(str(pitch), ""))


def recommend_drum(pitch: int, samples: tuple[SampleInfo, ...] | list[SampleInfo], prefer: Prefer | None = None,
                   seed: str | None = None, genre: str | None = None, track: Track | None = None) -> list[Pick]:
    """드럼 레인(음 번호) 하나에 어울리는 내 드럼 샘플 순서. 같은 점수면 이름 순.
    track을 주면 그 트랙의 킷 소리와 닮은 쪽부터 (무작위로 뽑아 장르에 안 맞는 드럼이 섞였다, 2026-12-28).
    seed를 주면 같은 점수끼리 그 값마다 순서를 바꾼다 (메뉴에 늘 이름이 앞선 샘플만 나오지 않게)."""
    role = ROLES.get(pitch)
    kit = _lane_print(track, pitch) if pitch != SIDE_STICK else None  # 킷의 사이드 스틱은 스네어를 높인 것이라 기준이 못 된다
    picks = []
    for s in samples:
        fit = DRUM_FIT.get(role or "", {}).get(s.drum or "", 0.0) if s.kind == "drum" else 0.0
        if role == s.drum == "snare" and (s.hit.fade <= RIM_FADE if s.hit else bool(RIM_NAME.search(s.name))) != (pitch == SIDE_STICK):
            fit = OTHER_SNARE
        if fit:
            if not s.hit and s.drum in DRUM_NAMES and not re.search(DRUM_NAMES[s.drum], s.name, re.I):
                fit *= NAMELESS
            bonus, why = _prefer(s, prefer)
            if (words := GENRE_WORDS.get(genre or "")) and words.search(s.name):
                bonus += 5
            if s.hit and s.hit.attack > LATE.get(s.drum or "", LATE_HIT):
                bonus -= NOT_PLAYED_COST
            if s.hit and kit:
                bonus -= HIT_FAR * s.hit.away(kit)
            picks.append(Pick(sample=s, score=round(100 * fit + bonus, 1), reason=" · ".join([f"{DRUM_KO[s.drum]} 샘플", *why])))
    ordered = sorted(picks, key=lambda p: p.sample.name)
    if seed is not None:
        Random(seed).shuffle(ordered)
    top = max((p.score for p in ordered), default=0)
    same = HIT_SAME if kit and seed is not None else 0  # 비슷하게 어울리면 곡마다 다르게
    return sorted(ordered, key=lambda p: -min(p.score, top - same))  # 안정 정렬이라 같은 점수끼리는 위 순서 그대로


# ---------- 도구 ----------

class UseSampleArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    track_ids: list[str] = Field(min_length=1, description='샘플로 바꿀 트랙 id 목록 (예: ["t2"]). 드럼 트랙이면 레인마다 맞는 드럼 샘플')
    sample: str | None = Field(
        default=None,
        description='사용자가 말한 샘플 이름 일부 또는 id. "none"이면 샘플을 빼고 원래 악기 · 킷 소리로. 없으면 트랙마다 어울리는 샘플을 고른다',
    )
    pitches: list[int] | None = Field(default=None, description="드럼 트랙만: 바꿀 레인 음 번호 (예: 킥만 [35, 36]). 없으면 쓰인 레인 모두")
    prefer: Prefer | None = Field(default=None, description='"더 어두운 · 밝은 · 짧은 · 긴 샘플로"')
    different: bool = Field(default=False, description='"다른 샘플로": 지금 쓰는 샘플 말고 다음으로 어울리는 것')


def _match(query: str, samples: tuple[SampleInfo, ...]) -> list[SampleInfo]:
    q = query.lower().strip()
    exact = [s for s in samples if s.id == query or s.name.lower() == q]
    if exact:
        return exact
    words = re.findall(r"\w+", q)
    return [s for s in samples if all(w in s.name.lower() for w in words)]


def _lanes(track: Track, pitches: list[int] | None) -> list[int]:
    """드럼 트랙에서 바꿀 레인: 쓰인 음 중 역할이 있는 것 (말한 음 번호가 있으면 그것만)."""
    used = sorted({n.pitch for n in track.notes if n.pitch in ROLES})
    return [p for p in used if pitches is None or p in pitches]


def _roles_text(pitches: list[int]) -> str:
    return " · ".join(dict.fromkeys(ROLE_NAMES[ROLES[p]] for p in pitches if p in ROLES))


def _remove(project: Project, targets: list[Track], pitches: list[int] | None) -> ToolResult:
    tracks = {t.id: t for t in project.tracks}
    lines: list[str] = []
    for t in targets:
        if t.is_drum:
            kept = {p: s for p, s in t.drum_samples.items() if pitches is not None and p not in pitches}
            if kept != t.drum_samples:
                gone = sorted(set(t.drum_samples) - set(kept))
                tracks[t.id] = t.model_copy(update={"drum_samples": kept})
                lines.append(f"{t.name} {_roles_text(gone)}에서 내 샘플을 빼고 킷 소리로 돌렸어요.")
        elif t.sample:
            tracks[t.id] = t.model_copy(update={"sample": None})
            lines.append(f"{t.name}에서 {t.sample.label}을 빼고 {display_name(heard_program(t))} 소리로 돌렸어요.")
    if not lines:
        return ToolResult(project=project, summary="내 샘플을 쓰는 트랙이 아니라 바뀐 게 없어요.")
    return ToolResult(project=project.model_copy(update={"tracks": list(tracks.values())}), changed_settings=True, summary=" ".join(lines))


def _use_on_drums(t: Track, args: UseSampleArgs, pool: tuple[SampleInfo, ...]) -> tuple[Track, str | None, str | None]:
    """드럼 트랙 하나: 레인마다 맞는 드럼 샘플. (새 트랙, 결과 한 줄, 못 했을 때 이유)."""
    lanes = _lanes(t, args.pitches)
    if not lanes:
        return t, None, f"{t.name}에 그 소리(레인)가 없어요. 쓰인 소리: {sorted({n.pitch for n in t.notes})}"
    chosen: dict[int, SampleRef] = {}
    shown: dict[str, str] = {}  # 역할 → 고른 샘플 이름 (탐 여러 레인은 한 번만)
    missing: list[int] = []
    for p in lanes:
        picks = recommend_drum(p, pool, args.prefer, track=t)
        if args.different and p in t.drum_samples:
            picks = [x for x in picks if x.sample.id != t.drum_samples[p].id] or picks
        if not picks:
            missing.append(p)
            continue
        best = picks[0].sample
        chosen[p] = SampleRef(id=best.id, name=best.name)
        shown.setdefault(ROLE_NAMES[ROLES[p]], best.name)
    if not chosen:
        have = drum_text(pool) or "없음"
        what = f"'{args.sample}'은(는) " if args.sample else ""
        return t, None, f"{t.name}({_roles_text(lanes)})에 {what}맞는 드럼 샘플이 없어요 (샘플팩의 드럼: {have})."
    samples = {**t.drum_samples, **chosen}
    if samples == t.drum_samples:
        return t, f"{t.name}는 이미 그 샘플들이에요.", None
    line = f"{t.name} 레인 소리를 내 샘플로 바꿨어요: " + ", ".join(f"{role} '{name}'" for role, name in shown.items()) + "."
    if missing:
        line += f" {_roles_text(missing)}은(는) 맞는 샘플이 없어 킷 소리 그대로예요."
    return t.model_copy(update={"drum_samples": samples}), line, None


def use_sample(project: Project, args: UseSampleArgs) -> ToolResult:
    by_id = {t.id: t for t in project.tracks}
    unknown = [i for i in args.track_ids if i not in by_id]
    if unknown:
        valid = ", ".join(f"{t.id}({t.name})" for t in project.tracks)
        raise ToolError(f"없는 트랙 id예요: {', '.join(unknown)}. 쓸 수 있는 트랙: {valid}", code="unknown_track")
    targets = [by_id[i] for i in args.track_ids]
    if args.sample and args.sample.lower() == "none":
        return _remove(project, targets, args.pitches)

    samples = current_library()
    if not samples:
        raise ToolError(
            "사용자가 아직 샘플팩을 넣지 않았어요. 위쪽 '내 샘플팩' 버튼으로 원샷 WAV 폴더를 넣으면 쓸 수 있다고 알려 주세요.",
            code="no_samples",
        )
    pool = samples
    if args.sample:
        pool = tuple(_match(args.sample, samples))
        if not pool:
            close = ", ".join(s.name for s in samples[:8])
            raise ToolError(f"'{args.sample}' 이름의 샘플이 없어요. 샘플팩에 있는 것 (일부): {close}", code="unknown_sample")

    tracks = {t.id: t for t in project.tracks}
    lines: list[str] = []
    errors: list[str] = []  # 여러 트랙 중 일부만 안 되면 나머지는 바꾸고 알린다 (모두 안 되면 오류)
    for t in targets:
        if t.is_drum:
            new, line, error = _use_on_drums(t, args, pool)
            if error:
                errors.append(error)
            else:
                tracks[t.id] = new
                lines.append(line or "")
            continue
        picks = recommend(t, project.tempo, pool, args.prefer, project)
        if args.different and t.sample:
            picks = [p for p in picks if p.sample.id != t.sample.id]
        if args.sample and not picks:
            # 말한 샘플이 역할과 안 맞아도(예: 패드 트랙에 플럭) 사용자가 고른 거라 그대로 쓴다
            picks = [
                Pick(sample=s, score=0, reason=f"{KIND_KO[s.kind]} 샘플")
                for s in pool if s.root is not None and s.kind not in UNPLAYABLE
            ]
        if not picks:
            role = role_of(t)
            errors.append(
                f"{t.name}({ROLE_KO.get(role or '', '이 트랙')})에 어울리는 샘플이 샘플팩에 없어요 "
                f"(있는 종류: {kinds_text(samples)}). 음 하나짜리 원샷만 쓸 수 있어요 (코드 원샷 · 루프는 아직 못 써요)."
            )
            continue
        best = picks[0]
        if t.sample and t.sample.id == best.sample.id:
            lines.append(f"{t.name}는 이미 '{best.sample.name}' 샘플이에요.")
            continue
        tracks[t.id] = t.model_copy(update={"sample": SampleRef(id=best.sample.id, name=best.sample.name, leveled=True)})
        others = ", ".join(f"'{p.sample.name}'" for p in picks[1:3])
        lines.append(
            f"{t.name}({ROLE_KO[role_of(t) or 'keys']}) 소리를 내 샘플 '{best.sample.name}'(으)로 바꿨어요 ({best.reason})."
            + (f" 다른 후보: {others}." if others else "")
        )
    changed = any(tracks[t.id] is not t for t in targets)
    if not changed and errors:
        raise ToolError(" ".join(errors), code="no_fitting_sample")
    return ToolResult(
        project=project.model_copy(update={"tracks": list(tracks.values())}) if changed else project,
        changed_settings=changed,
        summary=" ".join([*lines, *errors]) + (" 음은 그대로예요." if changed else ""),
    )


POOR = -15
# 실제 악기로 치는 장르: 가락 악기는 앱 기본 악기(녹음) 그대로. 재즈 콘트라베이스 자리에 소리 지문이 비슷한 808이 들어갔고 (2026-12-28),
# LLM도 이 장르들은 모두 기본 악기로 바꿨다 ([듣기78])
PLAYED = {"rock", "soul", "jazz", "latin"}


def usable(picks: list[Pick]) -> list[Pick]:
    """앱이 스스로 넣을 만한 것만. 점수가 이보다 낮으면 샘플 하나를 한 옥타브 반 넘게 늘려야 하는 소리다 — 로파이 피아노 자리에 -50점짜리 보컬
    원샷이 들어갔다 (2026-12-28). 없으면 앱 기본 악기 그대로"""
    return [p for p in picks if p.score > POOR]


def auto_samples(project: Project, ids: list[str], genre: str | None = None) -> tuple[Project, str]:
    """새로 깐 트랙에 샘플팩에서 어울리는 소리를 바로 넣는다 — "내가 가진 샘플로 확실하게, 드럼 소리라던지" (2026-12-06).
    드럼은 샘플이 없는 레인만 채우고(다시 깔 때 이미 고른 샘플은 그대로), 멜로디 트랙은 샘플이 없을 때만.
    샘플팩이 없거나 맞는 종류가 없으면 그대로 (결과 한 줄은 빈 문자열)."""
    pool = current_library()
    if not pool:
        return project, ""
    tracks = {t.id: t for t in project.tracks}
    said: list[str] = []
    printed = any(s.tone for s in pool)  # 소리를 잰 샘플팩이면 닮은 것만 (종류만 보고 골라 로파이 피아노 자리에 보컬이 들어갔다)
    for tid in ids:
        t = tracks[tid]
        if t.is_drum:
            if genre == "rock":  # 닮은 샘플(거리 1.6 안)로도 들어 봤지만 "록은 아직 가쪽이 괜찮은거같아 그래도 취향차이라서" ([듣기113]) → 앱 드럼, 말하면(use_sample) 샘플로
                continue
            chosen: dict[int, SampleRef] = {}
            for p in _lanes(t, None):
                # 같은 점수끼리는 곡 · 트랙마다 순서를 바꾼다 (모든 곡이 이름이 앞선 킥 하나로 같아지지 않게, 같은 곡이면 늘 같음)
                picks = [] if p in t.drum_samples else recommend_drum(p, pool, seed=f"{project.id}:{project.version}:{t.id}", genre=genre, track=t)
                if picks:
                    chosen[p] = SampleRef(id=picks[0].sample.id, name=picks[0].sample.name)
            if chosen:
                tracks[tid] = t.model_copy(update={"drum_samples": {**t.drum_samples, **chosen}})
                names = dict.fromkeys(f"{ROLE_NAMES[ROLES[p]]} '{s.name}'" for p, s in sorted(chosen.items()))
                said.append(f"{t.name} " + ", ".join(names))
        elif t.sample is None and not (printed and genre in PLAYED) and (picks := usable(recommend(t, project.tempo, alike(str(heard_program(t)), t) if printed else pool, None, project, genre))):
            tracks[tid] = t.model_copy(update={"sample": SampleRef(id=picks[0].sample.id, name=picks[0].sample.name, leveled=True)})
            said.append(f"{t.name} '{picks[0].sample.name}'")
    if not said:
        return project, ""
    out = project.model_copy(update={"tracks": [tracks[t.id] for t in project.tracks]})
    return out, " · 소리는 내 샘플로: " + " / ".join(said) + " (\"원래 악기로\"면 되돌림)"


def drum_text(samples: tuple[SampleInfo, ...] | list[SampleInfo]) -> str:
    counts: dict[str, int] = {}
    for s in samples:
        if s.kind == "drum":
            counts[s.drum or ""] = counts.get(s.drum or "", 0) + 1
    return " · ".join(f"{DRUM_KO.get(k, '역할 모름')} {n}" for k, n in counts.items())


def kinds_text(samples: tuple[SampleInfo, ...] | list[SampleInfo]) -> str:
    counts: dict[str, int] = {}
    for s in samples:
        counts[s.kind] = counts.get(s.kind, 0) + 1
    text = " · ".join(f"{KIND_KO[k]} {n}" for k, n in sorted(counts.items(), key=lambda x: -x[1]))
    drums = drum_text(samples)
    return f"{text} (드럼: {drums})" if drums else text


def library_text(samples: tuple[SampleInfo, ...] | list[SampleInfo], limit: int = 40) -> str:
    """시스템 프롬프트에 넣을 샘플팩 한 줄 요약 + 이름 일부 (전부 넣으면 토큰이 너무 많다)."""
    def kind(s: SampleInfo) -> str:
        if s.kind == "drum":
            return DRUM_KO.get(s.drum or "", "드럼")
        return KIND_KO[s.kind] + (f" · 리듬 {s.groove.bpm:g} BPM" if s.groove else "")
    names = ", ".join(f"{s.name}({kind(s)})" for s in list(samples)[:limit])
    more = f" 외 {len(samples) - limit}개" if len(samples) > limit else ""
    return f"원샷 {len(samples)}개 — {kinds_text(samples)}\n- 이름: {names}{more}"


# ---------- 루프 리듬 → 하이햇 ----------

class GrooveFromLoopArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sample: str | None = Field(default=None, description="루프 이름 일부 또는 id. 리듬이 있는 루프가 하나뿐이면 비워 둬도 된다")
    track_id: str | None = Field(
        default=None, description="있는 하이햇을 루프 리듬으로 바꿔 달라고 할 때만 ('Hats 트랙을 루프처럼'). '깔아줘 · 넣어줘'면 비워 둬 — 새 Hats 트랙, 원래 드럼은 그대로",
    )
    bars: tuple[Bar, Bar] | None = Field(default=None, description="[시작, 끝] 마디, 끝 포함. 없으면 곡 전체")


HAT_LANES = {42, 44, 46}


def groove_from_loop(project: Project, args: GrooveFromLoopArgs) -> ToolResult:
    """루프에 녹음된 리듬(치는 자리 · 세기 · 열림)을 하이햇 MIDI로 옮겨 곡 길이만큼 되풀이한다.
    격자에 맞추지 않는다 — 루프의 밀고 당기는 맛이 그 어긋남에 있다 ("하이햇이 규칙처럼만 나온다"는 말에서)."""
    loops = [s for s in current_library() if s.kind == "loop" and s.groove and s.groove.hits]
    if not loops:
        raise ToolError(
            "리듬을 읽은 루프가 샘플팩에 없어요. 하이햇 · 드럼 루프 파일(이름에 Loop나 BPM이 있거나 여러 번 치는 소리)을 넣으면 쓸 수 있다고 알려 주세요.",
            code="no_loops",
        )
    pool = tuple(_match(args.sample, tuple(loops))) if args.sample else tuple(loops)
    if not pool:
        names = ", ".join(s.name for s in loops[:8])
        raise ToolError(f"'{args.sample}' 이름의 리듬 있는 루프가 없어요. 리듬을 읽은 루프: {names}", code="unknown_sample")
    if len(pool) > 1 and not args.sample:
        names = ", ".join(s.name for s in pool[:8])
        raise ToolError(f"리듬 있는 루프가 여럿이에요: {names}. 어느 루프로 할지 사용자에게 물어봐 주세요.", code="ambiguous_sample")
    loop = pool[0]
    groove = loop.groove
    assert groove is not None

    bpb = project.beats_per_bar
    target = None
    if args.track_id is not None:
        target = next((t for t in project.tracks if t.id == args.track_id), None)
        if target is None or not target.is_drum:
            valid = ", ".join(f"{t.id}({t.name})" for t in project.tracks if t.is_drum) or "없음"
            raise ToolError(f"하이햇을 바꿀 수 있는 드럼 트랙이 아니에요: {args.track_id}. 드럼 트랙: {valid}", code="unknown_track")
    if args.bars:
        start, end = (args.bars[0] - 1) * bpb, args.bars[1] * bpb
    else:
        start, end = 0.0, song_end(project) or groove.beats
    reps = 0
    notes: list[Note] = []
    at = start
    while at < end - 1e-6:
        for beat, velocity, open_ in groove.hits:
            t = round(at + beat, 4)
            if t < end - 1e-6:
                notes.append(Note(pitch=46 if open_ else 42, start=t, duration=round(min(1.0 if open_ else HIT, end - t), 4),
                                  velocity=max(1, min(127, velocity))))
        at += groove.beats
        reps += 1
    notes = _untangle(notes)
    if not notes:
        raise ToolError("그 범위에 하이햇을 깔 자리가 없어요.", code="empty_range")

    opens = sum(n.pitch == 46 for n in notes)
    vels = [n.velocity for n in notes]
    loop_bars = groove.beats / bpb
    detail = (f"'{loop.name}' 루프({groove.bpm:g} BPM · {loop_bars:g}마디)의 리듬 {len(groove.hits)}타를 {reps}번 되풀이 · "
              f"열린 햇 {opens}타 · 세기 {min(vels)}~{max(vels)} · 루프의 밀고 당기는 타이밍을 그대로 (격자에 맞추지 않음)")
    if target is not None:
        kept = [n for n in target.notes if not (n.pitch in HAT_LANES and start - 1e-6 <= n.start < end - 1e-6)]
        track = target.model_copy(update={"notes": sorted([*kept, *notes], key=lambda n: (n.start, n.pitch))})
        tracks = [track if t.id == target.id else t for t in project.tracks]
        return ToolResult(project=project.model_copy(update={"tracks": tracks}), changed_notes=len(notes),
                          summary=f"{target.name}({target.id}) 트랙의 하이햇을 {detail}.")
    kit = next((t.program for t in project.tracks if t.is_drum), 0)
    track = Track(id=new_track_id(project), name=free_name(project, "Hats"), is_drum=True, program=kit, program_set=True, notes=notes)
    return ToolResult(project=project.model_copy(update={"tracks": [*project.tracks, track]}), changed_notes=len(notes),
                      summary=f"새 드럼 트랙 {track.name}({track.id})에 {detail}. {SOUND_NOTE}")


# 리듬만 옮기고 소리는 킷이다 — "루프 소리 자체로 들으려면 '하이햇 내 샘플로'"라고 틀리게 안내해서 둘을 나눠 적는다
SOUND_NOTE = ("소리는 킷 하이햇이에요. 하이햇 원샷이 있으면 \"하이햇 내 샘플로\"로 원샷 소리로 바꿀 수 있지만, "
              "그건 루프 소리 자체가 아니에요 (루프에서 옮긴 건 리듬뿐).")


# ---------- 루프를 오디오로 ----------

class AddLoopArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sample: str | None = Field(default=None, description="루프 이름 일부 또는 id. 템포를 아는 루프가 하나뿐이면 비워 둬도 된다")
    bars: tuple[Bar, Bar] | None = Field(default=None, description="[시작, 끝] 마디, 끝 포함. 없으면 곡 전체")
    name: str | None = Field(default=None, max_length=40, description="새 트랙 이름. 없으면 루프 이름")


def add_loop(project: Project, args: AddLoopArgs) -> ToolResult:
    """루프 파일을 오디오 트랙으로 그대로 깐다 (소리 그대로 — 음을 하나하나 고칠 수는 없음).
    곡 템포에 맞추려고 재생 속도를 바꾸므로 음높이도 같이 바뀐다 (드럼 루프는 괜찮고, 멜로디 루프는 키가 어긋날 수 있다)."""
    loops = [s for s in current_library() if s.kind == "loop" and s.groove]
    if not loops:
        raise ToolError(
            "템포를 읽은 루프가 샘플팩에 없어요. 루프 파일(이름에 Loop나 BPM이 있거나 여러 번 치는 소리)을 넣으면 쓸 수 있다고 알려 주세요.",
            code="no_loops",
        )
    pool = tuple(_match(args.sample, tuple(loops))) if args.sample else tuple(loops)
    if not pool:
        names = ", ".join(s.name for s in loops[:8])
        raise ToolError(f"'{args.sample}' 이름의 루프가 없어요. 템포를 읽은 루프: {names}", code="unknown_sample")
    if len(pool) > 1 and not args.sample:
        names = ", ".join(s.name for s in pool[:8])
        raise ToolError(f"루프가 여럿이에요: {names}. 어느 루프로 할지 사용자에게 물어봐 주세요.", code="ambiguous_sample")
    loop = pool[0]
    groove = loop.groove
    assert groove is not None
    bpb = project.beats_per_bar
    if args.bars:
        start, end = (args.bars[0] - 1) * bpb, args.bars[1] * bpb
    else:
        start, end = 0.0, song_end(project) or groove.beats
    clip = AudioClip(sample=SampleRef(id=loop.id, name=loop.name), bpm=groove.bpm, beats=groove.beats, start=start, end=end)
    name = args.name or free_name(project, loop.name[:40])
    track = Track(id=new_track_id(project), name=name, notes=[], audio=clip)
    ratio = project.tempo / groove.bpm
    shift = 12 * math.log2(ratio)
    warn = ""
    if abs(ratio - 1) < 0.005:
        speed = "원래 속도 그대로"
    elif loop.root is None:
        # 리듬 루프는 브라우저가 타격마다 잘라 원래 속도로 곡 템포 자리에 놓는다 (frontend instruments.ts playEvents)
        speed = (f"곡 템포 {round(project.tempo, 1):g}에 맞춰 타격마다 잘라 그 자리에 놓았어요 "
                 f"(소리 · 음높이는 그대로, 곡이 {'느려서 타격 사이가 조금 비어요' if ratio < 1 else '빨라서 타격 꼬리가 조금 짧아져요'})")
    else:
        speed = (f"곡 템포 {round(project.tempo, 1):g}에 맞춰 {abs(ratio - 1) * 100:.0f}% {'빠르게' if ratio > 1 else '느리게'} "
                 f"(음높이도 {abs(shift):.1f}반음 {'높게' if shift > 0 else '낮게'})")
        if abs(shift) >= 1:
            warn = " 음높이가 바뀌어 멜로디 루프라면 곡의 키와 어긋날 수 있어요."
    reps = (end - start) / groove.beats
    return ToolResult(
        project=project.model_copy(update={"tracks": [*project.tracks, track]}),
        changed_settings=True,
        summary=(f"새 오디오 트랙 {name}({track.id})에 '{loop.name}' 루프({groove.bpm:g} BPM · {groove.beats / bpb:g}마디)를 "
                 f"{start / bpb + 1:g}~{end / bpb:g}마디에 {reps:g}번 깔았어요 · {speed}.{warn} "
                 "소리 그대로라 음을 하나하나 고칠 수는 없고, MIDI로 내보내면 빠져요 (음원에는 담겨요). 볼륨 · 팬 · 음소거는 돼요."),
    )
