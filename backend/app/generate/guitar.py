"""통기타 한 대를 치는 손: 줄 여섯 개를 카포와 개방현으로 짚고, 오른손으로 훑거나 뜯는다. 표는 sheet.py의 guitar 파트.

코드 음을 아래부터 쌓아 훑기만 하면 건반을 기타 소리로 친 것이었다 — "통기타연주법도따로있는데 그걸 미디로구현할수있나??" (2026-12-30).
- 왼손: 코드마다 가장 낮은 프렛의 코드 음을 줄마다 잡으면 사람이 짚는 개방 코드가 된다 (G 320003 · C x32010 · Am x02210). 카포는 이 곡의 코드에서 개방현이 가장 많이 울리는 자리
- 오른손 글자: B 굵은 줄 위주로 내려치기 · D 내려치기 · U 가는 세 줄만 올려치기 · # 손으로 막아 척 / T 엄지로 근음 줄 · t 엄지로 다른 굵은 줄 · 1 2 3 가는 줄부터 센 줄 · P 엄지와 1번 줄을 같이 · h 해머링
- 줄은 다시 치거나 막거나 코드가 바뀔 때까지 울린다
"""

from __future__ import annotations

from random import Random

from app.generate.jpop import _note
from app.harmony import ChordSpan
from app.harmony.reharm import INTERVALS
from app.models.project import Note

OPEN = (40, 45, 50, 55, 59, 64)
REACH = 4  # 카포에서 이 프렛까지만 짚는다
CAPOS = 4  # 파트의 low(카포를 끼울 수 있는 첫 프렛)부터 네 자리 가운데 고른다
QUIETEST = 34  # 이보다 여리면 화면이 막은 소리로 친다 (instruments.ts MUTED_AT)
CHUCK = 20
DOWN, UP = .011, .007  # 초. 줄 하나를 지나는 시간
STRUMS = "BDU#"
PICKS = (  # 네 박에 엄지가 굵은 줄을 오가는 것(트래비스)부터 차례로 펼치는 것까지
    ("P---t-2-T-3-t-1-", "T---t-2-T-h-t-1-"), ("T-3-2-1-2-3-2-3-", "T-3-2-1-t-h-1-2-"), ("P---3-2-t---3-2-", "P---3-2-t-h-1-2-"),
    ("T-3-2-1-t-3-2-1-", "T-h-2-1-t-3-2-1-"), ("P-3-2-3-t-3-2-3-", "P-3-2-3-t-3-1-2-"), ("T---3-2-1---2-3-", "T---h-1-2---3-2-"))
Grip = tuple[int | None, ...]  # 굵은 줄부터 음 높이, 안 치는 줄은 None


def grip(c: ChordSpan, capo: int) -> Grip:
    steps = INTERVALS.get(c.quality, (0, 4, 7))
    tones = {(c.root + i) % 12 for i in steps}  # type: ignore[operator]
    tight = {(c.root + i) % 12 for i in steps if (i + 1) % 12 in steps}  # type: ignore[operator]  # 근음 밑의 maj7 · 단3음 밑의 9음: 굵은 줄에서 짚으면 탁해서 가는 두 줄에만
    fret = lambda s, pc: (pc - OPEN[s] - capo) % 12  # noqa: E731
    bass = next(s for s in range(3) if fret(s, c.root) <= REACH)
    out: list[int | None] = [None] * bass + [OPEN[bass] + capo + fret(bass, c.root)]
    for s in range(bass + 1, 6):
        own = [p for f in range(REACH + 1) if (p := OPEN[s] + capo + f) % 12 in (tones if s > 3 else tones - tight) and p not in out]
        out.append(own[0] if own else None)
    color = next(((c.root + i) % 12 for i in (3, 4, 2, 5) if i in steps), None)  # type: ignore[operator]  # 장 · 단을 가르는 음은 꼭 있어야 한다
    if color is not None and all(p is None or p % 12 != color for p in out):
        s = next((s for s in range(5, bass, -1) if fret(s, color) <= REACH), None)
        if s is not None:
            out[s] = OPEN[s] + capo + fret(s, color)
    if out[bass] != OPEN[bass] + capo and out[bass + 1] == OPEN[bass + 1] + capo and out[bass + 1] % 12 == color:  # type: ignore[operator]  # 근음 바로 위에서 3음이 열려 있으면(F · Bm) 사람은 검지로 다 누른다
        return grip(c, capo + fret(bass, c.root))
    return tuple(out)


def _ease(g: Grip, capo: int) -> float:
    """개방현이 많고 손가락 넷으로 짚을 수 있을수록 크다"""
    frets = [p - o - capo for p, o in zip(g, OPEN) if p is not None]
    return frets.count(0) - .5 * frets.count(REACH) - (2 if sum(f > 0 for f in frets) > 4 else 0)


def _capo(chords: list[ChordSpan], first: int, r: Random) -> int:
    score = {k: sum(_ease(grip(c, k), k) for c in chords) / len(chords) for k in range(first, first + CAPOS)}
    best = max(score.values())
    return r.choice([k for k, s in score.items() if s > best - .4])


def play(cells: list[tuple[float, str, float]], chords: list[ChordSpan], first: int, velocity: int, tempo: float, end: float, key: set[int], r: Random) -> list[Note]:
    """cells: (박, 글자, 구간의 세기). key: 해머링으로 지나가도 되는 음 이름"""
    chords = [c for c in chords if c.root is not None]
    if not chords or not cells:
        return []
    capo, second = _capo(chords, first, r), tempo / 60  # second = 1초는 몇 박
    at = lambda t: next((c for c in reversed(chords) if c.start <= t + .06), chords[0])  # noqa: E731
    cells = sorted(cells)
    for c in chords:  # 치지 않는 자리에서 코드가 바뀌면 새로 짚고 한 번 친다
        if c.start > cells[0][0] and all(abs(c.start - t) > .3 for t, *_ in cells):
            _, ch, soft = next(x for x in reversed(cells) if x[0] < c.start)
            cells = sorted([*cells, (c.start, "D" if ch in STRUMS else "T", soft)])
    hits: list[tuple[int, float, int, float]] = []  # (줄, 박, 음, 세기)
    stops = [c.start for c in chords] + [end]
    notes = []
    for t, ch, soft in cells:
        g = grip(at(t), capo)
        ringing = [s for s, p in enumerate(g) if p is not None]
        low, other = ringing[0], next((s for s in (2, 3, 1) if s in ringing[1:]), ringing[0])
        hit = lambda s, late=0.0, k=1.0: hits.append((s, max(0.0, t + late * second), g[s], max(QUIETEST, velocity * soft * k + r.randint(-4, 4))))  # type: ignore[arg-type]  # noqa: B023, E731
        if ch in STRUMS:
            strings = ringing[:4] if ch == "B" else ringing[:2:-1][:3] if ch == "U" else ringing
            pace = (UP if ch == "U" else DOWN) * r.uniform(.8, 1.25) * (2 if soft < .85 and ch != "U" else 1)  # 조용한 구간은 천천히 훑는다
            if ch == "#":
                stops.append(t)
                notes += [_note(g[s], t + i * UP * second, .1, CHUCK) for i, s in enumerate(ringing[-4:])]  # type: ignore[arg-type]
                continue
            for i, s in enumerate(strings):
                hit(s, i * pace, .66 if ch == "U" else 1 - .03 * i if ch == "B" else .9 + .02 * i)
            continue
        wait = r.uniform(0, .012)  # 손가락은 엄지보다 조금 늦다
        if ch in "TP":
            hit(low, 0, 1.0)
        if ch == "t":
            hit(other, 0, .86)
        if ch == "P" and ringing[-1] != low:
            hit(ringing[-1], wait, .95)
        if ch in "123" and 6 - int(ch) in ringing:
            hit(6 - int(ch), wait, {"1": .95, "2": .85, "3": .8}[ch])
        if ch == "h":
            s, before = next(((s, q) for s in (4, 3, 2) if (p := g[s]) is not None and s != low for q in (p - 2, p - 1) if q >= OPEN[s] + capo and q % 12 in key), (None, 0))
            if s is None:
                hit(4 if 4 in ringing else ringing[-1], wait, .85)
            else:
                hits.append((s, t, before, max(QUIETEST, velocity * soft * .85)))
                hits.append((s, t + .09 * second, g[s], max(QUIETEST, velocity * soft * .68)))  # type: ignore[arg-type]
    hits.sort(key=lambda h: h[1])
    for i, (s, t, p, v) in enumerate(hits):
        stop = min([x for x in stops if x > t + .1] + [next((h[1] for h in hits[i + 1:] if h[0] == s or h[2] == p), end)], default=end)
        notes.append(_note(p, t, max(.05, stop - t - .01), v))
    return notes


def strummed(row: str) -> str:
    """건반이 화음을 찍던 줄(chord의 x o g)을 같은 자리의 스트럼으로: 박에서는 내려치고 사이에서는 올려친다"""
    return "".join(ch if ch in ".-" else "B" if i % 8 == 0 else "D" if i % 4 == 0 else "U" for i, ch in enumerate(row))


__all__ = ["PICKS", "grip", "play", "strummed"]
