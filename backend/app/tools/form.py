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
  → 8마디 새 진행 + 마지막 후렴(앞 후렴 그대로)
- 밴드로 깐 곡(arrange의 BANDS): 새 구간은 그 밴드가 이어서 친다. 짧은 루프는 처음부터 후렴처럼 꽉 채워 깔리므로, 손대지 않은 연주면
  앞을 그 밴드의 벌스 연주로 바꿔 놓고 잇는다 ("너무 일정하게 치는거같아 송폼상관없이", 2026-12-22)
- 메인 루프(loop, app/tools/loops.py): 올린 루프든 앱이 만든 루프든 구간마다 그대로(play) · 새 코드에 맞춰(vary) · 쉼(rest)을 고른다 — "곡 내내 메인 루프로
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

from collections import Counter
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
from app.generate.embellish import varied
from app.generate.links import Link, link
from app.generate.sheets import SHEETS
from app.generate.melody import copied, melody_notes, repitch
from app.generate.hands import INNER
from app.generate.moods import other_loop
from app.generate.motif import follow_up
from app.harmony import ChordSpan
from app.harmony.analyze import KeyInfo, melody_ids, pc_name
from app.harmony.dress import dress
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
Part = Literal["intro", "pre", "chorus", "second", "bridge", "outro"]
ORDER = ("intro", "pre", "chorus", "second", "bridge", "outro")
INTRO_TRACKS = (LOOP_TRACK, "Clean Guitar", "Strum Guitar")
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
LOOP_KO = {"play": "메인 루프 그대로", "vary": "메인 루프를 새 코드에 맞춰", "thin": "메인 루프를 덜어서", "lift": "메인 루프를 옥타브로 겹쳐", "rest": "메인 루프 쉼", "new": "메인 루프를 다른 멜로디로"}
# LLM이 비워 두었을 때 곡마다 하나씩 고른다. 표 하나로 정해 두었더니 LLM도 늘 비워 두어 2절이 어느 곡이나 같았다 (2026-12-29)
# 앱이 지은 루프(app)는 어느 코드 위에서나 돈다. 올린 루프는 play · thin · lift면 루프의 코드로 가니, 코드가 바뀌어야 하는 프리 · 브리지는 vary만
LOOPS = {"pre": ("vary",), "chorus": ("play", "play", "lift"), "verse2": ("play", "thin"), "chorus2": ("play", "lift"), "bridge": ("vary",), "last": ("lift", "lift", "play"), "outro": ("thin", "play")}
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
BREAK_KEEPS = ("Pad", "Air Pad")
HIGH = 80  # 이보다 높은 윗소리는 위가 아니라 아래로 겹친다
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
    swap_to: int | None = Field(default=None, ge=0, le=103, description="그 악기 (GM 번호). 이 장르에 어울리고 원래 루프와 결이 다른 것. 비우면 알아서")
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


class AddSectionsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sections: list[Part] = Field(
        default=["pre", "chorus"], min_length=1, max_length=6,
        description="이어 붙일 구간, 이 순서대로: intro = 곡 맨 앞에 4~8마디(드럼 없이 메인 루프 · 기타만), pre = 프리코러스 4마디, chorus = 후렴 8마디, second = 2절(벌스부터 후렴까지 한 바퀴 더), "
        "bridge = 브리지 8마디 + 마지막 후렴, outro = 아웃트로 4마디(곡 끝맺기). 말이 없으면 pre · chorus. "
        "후렴까지 이은 곡에 2절만이면 [\"second\"], 브리지만이면 [\"bridge\"]",
    )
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
        "new = 같은 악기로 다른 멜로디(앱이 지은 루프만), thin = 덜어서 성기게, lift = 옥타브를 겹쳐 두껍게, rest = 통째로 쉼. 빼기보다 바꾸기: 변화 · swap(악기 바꾸기) · gap(두 박 비우기)을 섞고, "
        "rest는 사용자가 빼 달라고 했거나 꼭 필요한 한 곳만. 2절은 1절과 다르게. 메인 루프가 없는 곡이면 비워 둬",
    )
    beat: BeatPlan | None = Field(
        default=None, description="밴드로 깐 곡의 드럼을 구간마다 어떻게 할지, 이 곡을 보고 고른다 (구간마다 무늬는 이미 다르다). play = 그대로, light = 킥은 첫 박만 · 햇은 박마다로 덜기, "
        "nokick = 킥만 빼기, full = 오픈햇 · 크래시를 더해 꽉 채우기, break = 드럼 · 베이스를 다 비우고 메인 루프와 패드만(긴 곡의 2절 첫머리 · 브리지 · 아웃트로에서 한두 곳), rest = 드럼만 쉼(사용자가 말했을 때만)",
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


def _chords(kind: Kind, key: KeyInfo, verse: list[int], version: int, style: str | None = None, genre: str | None = None, moods: list[str] | None = None, seed: str = "") -> list[str]:
    """벌스와 같은 마디에 같은 근음이 덜 오는 진행부터, 비슷하면 곡마다 다른 순서로. 버전마다 다음 진행. style의 장르가 7화음을 쓰면 7화음으로."""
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
    Random(f"{seed}:{kind}:chords").shuffle(options)
    if kind == "pre":  # 벌스 마지막 코드로 다시 시작하면 바뀐 줄 모른다
        options.sort(key=lambda o: bool(verse) and o[0][0] == verse[-1])
    else:
        options.sort(key=lambda o: round(2 * sum(a[0] == b for a, b in zip(o, verse)) / len(o)))  # 절반 넘게 같은 것만 뒤로
    color = GENRE_COLOR.get(style or "")
    rich = (PALETTES[color][key.mode].sevenths if color else None) or {}
    return [pc_name(root, key.flats) + rich.get(((root - key.tonic) % 12, quality), quality) for root, quality in options[(version - 1) % len(options)]]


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
        if p.kind not in ("verse", "chorus") or said is not None and slot not in said:  # 프리 · 브리지는 이미 새 코드로 부른다
            continue
        notes = varied(notes, layers, others, (p.start - 1) * song.beats_per_bar, p.end * song.beats_per_bar, song.beats_per_bar, Random(f"{seed}:tune:{slot}"), MORE[slot])
    return song.model_copy(update={"tracks": [t.model_copy(update={"notes": notes}) if t.id == face.id else t for t in song.tracks]})


def _swap(song: Project, loops: set[str], spots: list[tuple[float, float]], program: int) -> tuple[Project, str | None]:
    """spots의 메인 루프(나눈 루프는 얼굴인 맨 앞 트랙)를 다른 악기 트랙으로 옮긴다. 그 악기가 못 내는 높이는 옥타브를 옮긴다. (곡, 옮긴 트랙 id)"""
    inside = lambda n: any(a - .05 <= n.start < z - .05 for a, z in spots)  # noqa: E731
    main = next(t for t in song.tracks if t.id in loops)
    moved = [n for n in main.notes if inside(n)]
    name = f"{main.name} · {display_name(program)}"
    old = next((t for t in song.tracks if t.name == name and t.id not in loops), None)
    if not moved or not old and len(song.tracks) >= MAX_TRACKS:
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
    new = old or Track(id=new_track_id(song), name=name, program=program, use="loop", volume=main.volume, pan=main.pan)
    new = new.model_copy(update={"notes": sorted([*(n for n in new.notes if not inside(n)), *notes.values()], key=lambda n: (n.start, n.pitch))})
    tracks = []
    for t in song.tracks:
        if t.id == new.id:
            continue
        tracks.append(t.model_copy(update={"notes": [n for n in t.notes if not inside(n)]}) if t.id == main.id else t)
        if t.id == main.id:
            tracks.append(new)
    return song.model_copy(update={"tracks": tracks}), new.id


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
FX_VOLUME = {"swell": 120, "rise": 100, "hit": 127}  # 쿵 소리는 100이면 곡보다 10 ~ 15dB 작아 안 들렸다
COLORS = ("Counter", "Vox")  # 연주표의 색깔 소리 (app/generate/sheets.py)


def _effects(song: Project, form: list[SongPart], key: KeyInfo, since: float) -> tuple[Project, list[str]]:
    """구간이 바뀌는 자리마다 links가 고른 소리를 깐다: 커지는 소리는 새 구간 첫 박에 딱 끝나게, 쿵은 첫 박에. since박부터의 자리만.
    음이 있는 소리는 조의 5음에 맞춰 — 으뜸음은 후렴 앞 딸림화음의 3음과 반음으로 붙는다. (곡, 트랙 id들)"""
    ids = []
    for fx, name in FX_TRACKS.items():
        ends = [e for p in form[1:] if (e := (p.start - 1) * song.beats_per_bar) >= since - .1 and link(song.id, p.start - 1, p.kind).fx == fx]
        old = next((t for t in song.tracks if t.name == name), None)
        spots = []
        for s in (*current_library(), *BUILTIN):
            if spots and s in BUILTIN and fx != "rise":  # 음이 없는 커지는 소리는 샘플팩에도 몇 개뿐이라 기본 소리도 같이
                break
            if not (_swelling(s) and (s.root is not None) == (fx == "swell") if fx != "hit" else s.fx == "hit") or old and old.sample and old.sample.id != s.id:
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
    return song, ids


def _next_tune(song: Project, plan: BandPlan, turn: str, kind: str, a: float, z: float, chords: list[ChordSpan], key: KeyInfo, version: int) -> tuple[riff.Riff, riff.Under] | None:
    """앱이 지은 메인 루프가 이 구간에서 칠 멜로디와 그 밑의 화음 · 왼손. 벌스와 같으면 None"""
    if turn not in ("new", "vary") or not plan.riff:
        return None
    if turn == "vary" and plan.under:
        return None  # 사람이 친 멜로디와 반주는 같이 두고 새 코드로만 옮긴다. 멜로디만 앱이 새로 지으면 그 연주가 아니게 된다
    mine = set(plan.tracks.values())
    verse = [t for t in song.tracks if t.id in mine]
    here = Project(id=f"{song.id}:{kind}:{version}", tempo=song.tempo, tracks=[
        t.model_copy(update={"notes": [n.model_copy(update={"start": round(n.start - a, 4)}) for n in t.notes if a - .05 <= n.start < z - .05]}) for t in song.tracks if t.id not in mine])
    spans = [replace(c, start=max(0.0, c.start - a), end=min(z, c.end) - a) for c in chords if c.end > a + 1e-6 and c.start < z - 1e-6]
    kinds = [FORM_KINDS.get(kind, "chorus")] * round((z - a) / BAR)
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
           heard: list[ChordSpan], form: list[SongPart], band: bool) -> Project:
    """1절에서 쉰 메인 루프를 이 구간의 코드로 친다."""
    here = [c for c in heard if c.end > a + 1e-6 and c.start < z - 1e-6]
    stop = band and any(p.kind == "chorus" and (p.start - 1) * BAR == z for p in form) and (song.band.style not in SHEETS or link(song.id, round(z / BAR), "chorus").stop)  # type: ignore[union-attr]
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


def add_sections(project: Project, args: AddSectionsArgs) -> ToolResult:
    """인트로는 맨 앞에 끼우는 것이라 떼어 놓고 나머지를 이은 다음 다시 붙인다"""
    form = project.song_form
    lead = form[0].end if form and form[0].kind == "intro" else 0
    if not lead and "intro" not in args.sections:
        return _append(project, args)
    if lead and "intro" in args.sections:
        raise ToolError("이 곡에는 이미 인트로가 있어요.", code="invalid_args")
    if [ORDER.index(k) for k in args.sections] != sorted(ORDER.index(k) for k in args.sections):
        raise ToolError("구간은 intro → pre → chorus → second → bridge → outro 순서로만 넣을 수 있어요.", code="invalid_args")
    if any(at is not None and at <= lead for at in (args.after_bar, args.verse_end)):
        raise ToolError(f"1~{lead}마디는 인트로예요. 그 뒤 마디로 적어 주세요.", code="invalid_args")
    body, rest = _moved(project, -lead), [k for k in args.sections if k != "intro"]
    head = {t.id: [n for n in t.notes if n.start < lead * project.beats_per_bar - .05] for t in project.tracks}
    ahead = lead or _intro_bars(project, args)
    done = None
    if rest:
        done = _append(body, args.model_copy(update={"sections": rest, "after_bar": args.after_bar and args.after_bar - lead, "verse_end": args.verse_end and args.verse_end - lead}), ahead)
        body = done.project  # type: ignore[assignment]
    names: list[str] = []
    if not lead:
        head, names = _intro(body, ahead)
        mine = set(body.band.tracks.values()) if body.band else set()
        own = {t.id for t in body.tracks if t.use == "loop" and t.id not in mine}
        if "second" in rest and own and mine and getattr(args.loop, "melody", None) is None:  # 원래 멜로디는 인트로가 들려줬으니 1절도 뒤쪽을 바꾼다
            body = _vary_tune(body, own, body.song_form[:1], None, f"{body.id}:{args.version}:verse")
    late = _moved(body, ahead)
    form = late.form or [SongPart(kind="verse", start=ahead + 1, end=late.bar_count)]
    out = late.model_copy(update={"form": [SongPart(kind="intro", start=1, end=ahead), *form],
                                  "tracks": [t.model_copy(update={"notes": [*head.get(t.id, []), *t.notes]}) for t in late.tracks]})
    if late.band and late.band.mark == band_mark(late, ids := list(late.band.tracks.values())):
        out.band = late.band.model_copy(update={"mark": band_mark(out, ids)})
    said = f"1~{ahead}마디 인트로: 드럼 없이 {' · '.join(names)}만 치고, 곡 전체가 {ahead}마디 뒤로 밀렸어요" if names else ""
    if done:
        return done.model_copy(update={"project": out, "summary": " · ".join(x for x in (said, done.summary) if x)})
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
        raise ToolError("구간은 intro → pre → chorus → second → bridge → outro 순서로만 넣을 수 있어요.", code="invalid_args")
    band = project.band if project.band and bpb == BAR and any(t.id in project.band.tracks.values() for t in project.tracks) else None
    args = args.model_copy(update={"style": BORROW.get(args.style or "", args.style)})
    project, seen = settle(project, args.given, guess=len(candidates(project)) == 1)
    kinds = [k for k in args.sections if k in ("pre", "chorus", "bridge")]  # 새 진행을 까는 구간
    form = [p for p in project.song_form if p.end <= bars]
    if not form or form[-1].end != bars:
        form = [SongPart(kind="verse", start=1, end=bars)]
    later = [k for k in args.sections if k in ("second", "bridge", "outro")]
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
    key = song_chords(ref).key
    style = args.style or auto_style(ref)
    said = {"pre": args.pre_progression, "chorus": args.chorus_progression, "bridge": None}
    own = bool(loops - mine)  # 올린 루프: 루프의 코드가 곡의 코드. 앱이 지은 루프는 그대로(play) 말고는 새 코드 위에서 돈다
    seed = f"{band.grooves.get('color') if band else None or project.id}:{args.version}"  # 구간을 따로 이어도 같은 계획
    usual = {k: Random(f"{seed}:loop:{k}").choice(v) for k, v in (LOOPS if own else APP_LOOPS).items()}
    planned = {k: Random(f"{seed}:{k}").choice(v) for k, v in (("swap", SWAPS), ("gap", GAPS), ("stop", BEAT_GAPS))}
    turns = {k: getattr(args.loop, k, None) or v for k, v in usual.items()} if loops else {}
    turns |= {k: "vary" for k, v in said.items() if v and turns.get(k) == "play"}  # 진행을 말한 구간은 루프가 따라간다
    if loops:
        turns["pre2"] = getattr(args.loop, "pre2", None) or AGAIN[turns["pre"]]
        if not getattr(args.loop, "verse2", None) and "verse2" not in planned["swap"] + planned["gap"]:
            turns["verse2"] = "thin"  # 돌아온 벌스는 1절과 다르게
    keeps = {k for k in ("pre", "chorus", "bridge") if turns.get(k) in (("play", "thin", "lift") if own else ("play",)) and not said[k]}  # 루프의 코드로 가는 구간
    spans = _band_spans(project) or song_chords(ref).chords
    heard = [c for c in spans if c.start < ref_bars * bpb]  # 구간을 이을 때마다 그 코드를 쌓는다 (2절 프리에서 쉬던 루프를 다시 칠 때 쓴다)
    if len(form) > 1 and loops:
        heard += [c for c in song_chords(verse).chords if c.start >= ref_bars * bpb - 1e-6]
    dressed: list[tuple[str, str, float, float]] = []  # 덜기 · 겹치기는 구간을 다 이은 뒤에 (이어 베끼는 구간에 옮지 않게)
    loop_bars = min(ref_bars, max(BARS.values()))

    out, at, rows = verse, bars, []
    for kind in args.sections:
        if kind == "second":
            out, added, changed = _second(out, form, tune, style, args.version, color)
            shift = (added[0].start - next(p.start for p in reversed(form) if p.kind == "verse")) * bpb
            heard += [replace(c, start=c.start + shift, end=c.end + shift) for c in heard if c.start >= added[0].start * bpb - bpb - shift - 1e-6]
            for p in added:
                a, z = (p.start - 1) * bpb, p.end * bpb
                turn = turns.get(f"{p.kind}2", "play")
                if p.kind == "verse":
                    z = a + (p.end - p.start + 1) // 2 * bpb
                if loops and turn != "rest" and p.kind in GAIN["bass"] and not any(a - .05 <= n.start < z - .05 for t in out.tracks if t.id in loops for n in t.notes):
                    out = _relay(out, loops, mine, pitched, spans, loop_bars, p.kind, a, z, heard, [*form, *added], bool(band))  # 1절에서 쉰 구간이면 새로 친다
                    if band and own and p.kind in args.sections:  # 루프가 당겨 치는 자리를 밴드도 따라간다. 전에 이은(고쳤을 수 있는) 구간은 그대로
                        here = pushed([c for c in heard if a - 1e-6 <= c.start < z - 1e-6], [n for t in out.tracks if t.id in loops for n in t.notes if a - .05 <= n.start < z - .05])
                        plays = [FORM_KINDS.get(x.kind, "chorus") for x in [*form, *added] for _ in range(x.start, x.end + 1)]
                        out = continue_band(out, plays, [*(c for c in heard if c.start < a - 1e-6), *here], a, z, GAIN["bass"][p.kind])
                dressed.append((f"{p.kind}2", turn, a, z))
            rows.append({"kind": "second", "name": "2절", "bars": [at + 1, added[-1].end], "after_bar": at, "changed": changed,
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
        start, end = at * bpb, (at + BARS[kind]) * bpb
        turn, per = turns.get(kind), 1.0
        if kind in keeps:
            chords, per = _loop_chords(spans, loop_bars, BARS[kind], bpb)
        else:
            chords = said[kind] or _chords(kind, key, _verse_roots(out, at), args.version, band.style if band else None, style, band.moods if band else [], seed)
            if band and band.style in SHEETS and not said[kind]:
                chords = [c.name for c in dress(place(chords, start, end, bpb), key, [], f"{seed}:{kind}", band.style)]
        try:
            for c in chords:
                parse_chord(c)
        except ValueError as e:
            raise ToolError(f"모르는 코드 이름이에요: {e}. \"C · Am7 · F#m7b5\"처럼 적어 주세요.", code="unknown_chord") from None
        for t in (t for t in drums if t.id not in mine):
            out = _with(out, t.id, _drums(t, kind, ref_bars, start, BARS[kind], bpb, style))
        if tune:
            sung = _melody(_without(out, color), next(t for t in out.tracks if t.id == tune.id), tune.notes, kind, start, end, chords, per, key, args)
            out = _with(out, tune.id, sung)
        following = "chorus" if kind == "bridge" or args.sections[args.sections.index(kind) + 1:][:1] == ["chorus"] else None
        placed = place(chords, start, end, bpb * per)
        for t in (t for t in pitched if t.id in loops - mine):
            sung = _loop(t, spans, loop_bars, kind, "play" if kind in keeps else "rest" if turn == "rest" else "vary", start, end, placed, bpb,
                         bool(band and following and kind != "chorus") and (band.style not in SHEETS or link(project.id, at + BARS[kind], "chorus").stop))
            out = _with(out, t.id, sung)
            placed = pushed(placed, sung)
        heard += placed
        dressed.append((kind, turn or "play", start, end))
        if band:  # 뒤에 후렴이 오면 그 앞에서 멈췄다 들어간다
            plays = [FORM_KINDS.get(p.kind, "chorus") for p in form for _ in range(p.start, p.end + 1)]
            plays += [FORM_KINDS.get(kind, "chorus")] * BARS[kind] + ["chorus"] * (4 if following else 0)
            out = continue_band(out, plays, [*(c for c in _band_spans(project) if c.start < start), *placed], start, end, GAIN["bass"][kind],
                                loop=turn != "rest", tune=_next_tune(out, band, turn or "", kind, start, end, placed, key, args.version))
        for t in (t for t in basses if t.id not in mine):
            made, _ = bass_notes(out, start, end, "root", heard_program(t), args.version, chords, per, args.style, key=key)
            out = _with(out, t.id, _settle(made, t.notes, GAIN["bass"][kind]))
        floor = max((n.pitch for t in basses for n in t.notes), default=0)
        for t in sorted((t for t in harmony if t.id not in mine), key=lambda t: role_of(t) != "pad"):
            out = _harmony(out, t, kind, start, end, chords, per, floor, len(harmony) > 1, args)
        top = max((n.pitch for n in next(t for t in out.tracks if t.id == tune.id).notes if start - PUSH <= n.start < end), default=None) if tune else None
        row = {"kind": kind, "name": KIND_KO[kind], "bars": [at + 1, at + BARS[kind]], "chords": chords, "top": top, **({"loop": turn} if turn else {})}
        form.append(SongPart(kind=kind, start=at + 1, end=at + BARS[kind]))
        at += BARS[kind]
        if kind == "bridge":  # 사람 곡은 브리지 뒤 후렴으로 돌아간다 (조 · 세기 모두 앞 후렴 그대로)
            before = next(p for p in reversed(form) if p.kind == "chorus")
            out, last = _repeat(out, before, at)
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
    if own and band:
        out = _vary_tune(out, loops, [p for p in form if p.start > bars], getattr(args.loop, "melody", None), seed)
    quiet: set[str] = set()
    if loops and "second" in args.sections and band and band.style in SHEETS and any(band.tracks.get(n) for n in ("Pad", "Air Pad")):
        spare = [k for k in QUIET if any(k == d[0] for d in dressed) and k not in bare and not getattr(args.loop, k, None) and (k != "pre2" or turns.get("pre") != "rest")]
        quiet = {Random(f"{seed}:quiet").choice(spare)} if spare and "rest" not in turns.values() else set()
    for slot, turn, a, z in dressed:
        out = _dress(out, loops, turns.get(slot, turn), a, z, hands)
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
    other = None
    if swaps:
        genre = band.style if band else style
        said_to = getattr(args.loop, "swap_to", None)
        program = said_to if said_to is not None else other_loop(band.moods if band else [], genre, seed, [heard_program(t) for t in pitched if t.id not in tunes and role_of(t) != "bass"],
                                                                 heard_program(next(t for t in pitched if t.id in loops)))
        out, other = _swap(out, loops, [(a, z) for slot, _, a, z in dressed if slot in swaps], program)
        if other and said_to is None:
            out = loop_sound(out, other, genre)

    effects: list[str] = []
    if color & {t.id for t in out.tracks} or band and band.style in SHEETS and "color" in band.grooves:  # 밴드를 다 깐 곡. 대선율 · 보컬은 곡에 안 맞으면 빠진다
        out, effects = _effects(out, form, key, bars * bpb)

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
    how = lambda k: LOOP_KO[turns[k]] + ("" if turns[k] == "rest" else (f" · {display_name(program)}로" if other and k in swaps else "") + (" · 네 마디 쉼" if k in quiet else " · 끝 두 박 비움" if k in gaps else ""))
    name = lambda p: f"{pc_name(p, key.flats)}{p // 12 - 1}"
    low = max(n.pitch for n in tune.notes) if tune else None
    lines = []
    for r in rows:
        span = f"{r['bars'][0]}~{r['bars'][1]}마디"
        if r["kind"] == "second":
            lines.append(f"{span} 2절 (" + " → ".join(f"{p['bars'][0]}~{p['bars'][1]}마디 {p['name']}" for p in r["parts"])
                         + f"). 1절과 같은 연주 · 코드"
                         + (f", 벌스 멜로디는 {' · '.join(map(str, r['changed']))}째 마디만 다른 음" if r["changed"] else "") + f". 2절만 다른 버전은 sections [\"second\"] · after_bar {r['after_bar']}")
        elif r["kind"] == "outro":
            lines.append(f"{span} 아웃트로 ({r['from'][0]}~{r['from'][1]}마디 후렴 끝 반주를 한 번 더, 멜로디는 쉬고 마지막 마디는 으뜸화음을 길게)")
        else:
            lines.append(f"{span} {r['name']} {' – '.join(r['chords'])}" + (f" (멜로디 최고음 {name(r['top'])})" if r["top"] else "")
                         + (f" ({how(r['kind'])})" if r.get("loop") else ""))
            if r["kind"] == "bridge":
                lines.append(f"{r['last_chorus'][0]}~{r['last_chorus'][1]}마디 마지막 후렴 (앞 후렴 그대로). 브리지만 다른 버전은 sections [\"bridge\"] · after_bar {r['after_bar']}")
    as_verse = any(k in ("pre", "chorus") for k in kinds)
    summary = f"{1 + ahead}~{bars + ahead}마디는 " + ("멜로디 · 코드는 그대로 두고 연주만 벌스답게 덜고" if thinner else "그대로 벌스로 두고" if as_verse else "그대로 두고") + (f"(멜로디 최고음 {name(low)})" if low and as_verse else "") + " 뒤에 이어 붙였어요: " + " → ".join(lines)
    used = {"pre": "pre", "chorus": "chorus", "bridge": "bridge", "verse2": "second", "pre2": "second", "chorus2": "second", "last": "bridge", "outro": "outro"}
    rests = sum(turns.get(k) == "rest" and s in args.sections for k, s in used.items())
    more = [f"{ko} {how(k).removeprefix('메인 루프').lstrip('를 ')}" for k, ko, s in (
        ("verse2", "2절 벌스 앞 절반", "second"), ("pre2", "2절 프리", "second"), ("chorus2", "2절 후렴", "second"), ("last", "마지막 후렴", "bridge"), ("outro", "아웃트로", "outro"))
        if k in turns and s in args.sections and (k != "pre2" or any(p.kind == "pre" for p in form))]
    if more:
        summary += " · 메인 루프: " + ", ".join(more)
    told_beat = [f"{ko} " + " · ".join([*([BEAT_KO[drummed[k]]] if drummed[k] != "play" else []), *(["끝 두 박 멈춤"] if k in stops else [])])
                 for k, ko in SLOT_KO.items() if beats and any(s == k for s, *_ in dressed) and (drummed[k] != "play" or k in stops)]
    if told_beat:
        summary += " · 드럼: " + ", ".join(told_beat)
    if effects:
        summary += f" · 구간이 바뀌는 자리에 넣은 효과음: {', '.join(t.name for t in out.tracks if t.id in effects)}"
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
              "next": "구간마다 다른 연주까지 이 밴드가 짰어요. read_rhythm · play_sections를 이어서 부르지 마 (사용자가 연주를 바꿔 달라고 했을 때만)." if band else
              "드럼 · 베이스 · 패드는 아직 모든 구간이 벌스와 같은 연주예요. read_rhythm으로 읽고 play_sections로 구간마다 짜 주세요."},
    )
