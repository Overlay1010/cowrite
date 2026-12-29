"""J-POP 밴드: 멜로디와 코드로 기타 넷 · 피아노 · 베이스 · 스트링 · 호른 · 드럼을 구간마다 다르게 한 번에 짠다.

록 드럼에 디스토션 기타 8분음표만 깔았더니 "jpop은 너가 전에 만든게 훨씬나은데 저건 그냥 록이야" (2026-12-23).
전에 만든 것([듣기39~40])은 손으로 짠 밴드라 그 짜임을 그대로 옮겼다. 록과 다른 것:
- 기타 둘이 좌우에서 1 · 2.5 · 4박과 다음 코드를 반 박 당겨 치고(8분음표로 밀지 않는다), 피아노 · 베이스도 같은 자리에서 당긴다
- 벌스는 디스토션 기타를 쉬고 클린 기타 아르페지오와 피아노, 프리에서 쌓고 반 마디 멈췄다가, 후렴에 다 같이 들어온다
- 후렴 위에서 스트링이 멜로디와 다른 선율을 길게, 호른이 가운데를 받친다
기타 · 피아노의 사이 박, 킥, 베이스의 뛰는 자리, 클린 기타의 순서, 스트링 선율은 곡마다 다르게 고른다 (_Feel, 2026-12-28).
구간은 이은 송폼이 있으면 그것, 없으면 멜로디 높이로 읽는다. 높이 차이가 없는 짧은 곡은 처음부터 끝까지 후렴처럼 (넣고 빼지 않는다).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from itertools import product
from random import Random

from app.generate.links import link
from app.harmony import ChordSpan
from app.harmony.analyze import melody_ids
from app.harmony.reharm import INTERVALS
from app.models.project import Note, Project, Track

BAR = 4.0
RISE = 0.6  # 가장 낮은 네 마디와 가장 높은 네 마디 사이에서 이만큼 위면 후렴
SHORT = 24  # 마디. 이보다 짧으면 악기를 넣고 빼지 않는다 ("너무 짧은곡에서 빼고 넣고가있으면 안돼", 2026-12-21)
CONTRAST = 3.0  # 반음. 네 마디 평균 높이 차이가 이보다 작으면 구간이 없는 곡
EARLY = 0.3  # 박. 스트링은 늦게 커져서 먼저 켠다
# 역할(arrange의 parts) → 트랙: (이름, GM, 볼륨, 팬). 크기 · 자리는 [듣기40]에서 들어 보고 정한 값.
# 디스토션 기타는 80 · 74였는데 그 뒤 앰프 처리(audio/mix.ts)로 7.3dB 커져 그만큼 내렸다 — 기타가 앞서면 그냥 록으로 들린다
TRACKS: dict[str, list[tuple[str, int, int, int]]] = {
    "keys": [("Dist Guitar L", 30, 53, -46), ("Dist Guitar R", 29, 49, 46), ("Piano", 0, 62, -8)],
    "arp": [("Clean Guitar", 27, 80, 26), ("Mute Guitar", 28, 44, -24)],
    "bass": [("Bass", 34, 82, 0)],
    "pad": [("Strings High", 48, 80, 14), ("Strings Low", 48, 76, -18), ("Horn", 60, 80, -30)],
    "drums": [("Kick", 16, 110, 0), ("Snare", 16, 108, 0), ("Hats", 16, 108, 0), ("Drum FX", 16, 100, 0)],
}
KICKS = ((0, .5, 2, 2.5, 3.5), (0, 2.5, 3.5), (0, .5, 2, 2.5, 3.5), (0, .5, 2.5, 3.5))  # 네 마디


@dataclass(frozen=True)
class _Feel:
    """곡마다 고르는 것. 기본값이 [듣기85]의 밴드 (예전에 깐 곡은 이대로). 1박 · 2.5박과 다음 코드를 당기는 자리는 바꾸지 않는다"""
    kicks: tuple[tuple[float, ...], ...] = KICKS
    leap: tuple[int, int | None] = (6, None)  # 후렴 베이스가 옥타브 · 5음으로 뛰는 8분 자리 (앞은 마디마다 옥타브 ↔ 5음, 뒤는 5음)
    rest: int | None = None  # 후렴 베이스가 쉬고 앞 음을 이어 끄는 8분 자리
    strums: tuple[tuple[float, float, int, bool], ...] = ((1.5, 1.4, 100, False), (3, .42, 90, True))  # 디스토션 기타: 1박과 당기는 자리 사이 (박, 길이, 세기, 올려 치기)
    comp: tuple[tuple[float, float, int, bool], ...] = ((1.5, 1.0, 78, False), (2.5, .5, 70, True))  # 후렴 피아노 (…, 윗음만)
    verse: tuple[tuple[float, float, int, bool], ...] = ((0, 2.4, 74, False), (2.5, 1.4, 62, True))  # 벌스 피아노
    pick: tuple[int, ...] = (0, 1, 2, 3, 2, 1, 4, 1)  # 클린 기타가 뜯는 순서 (0 근음 · 1 5음 · 2 옥타브 · 3 9음 · 4 높은 3음)
    accents: tuple[int, ...] = (0, 3, 6)
    line: tuple[float, ...] = (0,) * 12  # 스트링 선율이 음 이름마다 갖는 취향
    ride: bool = False  # 후렴 햇: 박마다 오픈햇 대신 8분 햇에 뒷박 오픈햇
    fill: int = 0


ALL_KICKS = (KICKS, ((0, 1.5, 2.5, 3.5), (0, 1.5, 2, 3.5), (0, 1.5, 2.5, 3.5), (0, 1.5, 2, 2.5, 3.5)), ((0, .5, 1.5, 2.5, 3.5), (0, 1.5, 2.5, 3.5), (0, .5, 1.5, 2.5), (0, 1.5, 3.5)),
             ((0, 1.5, 2, 3.5), (0, .5, 2.5, 3.5), (0, 1.5, 2, 3.5), (0, .5, 2, 2.5, 3.5)), ((0, 2, 2.5), (0, .5, 2.5, 3.5), (0, 2, 2.5), (0, 2.5, 3, 3.5)))
ALL_STRUMS = (_Feel.strums, ((1.5, .9, 100, False), (2.5, .9, 94, False)), ((1.5, 1.9, 102, False),), ((1.5, .42, 96, False), (2, .9, 98, False), (3, .42, 90, True)))
ALL_COMPS = (_Feel.comp, ((1.5, 1.4, 78, False), (3, .5, 70, True)), ((1, .5, 66, True), (1.5, 1.0, 80, False), (2.5, .9, 72, True)), ((1.5, .5, 78, False), (2, .9, 74, True), (3, .5, 68, True)))
ALL_VERSES = (_Feel.verse, ((0, 1.4, 74, False), (1.5, 1.4, 64, True), (3, .9, 60, True)), ((0, 1.9, 74, False), (2, 1.9, 64, True)), ((0, 1.4, 74, False), (1.5, 2.4, 66, True)))
ALL_PICKS = (_Feel.pick, (0, 2, 1, 4, 3, 2, 1, 2), (0, 1, 4, 2, 3, 4, 2, 1), (0, 1, 2, 4, 3, 4, 2, 1), (0, 2, 4, 1, 2, 3, 2, 1))
FILLS = (  # 필인: (스네어, 탐) = (박, 세기), (음, 박, 세기)
    (((2, 92), (2.25, 74), (2.5, 96)), ((48, 2.75, 88), (48, 3, 98), (45, 3.25, 92), (45, 3.5, 100), (43, 3.75, 104))),
    (((2, 90), (2.5, 94), (3, 98), (3.25, 84), (3.5, 102), (3.75, 106)), ()),
    (((3, 96), (3.25, 84)), ((48, 2, 92), (48, 2.5, 94), (45, 3.5, 100), (43, 3.75, 104))),
)


def _feel(seeds: dict[str, str]) -> _Feel:
    """씨앗이 있는 역할만 새로 고른다"""
    out: dict = {}
    if s := seeds.get("lock"):
        r = Random(f"{s}:lock")
        out |= {"kicks": r.choice(ALL_KICKS), "leap": (r.choice((6, 5, 3)), r.choice((None, None, 7, 2))), "rest": r.choice((None, None, 1, 4, 5))}
    if s := seeds.get("keys"):
        r = Random(f"{s}:keys")
        out |= {"strums": r.choice(ALL_STRUMS), "comp": r.choice(ALL_COMPS), "verse": r.choice(ALL_VERSES)}
    if s := seeds.get("arp"):
        r = Random(f"{s}:arp")
        out |= {"pick": r.choice(ALL_PICKS), "accents": r.choice(((0, 3, 6), (0, 4), (0, 3, 4, 7), (0, 2, 5)))}
    if s := seeds.get("pad"):
        r = Random(f"{s}:pad")
        out["line"] = tuple(r.uniform(0, 4) for _ in range(12))
    if s := seeds.get("drums"):
        r = Random(f"{s}:drums")
        out |= {"ride": r.random() < .4, "fill": r.randrange(len(FILLS))}
    return _Feel(**out)


FORM_KINDS = {"intro": "intro", "verse": "verse", "pre": "pre", "bridge": "pre"}  # 송폼의 구간 → 밴드가 치는 구간 (나머지는 후렴)


def sections(project: Project, bars: int) -> list[str]:
    """마디마다 intro · verse · pre · chorus."""
    if project.song_form and project.bar_count == bars:
        return [next((FORM_KINDS.get(p.kind, "chorus") for p in project.song_form if p.start <= b <= p.end), "chorus") for b in range(1, bars + 1)]
    lead = melody_ids(project) or {t.id for t in project.tracks if not t.is_drum}
    tune = [n for t in project.tracks if t.id in lead for n in t.notes]
    heights: list[float | None] = []
    for s in range(0, bars, 4):
        mine = [n for n in tune if s * BAR <= n.start < (s + 4) * BAR]
        heights.append(sum(n.pitch * n.duration for n in mine) / sum(n.duration for n in mine) if mine else None)
    sung = [h for h in heights if h is not None]
    first = next((i for i, h in enumerate(heights) if h is not None), 0)
    out = ["intro" if i < first else "chorus" for i in range(len(heights))]
    if bars >= SHORT and max(sung, default=0) - min(sung, default=0) >= CONTRAST:
        line = min(sung) + RISE * (max(sung) - min(sung))
        for i in range(first, len(heights)):
            if (heights[i] or 0) < line:
                out[i] = "verse"
        hook = [_first_bar(tune, i * 4) for i in range(len(heights))]
        for i in range(first, len(heights)):  # 같은 마디로 시작하는 네 마디는 같은 구간 (마지막 후렴은 내려오며 끝나 벌스로 읽혔다)
            same = [j for j in range(first, i) if hook[i] and hook[j] == hook[i]]
            out[i] = out[same[0]] if same else out[i]
        for i in range(first + 1, len(heights) - 1):  # 되풀이하지 않는, 되풀이하는 후렴 바로 앞의 높은 네 마디는 프리
            if out[i - 1:i + 2] == ["verse", "chorus", "chorus"] and hook.count(hook[i]) == 1 and hook.count(hook[i + 1]) > 1:
                out[i] = "pre"
        for i in range(first + 1, len(heights) - 1):  # 후렴 바로 앞에서 올라가는 네 마디 (벌스가 그 앞에 있을 때만)
            if out[i:i + 2] == ["verse", "chorus"] and out[i - 1] == "verse" and (heights[i] or 0) > (heights[i - 1] or 99):
                out[i] = "pre"
    return [k for k in out for _ in range(4)][:bars]


def _first_bar(tune: list[Note], bar: int) -> tuple[tuple[int, int], ...]:
    """그 마디의 (16분 칸, 음)"""
    return tuple(sorted((round((n.start - bar * BAR) * 4), n.pitch) for n in tune if bar * BAR - .1 <= n.start < (bar + 1) * BAR - .1))


class _Band:
    varied = False  # 구간을 넘기는 방법을 곡마다 고르나 (연주표의 장르)

    def __init__(self, project: Project, chords: list[ChordSpan], kinds: list[str], feel: _Feel = _Feel()):  # noqa: B008
        self.feel = feel
        self.chords, self.kinds, self.n = [c for c in chords if c.root is not None], kinds, len(kinds)
        self.seed = project.id
        lead = melody_ids(project)
        self.sung = bool(lead)  # 노래가 있는 곡인가 (올린 루프만 있으면 아님)
        lead = lead or {t.id for t in project.tracks if not t.is_drum}
        self.tune = [n for t in project.tracks if t.id in lead for n in t.notes]
        self.start = [b == 0 or kinds[b] != kinds[b - 1] for b in range(self.n)]  # 구간의 첫 마디
        run = 0
        self.into = list(range(self.n))  # 구간 안에서 몇 번째 마디
        for b in range(self.n):
            run = 0 if self.start[b] else run + 1
            self.into[b] = run
        self.fresh = [self.start[b] or (kinds[b] == "chorus" and self.into[b] % 8 == 0) for b in range(self.n)]  # 크게 새로 시작하는 마디
        last = self.at((self.n - 1) * BAR)
        final = max(self.tune, key=lambda n: n.start).pitch % 12 if self.tune else None
        self.ring = 2.0 if self.n % 4 == 0 else 4.5  # 마지막 화음을 끄는 길이: 네 마디 묶음이 꽉 찼으면 곡 길이를 넘기지 않게
        self.ends = kinds[-1] == "chorus" and final == last.root  # 근음으로 끝나는 곡만 길게 끝맺는다 (루프는 그대로 돈다)

    def at(self, beat: float) -> ChordSpan:
        if beat < self.chords[0].start - 1e-6:  # 멜로디가 없는 인트로: 후렴 진행을 미리 친다
            beat += BAR * (self.kinds.index("chorus") if "chorus" in self.kinds else 0)
        return next((c for c in self.chords if c.start - 1e-6 <= beat < c.end - 1e-6), None) \
            or min(self.chords, key=lambda c: abs(c.start - beat))

    def heard(self, beat: float) -> ChordSpan:
        """그 박에 밴드가 치는 코드. 다 같이 치는 구간은 다음 코드(다음 마디 · 반 마디에 바뀌는 코드)를 반 박 당긴다"""
        b = min(self.n - 1, int(beat // BAR))
        inside = beat - b * BAR
        if self.full(b) and (1.4 < inside < 2 or inside > 3.4 and self.pushes(b)):
            beat += .5
        return self.at(beat)

    def full(self, b: int) -> bool:
        return self.kinds[b] in ("intro", "chorus")

    def closing(self, b: int) -> bool:
        return self.ends and b == self.n - 1

    def stop(self, b: int) -> bool:
        """후렴 바로 앞 마디: 반 마디 멈춘다"""
        return self.kinds[b] == "pre" and b + 1 < self.n and self.kinds[b + 1] == "chorus" and (not self.varied or link(self.seed, b + 1, "chorus").stop)

    def pushes(self, b: int) -> bool:
        """이 마디 끝에서 다음 코드를 반 박 당겨 치나"""
        return self.full(b) and b + 1 < self.n and not self.fresh[b + 1] and not self.closing(b + 1)

    def pushed(self, b: int) -> bool:
        return b > 0 and self.pushes(b - 1)

    def rub(self, pitch: int, s: float, e: float, steps: tuple[int, ...] = (1, 11), chord: frozenset[int] | set[int] = frozenset()) -> float:
        """chord: 이 음들과 붙는 것은 세지 않는다 (maj7의 7음과 근음은 일부러 붙은 색)"""
        return sum(max(0.0, min(e, m.start + m.duration) - max(s, m.start)) for m in self.tune if abs(pitch - m.pitch) % 12 in steps and m.pitch % 12 not in chord)


def _tones(c: ChordSpan) -> tuple[int, int, int]:
    """근음 · 3음 · 5음 (음 이름)"""
    steps = INTERVALS.get(c.quality, (0, 4, 7))
    third = next((i for i in (3, 4, 5, 2) if i in steps), 4)
    return c.root % 12, (c.root + third) % 12, (c.root + (6 if 6 in steps and 7 not in steps else 7)) % 12  # type: ignore[operator, return-value]


def _near(pc: int, low: int) -> int:
    return low + (pc - low) % 12


def _note(pitch: int, start: float, duration: float, velocity: float) -> Note:
    return Note(pitch=pitch, start=round(max(0.0, start), 4), duration=round(duration, 4), velocity=max(1, min(127, round(velocity))))


def _dist(z: _Band, r: Random, late: float) -> list[Note]:
    def power(c: ChordSpan) -> list[int]:
        low = _near(_tones(c)[0], 40)
        return [low, low + (_tones(c)[2] - _tones(c)[0]) % 12, low + 12]

    def strum(ps: list[int], s: float, d: float, v: float, up: bool = False) -> None:  # 줄을 차례로 (약 10ms씩)
        out.extend(_note(p, s + i * .028, d - i * .028, v - 2 * i + r.randint(-3, 3)) for i, p in enumerate(reversed(ps) if up else ps))

    out: list[Note] = []
    for b in range(z.n):
        s = b * BAR + late + r.uniform(-.006, .012)
        one, two, end = (power(z.heard(b * BAR + x)) for x in (0, 1.5, 3))
        beat = b * BAR
        if z.closing(b):
            if not z.pushed(b):
                strum(one, s, 1.4, 104)
            strum(two, s + 1.5, .4, 96, True)
            strum(end, s + 2, z.ring, 108)
        elif z.full(b):
            if not z.pushed(b):
                strum(one, s, 1.42, 108)
            for x, d, v, up in z.feel.strums:
                strum(power(z.heard(beat + x)), s + x, d, v, up)
            if z.pushes(b):
                strum(power(z.at((b + 1) * BAR)), s + 3.5, 1.95, 106)
            else:
                strum(end, s + 3.5, .42, 98, True)
        elif z.kinds[b] == "pre":  # 길게 한 번, 마지막은 반 마디에서 끊는다
            half = z.at(b * BAR + 2)
            split = half is not z.at(b * BAR) and not z.stop(b)  # 반 마디에서 코드가 바뀌면 거기서 다시
            strum(one, s, 1.9 if z.stop(b) or split else 3.8, 84 + 5 * min(3, z.into[b]))
            if split:
                strum(power(half), s + 2, 1.8, 84 + 5 * min(3, z.into[b]))
    return out


def _mute(z: _Band, r: Random) -> list[Note]:
    """벌스 다섯째 마디부터 손바닥으로 막은 8분음표"""
    out = []
    for b in range(z.n):
        if (z.kinds[b] == "verse" and z.into[b] >= 4) or (z.kinds[b] == "pre" and not z.stop(b)):
            for i in range(8):
                root, _, fifth = _tones(z.at(b * BAR + i * .5))
                low = _near(root, 40)
                t, v = b * BAR + i * .5 + r.uniform(0, .012), (84 if i in z.feel.accents else 66) + r.randint(-4, 4)
                out += [_note(p, t, .28, v) for p in (low, low + (fifth - root) % 12)]
    return out


def _clean(z: _Band, r: Random) -> list[Note]:
    """울리게 뜯는 8분음표, 9음을 섞는다. 구간이 없는 곡은 후렴에서도 쉬지 않는다"""
    whole = "verse" not in z.kinds
    out = []
    for b in range(z.n):
        if z.stop(b) or (z.full(b) and not whole):
            continue
        for i in range(8):
            t = b * BAR + i * .5
            c = z.heard(t)
            left = next((k * .5 for k in range(1, 4) if t + k * .5 < z.n * BAR and z.heard(t + k * .5) is not c), 4.0)  # 코드가 바뀌면 울림을 끊는다
            root, third, _ = _tones(c)
            low = _near(root, 41)
            fifth, high = low + (_tones(c)[2] - root) % 12, _near(third, 52)
            nine = low + 14 if z.rub(low + 14, b * BAR, (b + 1) * BAR) < .5 and c.quality in ("", "maj7", "7") else low + 12
            p = (low, fifth, low + 12, nine, high)[z.feel.pick[i]]
            out.append(_note(p, t + r.uniform(0, .015), min(1.4, 4 - i * .5, left), (74 if i % 3 == 0 else 62) + r.randint(-4, 4)))
    return out


def _bass(z: _Band, r: Random) -> list[Note]:
    out = []
    for b in range(z.n):
        s = b * BAR
        low = lambda beat: _near(_tones(z.at(beat))[0], 28)  # noqa: E731
        if z.closing(b):
            out += [_note(low(s), s, 1.4, 100), _note(low(s + 1.5), s + 1.5, .4, 92), _note(low(s + 2), s + 2, z.ring, 104)]
            continue
        if z.stop(b):
            out += [_note(low(s + i * .5), s + i * .5, .45, 96) for i in range(4)]
            continue
        softer = 0 if z.full(b) else 16 if z.kinds[b] == "verse" else 8
        leap, fifth = z.feel.leap
        for i in range(8):
            if z.full(b) and i == z.feel.rest:
                continue
            t = s + i * .5
            c = z.heard(t)
            p = _near(_tones(c)[0], 28)
            if z.full(b):
                if i == leap:
                    p = p + 12 if b % 2 else p + (_tones(c)[2] - _tones(c)[0]) % 12
                elif i == fifth:
                    p += (_tones(c)[2] - _tones(c)[0]) % 12
            elif i == 6 and b % 2:
                p += (_tones(c)[2] - _tones(c)[0]) % 12
            held = .96 if z.full(b) and i + 1 == z.feel.rest and z.heard(t + .5) is c else .46
            out.append(_note(p, t + r.uniform(0, .01), held, (102 if i in (0, 3, 7) else 90) - softer + r.randint(-4, 4)))
    return out


def _piano(z: _Band, r: Random) -> list[Note]:
    out: list[Note] = []

    def hit(beat: float, start: float, d: float, v: float, low: int, top: bool = False) -> None:
        ps = sorted(_near(pc, low) for pc in _tones(z.heard(beat)))
        out.extend(_note(p, start, d, v + r.randint(-4, 4)) for p in ps[1 if top else 0:])

    for b in range(z.n):
        s = b * BAR
        low = 60 if z.kinds[b] == "intro" else 57
        if z.closing(b):
            if not z.pushed(b):
                hit(s, s, 1.4, 86, low)
            hit(s + 2, s + 2, z.ring, 92, low)
        elif z.full(b):
            if not z.pushed(b):
                hit(s, s, 1.4, 88, low)
            for x, d, v, top in z.feel.comp:
                hit(s + x, s + x, d, v, low, top)
            if z.pushes(b):
                hit(s + BAR, s + 3.5, 1.9, 88, low)
        elif z.kinds[b] == "verse":
            for x, d, v, top in z.feel.verse:
                hit(s + x, s + x, min(d, 1.4) if b % 2 and x == 0 else d, v, 52, top)
        else:
            for i in range(2 if z.stop(b) else 4):
                hit(s + i, s + i, .9, 74 + 5 * min(3, z.into[b]), 52)
    return out


def _spans(z: _Band, bars: list[int]) -> list[tuple[int, float, float, ChordSpan]]:
    """마디마다 스트링이 울릴 (마디, 시작, 끝, 코드). 기타가 당겨 친 마디는 같이 당기고, 반 마디에 코드가 바뀌면 나눈다"""
    out = []
    for b in bars:
        s = b * BAR
        e = s + 2 + z.ring if z.closing(b) else s + 2 if z.stop(b) else s + BAR - (.5 if z.pushes(b) else 0)
        first, half = z.at(s), z.at(s + 2)
        a = s - (.5 if z.pushed(b) else 0)
        turn = s + (1.5 if z.full(b) else 2)
        out += [(b, a, turn, first), (b, turn, e, half)] if half is not first and e > s + 2 else [(b, a, e, first)]
    return out


def _strings_high(z: _Band, r: Random) -> list[Note]:
    """멜로디 위에서 코드마다 한 음씩 길게: 멜로디와 안 부딪히고, 같은 음에 머물지 않고 가까이 움직인다"""
    out = []
    prev = 81
    for b, s, e, c in _spans(z, [b for b in range(z.n) if z.kinds[b] != "verse"]):
        low, high = (77, 84) if z.kinds[b] == "pre" else (79, 86) if z.into[b] < 8 else (81, 88)
        pcs = _tones(c)
        parts = [(s, e)] if e - s < 3 or z.kinds[b] != "intro" else [(s, s + 2), (s + 2, e)]  # 멜로디가 없는 인트로에서는 스트링이 노래한다
        for a, z_ in parts:
            here = prev
            p = min((x for x in range(low, high + 1) if x % 12 in pcs),
                    key=lambda x: z.feel.line[(x - z.at(0).root) % 12] + 6 * z.rub(x, a, z_) + 1.2 * z.rub(x, a, z_, (2, 10)) + .5 * abs(x - here) + (2 if x == here else 0))
            v = 64 + 9 * min(3, z.into[b]) if z.kinds[b] == "pre" else 88 if z.into[b] < 8 else 94
            out.append(_note(p, a - EARLY, z_ - a + .05, v + r.randint(-3, 3)))
            prev = p
    return out


def _strings_low(z: _Band, r: Random) -> tuple[list[Note], list[Note]]:
    """(낮은 스트링 세 음, 후렴의 호른)"""
    low: list[Note] = []
    horn: list[Note] = []
    prev = (43, 50, 59)
    bars = [b for b in range(z.n) if z.kinds[b] in ("pre", "chorus") or (z.kinds[b] == "verse" and z.into[b] >= 4)]
    for b, s, e, c in _spans(z, bars):
        root, third, fifth = _tones(c)
        options = [[x for x in range(a, a + 13) if x % 12 == pc] for a, pc in ((40, root), (47, fifth), (55, third))]
        before = prev
        v = min(product(*options), key=lambda v: sum(5 * z.rub(x, s, e) for x in v) + .4 * sum(abs(x - y) for x, y in zip(v, before))
                + (50 if not v[0] < v[1] < v[2] else 0))
        prev = v  # type: ignore[assignment]
        loud = 54 if z.kinds[b] == "verse" else 80 if z.kinds[b] == "chorus" else 62 + 8 * min(3, z.into[b])
        low += [_note(x, s - EARLY, e - s + .05, loud + r.randint(-3, 3)) for x in v]
        if z.kinds[b] == "chorus":
            calm = min((v[1] + (12 if v[1] < 50 else 0), v[2]), key=lambda p: z.rub(p, s, e))  # 멜로디와 덜 부딪히는 쪽 (5음부터)
            horn.append(_note(calm, s, e - s - .1, 76))
    return low, horn


def _drums(z: _Band, r: Random) -> dict[str, list[Note]]:
    out: dict[str, list[Note]] = {"Kick": [], "Snare": [], "Hats": [], "Drum FX": []}

    def hit(track: str, pitch: int, beat: float, v: float) -> None:
        out[track].append(_note(pitch, beat + r.uniform(-.008, .012), .2, v + r.randint(-4, 4)))

    for b in range(z.n):
        s = b * BAR
        if z.fresh[b]:
            hit("Drum FX", 49, s, 112 if z.kinds[b] == "chorus" else 104 if b == 0 else 86)
        elif z.kinds[b] == "chorus" and z.into[b] % 4 == 0:
            hit("Drum FX", 49, s, 94)
        if z.closing(b):
            for x in (0, 1.5, 2):
                hit("Kick", 36, s + x, 104)
            hit("Snare", 38, s + 1, 100)
            hit("Drum FX", 49, s, 100)
            hit("Drum FX", 57, s + 2, 112)
            continue
        if z.stop(b):  # 두 박 치고 멈췄다가, 마지막 박에 굴려서 후렴으로
            for x in (0, 1):
                hit("Kick", 36, s + x, 100)
                hit("Snare", 38, s + x, 100 + 8 * x)
                hit("Hats", 42, s + x, 88)
            for x, v in ((3, 86), (3.25, 92), (3.5, 100), (3.75, 108)):
                hit("Snare", 38, s + x, v)
            continue
        if z.kinds[b] == "pre":  # 킥을 박마다, 끝으로 갈수록 스네어를 굴린다
            for x in range(4):
                hit("Kick", 36, s + x, 96)
            nearly = b + 1 < z.n and z.stop(b + 1)
            for x, v in [(i * .5, 72 + 5 * i) for i in range(8)] if nearly else [(1, 98), (3, 100)]:
                hit("Snare", 38, s + x, v)
            continue
        fill = b + 1 < z.n and z.fresh[b + 1] and z.kinds[b + 1] != "pre" or (b + 1 < z.n and z.kinds[b] == "verse" and z.kinds[b + 1] == "pre")
        for x in z.feel.kicks[b % 4]:
            if not (fill and x >= 2):
                hit("Kick", 36, s + x, 104 if x == 0 else 94)
        hit("Snare", 38, s + 1, 102)
        if fill:
            snare, toms = FILLS[z.feel.fill]
            for x, v in snare:
                hit("Snare", 38, s + x, v)
            for p, x, v in toms:
                hit("Drum FX", p, s + x, v)
        else:
            hit("Snare", 38, s + 3, 104)
        for x in range(2 if fill else 4):
            if z.full(b) and z.feel.ride:
                hit("Hats", 42, s + x, 90)
                hit("Hats", 46, s + x + .5, 80)
            elif z.full(b):
                hit("Hats", 46, s + x, 92 if x % 2 == 0 else 84)
            else:
                hit("Hats", 42, s + x, 88)
                if z.into[b] >= 4:
                    hit("Hats", 42, s + x + .5, 62)
    return out


def band(project: Project, chords: list[ChordSpan], kinds: list[str], roles: list[str], ids: Callable[[], str], seeds: dict[str, str] | None = None) -> list[Track]:
    """roles(drums · bass · keys · arp · pad)의 트랙들. kinds는 마디마다 구간(sections), ids()는 새 트랙 번호, seeds는 역할 → 씨앗 (vary.fresh와 같음)."""
    z = _Band(project, chords, kinds, _feel(seeds or {}))
    r = lambda name: Random(f"{project.id}:jpop:{name}")  # noqa: E731
    notes: dict[str, list[Note]] = {}
    if "keys" in roles:
        notes |= {"Dist Guitar L": _dist(z, r("L"), 0.0), "Dist Guitar R": _dist(z, r("R"), .018), "Piano": _piano(z, r("piano"))}
    if "arp" in roles:
        notes |= {"Clean Guitar": _clean(z, r("clean")), "Mute Guitar": _mute(z, r("mute"))}
    if "bass" in roles:
        notes["Bass"] = _bass(z, r("bass"))
    if "pad" in roles:
        low, horn = _strings_low(z, r("low"))
        notes |= {"Strings High": _strings_high(z, r("high")), "Strings Low": low, "Horn": horn}
    if "drums" in roles:
        notes |= _drums(z, r("drums"))
    if not (z.ends and z.ring > 2):  # 긁는 시간 · 흔들림만큼 다음 마디로 넘어가지 않게
        end = z.n * BAR
        notes = {k: [n.model_copy(update={"duration": round(min(n.duration, end - n.start), 4)}) for n in v if n.start < end - .05] for k, v in notes.items()}
    out = []
    for role in ("keys", "arp", "bass", "pad", "drums"):
        for name, program, volume, pan in TRACKS[role]:
            if notes.get(name):
                out.append(Track(id=ids(), name=name, program=program, program_set=True, is_drum=role == "drums", volume=volume, pan=pan,
                                 notes=sorted(notes[name], key=lambda n: (n.start, n.pitch))))
    return out


def describe(kinds: list[str]) -> str:
    """"벌스 5~12 · 프리 13~16 · 후렴 17~31마디" """
    ko = {"intro": "인트로", "verse": "벌스", "pre": "프리", "chorus": "후렴"}
    runs: list[list] = []
    for b, k in enumerate(kinds, 1):
        if runs and runs[-1][0] == k:
            runs[-1][2] = b
        else:
            runs.append([k, b, b])
    return " · ".join(f"{ko[k]} {a}~{z}" for k, a, z in runs) + "마디" if len(runs) > 1 else "구간 없이 처음부터 끝까지"


__all__ = ["band", "describe", "sections"]
