"""트랙이 내는 소리 읽기: 들리는 악기 번호 · 곡에서 맡은 역할 · 역할에 어울리는 샘플 종류.

화성 · 생성 · 편곡 · 도구가 모두 쓰므로 맨 아래(app/models)에 둔다. 여기서는 app의 다른 폴더를 부르지 않는다.
"""

from __future__ import annotations

import re
from typing import Literal

from app.models.project import Track

# 트랙 이름 → 들리는 악기 (프론트엔드 audio/catalog.ts NAME_HINTS와 같은 목록). DAW가 악기 번호를 비워(0) 보내면
# 화면은 이름으로 소리를 고르므로, 곡에 맞춰 악기를 고를 때도 같은 기준을 쓴다
NAME_HINTS = [
    (r"808", 38), (r"sub|bass|베이스", 33), (r"rhodes|e\.?\s?piano|\bep\b|wurli|keys|건반", 4), (r"organ|오르간", 16),
    (r"pluck|guitar|gtr|기타", 27), (r"string|violin|cello|현악", 48), (r"choir|vox|voice|코러스", 52),
    (r"brass|horn|trumpet", 61), (r"flute|플룻", 73), (r"bell|glock|chime", 9), (r"pad|패드|atmo", 89), (r"lead|synth|리드", 81),
]


def heard_program(track: Track) -> int:
    """화면에서 실제로 들리는 악기 번호 (frontend gmProgramOf와 같음)."""
    if track.program or track.program_set:
        return track.program
    name = track.name.lower()
    return next((program for pattern, program in NAME_HINTS if re.search(pattern, name)), 0)


# ---------- 역할 ----------

Role = Literal["bass", "pad", "keys", "pluck", "lead"]

_ROLE_NAMES: list[tuple[str, Role]] = [
    (r"808|sub|bass|베이스", "bass"), (r"pad|패드|atmo|string|현악", "pad"), (r"arp|pluck|아르페", "pluck"),
    (r"lead|melody|멜로디|리드|vox|vocal", "lead"), (r"keys|piano|rhodes|comp|chord|건반|피아노|코드", "keys"),
]


def _overlap(track: Track) -> bool:
    """같은 순간에 두 음 이상이 울리는 곳이 음의 1/4 넘게 있으면 화음 트랙."""
    notes = sorted(track.notes, key=lambda n: n.start)
    stacked = sum(1 for a, b in zip(notes, notes[1:]) if b.start < a.start + a.duration - 1e-6)
    return stacked * 4 > len(notes)


def role_of(track: Track) -> Role | None:
    """트랙이 곡에서 맡은 역할. 이름 → 악기 → 음 모양 순서로 본다. 드럼 · 오디오 루프면 None."""
    if track.is_drum or track.audio is not None:
        return None
    program = heard_program(track)
    if 32 <= program <= 39:
        return "bass"
    if track.notes and max(n.pitch for n in track.notes) < 52 and not _overlap(track):
        return "bass"
    name = track.name.lower()
    for pattern, role in _ROLE_NAMES:
        if re.search(pattern, name):
            return role
    if program or track.program_set:  # 0이어도 사용자가 고른 피아노면 악기로 본다
        if 88 <= program <= 95 or 48 <= program <= 54:
            return "pad"
        if program <= 7 or 16 <= program <= 23:
            return "keys"
        if 24 <= program <= 31 or program in (45, 46, 104, 105, 106, 107, 108):
            return "pluck"
        if 8 <= program <= 15 or 56 <= program <= 87:
            return "lead"
    if not track.notes:
        return "keys"
    avg = sum(n.duration for n in track.notes) / len(track.notes)
    if _overlap(track):
        return "pad" if avg >= 1.5 else "keys"
    return "pluck" if avg < 0.5 else "lead"


# 역할마다 어울리는 샘플 종류 (1 = 딱 맞음). 없는 종류(코드 원샷 · 루프 · 드럼 · 기타 소리)는 고르지 않는다
# (음 하나를 높이고 낮춰 연주하는 방식이라, 화음이나 프레이즈가 녹음된 샘플을 쓰면 음이 겹쳐 들린다)
FIT: dict[Role, dict[str, float]] = {
    "bass": {"bass": 1.0},
    "pad": {"pad": 1.0, "keys": 0.4, "lead": 0.3},
    "keys": {"keys": 1.0, "pluck": 0.6, "pad": 0.4, "bell": 0.4},
    "pluck": {"pluck": 1.0, "bell": 0.7, "keys": 0.6},
    "lead": {"lead": 1.0, "pluck": 0.6, "bell": 0.6, "keys": 0.4},
}
STRETCH_OK = 7  # 기준음에서 이 반음까지는 거의 그대로 들린다
STRETCH_MAX = 12  # 이보다 멀면 소리가 크게 바뀐다 (한 옥타브)

# 내 샘플 종류의 한국어 이름
KIND_KO = {
    "bass": "베이스", "keys": "건반", "pluck": "플럭", "pad": "패드", "lead": "리드", "bell": "벨",
    "chord": "코드 원샷", "loop": "루프", "drum": "드럼", "phrase": "멜로디 미디", "other": "기타 소리",
}
