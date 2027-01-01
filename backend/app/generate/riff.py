"""메인 루프: 곡의 얼굴이 되어 도는 짧은 가락 (올린 것이 메인 루프가 아닐 때 앱이 짓는다).

"저건 보컬라인인거같고 힙합이나 어떤 노래든 메인 루프같은게 있잖아?" (2026-12-24) — 벨 · 플럭이 코드 음을 차례로 짚기만 해서 기억할 가락이 없었다.
- 한 마디짜리 짧은 멜로디를 먼저 정하고 네 마디 동안 되풀이하다 끝만 바꾼다. 리듬만 되풀이하고 음은 새로 뽑았더니 "일단 멜로디가 다별로야"
  (2026-12-29): 같은 자리에 같은 음이 되돌아오는 비율이 앱 43% · 사람 75%였다. 음의 모양과 리듬은 여러 곡이 같이 쓰는 것에서 따로 골라 새로 짝짓는다 (riffs.json, scripts/build_riffs.py)
- 후보를 여러 개 지어 벌스에서 고른다: 코드에 덜 부딪히고, 좁은 폭에서 움직이고, 노래가 쉬는 자리에서 더 많이 치는 것
- 분위기를 말하면 리듬 줄을 조금씩 고친 후보를 지어, 그 분위기의 곡이 치는 모양(치는 수 · 길이 · 엇박 · 같은 음 · 빈 곳)에 가까운 것을 고른다 (moods.py)
- 고른 가락(칸 · 길이 · 음)은 곡에 적어 두고(BandPlan.riff) 구간마다 같은 가락을 친다. 코드가 바뀌면 부딪히는 음만 가까운 코드 음으로
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from functools import cache
from math import log2
from pathlib import Path
from random import Random

from app.generate import moods as feel
from app.generate.hands import LONG, LOWEST as LEFT_END, Under, flowing, human_hands, sung_over, two_hands
from app.generate.jpop import BAR, _Band, _note
from app.generate.melody import STEP, copied
from app.generate.sheet import SLOW, SOFT
from app.harmony.analyze import KeyInfo, is_line
from app.harmony.reharm import INTERVALS
from app.harmony import ChordSpan
from app.models.phrase import Phrase
from app.models.project import Note, Project, Track

Riff = list[tuple[int, int, int]]  # (네 마디 안 16분 칸, 누르는 칸, 음)
# "어두운게 아닌거같은데 너무 밝게 느껴져" ([듣기103]): 5음 음계에는 반음이 없어 어둡게 들릴 수가 없었다. 사람이 만든 단조 루프는 움직임의 15 ~ 25%가 반음
# 높이는 그대로 둔다: "높고 낮음은 상관없는데", 실제 곡도 어두운 곡이 더 낮지 않다
MAJOR = (0, 2, 4, 5, 7, 9, 11)
DARK, DARK_STEPS = (0, 2, 3, 5, 7, 8, 10), .25  # 자연단음계 · 바라는 반음 비율
STEPS = (-2, -1, -1, -1, 0, 1, 1, 1, 2)  # 5음 음계에서 몇 칸 움직이나
TAKES = 240
MOODY_TAKES = 1200
ALSO = .3  # 분위기를 말했을 때 아래 음을 더하는 기본 비율. 사람 루프의 가운데값은 한 번에 1.85음
SPREAD = .8  # 사람 곡의 표준편차의 몇 배까지 그 분위기의 가운데에서 벗어나나
LOWEST = 62  # 음역의 바닥 (겹음의 아랫음은 더 내려갈 수 있다). 이보다 낮으면 건반 · 베이스와 높이가 겹친다 ("음역대가 베이스건반 다 비슷한거같은데")
HELD = 1.0  # 박. 이보다 길게 누르는 음은 코드 음으로
LOCK = 3.0  # 점. 밴드가 치지 않는 자리에서 혼자 치는 음의 비율마다 깎는다 (K-POP · 팝)
MOODED = 3.0  # 점. 장르 · 분위기의 모양(음 길이 · 엇박 …)에서 벗어난 만큼. 1이면 어두운 곡과 밝은 곡의 음 길이가 같아졌다
KEEP = 3.0  # 점. 코드에 맞추느라 되풀이하던 음이 바뀌는 비율마다 깎는다
# 네 마디의 짜임과 무게(%): 샘플팩의 요즘 곡 82개를 센 비율. 넷 다 다른 것(6%)은 귀에 남지 않아 ABCA로
FORMS = {"AAAA": 52, "ABAB": 21, "AAAB": 11, "ABAC": 5, "ABCA": 6}
# 정해 두지 않으면 마디에 세 번만 치는 심심한 것이 코드에 덜 부딪혀 늘 뽑혔다. 샘플팩 92개의 아래 · 가운데 · 위 4분의 1은 3 · 4.4 · 6번, 4 · 5 · 5가지
BUSY, KINDS = (3, 7), (4, 4, 4, 5, 5)  # 마디에 가장 적게 · 많이 치는 수 (그 사이에서는 장르 · 분위기의 모양대로)
CHOICES = 40  # 곡마다 이만큼의 모양만 놓고 고른다. 다 놓고 고르면 점수가 좋은 몇 개만 나온다
PACE = 1.35  # 샘플팩의 멜로디는 원래 빠르기에서 이만큼까지만 (더 벗어나면 다른 멜로디로 들린다)
KEPT = .8  # 음을 이만큼은 그대로 칠 수 있어야 쓴다
KEPT_HANDS = .7  # 두 손 건반은 화음 · 왼손까지 같은 코드로 옮기니 조금 더 바꿔도 된다. .8이면 곡마다 몇 개만 남아 같은 연주가 되풀이됐다
SUITED = 40  # 가장 맞는 이만큼 가운데 곡마다 하나. 여덟 개로 좁히니 장르가 달라도 같은 멜로디가 되풀이해 나왔다
HANDS_TOP = 91  # 피아노 멜로디의 맨 위 (사람 연주의 4분의 3이 이 아래)
HANDS_FEW = 8  # 네 마디에 이보다 적으면 (두 배로 늘어난 느린 연주) 멜로디로 안 들린다
HANDS_BOTH = 3.0  # 초당. 화음 · 왼손까지 합쳐. 여기에 음계로 잇는 음이 더 붙는다
HANDS_LOW = 65  # 두 손 건반의 멜로디가 이 아래로 자주 내려가면 화음에 묻힌다
HANDS_BUSY = 2.5  # 초당. 두 손 건반의 멜로디는 이보다 성긴 것만 (사용자의 피아노 곡은 화음까지 합쳐 초당 .5 ~ 2.9번)
BRUSH = .5  # 박. 어두운 가락은 이만큼 짧은 음이면 코드 음과 반음으로 스쳐도 둔다


@dataclass(frozen=True)
class Voice:
    """장르의 메인 루프 소리와 리듬. 두 마디 = 32칸 (x 치기 · - 이어 누름)"""

    program: int
    low: int
    volume: int
    pan: int
    sample: str  # program 말고 닮아야 할 소리 (sheet.py Part.sample과 같음)
    rows: tuple[str, ...]
    half: bool = False
    tone: dict[str, int] = field(default_factory=dict)  # 바라는 소리 성격 (sheet.py Part.tone과 같음)
    hands: bool = False  # 멜로디만이 아니라 화음 · 왼손까지 한 사람이 친다 (hands.py). 건반 반주를 따로 깔지 않는다


# 드릴의 가락은 리듬으로 튀지 않는다 — 엇박은 드럼과 808의 몫. 사람이 만든 드릴 가락 27개를 재니 모두 첫 박에서 시작하고, 마디당 1 ~ 4번(가운데 2),
# 한 음을 두 박쯤 누르며, 음은 3 ~ 5가지, 3칸 간격(엇박)은 거의 없었다. 앱은 마디당 4번 · 반 박 · 6가지 · 37%가 3칸 간격이었다 ("멜로디가 드릴답지 않은거같은데", 2026-12-29)
HELD_ROWS = ("x-------x-------x-------x-------", "x---------------x-------x-------", "x-------x---x---x-------x---x---", "x---x---x-------x---x---x-------",
             "x---x---x---x---x---x---x-------", "x-----------x---x-----------x---", "x---------------x---x---x-------")
RUN_ROWS = ("x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-", "x-x-x---x-x-x---x-x-x---x-x-x---", "x-x-x-x-x-------x-x-x-x-x-------", "x-x-xxx-x-x-x---x-x-xxx-x-x-x---")
DRILL_NOTES = (0, 2, 3, 7, 8)  # 으뜸음에서 반음 수. 반음으로 붙은 두 쌍(2-3 · 7-8)이 드릴의 어두운 움직임
DRILL_BEST = 6  # 가장 맞는 이만큼 가운데 곡마다 하나. 코드에 덜 묶이니 늘 1등만 쓰면 같은 가락이 나왔다
# 네 마디의 짜임과 무게(%): 샘플팩의 드릴 18곡 가운데 15곡이 한 마디나 두 마디를 음까지 그대로 되풀이한다. 앱은 두 마디 뒤에 늘 음을 바꿔 같은 음이 되돌아오는 비율이 29%였다 (2026-12-29)
DRILL_FORMS = {"same": 60, "bar": 22, "tail": 13, "answer": 5}
RUNNING = .22  # 오래 울리는 악기가 달리는 가락을 칠 비율. 금방 꺼지는 악기(피아노 · 벨 …)는 이것의 두 배

VOICES = {
    "trap": Voice(11, 72, 94, 10, "", (
        "x--x--x-----x---x--x--x---------", "x-----x-----x---x---x---x-------", "x---x---x--x----x---x---x-----x-",
        "....x---x---x---x-------x---x---", "x-x---x---x-----x-x---x-----x---"), half=True, tone={"bright": 2, "long": 4, "wide": 4, "rough": 2}),
    "kpop": Voice(81, 67, 92, 12, "pluck", (
        "x.x..x.x..x.x...x.x..x.x..x..x.x", "x..x..x...x..x..x..x..x...x.x.x.", "..x..x..x..x..x...x..x..x.x.x...",
        "x..x.x..x..x.x..x..x.x..x......."), tone={"bright": 5, "long": 3, "wide": 5, "rough": 3}),
    "pop": Voice(81, 67, 86, 12, "pluck", (
        "x..x..x...x.x...x..x..x.........", "x.x.x..x..x-....x.x.x..x..x.x...", "..x.x.x...x.x-....x.x.x...x---..",
        "x...x..x..x-....x...x..x..x.x-.."), tone={"bright": 3, "long": 4, "moving": 3, "wide": 3, "rough": 1}),
    "rnb": Voice(27, 64, 99, 20, "", (
        "..x.x--x----x.x.x-----..x.x-....", "x--x--x-..x.x-..x--x--------x.x.", "....x.x-x---........x.x-x-x---..")),
    "house": Voice(81, 67, 90, 12, "pluck", (
        "x..x..x...x.x...x..x..x.........", "..x..x..x..x....x..x..x...x..x..", "x.x..x..x.......x.x..x..x..x.x..", "...x..x...x..x.....x..x...x-...."),
        tone={"bright": 4, "long": 2, "wide": 4, "rough": 2}),
    "drill": Voice(11, 70, 94, 10, "", (*HELD_ROWS, *RUN_ROWS), half=True, tone={"bright": 2, "long": 4, "wide": 4, "rough": 2}),
    "reggaeton": Voice(24, 64, 92, 14, "pluck", (
        "x..x..x.x..x..x-x..x..x.........", "x..x..x-....x.x.x..x..x-........", "..x..x..x..x....x..x..x-..x.x...", "x-..x-x...x.x...x-..x-x-........"),
        tone={"bright": 4, "long": 3, "wide": 3, "rough": 2}),
    # 힙합의 갈래 (hiphop.py). hands = 멜로디에 화음과 왼손을 붙인 두 손 건반 (hands.py)
    "melodic": Voice(0, 74, 98, 0, "", (
        "x-----x---x-----x-------x-------", "x-------x-x-----x-----x---------", "..x---x-x-------..x---x---------", "x---x---x-------x-------x---x---", "x-x-x-------x---x-----------x---", "....x---x-x-----x-------x-------"), half=True, hands=True),
    "boombap": Voice(0, 71, 96, 0, "", (
        "x..x--..x.x-....x..x--..........", "..x.x--..x--....x..x..x-........", "x--x..x-....x.x-x--x..x---......", "....x.x-x--x--......x.x-x---...."), hands=True),
    "rage": Voice(81, 69, 92, 0, "", (
        "x.x.x.x.x.x.x.x.x.x.x.x.x.x.x.x.", "x--x--x-x--x--x-x--x--x-x--x--x-", "x-x-..x-x-x-..x-x-x-..x-x-x-x-x-", "x---x-x-x---x-x-x---x-x-x-x-x---", "x-xxx-x-x-xxx-x-x-xxx-x-x-x-x-x-"), half=True,
        tone={"bright": 5, "long": 3, "wide": 5, "rough": 4}),
    "plugg": Voice(11, 71, 90, 10, "", (
        "x---x-x---x-x---x---x-x-x-------", "x-x---x-x---x---x-x---x---------", "..x-x---x-x-----..x-x---x---x---", "x-----x-x-x-----x-----x---x-----"), half=True, tone={"bright": 3, "long": 3, "wide": 4, "rough": 1}),
    "jersey": Voice(81, 69, 90, 12, "pluck", (
        "x..x..x...x..x..x..x..x.........", "x.x.x..x..x.x...x.x.x..x..x-....", "..x..x..x..x..x...x..x..x-......", "x-..x-.x..x-..x.x-..x-.x........"), tone={"bright": 4, "long": 2, "wide": 4, "rough": 2}),
    "afrobeats": Voice(27, 64, 99, 20, "", (
        "x..x.x..x.x..x..x..x.x..x-......", "x.x..x.x..x.x...x.x..x.x..x-....", "...x..x.x..x..x....x..x.x-......", "x..x..x...x.x...x..x..x-..x.x...",
        "x-....x.x..x....x-....x.x.x-....", "..x.x..x..x.x.....x.x..x-.......", "....x.x.x-......x.x...x.x-......"),
        tone={"bright": 3, "long": 3, "wide": 3, "rough": 1}),
    # K-POP · 팝 · R&B · 하우스의 갈래와 트랩 록 (kinds.py)
    "kpop_hiphop": Voice(81, 67, 92, 8, "", (
        "x-x---x-x-------x-x---x-x---x---", "x--x--x-........x--x--x-x-x-....", "..x-x-x-..x-x---..x-x-x-..x-x-x-", "x-x-x---x-x-x---x-x-x-x-x-------"), half=True, tone={"bright": 4, "long": 2, "wide": 4, "rough": 4}),
    "synthpop": Voice(81, 69, 90, 12, "pluck", (
        "x.x.x.x.x.x.x.x.x.x.x.x.x.x.x.x.", "x-x-..x-x-..x-..x-x-..x-x-......", "x--x--x-x--x--x-x--x--x-x-......", "x...x.x.x...x.x.x...x.x.x-......"), tone={"bright": 4, "long": 3, "wide": 5, "rough": 2}),
    "ballad": Voice(0, 72, 98, 0, "", (
        "x---x-x-x-------x---x-x-x---x---", "x-----x-x---x---x-----x-x-------", "....x-x-x---x-------x-x-x-------", "x---x---x-x-x---x-------x---x---"), hands=True),
    "acoustic": Voice(24, 64, 96, 0, "", (
        "x..x..x.x.x.x...x..x..x.x-......", "x.x.x.x.x.x.x.x.x.x.x.x.x-......", "x...x.x...x.x-..x...x.x.x-......", "..x.x.x-..x.x-....x.x.x.x---....")),
    "trapsoul": Voice(27, 64, 96, 18, "", (
        "x-----x-x-------x-----x---x-----", "....x-x-x-------....x-x-x---x---", "x---x-----x-----x---x-------x---", "x-x-------x-----x-x---x---x-----"), half=True, tone={"bright": 2, "long": 4, "moving": 3, "wide": 4, "rough": 1}),
    "neosoul": Voice(4, 71, 98, 0, "", (
        "x..x--..x.x-....x..x..x-........", "..x.x-x-x--.....x.x-x--..x---...", "x--x..x-..x-....x--x..x.x---....", "....x.xx--x-........x.x-x--x--..", "x-..x.x-x-......x-..x.x.x---...."), hands=True),
    "deephouse": Voice(81, 67, 86, 14, "", (
        "x.....x...x.....x.....x.........", "..x..x....x.....x..x......x-....", "x--...x-....x...x--...x-........", "....x..x..x.........x..x..x-...."), tone={"bright": 2, "long": 3, "wide": 4, "rough": 1}),
    "techhouse": Voice(81, 67, 86, 10, "pluck", (
        "x..x..x.........x..x..x...x.....", "..x...x..x........x...x..x..x...", "x.x.......x.....x.x.......x..x..", "......x..x..x.........x..x......"), tone={"bright": 3, "long": 1, "wide": 3, "rough": 3}),
    "amapiano": Voice(12, 69, 92, 14, "12", (
        "x..x..x.........x..x..x...x.....", "....x..x..x...x.....x..x..x.....", "x.....x..x..x...x.....x..x......", "..x...x...x.x.....x...x...x....."), tone={"bright": 3, "long": 2, "wide": 3, "rough": 1}),
    "ukgarage": Voice(81, 69, 88, 12, "pluck", (
        "x..x..x...x..x..x..x..x.........", "..x..x..x.....x...x..x..x.x.....", "x.x...x..x.x....x.x...x..x-.....", "...x..x..x..x......x..x..x..x-.."), tone={"bright": 4, "long": 2, "wide": 4, "rough": 2}),
    "traprock": Voice(27, 62, 104, 0, "", (
        "x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-", "x---x-x-x---x-x-x---x-x-x---x---", "x-x-x---x-x-x---x-x-x-x-x-------", "x-----x-x---x---x-----x-x-------"), half=True),
}


def played_like(style: str, sound: str | None, single: bool) -> str:
    """메인 루프를 그 악기답게 치는 장르의 Voice. 건반이면 두 손으로, 두 손 건반 장르에서 다른 악기가 뽑히면 한 줄로"""
    keys, own = sound in feel.KEYBOARDS, VOICES[style]
    if not sound or keys == own.hands or keys and single:
        return style
    return ("melodic" if own.half else "boombap") if keys else ("trap" if own.half else "rnb")


def _hits(row: str) -> list[tuple[int, int]]:
    out = []
    for i, ch in enumerate(row):
        if ch == "x":
            held = 1
            while i + held < len(row) and row[i + held] == "-":
                held += 1
            out.append((i, held))
    return out


def _stage(style: str, project: Project, chords: list[ChordSpan], kinds: list[str]) -> _Band:
    """드릴의 메인은 올린 화음과 스쳐도 둔다: 노래가 아닌 화음까지 피하다가 어두운 반음이 다 사라졌다 (고른 줄 18% → 친 것 6%, 2026-12-30)"""
    z = _Band(project, chords, kinds)
    if style == "drill":
        sung = {id(n) for t in project.tracks if is_line(t) for n in t.notes}
        z.tune = [n for n in z.tune if id(n) in sung]
    return z


def _tones(c: ChordSpan) -> set[int]:
    return {(c.root + i) % 12 for i in INTERVALS.get(c.quality, (0, 4, 7))}  # type: ignore[operator]


def _dark(riff: Riff) -> bool:
    """어두운 음계로 지은 가락인가: 윗가락에 반음으로 붙은 두 음이 있다 (5음 음계에는 없다)"""
    top = {max(p for a, _, p in riff if a == at) % 12 for at, _, _ in riff}
    return any((p + 1) % 12 in top for p in top)


def _settled(pitch: int, chord: ChordSpan, length: float, dark: bool = False, drill: bool = False) -> int:
    """drill: 코드 밖의 음도 길게 누른다 (2음 · b6음이 화음과 스치는 것이 드릴의 어두움이다. Know Better는 2음과 b3음을 두 박씩 오간다). 장화음의 근음 · 3음과 부딪히는 것만 그 음으로 (bII 위의 2음은 틀린 음으로 들린다).
    dark: 짧은 음은 코드 음과 반음으로 스쳐도 둔다. 반주가 치는 코드 음과 반음으로 붙거나(maj7 코드의 근음도) 길게 누르는데 코드 밖인 음은 가까운 코드 음으로"""
    tones = _tones(chord)
    if drill:
        off = (pitch - chord.root) % 12 if (chord.root + 4) % 12 in tones and length > BRUSH else 0  # type: ignore[operator]
        return pitch - 1 if off in (1, 5) else pitch + 1 if off == 3 else pitch
    clear = {t for t in tones if not any((t - x) % 12 in (1, 11) for x in tones)}
    if pitch % 12 in clear or (dark and length <= BRUSH) or (length < HELD and not any((pitch - t) % 12 in (1, 11) for t in tones)):
        return pitch
    return next(p for d in range(1, 7) for p in (pitch - d, pitch + d) if p % 12 in (clear or tones))


def _rubs(pitch: int, start: float, length: float, tune: list[Note]) -> float:
    return sum(max(0.0, min(start + length, n.start + n.duration) - max(start, n.start)) for n in tune if (n.pitch - pitch) % 12 in (1, 11))


def _shape(line: Riff) -> dict[str, float]:
    """두 마디(32칸) 가락의 모양. 재는 법은 사람 곡을 잴 때와 같다 (scripts/build_moods.py)"""
    held = sorted(h for _, h, _ in line)
    return {"hits": len(line) / 2, "length": held[len(held) // 2] / 4, "off": sum(at % 4 != 0 for at, _, _ in line) / len(line),
            "same": sum(a[2] == b[2] for a, b in zip(line, line[1:])) / max(1, len(line) - 1), "gap": 1 - sum(held) / 32}


def _goal(voice: Voice, moods: list[str]) -> dict[str, float]:
    """그 장르의 리듬 줄들에서 분위기만큼 옮긴 모양"""
    usual = [_shape([(at, held, 0) for at, held in _hits(row)]) for row in voice.rows]
    usual_same = .2  # 사람 곡의 가운데값 (줄에는 음이 없다)
    return {k: (usual_same if k == "same" else sum(u[k] for u in usual) / len(usual)) + feel.lean(moods, k) for k in feel.SHAPE}


def _reshaped(row: str, goal: dict[str, float], r: Random) -> list[tuple[int, int]]:
    """리듬 줄을 몇 군데 고친다: 치는 자리를 더하거나 빼고, 음을 다음 음까지 잇거나 짧게 끊는다"""
    at = {i for i, _ in _hits(row)}
    for _ in range(r.randrange(7)):
        at ^= {r.randrange(0, 32, r.choice((1, 2, 2, 4)))}
    spots = sorted(at) if len(at) >= 4 else [i for i, _ in _hits(row)]
    full = r.random()  # 이 후보가 음을 얼마나 이어 치나
    out = []
    for a, b in zip(spots, [*spots[1:], 32]):
        out.append((a, b - a if r.random() < full else min(b - a, r.choice((1, 2, 2, 3)))))
    return out


@dataclass(frozen=True)
class Shape:
    """곡마다 정하는 멜로디의 생김새. 후보마다 정하면 점수가 늘 비슷한 것을 골라 곡이 다 같은 높이에서 같은 모양으로 오르내렸다 ("멜로디랑 음 리듬도 달라져야지" 2026-12-28)"""

    form: str  # 네 마디의 짜임 (FORMS)
    shift: int  # 반음. 악기 자리에서 위 · 아래로
    kinds: int  # 네 마디에 몇 가지 음을 쓰나
    turns: dict[int, list[tuple[int, ...]]]  # 음 수 → 쓸 수 있는 모양 (첫 음에서 음계로 몇 칸)


@cache
def _habits() -> tuple[dict[int, list[tuple[int, tuple[int, ...]]]], list[tuple[int, tuple[int, ...]]]]:
    """여러 곡이 같이 쓰는 한 마디의 (음 수 → 모양들), 리듬들. 앞은 쓴 곡 수"""
    data = json.loads(Path(__file__).with_name("riffs.json").read_text(encoding="utf-8"))
    shapes: dict[int, list[tuple[int, tuple[int, ...]]]] = {}
    for count, shape in data["shapes"]:
        shapes.setdefault(len(shape), []).append((count, tuple(shape)))
    return shapes, [(count, tuple(row)) for count, row in data["rhythms"]]


def _often(options: list[tuple[int, tuple[int, ...]]], r: Random) -> tuple[int, ...]:
    """흔한 것을 조금 더 자주"""
    return r.choices([x for _, x in options], [n ** .5 for n, _ in options])[0]


def _shape_of(r: Random) -> Shape:
    turns = {n: [_often(options, r) for _ in range(CHOICES)] for n, options in _habits()[0].items()}
    return Shape(r.choices(list(FORMS), list(FORMS.values()))[0], r.choice((-7, -4, 0, 0, 3)), r.choice(KINDS), turns)


def _walk(count: int, size: int, same: float, leap: float, r: Random) -> list[int]:
    i, line = r.randrange(1, size - 1), []
    for _ in range(count):
        line.append(i)
        if r.random() >= same:
            step = r.choice((-4, -3, 3, 4)) if r.random() < leap else r.choice([s for s in STEPS if s])
            i = max(0, min(size - 1, i + (step if 0 <= i + step < size else -step)))
    return line


def _bar(voice: Voice, goal: dict[str, float], r: Random) -> list[tuple[int, int]]:
    """한 마디의 리듬: 장르의 줄에서 반, 여러 곡이 쓰는 리듬에서 반"""
    if r.random() < .5:
        first = r.choice((0, 16))
        spots = [(at - first, min(held, first + 16 - at)) for at, held in _reshaped(r.choice(voice.rows), goal, r) if first <= at < first + 16]
        if len(spots) >= 2:
            return spots
    at, full = _often(_habits()[1], r), r.random()
    return [(a, b - a if r.random() < full else min(b - a, r.choice((1, 2, 2, 3)))) for a, b in zip(at, [*at[1:], 16])]


def _turn(count: int, shape: Shape, r: Random) -> list[int]:
    """count개 음의 모양. 표에 없는 길이는 짧은 모양을 처음 음에서 다시 시작해 잇는다"""
    line: list[int] = []
    while count - len(line) > 2:
        size = max(n for n in shape.turns if n <= count - len(line))
        line += r.choice(shape.turns[size])
    return line + [line[0] if line else 0] * (count - len(line))


def _phrase(voice: Voice, key: KeyInfo, goal: dict[str, float], r: Random, dark: bool, shape: Shape) -> Riff:
    """짧은 멜로디 A를 짜임대로 되풀이한다. 반은 넷째 마디의 끝 한두 음을 바꿔 다음 바퀴로 넘긴다"""
    tonic = key.tonic - 3 * (dark and key.mode == "major")  # 장조 곡의 어두운 루프는 나란한 단조로
    steps = MAJOR if key.mode == "major" and not dark else DARK
    scale = sorted(p for p in range(voice.low, voice.low + 15) if (p - tonic) % 12 in steps)
    inside = lambda i: max(0, min(len(scale) - 1, i))  # noqa: E731
    base, bars = r.randrange(len(scale)), {}
    for name in sorted(set(shape.form)):
        spots = bars["A"][0] if name != "A" and r.random() < .6 else _bar(voice, goal, r)  # 다른 마디도 리듬은 자주 같다
        turn = _turn(len(spots), shape, r)
        start = max(-min(turn), min(len(scale) - 1 - max(turn), base + (0 if name == "A" else r.choice((-2, -1, 1, 2)))))  # 모양이 음역 안에 들게
        bars[name] = spots, [inside(start + i) for i in turn]
    line = [(n, spots, list(turn)) for n, name in enumerate(shape.form) for spots, turn in (bars[name],)]
    if r.random() < .5:
        last = line[3][2]
        for k in range(len(last) - r.choice((1, 1, 2)), len(last)):
            last[k] = inside(last[k] + r.choice((-2, -1, 1, 2)))
    return [(at + 16 * n, held, scale[i]) for n, spots, turn in line for (at, held), i in zip(spots, turn)]


def _drill(voice: Voice, key: KeyInfo, own: Random, seed: str, brief: bool) -> list[Riff]:
    """드릴의 가락 후보: 리듬과 쓰는 음은 곡마다 하나로 정하고, 후보끼리는 음의 순서만 다르다"""
    rows = RUN_ROWS if own.random() < RUNNING * (1 + brief) else HELD_ROWS
    row = own.choices(rows, [1 / row.count("x") for row in rows])[0]  # 사람 드릴은 마디에 두 번쯤 친다
    spots, tonic = _hits(row), key.tonic - 3 * (key.mode == "major")
    notes = {*DRILL_NOTES, *own.choice(((), (5,), (10,), (11,)))}
    scale = sorted(p for p in range(voice.low, voice.low + 15) if (p - tonic) % 12 in notes)
    size = min(len(scale), own.choice((4, 5, 5, 6)))
    first = own.randrange(min(3, len(scale) - size + 1))
    scale, leap, form = scale[first:first + size], own.choice((0, .1, .25)), own.choices(list(DRILL_FORMS), list(DRILL_FORMS.values()))[0]
    if form == "bar" and row[16] == "x":  # 한 마디를 네 번
        spots = [(at + b, min(held, 16 - at)) for b in (0, 16) for at, held in spots if at < 16]
    out = []
    for k in range(TAKES):
        r = Random(f"{seed}:{k}")
        line = _walk(len(spots), size, 0, leap, r)
        if form == "bar" and row[16] == "x":
            line = line[:len(spots) // 2] * 2
        again = _walk(len(spots), size, 0, leap, r) if form == "answer" else [*line[:-1], max(0, min(size - 1, line[-1] + r.choice((-1, 1))))] if form == "tail" else line
        out.append([(at + 32 * n, held, scale[i]) for n, part in enumerate((line, again)) for (at, held), i in zip(spots, part)])
    return out


def _off_goal(riff: Riff, goal: dict[str, float]) -> float:
    now = _shape([x for x in riff if x[0] < 32])
    return sum(((now[k] - goal[k]) / feel.WIDTH[k]) ** 2 for k in feel.SHAPE) / len(feel.SHAPE)


def _score(riff: Riff, z: _Band, step: float, drill: bool = False) -> float:
    pitches = [p for _, _, p in riff]
    moved = [abs(b - a) for a, b in zip(pitches, pitches[1:])]
    size = 64 * step
    points, dark, heard = 0.0, _dark(riff), []
    for lap in range(max(1, int(z.n * BAR // size))):
        for at, held, p in riff:
            t, length = lap * size + at * step, held * step
            q = _settled(p, z.at(t), length, dark, drill)
            heard.append(q)
            points -= KEEP * (q != p) + 2.0 * _rubs(q, t, length, z.tune)
            if z.tune and not any(n.start < t + .1 and n.start + n.duration > t + .1 for n in z.tune):
                points += 0.4  # 노래가 쉬는 자리
    points /= max(1, len(riff))
    if dark:
        turns = [abs(b - a) for a, b in zip(heard, heard[1:]) if a != b]
        points += (3 if drill else 1) * min(DARK_STEPS, sum(m == 1 for m in turns) / max(1, len(turns))) / DARK_STEPS
    if drill:  # 긴 음은 코드 음으로 옮겨져 같은 음이 이어지기 쉽다. 사람의 드릴 가락에는 되풀이가 거의 없다
        points -= 3 * sum(a == b for a, b in zip(heard, heard[1:])) / max(1, len(heard) - 1)
    width, kinds = max(pitches) - min(pitches), len(set(pitches))
    return points - 0.25 * (not 5 <= width <= 12) - 0.3 * (kinds < 3) - 0.02 * sum(m > 5 for m in moved) - 0.04 * sum(m == 0 for m in moved)


def _step(voice: Voice, tempo: float) -> float:
    return 0.125 if voice.half and tempo < SLOW else 0.25


def compose(style: str, project: Project, chords: list[ChordSpan], kinds: list[str], key: KeyInfo, moods: list[str] | None = None,
            low: int | None = None, beats: set[float] | None = None, brief: bool = False) -> Riff:
    """그 장르의 모양으로, moods를 주면 그 분위기만큼 옮겨서. low: 고른 악기의 자리. beats: 밴드가 치는 자리(네 마디 안의 박), 주면 거기에 맞물리게. brief: 금방 꺼지는 악기인가"""
    voice, z = VOICES[style], _stage(style, project, chords, kinds)
    step = _step(voice, project.tempo)
    said, moods = bool(moods), moods or []
    dark = "어두움" in moods
    seed = f"{project.id}:{project.version}:riff:{style}:{'·'.join(moods)}"
    own = Random(f"{seed}:shape")
    shape = _shape_of(own)
    if style == "drill":  # 높이 칠수록 샘플이 빨리 돌아 밝아진다. 사람의 드릴 윗가락은 가운데 음이 65인데 앱은 68이었다
        low, shape = LOWEST, replace(shape, shift=0)
    voice = replace(voice, low=max(LOWEST, (low or voice.low) + shape.shift + max(-5, min(5, round(feel.lean(moods, "height"))))))
    goal = {k: max(0.0, v + own.uniform(-1, 1) * SPREAD * feel.WIDTH[k]) for k, v in _goal(voice, moods).items()}  # 곡마다 촘촘하거나 성기게
    if style == "drill":
        return own.choice(sorted(_drill(voice, key, own, seed, brief), key=lambda d: -_score(d, z, step, drill=True))[:DRILL_BEST])
    drafts = [_phrase(voice, key, goal, Random(f"{seed}:{k}"), dark, shape) for k in range(MOODY_TAKES)]
    drafts = [d for d in drafts if _dark(d) == dark] or drafts  # 반음으로 붙은 두 음은 어두운 곡에 꼭 있고, 다른 곡에는 없게
    alone = lambda d: LOCK * sum(at * step not in beats for at, _, _ in d) / len(d) if beats else 0.0  # noqa: E731
    busy = max(BUSY[0], min(BUSY[1], goal["hits"]))
    plain = lambda d: abs(len(d) / 4 - busy) + max(0, shape.kinds - len({p for _, _, p in d}))  # noqa: E731
    near = sorted(drafts, key=lambda d: MOODED * _off_goal(d, goal) + alone(d) + 2 * plain(d))[:TAKES]  # 모양이 가까운 것들 가운데 곡에 맞는 것
    ranked = sorted(near, key=lambda d: MOODED * _off_goal(d, goal) + alone(d) + plain(d) - _score(d, z, step))
    best = next((d for d in ranked if not copied([_note(p, at * STEP, held * STEP, 90) for at, held, p in d])), ranked[0])  # 사람 곡의 멜로디와 여덟 음이 똑같이 이어지면 다음 것
    if not said:
        return best
    r, share = Random(seed), feel.lean(moods, "voices") + ALSO  # 센박부터 아래 음을 하나 더 (밝은 곡은 화음으로, 어두운 곡은 한 줄로)
    return sorted(best + [(at, held, p - r.choice((3, 4, 5, 7))) for at, held, p in best if r.random() < share * (1.3 if at % 4 == 0 else .7)])


def renote(style: str, project: Project, chords: list[ChordSpan], kinds: list[str], key: KeyInfo, riff: Riff) -> Riff:
    """riff의 리듬은 그대로 두고 음만 새로 (되풀이되던 마디는 새 음으로도 되풀이된다). 이 구간의 코드에 가장 맞는 것"""
    voice, z = VOICES[style], _stage(style, project, chords, kinds)
    step, dark, out = _step(voice, project.tempo), _dark(riff), []
    top = {at: (held, p) for at, held, p in sorted(riff, key=lambda x: x[2])}  # 겹친 음은 윗줄만
    units = [[(at - 16 * n, held, p) for at, (held, p) in sorted(top.items()) if 16 * n <= at < 16 * n + 16] for n in range(4)]
    steps = DARK if dark or key.mode == "minor" else MAJOR
    tonic = key.tonic - 3 * (dark and key.mode == "major")
    low, high = min(p for _, p in top.values()), max(p for _, p in top.values())
    scale = [p for p in range(low - 2, max(high, low + 7) + 5) if (p - tonic) % 12 in steps]
    for k in range(TAKES):
        r = Random(f"{project.id}:{project.version}:renote:{k}")
        shape, seen, line = _shape_of(r), {}, []
        for n, unit in enumerate(units):
            if (same := tuple(unit)) not in seen:
                turn = _turn(len(unit), shape, r)
                first = r.randrange(len(scale))
                seen[same] = [scale[max(0, min(len(scale) - 1, first + i))] for i in turn]
            line += [(at + 16 * n, held, p) for (at, held, _), p in zip(unit, seen[same])]
        if len({p for _, _, p in line}) >= 3 and sum(a[2] == b[2] for a, b in zip(line, sorted((at, *x) for at, x in top.items()))) <= len(line) / 3:
            out.append(line)
    out = [x for x in out if _dark(x) == dark] or out
    return max(out, key=lambda x: _score(x, z, step, style == "drill"), default=riff)


def _fitted(phrase: Phrase, low: int, key: KeyInfo, tempo: float, step: float, top: int = 127) -> tuple[Riff, Under] | None:
    """이 곡의 조 · 템포로 (멜로디, 그 밑의 화음 · 왼손). 빠르기가 맞지 않으면 None"""
    speed = tempo / phrase.tempo if phrase.tempo else 1.0
    times = min((.5, 1.0, 2.0), key=lambda f: abs(log2(f / speed)))  # 두 배 빠르게 적힌 곡(70과 140)은 반으로
    if not 1 / PACE <= times / speed <= PACE:
        return None
    grid = .25 * times / step
    line = [(at * grid, max(1, round(held * grid)), p) for at, held, p in phrase.notes if at * grid < 64]
    if any(at % 1 for at, _, _ in line):
        return None
    under = [(round(at * grid), max(1, round(held * grid)), p, root) for at, held, p, root in phrase.under if at * grid < 63.5]
    if grid < 1:  # 네 마디가 두 마디로 줄었으면 두 번
        size = int(64 * grid)
        line = [(at + again, held, p) for again in range(0, 64, size) for at, held, p in line]
        under = [(at + again, *rest) for again in range(0, 64, size) for at, *rest in under if at < size]
    home = key.tonic if phrase.mode == key.mode else key.tonic + (3 if key.mode == "minor" else -3)  # 나란한조
    shift = (home - phrase.tonic) % 12
    middle = sorted(p for _, _, p in line)[len(line) // 2]
    shift += 12 * round((max(low, LOWEST) + 6 - middle - shift) / 12)
    shift -= 12 * (max(p for _, _, p in line) + shift > top)
    down = shift - 12 * ((min((p for _, _, p, _ in under), default=0) + shift - LEFT_END) // 12)  # 멜로디를 올려도 왼손은 제자리에
    return [(int(at), held, p + shift) for at, held, p in line], [(at, held, p + down, (root + down) % 12) for at, held, p, root in under]


def _again(line: Riff) -> Riff:
    """앞 두 마디를 한 번 더 부르고 끝 반 마디 남짓만 원래대로 맺는다 (A A'). 네 마디를 내리 새 음으로 채운 멜로디는 귀에 남지 않는다"""
    head, tail = [x for x in line if x[0] < 32], [x for x in line if x[0] >= 32]
    same = {(at, p) for at, _, p in head} & {(at - 32, p) for at, _, p in tail}
    if len(head) < 4 or len(same) >= min(len(head), len(tail)) / 2:
        return line
    turn = min((at for at, _, _ in tail if at >= 32 + 20), default=64)  # 셋째 · 넷째 마디의 끝부분
    return sorted([*((at, min(held, 32 - at), p) for at, held, p in head), *((at + 32, min(held, turn - 32 - at), p) for at, held, p in head if at + 32 < turn), *(x for x in tail if x[0] >= turn)])


def singable(line: Riff, beat: float = 4) -> float:
    """따라 부르기 쉬운 정도 0 ~ 5: 두 마디를 되풀이하나, 좁은 음역에서 몇 음으로, 걷기와 뛰기를 섞어, 숨 쉴 긴 음이 있게 (샘플팩의 사람 멜로디 193개의 가운데 절반)"""
    head, tail = {(at, p) for at, _, p in line if at < 32}, {(at - 32, p) for at, _, p in line if at >= 32}
    pitches, moves = [p for _, _, p in line], [abs(a[2] - b[2]) for a, b in zip(line, line[1:])]
    walk = sum(m in (1, 2) for m in moves) / max(1, len(moves))
    return len(head & tail) / max(1, len(head | tail)) + (max(pitches) - min(pitches) <= 14) + (4 <= len(set(pitches)) <= 6) + (.25 <= walk <= .6) + (max(h for _, h, _ in line) >= 1.4 * beat)


def borrow(style: str, project: Project, chords: list[ChordSpan], kinds: list[str], key: KeyInfo, phrases: dict[str, Phrase], moods: list[str] | None = None,
           asked: bool = False) -> tuple[str, Riff, Under] | None:
    """샘플팩의 멜로디 미디 가운데 이 곡에 맞는 것 하나 (이름, 멜로디, 두 손 건반이면 그 밑의 화음 · 왼손). 코드에 맞추느라 음을 많이 바꿔야 하면 그 멜로디가 아니게 되므로 None.
    asked: 사용자가 이름을 말해 고른 것이면 많이 바꿔야 해도 쓴다"""
    voice, z = VOICES[style], _stage(style, project, chords, kinds)
    step, moods, fits = _step(voice, project.tempo), moods or [], []
    goal, lap = _goal(voice, moods), 64 * step * 60 / project.tempo  # lap = 네 마디(칸 64개)의 초
    laps = range(max(1, int(z.n * BAR // (64 * step))))
    for name in sorted(phrases):
        fitted = _fitted(phrases[name], voice.low, key, project.tempo, step, HANDS_TOP if voice.hands else 127)
        line, under = fitted or ([], [])
        if not line or "어두움" in moods and (phrases[name].mode == "major" or not _dark(line)) or "밝음" in moods and _dark(line):
            continue
        if voice.hands and not asked and (len(line) < HANDS_FEW or sum(p < HANDS_LOW for _, _, p in line) > len(line) / 6 or len({at for at, _, _ in line}) / lap > HANDS_BUSY
                                          or len({at for at, *_ in [*line, *under]}) / lap > HANDS_BOTH):
            continue
        spots = [(n * 64 * step + at * step, held * step, p) for n in laps for at, held, p in line]
        kept = sum((sung_over(p, t, length, z) if voice.hands else _settled(p, z.at(t), length, _dark(line), style == "drill")) == p and _rubs(p, t, length, z.tune) < (LONG if voice.hands else .2) for t, length, p in spots) / len(spots)
        if asked or kept >= (KEPT_HANDS if voice.hands else KEPT):
            fits.append((_score(line, z, step, style == "drill") - _off_goal(line, goal) / 2, name, line, under if voice.hands else []))
    if not fits:
        return None
    if voice.hands and not asked:
        fits = sorted(fits, key=lambda f: -singable(f[2], 1 / step))[:max(12, len(fits) * 2 // 3)]  # 귀에 안 남는 것은 뺀다
    r = Random(f"{project.id}:{project.version}:borrow")
    _, name, line, under = r.choice(sorted(fits, reverse=True)[:SUITED])
    if voice.hands and not under:  # 멜로디만 있는 미디면 화음 · 왼손은 다른 연주에서. 반주가 딸린 미디만 쓰니 열 곡 가운데 다섯이 같은 연주였다
        others = [f[1] for p in phrases.values() if p.under and (f := _fitted(p, voice.low, key, project.tempo, step))]
        others = [u for u in others if len({at for at, *_ in [*line, *u]}) / lap <= HANDS_BOTH]
        under = r.choice(others) if others else []
    if voice.hands and not asked:
        line = _again(line)
    return name, line, under


def play(style: str, riff: Riff, project: Project, chords: list[ChordSpan], kinds: list[str], new_id: str, under: Under | None = None) -> Track:
    """구간마다 가락 처음부터 다시. 후렴 바로 앞 반 마디는 밴드와 같이 멈춘다. under: 두 손 건반이 옮겨 칠 사람의 화음 · 왼손"""
    voice, z = VOICES[style], _stage(style, project, chords, kinds)
    z.varied = True
    step = _step(voice, project.tempo)
    bars = round(64 * step / BAR)  # 가락 한 바퀴의 마디
    r, dark, grate = Random(f"{project.id}:riff"), _dark(riff), LONG if voice.hands else .2  # 올린 화음과 스치는 음까지 코드 음으로 끌면 음계가 사라진다
    notes: list[Note] = []
    for b in range(z.n):
        for at, held, p in riff:
            if int(at * step // BAR) != z.into[b] % bars:
                continue
            inside, length = at * step % BAR, held * step * .92
            if z.stop(b) and inside >= BAR / 2 - .05:
                continue
            t = b * BAR + inside
            chord = z.at(t)
            p = sung_over(p, t, length, z) if voice.hands else _settled(p, chord, length, dark, style == "drill")
            if _rubs(p, t, length, z.tune) >= grate:
                p = next((q for d in range(1, 6) for q in (p - d, p + d) if q % 12 in _tones(chord) and _rubs(q, t, length, z.tune) < .1), 0)
            over = z.at(chord.end + .01) if .2 < chord.end - t < length - .1 and chord.end < z.n * BAR - .1 else None
            if over and any((p - x) % 12 in (1, 11) for x in _tones(over)):  # 다음 코드까지 울리면 그 코드와 반음으로 부딪히는 음은 코드가 바뀌는 데서 끊는다 (2026-12-28)
                length = chord.end - t
            if p and not (notes and notes[-1].start == round(t, 4) and notes[-1].pitch == p):  # 두 음이 같은 코드 음으로 모이면 하나만
                notes.append(_note(p, t, min(length, z.n * BAR - t), 92 * SOFT.get(kinds[b], 1.0) * (1.05 if at % 4 == 0 else .96) + r.randint(-3, 3)))
    if voice.hands:
        seed = f"{project.id}:{riff}"
        notes = flowing(notes, z, step, seed)
        notes = human_hands(notes, under, z, step, seed) if under else two_hands(notes, z, step, seed)  # 구간마다 멜로디가 바뀌면 짚는 법도 바뀐다
    return Track(id=new_id, name="Main Loop", program=voice.program, program_set=True, volume=voice.volume, pan=voice.pan, use="loop", notes=notes)


def carry(style: str, line: list[Note], project: Project, chords: list[ChordSpan], kinds: list[str]) -> list[Note]:
    """사람이 친 멜로디를 다른 악기가 새 코드 위에서 이어 부른다: 박자 · 세기는 그대로, 한 줄로 끊어서. 짧게 지나가는 음은 두고 길게 울리며 코드와 부딪히는 음만 가까운 코드 음으로"""
    z, out = _stage(style, project, chords, kinds), []
    for n, after in zip(line, [*(m.start for m in line[1:]), z.n * BAR]):
        length = round(min(n.duration, after - n.start), 4)
        chord = z.at(n.start)
        p = _settled(n.pitch, chord, length, dark=True)
        if chord.end < n.start + length - .1 and any((p - x) % 12 in (1, 11) for x in _tones(z.at(chord.end + .01))):  # 다음 코드와 부딪히면 코드가 바뀌는 데서 끊는다
            length = round(chord.end - n.start, 4)
        if length > .05 and _rubs(p, n.start, length, z.tune) < .2:
            out.append(n.model_copy(update={"pitch": p, "duration": length}))
    return out


def one_line(style: str) -> str:
    """한 줄로 치는 손. 두 손 건반 장르면 그 자리에 다른 악기가 왔을 때의 손"""
    voice = VOICES.get(style)
    return style if voice and not voice.hands else "trap" if voice and voice.half else "rnb"


__all__ = ["Riff", "VOICES", "borrow", "carry", "compose", "one_line", "play", "played_like", "renote"]
