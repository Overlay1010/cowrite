"""메인 루프: 곡의 얼굴이 되어 도는 짧은 가락 (올린 것이 메인 루프가 아닐 때 앱이 짓는다).

"저건 보컬라인인거같고 힙합이나 어떤 노래든 메인 루프같은게 있잖아?" (2026-12-24) — 벨 · 플럭이 코드 음을 차례로 짚기만 해서 기억할 가락이 없었다.
- 두 마디 리듬 하나(장르마다 적어 둔 것 중)에 5음 음계로 가락을 붙여 네 마디로 만든다: 두 마디 + 끝만 다른 두 마디
- 후보를 여러 개 지어 벌스에서 고른다: 코드에 덜 부딪히고, 좁은 폭에서 움직이고, 노래가 쉬는 자리에서 더 많이 치는 것
- 분위기를 말하면 리듬 줄을 조금씩 고친 후보를 지어, 그 분위기의 곡이 치는 모양(치는 수 · 길이 · 엇박 · 같은 음 · 빈 곳)에 가까운 것을 고른다 (moods.py)
- 고른 가락(칸 · 길이 · 음)은 곡에 적어 두고(BandPlan.riff) 구간마다 같은 가락을 친다. 코드가 바뀌면 부딪히는 음만 가까운 코드 음으로
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from random import Random

from app.generate import moods as feel
from app.generate.jpop import BAR, _Band, _note
from app.generate.sheet import SLOW, SOFT
from app.harmony.analyze import KeyInfo
from app.harmony.reharm import INTERVALS
from app.harmony import ChordSpan
from app.models.project import Note, Project, Track

Riff = list[tuple[int, int, int]]  # (네 마디 안 16분 칸, 누르는 칸, 음)
SCALES = {"major": (0, 2, 4, 7, 9), "minor": (0, 3, 5, 7, 10)}
# "어두운게 아닌거같은데 너무 밝게 느껴져" ([듣기103]): 5음 음계에는 반음이 없어 어둡게 들릴 수가 없었다. 사람이 만든 단조 루프는 움직임의 15 ~ 25%가 반음
# 높이는 그대로 둔다: "높고 낮음은 상관없는데", 실제 곡도 어두운 곡이 더 낮지 않다
DARK, DARK_STEPS = (0, 2, 3, 5, 7, 8, 10), .25  # 자연단음계 · 바라는 반음 비율
STEPS = (-2, -1, -1, -1, 0, 1, 1, 1, 2)  # 5음 음계에서 몇 칸 움직이나
TAKES = 240
MOODY_TAKES = 1200
ALSO = .3  # 분위기를 말했을 때 아래 음을 더하는 기본 비율. 사람 루프의 가운데값은 한 번에 1.85음
SPREAD = .8  # 사람 곡의 표준편차의 몇 배까지 그 분위기의 가운데에서 벗어나나
LOWEST = 62  # 음역의 바닥 (겹음의 아랫음은 더 내려갈 수 있다). 이보다 낮으면 건반 · 베이스와 높이가 겹친다 ("음역대가 베이스건반 다 비슷한거같은데")
HELD = 1.0  # 박. 이보다 길게 누르는 음은 코드 음으로
LOCK = 3.0  # 점. 밴드가 치지 않는 자리에서 혼자 치는 음의 비율마다 깎는다 (K-POP · 팝)
BRUSH = .5  # 박. 어두운 가락은 이만큼 짧은 음이면 코드 음과 반음으로 스쳐도 둔다


@dataclass(frozen=True)
class Voice:
    """장르의 메인 루프 소리와 리듬. 두 마디 = 32칸 (x 치기 · - 이어 누름)"""

    program: int
    low: int
    volume: int
    pan: int
    sample: str  # program 말고 닮아야 할 소리 (sheet.py Part.sample과 같음)
    rows: tuple[str, ...]
    half: bool = False
    tone: dict[str, int] = field(default_factory=dict)  # 바라는 소리 성격 (sheet.py Part.tone과 같음)


VOICES = {
    "trap": Voice(11, 72, 94, 10, "", (
        "x--x--x-----x---x--x--x---------", "x-----x-----x---x---x---x-------", "x---x---x--x----x---x---x-----x-",
        "....x---x---x---x-------x---x---", "x-x---x---x-----x-x---x-----x---"), half=True, tone={"bright": 2, "long": 4, "wide": 4, "rough": 2}),
    "kpop": Voice(81, 67, 92, 12, "pluck", (
        "x.x..x.x..x.x...x.x..x.x..x..x.x", "x..x..x...x..x..x..x..x...x.x.x.", "..x..x..x..x..x...x..x..x.x.x...",
        "x..x.x..x..x.x..x..x.x..x......."), tone={"bright": 5, "long": 3, "wide": 5, "rough": 3}),
    "pop": Voice(81, 67, 86, 12, "pluck", (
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


def _dark(riff: Riff) -> bool:
    """어두운 음계로 지은 가락인가: 윗가락에 반음으로 붙은 두 음이 있다 (5음 음계에는 없다)"""
    top = {max(p for a, _, p in riff if a == at) % 12 for at, _, _ in riff}
    return any((p + 1) % 12 in top for p in top)


def _settled(pitch: int, chord: ChordSpan, length: float, dark: bool = False) -> int:
    """dark: 짧은 음은 코드 음과 반음으로 스쳐도 둔다. 반주가 치는 코드 음과 반음으로 붙거나(maj7 코드의 근음도) 길게 누르는데 코드 밖인 음은 가까운 코드 음으로"""
    tones = _tones(chord)
    clear = {t for t in tones if not any((t - x) % 12 in (1, 11) for x in tones)}
    if pitch % 12 in clear or (dark and length <= BRUSH) or (length < HELD and not any((pitch - t) % 12 in (1, 11) for t in tones)):
        return pitch
    return next(p for d in range(1, 7) for p in (pitch - d, pitch + d) if p % 12 in (clear or tones))


def _rubs(pitch: int, start: float, length: float, tune: list[Note]) -> float:
    return sum(max(0.0, min(start + length, n.start + n.duration) - max(start, n.start)) for n in tune if (n.pitch - pitch) % 12 in (1, 11))


def _shape(line: Riff) -> dict[str, float]:
    """두 마디(32칸) 가락의 모양. 재는 법은 사람 곡을 잴 때와 같다 (scripts/build_moods.py)"""
    held = sorted(h for _, h, _ in line)
    return {"hits": len(line) / 2, "length": held[len(held) // 2] / 4, "off": sum(at % 4 != 0 for at, _, _ in line) / len(line),
            "same": sum(a[2] == b[2] for a, b in zip(line, line[1:])) / max(1, len(line) - 1), "gap": 1 - sum(held) / 32}


def _goal(voice: Voice, moods: list[str]) -> dict[str, float]:
    """그 장르의 리듬 줄들에서 분위기만큼 옮긴 모양"""
    usual = [_shape([(at, held, 0) for at, held in _hits(row)]) for row in voice.rows]
    usual_same = .2  # 사람 곡의 가운데값 (줄에는 음이 없다)
    return {k: (usual_same if k == "same" else sum(u[k] for u in usual) / len(usual)) + feel.lean(moods, k) for k in feel.SHAPE}


def _reshaped(row: str, goal: dict[str, float], r: Random) -> list[tuple[int, int]]:
    """리듬 줄을 몇 군데 고친다: 치는 자리를 더하거나 빼고, 음을 다음 음까지 잇거나 짧게 끊는다"""
    at = {i for i, _ in _hits(row)}
    for _ in range(r.randrange(7)):
        at ^= {r.randrange(0, 32, r.choice((1, 2, 2, 4)))}
    spots = sorted(at) if len(at) >= 4 else [i for i, _ in _hits(row)]
    full = r.random()  # 이 후보가 음을 얼마나 이어 치나
    out = []
    for a, b in zip(spots, [*spots[1:], 32]):
        out.append((a, b - a if r.random() < full else min(b - a, r.choice((1, 2, 2, 3)))))
    return out


@dataclass(frozen=True)
class Shape:
    """곡마다 정하는 가락의 생김새. 후보마다 정하면 점수가 늘 비슷한 것을 골라 곡이 다 같은 높이에서 같은 모양으로 오르내렸다 ("멜로디랑 음 리듬도 달라져야지", 2026-12-28)"""

    form: str  # tail 두 마디 + 끝만 다른 두 마디 · answer 다른 두 마디로 답하기 · climb 같은 모양을 옮겨서 · bar 한 마디를 되풀이하다 끝에서 풀기
    leap: float  # 멀리 뛰는 비율
    shift: int  # 반음. 악기 자리에서 위 · 아래로


def _shape_of(r: Random) -> Shape:
    return Shape(r.choices(("tail", "answer", "climb", "bar"), (3, 3, 2, 2))[0], r.choice((0, .15, .3, .5)), r.choice((-7, -4, 0, 0, 3)))


def _walk(count: int, size: int, same: float, leap: float, r: Random) -> list[int]:
    i, line = r.randrange(1, size - 1), []
    for _ in range(count):
        line.append(i)
        if r.random() >= same:
            step = r.choice((-4, -3, 3, 4)) if r.random() < leap else r.choice([s for s in STEPS if s])
            i = max(0, min(size - 1, i + (step if 0 <= i + step < size else -step)))
    return line


def _moody(voice: Voice, key: KeyInfo, goal: dict[str, float], r: Random, dark: bool, shape: Shape) -> Riff:
    tonic = key.tonic - 3 * (dark and key.mode == "major")  # 장조 곡의 어두운 루프는 나란한 단조로
    scale = sorted(p for p in range(voice.low, voice.low + 15) if (p - tonic) % 12 in (DARK if dark else SCALES[key.mode]))
    inside = lambda i: max(0, min(len(scale) - 1, i))  # noqa: E731
    first = _reshaped(r.choice(voice.rows), goal, r)
    if shape.form == "bar" and any(at < 16 for at, _ in first):  # 둘째 마디도 첫 마디의 리듬으로
        first = [(at + 16 * n, min(held, 16 - at)) for n in (0, 1) for at, held in first if at < 16]
    line = _walk(len(first), len(scale), goal["same"], shape.leap, r)
    if shape.form == "bar":
        half = len(first) // 2
        line = line[:half] * 2
        line[-1] = inside(line[-1] + r.choice((-2, -1, 1, 2)))
    second, again = first, list(line)
    if shape.form == "answer":
        second = _reshaped(r.choice(voice.rows), goal, r)
        again = _walk(len(second), len(scale), goal["same"], shape.leap, r)
    elif shape.form == "climb":
        up = r.choice((-2, -1, 1, 2))
        again = [inside(j + up) for j in line]
    else:
        for k in range(max(1, len(line) - 2), len(line)):
            again[k] = inside(line[k] + r.choice((-2, -1, 1, 2)))
    return [(at + 32 * n, held, scale[j]) for n, (spots, part) in enumerate(((first, line), (second, again))) for (at, held), j in zip(spots, part)]


def _off_goal(riff: Riff, goal: dict[str, float]) -> float:
    now = _shape([x for x in riff if x[0] < 32])
    return sum(((now[k] - goal[k]) / feel.WIDTH[k]) ** 2 for k in feel.SHAPE) / len(feel.SHAPE)


def _score(riff: Riff, z: _Band, step: float) -> float:
    pitches = [p for _, _, p in riff]
    moved = [abs(b - a) for a, b in zip(pitches, pitches[1:])]
    size = 64 * step
    points, dark, heard = 0.0, _dark(riff), []
    for lap in range(max(1, int(z.n * BAR // size))):
        for at, held, p in riff:
            t, length = lap * size + at * step, held * step
            q = _settled(p, z.at(t), length, dark)
            heard.append(q)
            points -= 1.0 * (q != p) + 2.0 * _rubs(q, t, length, z.tune)
            if z.tune and not any(n.start < t + .1 and n.start + n.duration > t + .1 for n in z.tune):
                points += 0.4  # 노래가 쉬는 자리
    points /= max(1, len(riff))
    if dark:
        turns = [abs(b - a) for a, b in zip(heard, heard[1:]) if a != b]
        points += min(DARK_STEPS, sum(m == 1 for m in turns) / max(1, len(turns))) / DARK_STEPS
    width, kinds = max(pitches) - min(pitches), len(set(pitches))
    return points - 0.25 * (not 5 <= width <= 12) - 0.3 * (kinds < 3) - 0.02 * sum(m > 5 for m in moved) - 0.04 * sum(m == 0 for m in moved)


def _step(voice: Voice, tempo: float) -> float:
    return 0.125 if voice.half and tempo < SLOW else 0.25


def compose(style: str, project: Project, chords: list[ChordSpan], kinds: list[str], key: KeyInfo, moods: list[str] | None = None,
            low: int | None = None, beats: set[float] | None = None) -> Riff:
    """그 장르의 모양으로, moods를 주면 그 분위기만큼 옮겨서. low: 고른 악기의 자리. beats: 밴드가 치는 자리(네 마디 안의 박), 주면 거기에 맞물리게"""
    voice, z = VOICES[style], _Band(project, chords, kinds)
    step = _step(voice, project.tempo)
    said, moods = bool(moods), moods or []
    dark = "어두움" in moods
    seed = f"{project.id}:{project.version}:riff:{style}:{'·'.join(moods)}"
    own = Random(f"{seed}:shape")
    shape = _shape_of(own)
    voice = replace(voice, low=max(LOWEST, (low or voice.low) + shape.shift + max(-5, min(5, round(feel.lean(moods, "height"))))))
    goal = {k: max(0.0, v + own.uniform(-1, 1) * SPREAD * feel.WIDTH[k]) for k, v in _goal(voice, moods).items()}  # 곡마다 촘촘하거나 성기게
    drafts = [_moody(voice, key, goal, Random(f"{seed}:{k}"), dark, shape) for k in range(MOODY_TAKES)]
    alone = lambda d: LOCK * sum(at * step not in beats for at, _, _ in d) / len(d) if beats else 0.0  # noqa: E731
    near = sorted(drafts, key=lambda d: _off_goal(d, goal) + alone(d))[:TAKES]  # 모양이 가까운 것들 가운데 곡에 맞는 것
    best = max(near, key=lambda d: _score(d, z, step) - _off_goal(d, goal) - alone(d))
    if not said:
        return best
    r, share = Random(seed), feel.lean(moods, "voices") + ALSO  # 센박부터 아래 음을 하나 더 (밝은 곡은 화음으로, 어두운 곡은 한 줄로)
    return sorted(best + [(at, held, p - r.choice((3, 4, 5, 7))) for at, held, p in best if r.random() < share * (1.3 if at % 4 == 0 else .7)])


def play(style: str, riff: Riff, project: Project, chords: list[ChordSpan], kinds: list[str], new_id: str) -> Track:
    """구간마다 가락 처음부터 다시. 후렴 바로 앞 반 마디는 밴드와 같이 멈춘다."""
    voice, z = VOICES[style], _Band(project, chords, kinds)
    step = _step(voice, project.tempo)
    bars = round(64 * step / BAR)  # 가락 한 바퀴의 마디
    r, dark = Random(f"{project.id}:riff"), _dark(riff)
    notes: list[Note] = []
    for b in range(z.n):
        for at, held, p in riff:
            if int(at * step // BAR) != z.into[b] % bars:
                continue
            inside, length = at * step % BAR, held * step * .92
            if z.stop(b) and inside >= BAR / 2 - .05:
                continue
            t = b * BAR + inside
            chord = z.at(t)
            p = _settled(p, chord, length, dark)
            if _rubs(p, t, length, z.tune) >= .2:
                p = next((q for d in range(1, 6) for q in (p - d, p + d) if q % 12 in _tones(chord) and _rubs(q, t, length, z.tune) < .1), 0)
            if p and not (notes and notes[-1].start == round(t, 4) and notes[-1].pitch == p):  # 두 음이 같은 코드 음으로 모이면 하나만
                notes.append(_note(p, t, min(length, z.n * BAR - t), 92 * SOFT.get(kinds[b], 1.0) * (1.05 if at % 4 == 0 else .96) + r.randint(-3, 3)))
    return Track(id=new_id, name="Main Loop", program=voice.program, program_set=True, volume=voice.volume, pan=voice.pan, use="loop", notes=notes)


__all__ = ["Riff", "VOICES", "compose", "play"]
