"""구간을 넘기는 방법: 크래시 · 탐 · 멈춤 · 커지는 소리 · 쿵을 자리마다 자유롭게 섞는다. LLM이 곡을 보고 고르고(shape_sections), 고르기 전까지만 여기서 뽑은 것을 쓴다.
멈춤은 있던 음을 지워 되돌릴 수 없으니 뽑지 않는다.

모든 곡이 후렴 앞에서 반 마디 멈추고, 거꾸로 커지는 소리를 깔고, 첫 박에 심벌을 쳤다: "송폼바꿀때 fx들어가는게 다똑같고" (2026-12-29).
정해 둔 조합에서 곡마다 두세 가지를 뽑아 돌려 썼더니: "응 너무 규칙적이라서" (2026-12-30) → 조합표를 없애고 하나하나 따로 뽑는다.
구간이 적힌 사람 곡 409곡의 이음새 2,884곳: 심벌 48% · 필인 30%쯤 · 다 같이 멈춤 10% · 아무것도 없음 30%.
커지는 소리 · 쿵 소리는 미디로 셀 수 없어 비율을 짐작으로 정했다.
"""

from __future__ import annotations

from random import Random
from typing import Literal

Way = Literal["crash", "toms", "stop", "rise", "swell", "hit"]  # 첫 박 심벌 · 앞 마디 끝 탐 · 앞 반 마디 멈춤 · 음이 없는 커지는 소리 · 음이 있는 커지는 소리 · 첫 박의 쿵
Ways = frozenset[Way]
BIG: dict[Way, float] = {"crash": .7, "toms": .3, "rise": .3, "swell": .25, "hit": .3}  # 후렴으로, 밴드가 돌아올 때
SMALL: dict[Way, float] = {"crash": .6, "toms": .35, "rise": .15, "swell": .15, "hit": .12}
TOMS = (((12, 48), (13, 47), (14, 45), (15, 43)), ((8, 48), (10, 47), (12, 45), (14, 43)), ((12, 48), (14, 45)), ((10, 48), (11, 48), (13, 45), (14, 43)),
        ((8, 48), (9, 48), (10, 47), (12, 45), (13, 45), (14, 43)))  # (마지막 마디의 16분 칸, 탐)
CRASH = 49


def link(seed: str, bar: int, kind: str, before: tuple[Ways, ...] = ()) -> Ways:
    """bar마디(0부터)에서 kind 구간으로 넘어가는 방법. 같은 곡의 같은 자리는 늘 같다. before: 바로 앞자리와 앞 후렴의 방법이면 다른 것으로"""
    r, odds = Random(f"{seed}:link:{bar}:{kind}"), BIG if kind == "chorus" else SMALL
    way: Ways = frozenset()
    for _ in range(20):
        way = frozenset(w for w, p in odds.items() if r.random() < p)
        if way not in before and not {"rise", "swell"} <= way and (way or kind != "chorus"):
            break
    return way


def hits(seed: str, bar: int, way: Ways, big: bool) -> list[tuple[int, float, int]]:
    """bar마디로 넘어갈 때 치는 심벌과 탐 [(드럼, 박, 세기)]"""
    out = [(CRASH, bar * 4.0, 114 if big else 102)] if "crash" in way else []
    return out + [(p, bar * 4 - 4 + at * .25, 68 + at) for at, p in (Random(f"{seed}:{bar}:toms").choice(TOMS) if "toms" in way and bar else ())]


__all__ = ["CRASH", "TOMS", "Way", "Ways", "hits", "link"]
