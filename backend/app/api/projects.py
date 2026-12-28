from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.midi_io.convert import MidiParseError, midi_bytes_to_project, project_to_midi_bytes
from app.midi_io.transcribe import AudioParseError, audio_bytes_to_project
from app.models.project import Note, Project, ProjectSummary, Track
from app.agent.prompt import DRUM_NAMES, note_name
from app.agent.session import note
from app.models.sound import heard_program
from app.tools.instrument import display_name, kit_name
from app.tools.samples import Pick, SampleInfo, library, recommend, recommend_drum
from app.tools.drums import ROLE_NAMES, ROLES, sound_name
from app.tools.mix import pan_text
from app.store.memory import ProjectNotFound, short, store
from app.tools.base import ToolError
from app.tools.registry import run_tool

router = APIRouter(prefix="/projects", tags=["projects"])

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
ALLOWED_SUFFIXES = {".mid", ".midi"}
# 오디오 → 음표 (app/midi_io/transcribe.py). 44.1kHz 스테레오 16비트 WAV로 약 9분 — 변환은 10분까지
MAX_AUDIO_BYTES = 100 * 1024 * 1024
AUDIO_SUFFIXES = {".wav", ".flac", ".ogg", ".mp3", ".aif", ".aiff"}


def _error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message})


def _get(project_id: str) -> Project:
    try:
        return store.current(project_id)
    except ProjectNotFound:
        raise _error(404, "project_not_found", "프로젝트를 찾을 수 없습니다.")


class RecentOut(BaseModel):
    id: str
    name: str
    version: int
    updated_at: str


@router.get("", response_model=list[RecentOut])
def recent_projects() -> list[RecentOut]:
    """최근 프로젝트 (처음 화면에서 이어서 하기).

    지금은 혼자 쓰는 로컬 앱이라 모든 프로젝트를 보여 준다. 배포할 때는 사용자별로 나눠야 한다 (로드맵 v1.0).
    """
    return [RecentOut(**vars(r)) for r in store.recent()]


@router.post("", response_model=Project)
async def upload_midi(
    file: UploadFile = File(...), bpm: float | None = Form(default=None, gt=0, le=400), mono: bool = Form(default=False)
) -> Project:
    """MIDI를 열거나, 오디오(WAV 등)를 음표로 바꿔 연다. bpm · mono(허밍 · 노래: 한 번에 한 음)는 오디오에만 쓴다."""
    filename = file.filename or "untitled.mid"
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES | AUDIO_SUFFIXES:
        raise _error(400, "invalid_file_type", ".mid · .midi 또는 오디오(.wav · .flac · .ogg · .mp3 · .aiff) 파일만 열 수 있습니다.")
    audio = suffix in AUDIO_SUFFIXES
    limit = MAX_AUDIO_BYTES if audio else MAX_UPLOAD_BYTES

    data = await file.read(limit + 1)
    if len(data) > limit:
        raise _error(413, "file_too_large", f"{'오디오' if audio else 'MIDI'} 파일은 {limit // (1024 * 1024)}MB 이하만 열 수 있습니다.")

    try:
        if audio:
            project = await run_in_threadpool(audio_bytes_to_project, data, Path(filename).stem, bpm, mono)
        else:
            project = midi_bytes_to_project(data, name=Path(filename).stem)
    except MidiParseError as e:
        raise _error(400, "midi_parse_failed", str(e))
    except AudioParseError as e:
        raise _error(400, "audio_parse_failed", str(e))

    return store.create(project)


@router.get("/{project_id}", response_model=Project)
def get_project(project_id: str) -> Project:
    return _get(project_id)


@router.get("/{project_id}/summary", response_model=ProjectSummary)
def get_summary(project_id: str) -> ProjectSummary:
    return ProjectSummary.of(_get(project_id))


def _safe(name: str) -> str:
    """파일 이름에 못 쓰는 글자(Windows 기준)를 바꾼다."""
    return re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", name).strip(" .") or "track"


def _download(content: bytes, filename: str, media_type: str) -> Response:
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )


def _only(project: Project, track_id: str) -> Project:
    """트랙 하나만 남긴 프로젝트 (템포 · 박자 · 악기 · 볼륨 · 팬은 그대로)."""
    return project.model_copy(update={"tracks": [t for t in project.tracks if t.id == track_id]})


@router.get("/{project_id}/export")
def export_midi(project_id: str, track: str | None = None) -> Response:
    """현재 버전을 .mid로. track을 주면 그 트랙 하나만 (DAW에 트랙별로 끌어다 놓기)."""
    project = _get(project_id)
    if track is None:
        return _download(project_to_midi_bytes(project), f"{_safe(project.name)}_v{project.version}.mid", "audio/midi")
    one = next((t for t in project.tracks if t.id == track), None)
    if one is None:
        raise _error(404, "unknown_track", f"없는 트랙이에요: {track}")
    if one.audio is not None:
        raise _error(400, "audio_track", "오디오 루프 트랙은 MIDI로 내보낼 수 없어요. 음원(WAV 등)으로 내보내면 담겨요.")
    return _download(
        project_to_midi_bytes(_only(project, track)),
        f"{_safe(project.name)}_{_safe(one.name)}_v{project.version}.mid",
        "audio/midi",
    )


@router.get("/{project_id}/export/tracks")
def export_tracks_zip(project_id: str) -> Response:
    """트랙마다 .mid 하나씩 + 전체 곡 .mid를 .zip 하나로 (브라우저가 여러 파일 연속 받기를 막는 경우가 많아서)."""
    project = _get(project_id)
    buf = io.BytesIO()
    used: set[str] = set()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"00 전체 곡 - {_safe(project.name)}.mid", project_to_midi_bytes(project))
        for i, t in enumerate(project.tracks, start=1):
            if t.audio is not None:  # 오디오 루프 트랙은 MIDI 파일이 없다
                continue
            name = f"{i:02d} {_safe(t.name)}.mid"
            while name in used:  # 이름이 같은 트랙
                name = name.removesuffix(".mid") + "_.mid"
            used.add(name)
            z.writestr(name, project_to_midi_bytes(_only(project, t.id)))
    return _download(buf.getvalue(), f"{_safe(project.name)}_v{project.version}_트랙별.zip", "application/zip")



class VersionOut(BaseModel):
    version: int
    label: str
    current: bool
    created_at: str = Field(description="ISO 시각 (화면의 \"3분 전\")")


@router.get("/{project_id}/versions", response_model=list[VersionOut])
def list_versions(project_id: str) -> list[VersionOut]:
    current = _get(project_id).version
    return [
        VersionOut(version=v.version, label=v.label, current=v.version == current, created_at=v.created_at)
        for v in store.versions(project_id)
    ]


@router.post("/{project_id}/versions/{version}/restore", response_model=Project)
def restore_version(project_id: str, version: int) -> Project:
    _get(project_id)
    target = next((v for v in store.versions(project_id) if v.version == version), None)
    try:
        restored = store.restore(project_id, version)
    except KeyError:
        raise _error(404, "version_not_found", "그 기록을 찾을 수 없어요. 히스토리는 최근 50개만 남아요.")
    store.add_log(project_id, note(f"\"{short(target.label if target else '')}\" 상태로 되돌렸어요"))
    return restored


class InstrumentIn(BaseModel):
    program: int = Field(ge=0, le=127)


class MixIn(BaseModel):
    volume: int | None = Field(default=None, ge=0, le=127)
    pan: int | None = Field(default=None, ge=-64, le=63)


class TrackChangeOut(BaseModel):
    project: Project
    preview: Project | None = None
    note: str | None = Field(default=None, description="대화에 남길 알림 한 줄 (바뀐 게 없으면 None)")


def _change_text(before: Project, after: Project, track_id: str) -> str:
    """화면에서 바꾼 트랙 설정을 사람 말로 (대화 기록 · 화면 알림에 같은 문장을 쓴다)."""
    old = next(t for t in before.tracks if t.id == track_id)
    new = next((t for t in after.tracks if t.id == track_id), None)
    if new is None:
        return f"{old.name} 트랙을 지웠어요 (음 {len(old.notes)}개)"
    if len(old.drum_samples) > 1 and not new.drum_samples and old.program == new.program:
        return f"{new.name}에서 내 샘플 {len(old.drum_samples)}개를 빼고 킷 소리로 돌렸어요"
    if old.drum_samples != new.drum_samples and old.program == new.program:
        p = min(p for p in {*old.drum_samples, *new.drum_samples} if old.drum_samples.get(p) != new.drum_samples.get(p))
        lane = ROLE_NAMES.get(ROLES.get(p, ""), DRUM_NAMES.get(p, str(p)))
        if p in new.drum_samples:
            return f"{new.name} {lane} 소리를 내 샘플 '{new.drum_samples[p].name}'(으)로 바꿨어요"
        return f"{new.name} {lane}에서 내 샘플을 빼고 킷 소리로 돌렸어요"
    if old.drum_sounds != new.drum_sounds and old.program == new.program:
        pitches = {p for p in {*old.drum_sounds, *new.drum_sounds} if old.drum_sounds.get(p) != new.drum_sounds.get(p)}
        p = min(pitches)
        role = ROLE_NAMES.get(ROLES.get(p, ""), DRUM_NAMES.get(p, str(p)))
        return f"{new.name} {DRUM_NAMES.get(p, role)} 소리를 {sound_name(new.drum_sounds.get(p, 'default'))}(으)로 바꿨어요"
    if old.notes != new.notes:
        # 소리(레인)별 세기: 바뀐 음의 번호로 소리 이름을 찾고 평균 세기를 비교한다
        changed = {a.pitch for a, b in zip(old.notes, new.notes) if a != b}
        pitch = min(changed) if changed else 0
        avg = lambda t: round(sum(n.velocity for n in t.notes if n.pitch == pitch) / max(1, sum(n.pitch == pitch for n in t.notes)))  # noqa: E731
        name = DRUM_NAMES.get(pitch, note_name(pitch)) if new.is_drum else note_name(pitch)
        return f"{new.name} {name} 세기 {avg(old)} → {avg(new)}"
    if old.sample != new.sample and (new.sample or old.program == new.program):
        if new.sample:
            return f"{new.name} 소리를 내 샘플 '{new.sample.name}'(으)로 바꿨어요"
        return f"{new.name}에서 내 샘플을 빼고 {display_name(heard_program(new))} 소리로 돌렸어요"
    if old.program != new.program or old.program_set != new.program_set:
        if new.is_drum:
            return f"{new.name} 드럼 킷을 {kit_name(new.program)}(으)로 바꿨어요"
        return f"{new.name} 악기를 {display_name(new.program)}(으)로 바꿨어요"
    parts = []
    if old.volume != new.volume:
        parts.append(f"볼륨 {old.volume} → {new.volume}")
    if old.pan != new.pan:
        parts.append(f"팬 {pan_text(old.pan)} → {pan_text(new.pan)}")
    return f"{new.name} {' · '.join(parts)}"


def _change_track(project_id: str, tool: str, args: dict) -> TrackChangeOut:
    """화면에서 트랙 설정(악기 · 볼륨 · 팬)을 바꾸면 바로 새 버전으로 올린다 (되돌리기 가능).
    미리보기가 있으면 거기에도 같은 설정을 넣어 미리보기를 잃지 않게 한다."""
    current = _get(project_id)
    try:
        result = run_tool(current, tool, args)
    except ToolError as e:
        raise _error(400, e.code, e.message)
    pending = store.preview(project_id)
    if not (result.changed_settings or result.changed_notes) or result.project is None:
        return TrackChangeOut(project=current, preview=pending.project if pending else None)
    text = _change_text(current, result.project, _track_of(args))
    new = store.add_version(result.project, text)  # 히스토리에도 화면 알림과 같은 쉬운 문장으로
    store.add_log(project_id, note(text))
    if pending is not None:
        try:
            rebased = run_tool(pending.project, tool, args).project or pending.project
        except ToolError:  # 미리보기에서 이미 지운 트랙 등 — 미리보기는 그대로
            rebased = pending.project
        pending = store.rebase_preview(project_id, rebased)
    return TrackChangeOut(project=new, preview=pending.project if pending else None, note=text)


@router.post("/{project_id}/tracks/{track_id}/instrument", response_model=TrackChangeOut)
def set_track_instrument(project_id: str, track_id: str, body: InstrumentIn) -> TrackChangeOut:
    return _change_track(project_id, "set_instrument", {"track_ids": [track_id], "program": body.program})


@router.delete("/{project_id}/tracks/{track_id}", response_model=TrackChangeOut)
def delete_track(project_id: str, track_id: str) -> TrackChangeOut:
    """트랙 목록의 × 버튼: 바로 새 버전으로 (히스토리에서 되돌리기 가능)."""
    return _change_track(project_id, "delete_track", {"track_ids": [track_id]})


@router.post("/{project_id}/tracks/{track_id}/mix", response_model=TrackChangeOut)
def set_track_mix(project_id: str, track_id: str, body: MixIn) -> TrackChangeOut:
    if body.volume is None and body.pan is None:
        raise _error(400, "invalid_args", "volume이나 pan 중 하나는 있어야 해요.")
    return _change_track(project_id, "set_mix", {"track_ids": [track_id], **body.model_dump(exclude_none=True)})


class SampleIn(BaseModel):
    sample: SampleInfo | None = Field(description="고른 내 샘플의 이름표. None이면 샘플을 빼고 원래 악기로")


@router.post("/{project_id}/tracks/{track_id}/sample", response_model=TrackChangeOut)
def set_track_sample(project_id: str, track_id: str, body: SampleIn) -> TrackChangeOut:
    """트랙 소리를 내 샘플로 (소리 파일은 브라우저에만 있고 여기엔 이름표만 저장). 악기 바꾸기처럼 바로 새 버전."""
    with library([body.sample] if body.sample else []):
        return _change_track(project_id, "use_sample", {"track_ids": [track_id], "sample": body.sample.id if body.sample else "none"})


class DrumSampleIn(BaseModel):
    pitch: int = Field(ge=0, le=127, description="드럼 레인(음 번호)")
    sample: SampleInfo | None = Field(description="고른 내 드럼 샘플의 이름표. None이면 그 레인의 샘플을 빼고 킷 소리로")


@router.post("/{project_id}/tracks/{track_id}/drum-sample", response_model=TrackChangeOut)
def set_track_drum_sample(project_id: str, track_id: str, body: DrumSampleIn) -> TrackChangeOut:
    """드럼 레인 하나의 소리를 내 샘플로 (소리 파일은 브라우저에만). 레인 소리 고르기처럼 바로 새 버전."""
    with library([body.sample] if body.sample else []):
        args = {"track_ids": [track_id], "pitches": [body.pitch], "sample": body.sample.id if body.sample else "none"}
        return _change_track(project_id, "use_sample", args)


class RecommendIn(BaseModel):
    samples: list[SampleInfo] = Field(max_length=6000)


class PickOut(BaseModel):
    id: str
    name: str
    reason: str
    pitch: int | None = Field(default=None, description="드럼 트랙이면 이 샘플을 넣을 레인(음 번호)")


def _pick_out(pick: Pick, pitch: int | None = None) -> PickOut:
    return PickOut(id=pick.sample.id, name=pick.sample.name, reason=pick.reason, pitch=pitch)


@router.post("/{project_id}/samples/recommend", response_model=dict[str, list[PickOut]])
def recommend_samples(project_id: str, body: RecommendIn) -> dict[str, list[PickOut]]:
    """트랙마다 어울리는 내 샘플 (좋은 순 최대 8개, 드럼 트랙은 쓰인 레인마다 8개). 트랙 악기 · 드럼 킷 메뉴가 쓴다."""
    project = _get(project_id)
    picks: dict[str, list[PickOut]] = {}
    for t in project.tracks:
        if t.audio is not None:
            continue
        if t.is_drum:
            picks[t.id] = [
                _pick_out(p, pitch)
                for pitch in sorted({n.pitch for n in t.notes})
                for p in recommend_drum(pitch, body.samples, seed=f"{project.id}:{t.id}:{pitch}", track=t)[:8]
            ]
        else:
            picks[t.id] = [_pick_out(p) for p in recommend(t, project.tempo, body.samples, project=project)[:8]]
    return picks


class NotesIn(BaseModel):
    base_version: int = Field(description="화면이 보고 있던 버전. 그사이 바뀌었으면 고치지 않는다")
    notes: list[Note] = Field(max_length=20000, description="이 트랙의 음 전체 (편집한 뒤)")
    label: str = Field(default="", max_length=80, description='히스토리에 남길 설명 (예: "Rhodes 음 3개 옮김")')


def _guard_direct_edit(project_id: str, base_version: int, track_id: str) -> tuple[Project, Track]:
    """화면에서 음을 직접 고칠 때: 화면이 본 버전이 지금 버전이어야 한다.

    적용 전 미리보기가 있어도, 미리보기가 이 트랙의 음을 건드리지 않았으면 고칠 수 있다 (저장할 때 미리보기에도 같이 넣음).
    미리보기가 이 트랙의 음을 바꾸고 있으면 음 순서가 어긋날 수 있어 거절한다.
    """
    current = _get(project_id)
    if base_version != current.version:
        raise _error(409, "version_changed", "그사이 곡이 바뀌었어요. 화면을 다시 불러온 뒤 편집해 주세요.")
    track = next((t for t in current.tracks if t.id == track_id), None)
    if track is None:
        raise _error(404, "unknown_track", f"없는 트랙이에요: {track_id}")
    pending = store.preview(project_id)
    if pending is not None:
        in_preview = next((t for t in pending.project.tracks if t.id == track_id), None)
        if in_preview is None or in_preview.notes != track.notes:
            raise _error(409, "preview_pending", "미리보기가 이 트랙의 음을 바꾸고 있어요. 적용하거나 취소한 뒤 편집해 주세요.")
    return current, track


def _save_direct(project_id: str, edited: Project, track_id: str, text: str) -> TrackChangeOut:
    """직접 편집을 새로 저장하고, 미리보기가 있으면 그 트랙 음을 미리보기에도 넣어 미리보기를 잃지 않게 한다."""
    notes = next(t for t in edited.tracks if t.id == track_id).notes
    new = store.add_version(edited, text)
    pending = store.preview(project_id)
    if pending is not None:
        rebased = pending.project.model_copy(
            update={"tracks": [t.model_copy(update={"notes": notes}) if t.id == track_id else t for t in pending.project.tracks]}
        )
        pending = store.rebase_preview(project_id, rebased)
    store.add_log(project_id, note(text))
    return TrackChangeOut(project=new, preview=pending.project if pending else None, note=text)


def _unchanged(project_id: str, current: Project) -> TrackChangeOut:
    pending = store.preview(project_id)
    return TrackChangeOut(project=current, preview=pending.project if pending else None)


@router.post("/{project_id}/tracks/{track_id}/notes", response_model=TrackChangeOut)
def set_notes(project_id: str, track_id: str, body: NotesIn) -> TrackChangeOut:
    """피아노롤 직접 편집 (음 추가 · 옮기기 · 길이 · 지우기): 트랙의 음 목록을 통째로 바꿔 새로 저장한다."""
    current, track = _guard_direct_edit(project_id, body.base_version, track_id)
    notes = sorted(body.notes, key=lambda n: (n.start, n.pitch))
    if notes == sorted(track.notes, key=lambda n: (n.start, n.pitch)):
        return _unchanged(project_id, current)
    edited = current.model_copy(
        update={"tracks": [t.model_copy(update={"notes": notes}) if t.id == track_id else t for t in current.tracks]}
    )
    return _save_direct(project_id, edited, track_id, body.label.strip() or f"{track.name} 음 직접 편집")


class VelocityChange(BaseModel):
    index: int = Field(ge=0, description="트랙 안 음의 순서 (base_version 기준)")
    velocity: int = Field(ge=1, le=127)


class VelocitiesIn(BaseModel):
    base_version: int = Field(description="화면이 보고 있던 버전. 그사이 바뀌었으면 고치지 않는다")
    changes: list[VelocityChange] = Field(min_length=1, max_length=5000)


@router.post("/{project_id}/tracks/{track_id}/velocities", response_model=TrackChangeOut)
def set_velocities(project_id: str, track_id: str, body: VelocitiesIn) -> TrackChangeOut:
    """벨로시티 편집창: 음 하나하나의 세기를 직접 바꾼다. 바로 새 버전 (되돌리기 가능).

    음을 순서(index)로 가리키므로, 화면이 본 버전과 지금 버전이 다르면 엉뚱한 음을 고치지 않게 409로 거절한다.
    미리보기가 이 트랙의 음을 바꾸고 있으면 음 순서가 어긋날 수 있어 거절한다 (다른 트랙만 바꾸는 미리보기는 괜찮음).
    """
    current, track = _guard_direct_edit(project_id, body.base_version, track_id)
    if any(c.index >= len(track.notes) for c in body.changes):
        raise _error(400, "invalid_args", f"음 순서가 범위를 벗어나요 (이 트랙은 음 {len(track.notes)}개).")

    notes = list(track.notes)
    changed = 0
    for c in body.changes:
        if notes[c.index].velocity != c.velocity:
            notes[c.index] = notes[c.index].model_copy(update={"velocity": c.velocity})
            changed += 1
    if not changed:
        return _unchanged(project_id, current)
    edited = current.model_copy(
        update={"tracks": [t.model_copy(update={"notes": notes}) if t.id == track_id else t for t in current.tracks]}
    )
    return _save_direct(project_id, edited, track_id, f"{track.name} 음 {changed}개의 세기를 직접 바꿨어요")


class DrumSoundIn(BaseModel):
    pitch: int = Field(ge=0, le=127)
    sound: str = Field(description='소리 id 또는 "default"')


@router.post("/{project_id}/tracks/{track_id}/drum-sound", response_model=TrackChangeOut)
def set_track_drum_sound(project_id: str, track_id: str, body: DrumSoundIn) -> TrackChangeOut:
    """드럼 레인 하나의 소리 고르기 (킷은 그대로). 이 앱에만 저장되고 MIDI에는 담기지 않는다."""
    return _change_track(project_id, "set_drum_sound", {"track_id": track_id, "pitches": [body.pitch], "sound": body.sound})


class LaneIn(BaseModel):
    pitch: int = Field(ge=0, le=127, description="드럼 소리(음 번호)")
    scale: float = Field(ge=0.1, le=4, description="그 소리 음들의 세기에 곱할 값")


@router.post("/{project_id}/tracks/{track_id}/lane", response_model=TrackChangeOut)
def set_lane_level(project_id: str, track_id: str, body: LaneIn) -> TrackChangeOut:
    """드럼 소리(레인)별 크기. 따로 저장하는 값이 아니라 그 소리 음들의 세기를 바꿔서 MIDI에도 그대로 남는다."""
    args = {"track_ids": [track_id], "pitches": [body.pitch], "mode": "scale", "value": body.scale}
    return _change_track(project_id, "adjust_velocity", args)


def _track_of(args: dict) -> str:
    return args.get("track_id") or args["track_ids"][0]


@router.post("/{project_id}/undo", response_model=Project)
def undo(project_id: str) -> Project:
    _get(project_id)
    history = store.versions(project_id)
    restored = store.undo(project_id)
    if len(history) >= 2:  # 버전이 하나뿐이면 되돌릴 게 없음
        store.add_log(project_id, note("바로 전 상태로 되돌렸어요"))
    return restored
