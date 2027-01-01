"""공통 데이터 형식: Project / Track / Note.

시간 단위는 모두 박(beat)이다. 4/4 박자에서 1마디 = 4박.
도구는 Project를 받아 새 Project를 돌려준다 (원본은 고치지 않는다).
"""

from __future__ import annotations

import math
import re
from typing import Literal

from pydantic import BaseModel, Field, ValidationInfo, field_validator


class Note(BaseModel):
    pitch: int = Field(ge=0, le=127, description="MIDI 음 번호 (60 = C4)")
    start: float = Field(ge=0, description="시작 박")
    duration: float = Field(gt=0, description="길이(박)")
    velocity: int = Field(default=80, ge=1, le=127)


class SampleRef(BaseModel):
    """사용자가 넣은 샘플(원샷) 하나, 또는 앱 기본 원샷(id가 builtin:…). 내 샘플의 소리 파일은 그 사람 브라우저에만 있고, 여기에는 이름표만 남긴다."""

    id: str = Field(min_length=1, max_length=64, description="파일 내용으로 만든 id (같은 파일이면 같은 id)")
    name: str = Field(max_length=120, description="파일 이름 (확장자 뺀 것)")
    leveled: bool = Field(default=False, description="들리는 크기로 맞춰 재생 (2026-12-21부터 고른 멜로디 · 화음 샘플). 예전 곡은 표시가 없어 예전 크기 그대로")

    @property
    def label(self) -> str:
        return f"{'기본 소리' if self.id.startswith('builtin:') else '내 샘플'} '{self.name}'"


class AudioClip(BaseModel):
    """오디오 트랙의 루프 하나: 내 샘플(루프 파일)을 start ~ end 박에 되풀이한다. 곡 템포에 맞춰 재생 속도를 바꾼다."""

    sample: SampleRef
    bpm: float = Field(gt=0, le=400, description="루프의 원래 템포")
    beats: float = Field(gt=0, le=256, description="루프 한 번의 길이(그 템포의 박)")
    start: float = Field(ge=0, description="곡에서 시작 박")
    end: float = Field(gt=0, description="곡에서 끝 박")


Use = Literal["loop", "tune", "chords"]


class Track(BaseModel):
    id: str
    name: str
    program: int = Field(default=0, ge=0, le=127, description="General MIDI 악기 번호")
    program_set: bool = Field(
        default=False, description="사용자가 악기를 직접 골랐음. 0(피아노)이어도 트랙 이름으로 악기를 짐작하지 않는다"
    )
    is_drum: bool = False
    volume: int = Field(default=100, ge=0, le=127, description="트랙 볼륨 (MIDI CC7). 100이 기본")
    pan: int = Field(default=0, ge=-64, le=63, description="좌우 위치 (MIDI CC10 - 64). -64 왼쪽, 0 가운데, 63 오른쪽")
    drum_sounds: dict[int, str] = Field(
        default_factory=dict,
        description="드럼만: 레인(음 번호)별로 킷 대신 고른 소리 id (app/tools/drums.py). MIDI에는 담기지 않는다",
    )
    drum_samples: dict[int, SampleRef] = Field(
        default_factory=dict,
        description="드럼만: 레인(음 번호)별로 킷 · drum_sounds 대신 쓰는 내 샘플. 샘플이 없는 곳에서는 킷 소리로 들린다",
    )
    audio: AudioClip | None = Field(
        default=None, description="오디오 트랙: 음표 대신 루프 파일을 그대로 깐다 (MIDI 내보내기에는 담기지 않음, 음원에는 담김)",
    )
    sample: SampleRef | None = Field(
        default=None,
        description="멜로디 트랙만: 악기 대신 쓰는 내 샘플. 샘플이 없는 곳(다른 브라우저 · MIDI 내보내기)에서는 program 악기로 들린다",
    )
    use: Use | None = Field(default=None, description="곡에서 무엇인지: loop 메인 루프 · tune 노래 멜로디 · chords 받쳐 주는 코드 (app/tools/loops.py). 아직 안 정했으면 None")
    notes: list[Note] = Field(default_factory=list)

    @property
    def tonal(self) -> bool:
        """화음을 이루는 음이 있나. 드럼과 GM 효과음(119번부터: 거꾸로 심벌 · 총소리 …)은 음 번호가 음정이 아니다"""
        return bool(self.notes) and not self.is_drum and self.program < 119

    @property
    def pitch_range(self) -> tuple[int, int] | None:
        if not self.notes:
            return None
        pitches = [n.pitch for n in self.notes]
        return min(pitches), max(pitches)

    @field_validator("name")
    @classmethod
    def _visible_name(cls, name: str, info: ValidationInfo) -> str:
        """보이지 않는 제어 문자(\x00 같은 것)를 뺀 이름. 빈 이름이 되면 "Track 번호". MIDI를 읽을 때도 빼지만(convert),
        그 전에 올린 곡(Sphinx)은 저장된 이름에 남아 있어 점검 문구에 트랙 이름이 빈칸으로 나왔다."""
        clean = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
        if clean:
            return clean
        number = re.sub(r"\D", "", str(info.data.get("id", "")))
        return f"Track {number}" if number else "Track"


class ChordPlan(BaseModel):
    """고른 코드: 이 멜로디 트랙들에 이 색으로 붙인 것. 코드 목록이 아니라 색을 남겨 멜로디를 옮기면 코드도 따라간다."""

    color: str = Field(description="harmonize.PALETTES의 색 이름, 또는 자료에서 고른 진행 (progressions.json, 예: \"R&B: i iv bVI bVII\")")
    track_ids: list[str] = Field(min_length=1, description="고를 때의 멜로디 트랙 — 나중에 깐 베이스 · 아르페지오가 코드를 흔들지 않게")


class SongPart(BaseModel):
    """송폼 한 구간 (마디는 1부터, 끝 포함)."""

    kind: Literal["intro", "verse", "pre", "chorus", "bridge", "outro"]
    start: int = Field(ge=1)
    end: int = Field(ge=1)


class BandPlan(BaseModel):
    """한 그루브로 깐 밴드 (app/tools/arrange.py BANDS). 뒤에 구간을 이을 때 같은 밴드가 이어 친다."""

    style: str
    tracks: dict[str, str] = Field(description="밴드 안의 이름 → 트랙 id")
    chords: list[tuple[float, float, str]] = Field(description="깔 때 따라간 코드 (시작 박, 끝 박, 이름)")
    riff: list[tuple[int, int, int]] = Field(default_factory=list, description="앱이 지은 메인 루프 (칸, 누르는 칸, 음). app/generate/riff.py")
    under: list[tuple[int, int, int, int]] = Field(default_factory=list, description="두 손 건반이 그 밑에서 치는, 사람 연주에서 옮긴 화음 · 왼손 (칸, 누르는 칸, 음, 근음). 비면 앱이 짚는다")
    hook: str | None = Field(default=None, description="그 루프가 샘플팩의 멜로디 미디면 그 이름")
    grooves: dict[str, str] = Field(default_factory=dict, description="역할 → 리듬 씨앗, lock = 킥 · 베이스, grow = 이은 구간에서 달라지는 반주 (app/generate/vary.py). 비면 연주표 그대로 (예전 곡)")
    moods: list[str] = Field(default_factory=list, description="깔 때 말한 분위기. 뒤에 잇는 구간의 코드 · 악기도 이것을 따른다")
    mark: str = Field(description="깐 음표의 지문 — 그대로면 사용자가 고치지 않은 연주")


class Project(BaseModel):
    id: str
    version: int = 1
    name: str = "Untitled"
    tempo: float = Field(default=120.0, gt=0, description="BPM")
    time_signature: tuple[int, int] = (4, 4)
    tracks: list[Track] = Field(default_factory=list)
    chord_plan: ChordPlan | None = Field(default=None, description="멜로디에 붙이기로 고른 코드 (choose_chords). 없으면 코드가 알아서 붙이거나 읽는다")
    form: list[SongPart] = Field(default_factory=list, description="add_sections가 이은 구간. song_form으로 읽는다")
    band: BandPlan | None = Field(default=None, description="arrange가 깐 밴드")
    warnings: list[str] = Field(default_factory=list, description="변환 중 단순화한 부분 안내")

    @property
    def song_form(self) -> list[SongPart]:
        """적어 둔 구간. 그 뒤 마디를 늘리거나 줄여 곡 길이와 안 맞으면 믿지 않고 빈 목록."""
        return self.form if self.form and self.form[-1].end == self.bar_count else []

    @property
    def beats_per_bar(self) -> float:
        num, den = self.time_signature
        return num * 4 / den

    @property
    def length_beats(self) -> float:
        ends = [n.start + n.duration for t in self.tracks for n in t.notes] + [t.audio.end for t in self.tracks if t.audio]
        return max(ends, default=0.0)

    @property
    def bar_count(self) -> int:
        return math.ceil(self.length_beats / self.beats_per_bar) if self.length_beats else 0


class TrackSummary(BaseModel):
    id: str
    name: str
    program: int
    is_drum: bool
    note_count: int
    pitch_range: tuple[int, int] | None
    sample: str | None = None


class ProjectSummary(BaseModel):
    """에이전트에게 넘길 요약 (get_project_info 도구의 기반)."""

    id: str
    version: int
    name: str
    tempo: float
    time_signature: tuple[int, int]
    bar_count: int
    tracks: list[TrackSummary]
    warnings: list[str]

    @classmethod
    def of(cls, p: Project) -> "ProjectSummary":
        return cls(
            id=p.id,
            version=p.version,
            name=p.name,
            tempo=p.tempo,
            time_signature=p.time_signature,
            bar_count=p.bar_count,
            tracks=[
                TrackSummary(
                    id=t.id,
                    name=t.name,
                    program=t.program,
                    is_drum=t.is_drum,
                    note_count=len(t.notes),
                    pitch_range=t.pitch_range,
                    sample=t.sample.name if t.sample else None,
                )
                for t in p.tracks
            ],
            warnings=p.warnings,
        )
