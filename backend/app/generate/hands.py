"""두 손 건반: 메인 루프의 멜로디에 화음과 왼손을 붙여 한 사람이 치는 연주로.

"내유튜브처럼 건반이좀 재즈틱하게 밀로디코드 다치잖아" (2026-12-29). 멜로디 한 줄만 치던 앱 피아노는 "너무 별로야"였다 ([듣기130]).
사용자의 피아노 곡 여섯 개를 재생하며 읽은 모양에 맞췄다 (소리는 저장하지 않음):
- 왼손은 근음 · 5음 · 옥타브를 벌려 (라♭ 미♭ 라♭), 오른손은 3 · 7 · 9 · 11음을 붙여 짚고 맨 윗음이 멜로디 (Bm 위에 레 파# 라 미)
- 한 번에 5 ~ 7음이 울리고, 왼손은 E2 ~ D#3, 멜로디는 도5 ~ 도#6
화음을 치는 자리는 두 손으로 친 샘플팩 미디 177곡에서: 첫 박 55% · 셋째 박 16% · 넷째 박 12%.
"""

from __future__ import annotations

from random import Random

from app.generate.jpop import BAR, _Band, _near, _note
from app.harmony import ChordSpan
from app.harmony.reharm import INTERVALS
from app.models.project import Note

BASS = 40  # 왼손 근음의 자리 (여기서부터 한 옥타브). 808 · 베이스보다 한 옥타브 위
INNER = 55  # 오른손 화음의 바닥
TOP = 77  # 멜로디가 쉴 때 화음의 맨 위
HAND = 64  # 오른손 화음의 가운데. 사람 연주 161곡은 62 ~ 68에서 코드가 바뀔 때 3.5반음쯤만 움직였다. 멜로디를 따라 7 ~ 10반음씩 뛰어 "피아노가 좀어색한거같기도해" (2026-12-29)
REACH = 74  # 화음은 이 위로 올라가지 않는다
# 16칸 한 줄. x = 같이 짚기, 숫자 = 펼쳐서 (1 근음 · 5 · 8 옥타브 · 0 열째 음)
LEFT = (("x---------------",), ("x---------------", "x-------x-------"), ("x-----x---------", "x---------x-----"), ("1---5---8-------",), ("1---5---8---0---", "x---------------"),
        ("1-----5---8-----",), ("x---------x-----", "x-------------x-"))
RIGHT = (("x---------------",), ("x-------x-------", "x---------------"), ("....x-----------", "....x-------x---"), ("x-----x---------", "x---------x-----"), ("..x-------x-----", "..x-------------"),
         ("x-----------x---", "x-------x-------"))
SHAPES = ((0, 7), (0, 7, 12), (0, 7, 12), (0, 7, 15), (0, 12))
LOUD = {"left": 74, "right": 68, "grace": 64, "run": 62}
PASS = .4  # 다음 코드로 넘어가기 직전에 반음 옆의 같은 모양을 스치는 비율 (그렇게 치는 곡에서)
REST = 1.5  # 박. 멜로디가 이만큼 비면 화음을 펼쳐 올라가거나 내려온다
RING = 2.0  # 박
LONG = .75  # 박. 화음은 이보다 길게 끄는 멜로디 음만 비켜 간다
BRUSHED = .7  # 박. 코드 음 바로 위 반음이 이보다 길면 옆으로. 짧은 음까지 코드마다 옮기면 되풀이하던 멜로디가 마디마다 달라진다
MAJOR_SCALE = (0, 2, 4, 5, 7, 9, 11)
PUSHED = {4: 3, 3: 4, 6: 7, 8: 7, 10: 11, 11: 10}  # 코드 음 → 그 음이 음계에서 밀어내는 음 (근음에서 반음 수)
SOFTER = {"verse": .88, "pre": .94}
LOWEST = 33  # 이보다 낮은 왼손은 808과 뭉친다
SAME_PLACE = {0: (0,), 1: (2,), 2: (2,), 3: (3, 4, 5, 2), 4: (4, 3, 5, 2), 5: (5,), 6: (7, 6, 8), 7: (7, 6, 8), 8: (9, 7, 6), 9: (9, 7, 6), 10: (10, 11, 9), 11: (11, 10, 9)}
Under = list[tuple[int, int, int, int]]  # (칸, 누르는 칸, 음, 그때 코드의 근음)
SWEEP = .3
TOGETHER = .65  # 두 손을 같은 때 짚는 곡. 따로 치면 초당 4 ~ 6번으로 사용자 곡(1 ~ 3번)보다 바빴다


def _scale(z: _Band) -> set[int]:
    return {(c.root + i) % 12 for c in z.chords for i in INTERVALS.get(c.quality, (0, 4, 7))}  # type: ignore[operator]


def chord_scale(z: _Band, c: ChordSpan) -> set[int]:
    """이 코드 위에서 멜로디가 지나갈 음계: 곡의 일곱 음에 이 코드의 음을 넣고, 그 코드 음이 밀어낸 음(단조의 V7이면 단7음)은 뺀다"""
    weight = [0.0] * 12
    for x in z.chords:
        for i in INTERVALS.get(x.quality, (0, 4, 7)):
            weight[(x.root + i) % 12] += x.end - x.start  # type: ignore[operator]
    home = max(range(12), key=lambda k: sum(weight[(k + i) % 12] for i in MAJOR_SCALE))
    whole = {(home + i) % 12 for i in MAJOR_SCALE}
    tones = {(c.root + i) % 12 for i in INTERVALS.get(c.quality, (0, 4, 7))}  # type: ignore[operator]
    gone = {(c.root + PUSHED[i]) % 12 for i in INTERVALS.get(c.quality, (0, 4, 7)) if i in PUSHED and (c.root + i) % 12 not in whole}  # type: ignore[operator]
    return whole - gone | tones


def sung_over(p: int, t: float, length: float, z: _Band) -> int:
    """멜로디 음을 그때의 코드 위로: 음계 안의 음은 그대로 두고, 스치지 않고 머무는데 코드 음 바로 위 반음이라 부딪히는 음만 옆으로"""
    c = z.at(t)
    scale, held = chord_scale(z, c), length >= BRUSHED
    tones = {(c.root + i) % 12 for i in INTERVALS.get(c.quality, (0, 4, 7))}  # type: ignore[operator]
    fine = {pc for pc in scale if not held or (pc - 1) % 12 not in tones}
    return next((q for d in range(7) for q in (p - d, p + d) if q % 12 in fine), p)


def _longest_walk(line: list[Note]) -> int:
    """한 방향으로 한 음씩 잇달아 걸은 가장 긴 횟수"""
    best = run = was = 0
    for a, b in zip(line, line[1:]):
        move = b.pitch - a.pitch
        run = run + 1 if 1 <= abs(move) <= 2 and move * was > 0 else int(1 <= abs(move) <= 2)
        best, was = max(best, run), move
    return best


def flowing(line: list[Note], z: _Band, step: float, seed: str) -> list[Note]:
    """멜로디는 그대로 두고, 몇 군데만 음계의 한 음으로 잇는다: 크게 뛰는 사이나, 두 마디가 끝나고 다시 들어가기 직전.
    화음만 펼치면 "너무 코드톤만", 음계로 채우면 "너무 스케일만"이었다. "좀 듣기 편해야지 멜로디처럼" (2026-12-29):
    사람 멜로디는 두 마디를 거의 그대로 되풀이하고(78%) 한 방향으로 세 번 넘게 걷는 일이 거의 없다"""
    line = sorted(line, key=lambda n: n.start)
    out, few = list(line), Random(f"{seed}:flow").choice((0, 1, 1, 2))  # 두 마디(칸 32개)에 덧붙는 음
    spots: dict[int, list[tuple[Note, Note]]] = {}
    for a, b in zip(line, line[1:]):
        if b.start - a.start >= 3.9 * step and abs(b.pitch - a.pitch) >= 3 and not z.stop(int(a.start // BAR)):
            spots.setdefault(int(a.start // (32 * step)), []).append((a, b))
    for pairs in spots.values():
        pairs.sort(key=lambda x: Random(f"{seed}:{round(x[0].start % (32 * step), 2)}").random())  # 되풀이할 때도 같은 자리에
        put = 0
        for a, b in pairs:
            low, high = sorted((a.pitch, b.pitch))
            between = [p for p in range(low + 1, high) if p % 12 in chord_scale(z, z.at(b.start - step))]
            if put < few and between:
                p = min(between, key=lambda p: abs(p - b.pitch))
                tried = sorted([*out, _note(p, b.start - 2 * step, 1.9 * step, b.velocity * .86)], key=lambda n: n.start)
                if _longest_walk(tried) <= max(2, _longest_walk(line)):
                    out, put = tried, put + 1
    return sorted(out, key=lambda n: n.start)


def _colors(c: ChordSpan, scale: set[int]) -> list[int]:
    """오른손이 짚을 음 이름, 꼭 칠 것부터: 3음 · 7음 · 9음 · 11(단화음)이나 13(장화음) · 5음"""
    steps = set(INTERVALS.get(c.quality, (0, 4, 7)))
    minor = 3 in steps
    want = [next((i for i in (3, 4, 5, 2) if i in steps), 4), *(i for i in (10, 11, 9) if i in steps), 2, 5 if minor else 9, 7 if 7 in steps else 6]
    pcs = [(c.root + i) % 12 for i in dict.fromkeys(want) if i in steps or (c.root + i) % 12 in scale]  # type: ignore[operator]
    return [p for p in pcs if not any((p - q) % 12 in (1, 11) for q in pcs[:pcs.index(p)])]  # 앞선 음과 반음으로 붙는 색은 뺀다


def _rub(pitch: int, start: float, end: float, line: list[Note]) -> bool:
    return sum(max(0.0, min(end, n.start + n.duration) - max(start, n.start)) for n in line if (n.pitch - pitch) % 12 in (1, 11)) > .15


def _voicing(c: ChordSpan, top: int, count: int, scale: set[int], avoid: list[Note], start: float, end: float, hand: float = HAND) -> list[int]:
    """멜로디(top) 아래, 손이 있던 자리(hand) 가까이에 붙여 짚은 count음. 3음과 7음이 먼저 들어간다"""
    out: list[int] = []
    for pc in _colors(c, scale):
        near = sorted((p for p in range(INNER, min(top - 2, REACH) + 1) if p % 12 == pc), key=lambda p: abs(p - hand))
        if near and not _rub(near[0], start, end, avoid) and all(abs(near[0] - q) > 1 for q in out):
            out.append(near[0])
        if len(out) == count:
            break
    return sorted(out)


def _hits(rows: tuple[str, ...], z: _Band, step: float) -> list[tuple[float, str]]:
    """(박, 글자). 코드가 바뀌는 자리는 줄에 없어도 새로 짚는다"""
    per, out = round(BAR / step / 16), []
    for b in range(z.n):
        for half in range(per):
            row = rows[(z.into[b] * per + half) % len(rows)]
            out += [(b * BAR + (half * 16 + i) * step, ch) for i, ch in enumerate(row) if ch not in ".-"]
    first = min((t for t, _ in out), default=0.0) % BAR
    out += [(c.start, "x") for c in z.chords if c.start < z.n * BAR - .1 and not any(abs(t - c.start) < .3 or c.start <= t <= c.start + first + .05 for t, _ in out)]
    return sorted((t, ch) for t, ch in out if not (z.stop(min(z.n - 1, int(t // BAR))) and t % BAR >= BAR / 2 - .05))


def _until(t: float, z: _Band) -> float:
    """이 자리에서 누른 화음을 떼는 때: 코드가 바뀌거나 다 같이 멈출 때"""
    b = min(z.n - 1, int((t + .01) // BAR))
    return min(z.at(t + .06).end, z.n * BAR, b * BAR + BAR / 2 if z.stop(b) else z.n * BAR)


def _held(notes: list[Note]) -> list[Note]:
    """화음이 비켜야 할 음. 스쳐 가는 음계 음까지 피하면 화음의 3음 · 7음이 다 빠진다"""
    return [n for n in notes if n.duration >= LONG]


def _pedal(line: list[Note], z: _Band) -> list[Note]:
    """멜로디를 다음 음까지 울린다. 신스로 치던 미디는 음이 0.2박이라 피아노로는 뚝뚝 끊겼다"""
    out, line = [], sorted(line, key=lambda n: n.start)
    for n, after in zip(line, [*(n.start for n in line[1:]), z.n * BAR]):
        c = z.at(n.start + .06)
        rubs = (n.pitch - 1 - c.root) % 12 in INTERVALS.get(c.quality, (0, 4, 7))  # type: ignore[operator]  # 짧아서 스치게 둔 음(sung_over)까지 길게 울리면 부딪힌다
        end = max(n.start + n.duration, min(after, n.start + (BRUSHED if rubs else RING), _until(n.start, z)))
        out.append(n.model_copy(update={"duration": round(end - n.start, 4)}))
    return out


def _moved(p: int, root: int, c: ChordSpan, scale: set[int]) -> int:
    """root 위에서 치던 음 p를 코드 c의 같은 자리로 (3음은 3음, 7음은 7음). 치던 높이에서 가장 가까운 옥타브"""
    steps = set(INTERVALS.get(c.quality, (0, 4, 7)))
    here = {(c.root + i) % 12 for i in steps}  # type: ignore[operator]
    for i in SAME_PLACE[(p - root) % 12]:
        pc = (c.root + i) % 12  # type: ignore[operator]
        if i in steps or pc in scale and not {(pc + 1) % 12, (pc - 1) % 12} & here:
            break
    else:
        return min((q for q in range(p - 6, p + 7) if q % 12 in here), key=lambda q: abs(q - p))
    return p + (pc - p + 6) % 12 - 6


def _colored(used: dict[int, float], c: ChordSpan, scale: set[int], over: int, t: float, sung: list[Note]) -> dict[int, float]:
    """오른손이 겹쳐 치는 근음 · 같은 음을 빠진 7 · 9 · 11음으로. 샘플팩의 연주는 세 음짜리 화음이 많은데 사용자는 오른손에 3 · 7 · 9 · 11음을 쥔다"""
    out, right = dict(used), sorted(q for q in used if q >= INNER)

    def spare(near: float, reach: float, end: float) -> int | None:
        have = {q % 12 for q in out}
        for pc in _colors(c, scale):
            for q in sorted((q for q in range(INNER, min(over - 2, REACH + 4) + 1) if q % 12 == pc and pc not in have), key=lambda q: abs(q - near))[:1]:
                if abs(q - near) <= reach and not any(abs(q - u) == 1 for u in out) and not _rub(q, t, end, sung):
                    return q
        return None

    for q in right if len(right) > 1 else ():
        end = out.pop(q)
        doubled = q % 12 == c.root or any(u % 12 == q % 12 for u in out)
        new = spare(q, 4, end) if doubled else None
        out[q if new is None else new] = end
    if min(used, default=INNER) < INNER and right and used[right[0]] - t >= 2:  # 왼손과 같이 짚고 길게 누르는 화음은 세 음까지
        for _ in range(3 - len(right)):
            if (new := spare(sum(right) / len(right), 9, used[right[0]])) is not None:
                out[new] = used[right[0]]
    return out


def human_hands(line: list[Note], under: Under, z: _Band, step: float, seed: str) -> list[Note]:
    """사람이 두 손으로 친 미디의 화음 · 왼손(under)을 이 곡의 코드로 옮겨 멜로디 밑에. 치는 때 · 벌린 모양 · 높이는 그 사람 것 그대로"""
    if not line:
        return []
    r, scale, line = Random(f"{seed}:hands"), _scale(z), _pedal(line, z)
    bars, roll, sung = round(64 * step / BAR), r.uniform(.006, .018), _held([*line, *z.tune])
    groups: dict[float, list[tuple[int, int, int]]] = {}
    for b in range(z.n):
        for at, held, p, root in under:
            t = b * BAR + at * step % BAR
            if int(at * step // BAR) == z.into[b] % bars and not (z.stop(b) and t % BAR >= BAR / 2 - .05):
                groups.setdefault(round(t, 4), []).append((held, p, root))
    for c in z.chords:  # 그 사람은 가만히 있던 자리에서 이 곡의 코드가 바뀌면 바로 앞에 짚은 것을 새 코드로 다시
        before = [t for t in groups if t < c.start + .3]
        if before and c.start < z.n * BAR - .1 and max(before) < c.start - .3 and not z.stop(int(c.start // BAR)):
            full = [t for t in before if len(groups[t]) >= 3] or before
            groups[c.start] = groups[max(full)]
    out, times = [], sorted(groups)
    for t, after in zip(times, [*times[1:], z.n * BAR]):
        c, kind = z.at(t + .06), z.kinds[min(z.n - 1, int(t // BAR))]
        steps = {(c.root + i) % 12 for i in INTERVALS.get(c.quality, (0, 4, 7))}  # type: ignore[operator]
        over = max(INNER + 9, min((n.pitch for n in line if n.start < max(t + .2, min(after, t + 1)) and n.start + n.duration > t + .1), default=TOP + 12))  # 화음은 늘 멜로디 아래
        used: dict[int, float] = {}  # 음 → 떼는 때
        for held, p, root in sorted(groups[t], key=lambda x: x[1]):
            q = _moved(p, root, c, scale)
            q += 12 * (q < LOWEST)
            q -= 12 * max(0, -((min(REACH, over - 2) - q) // 12))  # 다른 연주에서 온 높은 화음이 멜로디를 덮지 않게
            end = min(_until(t, z), max(t + held * step, min(after, t + RING)))
            if q not in used and not any(abs(q - u) == 1 and not {q % 12, u % 12} <= steps for u in used) and not _rub(q, t, end, sung):
                used[q] = end
        used = _colored(used, c, scale, over, t, sung)
        for i, (q, end) in enumerate(sorted(used.items())):
            at = t + roll * i + r.uniform(0, .008)
            loud = LOUD["left" if q < INNER else "right"] + 5 * (t % BAR < .1) - 4 * (t % 1 > .05)
            if end - at > .08:
                out.append(_note(q, at, end - at, loud * SOFTER.get(kind, 1.0) + r.randint(-4, 4)))
    out += [n.model_copy(update={"start": round(n.start + r.uniform(0, .014), 4), "velocity": max(1, min(120, n.velocity + r.randint(-5, 7)))}) for n in line]
    return _released(out, z)


def _released(out: list[Note], z: _Band) -> list[Note]:
    """같은 건반을 다시 누르면 앞 음은 거기서 떼고, 거의 같은 때 두 번 누른 것은 멜로디 쪽 하나만"""
    kept: list[Note] = []
    last: dict[int, int] = {}
    for n in sorted(out, key=lambda n: (n.start, -n.velocity)):
        n = n.model_copy(update={"duration": round(min(n.duration, z.n * BAR - n.start), 4)})
        if (i := last.get(n.pitch)) is not None and kept[i].start + kept[i].duration > n.start - .01:
            if n.start - kept[i].start < .1:
                if n.velocity > kept[i].velocity:
                    kept[i] = n
                continue
            kept[i] = kept[i].model_copy(update={"duration": round(max(.05, n.start - kept[i].start - .01), 4)})
        last[n.pitch] = len(kept)
        kept.append(n)
    return kept


def two_hands(line: list[Note], z: _Band, step: float, seed: str) -> list[Note]:
    """옮겨 올 사람 연주가 없을 때 앱이 짚는 화음 · 왼손. line = 멜로디 (맨 윗줄). 같은 seed면 같은 연주"""
    if not line:
        return []
    r, scale, line = Random(f"{seed}:hands"), _scale(z), _pedal(line, z)
    left, right, shape = r.choice(LEFT), r.choice(RIGHT), r.choice(SHAPES)
    if r.random() < TOGETHER:
        right = left if "x" in left[0] else RIGHT[0]
    count, passing, graces, under = r.choice((3, 3, 4)), r.random() < .5, r.choice((0, .1, .2)), r.choice((.1, .25, .4))
    roll, sung = r.uniform(.012, .03), _held([*line, *z.tune])
    soft = lambda t: SOFTER.get(z.kinds[min(z.n - 1, int(t // BAR))], 1.0)  # noqa: E731
    out: list[Note] = []

    def press(pitches: list[int], t: float, end: float, loud: float, spread: float) -> None:
        for i, p in enumerate(pitches):
            at = t + i * spread + r.uniform(0, .008)
            if end - at > .08:
                out.append(_note(p, at, end - at, loud * soft(t) + r.randint(-4, 4)))

    # 스치는 코드: 다음 코드의 모양을 반음 옆에서 반 박 먼저
    slides: dict[float, tuple[ChordSpan, int]] = {}
    for a, b in zip(z.chords, z.chords[1:]) if passing else ():
        t, by = b.start - .5, r.choice((-1, 1))
        if a.root != b.root and a.end - a.start >= 2 and b.start < z.n * BAR - .1 and not z.stop(int(t // BAR)) and r.random() < PASS:
            slides[t] = (b, by)
    cut = lambda t, end: min([end, *(s for s in slides if t + .2 < s < end)])  # noqa: E731

    beats = _hits(left, z, step)
    for (t, ch), after in zip(beats, [*(t for t, _ in beats[1:]), z.n * BAR]):
        c = z.at(t + .06)
        root, fifth = _near(c.root, BASS), 6 if 6 in INTERVALS.get(c.quality, ()) else 7  # type: ignore[arg-type]
        third = next((i for i in (3, 4, 5, 2) if i in INTERVALS.get(c.quality, (0, 4, 7))), 4)
        if ch == "x":
            press([root + {7: fifth, 15: 12 + third}.get(i, i) for i in shape if i != 15 or not _rub(root + 12 + third, t, _until(t, z), sung)], t, cut(t, min(_until(t, z), after)), LOUD["left"], roll)
        else:  # 펼친 음은 코드가 바뀔 때까지 울려 둔다 (페달)
            p = root + {"1": 0, "5": fifth, "8": 12, "0": 12 + third}[ch]
            if ch == "1" or not _rub(p, t, _until(t, z), sung):
                press([p], t, cut(t, _until(t, z)), LOUD["left"] - 4 * (ch != "1"), 0)

    beats, hand = _hits(right, z, step), float(HAND)
    for (t, _), after in zip(beats, [*(t for t, _ in beats[1:]), z.n * BAR]):
        end = cut(t, min(_until(t, z), after))
        over = [n.pitch for n in line if n.start < t + .1 and n.start + n.duration > t + .1] or [n.pitch for n in line if t <= n.start < min(end, t + 1.5)]
        ps = _voicing(z.at(t + .06), min(over, default=TOP), count, scale, sung, t, end, hand)
        hand = min(HAND + 4, max(HAND - 4, sum(ps) / len(ps))) if ps else hand
        press(ps, t, end, LOUD["right"], roll * r.choice((1, 1, 1, 2.5)))

    for t, (c, by) in slides.items():
        ps = [p + by for p in [*(_near(c.root, BASS) + i for i in shape[:2]), *_voicing(c, TOP, 2, scale, [], t, t + .5)]]  # type: ignore[arg-type]
        if not any(_rub(p, t, t + .5, sung) for p in ps):
            press(ps, t, t + .46, LOUD["right"] - 4, .006)

    tune = sorted(line, key=lambda n: n.start)
    for n, after in zip(tune, [*tune[1:], None]):
        t = n.start + r.uniform(0, .014)  # 화음보다 조금 뒤에
        out.append(n.model_copy(update={"start": round(t, 4), "velocity": max(1, min(120, n.velocity + r.randint(-5, 7)))}))
        c, end = z.at(n.start + .06), n.start + n.duration
        strong = abs(n.start - round(n.start)) < .05
        if strong and n.duration >= .5 and n.start > .3 and r.random() < graces and not any(0 < n.start - m.start < .25 for m in tune):
            out.append(_note(n.pitch - 1, t - .11, .1, LOUD["grace"]))
        if r.random() < under * (1.4 if z.kinds[min(z.n - 1, int(n.start // BAR))] == "chorus" else 1) and not any(abs(m.start - n.start) < .1 for m in out[:-1]):
            tones = [p for p in range(n.pitch - 9, n.pitch - 2) if p % 12 in _colors(c, scale) and not _rub(p, n.start, end, sung)]
            if tones:
                out.append(_note(r.choice(tones), t, n.duration, LOUD["right"] + 6))
        gap = (after.start if after else z.n * BAR) - end
        if gap >= REST and int(n.start // BAR) % 2 and r.random() < SWEEP and not z.stop(int(n.start // BAR)):
            ladder = [p for p in range(67, 89) if p % 12 in _colors(c, scale)]
            size, pace = min(len(ladder), r.choice((3, 4, 5))), r.choice((.25, .25, 1 / 3))
            at = r.randrange(len(ladder) - size + 1)
            steps = ladder[at:at + size][::r.choice((1, 1, -1))]
            begin = (after.start if after else z.n * BAR) - pace * size - r.choice((0, .25))
            for i, p in enumerate(steps):
                s = begin + i * pace
                if s > end - .1 and s < c.end - .1 and not _rub(p, s, s + pace, sung):
                    out.append(_note(p, s, min(pace * 2, z.n * BAR - s), LOUD["run"] + 3 * i))

    return _released(out, z)


__all__ = ["Under", "chord_scale", "flowing", "human_hands", "sung_over", "two_hands"]
