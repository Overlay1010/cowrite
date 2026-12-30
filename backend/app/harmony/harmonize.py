"""멜로디에 코드 붙이기 (화음 트랙 없이 멜로디 · 베이스 같은 한 줄짜리만 있는 곡).

분석 엔진(analyze)은 이미 깔린 화음을 읽는 용도라, 멜로디 한 줄만 주면 Ebmaj7/D · Absus2 · E/G(G 단조 곡에 E 장조)처럼
멜로디가 지나가는 음까지 코드 이름에 넣었다. 여기서는 조성 안의 화음 중에서 고른다:
- 단위: 반 마디. 반 마디마다 조성의 음계 화음(장조 I ii iii IV V vi, 단조 i III iv v V VI VII) 후보에 점수를 매기고
- 점수 = 멜로디가 그 코드에 얼마나 맞나(센박 · 긴 음일수록 크게: 코드 음 +, 코드 음 반음 위 -, 조성 밖 -)
       + 베이스 음이 근음인가 (한 줄짜리 베이스가 있으면)
       + 앞 코드에서 이어지기 자연스러운가 (화성학의 흔한 진행 — 아래 MOVES. 곡 데이터에서 뽑지 않는다:
         가진 샘플팩은 서비스 학습에 쓸 수 없어서, 재는 데만 쓴다)
- 가장 점수가 높은 이어짐을 비터비로 고른다. 마디 가운데서 코드를 바꾸면 벌점(반 마디마다 바뀌는 코드가 남발되지 않게).
멜로디가 쉬는 마디(아무 음도 없음)는 N.C.로 두고, 반주 쪽에서 앞뒤 진행으로 채운다 (app/generate/chords.fill_rests).
"""

from __future__ import annotations

import math
import re
from collections.abc import Collection
from dataclasses import dataclass, field, replace

from app.harmony.analyze import ChordSpan, HarmonyAnalysis, KeyInfo, analyze, is_line, label, spell
from app.harmony.progressions import GENRE, bank
from app.models.project import ChordPlan, Note, Project, Track
from app.models.sound import heard_program

# 후보 화음: 으뜸음에서의 거리 → 종류 ("" 장 · "m" 단)
CANDIDATES = {
    "major": [(0, ""), (2, "m"), (4, "m"), (5, ""), (7, ""), (9, "m")],
    "minor": [(0, "m"), (3, ""), (5, "m"), (7, "m"), (7, ""), (8, ""), (10, "")],
}
# 흔한 진행 (앞 → 뒤, 으뜸음에서의 거리 · 종류). 여기 있으면 +GOOD, 같은 코드 그대로는 따로, 나머지는 0
MOVES = {
    "major": {
        (0, ""): [(5, ""), (7, ""), (9, "m"), (2, "m")],
        (2, "m"): [(7, ""), (5, "")],
        (4, "m"): [(9, "m"), (5, "")],
        (5, ""): [(7, ""), (0, ""), (2, "m")],
        (7, ""): [(0, ""), (9, "m")],
        (9, "m"): [(2, "m"), (5, ""), (7, "")],
    },
    "minor": {
        (0, "m"): [(5, "m"), (8, ""), (10, ""), (3, ""), (7, "")],
        (3, ""): [(8, ""), (5, "m"), (10, "")],
        (5, "m"): [(7, ""), (0, "m"), (10, "")],
        (7, "m"): [(0, "m"), (8, "")],
        (7, ""): [(0, "m"), (8, "")],
        (8, ""): [(10, ""), (3, ""), (5, "m"), (7, "")],
        (10, ""): [(3, ""), (0, "m"), (8, "")],
    },
}
TRIADS = {"": (0, 4, 7), "m": (0, 3, 7), "dim": (0, 3, 6)}
# 코드마다 기본 선호도 (반 마디마다, PRIOR_SCALE을 곱함): 으뜸 · 딸림 · 버금딸림이 가장 흔하다. 노팅엄 민요에서 멜로디만 보면
# vi를 정답보다 3배(757 vs 260), 단조 VII을 2.7배 붙이고 V는 덜 붙였다 (멜로디가 두 코드에 같이 든 음에 머물 때)
PRIOR = {
    "major": {(0, ""): 1.0, (7, ""): 1.0, (5, ""): 0.6, (2, "m"): 0.3, (9, "m"): 0.0, (4, "m"): -0.5},
    "minor": {(0, "m"): 1.0, (7, ""): 0.8, (5, "m"): 0.6, (7, "m"): 0.3, (3, ""): 0.3, (8, ""): 0.3, (10, ""): 0.0},
}
PRIOR_SCALE = 0.3

GOOD = 0.6  # 흔한 진행 가산점 (멜로디 맞음 점수와 같은 단위: 한 박 동안 코드 음 = 1)
STAY_BAR = 0.0  # 마디선에서 같은 코드 그대로 (민요는 0.3이 더 맞지만 루프 곡이 8마디 내내 코드 하나가 됐다)
CHANGE_MID = 1.0  # 마디 가운데서 코드를 바꾸는 벌점
START_TONIC = 0.5  # 첫 코드가 으뜸화음
FLAT_V = 0.3  # 단조의 v(단화음) 벌점 — 이끎음이 없으면 v도 맞지만, 끝맺음엔 V가 흔하다
# 되풀이하는 멜로디에는 같은 코드: 앞에서 나온 L마디(8 · 4 · 2)와 마디마다 음(박 자리 · 음 이름)이 SAME만큼 같으면 같은 멜로디.
# Sphinx는 1~4마디를 5~8마디에서 옥타브만 내려 되풀이하는데, 이어짐 점수 때문에 Gm Eb Cm Gm / Eb Cm Gm Gm으로 밀려 붙었다.
# 한 마디짜리 리프는 묶지 않는다 (같은 리프 위로 코드가 바뀌는 루프가 흔하다)
REPEAT_BARS = (8, 4, 2)
SAME = 0.6

# 멜로디 음 한 박의 점수 (코드 근음에서의 거리)
FIT_ROOT, FIT_THIRD, FIT_FIFTH = 1.0, 1.0, 0.8
FIT_SEVENTH = 0.3  # 7음 (그 코드를 7화음으로 들리게 할 뿐)
FIT_TENSION = 0.0  # 9 · 11 · 13음 중 코드 음과 반음으로 안 부딪히는 것
RUB = -0.8  # 코드 음의 반음 위 (단9로 부딪힘 — 장3화음 위의 4음 같은 것)
OUT_OF_KEY = -0.5
# 박 안의 자리마다 무게: 반 마디 첫 박 · 박 · 엇박. 앞에서 이어 끄는 음은 HELD
ON_UNIT, ON_BEAT, OFF_BEAT, HELD = 1.5, 1.0, 0.6, 0.8
BASS_ROOT, BASS_TONE, BASS_OTHER = 1.0, 0.2, -0.6  # 한 줄짜리 베이스 음 (한 박마다)
BASS_BELOW = 48  # 음 높이 가운데값이 이보다 낮은 한 줄짜리 트랙은 베이스로 본다 (C3)




@dataclass(frozen=True)
class Palette:
    """코드 색 하나: 같은 멜로디에 성격이 다른 진행이 나오게 후보 · 선호도를 바꾼 것. 멜로디 맞음 점수(_fit)는 색과 상관없이 같다."""

    prior: dict[tuple[int, str], float]
    moves: dict[tuple[int, str], list[tuple[int, str]]]
    first: tuple[int, ...]  # 첫 코드로 좋은 근음 (으뜸음에서의 거리)
    last: tuple[int, ...] = (0,)
    # 조성 밖 코드 → 이어져야 하는 코드. 다른 곳으로 가면 벌점 (A7이 Dm로 안 가면 그냥 틀린 코드로 들린다)
    leads: dict[tuple[int, str], list[tuple[int, str]]] = field(default_factory=dict)
    sevenths: dict[tuple[int, str], str] | None = None  # 7화음 이름. leads의 장3화음은 모두 딸림7
    loops: tuple[tuple[tuple[int, str], ...], ...] = ()  # 그 장르에서 되풀이하는 진행 (반 마디마다 하나)
    whole: bool = False  # 마디 가운데서 코드를 바꾸지 않는다
    sung: bool = False  # 노래: 길게 부르는 음이 코드 음이 아니면 그 자리는 진행을 밀지 않는다


COLORS = ("기본", "어둡게", "밝게", "세련되게", "애틋하게")
UNRESOLVED = 2.0  # leads를 어긴 벌점
# 세련되게의 7화음 (으뜸음에서의 거리, 종류 → 이름)
SEVENTH = {
    "major": {(0, ""): "maj7", (2, "m"): "m7", (4, "m"): "m7", (5, ""): "maj7", (7, ""): "7", (9, "m"): "m7", (5, "m"): "m6"},
    "minor": {(0, "m"): "m7", (3, ""): "maj7", (5, "m"): "m7", (7, "m"): "m7", (7, ""): "7", (8, ""): "maj7", (10, ""): "7"},
}
PALETTES: dict[str, dict[str, Palette]] = {
    "어둡게": {
        "major": Palette(
            {(9, "m"): 1.0, (2, "m"): 0.8, (4, "m"): 0.6, (5, ""): 0.3, (7, ""): 0.0, (0, ""): -0.6},
            {(9, "m"): [(5, ""), (2, "m"), (4, "m")], (2, "m"): [(9, "m"), (4, "m"), (5, "")], (4, "m"): [(9, "m"), (5, ""), (2, "m")],
             (5, ""): [(4, "m"), (2, "m"), (9, "m")], (7, ""): [(9, "m"), (4, "m")], (0, ""): [(4, "m"), (9, "m")]},
            first=(9, 2), last=(9,)),
        "minor": Palette(
            {(0, "m"): 1.0, (5, "m"): 0.9, (7, "m"): 0.6, (8, ""): 0.3, (7, ""): 0.2, (10, ""): -0.4, (3, ""): -0.6},
            {(0, "m"): [(5, "m"), (8, ""), (7, "m")], (5, "m"): [(0, "m"), (7, "m"), (7, "")], (7, "m"): [(0, "m"), (8, ""), (5, "m")],
             (7, ""): [(0, "m"), (8, "")], (8, ""): [(5, "m"), (7, "m"), (7, "")], (10, ""): [(8, ""), (0, "m")], (3, ""): [(8, ""), (5, "m")]},
            first=(0,)),
    },
    "밝게": {
        "major": Palette(
            {(5, ""): 1.0, (0, ""): 0.9, (7, ""): 0.8, (9, "m"): 0.0, (2, "m"): -0.2, (4, "m"): -0.7},
            {(5, ""): [(7, ""), (0, "")], (0, ""): [(7, ""), (5, "")], (7, ""): [(5, ""), (0, ""), (9, "m")],
             (9, "m"): [(5, ""), (7, "")], (2, "m"): [(7, "")], (4, "m"): [(5, "")]},
            first=(5, 0)),
        "minor": Palette(
            {(8, ""): 1.0, (10, ""): 0.9, (3, ""): 0.9, (0, "m"): 0.2, (5, "m"): -0.2, (7, "m"): -0.5, (7, ""): -0.6},
            {(8, ""): [(10, ""), (3, "")], (10, ""): [(0, "m"), (3, "")], (3, ""): [(10, ""), (8, "")],
             (0, "m"): [(10, ""), (8, ""), (3, "")], (5, "m"): [(10, ""), (8, "")], (7, "m"): [(8, "")], (7, ""): [(8, "")]},
            first=(8, 3), last=(0, 3)),
    },
    "애틋하게": {  # J-POP에서 흔한 IV–V–iii–vi (단조로 읽히면 VI–VII–v–i). J-POP 멜로디에도 C · G 위주로 붙던 것 (2026-12-23)
        "major": Palette(
            {(5, ""): 1.2, (7, ""): 0.9, (4, "m"): 0.8, (9, "m"): 0.9, (2, "m"): 0.4, (0, ""): -0.2},
            {(5, ""): [(7, "")], (7, ""): [(4, "m"), (9, "m"), (0, "")], (4, "m"): [(9, "m"), (5, "")], (9, "m"): [(5, ""), (2, "m")],
             (2, "m"): [(7, ""), (4, "m")], (0, ""): [(5, ""), (7, "")]},
            first=(5, 0), last=(0, 9)),
        "minor": Palette(
            {(8, ""): 1.2, (10, ""): 0.9, (7, "m"): 0.8, (0, "m"): 0.9, (5, "m"): 0.4, (3, ""): -0.2, (7, ""): 0.0},
            {(8, ""): [(10, "")], (10, ""): [(7, "m"), (0, "m"), (3, "")], (7, "m"): [(0, "m"), (8, "")], (0, "m"): [(8, ""), (5, "m")],
             (5, "m"): [(10, ""), (7, "m")], (3, ""): [(8, ""), (10, "")], (7, ""): [(0, "m")]},
            first=(8, 0), last=(0, 3)),
    },
    "세련되게": {  # 조성 밖 딸림(V/ii · V/V · V/vi …)과 빌려온 화음, 7화음
        "major": Palette(
            {(2, "m"): 0.8, (7, ""): 0.6, (9, "m"): 0.5, (0, ""): 0.4, (4, "m"): 0.4, (5, ""): 0.3,
             (9, ""): 0.6, (2, ""): 0.5, (4, ""): 0.6, (5, "m"): 0.5},
            {(2, "m"): [(7, "")], (7, ""): [(0, ""), (4, "m")], (9, "m"): [(2, "m"), (2, "")], (0, ""): [(9, ""), (4, ""), (5, ""), (2, "m")],
             (4, "m"): [(9, ""), (9, "m")], (5, ""): [(5, "m"), (4, "m"), (4, "")]},
            first=(0, 2, 5),
            leads={(9, ""): [(2, "m"), (2, "")], (2, ""): [(7, ""), (2, "m")], (4, ""): [(9, "m"), (9, ""), (5, "")], (5, "m"): [(0, ""), (4, "m")]},
            sevenths=SEVENTH["major"]),
        "minor": Palette(
            {(0, "m"): 0.8, (5, "m"): 0.7, (7, ""): 0.6, (8, ""): 0.5, (3, ""): 0.4, (10, ""): 0.3, (7, "m"): 0.0,
             (0, ""): 0.5, (5, ""): 0.4, (1, ""): 0.4},
            {(0, "m"): [(8, ""), (5, "m"), (5, ""), (3, "")], (5, "m"): [(10, ""), (7, "")], (10, ""): [(3, "")], (3, ""): [(8, ""), (0, "")],
             (8, ""): [(7, ""), (5, "m")], (7, ""): [(0, "m")], (7, "m"): [(0, "")]},
            first=(0, 5),
            leads={(0, ""): [(5, "m"), (5, "")], (5, ""): [(10, ""), (0, "m")], (1, ""): [(0, "m")]},
            sevenths=SEVENTH["minor"]),
    },
}

# 장르마다 되풀이하는 진행. 마디는 빈칸, 반 마디는 -로 (대문자 장 · 소문자 단 · ø 반감). 화성학 책에 나오는 흔한 틀이고 곡에서 뽑지 않았다.
# 장르를 안 보고 반 마디마다 점수로 골랐더니 펑크에 Dm11 | Faug | C9 | Dm9가 깔리고 재즈에 ii–V–I가 없었다
# — "코드진행이라던지 이런것도 손봐야할거같아" (2026-12-23). 팝 · 로파이 · 붐뱁 · 하우스 · 트랩은 괜찮다고 해서 그대로
GENRE_LOOPS = {
    "록": {"major": ("I bVII IV I", "I V vi IV", "I IV V IV", "vi IV I V", "I I IV V"),
          "minor": ("i bVI bIII bVII", "i bVII bVI bVII", "i i bVI bVII", "i bIII bVII IV", "i bVII bVI V")},
    # 펑크는 한두 코드에 머물며 그루브로 간다 — 반 마디마다 바뀌는 틀을 뺐다 (Palette.whole)
    "펑크": {"major": ("I I IV IV", "I IV I IV", "I I bVII IV", "I I I IV"),
           "minor": ("i i IV IV", "i IV i IV", "i i bVII IV", "i i bIII IV", "i i i IV")},
    "소울": {"major": ("I vi ii V", "I iii IV V", "IV iii ii I", "IV V iii vi", "ii V I IV", "I I IV IV"),
           "minor": ("i iv i V", "i iv bVII bIII", "bVI bVII i i", "i bVII bVI V", "i v iv i")},
    "재즈": {"major": ("ii V I I", "ii V I VI", "I VI ii V", "I-VI ii-V I-VI ii-V", "iii VI ii V", "ii V I IV viiø III vi vi",
                     "I I ii V", "I IV iii-VI ii-V"),
           "minor": ("iiø V i i", "i-bVI iiø-V i-bVI iiø-V", "iv bVII bIII bVI iiø V i i", "i iv iiø V", "i i iiø V")},
    "라틴": {"major": ("I I II II ii V I I", "I vi ii V", "I IV V IV", "I-IV V-IV I-IV V-IV", "ii V I I"),
           "minor": ("i iv V i", "i bVII bVI V", "iiø V i i", "i iv bVII bIII", "i V V i")},
    # 힙합 · K-POP(하우스)은 네 마디를 돌린다 — 기본 색은 반 마디마다 떠돌았다 (2026-12-23)
    "힙합": {"major": ("vi IV vi V", "vi vi IV V", "IV V vi vi", "vi IV I V", "vi ii IV III"),
           "minor": ("i bVI i bVII", "i i bVI bVII", "bVI bVII i i", "i bVI bIII bVII", "i iv bVI V", "i bVI i V", "i bVII bVI V")},
    # 아래 셋도 네 마디를 돌린다. 없을 때는 공용 색으로 떨어져 네 마디 내내 G 하나거나 마디 중간에 바뀌었다 (2026-12-28)
    "하우스": {"major": ("IV V iii vi", "vi IV I V", "IV iii ii vi", "I vi IV V", "ii iii IV V", "vi V IV V", "I iii IV V"),
            "minor": ("i bVI bIII bVII", "i iv bVI bVII", "bVI bVII i i", "i v bVI iv", "i bIII bVII iv", "iv bVI i bVII")},
    # 드릴: 으뜸 단화음에 머물다 iv · bVI · bII · 장화음 V로 조인다. 드릴 반주 열여섯 곡을 들으니 열한 곡쯤이 네 마디 가운데 둘 넘게 한 단화음에 있었다 (Woi · 18HUNNA · Deadly … "메인이 어둡지가않네", 2026-12-30)
    # 단화음이 절반이 안 되는 밝은 틀은 밝게 해 달라고 할 때만 (drill_loops). 코드를 직접 준 곡은 밝아도 그대로: "밝은코드여도 좀 uk스럽게" (2026-12-29)
    "드릴": {"major": ("vi vi vi vi", "vi vi ii vi", "vi vi IV III", "vi vi bVII vi", "vi IV vi III", "vi bVII vi III", "vi ii IV III", "vi ii vi III", "vi vi IV V", "IV III vi vi", "IV V vi vi",
                     "vi IV I V", "vi I IV V", "IV I V vi"),
           "minor": ("i i i i", "i i iv i", "i i bVI V", "i i bII i", "i bVI i V", "i bII i V", "i iv bVI V", "i iv i V", "i i bVI bVII", "bVI V i i", "bVI bVII i i",
                     "i bVI bIII bVII", "i bIII bVI bVII", "bVI bIII bVII i")},
    "레게톤": {"major": ("vi IV I V", "I V vi IV", "IV I V vi", "ii V vi IV", "IV V vi I", "vi ii IV V"),
            "minor": ("i bVI bIII bVII", "i iv bVII bIII", "bVI bVII i v", "iv bVII i bVI", "i bVII bVI V", "i bIII bVII bVI", "iv i bVII bVI")},
    "아프로비츠": {"major": ("I V vi IV", "vi IV I V", "IV I V vi", "IV V iii vi", "I iii vi IV", "ii IV I V", "I IV vi V"),
              "minor": ("i bVII bVI bVII", "bVI bVII i v", "i bIII bVII iv", "iv bVI bIII bVII", "bVI bIII bVII i")},
    # K-POP · 팝 · R&B · 하우스의 갈래 (generate/kinds.py). 테크 하우스는 한 코드에 머문다
    "신스팝": {"major": ("IV V vi I", "vi IV I V", "I V vi IV", "I iii IV V", "IV I V vi", "vi V IV V", "ii IV vi V"),
            "minor": ("i bVI bIII bVII", "i bVII bVI bVII", "bVI bVII i bIII", "i v bVI bVII", "iv bVI i bVII", "i bIII bVI bVII")},
    "발라드": {"major": ("I V vi IV", "I iii IV V", "vi IV I V", "IV V iii vi", "I vi IV V", "I iii vi IV", "IV iii ii V", "ii V iii vi"),
            "minor": ("i bVI bIII bVII", "i iv bVII bIII", "bVI bVII i i", "i v bVI bIII", "i bVII bVI V", "iv bVII bIII bVI")},
    "어쿠스틱 팝": {"major": ("I V vi IV", "I IV vi V", "vi IV I V", "I iii IV V", "IV I V vi", "I vi ii V", "ii IV I V"),
               "minor": ("i bVI bIII bVII", "i bVII bVI bVII", "i iv bVI bVII", "bVI bIII bVII i", "i bIII bVII iv")},
    "네오소울": {"major": ("ii V I vi", "IV iii ii I", "IV III vi I", "ii V iii VI", "I IV iii VI", "IV iii vi V", "ii iii IV III"),
             "minor": ("i iv bVII bIII", "iv i bVI V", "bVI V i i", "i i iv bVII", "bVI bVII i iv", "iv v i bVI")},
    "딥 하우스": {"major": ("vi ii vi IV", "IV iii vi vi", "ii V vi vi", "vi iii IV ii", "IV V vi iii", "ii vi IV V"),
              "minor": ("i iv i v", "i i iv iv", "i bVI iv v", "i v iv bVI", "bVI bVII i v", "i bVII iv i")},
    "테크 하우스": {"major": ("vi vi ii vi", "vi vi IV vi", "vi IV vi V", "vi vi vi V"),
               "minor": ("i i i bVII", "i i iv i", "i bII i i", "i i bVI bVII", "i bVII i bVI")},
    "아마피아노": {"major": ("vi IV I V", "ii V vi vi", "IV V vi iii", "vi ii V I", "IV iii vi V"),
              "minor": ("i iv bVII bIII", "i bVI bVII v", "iv v i i", "i bIII bVII iv", "bVI bVII i iv", "i v bVI bVII")},
    "UK 개러지": {"major": ("vi IV V iii", "ii V vi IV", "IV V vi vi", "vi ii IV V", "IV iii vi V"),
               "minor": ("i bVI bVII v", "bVI bVII i i", "i bVII bVI v", "iv i bVI bVII", "i bIII bVI bVII")},
    "트랩 록": {"major": ("IV V vi I", "IV IV vi V", "vi V IV I", "IV I vi V", "vi IV I V", "I vi ii IV", "vi V IV V"),
             "minor": ("i bVI bIII bVII", "i bVII bVI bVII", "i bVI iv bVII", "bVI bVII i i", "i bIII bVII bVI", "i iv bVI bVII")},
    "K-POP": {"major": ("IV V iii vi", "vi IV I V", "IV iii vi I", "ii iii vi V", "IV V vi I", "I V vi IV", "vi ii IV V"),
              "minor": ("bVI bVII v i", "i bVI bIII bVII", "bVI v i bIII", "iv v i bVII", "bVI bVII i bIII", "bVI bVII i i", "i iv bVI bVII")},
    "R&B": {"major": ("IV iii vi vi", "IV V iii vi", "ii iii IV V", "IV III vi I", "ii V I vi", "I iii IV iv"),
            "minor": ("bVI v i i", "bVI bVII v i", "iv v bVI bVII", "bVI V i bIII", "iv bVII bIII i", "i iv bVI V")},
    # 단조는 나란한장조와 같은 코드 (I = bIII). III는 후렴에서 vi로 미는 딸림 (솔#), ii iii IV V는 후렴 앞에서 올라가는 진행
    "J-POP": {"major": ("IV V iii vi", "IV V iii vi ii V I I", "IV V iii vi IV V I I", "IV V III vi", "IV V III vi IV V I I",
                        "I V vi iii IV I IV V", "ii iii IV V", "vi IV V I", "I V vi IV", "ii V iii vi"),
              "minor": ("bVI bVII v i", "bVI bVII v i iv bVII bIII bIII", "bVI bVII v i bVI bVII bIII bIII", "bVI bVII V i",
                        "bVI bVII V i bVI bVII bIII bIII", "bIII bVII i v bVI bIII bVI bVII", "iv v bVI bVII", "i bVI bVII bIII",
                        "bIII bVII i bVI", "iv bVII v i")},
}
GENRE_COLOR = {"rock": "록", "funk": "펑크", "soul": "소울", "jazz": "재즈", "latin": "라틴", "jpop": "J-POP", "rnb": "R&B", "kpop": "K-POP", "trap": "힙합",
               "drill": "드릴", "house": "하우스", "reggaeton": "레게톤", "afrobeats": "아프로비츠", **dict.fromkeys(("boombap", "melodic", "rage", "plugg", "jersey", "kpop_hiphop"), "힙합"),
               "synthpop": "신스팝", "ballad": "발라드", "acoustic": "어쿠스틱 팝", "trapsoul": "R&B", "neosoul": "네오소울", "deephouse": "딥 하우스", "techhouse": "테크 하우스", "amapiano": "아마피아노",
               "ukgarage": "UK 개러지", "traprock": "트랩 록"}
NUMERALS = {"i": 0, "ii": 2, "iii": 4, "iv": 5, "v": 7, "vi": 9, "vii": 11}
BLUES = {(0, ""): "7", (5, ""): "7"}  # 펑크: 으뜸 · 버금딸림도 딸림7 (E7 – A7)
LOOP = 1.5  # 틀의 코드에 반 마디마다. 멜로디가 텐션이면 틀 그대로, 코드 음 반음 위로 부딪히면 다른 코드가 이긴다
KEEP = 2.0  # 앞 네 마디와 같은 틀
LOOP_BARS = 4
NEAR = 0.07  # 사람이 친 것처럼 흔든 음(±0.02박)도 제 박에 친 것으로. 0.01박 늦은 첫 박 음을 엇박으로 가볍게 봤다 (2026-12-23)
WRONG_THIRD = 1.5
LONG = 0.75
EXTRA = {"7": (10,), "m7": (10,), "m7b5": (10,), "maj7": (11,), "m6": (9,)}
CLEAR = 0.4  # 코드의 3음과 반음 다른 3음(솔 ↔ 솔#)을 이만큼(박) 부르면 틀린 코드로 들린다


def loop(text: str) -> tuple[tuple[int, str], ...]:
    """"ii-V I" → 반 마디마다 (으뜸음에서의 거리, 종류)."""
    out: list[tuple[int, str]] = []
    for bar in text.split():
        names = bar.split("-")
        for name in names if len(names) == 2 else names * 2:
            flat, numeral, half = re.fullmatch(r"(b?)([ivIV]+)(ø?)", name).groups()  # type: ignore[union-attr]
            degree = NUMERALS[numeral.lower()] - (1 if flat else 0)
            out.append((degree % 12, "dim" if half else "" if numeral.isupper() else "m"))
    return tuple(out)


# 한 코드에 머무는 진행: 자료(progressions.json)를 만들 때 세 마디 넘게 머무는 것을 빼서 힙합에 하나도 없었다. 힙합 반주 스물여덟 곡을 들으니 열세 곡이
# 마디의 6할 넘게 한 근음에 있었다 (붐뱁 셋 · K-POP 힙합 셋 · 트랩 · 플러그 · 저지 둘씩, 멜로딕 트랩은 없음. "드릴뿐만아니라 다른것도 다듣고 해봐", 2026-12-30)
STAY_LOOPS = {"minor": ("i i i i", "i i i bVII", "i i i bVI", "i i i V"), "major": ("vi vi vi vi", "I I I I", "vi vi vi IV", "I I I V")}
STAYS = frozenset({"trap", "rage", "plugg", "boombap", "jersey", "kpop_hiphop"})


def drill_loops(mode: str, moods: Collection[str] = ()) -> tuple[str, ...]:
    """드릴의 틀: 밝게 해 달라고 하지 않으면 단화음이 절반이 넘는 어두운 것만"""
    return tuple(t for t in GENRE_LOOPS["드릴"][mode] if {"밝음", "신남"} & set(moods) or 2 * sum(q == "m" for _, q in loop(t)) >= 8)


def _genre_palette(genre: str, mode: str, texts: tuple[str, ...] = (), whole: bool = False) -> Palette:
    """texts: 그 장르의 틀 대신 쓸 진행. whole: 마디마다 코드 하나 (자료에서 고른 것)."""
    loops = tuple(loop(x) for x in texts or GENRE_LOOPS[genre][mode])
    used = {c for lp in loops for c in lp}
    moves: dict[tuple[int, str], list[tuple[int, str]]] = {}
    for lp in loops:
        for a, b in zip(lp, lp[1:] + lp[:1]):
            if a != b:
                moves.setdefault(a, []).append(b)
    names = None
    if genre not in ("", "록", "J-POP", "힙합", "팝", "하우스", "드릴", "레게톤", "아프로비츠"):  # 나머지는 7화음, 조성 밖 장3화음은 딸림7
        names = {c: "m7b5" if c[1] == "dim" else SEVENTH[mode].get(c, "7" if c[1] == "" else "m7") for c in used | set(CANDIDATES[mode])}
        names |= BLUES if genre == "펑크" else {}
    return Palette({c: 0.0 if c in used else -1.0 for c in [*CANDIDATES[mode], *sorted(used - set(CANDIDATES[mode]))]}, moves,
                   first=tuple(sorted({lp[0][0] for lp in loops})), last=(0,), sevenths=names, loops=loops, sung=genre == "J-POP", whole=whole or genre in ("펑크", "힙합", "K-POP", "하우스", "드릴", "레게톤", "아프로비츠"))


def _palettes(color: str | None) -> dict[str, Palette]:
    """색 이름, 또는 자료에서 고른 진행("i bVI bIII bVII", 장르를 붙이면 "R&B: i iv bVI bVII"), 또는 장르의 틀 하나("재즈: ii V I I") → 조성마다의 색. 모르는 말이면 빈 것."""
    if not color or color in PALETTES:
        return PALETTES.get(color or "", {})
    genre, _, text = color.rpartition(": ")
    row = bank().get(text)
    if row and genre in ("", *GENRE.values()):
        return {row["mode"]: _genre_palette(genre, row["mode"], (text,), whole=True)}
    return {mode: _genre_palette(genre, mode, (text,)) for mode, texts in GENRE_LOOPS.get(genre, {}).items() if text in texts or genre == "힙합" and text in STAY_LOOPS[mode]}


def known_color(color: str) -> bool:
    return color == "기본" or bool(_palettes(color))


for _name in GENRE_LOOPS:
    PALETTES[_name] = {m: _genre_palette(_name, m) for m in ("major", "minor")}


def plan_genre(project: Project, genre: str | None) -> Project:
    """멜로디뿐인 곡에 장르로 반주를 깔 때: 고른 코드가 없으면 그 장르의 진행으로 정한다. 이미 베이스가 있으면 그 베이스를 따르게 둔다."""
    color = GENRE_COLOR.get(genre or "")
    lines = [t for t in project.tracks if t.tonal]
    if not color or project.chord_plan or not needs_harmony(project) or (len(lines) > 1 and any(_is_bass(t) for t in lines)):
        return project
    return project.model_copy(update={"chord_plan": ChordPlan(color=color, track_ids=[t.id for t in lines])})


def needs_harmony(project: Project) -> bool:
    """화음을 치는 트랙이 하나도 없고(멜로디 · 베이스 같은 한 줄짜리만) 음은 있는 곡 — 코드를 읽을 게 아니라 붙여야 한다."""
    pitched = [t for t in project.tracks if t.tonal]
    return bool(pitched) and all(is_line(t) for t in pitched)


def _is_bass(track: Track) -> bool:
    pitches = sorted(n.pitch for n in track.notes)
    return 32 <= heard_program(track) <= 39 or pitches[len(pitches) // 2] < BASS_BELOW


def _place_weight(start: float, unit_start: float) -> float:
    if start < unit_start - NEAR:
        return HELD
    if abs(start - unit_start) < NEAR:
        return ON_UNIT
    return ON_BEAT if abs(start - round(start)) < NEAR else OFF_BEAT


def _fit(rel: int, quality: str, in_key: bool) -> float:
    """멜로디 음(코드 근음에서 rel 반음)이 그 코드에 얼마나 맞나."""
    _, third, fifth = TRIADS[quality]
    if rel == 0:
        return FIT_ROOT
    if rel == third:
        return FIT_THIRD
    if rel == fifth:
        return FIT_FIFTH
    if any((rel - t) % 12 == 1 for t in TRIADS[quality]):
        return RUB
    if not in_key:
        return OUT_OF_KEY
    return FIT_SEVENTH if rel in (10, 11) else FIT_TENSION


def _unit_notes(notes: list[Note], s: float, e: float) -> list[tuple[Note, float]]:
    return [(n, min(e, n.start + n.duration) - max(s, n.start)) for n in notes
            if min(e, n.start + n.duration) - max(s, n.start) > 1e-6]


LETTERS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def _ending(read: KeyInfo, tune: list[Note]) -> KeyInfo:
    """멜로디의 마지막 음이 으뜸음인 후보(읽은 조 → 다음 후보 둘 순서). 음 분포만 보면 많이 나온 음이 으뜸음이 돼
    징글벨(B가 가장 많고 G로 끝남)을 B minor로 읽었다 (2026-12-04). 노래는 대개 으뜸음으로 끝난다 — 노팅엄 1021곡 조성 83.4 → 85.6% (나란한조는 빼서 단조 리프가 장조로 넘어가지 않게).
    후보에 없으면 읽은 조 그대로."""
    last = max(tune, key=lambda n: (n.start, n.pitch)).pitch % 12
    if read.tonic == last:
        return read
    for name in read.alternatives:
        letter, mode = name.split()
        relative = mode != read.mode and (last - read.tonic) % 12 == (3 if read.mode == "minor" else 9)
        if (LETTERS[letter[0]] + letter.count("#") - letter.count("b")) % 12 == last and not relative:
            return KeyInfo(last, mode, name, read.confidence, [read.name] + [a for a in read.alternatives if a != name])
    return read


SCALES = {"major": {0, 2, 4, 5, 7, 9, 11}, "minor": {0, 2, 3, 5, 7, 8, 10, 11}}


def _holding(read: KeyInfo, tune: list[Note]) -> KeyInfo:
    """읽은 조에 없는 음이 멜로디에 있고 모든 음이 드는 후보 조가 있으면 그 조. 3음(A)으로 끝나는 F장조 소울을 A단조로 읽어
    Bb 멜로디 밑에 G7(B)을 깔았고, 파#이 있는 G장조 팝 여덟 마디를 A단조로 읽어 F를 깔았다 (2026-12-23).
    사람 곡 149곡의 멜로디만 보고(정답 = 전체 반주로 읽은 조): 쓰는 음이 같은 조 — 앞 8마디 41 → 54%, 곡 전체 65 → 70%."""
    used = {n.pitch % 12 for n in tune}
    for name in [read.name, *read.alternatives]:
        letter, mode = name.split()
        tonic = (LETTERS[letter[0]] + letter.count("#") - letter.count("b")) % 12
        if all((p - tonic) % 12 in SCALES[mode] for p in used):
            return read if name == read.name else KeyInfo(tonic, mode, name, read.confidence, [read.name, *[a for a in read.alternatives if a != name]])
    return read


def harmonize(project: Project, key: KeyInfo | None = None, color: str | None = None) -> HarmonyAnalysis:
    """화음 트랙이 없는 곡에 반 마디 단위로 코드를 붙인다. 아무 음도 없는 반 마디는 N.C.
    key가 없으면 멜로디로 읽은 조성. 나란한조(G minor ↔ Bb major)로도 붙여 보고 점수가 높은 쪽을 고르게 해 봤는데,
    노팅엄 민요에서 조성 일치가 77 → 34%로 떨어지고 문턱을 둬도 나아지지 않아 뺐다.
    color: 코드 색(COLORS). 없으면 기본."""
    bpb = project.beats_per_bar
    lines = [t for t in project.tracks if t.tonal]
    basses = [t for t in lines if _is_bass(t)] if len(lines) > 1 else []
    tune = [n for t in lines if t not in basses for n in t.notes]
    low = [n for t in basses for n in t.notes]
    read = analyze(project.model_copy(update={"tracks": [t for t in lines if t not in basses] or lines})).key
    if not tune and not low:
        return HarmonyAnalysis(key=key or read, chords=[], beats_per_bar=bpb)
    chosen = key or (_ending(read, tune) if tune else read)
    palettes = _palettes(color)
    if not key and tune:
        chosen = _holding(chosen, tune)
    palette = palettes.get(chosen.mode)
    _, spans = _harmonize_in(chosen, tune, low, bpb, palette)
    if palette and palette.sevenths:
        _add_sevenths(spans, chosen, palette, tune)
    label(spans, chosen)
    return HarmonyAnalysis(key=chosen, chords=spans, beats_per_bar=bpb)


def _add_sevenths(spans: list[ChordSpan], key: KeyInfo, palette: Palette, tune: list[Note]) -> None:
    """7음(m6는 6음)을 더한다. 그동안 울리는 멜로디가 7음과 반음이면 3화음 그대로."""
    for c in spans:
        if c.root is None:
            continue
        chord = ((c.root - key.tonic) % 12, c.quality)
        quality = "7" if chord in palette.leads and c.quality == "" else (palette.sevenths or {}).get(chord)
        if quality is None:
            continue
        top = (c.root + {"maj7": 11, "m6": 9}.get(quality, 10)) % 12
        if any((n.pitch - top) % 12 in (1, 11) for n, ov in _unit_notes(tune, c.start, c.end) if ov >= 0.5):
            continue
        c.name, c.quality = c.name[: len(c.name) - len(c.quality)] + quality, quality


def _harmonize_in(key: KeyInfo, tune: list[Note], low: list[Note], bpb: float,
                  palette: Palette | None = None) -> tuple[float, list[ChordSpan]]:
    """key 안에서 비터비로 코드를 고른다. (가장 좋은 이어짐의 점수, 코드들)."""
    scale = {(key.tonic + i) % 12 for i in SCALES[key.mode]}
    cands = list(palette.prior) if palette else CANDIDATES[key.mode]
    prior = palette.prior if palette else PRIOR[key.mode]
    leads = palette.leads if palette else {}
    end = max(n.start + n.duration for n in tune + low)
    half = bpb / 2
    units = [(i * half, (i + 1) * half) for i in range(math.ceil(end / half - 1e-6))]
    if palette and palette.sung:
        tune = [_on_time(n, half) for n in tune]

    def emit(s: float, e: float) -> list[float] | None:
        heard = _unit_notes(tune, s, e)
        under = _unit_notes(low, s, e)
        if not heard and not under:
            return None
        out = []
        for rel_root, quality in cands:
            root = (key.tonic + rel_root) % 12
            # 멜로디 점수는 음 길이 합으로 나눠 반 마디 길이에 맞춘다 — 16분음표 위주 멜로디(트랩 리프)는 점수가 작아
            # 이어짐 가산점에 밀려 곡 전체가 코드 하나가 됐다
            weight = sum(ov * _place_weight(n.start, s) for n, ov in heard)
            score = sum(ov * _place_weight(n.start, s) * _fit((n.pitch - root) % 12, quality, n.pitch % 12 in scale)
                        for n, ov in heard) / weight * (e - s) if heard else 0.0
            for n, ov in under:
                rel = (n.pitch - root) % 12
                score += ov * (BASS_ROOT if rel == 0 else BASS_TONE if rel in TRIADS[quality] else BASS_OTHER)
            if not palette and key.mode == "minor" and (rel_root, quality) == (7, "m"):
                score -= FLAT_V
            if palette and palette.sung and _off_third(_unit_notes(tune, s // bpb * bpb, s // bpb * bpb + bpb), root, quality):
                score -= WRONG_THIRD
            out.append(score + PRIOR_SCALE * prior.get((rel_root, quality), 0.0))
        return out

    good = {a: set(b) for a, b in (palette.moves if palette else MOVES[key.mode]).items()}
    good.update({a: set(b) for a, b in leads.items()})

    mid_cost = 99.0 if palette and palette.whole else CHANGE_MID

    def move(a: int, b: int, mid: bool) -> float:
        if a == b:
            return STAY_BAR if not mid else 0.0
        if cands[a] in leads and cands[b] not in leads[cands[a]]:
            return -UNRESOLVED
        return (GOOD if cands[b] in good.get(cands[a], ()) else 0.0) - (mid_cost if mid else 0.0)

    # 비터비. 소리가 없는 반 마디는 이어짐만 (N.C.로 내보내고, 다음 코드와의 이어짐은 앞 코드에서 그대로 잇는다)
    emissions = [emit(s, e) for s, e in units]
    heard = [_unit_notes(tune, s, e) for s, e in units]
    bar = [_unit_notes(tune, s // bpb * bpb, s // bpb * bpb + bpb) for s, _ in units]  # 3음은 마디째 본다 (E로 시작해 Em으로 바뀌지 않게)
    if palette and palette.loops:
        ends = tune and max(tune, key=lambda n: (n.start, n.pitch)).pitch % 12 == key.tonic
        steps = {c: (*TRIADS[c[1]], *EXTRA.get((palette.sevenths or {}).get(c, ""), ())) for c in cands}
        suits = [[_suits(notes, s, key.tonic + c[0], steps[c]) and not (palette.sung and _off_third(whole, key.tonic + c[0], c[1]))
                  for c in cands] for (s, _), notes, whole in zip(units, heard, bar)]
        _lean(emissions, cands, palette.loops, cands.index((0, "" if key.mode == "major" else "m")) if ends else None, suits,
              free=palette.sung)
    # 조성 밖 코드로는 시작하지도 끝나지도 않는다 (성자의 행진이 빌려온 Fm6으로 시작했다)
    tonic = [-UNRESOLVED if c in leads else START_TONIC if c[0] in (palette.first if palette else (0,)) else 0.0 for c in cands]
    close = [-UNRESOLVED if c in leads else START_TONIC if c[0] in palette.last else 0.0 for c in cands] if palette else tonic
    best: list[float] = [0.0] * len(cands)
    back: list[list[int]] = []
    started = False
    for i, em in enumerate(emissions):
        mid = abs(units[i][0] % bpb) > 1e-6
        if em is None:
            back.append(list(range(len(cands))))
            continue
        if not started:
            best = [em[j] + tonic[j] for j in range(len(cands))]
            back.append(list(range(len(cands))))
            started = True
            continue
        row, ptr = [], []
        for j in range(len(cands)):
            k = max(range(len(cands)), key=lambda k: best[k] + move(k, j, mid))
            row.append(best[k] + move(k, j, mid) + em[j])
            ptr.append(k)
        best, back = row, back + [ptr]
    best = [b + t for b, t in zip(best, close)]  # 끝 코드도 으뜸화음이면
    j = max(range(len(cands)), key=lambda k: best[k])
    total = best[j]
    path = [0] * len(units)
    for i in range(len(units) - 1, -1, -1):
        path[i] = j
        j = back[i][j]

    alone = list(path)
    _tie_repeats(path, emissions, units, tune, bpb, move, tonic, close)
    for i, notes in enumerate(bar):  # 거의 같은 되풀이에서 3음만 바꿔 부른 자리(두 번째 후렴의 솔#)는 제 코드 그대로
        tied, own = (((key.tonic + cands[j][0]) % 12, cands[j][1]) for j in (path[i], alone[i]))
        if palette and palette.sung and _off_third(notes, *tied) and not _off_third(notes, *own):
            path[i] = alone[i]

    # 한 마디보다 짧게 쉬는 곳(곡 중간)은 앞 코드를 이어 끈다 — 반 마디 쉼표마다 반주가 끊기지 않게.
    # 그보다 긴 빈 곳은 N.C.로 두고 반주 쪽(fill_rests)이 앞뒤 진행으로 채운다
    sounding = [em is not None for em in emissions]
    first = sounding.index(True)
    last = len(sounding) - 1 - sounding[::-1].index(True)
    i = first
    while i <= last:
        if sounding[i]:
            i += 1
            continue
        k = i
        while not sounding[k]:
            k += 1
        if (k - i) * half < bpb - 1e-6:
            for m in range(i, k):
                sounding[m] = True
        i = k

    spans: list[ChordSpan] = []
    for (s, e), heard, j in zip(units, sounding, path):
        if not heard:
            root = None
        else:
            rel_root, quality = cands[j]
            root = (key.tonic + rel_root) % 12
        if spans and spans[-1].root == root and (root is None or spans[-1].quality == quality):
            spans[-1].end = e
            continue
        if root is None:
            spans.append(ChordSpan(s, e, None, None, "N.C.", "", "", "", 0.0))
        else:
            spans.append(ChordSpan(s, e, root, root, spell(root, key) + quality, quality, "", "", 1.0))
    return total, spans


def _on_time(n: Note, half: float) -> Note:
    """반 박 당겨 불러 다음 반 마디로 이어 끄는 음은 다음 코드의 음이다 — 밴드도 거기서 다음 코드를 당겨 친다 (generate/jpop.py)."""
    turn = math.ceil(n.start / half - 1e-6) * half
    late = n.start + n.duration - turn
    if NEAR < turn - n.start <= .5 + NEAR and late >= CLEAR:
        return n.model_copy(update={"start": turn, "duration": late})
    return n


def _off_third(notes: list[tuple[Note, float]], root: int, quality: str) -> bool:
    """멜로디가 코드와 다른 3음을 또렷이 부르나 (Em 위의 솔#)."""
    other = root + (3 if quality == "" else 4)
    return any((n.pitch - other) % 12 == 0 and ov >= CLEAR for n, ov in notes)


def _suits(notes: list[tuple[Note, float]], start: float, root: int, steps: tuple[int, ...]) -> bool:
    """그 반 마디에서 길게 부르는 음(LONG박부터, 가장 크게 들리는 것)이 코드 음(7화음이면 7음까지)인가. 8분음표로 지나가는 음은 안 본다."""
    long = [x for x in notes if x[1] >= LONG]
    return not long or (max(long, key=lambda x: x[1] * _place_weight(x[0].start, start))[0].pitch - root) % 12 in steps


def _lean(emissions: list[list[float] | None], cands: list[tuple[int, str]], loops: tuple[tuple[tuple[int, str], ...], ...],
          home: int | None, suits: list[list[bool]], free: bool) -> None:
    """멜로디에 가장 맞는 되풀이 진행을 골라 그 코드에 LOOP을 더한다 (emissions를 바꾼다). 1마디부터 여덟 마디씩 앞에서부터 고르고,
    네 마디 틀은 앞뒤로 달라도 된다 (재즈 A – B).
    free(J-POP): 멜로디가 시작하는 마디부터 네 마디마다 새 틀 (벌스 8 · 프리 4 · 후렴). 1 · 9마디에서만 시작한다고 봤더니 인트로 네 마디 뒤에서
    틀이 통째로 밀렸다 ("멜로디랑 안맞아", 2026-12-23). 되풀이하는 펑크 · 재즈까지 이렇게 했더니 멜로디에 덜 맞는 틀로 바뀌어 J-POP만.
    shortcut: 다른 장르는 못갖춘마디 · 인트로로 밀린 곡이 나오면 시작 자리도 견주기.
    home: 으뜸음으로 끝나는 멜로디면 마지막 마디에 밀 으뜸화음 (cands의 자리). suits: 반 마디 · 코드마다 멜로디에 맞나 — 아니면 안 민다."""
    at = {c: j for j, c in enumerate(cands)}
    four = 2 * LOOP_BARS  # 네 마디 = 반 마디 여덟
    if free:
        step, options = four, [(lp, len(lp) > four) for lp in loops]
    else:
        step = 2 * four
        options = [(lp, True) for lp in loops if len(lp) > four]
        options += [(a + b, a == b) for a in loops for b in loops if len(a) == len(b) == four]
    sounding = [u for u, em in enumerate(emissions) if em is not None]
    if not sounding:
        return
    last = sounding[-1]
    bar = sounding[0] // 2
    begin = 2 * (bar + (sounding[0] % 2 and bar % 4 == 3)) if free else 0  # 인트로 끝 마디의 뒤쪽 반만 부르면 못갖춘마디, 1마디 앞쪽이 쉬면 그냥 쉼
    blocks = [range(u, min(u + step, len(emissions))) for u in range(begin, len(emissions), step)]

    def score(part: tuple[tuple[int, str], ...], us: range) -> float:
        return sum(em[at[c]] + (LOOP if suits[u][at[c]] else 0.0) for c, u in zip(part, us) if (em := emissions[u]) is not None)

    # 끝난 자리 → 앞 틀 → (점수, 네 마디마다의 진행)
    ways: list[dict[tuple | None, tuple[float, list]]] = [{} for _ in range(len(blocks) + 1)]
    ways[0][None] = (0.0, [])
    for i in range(len(blocks)):
        front = list(ways[i].items())
        if not free:  # 앞에서부터 하나씩. 곡 전체를 한꺼번에 보면 되풀이(KEEP)를 노려 멜로디에 덜 맞는 틀을 고른다
            front = [max(front, key=lambda x: x[1][0])]
        for old, (total, path) in front:
            for lp, whole in options:
                parts = [lp[k:k + step] for k in range(0, len(lp), step)]
                same = (lp == old) + whole
                new = total + KEEP * same + sum(score(p, us) for p, us in zip(parts, blocks[i:]))
                there = ways[min(i + len(parts), len(blocks))]
                if lp not in there or new > there[lp][0] + 1e-9:
                    there[lp] = (new, path + parts)
    _, best = max(ways[len(blocks)].values(), key=lambda x: x[0])
    for part, us in zip(best, blocks):
        for c, u in zip(part, us):
            j = home if home is not None and u >= last - last % 2 else at[c]
            if emissions[u] is not None and suits[u][j]:
                emissions[u][j] += LOOP


def _marks(tune: list[Note], bpb: float, bars: int) -> list[frozenset[tuple[int, int]]]:
    """마디마다 멜로디 음 (16분음표 자리, 음 이름) — 옥타브를 바꿔 되풀이해도 같게."""
    out: list[set[tuple[int, int]]] = [set() for _ in range(bars)]
    for n in tune:
        b = int(n.start // bpb + 1e-9)
        if 0 <= b < bars:
            out[b].add((round((n.start - b * bpb) / 0.25), n.pitch % 12))
    return [frozenset(m) for m in out]


def _same(a: frozenset, b: frozenset) -> bool:
    if not a or not b:
        return not a and not b
    return len(a & b) / len(a | b) >= SAME


def repeats(tune: list[Note], bpb: float, bars: int) -> list[tuple[int, list[int]]]:
    """되풀이하는 멜로디 묶음: [(마디 수, [처음 나온 마디, 되풀이한 마디, …])] (마디는 0부터, L마디 칸에 맞춘 자리만)."""
    marks = _marks(tune, bpb, bars)
    taken: set[int] = set()
    groups: list[tuple[int, list[int]]] = []
    for size in REPEAT_BARS:
        mine: dict[int, list[int]] = {}  # 이 길이에서 처음 나온 마디 → 나온 자리들
        for i in range(size, bars - size + 1, size):
            if any(b in taken for b in range(i, i + size)) or not any(marks[i:i + size]):
                continue
            for first in range(0, i - size + 1, size):
                if any(b in taken for b in range(first, first + size)) and first not in mine:
                    continue
                if all(_same(marks[i + k], marks[first + k]) for k in range(size)):
                    mine.setdefault(first, [first]).append(i)
                    taken.update(range(i, i + size))
                    break
        for first, starts in mine.items():
            taken.update(range(first, first + size))
            groups.append((size, starts))
    return groups


def _tie_repeats(path: list[int], emissions: list[list[float] | None], units: list[tuple[float, float]], tune: list[Note],
                 bpb: float, move, tonic: list[float], close: list[float]) -> None:
    """되풀이하는 멜로디 묶음마다 나온 자리들 중 한 곳의 코드를 모두에 쓴다 (path를 바꾼다). 어느 자리 코드로 할지는
    모든 자리에 놓아 봤을 때 점수(멜로디 맞음 + 묶음 안 · 앞뒤와의 이어짐 + 곡 처음 · 끝 으뜸화음)의 합이 가장 큰 것."""
    per_bar = round(bpb / (units[0][1] - units[0][0])) if units else 2
    sounding = [i for i, em in enumerate(emissions) if em is not None]
    if not sounding:
        return
    first_u, last_u = sounding[0], sounding[-1]
    for size, starts in repeats(tune, bpb, math.ceil(len(units) / per_bar)):
        spans = [range(b * per_bar, min(len(units), (b + size) * per_bar)) for b in starts]
        n = min(len(r) for r in spans)
        options = {tuple(path[u] for u in r[:n]) for r in spans}

        def score(seq: tuple[int, ...]) -> float:
            total = 0.0
            for r in spans:
                us = list(r[:n])
                for k, u in enumerate(us):
                    mid = abs(units[u][0] % bpb) > 1e-6
                    if emissions[u] is not None:
                        total += emissions[u][seq[k]]
                    if k:
                        total += move(seq[k - 1], seq[k], mid)
                    elif u > 0:
                        total += move(path[u - 1], seq[0], mid)
                    if u == first_u or u == last_u:
                        total += (tonic if u == first_u else close)[seq[k]]
                if us[-1] + 1 < len(units):
                    total += move(seq[-1], path[us[-1] + 1], False)
            return total

        best = max(sorted(options), key=score)
        for r in spans:
            for k, u in enumerate(list(r[:n])):
                path[u] = best[k]


def _tones(chord: ChordSpan) -> set[int]:
    if chord.root is None:
        return set()
    steps = {"7": (0, 4, 7, 10), "maj7": (0, 4, 7, 11), "m7": (0, 3, 7, 10), "m7b5": (0, 3, 6, 10)}.get(chord.quality) or TRIADS.get(chord.quality, (0,))
    return {(chord.root + i) % 12 for i in steps}


AGREE = 0.6  # 깔린 화음에서 읽은 근음이 고른 코드와 이만큼은 같아야 고른 코드로 본다 (그대로 깔면 78~100%)


def chosen_chords(project: Project) -> HarmonyAnalysis | None:
    """choose_chords로 고른 코드. 화음을 깐 뒤에도 깔린 소리를 다시 읽지 않고 이것을 쓴다 — 패드(음 넷)를 다시 읽으면 Fm6을 Dm7b5로
    읽는 식으로 22%까지 달라져, 뒤에 깐 반주가 고른 코드와 다른 것을 쳤다 (2026-12-15).
    고른 적이 없거나, 멜로디가 없어졌거나, 사용자가 화음을 크게 바꿨으면 None.
    shortcut: 화음 한두 마디만 손으로 고치면 여전히 고른 코드로 본다, 마디마다 맞대 보는 건 그런 곡이 나오면."""
    plan = project.chord_plan
    tune = [t for t in project.tracks if plan and t.id in plan.track_ids and t.notes]
    if not plan or not tune:
        return None
    chosen = harmonize(project.model_copy(update={"tracks": tune}), color=plan.color)
    if needs_harmony(project):
        return chosen
    # 고른 진행의 7화음은 베이스 없는 화음 · 워킹 베이스에서 위 세 음만 읽힌다 (Gm7 → Bb) — 그 코드의 음이면 같은 코드로 본다
    walks = plan.color not in COLORS
    laid = analyze(project)
    at = lambda chords, beat: next((c.root for c in chords if c.start - 1e-6 <= beat < c.end - 1e-6), None)  # noqa: E731
    pairs = [(at(chosen.chords, b), at(laid.chords, b)) for b in range(math.ceil(project.length_beats))]
    both = [(a, b) for a, b in pairs if a is not None and b is not None]
    tones = lambda beat: next((_tones(c) for c in chosen.chords if c.start - 1e-6 <= beat < c.end - 1e-6), set())  # noqa: E731
    same = [a == b or (walks and b in tones(beat)) for beat, (a, b) in enumerate(pairs) if a is not None and b is not None]
    if not both or sum(same) < AGREE * len(both):
        return None
    # 멜로디가 쉬는 곳(N.C.)은 거기 깔린 화음을 읽은 것으로
    out: list[ChordSpan] = []
    for c in chosen.chords:
        if c.root is not None:
            out.append(c)
            continue
        out += [replace(r, start=max(r.start, c.start), end=min(r.end, c.end)) for r in laid.chords
                if min(r.end, c.end) - max(r.start, c.start) > 1e-6]
    return HarmonyAnalysis(key=chosen.key, chords=out, beats_per_bar=chosen.beats_per_bar)


def read_chords(project: Project) -> HarmonyAnalysis:
    """들리는 코드: 고른 코드가 있으면 그것, 없으면 읽은 것 (화면 코드 띠 · 화성 질문 · 리하모니)."""
    return chosen_chords(project) or analyze(project)


def song_chords(project: Project) -> HarmonyAnalysis:
    """곡의 코드: 고른 코드가 있으면 그것, 화음 트랙이 있으면 읽고(analyze), 한 줄짜리만 있으면 붙인다(harmonize)."""
    if chosen := chosen_chords(project):
        return chosen
    return harmonize(project) if needs_harmony(project) else analyze(project)


__all__ = ["chosen_chords", "harmonize", "known_color", "loop", "needs_harmony", "plan_genre", "read_chords", "song_chords", "is_line"]
