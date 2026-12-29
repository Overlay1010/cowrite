"""여러 겹의 신스: 코드 신스 · 넓은 신스 · 플럭 · 높은 패드 · 신스 벨. 곡마다 묶음에서 하나씩 짓고, 몇 겹을 쓸지는 arrange._fit_layers가 곡을 보고 정한다.

"아니 이러면 반주가너무 형편없는데 신스도 여러개들어가고 그런데요즘 노래는" (2026-12-29) — 사람이 만든 곡에서 신스 코드와 패드는 있으면 두 겹 가까이 쌓는다
(샘플팩 80곡). 이렇게 쌓은 트랩 · R&B를 듣고 "알앤비랑 트랩은 좋다" ([듣기125]).
- 모두 코드 음만 친다. 멜로디는 메인 루프와 노래의 몫이다
- 벌스 · 프리는 길게 누르고 후렴에서 리듬을 친다: 넣고 빼지 않고 후렴이 커지게
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from app.generate.sheet import Part

HELD = (("x---------------",), ("x-------x-------", "x---------------"), ("x---------x-----", "x-----------x---"))


@dataclass(frozen=True)
class Wanted:
    """이 층에 어울리는 샘플. 밝기(소리의 중심)는 사람 곡의 층마다 잰 가운데값에 맞췄다"""

    kinds: tuple[str, ...]
    hz: int
    slow: tuple[float, float] = (0, 9)  # 다 커지는 시간(초)의 범위
    long: tuple[float, float] = (0, 99)  # 울리는 시간(초)의 범위
    share: float = 0  # 사람 곡에 이 층이 들어 있는 비율 (샘플팩 80곡). 곡마다 이 확률로 들어간다
    synth: bool = False  # 피아노 · 기타 · 현보다 신스를 더 닮은 것만
    within: float = 9  # 밝기가 이보다(옥타브) 어긋나면 안 쓴다
    volume: int = 72  # 여섯 곡에서 음원으로 재서 사람 곡의 층 크기(신스 코드 -11dB · 패드 -13 · 플럭 · 벨 -17)에 맞춘 볼륨의 평균


WANTED = {
    "Synth Chords": Wanted(("keys", "pad", "lead"), 464, share=.8, slow=(0, .12), long=(.8, 99), synth=True, volume=66),
    "Synth Wide": Wanted(("pad", "lead", "keys"), 620, share=.4, slow=(0, .2), long=(.8, 99), synth=True, volume=62),
    "Synth Pluck": Wanted(("pluck", "keys"), 875, share=.45, slow=(0, .03), long=(0, 1.5), volume=54),
    "Air Pad": Wanted(("pad",), 700, share=.65, slow=(.08, 9), synth=True, volume=72),
    "Synth Bell": Wanted(("bell",), 1000, share=.25, slow=(0, .05), volume=74),
}

LEAD = Wanted(("lead", "pluck", "bell", "keys"), 680, slow=(0, .03), long=(.35, 99))  # 메인 루프를 닮은 샘플이 없을 때. 사람 곡의 멜로디 층은 689Hz
# 샘플팩이 있으면 메인 루프는 기타 · 벨을 "닮은" 샘플이 아니라 신스로: 닮은 것을 찾으니 밴조 · 현악 흉내 · 전자 피아노가 뽑혀 "케이팝빼고는 멜로디악기가 너무 촌스러운데" ([듣기129]).
# 샘플팩의 나뉜 음원 127곡 가운데 신스 · 리드가 든 곡이 65 ~ 70%로 가장 많다. 밝기는 그 멜로디 음원의 가운데값 (트랩 87개 661Hz · R&B 47개 454Hz · 여러 장르 86개 649Hz, 2026-12-29).
# K-POP도 열 곡 중 셋이 전자 피아노 흉내라 같이 넣었다. 드릴은 어두운 샘플을 따로 고른다 (arrange.py DUSKY)
TUNES = {k: replace(LEAD, hz=hz, synth=True, slow=(0, .12), within=1) for k, hz in {"trap": 661, "rnb": 454, "kpop": 649, "pop": 649, "house": 649, "reggaeton": 649, "afrobeats": 649, "plugg": 661, "jersey": 649}.items()}
TUNES["rage"] = replace(LEAD, kinds=("lead", "pluck", "keys"), hz=900, synth=True, slow=(0, .06), within=.7)  # 밝고 넓은 리드. 밝기는 짐작 (이름이 적힌 자료가 한 곡뿐)
TUNES |= {k: replace(LEAD, hz=hz, synth=True, slow=(0, .12), within=1) for k, hz in {"kpop_hiphop": 700, "synthpop": 649, "trapsoul": 454, "deephouse": 520, "techhouse": 649, "ukgarage": 649}.items()}  # 가까운 장르의 값에서
TUNES["amapiano"] = replace(LEAD, kinds=("bell", "pluck", "keys"), hz=600, synth=True, slow=(0, .05), within=1)  # 짧게 울리는 두드리는 소리
TUNE_KINDS = {"lead": 68, "keys": 30, "bell": 16, "pluck": 10}  # 그 127곡에 들어 있는 비율(%)의 평균. 안 나누면 열 곡 중 네댓이 벨이었다
# 피아노는 뺀다: 신스용으로 지은 한 음짜리 멜로디를 피아노로 치니 "너무 별로야 앱에서찍은 피아노연주는" ([듣기130], 2026-12-29)
KEYS = Wanted(("keys", "lead", "pluck"), 464, slow=(0, .05), long=(.3, 99), synth=True, within=1)  # 건반 자리에 닮은 샘플이 없을 때. 앱 피아노가 K-POP · 레게톤 열 곡 중 다섯에 남아 있었다
ASIDE_SOUND = Wanted(("pad", "lead", "keys"), 600, slow=(0, .25), long=(.8, 99), synth=True, within=1)  # 대선율. 스트링을 닮은 샘플은 현악 흉내 하나뿐이라 늘 그것이었다 ("촌스러운데", [듣기129])
DARKER = .8  # 어두운 곡은 이만큼 낮은 소리로


def _chords(*hits: tuple[str, ...]) -> tuple[Part, ...]:
    return tuple(Part("Synth Chords", "extra", "chord", program=90, low=60, voice=("1", "3", "5"), volume=66, velocity=88, gate=.95, pan=pan,
                      rows={"all": row, "verse": soft, "pre": soft, "stop": ()}) for row in hits for soft in HELD for pan in (-28, 28))


def _wide(*hits: tuple[str, ...]) -> tuple[Part, ...]:
    return tuple(Part("Synth Wide", "extra", "chord", program=81, low=67, voice=("5", "1"), volume=56, velocity=84, gate=.95, pan=pan,
                      rows={"all": row, "verse": soft, "pre": soft, "stop": ()}) for row in hits for soft in HELD for pan in (-40, 40))


def _pluck(*lines: tuple[str, ...]) -> tuple[Part, ...]:
    return tuple(Part("Synth Pluck", "extra", "arp", program=81, sample="pluck", low=69, volume=58, velocity=82, gate=.9, pan=pan, rows={"all": row, "stop": ()})
                 for row in lines for pan in (-30, 30))


AIR = tuple(Part("Air Pad", "extra", "chord", program=88, low=67, voice=voice, volume=74, velocity=76, gate=1.0, rows={"all": ("x---------------",)}) for voice in (("5", "1", "3"), ("5", "1"), ("3", "5")))
BELL = tuple(Part("Synth Bell", "extra", "arp", program=98, low=76, volume=70, velocity=80, gate=1.0, pan=pan, rows={"all": row, "stop": ()}) for pan in (-36, 36) for row in (
    ("1---------------", "................", "3-------2-------", "................"), ("..........3-1---", "................", "..........2-3---", "................"), ("1-----3---------", "................")))

BOUNCE = _chords(("x-----x-..x-----", "x-----x-..x-x-x-"), ("..x-..x-..x-..x-",), ("x--x--x-..x--x--", "x--x--x-..x-x---"), ("x-..x-..x-..x-x-", "x-..x-..x-x-..x-"))
SLOW = _chords(("x-----x---------", "x---------x-----"), ("x-------..x-..x-", "x---------------"), ("x--x--------x---", "x--x------------"), ("x-----..x-------", "x---------x-----"), ("..x-------x-----", "x---------------"))
RUNS = _pluck(("1.2.3.4.3.2.3.4.", "1.2.3.4.5.4.3.2."), ("1.3.2.3.4.3.2.3.",), ("1..3..2.1..3..4.", "1..3..2.4..3..2."), ("3.1.2.1.4.1.2.1.", "3.1.2.1.5.1.4.1."))
DROPS = _pluck(("1..2..3.4..3..2.", "1..2..3.5..4..3."), ("1...3...2...4...", "1...3...2.3.4..."), ("..1...3...2...4.", "..1...3...4.3.2."), ("1..2..3...4.....", "1..2..3...2..1.."), ("....1.2.3...4...",))
WIDE = _wide(("x-----x-..x-----", "x-----x-..x-x---"), ("x---------------",), ("..x-..x-..x-..x-",))

SYNTHS: dict[str, tuple[tuple[Part, ...], ...]] = {
    "kpop": (BOUNCE, WIDE, RUNS, AIR, BELL),
    "pop": (BOUNCE, WIDE, RUNS, AIR, BELL),
    "house": (BOUNCE, WIDE, RUNS, AIR, BELL),
    "trap": (SLOW, DROPS, AIR, BELL),
    "rnb": (SLOW, DROPS, AIR, BELL),
    "reggaeton": (SLOW, DROPS, AIR, BELL),
    "afrobeats": (SLOW, DROPS, AIR, BELL),
    "melodic": (AIR, BELL),  # 두 손 피아노가 화음까지 친다
    "rage": (BOUNCE, WIDE, AIR),
    "plugg": (SLOW, DROPS, AIR, BELL),
    "boombap": (AIR, BELL),
    "jersey": (BOUNCE, WIDE, RUNS, AIR, BELL),
    "kpop_hiphop": (BOUNCE, WIDE, DROPS, AIR),
    "synthpop": (BOUNCE, WIDE, RUNS, AIR, BELL),
    "ballad": (AIR,),
    "acoustic": (AIR,),
    "trapsoul": (SLOW, DROPS, AIR, BELL),
    "neosoul": (AIR,),
    "deephouse": (SLOW, DROPS, AIR, BELL),
    "techhouse": (WIDE, DROPS, AIR),
    "amapiano": (SLOW, DROPS, AIR, BELL),
    "ukgarage": (BOUNCE, DROPS, AIR, BELL),
    "traprock": (AIR,),
}  # 드릴은 세 겹쯤이라 (샘플팩 25곡) 쌓지 않는다

__all__ = ["ASIDE_SOUND", "DARKER", "KEYS", "LEAD", "SYNTHS", "TUNES", "TUNE_KINDS", "WANTED", "Wanted"]
