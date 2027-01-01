"""코드에 색을 입히고 뒤 네 마디를 바꾼다.

"코드도 너무 흔해가지고 좀 코드톤이나 변주를 해야지" (2026-12-29): 장르 밴드는 세 음짜리 코드를 네 마디마다 똑같이 돌렸다.
샘플팩의 사람 미디 337곡 2,919마디를 재니 세 음뿐인 마디는 25%(앱 91%), 다음 네 마디의 코드가 앞과 다른 곡은 셋 중 하나(앱 0)였다.
"""

from __future__ import annotations

from dataclasses import replace
from random import Random

from app.harmony.analyze import ChordSpan, KeyInfo, pc_name
from app.harmony.reharm import INTERVALS, rubs
from app.models.project import Note

SCALE = {"major": (0, 2, 4, 5, 7, 9, 11), "minor": (0, 2, 3, 5, 7, 8, 10)}
# 세 음짜리 → 입힐 색과 무게. 음계 밖 음이 생기는 색은 빠진다 (V는 7 · 7sus4, 나머지 장화음은 maj7 · add9 …)
# 무게는 그 사람 곡에서 장화음 · 단화음 마디가 그 색인 비율(%), 세 음 그대로인 비율만 장르마다 따로 쟀다
COLORS = {"": {"": 0, "maj7": 40, "maj9": 15, "add9": 9, "sus2": 10, "7sus4": 10, "6": 9, "7": 5, "9": 5},
          "m": {"m": 0, "madd9": 29, "m9": 16, "m7": 13, "m11": 12}}
PLAIN = {"trap": .34, "rnb": .10, "drill": .45, "melodic": .05, "plugg": .05, "boombap": .10, "rage": .5,
         "trapsoul": .10, "neosoul": 0, "deephouse": .05, "amapiano": .05, "ukgarage": .10, "ballad": .35, "acoustic": .5, "synthpop": .5, "traprock": .45}  # 힙합 283 · R&B 43 · 드릴 11곡. 나머지는 전체 .25. 멜로딕 트랩은 사용자의 피아노 곡(거의 모든 화음에 7 · 9 · 11음), 플러그 · 붐뱁 · 레이지는 짐작
SWAPPED = .36  # 뒤 네 마디에서 한두 코드가 다른 것으로 바뀌는 곡 (사람 238곡 중 79곡이 달랐다)
RECOLORED = .6  # 같은 코드라도 뒤 네 마디에서 다른 색으로 치는 곡
HEARD = .25  # 박. 이보다 짧게 스친 음은 보지 않는다
PHRASE = 16.0  # 박
BAR = 4.0
LEFT = 48  # 이 아래에서 누가 근음을 치면 코드를 바꾸지 않는다: 메인의 왼손은 G#인데 808이 E를 쳤다 (2027-01-01)


def _pcs(notes: list[Note], c: ChordSpan) -> set[int]:
    return {n.pitch % 12 for n in notes if min(n.start + n.duration, c.end) - max(n.start, c.start) >= HEARD}


def _fits(root: int, quality: str, heard: set[int], scale: set[int], plain: str) -> bool:
    """더한 음이 조성 안이고, 이미 울리는 음과 반음으로 붙지 않고, 3음을 뺀 색(sus)이면 그 3음을 아무도 안 친다"""
    tones, base = {(root + i) % 12 for i in INTERVALS[quality]}, {(root + i) % 12 for i in INTERVALS[plain]}
    return tones - base <= scale and not any(rubs(pc, root, quality) for pc in heard) and not (base - tones) & heard


def _named(c: ChordSpan, root: int, quality: str, key: KeyInfo) -> ChordSpan:
    bass = c.bass if root == c.root and c.bass is not None else root
    name = pc_name(root, key.flats) + quality + (f"/{pc_name(bass, key.flats)}" if bass != root else "")
    return replace(c, root=root, bass=bass, quality=quality, name=name)


def _others(c: ChordSpan, heard: set[int], scale: set[int], near: set[int | None]) -> list[tuple[int, str]]:
    """이 코드 대신 올 수 있는 것: 두 음이 같은 음계 화음 가운데, 울리는 음이 모두 그 코드 음인 색 (Cm 위에 라♭ 베이스 = A♭maj7)"""
    base, out = {(c.root + i) % 12 for i in INTERVALS[c.quality]}, []  # type: ignore[operator]
    for root in scale - near:
        for plain, colors in COLORS.items():
            triad = {(root + i) % 12 for i in INTERVALS[plain]}
            if triad <= scale and len(triad & base) == 2:
                out += [(root, q) for q in colors if heard <= {(root + i) % 12 for i in INTERVALS[q]} and _fits(root, q, heard, scale, plain)]
    return sorted(out)


def _bars(chords: list[ChordSpan]) -> list[ChordSpan]:
    """두 마디 넘게 머무는 코드는 마디마다 나눈다: 머무는 동안 색이 움직이게"""
    out = []
    for c in chords:
        at = c.start
        while c.root is not None and c.quality in COLORS and c.end - at > BAR + .5:
            to = (round(at / BAR) + 1) * BAR
            out.append(replace(c, start=at, end=to))
            at = to
        out.append(replace(c, start=at))
    return out


def dress(chords: list[ChordSpan], key: KeyInfo, notes: list[Note], seed: str, style: str = "") -> list[ChordSpan]:
    """세 음짜리 코드에 색을 입힌다 (이미 7 · 9 · sus인 코드는 그대로). notes: 이미 있는 가락 · 루프 · 화음의 음.
    같은 코드는 되풀이마다 같은 색이고, 여덟 마디 가운데 뒤 네 마디는 곡에 따라 색이나 코드가 바뀐다."""
    scale = {(key.tonic + i) % 12 for i in SCALE[key.mode]}
    r = Random(f"{seed}:dress")
    swaps, recolors = r.random() < SWAPPED, r.random() < RECOLORED
    turn = r.choice((1, 2, 3, 3))  # 뒤 네 마디에서 바뀌는 마디. 끝 마디가 가장 흔하다
    chords = _bars(chords)
    kinds = sorted({(c.root, c.quality) for c in chords if c.root is not None and c.quality in COLORS})
    bare = set(r.sample(kinds, int(PLAIN.get(style, .25) * len(kinds) + r.random())))  # 하나씩 따로 뽑으면 네 코드가 다 세 음인 곡이 나온다
    out: list[ChordSpan] = []
    swapped = {}
    for spot in (turn, *(x for x in (3, 2, 1) if x != turn)) if swaps else ():  # 올린 코드의 음이 다 들어가는 코드가 없는 마디면 다른 마디에서
        for i, c in enumerate(chords):
            if c.root is None or c.quality not in COLORS or int((c.start + .1) // PHRASE) % 2 == 0 or int((c.start + .1) % PHRASE // BAR) != spot:
                continue
            if c.root in _pcs([n for n in notes if n.pitch < LEFT], c):
                continue
            near = {x.root for x in chords[max(0, i - 1):i + 2]}
            if options := _others(c, _pcs(notes, c), scale, near):
                swapped[i] = Random(f"{seed}:swap:{spot}:{c.root}").choice(options)
        if swapped:
            break
    for i, c in enumerate(chords):
        if c.root is None or c.quality not in COLORS:
            out.append(c)
            continue
        if i in swapped:
            out.append(_named(c, *swapped[i], key))
            continue
        heard, second = _pcs(notes, c), int((c.start + .1) // PHRASE) % 2 == 1
        spot = int((c.start + .1) % PHRASE // BAR)
        colors = {q: w for q, w in COLORS[c.quality].items() if _fits(c.root, q, heard, scale, c.quality)} or {c.quality: 1}
        stay = i > 0 and (chords[i - 1].root, chords[i - 1].quality) == (c.root, c.quality) and spot % 2 == 1  # 머무는 코드의 둘째 마디
        again = stay or recolors and second and spot % 2 == turn % 2
        rich, own = {q: w for q, w in colors.items() if w}, Random(f"{seed}:{c.root}:{c.quality}:{again}")
        pick = c.quality if not rich or (c.root, c.quality) in bare and not again else own.choices([*rich], [*rich.values()])[0]
        if stay and pick == out[-1].quality:
            pick = next((q for q in rich if q != pick), pick)
        out.append(_named(c, c.root, pick, key))
    return out


__all__ = ["dress"]
