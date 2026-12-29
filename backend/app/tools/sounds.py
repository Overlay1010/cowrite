"""악기 고르기: list_sounds로 트랙 · 드럼 소리마다 후보를 보고, set_sounds로 LLM이 고른 소리를 한 번에 넣는다.

전에는 코드가 골랐다 — 점수가 비슷한 후보에서 무작위로. 재즈 · 붐뱁 베이스에 808이, 재즈 킥에 'Tunnel Stomp Kick'이 들어갔고
"악기 소리가 이상하다니까 그냥 악기 선택을 못한거잖아"를 들었다 (2026-12-23). 음역 · 길이처럼 재서 아는 것은 여기서 거르고,
장르 · 분위기에 맞는지는 이름을 읽을 줄 아는 LLM이 정한다.
"""

from __future__ import annotations

import re
from random import Random

from pydantic import BaseModel, ConfigDict, Field

from app.generate.chords import DRIVEN, power_chords
from app.harmony.analyze import melody_ids
from app.harmony.harmonize import song_chords
from app.models.project import Project, SampleRef, Track
from app.models.sound import heard_program, role_of
from app.tools.base import ToolError, ToolResult
from app.tools.drums import DRUM_SOUNDS, ROLE_NAMES, ROLES
from app.tools.instrument import DRUM_KITS, display_name, kit_name
from app.tools.samples import SampleInfo, current_library, recommend, recommend_drum

# 역할마다 보여 줄 기본 악기. 실제 악기를 따로 녹음한 소리(frontend hqset.ts HQ_PROGRAMS)를 앞에 — 그 밖은 얇아서 "싼티 난다"고 했다
BUILT_IN = {
    "bass": [33, 34, 32, 35, 36, 38, 39], "keys": [0, 24, 25, 27, 30, 29, 28, 19, 4, 5, 7, 16, 18, 61, 11],
    "pad": [30, 29, 19, 20, 16, 18, 48, 49, 61, 50, 52, 89, 88, 90, 91, 95],
    "pluck": [24, 25, 27, 46, 0, 4, 11, 12, 98], "lead": [0, 24, 27, 40, 56, 65, 71, 73, 80, 81, 11],
}
RECORDED = {0, 19, 20, 24, 25, 26, 27, 28, 29, 30, 33, 34, 40, 46, 56, 65, 71, 73}
MELODIC, PER_LANE = 24, 14  # 한 번에 보여 줄 샘플 수 (이름을 다 넣으면 토큰이 너무 많다)
NEAR = 35  # 점. 1등보다 이만큼 넘게 낮으면(음역이 멀거나 도중에 끊기거나 효과음) 안 보여 준다
SIDE_STICK = 37


class ListSoundsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    track_ids: list[str] | None = Field(default=None, description="볼 트랙 id. 없으면 멜로디 말고 전부")


class SoundPick(BaseModel):
    model_config = ConfigDict(extra="forbid")

    track_id: str = Field(description="트랙 id")
    lane: str | None = Field(default=None, description='드럼 트랙만: list_sounds의 lane (예: "kick", "snare", "clap", "hat"). 킷을 바꿀 때는 비워 둬')
    sound: str = Field(description='list_sounds에 나온 그대로: 샘플 이름, "gm:33", 드럼 소리 id("snare_808"), 킷("kit:27")')


class SetSoundsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    picks: list[SoundPick] = Field(min_length=1, max_length=40, description="트랙 · 드럼 소리마다 하나")


def _lanes(track: Track) -> dict[str, list[int]]:
    """드럼 트랙에서 쓰인 소리 역할 → 음 번호 (사이드 스틱은 스네어와 따로)."""
    out: dict[str, list[int]] = {}
    for p in sorted({n.pitch for n in track.notes if n.pitch in ROLES}):
        out.setdefault("rim" if p == SIDE_STICK else ROLES[p], []).append(p)
    return out


def _tone(s: SampleInfo) -> str:
    words = ["어두움" if s.brightness < 0.3 else "밝음" if s.brightness > 0.6 else "중간"]
    if t := s.tone:  # 두드러진 성격만 (패드 · 플럭 · 벨 · 건반 111개에서 위쪽 넷 중 하나쯤 걸리는 값)
        words += [w for w, on in (("천천히 커짐", t.attack > 0.5), ("일렁임", t.motion > 4), ("넓음", t.width > -3), ("거침", t.noise > 0.15)) if on]
    return f"{s.length:.1f}초 " + " · ".join(words)


def _some(names: list[SampleInfo], count: int, seed: str) -> list[SampleInfo]:
    """후보가 많으면 곡마다 다른 묶음을 (같은 곡이면 늘 같게). 808과 아닌 베이스는 반반 — 한쪽만 보이면 고를 수가 없다."""
    kinds = [[s for s in names if ("808" in s.name) == is_808] for is_808 in (False, True)]
    for i, k in enumerate(kinds):
        Random(f"{seed}:{i}").shuffle(k)
    first = max(count - len(kinds[1]), (count + 1) // 2)
    picked = kinds[0][:first]
    return sorted([*picked, *kinds[1][:count - len(picked)]], key=lambda s: s.name)


def sound_rows(project: Project, track_ids: list[str]) -> dict:
    """arrange 결과에 붙일 후보. 임시로 넣은 소리는 빼고 준다 (그대로 두고 싶어지지 않게)."""
    data = list_sounds(project, ListSoundsArgs(track_ids=track_ids)).data or {}
    for r in data["tracks"]:
        r.pop("now", None)
        for lane in r.get("lanes", []):
            lane.pop("now")
    return data


def list_sounds(project: Project, args: ListSoundsArgs) -> ToolResult:
    from app.arrange.read import read_song  # app.arrange가 app.tools를 불러서 늦게
    from app.arrange.suggest import fits

    by_id = {t.id: t for t in project.tracks}
    if unknown := [i for i in args.track_ids or [] if i not in by_id]:
        raise ToolError(f"없는 트랙 id예요: {', '.join(unknown)}.", code="unknown_track")
    tunes = melody_ids(project)
    tracks = [by_id[i] for i in args.track_ids] if args.track_ids else [
        t for t in project.tracks if t.is_drum or t.id not in tunes and role_of(t) != "lead"]
    pool, rows, drums = current_library(), [], False
    for t in tracks:
        if not t.notes or t.audio is not None:
            continue
        row: dict = {"track_id": t.id, "name": t.name}
        if t.is_drum:
            drums = True
            row["kit"] = f"kit:{t.program} {kit_name(t.program)}"
            row["lanes"] = []
            for lane, pitches in _lanes(t).items():
                picks = recommend_drum(pitches[0], pool, track=t)
                good = [p.sample for p in picks if p.score > picks[0].score - 10]  # 이름에 그 소리가 안 적힌 것(하이햇에 총 장전 소리)은 뺀다
                now = t.drum_samples.get(pitches[0])
                row["lanes"].append({
                    "lane": lane, "what": "림샷" if lane == "rim" else ROLE_NAMES[ROLES[pitches[0]]],
                    "now": now.name if now else t.drum_sounds.get(pitches[0], "킷 소리"),
                    "samples": [s.name for s in _some(good, PER_LANE, f"{project.id}:{lane}")],
                    "built_in": [f"{k} {name}" for k, (name, role) in DRUM_SOUNDS.items() if role == ROLES[pitches[0]]],
                })
        else:
            role = role_of(t) or "keys"
            low, high = t.pitch_range or (48, 72)
            picks = recommend(t, project.tempo, pool)
            good = [p.sample for p in picks if p.score >= picks[0].score - NEAR]
            row |= {
                "role": role, "now": t.sample.name if t.sample else f"gm:{heard_program(t)} {display_name(heard_program(t))}",
                "samples": [f"{s.name} | {_tone(s)}" for s in _some(good, MELODIC, f"{project.id}:{role}")],
                "built_in": [f"gm:{p} {display_name(p)}" + (" (실제 녹음)" if p in RECORDED else "") for p in BUILT_IN[role] if fits(p, low, high)],
            }
        rows.append(row)
    if not rows:
        raise ToolError("소리를 고를 트랙이 없어요. 먼저 반주를 깔아 주세요.", code="no_track")
    data: dict = {"tempo": project.tempo, "song": read_song(project).flavor, "tracks": rows}
    if drums:
        data["kits"] = [f"kit:{k} {v}" for k, v in DRUM_KITS.items()]
    return ToolResult(summary=f"트랙 {len(rows)}개의 소리 후보를 봤어요", data=data)


def _sample(name: str, pool: tuple[SampleInfo, ...]) -> SampleInfo | None:
    want = name.split(" | ")[0].strip().lower()
    return next((s for s in pool if s.name.lower() == want or s.id == name), None)


def set_sounds(project: Project, args: SetSoundsArgs) -> ToolResult:
    tracks, pool = {t.id: t for t in project.tracks}, current_library()
    said: list[str] = []
    chords: list = []
    for pick in args.picks:
        t = tracks.get(pick.track_id)
        if t is None:
            raise ToolError(f"없는 트랙 id예요: {pick.track_id}. 쓸 수 있는 트랙: {', '.join(tracks)}", code="unknown_track")
        code = pick.sound.split()[0] if pick.sound.strip() else ""
        number = int(m[1]) if (m := re.fullmatch(r"(?:gm|kit):(\d+)", code)) else None
        sample = _sample(pick.sound, pool)
        if not t.is_drum:
            if code.startswith("gm:") and number is not None and number <= 127:
                new = t.model_copy(update={"program": number, "program_set": True, "sample": None})
                shown = display_name(number)
                if number in DRIVEN and role_of(t) != "lead" and len({round(n.start, 3) for n in t.notes}) < len(t.notes):
                    chords = chords or song_chords(project).chords
                    new = new.model_copy(update={"notes": power_chords(t.notes, chords)})
                    shown += "(파워 코드로 바꿈)"
            elif sample is not None and sample.root is not None and sample.kind not in ("chord", "loop", "drum"):
                new = t.model_copy(update={"sample": SampleRef(id=sample.id, name=sample.name, leveled=True)})
                shown = f"'{sample.name}'"
            else:
                raise ToolError(f"{t.name}에 쓸 수 없는 소리예요: {pick.sound}. list_sounds에 나온 이름이나 gm:번호를 그대로 넣어 주세요.", code="unknown_sound")
        elif pick.lane is None:
            if not code.startswith("kit:") or number not in DRUM_KITS:
                raise ToolError(f"드럼은 lane을 넣거나 킷(kit:번호)을 골라 주세요: {pick.sound}", code="no_lane")
            new, shown = t.model_copy(update={"program": number, "program_set": True}), f"{kit_name(number)} 킷"
        else:
            pitches = _lanes(t).get(pick.lane)
            if not pitches:
                raise ToolError(f"{t.name}에 {pick.lane} 소리가 없어요. 있는 것: {', '.join(_lanes(t))}", code="unknown_lane")
            role = ROLES[pitches[0]]
            if code in DRUM_SOUNDS and DRUM_SOUNDS[code][1] == role:
                new = t.model_copy(update={"drum_sounds": {**t.drum_sounds, **dict.fromkeys(pitches, code)},
                                           "drum_samples": {p: s for p, s in t.drum_samples.items() if p not in pitches}})
                shown = DRUM_SOUNDS[code][0]
            elif sample is not None and sample.kind == "drum":
                ref = SampleRef(id=sample.id, name=sample.name)
                new, shown = t.model_copy(update={"drum_samples": {**t.drum_samples, **dict.fromkeys(pitches, ref)}}), f"'{sample.name}'"
            else:
                raise ToolError(f"{t.name} {pick.lane}에 쓸 수 없는 소리예요: {pick.sound}. list_sounds의 그 lane 후보에서 그대로 골라 주세요.", code="unknown_sound")
        tracks[t.id] = new
        what = "" if pick.lane is None else " " + ("림샷" if pick.lane == "rim" else ROLE_NAMES.get(pick.lane, pick.lane))
        said.append(f"{t.name}{what} {shown}")
    out = [tracks[t.id] for t in project.tracks]
    moved = sum(len(a.notes) for a, b in zip(out, project.tracks) if a.notes != b.notes)
    changed = any(a is not b and a != b for a, b in zip(out, project.tracks))
    return ToolResult(project=project.model_copy(update={"tracks": out}) if changed else project, changed_settings=changed, changed_notes=moved,
                      summary=("소리를 골라 넣었어요: " + " / ".join(said) + (". 음은 그대로예요." if not moved else ".")) if changed else "이미 그 소리들이라 바뀐 게 없어요.")
