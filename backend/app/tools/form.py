"""송폼: 지금 곡(벌스) 뒤에 코드 진행과 멜로디가 다른 프리코러스 · 후렴을 이어 붙인다 (add_sections).

같은 코드 루프에 악기만 얹고 빼던 것(app/arrange/build.py)은 구간으로 들리지 않았다 — "같은게 루프인데 그냥 악기 같은 코드로 추가된거자나
송폼은 코드진행이 바뀌거나 분위기가 고조되거나 이런게 있는건데" (2026-12-21). 사람 곡 215곡(Lakh, 벌스 · 후렴이 표시된 것)은 두 구간의 진행이
똑같은 곡이 16%뿐. 손으로 이은 [듣기67]이 "구간이 바뀌고 올라가는 느낌이 들어요"를 받아 그 방식을 그대로 옮겼다.
- 코드: 벌스와 근음이 덜 겹치는 진행부터. 프리는 한 칸씩 올라가고 후렴은 으뜸화음으로 풀린다
- 멜로디: 벌스 음역을 프리 +3 · 후렴 +5반음 올려 여러 판을 만들고, 코드에 맞고 프리는 올라가며 후렴은 첫 박부터 높은 판을 고른다
- 반주 · 베이스: 지금 트랙에 같은 악기로 이어 치고 세기만 조금 올린다. 트랙을 새로 더하거나 빼지 않는다 (짧은 곡에서 넣고 빼지 않기)
- 드럼: 벌스 연주를 이어 쓰고, 프리 끝 마디에서 스네어를 점점 촘촘하게 굴려 넘긴다
- 2절(second): 벌스부터 후렴까지를 한 바퀴 더. 사람 곡 343곡(Lakh)은 2절의 마디 근음이 1절과 91% · 둘째 후렴의 멜로디가 첫 후렴과 100%(가운데값) 같고,
  세기는 그대로, 악기를 빼는 곡은 4%뿐. 2절 멜로디를 일부만 바꾼 곡은 마디의 38%를, 4 · 6 · 8째 마디를 가장 자주 바꾸고 치는 자리는 63% 같다
  → 연주는 그대로 되풀이하고 벌스 멜로디의 4 · 6 · 8째 마디만 같은 박자에 다른 음으로
- 브리지(bridge): 사람 곡 90곡(Lakh, 후렴 뒤 브리지)은 8마디가 가장 잦고 대부분 후렴 둘 뒤 · 뒤에 후렴으로 돌아간다. 근음은 곡에 있던 것을
  다른 순서로(후렴과 같은 마디 27%, 새 근음 없는 곡 46%), 코드는 후렴보다 덜 바뀌고(마디마다 71% 대 86%) 딸림화음(V)에서 끝나는 곡이 가장 많다.
  촘촘함은 벌스와 후렴 사이(후렴의 0.9배), 세기 · 악기 수 · 멜로디 높이는 후렴과 같고, 브리지 뒤 후렴은 조 · 세기 모두 첫 후렴 그대로
  → 8마디 새 진행 + 마지막 후렴(앞 후렴의 코드 · 뼈대로, 반주는 다르게)
- 밴드로 깐 곡(arrange의 BANDS): 새 구간은 그 밴드가 이어서 친다. 짧은 루프는 처음부터 후렴처럼 꽉 채워 깔리므로, 손대지 않은 연주면
  앞을 그 밴드의 벌스 연주로 바꿔 놓고 잇는다 ("너무 일정하게 치는거같아 송폼상관없이", 2026-12-22)
- 메인 루프(loop, app/tools/loops.py): 올린 루프든 앱이 만든 루프든 구간마다 그대로(play) · 새 코드에 맞춰(vary, 올린 루프면 다른 악기가) · 쉼(rest)을 고른다 — "곡 내내 메인 루프로
  도는건아니고 빠질땐 빠지고 그래야지" (2026-12-24). 전에는 후렴에서 새로 짜서 원래 루프의 음이 12~38%만 남았다. 사람 곡 189곡(Lakh)은 39%가 한 구간을 통째로 쉬고,
  쉬는 몫은 브리지 26 · 벌스 13 · 후렴 13%, 쉬지 않아도 절반쯤은 다르게 친다. 그대로 돌면 그 구간 코드도 루프의 코드.
  켜고 끄기만 했더니 "너무 넣고 뺴는게 반복같은거아니야????" ([듣기90]) → 370곡을 다시 세니 통째로 쉬는 구간이 없는 곡 50% · 두 번 이하 77%이고, 한 곡에
  네 가지 방법을 섞는다 → 덜어서(thin) · 겹쳐서(lift)를 더하고, 두 번째로 돌아온 구간은 첫 번째와 다르게(pre2 …).
  "루프를 뺴는 부분보다는 루프를 좀 변화를 준다던가 루프의 악기를 바꾼다던가 몇박만 비운다던가 그런곡들이 많을거야" → 통째로 쉬는 건 기본에서 없애고,
  다른 악기로 치기(swap) · 네 마디 끝 두 박만 비우기(gap)를 더했다. 189곡에서 1~4박만 비는 곳이 있는 곡 24%, 그 143곳은 13~15박째(네 마디 끝)가 가장 많고 한두 박이 76%.
  악보로는 같은 가락을 다른 악기가 대신 치는 곡이 4% · 겹쳐 치는 곡이 28% (소리만 바꾸는 것은 MIDI로 셀 수 없다)
- 드럼(beat): "드럼도 그럴거 아니야 지금 약간 계속 똑같은것만 치는데" (2026-12-24). 사람 곡 169곡은 킥 없는 마디가 있는 곡 58% · 드럼이 다 멈추는 마디가 있는 곡 46%,
  2절 벌스는 1절과 94%(가운데값) 같다 → 밴드가 친 드럼을 구간마다 덜기(light) · 킥 빼기(nokick) · 꽉 채우기(full) · 네 마디 끝 두 박 멈추기(gap)로 바꾼다
- 아웃트로(outro): 106곡은 대부분 후렴 뒤, 마지막 근음은 으뜸음 61%, 마지막 음을 4박 넘게 끄는 곡 62%, 멜로디 없는 곡 57%, 드럼은 후렴의 0.74배
  → 후렴 끝 네 마디 반주를 한 번 더 (멜로디 쉼, 오픈햇 · 크래시 빼고), 마지막 마디는 으뜸화음을 한 번 길게
- 인트로(intro): "어떻게 연주하고 어떤형식인지" (2026-12-30). 애쉬 아일랜드의 곡은 기타 한 대로 시작하고 드럼 · 808은 뒤에 들어온다
  → 곡 앞에 네 마디(빠르고 긴 곡은 여덟 마디도)를 끼우고 메인 루프와 벌스에서 뜯는 기타만 친다. 나머지 구간은 그만큼 뒤로 민다
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import replace
from functools import partial
from itertools import product, zip_longest
from math import ceil
from random import Random
from statistics import mean, median
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.arrange.review import review
from app.generate.bass import bass_notes
from app.generate import riff
from app.generate.chords import chord_notes, parse_chord, place, song_end
from app.generate.drums import auto_style
from app.generate.check import SCALES, playable
from app.generate.jpop import BAR, FORM_KINDS, SHORT
from app.generate.embellish import top_line, varied
from app.generate.links import CRASH, Way, Ways, hits, link
from app.generate.scenes import GROUPS, KO, Group, chords_only, group_of, playing, rest
from app.generate.sheets import SHEETS
from app.generate.melody import copied, melody_notes, repitch
from app.generate.hands import INNER
from app.generate.moods import SOUNDS, other_loop
from app.generate.motif import follow_up
from app.harmony import ChordSpan
from app.harmony.analyze import KeyInfo, melody_ids, pc_name
from app.harmony.dress import SCALE, dress
from app.harmony.harmonize import GENRE_COLOR, GENRE_LOOPS, PALETTES, drill_loops, loop, song_chords
from app.harmony.progressions import ranked, rare
from app.harmony.reharm import INTERVALS
from app.harmony.voicing import apply_progression
from app.models.project import BandPlan, Note, Project, SampleRef, SongPart, Track
from app.models.sound import heard_program, role_of
from app.tools.arrange import BORROW, LOCKED, LOOP_TRACK, band_mark, continue_band, face_of, loop_sound, struck
from app.tools.base import Bar, ToolError, ToolResult
from app.tools.instrument import display_name
from app.tools.loops import TrackUse, candidates, pushed, settle
from app.tools.samples import BUILTIN, SampleInfo, current_library
from app.tools.tracks import MAX_TRACKS, new_track_id

Kind = Literal["pre", "chorus", "bridge"]  # 새 진행을 까는 구간
Part = Literal["intro", "hook", "pre", "chorus", "second", "third", "bridge", "outro"]
ORDER = ("intro", "hook", "pre", "chorus", "second", "third", "bridge", "outro")
INTRO_TRACKS = (LOOP_TRACK, "Clean Guitar", "Strum Guitar")
# 처음부터 끝까지인 곡의 짜임, 고를 것이 없을 때 곡마다 하나씩. 늘 여섯 구간을 다 넣어 "구조는 둘다 똑같메?" ([듣기162], 2027-01-02).
# 구간이 적힌 사람 곡 131곡은 순서가 73가지: 후렴이 먼저 14%, 벌스가 셋 이상 37%, 브리지 32%, 한 곡 안에서 후렴 길이가 다른 곡 39%
HOOKED, PRED, TAILS, LONG_PRE, SHORT_BRIDGE, LAST_TWICE = .2, .5, ("bridge", "bridge", "third", "third", ""), .3, .35, .4
WHOLE = (100, 200)  # 초. 이보다 짧거나 길면 다시 뽑는다
KIND_KO = {"intro": "인트로", "pre": "프리코러스", "chorus": "후렴", "bridge": "브리지", "outro": "아웃트로"}
BARS = {"intro": 4, "pre": 4, "chorus": 8, "bridge": 8, "outro": 4}
UP = {"pre": 3, "chorus": 5, "bridge": 5}  # 멜로디 음역을 벌스보다 몇 반음 위로 (브리지 높이는 후렴과 같다)
LOUDER = {"pre": 2, "chorus": 9, "bridge": 6}  # 멜로디 세기
GAIN = {"bass": {"pre": 1.0, "chorus": 1.1, "bridge": 1.05}, "keys": {"pre": 1.0, "chorus": 1.14, "bridge": 1.07},
        "pluck": {"pre": 1.0, "chorus": 1.14, "bridge": 1.07}, "pad": {"pre": 1.15, "chorus": 1.35, "bridge": 1.25}}
# 브리지 진행: (으뜸음에서 반음 수, 장단). 버금딸림 · 버금가온에서 시작해 딸림화음에서 끝나고, 두 마디 끄는 코드가 있다
BRIDGES = {"major": [((5, ""), (0, ""), (9, "m"), (9, "m"), (5, ""), (0, ""), (7, ""), (7, "")),
                     ((9, "m"), (9, "m"), (5, ""), (0, ""), (2, "m"), (2, "m"), (7, ""), (7, "")),
                     ((2, "m"), (4, "m"), (5, ""), (5, ""), (9, "m"), (7, ""), (5, ""), (7, ""))],
           "minor": [((8, ""), (3, ""), (5, "m"), (5, "m"), (8, ""), (10, ""), (7, ""), (7, "")),
                     ((5, "m"), (5, "m"), (8, ""), (3, ""), (10, ""), (10, ""), (7, ""), (7, "")),
                     ((8, ""), (10, ""), (0, "m"), (0, "m"), (5, "m"), (3, ""), (10, ""), (7, ""))]}
PATTERN = {"pad": "pad", "keys": "stab", "pluck": "arpeggio"}
HEIGHT = {"pad": "low", "keys": "mid", "pluck": "high"}  # 화음 트랙이 둘 넘으면 나눈다 (arrange.STACK과 같게)
# 진행: 나란한 장조의 몇 번째 화음 (1 = C, 2 = Dm …). 마디에 하나
DEGREES = {1: (0, ""), 2: (2, "m"), 3: (4, "m"), 4: (5, ""), 5: (7, ""), 6: (9, "m")}
PRES = [(2, 3, 4, 5), (4, 3, 2, 5)]
CHORUSES = {"major": [(4, 5, 3, 6, 4, 5, 1, 1), (1, 5, 6, 4, 2, 5, 1, 1), (6, 4, 1, 5, 4, 5, 1, 1)],
            "minor": [(4, 5, 3, 6, 4, 5, 6, 6), (6, 4, 1, 5, 4, 5, 6, 6), (1, 5, 6, 4, 2, 3, 6, 6)]}
LEARNED = 8  # 배운 진행은 앞에서 이만큼
TAKES = 12  # 멜로디를 몇 판 만들어 고르나
KICKS, SNARES, CRASHES, OPEN_HAT = (35, 36), (38, 39, 40), (49, 57), 46
DRIVING = ("pop", "house", "rock")  # 프리에서 킥을 박마다 밀어 올리는 장르. 트랩은 스네어만 굴리고, 나머지는 벌스 연주 그대로
ROLL = [(i * 0.5, 0.45 + 0.07 * i) for i in range(6)] + [(3 + i * 0.25, 0.85 + 0.05 * i) for i in range(3)]  # (마디 안 박, 평소 세기의 몇 배)
FRESH = (3, 5, 7)  # 2절에서 멜로디를 바꾸는 마디 (8마디 묶음 안, 0부터)
FRESH_TAKES = 60
HANDED = {"vary": "메인의 멜로디를 다른 악기로", "new": "다른 멜로디를 다른 악기로"}  # 올린 메인이 쉬는, 코드가 바뀐 구간
LOOP_KO = {"play": "메인 루프 그대로", "vary": "메인 루프를 새 코드에 맞춰", "thin": "메인 루프를 덜어서", "lift": "메인 루프를 겹쳐", "rest": "메인 루프 쉼", "new": "메인 루프를 다른 멜로디로"}
# LLM이 비워 두었을 때 곡마다 하나씩 고른다. 표 하나로 정해 두었더니 LLM도 늘 비워 두어 2절이 어느 곡이나 같았다 (2026-12-29)
# 앱이 지은 루프(app)는 어느 코드 위에서나 돈다. 올린 메인은 새 코드로 옮기지 않는다: 코드가 바뀌는 구간은 다른 멜로디(new)나 메인의 멜로디(vary)를 다른 악기가 부른다. "코드를바꿀거면 멜로디를 다른걸하거나 다른악기를 써야지" (2026-12-30). 둘을 견주면 vary가 낫다: "일단 2가 더괘챀ㅎ은데" ([듣기156], 2026-12-31)
LOOPS = {"pre": ("vary", "vary", "new"), "chorus": ("play", "play", "lift"), "verse2": ("play", "thin"), "chorus2": ("play", "lift"), "bridge": ("vary", "vary", "new"), "last": ("lift", "lift", "play"), "outro": ("thin", "play")}
# 앱이 지은 루프는 구간마다 다른 멜로디로: "멜로딘지 메인루픈지 계속 똑같이 반복되네 송폼바뀌여도?" (2026-12-29). 사람 곡 325곡의 벌스 → 후렴: 다른 멜로디 53 · 리듬만 같음 19 · 쉼 16 · 거의 그대로 11%
APP_LOOPS = {**LOOPS, "pre": ("new", "new", "new", "vary", "thin"), "chorus": ("new", "new", "new", "new", "new", "vary", "lift"), "bridge": ("new", "vary", "thin")}
LOOP_UP = {"pre": 0, "chorus": 3, "bridge": -2}  # 반음. 벌스 루프의 가장 낮은 음에서
SWAPS = (["verse2", "bridge"], ["verse2"], ["bridge", "pre2"], ["pre2"], ["chorus2", "bridge"], ["bridge"])  # 다른 악기로 치는 구간
GAPS = (["chorus", "verse2"], ["verse2"], ["pre", "chorus2"], ["chorus2"], ["chorus", "last"], ["pre2"])  # 두 박 비우는 구간
GAP = 2  # 박
MELODY = 67  # 두 손 건반에서 이 위는 멜로디 (app/generate/hands.py)
AGAIN = {"new": "thin", "rest": "vary", "vary": "thin", "thin": "vary", "play": "thin", "lift": "play"}  # 2절 프리: 1절과 다르게
RESTS = 1  # 통째로 쉬는 구간이 이보다 많으면 알린다
BEAT_KO = {"light": "덜어서", "nokick": "킥 빼고", "full": "꽉 채워", "break": "베이스까지 비우고 메인 루프와 패드만", "rest": "쉼"}
BEATS = {"pre": ("play", "play", "light"), "verse2": ("play", "play", "light"), "pre2": ("nokick", "nokick", "light"), "chorus2": ("play", "full"),
         "bridge": ("light", "nokick"), "last": ("full",), "outro": ("light", "nokick")}
BEAT_GAPS = (["verse2", "chorus2"], ["chorus2"], ["verse2"], ["pre", "chorus2"], ["chorus", "last"], ["pre2"])
SLOT_KO = {"pre": "프리", "chorus": "후렴", "verse2": "2절 벌스 앞 절반", "pre2": "2절 프리", "chorus2": "2절 후렴", "bridge": "브리지 앞 절반", "last": "마지막 후렴", "outro": "아웃트로"}
# 메인만 남는 구간. 앱의 64마디 곡은 112초 가운데 104초가 같은 악기로 이어졌다. 처음부터 끝까지 들은 실제 곡 열넷은 아홉이 가운데서 6 ~ 22초씩 비고
# 열하나가 끝에서 비지만, 끝까지 밀고 가는 곡도 있다 (The Box · Blinding Lights)
BREAKS = (["outro"], ["verse2", "outro"], ["bridge", "outro"], ["outro"], ["verse2", "bridge", "outro"], ["verse2", "outro"], ["bridge"], ["outro"])
QUIET = ("pre", "pre2", "bridge")  # 메인이 네 마디 쉬고 밴드만 치는 자리, 곡마다 하나: "메인이 빠지거나 메인멜로디에 변주를주거나" ([듣기147])
MORE = {"verse": 0.0, "chorus": .1, "verse2": .2, "chorus2": .3, "last": .3}  # 돌아올 때마다 멜로디를 조금씩 더 바꾼다
BREAK_SECONDS = 10
SLOW = .6  # 마디당 코드가 바뀌는 수. 이보다 느린 메인이면 새 구간도 한 코드에 두 마디
# 인트로 다음 1절: (첫 마디부터, 한가운데부터) 메인과 같이 치는 것. 나머지는 프리부터 (_open)
OPENINGS: tuple[tuple[list[Group], list[Group]], ...] = (
    (["bass"], ["kick", "hats"]), (["hats"], ["kick", "bass"]), (["kick"], ["bass", "hats"]), (["pad"], ["bass", "hats"]), (["backing"], ["kick", "bass"]), ([], ["bass", "hats"]), ([], ["kick", "snare"]))
DROPS: tuple[tuple[list[Group], list[Group]], ...] = ((["kick", "snare", "hats", "bass"], []), (["kick", "snare", "hats"], ["bass"]), (["hats", "bass"], ["kick", "snare"]))
DRUMS: set[Group] = {"kick", "snare", "hats"}
SOFT = .55  # 1절 첫 마디에 들어오는 악기의 세기 (프리에서 1)
BEAT_FIRST = {"trap", "drill", "melodic", "rage", "plugg", "jersey", "traprock", "boombap", "kpop_hiphop"}  # 인트로 뒤에 비트가 떨어지는 힙합 (들은 세 곡 가운데 둘)
BREAK_KEEPS = ("Pad", "Air Pad")
HIGH = 80  # 이보다 높은 윗소리는 위가 아니라 아래로 겹친다
UNDER = .8  # 메인의 멜로디를 다른 악기가 겹칠 때의 세기
LOOP_GAIN = {"pre": 0.95, "chorus": 1.08, "bridge": 1.0}
PUSH = 0.6  # 박. 이만큼 앞에서 다음 구간으로 넘어가는 음은 앞 구간 화음이라 이음새에서 끊는다


Turn = Literal["play", "vary", "new", "thin", "lift", "rest"]
Beat = Literal["play", "light", "nokick", "full", "break", "rest"]
Slot = Literal["pre", "chorus", "verse2", "pre2", "chorus2", "bridge", "last", "outro"]


class LoopPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pre: Turn | None = None
    chorus: Turn | None = None
    verse2: Turn | None = Field(default=None, description="2절 벌스의 앞 절반 (뒤 절반은 그대로 돌아온다)")
    pre2: Turn | None = Field(default=None, description="2절 프리코러스. pre와 다르게")
    chorus2: Turn | None = Field(default=None, description="2절 후렴")
    bridge: Turn | None = None
    last: Turn | None = Field(default=None, description="브리지 뒤 마지막 후렴")
    outro: Turn | None = None
    swap: list[Slot] | None = Field(default=None, max_length=8, description="다른 악기가 루프를 대신 치는 구간 (위에서 고른 방법과 함께 쓴다). 비우면 알아서, []면 바꾸지 않는다")
    swap_to: int | None = Field(default=None, ge=0, le=103, description="그 악기 (GM 번호). 이 장르에 어울리고 원래 루프와 결이 다른 것(같은 악기는 안 된다). 비우면 알아서")
    gap: list[Slot] | None = Field(default=None, max_length=8, description="네 마디 끝 두 박만 루프를 비웠다 다시 들어오는 구간. 비우면 알아서, []면 비우지 않는다")
    melody: list[Slot] | None = Field(default=None, max_length=8, description="뒤 네 마디의 끝을 다르게 부르는 변주를 넣을 구간(chorus · verse2 · chorus2 · last). 올린 루프만. 비우면 알아서, []면 원래 멜로디 그대로")


class BeatPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pre: Beat | None = None
    chorus: Beat | None = None
    verse2: Beat | None = Field(default=None, description="2절 벌스의 앞 절반")
    pre2: Beat | None = None
    chorus2: Beat | None = None
    bridge: Beat | None = Field(default=None, description="브리지의 앞 절반 (뒤 절반은 다시 채워 후렴으로 민다)")
    last: Beat | None = Field(default=None, description="마지막 후렴")
    outro: Beat | None = None
    gap: list[Slot] | None = Field(default=None, max_length=8, description="네 마디 끝 두 박만 드럼이 멈췄다 다시 들어오는 구간. 비우면 알아서, []면 멈추지 않는다")


class Joint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bar: Bar = Field(description="넘어가 도착하는 구간의 첫 마디")
    sounds: list[Way] = Field(
        max_length=6, description="자유롭게 섞는다. crash = 첫 박 크래시, toms = 앞 마디 끝에서 탐을 굴림, stop = 바로 앞 두 박을 다 같이 멈춤, rise = 바람 소리가 커지다 첫 박에 뚝, "
        "swell = 음이 있는 소리가 거꾸로 커지다 뚝, hit = 첫 박에 쿵. []면 아무 소리 없이 넘어간다",
    )


class HalfPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bar: Bar = Field(description="그 여덟 마디 구간의 첫 마디")
    chords: list[str] = Field(max_length=8, description="뒤 네 마디의 코드, 네 마디에 고르게 놓인다 (넷이면 마디마다 하나). []면 앞 네 마디를 그대로 한 번 더")


class Scene(BaseModel):
    model_config = ConfigDict(extra="forbid")

    start_bar: Bar
    end_bar: Bar = Field(description="이 마디까지 (포함). 그다음 마디에서 다시 들어온다")
    out: list[Group] = Field(default=[], description="이 마디들에서 쉬는 것. kick · snare(클랩 포함) · hats(퍼커션 포함) · bass · main(메인 루프) · backing(뜯는 소리 · 대선율) · pad")
    chords_only: bool = Field(default=False, description="메인이 치던 그대로에서 멜로디만 빼고 화음만 남긴다")


class ShapeSectionsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenes: list[Scene] = Field(
        max_length=20, description="구간 안에서 누가 빠졌다 들어오고 언제 건반이 코드만 치는지. 1 · 2 · 4마디씩, 자리마다 길이와 빠지는 것을 다르게. 이미 만든 곡에서 다른 것만 바꿀 때는 []")
    halves: list[HalfPlan] | None = Field(default=None, max_length=8, description="사용자가 후렴 · 2절의 뒤쪽 코드를 바꿔 달라고 했을 때만. 여덟 마디 구간의 뒤 네 마디를 다른 코드로")
    joints: list[Joint] | None = Field(default=None, max_length=16, description="구간을 넘기는 소리. 바꿀 자리마다 하나. 적지 않은 자리는 그대로 둔다")


class Opening(BaseModel):
    model_config = ConfigDict(extra="forbid")

    first: list[Group] = Field(default=[], max_length=4, description="1절 첫 마디부터 메인과 같이 치는 것. 하나나 []가 자연스럽다. 비트가 떨어지며 시작하는 곡이면 드럼 · 베이스")
    then: list[Group] = Field(default=[], max_length=4, description="1절 한가운데부터 더 들어오는 것. 적은 차례대로 한두 마디씩 사이를 두고 들어온다 (드럼끼리는 함께)")


class AddSectionsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sections: list[Part] | None = Field(
        default=None, min_length=1, max_length=8,
        description="이어 붙일 구간, 이 순서대로: intro = 곡 맨 앞에 4~8마디(드럼 없이 메인 루프 · 기타만), hook = 1절보다 먼저 나오는 후렴(chorus와 함께), pre = 프리코러스, chorus = 후렴 8마디, second = 2절(벌스부터 후렴까지 한 바퀴 더), "
        "third = 3절(한 바퀴 더), bridge = 브리지 + 마지막 후렴, outro = 아웃트로 4마디(곡 끝맺기). 비워 두면 pre · chorus, whole이면 곡마다 다른 짜임. "
        "후렴까지 이은 곡에 2절만이면 [\"second\"], 브리지만이면 [\"bridge\"]",
    )
    whole: bool = Field(
        default=False, description="\"처음부터 끝까지 · 끝까지 한 곡\"이면 true. 이때 구간을 다 넣는 것이 아니라 이 곡에 맞는 짜임을 고른다: 프리 없이 바로 후렴, 후렴(hook)으로 시작, "
        "브리지 대신 3절, 둘 다 없이 마지막 후렴만 길게 …. 특별히 떠오르는 짜임이 없으면 sections를 비워 둬",
    )
    pre_bars: Literal[4, 8] | None = Field(default=None, description="프리코러스 마디 수. 비워 두면 4 (whole이면 곡마다 다르게)")
    bridge_bars: Literal[4, 8] | None = Field(default=None, description="브리지 마디 수. 비워 두면 8 (whole이면 곡마다 다르게)")
    last_chorus: Literal[8, 16] | None = Field(default=None, description="2절 · 3절 · 브리지까지 가는 곡의 마지막 후렴 마디 수. 16이면 두 번 돌고 두 번째가 더 꽉 찬다. 비워 두면 8 (whole이면 곡마다 다르게)")
    after_bar: Bar | None = Field(
        default=None, description="이 마디 뒤에 붙인다 (그 뒤에 있던 것은 새 구간으로 바뀐다). 말이 없으면 비워 둬 — 곡 끝. "
        "이미 붙인 구간을 \"다른 버전\"으로 바꿀 때만 앞 결과의 after_bar",
    )
    verse_end: Bar | None = Field(
        default=None, description="second · bridge · outro만 부를 때: 1절 벌스의 마지막 마디. add_sections로 이은 곡이면 비워 둬 — 다른 곳에서 만든 곡에서 사용자가 말했을 때만",
    )
    pre_progression: list[str] | None = Field(default=None, min_length=1, max_length=8, description="사용자가 말한 프리코러스 진행. 없으면 비워 둬")
    chorus_progression: list[str] | None = Field(default=None, min_length=1, max_length=8, description="사용자가 말한 후렴 진행. 없으면 비워 둬")
    style: Literal["lofi", "boombap", "house", "trap", "pop", "rock", "funk", "soul", "jazz", "latin", "jpop", "kpop", "rnb", "drill", "melodic", "rage", "plugg", "jersey", "reggaeton", "afrobeats", "kpop_hiphop", "synthpop", "ballad", "acoustic", "trapsoul", "neosoul", "deephouse", "techhouse", "amapiano", "ukgarage", "traprock"] | None = Field(
        default=None, description="장르. 곡을 그 장르로 깔았거나 말했을 때만",
    )
    loop: LoopPlan | None = Field(
        default=None, description="메인 루프를 구간마다 어떻게 할지, 이 곡을 보고 고른다. play = 그대로 돌고 코드도 루프의 코드, vary = 리듬은 그대로 음만 그 구간의 새 코드로, "
        "new = 다른 멜로디, thin = 덜어서 성기게, lift = 겹쳐 두껍게(옥타브, 올린 메인은 다른 악기가 같은 멜로디로), rest = 통째로 쉼(다른 악기가 대신 부르지도 않는다). 빼기보다 바꾸기: 변화 · swap(악기 바꾸기) · gap(두 박 비우기)을 섞고, "
        "올린 메인은 새 코드로 옮기지 않는다: 코드가 바뀌는 프리 · 브리지에서는 쉬고 다른 악기가 부른다 (vary = 메인의 멜로디라 한 곡으로 들린다, new = 도구가 지은 다른 멜로디라 많아야 한 곳. 악기는 swap_to). 메인을 그대로 두고 싶으면 play. "
        "rest는 사용자가 빼 달라고 했거나 꼭 필요한 한 곳만. 2절은 1절과 다르게. 메인 루프가 없는 곡이면 비워 둬",
    )
    beat: BeatPlan | None = Field(
        default=None, description="밴드로 깐 곡의 드럼을 구간마다 어떻게 할지, 이 곡을 보고 고른다 (구간마다 무늬는 이미 다르다). play = 그대로, light = 킥은 첫 박만 · 햇은 박마다로 덜기, "
        "nokick = 킥만 빼기, full = 오픈햇 · 크래시를 더해 꽉 채우기, break = 드럼 · 베이스를 다 비우고 메인 루프와 패드만(긴 곡의 2절 첫머리 · 브리지 · 아웃트로에서 한두 곳), rest = 드럼만 쉼(사용자가 말했을 때만)",
    )
    opening: Opening | None = Field(
        default=None, description="intro와 함께 이을 때 1절을 어떻게 여는지, 이 곡을 보고 고른다. backing은 반주 악기 하나만. 적지 않은 드럼 · 베이스 · 패드와 반주 하나는 프리부터, 나머지 반주는 후렴에서 들어온다",
    )
    given: list[TrackUse] | None = Field(default=None, max_length=8, description="올린 트랙이 무엇인지. arrange에서 이미 정했으면 비워 둬")
    version: int = Field(default=1, ge=1, le=99, description="버전 번호. 처음은 1, \"다른 버전\"이면 앞 결과의 버전 + 1")


def _until(project: Project, end: float) -> Project:
    """end 박까지만. 다음 구간으로 넘어가는 음은 거기서 끊는다."""
    tracks = []
    for t in project.tracks:
        notes = [n if n.start + n.duration <= end + 1e-6 else n.model_copy(update={"duration": round(end - n.start, 4)})
                 for n in t.notes if n.start < end - 0.05]
        audio = t.audio.model_copy(update={"end": min(t.audio.end, end)}) if t.audio and t.audio.start < end else None
        if t.audio and audio is None:
            continue
        tracks.append(t.model_copy(update={"notes": notes, "audio": audio}))
    return project.model_copy(update={"tracks": tracks, "chord_plan": None})


def _band_spans(project: Project) -> list[ChordSpan]:
    """밴드가 깔 때 따라간 코드"""
    return [c for a, z, name in project.band.chords for c in place([name], a, z, z - a)] if project.band else []


def _band_verse(song: Project, bars: int) -> Project:
    """짧은 루프를 처음부터 꽉 채워 깐 그대로면 앞을 벌스 연주로 (멜로디 · 코드는 그대로). 고친 연주면 두기."""
    band = song.band
    if not band or song.form or bars >= SHORT or band.mark != band_mark(song, list(band.tracks.values())):
        return song
    return continue_band(song, ["verse"] * bars + ["pre"] * 4, _band_spans(song), 0.0, bars * BAR)


def _learned(kind: Kind, key: KeyInfo, genre: str | None, moods: list[str], seed: str) -> list[list[tuple[int, str]]]:
    """실제 곡에서 배운 네 마디 진행으로 이 구간을 채운 것들 (근음, 장단). 장르 · 분위기에 맞는 것부터, 곡마다 다른 순서로.
    벌스만 배운 진행을 쓰고 후렴 · 프리는 표 하나뿐이라 장르가 달라도 거의 다 IV V iii vi였다 (2026-12-29)"""
    names = lambda mode: [loop(n)[::2] for n in ranked(mode, moods, genre, f"{seed}:{kind}") if not rare(n, genre)]  # noqa: E731  # loop은 반 마디마다
    lines = names(key.mode)
    if key.mode == "minor":  # 단조 진행은 거르면 서넛뿐이다. 단조 곡의 후렴은 나란한 장조로도 간다 (조 안의 화음만, 어두운 곡은 단화음이 둘 넘는 것만)
        near = [tuple(((r + 3) % 12, q) for r, q in x) for x in names("major") if set(x) <= set(DEGREES.values()) and ("어두움" not in moods or sum(q == "m" for _, q in x) >= 2)]
        lines = [x for pair in zip_longest(lines, near) for x in pair if x]
    lines = [x for x in lines if len(set(x)) >= 3]  # 두 화음만 오가면 구간이 바뀐 줄 모른다
    leads = [x for x in lines if x[-1][0] in (5, 7, 10)]  # 다음 구간으로 넘어가게 열어 둔 끝: 버금딸림 · 딸림 · bVII
    if kind == "chorus":
        out = [x + x[:3] + ((0, "m" if key.mode == "minor" else ""),) for x in lines if x[0][0] != 7]  # 딸림화음에서 시작하지 않고, 으뜸화음으로 돌아와 끝난다
    elif kind == "pre":
        out = leads
    else:  # 으뜸화음이 아닌 데서 시작해 딸림화음에서 끝난다 (사람 곡 90곡)
        out = [a + b for a in lines if a[0][0] != 0 for b in leads if a != b and b[-1][0] == 7]
    return [[((key.tonic + i) % 12, q) for i, q in x] for x in out[:LEARNED]]


def _chords(kind: Kind, key: KeyInfo, verse: list[int], version: int, style: str | None = None, genre: str | None = None, moods: list[str] | None = None, seed: str = "",
            main: list[ChordSpan] | None = None, count: int = 8) -> list[str]:
    """벌스와 같은 마디에 같은 근음이 덜 오는 진행부터, 비슷하면 곡마다 다른 순서로. 버전마다 다음 진행. style의 장르가 7화음을 쓰면 7화음으로.
    main: 올린 메인의 코드. 있으면 반대로 벌스에서 이어지는 진행부터, 코드 count개짜리로"""
    if main and count <= 4:
        kind = "pre"
    home = key.tonic if key.mode == "major" else (key.tonic + 3) % 12
    if kind == "bridge":
        options = [[((key.tonic + i) % 12, q) for i, q in p] for p in BRIDGES[key.mode]]
    else:
        options = [[((home + DEGREES[d][0]) % 12, DEGREES[d][1]) for d in p] for p in (PRES if kind == "pre" else CHORUSES[key.mode])]
    if style in ("drill", "techhouse") and kind != "bridge":  # 테크 하우스도 한 코드 둘레에 머문다 (들은 네 곡 중 셋). 구간이 바뀌어도 드릴은 으뜸 단화음 둘레에 머문다: 배운 진행으로 넘어가면 후렴이 팝처럼 밝아졌다 (2026-12-30)
        turns = [[((key.tonic + i) % 12, q) for i, q in loop(t)[::2]] for t in (drill_loops(key.mode, moods or []) if style == "drill" else GENRE_LOOPS["테크 하우스"][key.mode])]
        options = turns if kind == "pre" else [o * 2 for o in turns]
    elif genre != "jpop":  # J-POP은 표의 진행이 장르의 얼굴이다 ([듣기39] ~ [듣기41])
        options += _learned(kind, key, genre, moods or [], seed)
    if main and count == 2:
        options = list(dict.fromkeys(tuple(o[-2:]) for o in options))
    elif main and kind == "bridge":  # 표와 배운 브리지는 모두 딸림화음으로 끝나 단조에서는 조 밖 음(E7 · G#7)이 나온다. 프리로 쓰는 진행 둘을 이은 것도 본다
        calm = [[((home + DEGREES[d][0]) % 12, DEGREES[d][1]) for d in p] for p in PRES] + _learned("pre", key, genre, moods or [], seed)
        options += [[*a, *b] for a in calm for b in calm if a != b]
    Random(f"{seed}:{kind}:chords").shuffle(options)
    if main:
        options.sort(key=lambda o: _leap(o, main, key))
    elif kind == "pre":  # 벌스 마지막 코드로 다시 시작하면 바뀐 줄 모른다
        options.sort(key=lambda o: bool(verse) and o[0][0] == verse[-1])
    else:
        options.sort(key=lambda o: round(2 * sum(a[0] == b for a, b in zip(o, verse)) / len(o)))  # 절반 넘게 같은 것만 뒤로
    color = GENRE_COLOR.get(style or "")
    rich = (PALETTES[color][key.mode].sevenths if color else None) or {}
    return [pc_name(root, key.flats) + rich.get(((root - key.tonic) % 12, quality), quality) for root, quality in options[(version - 1) % len(options)]]


def _leap(line: Sequence[tuple[int, str]], main: list[ChordSpan], key: KeyInfo) -> int:
    """메인의 코드에서 이 진행으로 넘어가면 얼마나 갑작스러운가: "코드도 너무 갑자기바뀌는거같아" ([듣기162], 2027-01-02).
    사람 곡의 벌스에 없던 근음은 프리 · 후렴에서 가운데값 0 · 8%, 브리지 31%. 두 곡은 50 ~ 87%였고 E7 · G#7처럼 조 밖 음까지 나왔다"""
    tones = lambda root, quality: {(root + i) % 12 for i in INTERVALS.get(quality, (0, 4, 7))}  # noqa: E731
    roots, last = {c.root for c in main}, main[-1]
    at_home = {(key.tonic + i) % 12 for i in SCALE[key.mode]}.union(*(tones(c.root, c.quality) for c in main))  # type: ignore[arg-type]
    return (2 * any(tones(*c) - at_home for c in line) + (sum(r not in roots for r, _ in line) * 2 > len(line))
            + 2 * (len({r for r, _ in line}) < 2) + (not tones(*line[0]) & tones(last.root, last.quality)) + (line[0][0] == last.root))  # type: ignore[arg-type]


def _calm(name: str) -> str:
    """메인에 없는 딸림7화음은 색만 얹은 세 음으로 (B7 → Badd9)"""
    return re.sub(r"^([A-G][#b]?)(7|9|13)$", r"\1add9", name)


def _verse_roots(project: Project, bars: int) -> list[int]:
    """bars마디까지 마지막 여덟 마디의 근음 (마디 첫 박). 브리지는 앞 후렴의 근음과 견준다."""
    chords, bpb = song_chords(project).chords, project.beats_per_bar
    out = []
    for b in range(max(0, bars - 8), bars):
        at = next((c for c in chords if c.start <= b * bpb + 0.1 < c.end), None)
        out.append(at.root if at else -1)
    return out


def _tones_at(chords: list[ChordSpan], beat: float) -> set[int]:
    """이 자리의 코드 음. 반 박쯤 당겨 친 음은 다음 코드로 본다."""
    return next(({(c.root + i) % 12 for i in INTERVALS.get(c.quality, (0, 4, 7))} for c in chords if c.start - 0.55 <= beat < c.end - 0.55 and c.root is not None), set())


def _rate(kind: Kind, notes: list[Note], start: float, end: float, chords: list[ChordSpan], key: KeyInfo, before: list[Note]) -> float:
    """멜로디 판 고르기 (높을수록 좋다). [듣기67]에서 손으로 고른 잣대: 긴 음 · 센박이 코드 음, 프리는 뒤로 갈수록 높게, 후렴은 첫 박부터 높게."""
    strong = [n for n in notes if (n.start - start) % 2 < 0.1 or n.duration >= 1.4]
    score = 3 * mean(n.pitch % 12 in _tones_at(chords, n.start) for n in strong) if strong else 0.0
    score -= sum((n.pitch - key.tonic) % 12 not in SCALES[key.mode] for n in notes)
    half = (start + end) / 2
    first, last = [n.pitch for n in notes if n.start < half], [n.pitch for n in notes if n.start >= half]
    if not first or not last:
        return score - 5
    if kind == "pre":
        score += 1.5 * max(-1.0, min(1.0, (mean(last) - mean(first)) / 4)) + (notes[-1].pitch >= max(n.pitch for n in notes) - 2)
    elif kind == "chorus":
        score += (notes[0].start - start < 0.3) + max(-1.0, min(1.0, (mean(first) - median(n.pitch for n in before)) / 7))
    return score - (abs(notes[0].pitch - before[-1].pitch) > 12)


def _melody(song: Project, track: Track, verse: list[Note], kind: Kind, start: float, end: float, chords: list[str], per: float, key: KeyInfo,
            args: AddSectionsArgs) -> list[Note]:
    window = (min(n.pitch for n in verse) + UP[kind], max(n.pitch for n in verse) + UP[kind])
    best = None
    climb = median(p) if kind == "chorus" and (p := [n.pitch for n in track.notes if start - BARS["pre"] * song.beats_per_bar <= n.start < start]) else 0  # 바로 앞보다 내려가지 않게
    if kind in ("pre", "chorus"):  # 올린 멜로디에서 따온 것부터. 브리지는 새로 지어 대비를 준다
        spans = place(chords, start, end, song.beats_per_bar * per)
        for take in range(TAKES * 2):
            notes = follow_up(verse, kind, start, end, spans, key, window, song.beats_per_bar, Random(f"{song.id}:{args.version}:{kind}:{take}"))
            if notes:
                rank = (0, median(n.pitch for n in notes) >= climb, _rate(kind, notes, start, end, spans, key, sorted(track.notes, key=lambda n: n.start)))
                best = max(best or (rank, notes), (rank, notes), key=lambda x: x[0])
    for take in range((args.version - 1) * TAKES + 1, args.version * TAKES + 1) if best is None else ():
        notes, plan = melody_notes(song, start, end, heard_program(track), take, chords, per, args.style, key=key, window=window)
        if not notes:
            continue
        rank = (-plan.copied, median(n.pitch for n in notes) >= climb, _rate(kind, notes, start, end, plan.chords, key, sorted(track.notes, key=lambda n: n.start)))
        if best is None or rank > best[0]:
            best = rank, notes
    if best is None:
        return []
    loud = mean(n.velocity for n in verse) + LOUDER[kind]
    gain = loud / mean(n.velocity for n in best[1])
    return [n.model_copy(update={"velocity": max(1, min(120, round(n.velocity * gain)))}) for n in best[1]]


def _settle(notes: list[Note], verse: list[Note], gain: float) -> list[Note]:
    """벌스에서 치던 높이 · 세기로. 높이는 한 옥타브쯤 벗어났을 때만 옥타브로 맞춘다 (생성기가 다른 트랙을 피해 고른 자리라)."""
    if not notes:
        return []
    off = median(n.pitch for n in verse) - median(n.pitch for n in notes)
    shift = 12 * round(off / 12) if abs(off) >= 9 else 0
    loud = mean(n.velocity for n in verse) * gain / mean(n.velocity for n in notes)
    return [n.model_copy(update={"pitch": max(0, min(127, n.pitch + shift)), "velocity": max(1, min(120, round(n.velocity * loud)))}) for n in notes]


def _widen(notes: list[Note], floor: int) -> list[Note]:
    """후렴 건반: 화음마다 맨 아래 음을 한 옥타브 아래에 겹쳐 넓게 (베이스보다 낮아지면 그대로)."""
    groups: dict[float, list[Note]] = {}
    for n in notes:
        groups.setdefault(round(n.start, 1), []).append(n)
    low = [min(g, key=lambda n: n.pitch) for g in groups.values()]
    return notes + [n.model_copy(update={"pitch": n.pitch - 12, "velocity": max(1, n.velocity - 6)}) for n in low if n.pitch - 12 >= max(43, floor)]


def _harmony(song: Project, track: Track, kind: Kind, start: float, end: float, chords: list[str], per: float, floor: int, stacked: bool,
             args: AddSectionsArgs) -> Project:
    """화음 트랙 하나. 높이 · 보이싱을 바꿔 가며 깔아 보고 이 구간에서 다른 트랙과 덜 부딪히고 덜 겹치는 것을 쓴다 (arrange의 고치기와 같은 잣대).
    한 번만 깔면 80번 중 68번 패드와 건반 높이가 겹쳤다."""
    role = role_of(track)
    first = HEIGHT[role] if stacked else None
    heights = sorted((None, "low", "mid", "high"), key=lambda h: h != first)
    wide = [True, False] if role == "keys" and kind == "chorus" else [False]  # 넓히면 패드와 겹치는 곡이 48번 중 38번 — 안 겹칠 때만
    best = None
    for widen, version, height in product(wide, (args.version, args.version + 1), heights):
        notes, _ = chord_notes(song, start, end, height, heard_program(track), version, PATTERN[role], chords, per, args.style)
        notes = _settle(notes, track.notes, GAIN[role][kind])
        made = _with(song, track.id, _widen(notes, floor) if widen else notes)
        here = made.model_copy(update={"tracks": [
            t.model_copy(update={"notes": [n for n in t.notes if start - 0.05 <= n.start < end]}) for t in made.tracks]})
        report = review(here, {track.id})
        rank = (len(report.problems), widen, report.clash_beats)
        if best is None or rank < best[0]:
            best = rank, made
        if not report.problems:
            break
    return best[1]


def _loop_chords(spans: list[ChordSpan], loop_bars: int, bars: int, bpb: float) -> tuple[list[str], float]:
    """루프가 그대로 도는 구간의 코드 이름과 한 코드의 마디 수 (마디 가운데서 바뀌는 루프는 반 마디씩)."""
    named = [c for c in spans if c.root is not None]
    at = lambda beat: next((c for c in named if c.start - 1e-6 <= beat < c.end - 1e-6), None) or min(named, key=lambda c: abs(c.start - beat))
    halves = [at((b % loop_bars) * bpb + h * bpb / 2).name for b in range(bars) for h in (0, 1)]
    return (halves[::2], 1) if halves[::2] == halves[1::2] else (halves, .5)


def _thin(notes: list[Note], hands: bool = False) -> list[Note]:
    """덜어서: 길게 누르는 음이 받치고 있으면 그것만, 아니면 박에 떨어지는 것만 (너무 적으면 하나 걸러 하나). 두 손 건반은 멜로디와 왼손만."""
    if hands:
        return [n for n in notes if n.pitch < INNER or not any(m.pitch > n.pitch and abs(m.start - n.start) < .2 for m in notes)]
    held = [n for n in notes if n.duration >= 1.5]
    if len(held) * 4 >= len(notes) and len(held) < len(notes):
        return held
    hits = sorted({round(n.start * 4) for n in notes})
    keep = {h for h in hits if h % 4 == 0}
    if not len(hits) * .25 <= len(keep) <= len(hits) * .7:
        keep = set(hits[::2])
    return [n for n in notes if round(n.start * 4) in keep]


def _thick(notes: list[Note], hands: bool = False) -> list[Note]:
    """겹쳐서: 칠 때마다 맨 윗소리에 한 옥타브 위를 여리게 (이미 높으면 아래를). 두 손 건반은 멜로디만."""
    top: dict[int, Note] = {}
    for n in (n for n in notes if not hands or n.pitch >= MELODY):
        at = round(n.start * 4)
        if at not in top or n.pitch > top[at].pitch:
            top[at] = n
    have = {(round(n.start * 4), n.pitch) for n in notes}
    extra = [(at, n, n.pitch + (12 if n.pitch < HIGH else -12)) for at, n in top.items()]
    return notes + [n.model_copy(update={"pitch": p, "velocity": max(1, round(n.velocity * .72))}) for at, n, p in extra if (at, p) not in have]


def _dress(song: Project, loops: set[str], turn: str, a: float, z: float, hands: bool = False) -> Project:
    """a~z박의 메인 루프를 덜거나 겹치거나 뺀다. 여러 악기로 나눈 루프는 얼굴(맨 앞 트랙)만 덜고 겹친다."""
    if turn != "rest":
        loops = {next(t.id for t in song.tracks if t.id in loops)} if loops else loops
    change = {"thin": partial(_thin, hands=hands), "lift": partial(_thick, hands=hands), "rest": lambda notes: []}.get(turn)
    if not change:
        return song
    inside = lambda n: a - .05 <= n.start < z - .05  # noqa: E731
    return song.model_copy(update={"tracks": [
        t.model_copy(update={"notes": sorted([*(n for n in t.notes if not inside(n)), *change([n for n in t.notes if inside(n)])], key=lambda n: (n.start, n.pitch))})
        if t.id in loops else t for t in song.tracks]})


def _gap(song: Project, loops: set[str], a: float, z: float) -> Project:
    """a~z박에서 네 마디가 끝나는 두 박만 메인 루프를 비운다."""
    end = min(z, a + 4 * song.beats_per_bar)
    out = []
    for t in song.tracks:
        if t.id in loops:
            t = t.model_copy(update={"notes": [n if n.start + n.duration <= end - GAP or n.start >= end - .05 else n.model_copy(update={"duration": round(end - GAP - n.start, 4)})
                                               for n in t.notes if not end - GAP - .05 <= n.start < end - .05]})
        out.append(t)
    return song.model_copy(update={"tracks": out})


def _vary_tune(song: Project, loops: set[str], parts: list[SongPart], said: list[str] | None, seed: str) -> Project:
    """올린 루프의 얼굴(맨 앞 트랙)이 여덟 마디 구간의 뒤쪽을 구간마다 다르게 부른다"""
    face, seen = next(t for t in song.tracks if t.id in loops), Counter()
    layers = [n for t in song.tracks if t.id in loops and t.id != face.id for n in t.notes]
    others = [n for t in song.tracks if t.id not in loops and t.tonal for n in t.notes]
    notes = face.notes
    for p in parts:
        seen[p.kind] += 1
        slot = ("verse" if p.start == 1 else "verse2") if p.kind == "verse" else p.kind if seen[p.kind] == 1 else "chorus2" if seen[p.kind] == 2 else "last"
        if p.kind not in ("verse", "chorus") or said is not None and slot not in said:  # 프리 · 브리지에서는 쉰다 (_hand_over)
            continue
        notes = varied(notes, layers, others, (p.start - 1) * song.beats_per_bar, p.end * song.beats_per_bar, song.beats_per_bar, Random(f"{seed}:tune:{slot}"), MORE[slot])
    return song.model_copy(update={"tracks": [t.model_copy(update={"notes": notes}) if t.id == face.id else t for t in song.tracks]})


def _swap(song: Project, loops: set[str], spots: list[tuple[float, float]], program: int) -> tuple[Project, str | None]:
    """spots의 메인 루프(나눈 루프는 얼굴인 맨 앞 트랙)를 다른 악기 트랙으로 옮긴다. 그 악기가 못 내는 높이는 옥타브를 옮긴다. (곡, 옮긴 트랙 id)"""
    inside = lambda n: any(a - .05 <= n.start < z - .05 for a, z in spots)  # noqa: E731
    main = next(t for t in song.tracks if t.id in loops)
    moved = [n for n in main.notes if inside(n)]
    if not moved:
        return song, None
    low, high = playable(program)
    notes: dict[tuple[int, int], Note] = {}
    for n in moved:
        p = n.pitch
        while p < low:
            p += 12
        while p > high:
            p -= 12
        at = round(n.start * 8), p
        if at not in notes or n.velocity > notes[at].velocity:
            notes[at] = n.model_copy(update={"pitch": p})
    song, other = _onto(song, main, list(notes.values()), spots, program, main.volume)
    if other:
        song = song.model_copy(update={"tracks": [t.model_copy(update={"notes": [n for n in t.notes if not inside(n)]}) if t.id == main.id else t for t in song.tracks]})
    return song, other


def _onto(song: Project, main: Track, notes: list[Note], spots: list[tuple[float, float]], program: int, volume: int) -> tuple[Project, str | None]:
    """메인을 이어받는 악기 트랙(메인 바로 뒤, 악기마다 하나)의 spots에 notes를 volume만큼. 트랙이 꽉 찼으면 (곡 그대로, None)"""
    name = f"{main.name} · {display_name(program)}"
    old = next((t for t in song.tracks if t.name == name and t.id != main.id), None)
    if not old and len(song.tracks) >= MAX_TRACKS:
        return song, None
    new = old or Track(id=new_track_id(song), name=name, program=program, use="loop", volume=volume, pan=main.pan)
    if new.volume > volume:  # 한 줄 멜로디에 맞춘 트랙에 화음까지 옮길 때
        notes = [n.model_copy(update={"velocity": max(1, round(n.velocity * volume / new.volume))}) for n in notes]
    kept = [n for n in new.notes if not any(a - .05 <= n.start < z - .05 for a, z in spots)]
    new = new.model_copy(update={"notes": sorted([*kept, *notes], key=lambda n: (n.start, n.pitch))})
    tracks = [x for t in song.tracks if t.id != new.id for x in ((t, new) if t.id == main.id else (t,))]
    return song.model_copy(update={"tracks": tracks}), new.id


def _hand_over(song: Project, main: Track, line: list[Note], turn: str, kind: str, a: float, z: float, chords: list[ChordSpan], key: KeyInfo | None,
               style: str, version: int, program: int) -> tuple[Project, str | None]:
    """코드가 바뀌는 a~z박에서 올린 메인 대신 다른 악기가 부른다. new = 샘플팩의 다른 멜로디(없으면 vary), vary = line(그 자리에서 메인이 쳤을 음)의 멜로디"""
    face, moods = riff.one_line(style), song.band.moods if song.band else []
    here, spans, kinds = _stage_of(song, {t.id for t in song.tracks if t.use == "loop"} | set(song.band.tracks.values() if song.band else ()), kind, a, z, chords, version)
    found = riff.borrow(face, here, spans, kinds, key, {s.name: s.phrase for s in current_library() if s.phrase}, moods) if turn == "new" and key else None
    if found:
        notes = riff.play(face, found[1], here, spans, kinds, "new").notes
    else:
        notes = riff.carry(face, [n.model_copy(update={"start": round(n.start - a, 4)}) for n in top_line(line)], here, spans, kinds)
    if not notes:
        return song, None
    notes, volume = _placed([n.model_copy(update={"start": round(n.start + a, 4)}) for n in notes], program)
    return _onto(song, main, notes, [(a, z)], program, volume or main.volume)  # 메인의 볼륨은 두꺼운 화음에 맞춰 낮춘 것일 수 있다


def _placed(notes: list[Note], program: int) -> tuple[list[Note], int | None]:
    """한 줄 멜로디를 그 악기의 자리로, 모양이 깨지지 않게 통째로 옥타브만. (음, 그 악기의 볼륨)"""
    if not notes:
        return [], None
    low, high = playable(program)
    sound = next((x for x in SOUNDS.values() if x.program == program), None)
    home = sound.low + 10 if sound else (low + high) / 2
    up = 12 * min((-2, -1, 0, 1, 2), key=lambda k: abs(median(n.pitch for n in notes) + 12 * k - home))
    return [n.model_copy(update={"pitch": p}) for n in notes if low <= (p := n.pitch + up) <= high], sound.loop if sound else None


def _double(song: Project, main: Track, a: float, z: float, program: int) -> Project:
    """올린 메인은 그대로 치고, 코드가 바뀐 구간에서 이어받았던 악기가 그 멜로디를 여리게 겹친다"""
    line = top_line([n for n in next(t for t in song.tracks if t.id == main.id).notes if a - .05 <= n.start < z - .05])
    line = [n.model_copy(update={"duration": round(min(n.duration, after - n.start), 4)}) for n, after in zip(line, [*(m.start for m in line[1:]), z])]
    notes, volume = _placed(line, program)
    return _onto(song, main, [n.model_copy(update={"velocity": max(1, round(n.velocity * UNDER))}) for n in notes], [(a, z)], program, volume or main.volume)[0] if notes else song


def _bare(song: Project, keep: set[str], a: float, z: float) -> Project:
    """a~z박에 keep만 남기고 밴드가 쉰다 (이미 울리던 음은 그 앞에서 끊는다)"""
    tracks = []
    for t in song.tracks:
        if t.id not in keep:
            t = t.model_copy(update={"notes": [n if n.start + n.duration <= a or n.start >= z - .05 else n.model_copy(update={"duration": round(max(.1, a - n.start), 4)})
                                               for n in t.notes if not a - .05 <= n.start < z - .05]})
        tracks.append(t)
    return song.model_copy(update={"tracks": tracks})


def _swelling(s: SampleInfo) -> bool:
    """거꾸로 돌린 소리처럼 천천히 커지다 뚝 끊기는 한 음 (이름 말고 소리로)"""
    t = s.tone
    return s.fx == "rise" or bool(t) and s.kind not in ("loop", "drum", "chord") and t.attack >= .3 * s.length and t.decay <= .5 and t.noise <= .2


RISE_BEATS = (3.0, 10.0)  # 이 길이 안에서 끝나는 소리만 (프리는 네 마디)
FX_TRACKS = {"swell": "Swell", "rise": "Riser", "hit": "Impact"}  # app/generate/links.py
WAY_KO = {"stop": "두 박 멈췄다", "toms": "탐 굴려서", "rise": "커지는 소리", "swell": "음이 있는 커지는 소리", "crash": "크래시", "hit": "쿵"}
FX_VOLUME = {"swell": 100, "rise": 100, "hit": 127}  # swell은 120이면 끝나는 순간 가운데 음역이 곡 전체만큼 컸다. 쿵 소리는 100이면 곡보다 10 ~ 15dB 작아 안 들렸다
HIT_BRIGHT = .3  # 저음뿐인 쿵 소리는 같은 박의 킥 · 808에 묻혀 안 들린다
HIT_LONG = 5.0  # 초. 더 길면 한 번 치는 소리가 아니라 드럼 루프의 줄기다
COLORS = ("Counter", "Vox")  # 연주표의 색깔 소리 (app/generate/sheets.py)


def _ways(song: Project, form: list[SongPart], since: float, back: set[int]) -> list[tuple[SongPart, bool, Ways]]:
    """since박부터의 구간마다 (구간, 크게 넘기나, 넘기는 방법). 밴드가 빠졌다 돌아오는 자리(back마디)는 후렴처럼 크게"""
    out: list[tuple[SongPart, bool, Ways]] = []
    for p in form[1:]:
        big = p.kind == "chorus" or p.start in back
        last = (*(w[2] for w in out[-1:]), *[w[2] for w in out if w[1] and big][-1:])  # 바로 앞자리, 후렴이면 앞 후렴도
        out.append((p, big, link(song.id, p.start - 1, "chorus" if big else p.kind, last)))
    return [w for w in out if (w[0].start - 1) * song.beats_per_bar >= since - .1]


def _crashes(song: Project, ids: set[str], ways: list[tuple[SongPart, bool, Ways]], silent: list[tuple[float, float]]) -> Project:
    """2절은 1절 드럼을 베끼고 메인만 남는 구간은 드럼이 빠져, 넘기는 심벌과 탐이 늘 같거나 없었다. 자리마다 다시 친다. silent: 드럼을 빼라고 한 구간(박). 그 안에는 아무것도 치지 않는다"""
    for p, _, how in ways:
        if "stop" in how:  # 앞 구간의 마지막 반 마디를 다 같이 멈춘다
            e = (p.start - 1) * BAR
            song = _gap(song, ids, e - BAR, e)
    t = next((t for t in song.tracks if t.id in ids and t.is_drum and t.name == "Drum FX"), None) or next((t for t in song.tracks if t.id in ids and t.is_drum), None)
    if not t:
        return song
    for p, big, how in ways:
        e = (p.start - 1) * BAR
        new = [Note(pitch=d, start=at, duration=.2, velocity=v) for d, at, v in hits(song.id, p.start - 1, how, big) if not any(a <= at < z for a, z in silent)]
        t = t.model_copy(update={"notes": sorted([*(n for n in t.notes if not (e - .05 <= n.start < e + .05 if n.pitch == CRASH else t.name == "Drum FX" and e - BAR <= n.start < e - .05)), *new], key=lambda n: (n.start, n.pitch))})
    return song.model_copy(update={"tracks": [t if x.id == t.id else x for x in song.tracks]})


def _effects(song: Project, ways: list[tuple[SongPart, bool, Ways]], key: KeyInfo) -> tuple[Project, list[str]]:
    """구간이 바뀌는 자리마다 links가 고른 소리를 깐다: 커지는 소리는 새 구간 첫 박에 딱 끝나게, 쿵은 첫 박에.
    음이 있는 소리는 조의 5음에 맞춰 — 으뜸음은 후렴 앞 딸림화음의 3음과 반음으로 붙는다. (곡, 트랙 id들)"""
    ids = []
    for fx, name in FX_TRACKS.items():
        ends = [(p.start - 1) * song.beats_per_bar for p, _, how in ways if fx in how]
        old = next((t for t in song.tracks if t.name == name), None)
        if old:  # 다시 고른 자리에 있던 것은 지운다
            here = [(p.start - 1) * BAR for p, _, _ in ways]
            old = old.model_copy(update={"notes": [n for n in old.notes if not any(abs(n.start + (0 if fx == "hit" else n.duration) - e) < .1 for e in here)]})
            song = song.model_copy(update={"tracks": [old if t.id == old.id else t for t in song.tracks]})
        spots = []
        for s in (*current_library(), *BUILTIN):
            if spots and s in BUILTIN and fx != "rise":  # 음이 없는 커지는 소리는 샘플팩에도 몇 개뿐이라 기본 소리도 같이
                break
            if not (_swelling(s) and (s.root is not None) == (fx == "swell") if fx != "hit" else s.fx == "hit") or old and old.sample and old.sample.id != s.id:
                continue
            if fx == "hit" and s not in BUILTIN and (s.brightness < HIT_BRIGHT or s.length > HIT_LONG):
                continue
            pitch = 60 if s.root is None else min((p for p in range(s.root - 6, s.root + 7) if (p - key.tonic) % 12 == 7), key=lambda p: (abs(p - s.root), p))  # type: ignore[operator]  # noqa: B023
            beats = s.length / 2 ** ((pitch - (s.root or 60)) / 12) * song.tempo / 60  # 높이면 빨리 끝난다
            if fx == "hit" or RISE_BEATS[0] <= beats <= RISE_BEATS[1]:
                spots.append((s, pitch, beats))
        if not spots or not ends or not old and len(song.tracks) >= MAX_TRACKS:
            continue
        s, pitch, beats = Random(f"{song.id}:{fx}").choice(spots)
        start = lambda e: e if fx == "hit" else e - beats  # noqa: B023, E731
        have = [n.start for n in old.notes] if old else []
        notes = [Note(pitch=pitch, start=round(start(e), 4), duration=round(beats, 4), velocity=112) for e in ends if start(e) >= 0 and all(abs(start(e) - x) > .5 for x in have)]
        if old:
            song = _with(song, old.id, notes)
        else:  # 기본 소리는 짧게 몰려 있어 같은 볼륨이면 후렴 직전에 곡 전체만큼 컸다
            new = Track(id=new_track_id(song), name=name, program=54 if fx == "swell" else 119, program_set=True, use="chords", volume=95 if s in BUILTIN and fx == "swell" else FX_VOLUME[fx],
                        sample=SampleRef(id=s.id, name=s.name, leveled=True), notes=notes)
            song, old = song.model_copy(update={"tracks": [*song.tracks, new]}), new
        ids.append(old.id)
    song = song.model_copy(update={"tracks": [t for t in song.tracks if t.notes or t.name not in FX_TRACKS.values()]})
    return song, ids


NEXT_JOINTS = ("아직 구간 안에서 아무도 들고 나지 않고, 넘어가는 소리는 임시로 뽑은 것이에요. "
               "답하기 전에 scenes · joints를 보고 이 곡에 맞게 골라 shape_sections를 한 번 부르세요. ")


def _joints(song: Project, since: int, ahead: int) -> list[dict[str, str | int]]:
    """since마디 뒤에서 구간이 바뀌는 자리와 그 앞뒤 두 마디의 모습 — LLM이 넘기는 소리를 고를 때 본다"""
    def look(a: int) -> str:
        count = lambda f: round(sum(1 for t in song.tracks if t.name not in ("Drum FX", *FX_TRACKS.values()) and f(t) for n in t.notes if a * BAR - .05 <= n.start < (a + 2) * BAR - .05) / 2)  # noqa: E731
        return " · ".join(f"{ko} {n or '없음'}" for ko, n in (("드럼", count(lambda t: t.is_drum)), ("메인", count(lambda t: t.use == "loop")), ("반주", count(lambda t: not t.is_drum and t.use != "loop"))))

    rows, verses, before = [], 0, None
    for p in song.form:
        verses += p.kind == "verse"
        name = ("마지막 " if before and before[0] == "bridge" else f"{verses}절 " if verses > 1 and p.kind in ("verse", "pre", "chorus") else "") + KIND_KO.get(p.kind, "벌스")
        if before and p.start > since:
            rows.append({"bar": p.start + ahead, "from": before[1], "to": name, "앞 두 마디": look(p.start - 3), "첫 두 마디": look(p.start - 1)})
        before = p.kind, name
    return rows


def _scenes(song: Project, ahead: int) -> list[dict[str, str | int]]:
    """구간마다 두 마디씩 누가 치나 — LLM이 어디서 누구를 뺄지 고를 때 본다"""
    ids = {t.id for t in song.tracks if t.use == "loop"} | set(song.band.tracks.values() if song.band else ())
    rows: list[dict[str, str | int]] = []
    for p in song.form:
        cells: list[tuple[int, int, set[Group]]] = []
        for b in range(p.start, p.end + 1, 2):
            now = playing(song, ids, (b - 1) * BAR, min(p.end, b + 1) * BAR)
            cells = [*cells[:-1], (cells[-1][0], min(p.end, b + 1), now)] if cells and cells[-1][2] == now else [*cells, (b, min(p.end, b + 1), now)]
        rows.append({"section": KIND_KO.get(p.kind, "벌스"), **{f"{a + ahead}~{z + ahead}": " ".join(g for g in GROUPS if g in now) or "없음" for a, z, now in cells}})
    return rows


HALF = 4 * BAR


def _written(heard: list[ChordSpan], form: list[SongPart]) -> list[tuple[float, float, str]]:
    """밴드가 구간마다 따라간 코드를 처음부터 끝까지. 그대로 베낀 마지막 후렴과 아웃트로는 앞 후렴의 코드"""
    at = {round(c.start, 2): c for c in heard if c.name}
    for i, p in enumerate(form):
        a, z = (p.start - 1) * BAR, p.end * BAR
        past = [x for x in form[:i] if x.kind == "chorus"]
        if past and not any(a - .05 <= x < z - .05 for x in at):
            by = z - past[-1].end * BAR if p.kind == "outro" else a - (past[-1].start - 1) * BAR
            at |= {round(c.start + by, 2): replace(c, start=c.start + by, end=c.end + by) for c in list(at.values()) if a - .05 <= c.start + by < z - .05}
    line = [c for _, c in sorted(at.items())]
    return [(c.start, min(c.end, after.start) if after else c.end, c.name) for c, after in zip_longest(line, line[1:]) if c]


def _halves(song: Project) -> list[SongPart]:
    """뒤 네 마디를 다른 코드로 풀어 갈 수 있는 여덟 마디 구간. 첫 벌스는 올린 그대로 두고, 노래 멜로디가 있는 자리는 멜로디의 코드를 따라야 하니 뺀다.
    앱이 알아서 바꾸게도 해 봤지만 사람이 친 메인을 새 코드로 옮기면 손이 붙어 이상하게 들렸다 ([듣기152] ~ [듣기154], 2026-12-30)"""
    if not song.band or song.band.style not in SHEETS or song.beats_per_bar != BAR:
        return []
    mine = set(song.band.tracks.values())
    lines = [t for t in song.tracks if t.tonal and t.id not in mine and t.use != "loop" and t.name not in FX_TRACKS.values()]
    first = next((p.start for p in song.form if p.kind == "verse"), 0)
    back = lambda t, p: _span(t, p.end * BAR - HALF, p.end * BAR, 0)  # noqa: E731
    return [p for p in song.form if p.kind in ("verse", "chorus") and p.start != first and p.end - p.start == 7 and any(t.use == "loop" and back(t, p) for t in song.tracks) and not any(back(t, p) for t in lines)]


def _spans_at(song: Project, a: float, z: float) -> list[ChordSpan]:
    return [replace(c, start=max(a, c.start), end=min(z, c.end)) for c in _band_spans(song) if c.end > a + 1e-6 and c.start < z - 1e-6]


def _grow(song: Project, form: list[SongPart], part: SongPart, chords: list[ChordSpan], start: float) -> Project:
    """이은 구간의 반주를 앞에서 치던 것과 다르게 (vary.grown). start박부터 구간 끝까지"""
    seed = song.band.grooves.get("grow") if song.band else None
    if not seed or part.start == next((p.start for p in form if p.kind == part.kind == "verse"), 0):
        return song
    nth = sum(p.kind == part.kind and p.start <= part.start for p in form)
    after = part.kind == "chorus" and (nth > 2 or any(p.kind == "bridge" and p.start < part.start for p in form))
    slot = "last" if after else f"{part.kind}2" if nth > 1 else part.kind
    plays = [FORM_KINDS.get(p.kind, "chorus") for p in form for _ in range(p.start, p.end + 1)]
    return continue_band(song, plays, chords, start, part.end * BAR, GAIN["bass"].get(part.kind, 1.0), grow=(slot, seed))


def _answer(song: Project, part: SongPart, chords: list[ChordSpan]) -> Project:
    """구간의 뒤 네 마디: 앱이 지은 메인은 리듬 그대로 음만 새 코드로, 올린 메인은 쉬고 그 멜로디를 다른 악기가 새 코드 위에서, 베이스와 반주는 새 코드로 다시. 드럼은 그대로 (사람 곡도 93% 같다). chords는 0박부터"""
    band, z, end = song.band, part.end * BAR, song.form[-1].end * BAR
    assert band is not None
    a, mine, sung = z - HALF, set(band.tracks.values()), []
    front = [replace(c, start=c.start + HALF, end=c.end + HALF) for c in _spans_at(song, a - HALF, a)]
    new = [replace(c, start=c.start + a, end=c.end + a) for c in chords]
    put = lambda p, i, notes: p.model_copy(update={"tracks": [  # noqa: E731
        t.model_copy(update={"notes": sorted([*(n for n in t.notes if not a - .05 <= n.start < z - .05), *notes], key=lambda n: (n.start, n.pitch))}) if t.id == i else t for t in p.tracks]})
    def left(ids: set[str], notes: list[Note]) -> list[Note]:
        """비워 둔 자리(두 박 칸)는 비운 채로"""
        was = [n for t in song.tracks if t.id in ids for n in _span(t, a, z, a)]
        sounds = [any(n.start < x + 1.95 and n.start + n.duration > x + .1 for n in was) for x in (a + 2 * k for k in range(8))]
        out = []
        for n in notes:
            k = min(7, int((n.start - a + .05) // 2))
            if sounds[k]:
                stop = next((a + 2 * m for m in range(k + 1, 8) if not sounds[m]), z)
                out.append(n.model_copy(update={"duration": round(min(n.duration, stop - n.start), 4)}))
        return out

    out = song
    mains = [t for t in song.tracks if t.use == "loop" and t.id not in mine]
    given, same = None, [(c.start, c.name) for c in new] == [(c.start, c.name) for c in front]
    if not same and (line := [n for t in mains for n in _span(t, a - HALF, a, a)] or [n for t in mains for n in _span(t, a, z, a)]):
        for t in mains:
            out = put(out, t.id, [])
        program = next((heard_program(t) for t in mains[1:] if t.name.startswith(f"{mains[0].name} · ")), None)
        if program is None:
            program = other_loop(band.moods, band.style, song.id, [heard_program(t) for t in song.tracks if t.tonal and role_of(t) != "bass"], heard_program(mains[0]))
        out, given = _hand_over(out, mains[0], line, "vary", part.kind, a, z, new, None, band.style, 1, program)
        if given:
            out = put(out, given, left({t.id for t in mains}, _span(next(t for t in out.tracks if t.id == given), a, z, a)))
            out = out if any(t.id == given for t in song.tracks) else loop_sound(out, given, band.style)
        else:
            out = song
    for t in song.tracks:
        ahead, own = _span(t, a - HALF, a, a), _span(t, a, z, a)
        if t.use == "loop" and own and not (given and t in mains):
            whole = .9 <= len(ahead) / len(own) <= 1.1  # 어느 한쪽을 덜었거나 비웠거나 코드만 치거나 다른 악기가 쳤으면 뒤 네 마디 자신의 음을 옮긴다. 아니면 앞에서: 다시 골라도 음이 닳지 않는다
            line = [n.model_copy(update={"start": round(n.start, 4)}) for n in (ahead if whole else own)]
            line = apply_progression(Project(id="half", tracks=[t.model_copy(update={"notes": line})]), front if whole else _spans_at(song, a, z), new)[0].tracks[0].notes
            sung += line
            out = put(out, t.id, left({t.id}, line))
    new = pushed(new, sorted(sung, key=lambda n: n.start))
    around = [*_spans_at(song, 0, a), *new, *_spans_at(song, z, end)]
    laid = continue_band(out, [FORM_KINDS.get(p.kind, "chorus") for p in song.form for _ in range(p.start, p.end + 1)], around, a, z, GAIN["bass"].get(part.kind, 1.0))
    laid = _grow(laid, song.form, part, around, a)
    for t, was in zip(laid.tracks, song.tracks):
        if t.id in mine and t.use != "loop" and not t.is_drum and _span(was, a, z, a):  # 비워 둔 악기는 비운 채로
            out = put(out, t.id, left({t.id}, _span(t, a, z, a)))
    return out.model_copy(update={"band": band.model_copy(update={"chords": [(c.start, c.end, c.name) for c in around]})})


def shape_sections(project: Project, args: ShapeSectionsArgs) -> ToolResult:
    """이은 구간의 뒤 네 마디 코드와 구간을 넘기는 소리를 고른 대로 바꾼다"""
    starts = {p.start: p for p in project.song_form[1:]}
    if not starts or project.beats_per_bar != BAR:
        raise ToolError("구간이 적힌 4/4 곡에서만 돼요. 먼저 add_sections로 구간을 이어 주세요.", code="no_form")
    if not args.halves and not args.joints and not args.scenes:
        raise ToolError("scenes · halves · joints 가운데 바꿀 것을 적어 주세요.", code="invalid_args")
    last = project.form[-1].end if project.form else project.bar_count
    for x in args.scenes:
        if not x.start_bar <= x.end_bar <= last:
            raise ToolError(f"scenes의 {x.start_bar}~{x.end_bar}마디가 곡(1~{last}마디) 안에 있지 않아요.", code="invalid_args")
        if set(x.out) >= set(GROUPS) and x.end_bar > x.start_bar:
            raise ToolError(f"{x.start_bar}~{x.end_bar}마디가 통째로 조용해져요. 하나는 남겨 주세요.", code="invalid_args")
        after = x.end_bar + 1
        if after <= last and after not in starts:  # 빠졌던 것이 돌아오는 자리에도 소리를 넣을 수 있다
            starts[after] = SongPart(kind=next(p.kind for p in project.song_form if p.start <= after <= p.end), start=after, end=after)
    if wrong := [j.bar for j in args.joints or [] if j.bar not in starts]:
        raise ToolError(f"{wrong[0]}마디는 구간의 첫 마디가 아니에요. 구간이 시작하는 마디: {' · '.join(map(str, starts))}", code="invalid_args")
    longer = {p.start: p for p in _halves(project)}
    if wrong := [h.bar for h in args.halves or [] if h.bar not in longer]:
        raise ToolError(f"{wrong[0]}마디 구간은 뒤 네 마디 코드를 바꿀 수 없어요. 되는 구간의 첫 마디: {' · '.join(map(str, longer)) or '없음'}", code="invalid_args")
    out, said, changed = project, [], 0
    for h in args.halves or []:
        p = longer[h.bar]
        a = p.end * BAR - HALF
        try:
            chords = place(h.chords, 0, HALF, HALF / len(h.chords)) if h.chords else [replace(c, start=c.start - a + HALF, end=c.end - a + HALF) for c in _spans_at(out, a - HALF, a)]
        except ValueError as e:
            raise ToolError(f"모르는 코드 이름이에요: {e}. \"C · Am7 · F#m7b5\"처럼 적어 주세요.", code="unknown_chord") from None
        out = _answer(out, p, chords)
        changed += sum(len(_span(t, a, a + HALF, a)) for t in out.tracks if t.tonal)
        said.append(f"{p.start + 4}~{p.end}마디 {' – '.join(h.chords) if h.chords else '앞 네 마디 그대로'}")
    lines = ["뒤 네 마디: " + ", ".join(said)] if said else []
    band = set(out.band.tracks.values()) if out.band else set()
    ids = band | {t.id for t in out.tracks if t.use == "loop"} if band else {t.id for t in out.tracks} - melody_ids(out)
    said, spots = [], []
    for x in args.scenes:
        a, z = (x.start_bar - 1) * BAR, x.end_bar * BAR
        if x.chords_only and "main" not in x.out:
            out = chords_only(out, a, z)
            changed += 1
        gone = playing(out, ids, a, z) & set(x.out)
        spots.append((a, z, set(x.out)))
        changed += len(gone)
        what = [f"{' · '.join(KO[g] for g in GROUPS if g in gone)} 쉼"] if gone else []
        what += ["메인은 멜로디 없이 화음만"] if x.chords_only and "main" not in x.out else []
        if what:
            said.append(f"{x.start_bar}~{x.end_bar}마디 {', '.join(what)}")
    out = rest(out, ids, spots)
    lines += ["들고 나기: " + " / ".join(said)] if said else []
    if args.joints:
        beats = [n.start for t in out.tracks if t.is_drum and t.name != "Drum FX" for n in t.notes]
        empty = lambda bar: not any((bar - 3) * BAR - .05 <= x < (bar - 1) * BAR - .05 for x in beats)  # noqa: E731
        ways = [(starts[b], starts[b].kind == "chorus" or empty(b), frozenset(w)) for b, w in {j.bar: j.sounds for j in args.joints}.items()]
        out, made = _effects(_crashes(out, ids, ways, []), ways, song_chords(project).key)
        names = {t.name for t in out.tracks if t.id in made}
        lines.append("넘어가는 소리: " + ", ".join(f"{p.start}마디 {KIND_KO.get(p.kind, '벌스')} " + (" + ".join(ko for w, ko in WAY_KO.items() if w in how and (w not in FX_TRACKS or FX_TRACKS[w] in names)) or "소리 없이")
                                                 for p, _, how in ways))
        changed += sum(len(how) for *_, how in ways)
    return ToolResult(project=out, changed_notes=changed, changed_settings=True, summary=" · ".join(lines))


def _stage_of(song: Project, without: set[str], kind: str, a: float, z: float, chords: list[ChordSpan], version: int) -> tuple[Project, list[ChordSpan], list[str]]:
    """a~z박을 0박부터로 옮긴 (곡, 코드, 마디마다의 구간). 새 멜로디를 고를 때 본다"""
    here = Project(id=f"{song.id}:{kind}:{version}", tempo=song.tempo, tracks=[
        t.model_copy(update={"notes": [n.model_copy(update={"start": round(n.start - a, 4)}) for n in t.notes if a - .05 <= n.start < z - .05]}) for t in song.tracks if t.id not in without])
    spans = [replace(c, start=max(0.0, c.start - a), end=min(z, c.end) - a) for c in chords if c.end > a + 1e-6 and c.start < z - 1e-6]
    return here, spans, [FORM_KINDS.get(kind, "chorus")] * round((z - a) / BAR)


def _next_tune(song: Project, plan: BandPlan, turn: str, kind: str, a: float, z: float, chords: list[ChordSpan], key: KeyInfo, version: int) -> tuple[riff.Riff, riff.Under] | None:
    """앱이 지은 메인 루프가 이 구간에서 칠 멜로디와 그 밑의 화음 · 왼손. 벌스와 같으면 None"""
    if turn not in ("new", "vary") or not plan.riff:
        return None
    if turn == "vary" and plan.under:
        return None  # 사람이 친 멜로디와 반주는 같이 두고 새 코드로만 옮긴다. 멜로디만 앱이 새로 지으면 그 연주가 아니게 된다
    mine = set(plan.tracks.values())
    verse = [t for t in song.tracks if t.id in mine]
    here, spans, kinds = _stage_of(song, mine, kind, a, z, chords, version)
    if turn == "vary":
        return riff.renote(face_of(plan), here, spans, kinds, key, plan.riff), plan.under
    pack = {s.name: s.phrase for s in current_library() if s.phrase and s.name != plan.hook} if plan.hook else {}
    if found := riff.borrow(plan.style, here, spans, kinds, key, pack, plan.moods):
        return found[1:]
    return riff.compose(face_of(plan), here, spans, kinds, key, plan.moods, min(max(p for at, _, p in plan.riff if at == x) for x, _, _ in plan.riff) + LOOP_UP[kind], struck(verse) if plan.style in LOCKED else None), []


def _drum(song: Project, ids: set[str], turn: str, a: float, z: float) -> Project:
    """a~z박의 밴드 드럼을 덜거나 채운다."""
    if turn == "play":
        return song
    bpb, tracks = round(song.beats_per_bar), []
    on = lambda n: abs(n.start - round(n.start)) < .06  # noqa: E731
    for t in song.tracks:
        if t.id not in ids:
            tracks.append(t)
            continue
        notes, small = [], (37, 42, 44)
        if not any(n.pitch in small and on(n) for n in t.notes if a - .05 <= n.start < z - .05):
            small = ()  # 뒷박만 치는 햇은 그대로 둔다 (덜면 하나도 안 남는다)
        for n in t.notes:
            cell = round((n.start - a) * 4)  # 16분 칸
            if not a - .05 <= n.start < z - .05:
                notes.append(n)
            elif turn == "full" and n.pitch in (42, 44) and cell % 16 in (6, 14) and t.name != "Shaker":  # 뒷박 둘은 오픈햇
                notes.append(n.model_copy(update={"pitch": OPEN_HAT}))
            elif turn == "full" or turn == "nokick" and n.pitch not in KICKS:
                notes.append(n)
            elif turn == "light" and (cell % (4 * bpb) == 0 if n.pitch in KICKS else on(n) if n.pitch in small else n.pitch != OPEN_HAT):
                notes.append(n)
        if turn == "full" and any(n.pitch in CRASHES for n in t.notes):
            have = {round(n.start) for n in notes if n.pitch in CRASHES}
            hit = next(n for n in t.notes if n.pitch in CRASHES)
            hit = hit.model_copy(update={"velocity": min(hit.velocity, 96)})  # 네 마디마다 치는 것은 구간을 여는 것보다 작게
            notes += [hit.model_copy(update={"start": float(x)}) for x in range(round(a), round(z), 4 * bpb) if x not in have]
        tracks.append(t.model_copy(update={"notes": sorted(notes, key=lambda n: (n.start, n.pitch))}))
    return song.model_copy(update={"tracks": tracks})


def _loop(track: Track, spans: list[ChordSpan], loop_bars: int, kind: Kind, turn: str, start: float, end: float, new: list[ChordSpan], bpb: float,
          stop: bool) -> list[Note]:
    """메인 루프가 이 구간에서 치는 음. 벌스 앞에서부터 이어 돌고, vary면 음만 새 코드로."""
    if turn == "rest":
        return []
    size = loop_bars * bpb
    rounds = range(ceil((end - start) / size - 1e-6))
    notes = [n for i in rounds for n in _span(track, 0.0, size, start + i * size) if n.start < end - 0.05]
    notes = [n.model_copy(update={"duration": round(min(n.duration, end - n.start), 4), "velocity": max(1, min(120, round(n.velocity * LOOP_GAIN[kind])))}) for n in notes]
    if turn == "vary":
        old = [replace(c, start=c.start + start + i * size, end=min(c.end, size) + start + i * size) for i in rounds for c in spans if c.start < size]
        alone = Project(id="loop", tracks=[track.model_copy(update={"notes": notes})])
        notes = apply_progression(alone, old, new)[0].tracks[0].notes
    if stop:  # 후렴 바로 앞 반 마디는 밴드와 같이 멈춘다
        cut = end - bpb / 2
        notes = [n.model_copy(update={"duration": round(min(n.duration, cut - n.start), 4)}) for n in notes if n.start < cut - 0.05]
    return notes


def _drums(track: Track, kind: Kind, verse_bars: int, start: float, bars: int, bpb: float, style: str) -> list[Note]:
    """벌스 마지막 마디들을 이어 치고, 프리는 밀어 올린다. 소리는 이 트랙이 벌스에서 쓰던 것만."""
    n_src = min(bars, verse_bars)
    out = []
    for b in range(bars):
        src = (verse_bars - n_src + b % n_src) * bpb
        out += [n.model_copy(update={"start": round(n.start - src + start + b * bpb, 4)}) for n in track.notes if src - 0.05 <= n.start < src + bpb - 0.05]
    of = lambda pitches: [n for n in track.notes if n.pitch in pitches]
    end = start + bars * bpb
    if kind in ("pre", "bridge") and bpb == 4 and style in (*DRIVING, "trap"):  # 브리지도 마지막 후렴으로 굴려 넘긴다
        kicks, snares = of(KICKS), of(SNARES)
        if kicks and style in DRIVING and kind == "pre":
            loud = max(kicks, key=lambda n: n.velocity)
            beats = bars * 4
            out = [n for n in out if n.pitch not in KICKS] + [
                loud.model_copy(update={"start": start + i, "velocity": round(loud.velocity * (0.8 + 0.19 * i / beats))}) for i in range(beats)]
        if snares:
            usual = median(n.velocity for n in snares)
            main = max({n.pitch for n in snares}, key=lambda p: sum(n.pitch == p for n in snares))
            hit = next(n for n in snares if n.pitch == main)
            out = [n for n in out if n.pitch not in SNARES or n.start < end - 4 - 0.05] + [
                hit.model_copy(update={"start": end - 4 + at, "velocity": max(1, min(127, round(usual * v)))}) for at, v in ROLL]
    if kind == "chorus":
        if crash := of(CRASHES):
            out = [n for n in out if n.pitch not in CRASHES or n.start > start + 0.1] + [crash[0].model_copy(update={"start": start})]
        if opened := of((OPEN_HAT,)):
            out += [opened[0].model_copy(update={"start": s, "duration": 0.4}) for b in range(0, bars, 2)
                    if bpb == 4 and not any(abs(n.start - (s := start + b * bpb + 3.5)) < 0.1 and n.pitch == OPEN_HAT for n in out)]
    return out


def _fresh(song: Project, tune: Track, start: float, bars: int, style: str, version: int) -> tuple[list[Note], list[int]]:
    """2절 벌스 멜로디와 바꾼 마디(1부터): FRESH 마디만 같은 박자에 다른 음으로. 여러 판 중 코드에 맞고 앞뒤 음과 부드럽게 이어지는 것."""
    bpb = song.beats_per_bar
    sc = song_chords(song)
    notes = sorted(tune.notes, key=lambda n: (n.start, n.pitch))
    mine = [n.pitch for n in notes if start - 0.05 <= n.start < start + bars * bpb - 0.05]
    changed: list[int] = []
    if not mine:
        return notes, changed
    scale = {(sc.key.tonic + i) % 12 for i in SCALES[sc.key.mode]}
    for b in (b for b in range(bars) if b % 8 in FRESH):
        a, z = start + b * bpb, start + (b + 1) * bpb
        old = [n for n in notes if a - 0.05 <= n.start < z - 0.05]
        if not old or any(y.start - x.start < 0.05 for x, y in zip(old, old[1:])):  # 쉬는 마디 · 겹쳐 치는 멜로디는 그대로
            continue
        before = [n for n in notes if n.start < a - 0.05]
        after = [n for n in notes if n.start >= z - 0.05]
        best = None
        for take in range(FRESH_TAKES):
            new = repitch(song, old, sc.chords, sc.key, (min(mine), max(mine)), style, before[-1].pitch if before else None,
                          Random(f"{song.id}:second:{version}:{b}:{take}"))
            line = [*before[-1:], *new, *after[:1]]
            jumps = [abs(y.pitch - x.pitch) for x, y in zip(line, line[1:])]
            cost = sum(max(0, j - 4) for j in jumps) + sum(j == 0 for j in jumps) + 4 * sum(n.pitch % 12 not in scale for n in new)
            cost += 2 * max(0, sum(x.pitch == y.pitch for x, y in zip(old, new)) - len(old) // 3)  # 1절과 거의 같으면 바꾼 게 아니다
            cost += 2 * (max(n.pitch for n in new) < max(n.pitch for n in old))  # 사람 곡도 최고음을 낮추는 일은 드물다
            cost += 3 * sum(n.pitch % 12 not in _tones_at(sc.chords, n.start) for n in new if (n.start - start) % 2 < 0.1 or n.duration >= 1.4 or n is new[-1])
            rank = (copied([*before[-7:], *new, *after[:7]]), cost)
            if best is None or rank < best[0]:
                best = rank, new
        notes = [*before, *best[1], *after]
        if [n.pitch for n in best[1]] != [n.pitch for n in old]:
            changed.append(b + 1)
    return notes, changed


def _without(song: Project, ids: set[str]) -> Project:
    return song.model_copy(update={"tracks": [t for t in song.tracks if t.id not in ids]}) if ids else song


def _second(song: Project, form: list[SongPart], tune: Track | None, style: str, version: int, color: set[str]) -> tuple[Project, list[SongPart], list[int]]:
    """마지막 벌스부터 끝까지를 한 바퀴 더."""
    bpb = song.beats_per_bar
    first = max(i for i, p in enumerate(form) if p.kind == "verse")
    shift = form[-1].end - form[first].start + 1
    added = [SongPart(kind=p.kind, start=p.start + shift, end=p.end + shift) for p in form[first:]]
    a, z = (form[first].start - 1) * bpb, form[-1].end * bpb
    song = _until(song, z)
    out = song
    for t in song.tracks:
        out = _with(out, t.id, [n.model_copy(update={"start": round(n.start + shift * bpb, 4)}) for n in t.notes if n.start >= a - 0.05])
    changed: list[int] = []
    if tune:
        line, changed = _fresh(_without(out, color), next(t for t in out.tracks if t.id == tune.id), z, added[0].end - added[0].start + 1, style, version)
        out = out.model_copy(update={"tracks": [t.model_copy(update={"notes": line}) if t.id == tune.id else t for t in out.tracks]})
    return out, added, changed


def _span(t: Track, a: float, z: float, to: float) -> list[Note]:
    """a~z박에서 시작한 음을 to박으로 옮긴 것. z를 넘는 음은 z에서 끊는다."""
    return [n.model_copy(update={"start": round(n.start - a + to, 4), "duration": round(min(n.duration, z - n.start), 4)})
            for n in t.notes if a - 0.05 <= n.start < z - 0.05]


def _repeat(song: Project, part: SongPart, at: int) -> tuple[Project, SongPart]:
    """구간 하나를 그대로 at마디 뒤에 (브리지 뒤 마지막 후렴)."""
    bpb = song.beats_per_bar
    a, z = (part.start - 1) * bpb, part.end * bpb
    out = song
    for t in song.tracks:
        out = _with(out, t.id, _span(t, a, z, at * bpb))
    return out, SongPart(kind=part.kind, start=at + 1, end=at + part.end - part.start + 1)


def _outro(song: Project, chorus: SongPart, silent: set[str], at: int, looped: bool) -> Project:
    """후렴 끝 네 마디 반주를 한 번 더 (silent 트랙은 쉬고 드럼은 오픈햇 · 크래시 빼고), 마지막 마디는 첫 박 화음을 한 마디 내내.
    looped: 후렴이 루프의 코드로 돈 곡은 끝 마디가 으뜸화음이 아니니, 루프가 처음으로 돌아온 화음으로 끝낸다."""
    bpb = song.beats_per_bar
    a, z = (chorus.end - BARS["outro"]) * bpb, chorus.end * bpb
    home = (chorus.start - 1) * bpb if looped else z - bpb
    last, end = at * bpb + (BARS["outro"] - 1) * bpb, (at + BARS["outro"]) * bpb
    out = song
    for t in song.tracks:
        if t.id in silent:
            continue
        notes = [n if t.is_drum else n.model_copy(update={"duration": round(min(n.duration, last - n.start), 4)})
                 for n in _span(t, a, z, at * bpb) if n.start < last - 0.05]
        if t.is_drum:
            notes = [n for n in notes if n.pitch not in (OPEN_HAT, *CRASHES)]
            hits = [n for n in t.notes if n.pitch in (*KICKS, *CRASHES)]
            ends = [min((n for n in hits if n.pitch in group), key=lambda n: n.start).model_copy(update={"start": last})
                    for group in (KICKS, CRASHES) if any(n.pitch in group for n in hits)]
        else:
            down = [n for n in t.notes if home - 0.05 <= n.start < home + 0.3]  # 후렴 마지막 마디 첫 박 = 으뜸화음
            ends = [n.model_copy(update={"start": last, "duration": end - last}) for n in down]
        out = _with(out, t.id, notes + ends)
    return out


def _relay(song: Project, loops: set[str], mine: set[str], pitched: list[Track], spans: list[ChordSpan], loop_bars: int, kind: str, a: float, z: float,
           heard: list[ChordSpan], form: list[SongPart], halt: bool) -> Project:
    """1절에서 쉰 메인 루프를 이 구간의 코드로 친다."""
    here = [c for c in heard if c.end > a + 1e-6 and c.start < z - 1e-6]
    stop = halt and any(p.kind == "chorus" and (p.start - 1) * BAR == z for p in form)
    for t in (t for t in pitched if t.id in loops):
        if t.id not in mine:
            song = _with(song, t.id, _loop(t, spans, loop_bars, kind, "vary", a, z, here, song.beats_per_bar, stop and kind != "chorus"))
            continue
        plays = [FORM_KINDS.get(p.kind, "chorus") for p in form for _ in range(p.start, p.end + 1)]
        others = song.model_copy(update={"tracks": [x for x in song.tracks if x.id not in mine]})
        made = riff.play(face_of(song.band), song.band.riff, others, heard, plays, t.id, song.band.under)  # type: ignore[union-attr]
        song = _with(song, t.id, [n for n in made.notes if a - .05 <= n.start < z - .05])
    return song


def _with(project: Project, track_id: str, notes: list[Note]) -> Project:
    return project.model_copy(update={"tracks": [
        t.model_copy(update={"notes": sorted([*t.notes, *notes], key=lambda n: (n.start, n.pitch))}) if t.id == track_id else t
        for t in project.tracks]})


def _moved(project: Project, bars: int) -> Project:
    """곡 전체를 bars마디 뒤로 (음수면 앞으로 당기고 그 앞에 있던 것은 뺀다)"""
    by = bars * project.beats_per_bar
    if not by:
        return project
    tracks = [t.model_copy(update={
        "notes": [n.model_copy(update={"start": round(max(0.0, n.start + by), 4)}) for n in t.notes if n.start + by >= -.05],
        "audio": t.audio and t.audio.model_copy(update={"start": max(0.0, t.audio.start + by), "end": t.audio.end + by})}) for t in project.tracks]
    out = project.model_copy(update={"tracks": tracks, "form": [p.model_copy(update={"start": p.start + bars, "end": p.end + bars}) for p in project.form if p.start + bars >= 1]})
    if band := project.band:
        ids = list(band.tracks.values())
        same = band.mark == band_mark(project, ids)
        out.band = band.model_copy(update={"chords": [(a + by, z + by, name) for a, z, name in band.chords if z + by > 0], "mark": band_mark(out, ids) if same else band.mark})
    return out


def _twice(song: Project) -> Project:
    """네 마디짜리 메인을 두 번 돌려 여덟 마디로. 밴드는 _band_verse가 여덟 마디를 새로 친다"""
    end = 4 * song.beats_per_bar
    out = song.model_copy(update={"tracks": [t.model_copy(update={"notes": [*_span(t, 0, end, 0), *_span(t, 0, end, end)]}) for t in song.tracks]})
    if band := song.band:
        ids = list(band.tracks.values())
        out.band = band.model_copy(update={"chords": [*band.chords, *((a + end, z + end, name) for a, z, name in band.chords)],
                                           "mark": band_mark(out, ids) if band.mark == band_mark(song, ids) else band.mark})
    return out


def _shape(song: Project, args: AddSectionsArgs) -> AddSectionsArgs:
    """비워 둔 구간과 길이를 채운다. 처음부터 끝까지인 곡은 곡마다 다르게"""
    r, form, drawn = Random(f"{song.id}:{args.version}:shape"), song.song_form, False
    bar = song.beats_per_bar * 60 / song.tempo
    verse = next((p.end - p.start + 1 for p in form if p.kind == "verse"), max(8, song.bar_count))
    there = {"intro"} & {p.kind for p in form} | ({"hook", "pre", "chorus"} if any(p.kind == "chorus" for p in form) else set()) | ({"second"} if sum(p.kind == "verse" for p in form) > 1 else set())
    picked, size = args.sections, {}
    while args.whole and not drawn:
        tail = r.choice(TAILS)
        picked = args.sections or [k for k in ("intro", *["hook"] * (not form and r.random() < HOOKED), *["pre"] * (r.random() < PRED), "chorus", "second", *[tail] * bool(tail), "outro") if k not in there]
        size = {"pre_bars": 8 if r.random() < LONG_PRE else 4, "bridge_bars": 4 if r.random() < SHORT_BRIDGE else 8, "last_chorus": 16 if r.random() < LAST_TWICE or not {"bridge", "third"} & {*picked} else 8}
        bars = (8 + 8 * ("hook" in picked) + (2 + ("third" in picked)) * (verse + ("pre" in picked) * size["pre_bars"] + 8) + ("bridge" in picked) * (size["bridge_bars"] + 8)
                + size["last_chorus"] - 8 + 4 * ("outro" in picked))
        drawn = bool(args.sections or form) or WHOLE[0] <= bars * bar <= WHOLE[1] or r.random() < .05  # 아주 느리거나 빠른 곡은 어떻게 뽑아도 벗어난다
    return args.model_copy(update={"sections": picked or ["pre", "chorus"], **{k: getattr(args, k) or v for k, v in size.items()}})


def _hook(body: Project) -> Project:
    """첫 후렴을 1절 앞에도 한 번. 혼자 치던 인트로 다음이라 반주는 하나만 남기고 앞 절반은 여리게 들어와 세진다: 그대로 베끼니 한 번에 7dB가 커졌다 ("너무 갑자기 확나오네" [듣기160]의 두 곡은 5.6 · 6.8dB)"""
    chorus, bpb = next(p for p in body.song_form if p.kind == "chorus"), body.beats_per_bar
    a, z, size = (chorus.start - 1) * bpb, chorus.end * bpb, chorus.end - chorus.start + 1
    ids = list(body.band.tracks.values()) if body.band else []
    extra = {t.id for t in [t for t in body.tracks if t.id in ids and t.use != "loop" and t.tonal and group_of(t, 60) not in ("bass", "pad") and any(a - .05 <= n.start < z - .05 for n in t.notes)][1:]}
    late, half = _moved(body, size), (z - a) / 2
    band = {t.id for t in body.tracks if t.id in ids and t.use != "loop"}
    soft = lambda t, n: n if t.id not in band or n.start >= half else n.model_copy(update={"velocity": max(1, round(n.velocity * (SOFT + (1 - SOFT) * max(0, n.start) / half)))})  # noqa: E731
    out = late.model_copy(update={"form": [SongPart(kind="chorus", start=1, end=size), *late.song_form],
                                  "tracks": [t if t.id in extra else t.model_copy(update={"notes": [*(soft(t, n) for n in _span(old, a, z, 0)), *t.notes]}) for old, t in zip(body.tracks, late.tracks)]})
    if late.band and body.band:
        out.band = late.band.model_copy(update={"chords": [*((s - a, min(e, z) - a, name) for s, e, name in body.band.chords if a - .05 <= s < z - .05), *late.band.chords]})
        if late.band.mark == band_mark(late, ids):
            out.band = out.band.model_copy(update={"mark": band_mark(out, ids)})
    return out


def _intro_bars(song: Project, args: AddSectionsArgs) -> int:
    """인트로 마디 수. 빠른 곡의 네 마디는 7초라, 끝까지 만드는 긴 곡이면 여덟 마디일 때가 많다 (들은 곡은 대개 12 ~ 24초)"""
    verse = song.song_form[0].end if song.song_form else song.bar_count
    long = "second" in args.sections and verse >= 8 and BARS["intro"] * song.beats_per_bar * 60 / song.tempo < BREAK_SECONDS
    return Random(f"{song.id}:{args.version}:intro").choice((4, 8, 8)) if long else BARS["intro"]


def _intro(song: Project, bars: int) -> tuple[dict[str, list[Note]], list[str]]:
    """인트로: 벌스 첫머리에서 메인 루프와 뜯는 기타만. 메인 루프가 없으면 화음을 치는 한 트랙. (트랙 id → 음표, 이름)"""
    end = bars * song.beats_per_bar
    early = [t for t in song.tracks if not t.is_drum and any(n.start < end - .05 for n in t.notes)]
    mine = song.band.tracks.values() if song.band else ()
    picks = [t for t in early if t.use == "loop" or t.id in mine and t.name in INTRO_TRACKS]
    if not any(t.use == "loop" or t.name == LOOP_TRACK for t in picks):
        picks += [t for t in early if t not in picks and role_of(t) in ("keys", "pad")][:1]
    if not picks:
        raise ToolError("인트로에서 칠 트랙(메인 루프나 화음을 치는 악기)이 없어요. 먼저 arrange로 반주를 깔아 주세요.", code="no_harmony")
    return {t.id: [n.model_copy(update={"duration": round(min(n.duration, end - n.start), 4)}) for n in t.notes if n.start < end - .05] for t in picks}, [t.name for t in picks]


def _open(body: Project, args: AddSectionsArgs) -> tuple[Project, str]:
    """인트로 다음 1절은 조금씩 연다: "처음이 벌스인건데 너무 갑자기 확나오네" ([듣기160], 2027-01-02). 밴드가 첫 박에 다 같이 들어와 악기 여섯에 드럼 · 베이스가 한꺼번에 나왔다.
    드럼 · 베이스 없는 인트로로 시작하는 사람 곡 77곡은 78%가 1절 첫 마디에 하나만 더하거나 아무것도 더하지 않는다"""
    band, form = body.band, body.song_form
    verse, later = form[0], form[1:]
    if not band or band.mark != band_mark(body, [*band.tracks.values()]) or verse.kind != "verse" or not any(p.kind == "chorus" for p in later):
        return body, ""
    rng = Random(f"{body.id}:{args.version}:open")
    way = args.opening or Opening(first=(pick := rng.choice(DROPS if band.style in BEAT_FIRST and rng.random() < .6 else OPENINGS))[0], then=pick[1])
    a, z = (verse.start - 1) * BAR, verse.end * BAR
    half, chorus = a + (verse.end - verse.start + 1) // 2 * BAR, (next(p.start for p in later if p.kind == "chorus") - 1) * BAR
    mine = [t for t in body.tracks if t.id in band.tracks.values() and t.use != "loop"]
    harmony = [t for t in mine if not t.is_drum and group_of(t, 60) != "bass" and t.name not in INTRO_TRACKS]
    base = next((t for t in harmony if group_of(t, 60) == "pad"), None)  # 패드 역할이 넷인 곡도 있다: 하나만 "pad"로 열고 나머지는 반주처럼 나눠 들인다
    extra = [t for t in harmony if t is not base]
    rng.shuffle(extra)
    steps = list(dict.fromkeys("drums" if g in DRUMS else g for g in way.then))  # 가운데서도 한꺼번에 들어오지 않게 사이를 둔다 (드럼은 한 사람)
    later_on = {g: half + int(steps.index("drums" if g in DRUMS else g) * (z - half) / BAR / len(steps)) * BAR for g in way.then}
    at: dict[Group, float] = {g: a if g in way.first else later_on.get(g, z) for g in GROUPS}  # 들어오는 박: 첫 마디 · 한가운데 · 프리
    for g in GROUPS:
        if g not in ("main", "backing"):
            body = rest(body, {t.id for t in mine if t not in extra}, [(a, at[g], {g})])
    body = rest(body, {t.id for t in mine if t.name == "Toms"}, [(a, at["snare"], {"hats"})])  # 햇만 여는 벌스에 탐이 먼저 울렸다
    for i, t in enumerate(extra):  # 하나만 벌스나 프리에서, 나머지는 후렴에서: 프리에 몰면 확 나오는 자리가 뒤로 옮겨질 뿐이다. 사람 곡도 반주는 후렴에서 가장 많이 들어온다 (38%)
        since = chorus if i else at["backing"]
        body = rest(body, {t.id}, [(a, since, {"backing", "pad"})])
    drop = "bass" in way.first and bool(DRUMS & {*way.first})  # 비트가 떨어지며 시작하는 벌스는 처음부터 제 힘으로
    ids, tracks = {t.id for t in mine}, []
    for t in body.tracks:
        if t.id in ids:  # 크래시는 빼고, 여리게 들어와 프리까지 차츰 세진다: 베이스 하나만 제 힘으로 들어와도 혼자 치던 피아노보다 7dB 컸다
            t = t.model_copy(update={"notes": [n if drop or not a - .05 <= n.start < z - .05 else n.model_copy(update={"velocity": max(1, round(n.velocity * (SOFT + (1 - SOFT) * (n.start - a) / (z - a))))})
                                               for n in t.notes if not (t.is_drum and a - .05 <= n.start < z - .05 and group_of(t, n.pitch) is None)]})
        tracks.append(t)
    body = body.model_copy(update={"tracks": tracks})
    body.band = band.model_copy(update={"mark": band_mark(body, [*band.tracks.values()])})
    ko = lambda gs: " · ".join(KO[g] for g in GROUPS if g in gs and g != "main")  # noqa: E731
    return body, f"1절은 메인{' · ' + ko(way.first) if ko(way.first) else '만으로'} 시작" + (f", 가운데서 {ko(way.then)}" if ko(way.then) else "") + ", 나머지는 프리 · 후렴에서 들어옴"


def add_sections(project: Project, args: AddSectionsArgs) -> ToolResult:
    """인트로는 맨 앞에 끼우는 것이라 떼어 놓고 나머지를 이은 다음 다시 붙인다"""
    form = project.song_form
    lead = form[0].end if form and form[0].kind == "intro" else 0
    args = _shape(project, args)
    sections: list[Part] = args.sections or []
    hook = "hook" in sections
    if hook and (form or "chorus" not in sections):
        raise ToolError("후렴으로 시작하는 곡(hook)은 아직 구간을 잇지 않은 곡에서 chorus와 함께만 만들 수 있어요.", code="invalid_args")
    if not form and {"chorus", "second"} <= set(sections) and not args.after_bar and song_end(project) == 4 * project.beats_per_bar and not any(t.audio for t in project.tracks):
        project = _twice(project)  # 벌스가 네 마디로 끝났다. 사람 곡 134곡에서 1절이 다섯 마디 이하인 곡은 0.7% (2027-01-02)
    if not lead and "intro" not in sections and not hook:
        return _append(project, args)
    if lead and "intro" in sections:
        raise ToolError("이 곡에는 이미 인트로가 있어요.", code="invalid_args")
    if [ORDER.index(k) for k in sections] != sorted(ORDER.index(k) for k in sections):
        raise ToolError("구간은 " + " → ".join(ORDER) + " 순서로만 넣을 수 있어요. 빼는 것은 마음대로예요.", code="invalid_args")
    if any(at is not None and at <= lead for at in (args.after_bar, args.verse_end)):
        raise ToolError(f"1~{lead}마디는 인트로예요. 그 뒤 마디로 적어 주세요.", code="invalid_args")
    body, rest = _moved(project, -lead), [k for k in sections if k not in ("intro", "hook")]
    head = {t.id: [n for n in t.notes if n.start < lead * project.beats_per_bar - .05] for t in project.tracks}
    ahead = lead or ("intro" in sections) * _intro_bars(project, args)
    done = None
    if rest:
        done = _append(body, args.model_copy(update={"sections": rest, "after_bar": args.after_bar and args.after_bar - lead, "verse_end": args.verse_end and args.verse_end - lead}), ahead + hook * BARS["chorus"])
        body = done.project  # type: ignore[assignment]
    names: list[str] = []
    opened = ""
    if "intro" in sections:
        head, names = _intro(body, ahead)
        mine = set(body.band.tracks.values()) if body.band else set()
        own = {t.id for t in body.tracks if t.use == "loop" and t.id not in mine}
        if "second" in rest and own and mine and getattr(args.loop, "melody", None) is None:  # 원래 멜로디는 인트로가 들려줬으니 1절도 뒤쪽을 바꾼다
            body = _vary_tune(body, own, body.song_form[:1], None, f"{body.id}:{args.version}:verse")
        if "chorus" in rest and ("second" in rest or args.opening):  # 짧은 곡에서는 악기를 넣고 빼지 않는다
            body, opened = _open(body, args)
    if hook:
        body = _hook(body)
    late = _moved(body, ahead)
    form = late.form or [SongPart(kind="verse", start=ahead + 1, end=late.bar_count)]
    out = late.model_copy(update={"form": [*([SongPart(kind="intro", start=1, end=ahead)] if ahead else []), *form],
                                  "tracks": [t.model_copy(update={"notes": [*head.get(t.id, []), *t.notes]}) for t in late.tracks]})
    if late.band and late.band.mark == band_mark(late, ids := list(late.band.tracks.values())):
        out.band = late.band.model_copy(update={"mark": band_mark(out, ids)})
    if hook:
        opened = " · ".join(x for x in (opened, f"{ahead + 1}~{ahead + BARS['chorus']}마디는 1절보다 먼저 나오는 후렴(반주는 하나만), 1절은 그 뒤") if x)
    said = f"1~{ahead}마디 인트로: 드럼 없이 {' · '.join(names)}만 치고, 곡 전체가 {ahead}마디 뒤로 밀렸어요" + (f" · {opened}" if opened else "") if names else opened
    if done:
        data = done.data if lead or "joints" not in (done.data or {}) else {**done.data, "joints": _joints(out, max(ahead, 1), 0), "scenes": _scenes(out, 0)}
        return done.model_copy(update={"project": out, "summary": " · ".join(x for x in (said, done.summary) if x), "data": data})
    return ToolResult(project=out, changed_notes=sum(map(len, head.values())), changed_settings=True, summary=said, data={"sections": [{"kind": "intro", "name": "인트로", "bars": [1, ahead]}]})


def _append(project: Project, args: AddSectionsArgs, ahead: int = 0) -> ToolResult:
    """벌스 뒤에 구간을 잇는다. ahead: 앞에 붙을 인트로의 마디 수 (알려 주는 마디 번호만 그만큼 민다)"""
    bpb = project.beats_per_bar
    total = round(song_end(project) / bpb)
    bars = min(args.after_bar or total, total)
    if bars < 4:
        raise ToolError("이어 붙이려면 벌스가 될 곡이 네 마디는 있어야 해요. 먼저 arrange로 곡을 깔아 주세요.", code="too_short")
    if len(set(args.sections)) < len(args.sections):
        raise ToolError("같은 구간을 두 번 넣을 수는 없어요. 되풀이는 copy_bars로 해 주세요.", code="invalid_args")
    if [ORDER.index(k) for k in args.sections] != sorted(ORDER.index(k) for k in args.sections):
        raise ToolError("구간은 " + " → ".join(ORDER) + " 순서로만 넣을 수 있어요. 빼는 것은 마음대로예요.", code="invalid_args")
    size = {**BARS, "pre": args.pre_bars or BARS["pre"], "bridge": args.bridge_bars or BARS["bridge"]}
    band = project.band if project.band and bpb == BAR and any(t.id in project.band.tracks.values() for t in project.tracks) else None
    args = args.model_copy(update={"style": BORROW.get(args.style or "", args.style)})
    project, seen = settle(project, args.given, guess=len(candidates(project)) == 1)
    kinds = [k for k in args.sections if k in ("pre", "chorus", "bridge")]  # 새 진행을 까는 구간
    form = [p for p in project.song_form if p.end <= bars]
    if not form or form[-1].end != bars:
        form = [SongPart(kind="verse", start=1, end=bars)]
    later = [k for k in args.sections if k in ("second", "third", "bridge", "outro")]
    if later and "chorus" not in args.sections and all(p.kind != "chorus" for p in form):
        if not args.verse_end or args.verse_end >= bars:
            raise ToolError(f"{KIND_KO.get(later[0], '2절')}을 이으려면 앞에 후렴이 있어야 해요. 아직 후렴이 없으면 sections 앞에 \"pre\", \"chorus\"를 함께 넣고, "
                            "이미 후렴까지 있는 곡이면 1절 벌스가 몇 마디까지인지 물어 verse_end에 넣어 주세요.", code="no_chorus")
        form = [SongPart(kind="verse", start=1, end=args.verse_end), SongPart(kind="chorus", start=args.verse_end + 1, end=bars)]
    verse = _until(project, bars * bpb)
    if band and kinds and len(form) == 1:
        verse = _band_verse(verse, bars)
    thinner = verse.tracks != _until(project, bars * bpb).tracks
    # 트랙 역할 · 음역 · 세기 · 드럼은 1절 벌스에서 읽는다 — 브리지를 따로 불러도 한 번에 부른 것과 같게
    ref_bars = form[0].end if form[0].kind == "verse" else bars
    ref = _until(project, ref_bars * bpb)
    pitched = [t for t in ref.tracks if not t.is_drum and t.notes]
    mine = set(band.tracks.values()) if band else set()
    color = {band.tracks[n] for n in COLORS if n in band.tracks} if band else set()  # 멜로디 · 코드를 고를 때는 보지 않는다
    alone = ref.model_copy(update={"tracks": [t for t in ref.tracks if t.id not in mine]})  # 밴드의 높은 스트링 · 벨을 멜로디로 읽지 않게
    loops = {t.id for t in pitched if t.use == "loop"}
    tunes = (melody_ids(alone) | {t.id for t in pitched if t.use is None and role_of(t) == "lead"}) - mine - loops
    harmony = [t for t in pitched if t.id not in tunes | loops and role_of(t) in PATTERN]
    if kinds and not harmony and not loops:
        raise ToolError("화음을 치는 트랙(패드 · 건반)이 없어 구간마다 코드를 바꿀 수 없어요. 먼저 arrange로 반주를 깐 다음 다시 불러 주세요.", code="no_harmony")
    tune = max((t for t in pitched if t.id in tunes), key=lambda t: median(n.pitch for n in t.notes), default=None)
    basses = [t for t in pitched if t.id not in tunes | loops and role_of(t) == "bass"]
    drums = [t for t in ref.tracks if t.is_drum and t.notes]
    plus = {band.tracks[p.name] for g in SHEETS[band.style].extra for p in g if p.name in band.tracks} if band and band.style in SHEETS else set()
    key = song_chords(ref.model_copy(update={"tracks": [t for t in ref.tracks if t.id not in color | plus]})).key  # 더한 통기타의 엄지가 A를 짚어 C#단조를 A장조로 읽었다. 이름에 조가 적힌 미디 54개 × 세 장르에서 맞힌 곡 130 → 134 (2027-01-01)
    style = args.style or auto_style(ref)
    said = {"pre": args.pre_progression, "chorus": args.chorus_progression, "bridge": None}
    main = next((t for t in pitched if t.id in loops - mine), None)
    if main:
        loops |= {t.id for t in verse.tracks if t.use == "loop"}  # 앞에서 이은 구간의 다른 악기도
    own = main is not None  # 올린 루프: 루프의 코드가 곡의 코드. 앱이 지은 루프는 그대로(play) 말고는 새 코드 위에서 돈다
    seed = f"{band.grooves.get('color') if band else None or project.id}:{args.version}"  # 구간을 따로 이어도 같은 계획
    usual = {k: Random(f"{seed}:loop:{k}").choice(v) for k, v in (LOOPS if own else APP_LOOPS).items()}
    planned = {k: Random(f"{seed}:{k}").choice(v) for k, v in (("swap", SWAPS), ("gap", GAPS), ("stop", BEAT_GAPS))}
    turns = {k: getattr(args.loop, k, None) or v for k, v in usual.items()} if loops else {}
    turns |= {k: "vary" for k, v in said.items() if v and turns.get(k) == "play"}  # 진행을 말한 구간은 루프가 따라간다
    if loops:
        turns["pre2"] = getattr(args.loop, "pre2", None) or AGAIN[turns["pre"]]
        if not getattr(args.loop, "verse2", None) and "verse2" not in planned["swap"] + planned["gap"]:
            turns["verse2"] = "thin"  # 돌아온 벌스는 1절과 다르게
        # 드럼 · 베이스까지 비우는 구간에서 메인도 쉬면 패드만 남는다. LLM은 다른 악기가 부르게 하려고 rest를 골랐다 (2027-01-01)
        turns |= {k: "vary" if k in QUIET else "play" for k, v in turns.items() if v == "rest" and getattr(args.beat, k, None) == "break"}
    genre = band.style if band else style
    said_to, now = getattr(args.loop, "swap_to", None), heard_program(next(t for t in pitched if t.id in loops)) if loops else None
    if said_to is not None and now is not None and (said_to == now or max(said_to, now) < 4):  # 0~3은 모두 피아노. 메인과 같은 악기면 이어받는 것으로 들리지 않는다
        said_to = None
    program = said_to if said_to is not None else other_loop(band.moods if band else [], genre, seed, [heard_program(t) for t in pitched if t.id not in tunes and role_of(t) != "bass"],
                                                             now) if loops else 0  # type: ignore[arg-type]
    keeps = {k for k in ("pre", "chorus", "bridge") if turns.get(k) in (("play", "thin", "lift") if own and k == "chorus" else ("play",)) and not said[k]}  # 루프의 코드로 가는 구간. 프리 · 브리지는 덜거나 겹쳐도 코드는 바뀐다
    hand = own and bool(harmony)  # 화음을 치는 다른 악기가 없으면 메인이 빠질 수 없다
    if hand:
        turns |= {k: "vary" for k in ("pre", "chorus", "bridge") if k not in keeps and turns[k] not in ("new", "rest")}
        if "pre" not in keeps and turns["pre"] != "rest" and turns["pre2"] != "rest":
            turns["pre2"] = turns["pre"]
    handed: set[str] = set()  # 다른 악기가 부른 구간
    other: str | None = None
    spans = _band_spans(project) or song_chords(ref).chords
    heard = [c for c in spans if c.start < bars * bpb]  # 구간을 이을 때마다 그 코드를 쌓는다 (2절 프리에서 쉬던 루프를 다시 칠 때 쓴다)
    if len(form) > 1 and loops and not any(c.start >= ref_bars * bpb for c in spans):
        heard += [c for c in song_chords(verse).chords if c.start >= ref_bars * bpb - 1e-6]
    dressed: list[tuple[str, str, float, float]] = []  # 덜기 · 겹치기는 구간을 다 이은 뒤에 (이어 베끼는 구간에 옮지 않게)
    loop_bars = min(ref_bars, max(BARS.values()))

    line = [c for c in spans if c.root is not None and c.start < loop_bars * bpb - 1e-6] if own else []
    slow = bool(line) and (1 + sum(a.root != b.root for a, b in zip(line, line[1:]))) / loop_bars <= SLOW  # 메인이 두 마디에 한 번 바뀌면 새 구간도. 사람 곡은 벌스의 1.0배(가운데값)인데 두 배로 빨라졌다 (2027-01-02)

    untouched = bool(band) and band.mark == band_mark(project, [*band.tracks.values()])  # 사용자가 고친 반주는 고친 대로 잇는다

    def grow(song: Project, part: SongPart, before: list[SongPart]) -> Project:
        return _grow(song, [*before, part], part, heard, (part.start - 1) * bpb) if untouched and band.style in SHEETS else song  # type: ignore[union-attr]

    def give(song: Project, kind: Kind, a: float, z: float, chords: list[ChordSpan], turn: str, stop: bool) -> tuple[Project, str | None]:
        assert main is not None
        line = _loop(main, spans, loop_bars, kind, "play", a, z, chords, bpb, stop)
        song, to = _hand_over(song, next(t for t in song.tracks if t.id == main.id), line, turn, kind, a, z, chords, key, genre, args.version, program)
        if to:
            loops.add(to)
            handed.add(kind)
        return song, to

    if untouched and band.style in SHEETS:  # type: ignore[union-attr]
        verse = verse.model_copy(update={"band": verse.band.model_copy(update={"grooves": {"grow": seed, **verse.band.grooves}})})  # type: ignore[union-attr]
    out, at, rows = verse, bars, []
    final = ([k for k in args.sections if k in ("second", "third", "bridge")] or [""])[-1] if args.last_chorus == 16 else ""

    def twice(song: Project, part: SongPart) -> tuple[Project, SongPart]:
        """마지막 후렴을 한 바퀴 더. 두 번째 바퀴만 마지막 후렴으로 꽉 채운다"""
        nonlocal heard
        song, more = _repeat(song, part, part.end)
        by = (more.start - part.start) * bpb
        heard += [replace(c, start=c.start + by, end=c.end + by) for c in heard if (more.start - 1) * bpb - .05 <= c.start + by < more.end * bpb - .05]
        dressed.append(("last", turns.get("last", "play"), (more.start - 1) * bpb, more.end * bpb))
        return song, SongPart(kind="chorus", start=part.start, end=more.end)

    for kind in args.sections:
        if kind in ("second", "third"):
            out, added, changed = _second(out, form, tune, style, args.version, color)
            shift = (added[0].start - next(p.start for p in reversed(form) if p.kind == "verse")) * bpb
            heard += [replace(c, start=c.start + shift, end=c.end + shift) for c in heard if c.start >= added[0].start * bpb - bpb - shift - 1e-6]
            for p in added:
                a, z = (p.start - 1) * bpb, p.end * bpb
                turn = turns.get(f"{p.kind}2", "play")
                if p.kind == "verse":
                    z = a + (p.end - p.start + 1) // 2 * bpb
                if loops and turn != "rest" and p.kind in GAIN["bass"] and not any(a - .05 <= n.start < z - .05 for t in out.tracks if t.id in loops for n in t.notes):
                    here = [c for c in heard if c.end > a + 1e-6 and c.start < z - 1e-6]
                    to = None
                    if hand and p.kind not in keeps:
                        out, to = give(out, p.kind, a, z, here, turn, False)
                        other = to or other
                    if not to:
                        out = _relay(out, loops, mine, pitched, spans, loop_bars, p.kind, a, z, heard, [*form, *added], bool(band) and band.style not in SHEETS)  # 1절에서 쉰 구간이면 새로 친다
                    if band and own and p.kind in args.sections:  # 루프가 당겨 치는 자리를 밴드도 따라간다. 전에 이은(고쳤을 수 있는) 구간은 그대로
                        here = pushed([c for c in heard if a - 1e-6 <= c.start < z - 1e-6], [n for t in out.tracks if t.id in loops for n in t.notes if a - .05 <= n.start < z - .05])
                        plays = [FORM_KINDS.get(x.kind, "chorus") for x in [*form, *added] for _ in range(x.start, x.end + 1)]
                        out = continue_band(out, plays, [*(c for c in heard if c.start < a - 1e-6), *here], a, z, GAIN["bass"][p.kind])
                out = grow(out, p, [*form, *(x for x in added if x.start < p.start)])
                if kind == "second":
                    dressed.append((f"{p.kind}2", turn, a, z))
                elif p.kind == "chorus" and kind != final:  # 3절의 벌스 · 프리는 덜지 않는다
                    dressed.append(("last", turns.get("last", "play"), a, z))
            if kind == final and added[-1].kind == "chorus":
                out, added[-1] = twice(out, added[-1])
            rows.append({"kind": kind, "name": "2절" if kind == "second" else "3절", "bars": [at + 1, added[-1].end], "after_bar": at, "changed": changed,
                         "parts": [{"name": KIND_KO.get(p.kind, "벌스"), "bars": [p.start, p.end]} for p in added]})
            form += added
            at = added[-1].end
            continue
        if kind == "outro":
            chorus = next(p for p in reversed(form) if p.kind == "chorus")
            out = _outro(out, chorus, {tune.id} if tune else set(), at, "chorus" in keeps)
            dressed.append(("outro", turns.get("outro", "play"), at * bpb, (at + BARS[kind] - 1) * bpb))
            rows.append({"kind": "outro", "name": KIND_KO[kind], "bars": [at + 1, at + BARS[kind]], "after_bar": at, "from": [chorus.end - BARS[kind] + 1, chorus.end]})
            form.append(SongPart(kind="outro", start=at + 1, end=at + BARS[kind]))
            at += BARS[kind]
            continue
        start, end = at * bpb, (at + size[kind]) * bpb
        turn, per = turns.get(kind), 1.0
        if kind in keeps:
            chords, per = _loop_chords(spans, loop_bars, size[kind], bpb)
        else:
            per = 1.0 if said[kind] or not slow else 2.0
            chords = said[kind] or _chords(kind, key, _verse_roots(out, at), args.version, band.style if band else None, style, band.moods if band else [], seed, line, int(size[kind] / per))
            if not line and not said[kind] and kind == "bridge":
                chords = chords[-size[kind]:]  # 짧은 브리지는 후렴으로 넘어가는 뒤쪽만
            if band and band.style in SHEETS and not said[kind]:
                worn = dress(place(chords, start, end, bpb * per), key, [], f"{seed}:{kind}", band.style)  # 두 마디짜리 코드는 마디마다 나뉘어 온다
                chords = [c.name for c in worn if (c.start - start) % (bpb * per) < .1]
            if line and not said[kind] and not any(c.quality[:1] in ("7", "9", "1") for c in line):
                chords = [_calm(c) for c in chords]
        try:
            for c in chords:
                parse_chord(c)
        except ValueError as e:
            raise ToolError(f"모르는 코드 이름이에요: {e}. \"C · Am7 · F#m7b5\"처럼 적어 주세요.", code="unknown_chord") from None
        for t in (t for t in drums if t.id not in mine):
            out = _with(out, t.id, _drums(t, kind, ref_bars, start, size[kind], bpb, style))
        if tune:
            sung = _melody(_without(out, color), next(t for t in out.tracks if t.id == tune.id), tune.notes, kind, start, end, chords, per, key, args)
            out = _with(out, tune.id, sung)
        following = "chorus" if kind == "bridge" or args.sections[args.sections.index(kind) + 1:][:1] == ["chorus"] else None
        placed = place(chords, start, end, bpb * per)
        halt, to = bool(band and following and kind != "chorus") and band.style not in SHEETS, None
        if hand and kind not in keeps and turn != "rest":
            out, to = give(out, kind, start, end, placed, turn or "vary", halt)
            other = to or other
        for t in (t for t in pitched if t.id in loops - mine):
            sung = _loop(t, spans, loop_bars, kind, "play" if kind in keeps else "rest" if to or turn == "rest" else "vary", start, end, placed, bpb, halt)
            out = _with(out, t.id, sung)
            placed = pushed(placed, sung)
        heard += placed
        dressed.append((kind, turn or "play", start, end))
        if band:  # 뒤에 후렴이 오면 그 앞에서 멈췄다 들어간다 (연주표의 장르는 shape_sections에서 고른 자리만)
            plays = [FORM_KINDS.get(p.kind, "chorus") for p in form for _ in range(p.start, p.end + 1)]
            plays += [FORM_KINDS.get(kind, "chorus")] * size[kind] + ["chorus"] * (4 if following else 0)
            out = continue_band(out, plays, [*(c for c in _band_spans(project) if c.start < start), *placed], start, end, GAIN["bass"][kind],
                                loop=turn != "rest", tune=_next_tune(out, band, turn or "", kind, start, end, placed, key, args.version))
        for t in (t for t in basses if t.id not in mine):
            made, _ = bass_notes(out, start, end, "root", heard_program(t), args.version, chords, per, args.style, key=key)
            out = _with(out, t.id, _settle(made, t.notes, GAIN["bass"][kind]))
        floor = max((n.pitch for t in basses for n in t.notes), default=0)
        for t in sorted((t for t in harmony if t.id not in mine), key=lambda t: role_of(t) != "pad"):
            out = _harmony(out, t, kind, start, end, chords, per, floor, len(harmony) > 1, args)
        top = max((n.pitch for n in next(t for t in out.tracks if t.id == tune.id).notes if start - PUSH <= n.start < end), default=None) if tune else None
        row = {"kind": kind, "name": KIND_KO[kind], "bars": [at + 1, at + size[kind]], "chords": chords, "top": top, **({"loop": turn} if turn else {})}
        out = grow(out, part := SongPart(kind=kind, start=at + 1, end=at + size[kind]), form)
        form.append(part)
        at += size[kind]
        if kind == "bridge":  # 사람 곡은 브리지 뒤 후렴으로 돌아간다 (조 · 세기 모두 앞 후렴 그대로)
            before = next(p for p in reversed(form) if p.kind == "chorus")
            out, last = _repeat(out, before, at)
            by = (last.start - before.start) * bpb
            heard += [replace(c, start=c.start + by, end=c.end + by) for c in heard if (last.start - 1) * bpb - .05 <= c.start + by < last.end * bpb - .05]
            out = grow(out, last, form)
            if kind == final:
                out, last = twice(out, last)
            else:
                dressed.append(("last", turns.get("last", "play"), (last.start - 1) * bpb, last.end * bpb))
            row.update(after_bar=row["bars"][0] - 1, last_chorus=[last.start, last.end])
            form.append(last)
            at = last.end
        rows.append(row)

    beats = {t.id for t in out.tracks if t.is_drum and t.id in mine}
    usual = {k: Random(f"{seed}:beat:{k}").choice(v) for k, v in BEATS.items()} | ({"pre": "light"} if band and band.style == "funk" else {})  # 펑크는 모든 구간이 같은 그루브라 프리를 던다
    if loops and "second" in args.sections and band and band.style in SHEETS:
        usual |= {k: "break" for k in Random(f"{seed}:break").choice(BREAKS) if k not in (getattr(args.beat, "gap", None) or []) and turns.get(k) != "rest"}
    drummed = {k: getattr(args.beat, k, None) or usual.get(k, "play") for k in SLOT_KO} if beats else {}
    bare = {k for k, v in drummed.items() if v == "break"}
    turns |= {k: "play" for k in bare if turns.get(k) == "thin" and not getattr(args.loop, k, None)}  # 혼자 남은 루프까지 덜면 텅 빈다
    swaps, gaps = ([] if not loops else usual if (told := getattr(args.loop, k, None)) is None else told for k, usual in ((k, planned[k]) for k in ("swap", "gap")))
    if getattr(args.loop, "gap", None) is None:
        gaps = [k for k in gaps if k not in bare]
    hands = bool(band and band.style in SHEETS and loops & mine and riff.VOICES[face_of(band)].hands)
    if hands and not getattr(args.loop, "swap", None):
        swaps = []  # 두 손으로 치는 화음을 다른 악기 한 대에 그대로 옮기면 어색하다
    swaps = [k for k in swaps if k.rstrip("2") not in handed]
    if own and band:
        out = _vary_tune(out, loops, [p for p in form if p.start > bars], getattr(args.loop, "melody", None), seed)
    quiet: set[str] = set()
    if loops and "second" in args.sections and band and band.style in SHEETS and any(band.tracks.get(n) for n in ("Pad", "Air Pad")):
        spare = [k for k in QUIET if any(k == d[0] for d in dressed) and k not in bare and not getattr(args.loop, k, None) and (k != "pre2" or turns.get("pre") != "rest")]
        if handed:  # 프리 · 브리지는 메인이 이미 쉰다. 곡에 따라 2절 프리만 다 같이 비운다
            spare = [k for k in spare if k == "pre2"] and ["pre2", ""]
        quiet = {Random(f"{seed}:quiet").choice(spare)} - {""} if spare and "rest" not in turns.values() else set()
    for slot, turn, a, z in dressed:
        turn = turns.get(slot, turn)
        if turn == "lift" and own and other:
            out = _double(out, main, a, z, program)  # type: ignore[arg-type]
        else:
            out = _dress(out, loops, turn, a, z, hands)
        if slot in quiet:
            out = _dress(out, loops, "rest", a, min(z, a + 4 * bpb))
        elif slot in gaps:
            out = _gap(out, loops, a, z)
    stops = ([] if not beats else planned["stop"] if getattr(args.beat, "gap", None) is None else args.beat.gap)  # type: ignore[union-attr]
    for slot, _, a, z in dressed if beats else []:
        half = a + (z - a) / 2 if slot == "bridge" and drummed[slot] != "rest" else z
        if slot in bare:
            if slot in ("verse2", "bridge") and (half - a) * 60 / project.tempo < BREAK_SECONDS:  # 빠른 곡의 네 마디는 비었다고 느끼기 전에 끝난다
                half = a + 2 * (half - a)
            out = _bare(out, loops | tunes | {i for n, i in band.tracks.items() if n in BREAK_KEEPS}, a, half)  # type: ignore[union-attr]
            continue
        out = _drum(out, beats, drummed[slot], a, half)
        if slot in stops:
            out = _gap(out, beats, a, z)
    if swaps:
        out, moved = _swap(out, loops, [(a, z) for slot, _, a, z in dressed if slot in swaps], program)
        other = moved or other
    if other and said_to is None:
        out = loop_sound(out, other, genre)

    if band:
        out.band = out.band.model_copy(update={"chords": _written(heard, form)})  # type: ignore[union-attr]
    out = out.model_copy(update={"form": form})
    effects: list[str] = []
    drawn = bool(color & {t.id for t in out.tracks} or band and band.style in SHEETS and "color" in band.grooves)  # 밴드를 다 깐 곡. 대선율 · 보컬은 곡에 안 맞으면 빠진다
    if drawn:  # LLM이 shape_sections로 고르기 전까지 쓸 소리
        ways = _ways(out, form, bars * bpb, {round(z / bpb) + 1 for slot, _, a, z in dressed if slot in bare})
        out = _crashes(out, loops | mine, ways, [(a, z) for slot, _, a, z in dressed if drummed.get(slot) == "rest"])
        out, effects = _effects(out, ways, key)
    out = out.model_copy(update={"tracks": [t for t in out.tracks if t.notes or t.audio or t.id not in color]})  # 노래가 한 번도 안 쉰 곡

    # 오디오 루프: 리듬 루프만 이어 틀고, 음이 있는 루프는 바뀐 코드와 어긋나니 벌스까지만
    rhythm = {s.id for s in current_library() if s.kind == "loop" and s.root is None}
    played = {t.id for t in [*drums, *basses, *harmony, *([tune] if tune else [])]} | loops | {*effects, *([other] if other else [])}
    tracks, rested = [], []
    for t in out.tracks:
        if t.audio and t.audio.sample.id in rhythm and t.audio.end >= bars * bpb - 0.1:
            t = t.model_copy(update={"audio": t.audio.model_copy(update={"end": (at - ("outro" in args.sections)) * bpb})})  # 마지막 화음은 길게 울리게
        elif t.id not in played and (t.notes or t.audio) and not any(n.start >= bars * bpb for n in t.notes):
            rested.append(t.name)
        tracks.append(t)
    out = out.model_copy(update={"tracks": tracks, "form": form})
    if untouched:
        out.band = out.band.model_copy(update={"mark": band_mark(out, [*band.tracks.values()])})  # type: ignore[union-attr]

    fresh = out.model_copy(update={"tracks": [t.model_copy(update={"notes": [n for n in t.notes if n.start >= bars * bpb - 0.05]}) for t in out.tracks]})
    if len(loops) > 1:  # 나눈 루프의 층끼리는 원래 한 트랙이라 서로 부딪힌다고 세지 않는다
        first = next(t.id for t in fresh.tracks if t.id in loops)
        together = [n for t in fresh.tracks if t.id in loops for n in t.notes]
        fresh = fresh.model_copy(update={"tracks": [t.model_copy(update={"notes": together}) if t.id == first else t for t in fresh.tracks if t.id == first or t.id not in loops]})
    problems = review(_moved(fresh, ahead), played).problems
    for r in rows:
        r.update({k: r[k] + ahead for k in ("after_bar",) if k in r}, **{k: [b + ahead for b in r[k]] for k in ("bars", "from", "last_chorus") if k in r})
        for p in r.get("parts", ()):
            p["bars"] = [b + ahead for b in p["bars"]]
    how = lambda k: (HANDED if turns[k] in HANDED and k.rstrip("2") in handed else LOOP_KO)[turns[k]] + ("" if turns[k] == "rest" else (f" · {display_name(program)}" + ("로" if k in swaps else "") if other and (k in swaps or k.rstrip("2") in handed) else "") + (" · 네 마디 쉼" if k in quiet else " · 끝 두 박 비움" if k in gaps else ""))
    name = lambda p: f"{pc_name(p, key.flats)}{p // 12 - 1}"
    low = max(n.pitch for n in tune.notes) if tune else None
    lines = []
    for r in rows:
        span = f"{r['bars'][0]}~{r['bars'][1]}마디"
        if r["kind"] in ("second", "third"):
            lines.append(f"{span} {r['name']} (" + " → ".join(f"{p['bars'][0]}~{p['bars'][1]}마디 {p['name']}" for p in r["parts"])
                         + f"). {'1절' if r['kind'] == 'second' else '2절'}과 같은 연주 · 코드"
                         + (f", 벌스 멜로디는 {' · '.join(map(str, r['changed']))}째 마디만 다른 음" if r["changed"] else "") + f". {r['name']}만 다른 버전은 sections [\"{r['kind']}\"] · after_bar {r['after_bar']}")
        elif r["kind"] == "outro":
            lines.append(f"{span} 아웃트로 ({r['from'][0]}~{r['from'][1]}마디 후렴 끝 반주를 한 번 더, 멜로디는 쉬고 마지막 마디는 으뜸화음을 길게)")
        else:
            lines.append(f"{span} {r['name']} {' – '.join(r['chords'])}" + (f" (멜로디 최고음 {name(r['top'])})" if r["top"] else "")
                         + (f" ({how(r['kind'])})" if r.get("loop") else ""))
            if r["kind"] == "bridge":
                lines.append(f"{r['last_chorus'][0]}~{r['last_chorus'][1]}마디 마지막 후렴 (앞 후렴을 다시). 브리지만 다른 버전은 sections [\"bridge\"] · after_bar {r['after_bar']}")
    as_verse = any(k in ("pre", "chorus") for k in kinds)
    summary = f"{1 + ahead}~{bars + ahead}마디는 " + ("멜로디 · 코드는 그대로 두고 연주만 벌스답게 덜고" if thinner else "그대로 벌스로 두고" if as_verse else "그대로 두고") + (f"(멜로디 최고음 {name(low)})" if low and as_verse else "") + " 뒤에 이어 붙였어요: " + " → ".join(lines)
    slots = {slot for slot, *_ in dressed}
    rests = sum(turns.get(k) == "rest" for k in slots)
    more = [f"{ko} {how(k).removeprefix('메인 루프').lstrip('를 ')}" for k, ko in (
        ("verse2", "2절 벌스 앞 절반"), ("pre2", "2절 프리"), ("chorus2", "2절 후렴"), ("last", "마지막 후렴"), ("outro", "아웃트로")) if k in turns and k in slots]
    if more:
        summary += " · 메인 루프: " + ", ".join(more)
    told_beat = [f"{ko} " + " · ".join([*([BEAT_KO[drummed[k]]] if drummed[k] != "play" else []), *(["끝 두 박 멈춤"] if k in stops else [])])
                 for k, ko in SLOT_KO.items() if beats and any(s == k for s, *_ in dressed) and (drummed[k] != "play" or k in stops)]
    if told_beat:
        summary += " · 드럼: " + ", ".join(told_beat)
    if seen:
        summary = " · ".join(seen) + " · " + summary
    if total > bars:
        summary += f" · 원래 {bars + ahead + 1}~{total + ahead}마디는 새 구간으로 바뀌었어요"
    if rested:
        summary += f" · 새 구간에서 안 나오는 트랙: {', '.join(rested)}"
    if args.version > 1:
        summary += f" · 버전 {args.version}"
    summary += f" · 점검에서 걸린 것: {' / '.join(problems)}" if problems else ""
    return ToolResult(
        project=out, changed_notes=sum(len(t.notes) for t in fresh.tracks), changed_settings=True, summary=summary,
        data={"after_bar": bars + ahead, "version": args.version, "key": key.name, "sections": rows,
              **({"loop_note": f"메인 루프가 {rests}구간에서 통째로 쉬어서 넣고 빼기만 되풀이하는 것처럼 들려요. 사용자가 빼라고 한 게 아니면 rest는 {RESTS}번까지만 두고 "
                               f"vary · thin · swap · gap으로 바꿔 after_bar {bars + ahead}로 한 번 더 불러 주세요."} if rests > RESTS else {}),
              **({"joints": _joints(out, bars, ahead), "scenes": _scenes(out, ahead)} if drawn else {}),
              "next": (NEXT_JOINTS if drawn else "") + "구간마다 다른 연주까지 이 밴드가 짰어요. read_rhythm · play_sections를 이어서 부르지 마 (사용자가 연주를 바꿔 달라고 했을 때만)." if band else
              "드럼 · 베이스 · 패드는 아직 모든 구간이 벌스와 같은 연주예요. read_rhythm으로 읽고 play_sections로 구간마다 짜 주세요."},
    )
