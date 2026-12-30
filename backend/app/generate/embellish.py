"""메인 멜로디의 변주: "메인멜로디에 변주를주거나 그런부분이있어야할거같아" ([듣기147], 2026-12-30).

사람이 만든 8마디 루프 237개에서 뒤 네 마디의 멜로디를 조금 바꾼 것(반 넘게 같음) 52개는 8 · 7 · 6 · 5째 마디를 36 · 22 · 16 · 11번 바꾸고,
바꾼 음의 74%는 그 자리에서 이미 울리던 음이다.
음계 안의 음을 하나씩 새로 골랐더니 "건반 변주가 좀 안맞는거같은데?" ([듣기148]) — 길게 눌러 겹치는 피아노에서 옆 음끼리 같이 울리고(F# · E · D#),
내려오던 선율이 뛰어다녔다. → 음을 새로 짓지 않는다. 메인이 그 화음 위에서 치는 음만으로 멜로디 토막을 통째로 바꾼다. 화음과 왼손은 그대로
"""

from __future__ import annotations

from random import Random

from app.models.project import Note

BARS = 4  # 마디. 앞 네 마디는 원래대로 들려주고 다음 네 마디를 바꾼다
CHANCE = (.3, .5, .6, 1.0)  # 뒤 네 마디 가운데 그 마디를 바꿀 몫. 마디마다 바꾸는 음이 두셋뿐이라 사람보다 조금 자주
TOP, LOW = 91, 60  # 바꾼 멜로디가 나올 높이
RING = .2  # 박. 이보다 오래 같이 울리면 겹친 소리로 듣는다
FILLS = .2  # more가 이만큼이면 빈자리도 채운다 (2절부터)
GOOD = 3  # 잘 맞는 판 가운데 이만큼에서 고른다
HAND = 55  # 이 아래에서 혼자 치는 음은 왼손


def top_line(notes: list[Note]) -> list[Note]:
    """칠 때마다 맨 윗소리. 더 높은 음이 울리는 동안 밑에서 겹쳐 친 화음과 왼손은 멜로디가 아니다"""
    at: dict[int, list[Note]] = {}
    for n in notes:
        at.setdefault(round(n.start * 4), []).append(n)
    out = []
    for _, hit in sorted(at.items()):
        top = max(hit, key=lambda n: n.pitch)
        under = any(m.pitch > top.pitch + 2 and m.start < top.start - .05 and m.start + m.duration > top.start + .2 for m in notes)
        if not under or len(hit) == 1 and top.pitch >= HAND:
            out.append(top)
    return out


def varied(notes: list[Note], layers: list[Note], others: list[Note], start: float, end: float, bpb: float, r: Random, more: float = 0.0) -> list[Note]:
    """start~end박에서 네 마디씩 되풀이되는 둘째 · 넷째 묶음의 멜로디를 바꾼다. layers = 같은 루프의 다른 층(화음 · 낮은 음), others = 밴드의 음. more만큼 더 많은 마디를."""
    out = list(notes)
    a = start + BARS * bpb
    while a + BARS * bpb <= end + .1:
        inside = lambda n, b: a + b * bpb - .05 <= n.start < a + (b + 1) * bpb - .05  # noqa: B023, E731
        tune = top_line([n for n in out if a - .05 <= n.start < a + BARS * bpb - .05])
        done = 0
        for b in sorted(range(BARS), reverse=True):  # 끝 마디부터. 바꿀 수 없는 마디면 그 앞 마디라도
            if r.random() < CHANCE[b] + more or not done:
                part = [n for n in tune if inside(n, b)]
                if new := _turned(part, out, layers, others, r):
                    gone = {id(n) for n in part}
                    out = [*(n for n in out if id(n) not in gone), *new]
                    done += 1
        if more >= FILLS:
            out = _filled(out, layers, others, a, a + BARS * bpb, r)
        a += 2 * BARS * bpb
    return sorted(out, key=lambda n: (n.start, n.pitch))


def _filled(notes: list[Note], layers: list[Note], others: list[Note], a: float, z: float, r: Random) -> list[Note]:
    """멜로디가 한 박 반 넘게 머무는 자리 둘까지, 다음 음 반 박 앞에 그때 울리는 화음의 음을 하나 (사람도 바꾼 마디의 넷 중 하나에 음을 더했다)"""
    tune = top_line([n for n in notes if a - .05 <= n.start < z - .05])
    gaps = [(x, y) for x, y in zip(tune, tune[1:]) if 1.45 <= y.start - x.start <= 2.6]
    added: list[Note] = []
    for x, y in r.sample(gaps, len(gaps)):
        new = x.model_copy(update={"start": round(y.start - .5, 4), "duration": .5, "velocity": max(1, round(x.velocity * .85))})
        ring = [m for m in [*notes, *layers] if _overlap(m, new) > RING]
        near = [m.pitch for m in [*ring, *(m for m in others if _overlap(m, new) > RING)]]
        ways = [p for p in range(LOW, TOP + 1) if p % 12 in {m.pitch % 12 for m in ring} and not any(abs(p - q) in (0, 1, 2, 11, 13) for q in near)
                and max(abs(p - x.pitch), abs(p - y.pitch)) <= 9 and p >= min(x.pitch, y.pitch) - 2]
        if ways and len(added) < 2:
            added.append(new.model_copy(update={"pitch": min(ways, key=lambda p: abs(2 * p - x.pitch - y.pitch))}))
    return [*notes, *added]


def _overlap(a: Note, b: Note) -> float:
    return min(a.start + a.duration, b.start + b.duration) - max(a.start, b.start)


def _shapes(ps: list[int]) -> list[list[int]]:
    """같은 음들로 만드는 다른 모양"""
    n, half = len(ps), len(ps) // 2
    out = [ps[::-1], [ps[-1], *ps[:-1]], [*ps[1:], ps[0]]]  # 거꾸로 · 하나씩 밀기
    out += [[*ps[:k], *(p + 12 for p in ps[k:])] for k in {half, n - 1}]  # 뒤쪽이 한 옥타브 위에서 답하기
    out += [[*ps[:-1], p] for p in {*ps[:-1], *(p + 12 for p in ps[:-1])}]  # 끝음만 앞에서 친 음으로
    out += [[*ps[: n - 2], ps[-1], ps[-2]]]
    return out


def _turned(part: list[Note], notes: list[Note], layers: list[Note], others: list[Note], r: Random) -> list[Note] | None:
    """한 마디의 멜로디 토막을 바꾼 것. 어울리는 모양이 없으면 None"""
    if len(part) < 2:
        return None
    mine = {id(n) for n in part}
    rest = [*(n for n in notes if id(n) not in mine), *layers]
    heard = [{m.pitch % 12 for m in [*rest, *part] if _overlap(m, n) > RING} for n in part]  # 그 자리에서 메인이 내는 음
    before = max((n for n in top_line(notes) if n.start < part[0].start - .05), key=lambda n: n.start, default=None)

    def rub(ps: list[int]) -> tuple[int, int]:
        """반음 · 온음으로 같이 울리는 짝의 수"""
        new = [n.model_copy(update={"pitch": p}) for n, p in zip(part, ps)]
        near = [abs(x.pitch - m.pitch) for i, x in enumerate(new) for m in [*rest, *others, *new[i + 1:]] if _overlap(x, m) > RING]
        return sum(d in (1, 11, 13) for d in near), sum(d == 2 for d in near)

    def leaps(ps: list[int]) -> tuple[int, int]:
        line = [*([before.pitch] if before else []), *ps]
        steps = [abs(b - a) for a, b in zip(line, line[1:])]
        return max(steps, default=0), sum(d in (6, 10, 11) for d in steps)

    old = [n.pitch for n in part]
    half, whole = rub(old)
    wide, odd = leaps(old)
    fits: dict[tuple[int, ...], float] = {}
    for ps in _shapes(old):
        changed = sum(a != b for a, b in zip(ps, old))
        if not changed or not all(p == q or LOW <= p <= max(TOP, *old) and p % 12 in ok for p, q, ok in zip(ps, old, heard)):
            continue
        under = [max((m.pitch for m in rest if abs(m.start - n.start) < .1), default=0) for n in part]
        h, w = rub(ps)
        far, strange = leaps(ps)
        if h > half or strange > odd or far > max(12, wide) or any(p <= u and p != q for p, q, u in zip(ps, old, under)):
            continue
        fits[tuple(ps)] = 2 * max(0, w - whole) + max(0, far - max(7, wide)) / 3 + (changed < 2) + r.random()
    if not fits:
        return None
    best = r.choice(sorted(fits, key=fits.__getitem__)[:GOOD])
    return [n.model_copy(update={"pitch": p}) for n, p in zip(part, best)]


__all__ = ["top_line", "varied"]
