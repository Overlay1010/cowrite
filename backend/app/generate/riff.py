"""메인 루프: 곡의 얼굴이 되어 도는 짧은 가락 (올린 것이 메인 루프가 아닐 때 앱이 짓는다).

"저건 보컬라인인거같고 힙합이나 어떤 노래든 메인 루프같은게 있잖아?" (2026-12-24) — 벨 · 플럭이 코드 음을 차례로 짚기만 해서 기억할 가락이 없었다.
- 두 마디 리듬 하나(장르마다 적어 둔 것 중)에 5음 음계로 가락을 붙여 네 마디로 만든다: 두 마디 + 끝만 다른 두 마디
- 후보를 여러 개 지어 벌스에서 고른다: 코드에 덜 부딪히고, 좁은 폭에서 움직이고, 노래가 쉬는 자리에서 더 많이 치는 것
- 고른 가락(칸 · 길이 · 음)은 곡에 적어 두고(BandPlan.riff) 구간마다 같은 가락을 친다. 코드가 바뀌면 부딪히는 음만 가까운 코드 음으로
"""

from __future__ import annotations

from dataclasses import dataclass, field
from random import Random

from app.generate.jpop import BAR, _Band, _note
from app.generate.sheet import SLOW, SOFT
from app.harmony.analyze import KeyInfo
from app.harmony.reharm import INTERVALS
from app.harmony import ChordSpan
from app.models.project import Note, Project, Track

Riff = list[tuple[int, int, int]]  # (네 마디 안 16분 칸, 누르는 칸, 음)
SCALES = {"major": (0, 2, 4, 7, 9), "minor": (0, 3, 5, 7, 10)}
STEPS = (-2, -1, -1, -1, 0, 1, 1, 1, 2)  # 5음 음계에서 몇 칸 움직이나
TAKES = 240
HELD = 1.0  # 박. 이보다 길게 누르는 음은 코드 음으로


@dataclass(frozen=True)
class Voice:
    """장르의 메인 루프 소리와 리듬. 두 마디 = 32칸 (x 치기 · - 이어 누름)"""

    program: int
    low: int
    volume: int
    pan: int
    sample: str
    rows: tuple[str, ...]
    half: bool = False
    tone: dict[str, int] = field(default_factory=dict)  # 바라는 소리 성격 (sheet.py Part.tone과 같음)


VOICES = {
    "trap": Voice(11, 72, 94, 10, r"\bbell\b", (
        "x--x--x-----x---x--x--x---------", "x-----x-----x---x---x---x-------", "x---x---x--x----x---x---x-----x-",
        "....x---x---x---x-------x---x---", "x-x---x---x-----x-x---x-----x---"), half=True, tone={"bright": 2, "long": 4, "wide": 4, "rough": 2}),
    "kpop": Voice(81, 67, 92, 12, r"\bpluck\b", (
        "x.x..x.x..x.x...x.x..x.x..x..x.x", "x..x..x...x..x..x..x..x...x.x.x.", "..x..x..x..x..x...x..x..x.x.x...",
        "x..x.x..x..x.x..x..x.x..x......."), tone={"bright": 5, "long": 3, "wide": 5, "rough": 3}),
    "pop": Voice(81, 67, 86, 12, r"\bpluck\b", (
        "x..x..x...x.x...x..x..x.........", "x.x.x..x..x-....x.x.x..x..x.x...", "..x.x.x...x.x-....x.x.x...x---..",
        "x...x..x..x-....x...x..x..x.x-.."), tone={"bright": 3, "long": 4, "moving": 3, "wide": 3, "rough": 1}),
    "rnb": Voice(27, 64, 99, 20, "", (
        "..x.x--x----x.x.x-----..x.x-....", "x--x--x-..x.x-..x--x--------x.x.", "....x.x-x---........x.x-x-x---..")),
}


def _hits(row: str) -> list[tuple[int, int]]:
    out = []
    for i, ch in enumerate(row):
        if ch == "x":
            held = 1
            while i + held < len(row) and row[i + held] == "-":
                held += 1
            out.append((i, held))
    return out


def _tones(c: ChordSpan) -> set[int]:
    return {(c.root + i) % 12 for i in INTERVALS.get(c.quality, (0, 4, 7))}  # type: ignore[operator]


def _settled(pitch: int, chord: ChordSpan, length: float) -> int:
    """반주가 치는 코드 음과 반음으로 붙거나(maj7 코드의 근음도) 길게 누르는데 코드 밖인 음은 가까운 코드 음으로"""
    tones = _tones(chord)
    clear = {t for t in tones if not any((t - x) % 12 in (1, 11) for x in tones)}
    if pitch % 12 in clear or (length < HELD and not any((pitch - t) % 12 in (1, 11) for t in tones)):
        return pitch
    return next(p for d in range(1, 7) for p in (pitch - d, pitch + d) if p % 12 in (clear or tones))


def _rubs(pitch: int, start: float, length: float, tune: list[Note]) -> float:
    return sum(max(0.0, min(start + length, n.start + n.duration) - max(start, n.start)) for n in tune if (n.pitch - pitch) % 12 in (1, 11))


def _draft(voice: Voice, key: KeyInfo, r: Random) -> Riff:
    scale = sorted(p for p in range(voice.low, voice.low + 15) if (p - key.tonic) % 12 in SCALES[key.mode])
    first = _hits(r.choice(voice.rows))
    i = r.randrange(1, len(scale) - 1)
    line = []
    for _ in first:
        line.append(i)
        i = max(0, min(len(scale) - 1, i + r.choice(STEPS)))
    again = list(line)
    for k in range(max(1, len(line) - 2), len(line)):  # 두 번째 두 마디는 끝 두 음만 다르게
        again[k] = max(0, min(len(scale) - 1, line[k] + r.choice((-2, -1, 1, 2))))
    return [(at + 32 * n, held, scale[j]) for n, part in enumerate((line, again)) for (at, held), j in zip(first, part)]


def _score(riff: Riff, z: _Band, step: float) -> float:
    pitches = [p for _, _, p in riff]
    moved = [abs(b - a) for a, b in zip(pitches, pitches[1:])]
    size = 64 * step
    points = 0.0
    for lap in range(max(1, int(z.n * BAR // size))):
        for at, held, p in riff:
            t, length = lap * size + at * step, held * step
            q = _settled(p, z.at(t), length)
            points -= 1.0 * (q != p) + 2.0 * _rubs(q, t, length, z.tune)
            if z.tune and not any(n.start < t + .1 and n.start + n.duration > t + .1 for n in z.tune):
                points += 0.4  # 노래가 쉬는 자리
    points /= max(1, len(riff))
    width, kinds = max(pitches) - min(pitches), len(set(pitches))
    return points - 0.25 * (not 5 <= width <= 12) - 0.3 * (kinds < 3) - 0.02 * sum(m > 5 for m in moved) - 0.04 * sum(m == 0 for m in moved)


def _step(voice: Voice, tempo: float) -> float:
    return 0.125 if voice.half and tempo < SLOW else 0.25


def compose(style: str, project: Project, chords: list[ChordSpan], kinds: list[str], key: KeyInfo) -> Riff:
    voice, z = VOICES[style], _Band(project, chords, kinds)
    drafts = [_draft(voice, key, Random(f"{project.id}:riff:{style}:{k}")) for k in range(TAKES)]
    return max(drafts, key=lambda d: _score(d, z, _step(voice, project.tempo)))


def play(style: str, riff: Riff, project: Project, chords: list[ChordSpan], kinds: list[str], new_id: str) -> Track:
    """구간마다 가락 처음부터 다시. 후렴 바로 앞 반 마디는 밴드와 같이 멈춘다."""
    voice, z = VOICES[style], _Band(project, chords, kinds)
    step = _step(voice, project.tempo)
    bars = round(64 * step / BAR)  # 가락 한 바퀴의 마디
    r = Random(f"{project.id}:riff")
    notes = []
    for b in range(z.n):
        for at, held, p in riff:
            if int(at * step // BAR) != z.into[b] % bars:
                continue
            inside, length = at * step % BAR, held * step * .92
            if z.stop(b) and inside >= BAR / 2 - .05:
                continue
            t = b * BAR + inside
            chord = z.at(t)
            p = _settled(p, chord, length)
            if _rubs(p, t, length, z.tune) >= .2:
                p = next((q for d in range(1, 6) for q in (p - d, p + d) if q % 12 in _tones(chord) and _rubs(q, t, length, z.tune) < .1), 0)
            if p:
                notes.append(_note(p, t, min(length, z.n * BAR - t), 92 * SOFT.get(kinds[b], 1.0) * (1.05 if at % 4 == 0 else .96) + r.randint(-3, 3)))
    return Track(id=new_id, name="Main Loop", program=voice.program, program_set=True, volume=voice.volume, pan=voice.pan, use="loop", notes=notes)


__all__ = ["Riff", "VOICES", "compose", "play"]
