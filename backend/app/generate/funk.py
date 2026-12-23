"""펑크 밴드: 드럼 · 베이스 · 클라비넷 · 커팅 기타 · 뮤트 기타 · 브라스를 두 마디 그루브 하나로 짠다.

파트마다 따로 깔았더니 스네어는 2 · 4박뿐, 베이스는 근음만 한두 박씩, 건반은 마디에 한두 번이라 "펑크는 펑크가아닌데" (2026-12-23).
펑크로 들리게 하는 것:
- 첫 박(The One)은 킥 · 베이스가 같이 세게, 그 뒤는 16분 자리로 비껴 친다
- 스네어 2 · 4박 사이의 작은 고스트 노트, 16분 하이햇
- 베이스는 근음 · 옥타브 · 7음을 짧게 끊고, 다음 코드 앞에서 반음 아래로 다가간다
- 클라비넷과 커팅 기타가 서로 빈자리를 채운다 (같은 자리를 치지 않는다)
자리는 모두 16분음표 칸(0~15)이고 한 표에서 같이 정한다 — 따로 정하면 셋이 다 다른 리듬이 된다 ([듣기78]).
"""

from __future__ import annotations

from collections.abc import Callable
from random import Random

from app.generate.jpop import BAR, _Band, _near, _note
from app.harmony import ChordSpan
from app.harmony.reharm import INTERVALS
from app.models.project import Note, Project, Track

STEP = 0.25
SWING = 0.02  # 짝 없는 16분을 살짝 늦게 (박)
TRACKS: dict[str, list[tuple[str, int, int, int]]] = {  # (이름, GM, 볼륨, 팬). 볼륨은 트랙마다 뽑아 재고 맞춤 (16분 햇이 묻히지 않게)
    "keys": [("Clav", 7, 84, -28), ("Cut Guitar", 27, 80, 34)],
    "arp": [("Mute Guitar", 28, 66, -44)],
    "bass": [("Bass", 36, 84, 0)],
    "pad": [("Brass", 61, 74, 16)],
    "drums": [("Kick", 24, 106, 0), ("Snare", 24, 112, 0), ("Hats", 24, 124, 0), ("Drum FX", 24, 92, 0)],
}
SOUNDS = {36: "kick_punch", 38: "snare_big", 42: "hat_crisp"}  # drums.PALETTES의 펑크 첫 조합

# 네 마디(A B A C). 칸 → 음: R 근음 · O 옥타브 · 7 일곱째 · 5 다섯째 · > 다음 근음 반음 아래
BASS = (
    {0: ("R", .7, 112), 3: ("R", .2, 86), 6: ("O", .2, 106), 7: ("7", .2, 88), 10: ("R", .35, 102), 13: ("5", .2, 84), 14: ("7", .35, 94)},
    {0: ("R", .45, 112), 2: ("R", .2, 82), 3: ("O", .2, 106), 6: ("7", .3, 94), 9: ("5", .2, 80), 10: ("R", .35, 100), 14: ("7", .2, 90), 15: (">", .2, 96)},
    {0: ("R", .7, 112), 3: ("R", .2, 86), 6: ("O", .2, 106), 7: ("7", .2, 88), 10: ("R", .35, 102), 13: ("5", .2, 84), 14: ("7", .35, 94)},
    {0: ("R", .45, 112), 3: ("O", .2, 106), 6: ("R", .3, 96), 8: ("5", .2, 88), 10: ("7", .2, 98), 11: ("O", .2, 106), 14: ("7", .2, 92), 15: (">", .2, 98)},
)
KICK = ((0, 3, 10), (0, 2, 10), (0, 3, 10), (0, 6, 10, 11))  # 베이스가 치는 자리에서만
GHOST = ((7, 9, 15), (7, 9), (7, 9, 15), (7, 9, 13))  # 스네어를 아주 작게
OPEN = (None, 14, None, 14)  # 오픈햇
CLAV = ((3, 6, 9, 14), (3, 7, 9, 11, 14), (3, 6, 9, 14), (3, 6, 7, 11, 14))
CLAV_LOW = ((0, 8, 11), (0, 6, 12), (0, 8, 11), (0, 8, 9))  # 왼손: 낮은 근음을 막아서
CUT, SCRATCH = (2, 5, 10, 13), (0, 1, 4, 8, 12, 15)  # 커팅 기타: 울리는 자리, 줄만 긁는 자리
MUTE = ({0: "R", 2: "R", 3: "7", 6: "R", 8: "5", 10: "7", 11: "R"}, {0: "R", 2: "R", 3: "7", 6: "R", 8: "O", 10: "7", 11: "5", 14: "7"})
BRASS = {1: ((10, .2, 100), (13, .2, 88), (14, .3, 108)), 3: ((6, .2, 96), (10, .2, 100), (11, .2, 90), (14, .4, 110))}


def _tone(c: ChordSpan, name: str) -> int:
    """음 이름. 7음이 없는 코드(멜로디와 반음이라 뺀 것)면 5음"""
    steps = INTERVALS.get(c.quality, (0, 4, 7))
    fifth = 6 if 6 in steps and 7 not in steps else 7
    seventh = next((i for i in (10, 11) if i in steps), fifth)
    return (c.root + {"R": 0, "O": 0, "3": next((i for i in (3, 4, 5, 2) if i in steps), 4), "5": fifth, "7": seventh}[name]) % 12  # type: ignore[operator]


class _Groove:
    def __init__(self, z: _Band, r: Random, late: float = 0.0):
        self.z, self.r, self.late = z, r, late

    def bars(self):  # noqa: ANN201
        """(마디, 네 마디 안의 자리, 그 칸까지만 친다). 근음으로 끝나는 곡의 마지막 마디는 3박에 다 같이 끊는다"""
        for b in range(self.z.n):
            yield b, b % 4, 8 if self.z.closing(b) else 16

    def note(self, pitch: int, b: int, step: int, length: float, velocity: float) -> Note:
        t = b * BAR + step * STEP + self.late + (SWING if step % 2 else 0) + self.r.uniform(-.005, .005)
        return _note(pitch, t, length, velocity + self.r.randint(-4, 4))

    def chord(self, b: int, step: int) -> ChordSpan:
        return self.z.at(b * BAR + step * STEP)


def _bass(g: _Groove) -> list[Note]:
    out = []
    for b, k, stop in g.bars():
        for step, (name, length, v) in BASS[k].items():
            if step >= stop:
                continue
            c = g.chord(b, step)
            if name == ">":
                following = g.chord(min(b + 1, g.z.n - 1), 0)
                if following.root == c.root:
                    name = "5"
                else:
                    out.append(g.note(_near(following.root, 28) - 1, b, step, length, v))  # type: ignore[arg-type]
                    continue
            low = _near(_tone(c, "R"), 28)
            out.append(g.note(low + 12 if name == "O" else _near(_tone(c, name), low), b, step, length, v))
        if stop < 16:
            out.append(g.note(_near(_tone(g.chord(b, 8), "R"), 28), b, 8, 1.2, 114))
    return out


def _clav(g: _Groove) -> list[Note]:
    out = []
    for b, k, stop in g.bars():
        for step in CLAV[k]:
            if step < stop:
                c = g.chord(b, step)
                low = _near(_tone(c, "3"), 58)
                out += [g.note(p, b, step, .2, 100 if step in (6, 14) else 88) for p in (low, _near(_tone(c, "7"), low + 1))]
        for step in CLAV_LOW[k]:
            if step < stop:
                out.append(g.note(_near(_tone(g.chord(b, step), "R"), 48), b, step, .12, 62))
        if stop < 16:
            c = g.chord(b, 8)
            out += [g.note(_near(_tone(c, x), 58), b, 8, .8, 104) for x in ("R", "3", "7")]
    return out


def _cut(g: _Groove) -> list[Note]:
    """커팅 기타: 높은 세 줄을 짧게, 사이는 줄만 긁는다"""
    out = []
    for b, _, stop in g.bars():
        for step in range(stop):
            if step not in CUT and step not in SCRATCH:
                continue
            c = g.chord(b, step)
            ps = sorted(_near(_tone(c, x), 64) for x in ("3", "5", "7"))
            hit = step in CUT
            out += [g.note(p, b, step, .16 if hit else .05, (96 if step in (2, 10) else 88) if hit else 40) for p in dict.fromkeys(ps)]
        if stop < 16:
            out += [g.note(_near(_tone(g.chord(b, 8), x), 64), b, 8, .8, 100) for x in ("3", "5", "7")]
    return out


def _mute(g: _Groove) -> list[Note]:
    """손바닥으로 막은 한 줄짜리 되풀이"""
    out = []
    for b, k, stop in g.bars():
        for step, name in MUTE[k % 2].items():
            if step < stop:
                c = g.chord(b, step)
                low = _near(_tone(c, "R"), 52)
                out.append(g.note(low + 12 if name == "O" else _near(_tone(c, name), low), b, step, .15, 92 if step % 4 == 0 else 78))
    return out


def _brass(g: _Groove) -> list[Note]:
    """두 마디에 한 번 짧게 찌른다. 벌스에서는 쉰다"""
    out = []
    for b, k, stop in g.bars():
        if g.z.kinds[b] in ("verse", "pre"):
            continue
        for step, length, v in ((8, .8, 112),) if stop < 16 else BRASS.get(k, ()):
            c = g.chord(b, step)
            low = _near(_tone(c, "3"), 60)
            out += [g.note(p, b, step, length, v) for p in (low, _near(_tone(c, "7"), low + 1), _near(_tone(c, "R"), low + 7))]
    return out


def _drums(g: _Groove) -> dict[str, list[Note]]:
    out: dict[str, list[Note]] = {"Kick": [], "Snare": [], "Hats": [], "Drum FX": []}
    z = g.z

    def hit(track: str, pitch: int, b: int, step: int, v: float) -> None:
        out[track].append(g.note(pitch, b, step, .2, v))

    for b, k, stop in g.bars():
        fill = stop == 16 and b + 1 < z.n and (z.fresh[b + 1] or (b + 1) % 8 == 0)
        if z.start[b]:
            hit("Drum FX", 49, b, 0, 104)
        for step in KICK[k]:
            if step < stop:
                hit("Kick", 36, b, step, 118 if step == 0 else 98)
        for step in (4, 12):
            if step < stop:
                hit("Snare", 38, b, step, 112)
        for step in GHOST[k]:
            if step < stop and not (fill and step > 12):
                hit("Snare", 38, b, step, 38)
        for step in range(12 if fill else stop):
            if step == OPEN[k]:
                hit("Hats", 46, b, step, 84)
            elif step - 1 != OPEN[k] or step % 4 == 0:
                hit("Hats", 42, b, step, 92 if step % 4 == 0 else 74 if step % 2 == 0 else 46)
        if fill:
            for step, v in ((13, 74), (14, 90), (15, 104)):
                hit("Snare", 38, b, step, v)
        if stop < 16:
            hit("Kick", 36, b, 8, 116)
            hit("Drum FX", 49, b, 8, 104)
    return out


def band(project: Project, chords: list[ChordSpan], kinds: list[str], roles: list[str], ids: Callable[[], str]) -> list[Track]:
    """roles(drums · bass · keys · arp · pad)의 트랙들 (jpop.band와 같은 모양)."""
    z = _Band(project, chords, kinds)
    g = lambda name, late=0.0: _Groove(z, Random(f"{project.id}:funk:{name}"), late)  # noqa: E731
    notes: dict[str, list[Note]] = {}
    if "keys" in roles:
        notes |= {"Clav": _clav(g("clav")), "Cut Guitar": _cut(g("cut", .006))}
    if "arp" in roles:
        notes["Mute Guitar"] = _mute(g("mute"))
    if "bass" in roles:
        notes["Bass"] = _bass(g("bass"))
    if "pad" in roles:
        notes["Brass"] = _brass(g("brass", -.02))
    if "drums" in roles:
        notes |= _drums(g("drums"))
    end = z.n * BAR
    out = []
    for role in ("keys", "arp", "bass", "pad", "drums"):
        for name, program, volume, pan in TRACKS[role]:
            if notes.get(name):
                kept = [n.model_copy(update={"duration": round(min(n.duration, end - n.start), 4)}) for n in notes[name] if n.start < end - .05]
                out.append(Track(id=ids(), name=name, program=program, program_set=True, is_drum=role == "drums", volume=volume, pan=pan,
                                 drum_sounds=SOUNDS if role == "drums" else {}, notes=sorted(kept, key=lambda n: (n.start, n.pitch))))
    return out


__all__ = ["band"]
