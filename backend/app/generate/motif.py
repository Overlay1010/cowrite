"""올린 멜로디에 이어지는 프리 · 후렴 멜로디: 벌스에서 두 마디를 따와 되풀이한다.

통계로 새로 지은 멜로디는 벌스와 상관이 없고 마디마다 음이 달라 귀에 남지 않았다 ("일단 멜로디가 다별로야", 2026-12-29).
- 후렴: 따온 두 마디 A를 높여 A A' A B — 끝만 바꾼 A', 다른 두 마디로 맺는 B
- 프리: 따온 한 마디를 음계로 한 칸씩 올려 후렴으로 밀어 올린다
- 리듬과 모양은 올린 멜로디 그대로, 음만 음계를 따라 옮기고 센박 · 긴 음은 그때의 코드 음으로
"""

from __future__ import annotations

from random import Random
from statistics import median

from app.generate.check import SCALES
from app.harmony import ChordSpan
from app.harmony.analyze import KeyInfo
from app.harmony.reharm import INTERVALS
from app.models.project import Note

LONG = 1.0  # 박. 이보다 길면 코드 음으로
REACH = 2  # 반음. 코드 음으로 옮겨도 모양이 남는 거리


def _tones(c: ChordSpan) -> set[int]:
    return {(c.root + i) % 12 for i in INTERVALS.get(c.quality, (0, 4, 7))}  # type: ignore[operator]


def _moved(pitch: int, steps: int, scale: list[int]) -> int:
    """음계로 steps칸. 음계 밖의 음은 가까운 음계 음으로"""
    at = min(range(len(scale)), key=lambda i: abs(scale[i] - pitch))
    return scale[max(0, min(len(scale) - 1, at + steps))]


def _phrases(verse: list[Note], length: float, least: int) -> list[list[Note]]:
    """verse를 length박씩 끊은 토막 (시작은 0박부터). 음이 least개보다 적거나 한 음뿐인 것은 뺀다"""
    end, out, at = max(n.start for n in verse), [], 0.0
    while at <= end:
        part = [n.model_copy(update={"start": n.start - at, "duration": min(n.duration, at + length - n.start)}) for n in verse if at - .05 <= n.start < at + length - .05]
        if len(part) >= least and len({n.pitch for n in part}) >= 2:
            out.append(part)
        at += length
    return out


def follow_up(verse: list[Note], kind: str, start: float, end: float, chords: list[ChordSpan], key: KeyInfo, window: tuple[int, int], beats: int, r: Random) -> list[Note]:
    """verse에서 따온 pre · chorus의 멜로디 [start, end). 따올 토막이 없으면 빈 list"""
    size = beats * (1 if kind == "pre" else 2)
    parts = _phrases(verse, size, 2 if kind == "pre" else 3)
    if not parts:
        return []
    scale = [p for p in range(24, 109) if (p - key.tonic) % 12 in SCALES[key.mode]]
    a = r.choice(parts)
    b = r.choice([p for p in parts if p is not a] or [a])
    goal = sum(window) / 2 + (-3 if kind == "pre" else r.choice((0, 2)))
    lift = lambda part, to: min(range(-9, 15), key=lambda s: abs(median(_moved(n.pitch, s, scale) for n in part) - to))  # noqa: E731
    base, count = lift(a, goal), round((end - start) / size)
    out: list[Note] = []
    for i in range(count):
        last = i == count - 1
        if kind == "pre":
            part, steps = a, base + i * r.choice((1, 1, 2))
        else:
            part, steps = (b, lift(b, goal + r.choice((-2, 0, 2)))) if last and len(parts) > 1 else (a, base)
        tail = len(part) - (r.choice((1, 2)) if i % 2 and not last and kind != "pre" else 0)
        turn = r.choice((-2, -1, 1, 2))
        for k, n in enumerate(part):
            t = max(start, start + i * size + n.start)
            chord = next((c for c in chords if c.root is not None and c.start - .05 <= t < c.end - .05), None)
            p = _moved(n.pitch, steps + (turn if k >= tail else 0), scale)
            if chord:
                tones, held = _tones(chord), n.duration >= LONG or round(n.start % beats, 2) % 2 < .1
                if p % 12 not in tones and (held or any((p - x) % 12 in (1, 11) for x in tones)):
                    home = {q for q in tones if q in {s % 12 for s in scale}} or tones  # 펑크의 7화음처럼 조를 벗어난 코드 음은 멜로디로 쓰지 않는다
                    p = min((q for q in range(p - 6, p + 7) if q % 12 in home), key=lambda q: (abs(q - p) > REACH, abs(q - p)))
            out.append(n.model_copy(update={"pitch": p, "start": round(t, 4), "duration": round(min(n.duration, end - t), 4)}))
    while max(n.pitch for n in out) > window[1] + 5:
        out = [n.model_copy(update={"pitch": n.pitch - 12}) for n in out]
    if kind == "chorus":  # 으뜸화음의 음으로 길게 맺는다
        n = out[-1]
        last_tones = {(key.tonic + i) % 12 for i in ((0, 4, 7) if key.mode == "major" else (0, 3, 7))}
        out[-1] = n.model_copy(update={"pitch": min((q for q in range(n.pitch - 6, n.pitch + 7) if q % 12 in last_tones), key=lambda q: abs(q - n.pitch)),
                                       "duration": round(max(n.duration, min(2.0, end - n.start)), 4)})
    return out


__all__ = ["follow_up"]
