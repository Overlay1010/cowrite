"""구간 안에서 누가 빠지고 들어오나, 건반이 코드만 치나. 사람 곡 113곡은 두 마디마다 셋에 하나꼴(32%)로 누군가 들고 나는데 앱은 0 ~ 10%였다:
"나오고 들어가고 건반 코드만치고 드럼 나왔다가들어갔다가 이런 부분이있어야하는데" ([듣기152], 2026-12-30). 어디서 누가 빠질지는 LLM이 고른다 (app/tools/form.py shape_sections)."""

from typing import Literal, get_args

from app.generate.links import CRASH
from app.models.project import Note, Project, Track
from app.models.sound import role_of

Group = Literal["kick", "snare", "hats", "bass", "main", "backing", "pad"]
GROUPS: tuple[Group, ...] = get_args(Group)
KO = {"kick": "킥", "snare": "스네어", "hats": "햇", "bass": "베이스", "main": "메인", "backing": "반주", "pad": "패드"}
LEFT = 52  # 이 아래는 왼손: 혼자 쳐도 멜로디가 아니다
APART = 5  # 반음. 바로 아래 음과 이만큼 떨어진 맨 윗소리는 멜로디


def group_of(t: Track, pitch: int) -> Group | None:
    if t.audio is not None or pitch in (CRASH, 57) and t.is_drum:
        return None
    if t.is_drum:
        return "kick" if pitch in (35, 36) else "snare" if pitch in (37, 38, 39, 40) else "hats"
    if t.use == "loop":
        return "main"
    role = role_of(t)
    return role if role in ("bass", "pad") else "backing"  # type: ignore[return-value]


def playing(song: Project, ids: set[str], a: float, z: float) -> set[Group]:
    """a~z박에 치는 묶음"""
    return {g for t in song.tracks if t.id in ids for n in t.notes if a - .05 <= n.start < z - .05 and (g := group_of(t, n.pitch))}


def rest(song: Project, ids: set[str], spots: list[tuple[float, float, set[Group]]]) -> Project:
    """spots의 a~z박마다 그 묶음이 쉰다 (이미 울리던 음은 그 앞에서 끊는다). 한꺼번에 한다: 음이 줄면 트랙의 역할이 다르게 읽힐 수 있다"""
    tracks = []
    for t in song.tracks:
        if t.id in ids:
            groups, notes = {p: group_of(t, p) for p in {n.pitch for n in t.notes}}, t.notes
            for a, z, out in spots:
                notes = [n if groups[n.pitch] not in out or t.is_drum or n.start >= z - .05 or n.start + n.duration <= a else n.model_copy(update={"duration": round(max(.1, a - n.start), 4)})
                         for n in notes if groups[n.pitch] not in out or not a - .05 <= n.start < z - .05]
            t = t.model_copy(update={"notes": notes})
        tracks.append(t)
    return song.model_copy(update={"tracks": tracks})


def chords_only(song: Project, a: float, z: float) -> Project:
    """a~z박의 메인에서 멜로디만 뺀다. 남는 화음은 치던 박자 · 길이 · 세기 그대로: "그냥 원래치던거에서 멜로디만빼면되잖아" (2026-12-30).
    새 박자로 두드리거나 새로 쥐게 한 것은 이상하게 들렸다 ([듣기153] · [듣기154]). 화음을 치지 않는 메인은 그대로 둔다"""
    here = [n for t in song.tracks if t.use == "loop" for n in t.notes if a - .05 <= n.start < z - .05]
    melody: set[int] = set()
    for hit in _hits(here):
        tones = sorted(hit, key=lambda n: n.pitch)
        if len({n.pitch for n in tones}) < 3:
            melody |= {id(n) for n in tones if n.pitch >= LEFT}
        elif tones[-1].pitch - tones[-2].pitch >= APART:  # 화음 위에 따로 떠 있는 음
            melody.add(id(tones[-1]))
    if not here or len(melody) == len(here):
        return song
    return song.model_copy(update={"tracks": [t.model_copy(update={"notes": [n for n in t.notes if id(n) not in melody]}) if t.use == "loop" else t for t in song.tracks]})


def _hits(notes: list[Note]) -> list[list[Note]]:
    """같이 친 음끼리"""
    out: list[list[Note]] = []
    for n in sorted(notes, key=lambda n: n.start):
        if out and n.start - out[-1][0].start < .15:
            out[-1].append(n)
        else:
            out.append([n])
    return out
