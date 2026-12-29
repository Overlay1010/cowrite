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
from random import Random
from typing import Literal, get_args

Mood = Literal["어두움", "몽환", "잔잔함", "신남", "밝음", "웅장함", "애틋함"]
MOODS: tuple[str, ...] = get_args(Mood)
GENRE = {"trap": "힙합", "boombap": "힙합", "lofi": "힙합", "melodic": "힙합", "rage": "힙합", "plugg": "힙합", "jersey": "힙합", "kpop": "K-POP", "pop": "팝", "rnb": "R&B", "rock": "록", "house": "하우스",
         "kpop_hiphop": "힙합", "synthpop": "팝", "ballad": "팝", "acoustic": "팝", "trapsoul": "R&B"}  # 나머지 갈래는 자료에 따로 없어 harmonize.GENRE_LOOPS의 틀로
COMMON = 0.2  # 흔한 진행을 얼마나 앞세우나. 크게 하면 분위기와 상관없이 같은 진행만 나온다

RARE = 2.0  # 그 장르의 진행 절반보다 드문 것은 뒤로: 곡이 적으면 분위기 점수가 들쭉날쭉해 K-POP 23곡뿐인 진행이 1등이었고, 흔한 vi IV I V가 더 좋았다 ([듣기107])
CHANCE = 0.6  # 곡마다 순서를 바꾸는 폭. 분위기 점수는 대개 -1 ~ 1


@cache
def bank() -> dict[str, dict]:
    return json.loads(Path(__file__).with_name("progressions.json").read_text(encoding="utf-8"))["progressions"]


def ranked(mode: str, moods: list[str], style: str | None, seed: str | None = None) -> list[str]:
    """그 조성(major · minor)의 진행을 분위기 · 장르에 맞는 순서로.
    seed를 주면 비슷하게 어울리는 것끼리 곡마다 순서가 바뀐다: 같은 말이면 늘 같은 코드가 1등이었다 (2026-12-28)."""
    genre = GENRE.get(style or "")

    def score(name: str) -> float:
        row = bank()[name]
        chance = CHANCE * Random(f"{seed}:{name}").random() if seed else 0
        return sum(row["moods"][m] for m in moods) + COMMON * math.log((row["genres"][genre] if genre else row["songs"]) + 1) + chance - RARE * rare(name, style)

    return sorted((n for n, row in bank().items() if row["mode"] == mode), key=lambda n: -score(n))


@cache
def rare(name: str, style: str | None) -> bool:
    """그 장르(없으면 전체)에서 진행 절반보다 드문가"""
    genre = GENRE.get(style or "")
    songs = {n: row["genres"][genre] if genre else row["songs"] for n, row in bank().items()}
    return songs[name] < sorted(songs.values())[len(songs) // 2]


def turn(name: str) -> tuple[str, ...]:
    """시작하는 마디만 다른 진행끼리 같은 값"""
    bars = name.split()
    return min(tuple(bars[i:] + bars[:i]) for i in range(4))
