"""장르 · 분위기에 맞는 네 마디 코드 진행 후보.

progressions.json: MidiCaps(13만 8천 곡의 조성 · 코드 · 장르 · 분위기)와 WaivOps NRG-CP(댄스 진행 3만 개)에서 되풀이되는 네 마디 진행
122개를 골라, 장르마다 얼마나 흔한지와 분위기 점수를 적은 것 (표만 CC BY-SA 4.0, 출처는 README).
분위기 점수는 장르를 맞춘 뒤 분위기 곡에 코드가 얼마나 더 나오나를 네 마디 합한 것이다. 곡을 반으로 갈라 재도 같게 나왔다
(상관 0.91 이상, 단조의 애틋함만 0.57 — 2026-12-26).
"""

from __future__ import annotations

import json
import math
from functools import cache
from pathlib import Path
from typing import Literal, get_args

Mood = Literal["어두움", "몽환", "잔잔함", "신남", "밝음", "웅장함", "애틋함"]
MOODS: tuple[str, ...] = get_args(Mood)
GENRE = {"trap": "힙합", "boombap": "힙합", "lofi": "힙합", "kpop": "K-POP", "pop": "팝", "rnb": "R&B", "rock": "록", "house": "하우스"}
COMMON = 0.2  # 흔한 진행을 얼마나 앞세우나. 크게 하면 분위기와 상관없이 같은 진행만 나온다


@cache
def bank() -> dict[str, dict]:
    return json.loads(Path(__file__).with_name("progressions.json").read_text(encoding="utf-8"))["progressions"]


def ranked(mode: str, moods: list[str], style: str | None) -> list[str]:
    """그 조성(major · minor)의 진행을 분위기 · 장르에 맞는 순서로. 시작하는 마디만 다른 것은 앞선 하나만."""
    genre = GENRE.get(style or "")

    def score(row: dict) -> float:
        common = row["genres"][genre] if genre else row["songs"]
        return sum(row["moods"][m] for m in moods) + COMMON * math.log(common + 1)

    out, seen = [], set()
    for name in sorted((n for n, row in bank().items() if row["mode"] == mode), key=lambda n: -score(bank()[n])):
        bars = name.split()
        turn = min(tuple(bars[i:] + bars[:i]) for i in range(4))
        if turn not in seen:
            seen.add(turn)
            out.append(name)
    return out
