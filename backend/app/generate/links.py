"""구간을 넘기는 방법: 멈춤 · 심벌 · 필인 · 커지는 소리 · 쿵 소리를 곡마다 몇 가지만 골라 자리마다 다르게.

모든 곡이 후렴 앞에서 반 마디 멈추고, 거꾸로 커지는 소리를 깔고, 첫 박에 심벌을 쳤다: "송폼바꿀때 fx들어가는게 다똑같고" (2026-12-29).
구간이 적힌 사람 곡 409곡의 이음새 2,884곳: 심벌 48% · 필인 30%쯤 · 다 같이 멈춤 10% · 아무것도 없음 30%, 한 곡에 두 가지(가운데값).
커지는 소리 · 쿵 소리는 미디로 셀 수 없어 비율을 짐작으로 정했다.
"""

from __future__ import annotations

from dataclasses import dataclass
from random import Random
from typing import Literal


@dataclass(frozen=True)
class Link:
    stop: bool = False  # 앞 마디의 반을 다 같이 멈춘다 (프리 → 후렴만)
    crash: bool = False
    fill: bool = False  # 앞 마디 끝에 탐
    fx: Literal["swell", "rise", "hit"] | None = None  # 음이 있는 거꾸로 소리 · 음이 없는 커지는 소리 · 첫 박의 쿵


BIG = ((Link(stop=True, crash=True, fx="swell"), 1), (Link(crash=True, fx="rise"), 2), (Link(crash=True, fill=True), 2), (Link(fx="swell"), 1), (Link(crash=True, fx="swell"), 1),
       (Link(stop=True, fx="hit"), 1.5), (Link(fill=True, fx="hit"), 1), (Link(stop=True, crash=True, fx="rise"), 1), (Link(crash=True), 1), (Link(stop=True), 1))  # 후렴으로
SMALL = ((Link(crash=True), 2.5), (Link(), 3), (Link(fill=True), 1.5), (Link(crash=True, fill=True), 1), (Link(fx="rise"), 1), (Link(fx="hit"), .5))
SMALL_KINDS = ("pre", "verse", "intro", "bridge", "outro")  # 프리로 갈 때와 2절로 갈 때가 같지 않게
TOMS = (((12, 48), (13, 47), (14, 45), (15, 43)), ((8, 48), (10, 47), (12, 45), (14, 43)), ((12, 48), (14, 45)), ((10, 48), (11, 48), (13, 45), (14, 43)),
        ((8, 48), (9, 48), (10, 47), (12, 45), (13, 45), (14, 43)))  # (마지막 마디의 16분 칸, 탐)


def link(seed: str, bar: int, kind: str) -> Link:
    """bar마디(0부터)에서 kind 구간으로 넘어가는 방법. 같은 곡의 같은 자리는 늘 같다"""
    big = kind == "chorus"
    r, left, mine = Random(f"{seed}:links:{big}"), list(BIG if big else SMALL), []
    for _ in range(r.choice((2, 2, 3))):
        way = r.choices(left, [w for _, w in left])[0]
        left.remove(way)
        mine.append(way[0])
    return mine[(bar // 4 if big else SMALL_KINDS.index(kind)) % len(mine)]


__all__ = ["TOMS", "Link", "link"]
