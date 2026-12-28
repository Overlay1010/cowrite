"""코드 반주 만들기 (generate_chords). 무늬 셋: 패드(길게 누르기) · 끊어 치기(리듬) · 아르페지오(한 음씩 펼치기).

코드는 v0.2 분석 엔진이 읽은 곡의 코드, 또는 사용자가 말한 진행("C – Am – F – G")을 따라간다.
음 고르기는 무늬와 상관없이 같다 (아래). 무늬는 고른 4음을 어떤 리듬으로 치느냐만 다르다.
- 음역: 베이스 위쪽과 멜로디 아래쪽 사이 빈 곳 — 다른 악기와 같은 높이에서 겹치지 않게. 4마디 묶음마다 따로 정하고,
  멜로디가 낮아 아래가 탁한 높이뿐이면 멜로디 위로
- 보이싱: 4음. 첫 코드는 음역 가운데, 다음 코드부터는 앞 코드에서 가장 덜 움직이게 (패드가 코드마다 뛰지 않게).
  그동안 같이 울리는 멜로디 · 다른 트랙 음과 반음(단2 · 단9)으로 부딪히는 음은 피하고, 3음이라도 많이 부딪히면 뺀다.
  끊어 치기는 칠 때마다 같은 음이름을 옥타브 자리만 다시 골라 맨 윗음이 움직이게 (top_line — 같은 모양 되풀이 피하기)
- 소리: 곡 편성에 맞춰 — 스트링 · 관악기가 있으면 스트링 앙상블, 신스 리드 · 신스 베이스 · 일렉트로닉 킷이 있으면
  폴리신스 패드, 그 밖(건반 · 로파이 · 피아노)은 따뜻한 패드. 이미 같은 소리가 있으면 다른 패드.
  템포로는 고르지 않는다 (150 BPM 피아노 왈츠에 신스 패드가 깔렸다)
- 끊어 치기에 장르 말이 없거나 로파이 · 팝 · 트랩이면 (4/4): 덜 치고 비워 두는 대답하는 건반 (_answer — 아래 규칙 대신)
- 장르(style)를 말하면: 끊어 치기는 그 장르의 두 마디 리듬(소울 당겨 치기 · 펑크 16분 …), 소울 · 재즈 · 로파이 · 붐뱁 · 펑크는
  7 · 9음을 더한다 (멜로디와 반음으로 부딪히면 덜어 냄). 사용자가 말한 진행은 말한 그대로
- 세기: 원래 곡보다 조금 작게 (뒤에 깔리게). 끊어 치기는 자리마다 조금씩 흔든다
- 다른 버전: version마다 첫 코드를 다른 모양(촘촘하게 · 넓게 · 높게 · 4도로 벌려)으로 짜고, 거기서부터 이어 간다
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace
from itertools import product
from random import Random
from statistics import mean, median

from app.generate.check import playable
from app.harmony import ChordSpan
from app.harmony.harmonize import _is_bass, song_chords
from app.harmony.analyze import melody_ids
from app.harmony.reharm import INTERVALS, TENSION
from app.harmony.voicing import revoice
from app.models.project import Note, Project, Track
from app.models.sound import heard_program

VOICES = 4
LOW, HIGH = 45, 79  # 패드가 머무를 바깥 한계 (A2 ~ G5)
GAP = 2  # 반음. 베이스 · 멜로디와 이만큼은 떨어진다
NARROW = 10  # 반음. 빈 곳이 이보다 좁으면 멜로디 아래쪽에 붙여 놓는다
BASS_BELOW = 48  # 음 높이 가운데값이 이보다 낮은 화음 트랙은 베이스로 본다 (C3)
CLEAR = 50  # D3. 화음을 이보다 낮게 촘촘히 쌓으면 탁하다 — 멜로디 아래 빈 곳이 여기서부터 NARROW보다 좁으면 멜로디 위로
UP = 12  # 반음. 멜로디 위로 올릴 때 음역 폭
DRIFT = 5  # 반음. 보이싱 가운데가 음역 가운데에서 이만큼 넘게 끌려가면 다시 가운데에서 짠다
SOFTER = 0.75  # 원래 곡 세기에 곱한다
CLUSTER = 6  # 반음 붙은 두 음의 벌점 (움직임 반음 수로)
HEIGHT_SHIFT = {"low": -7, "mid": 0, "high": 7}
# 다른 트랙과 반음(단2 · 단9)으로 부딪히는 음 피하기 — 편곡 점검(app/arrange/review.py)과 같은 잣대.
# 점검에 가장 많이 걸린 게 멜로디가 C를 끄는 동안 패드가 B를 누르는 것이었다 (Am-F-C-G 진행 팝 반주 12.5박)
OVERLAP = 0.5  # 박. 이보다 짧게 겹치면 지나가는 음으로 본다 (점검과 같은 값)
RUB = 16  # 반음 움직임 몇 개만큼의 벌점: 다른 트랙 음과 반음으로 1박 같이 울릴 때
HEAVY = 1.0  # 박. 꼭 넣을 음(3음 · 7음)이라도 어느 높이에 두든 이만큼 부딪히면 뺀다 (멜로디가 4음을 끌면 3음 대신 4음 = sus4)
SUS = {"": "sus4", "7": "7sus4"}  # 장3음 대신 4음을 넣으면 바뀌는 코드 (검사 · 결과에 바뀐 이름으로)
SHAPES = [(-7, -3, 2, 6), (-10, -3, 4, 9), (-4, 0, 5, 9), (-12, -5, 0, 7)]  # 버전마다 첫 코드를 짤 모양 (음역 가운데에서 반음)

WARM_PAD, POLYSYNTH_PAD, STRINGS = 89, 90, 48
OTHER_PADS = [91, 88, 95]  # 콰이어 · 뉴에이지 · 스윕 패드 (이미 같은 소리가 있을 때)
ELECTRONIC_KITS = {24, 25, 26}  # 일렉트로닉 · TR-808 · 하우스


@dataclass
class PadPlan:
    program: int
    low: int  # 실제로 쓴 가장 낮은 · 높은 음
    high: int
    chords: list[ChordSpan] = field(default_factory=list)  # 패드를 놓은 코드 (검사에도 쓴다)
    feel: str = ""  # 쓴 리듬 (끊어 치기 · 아르페지오)


def pad_program(project: Project) -> int:
    heard = [heard_program(t) for t in project.tracks if not t.is_drum]
    kits = {t.program for t in project.tracks if t.is_drum}
    if any(40 <= p <= 79 for p in heard):  # 스트링 · 앙상블 · 금관 · 목관 — 어쿠스틱 편성에 신스 패드는 튄다
        want = STRINGS
    elif any(80 <= p <= 87 or p in (38, 39) for p in heard) or kits & ELECTRONIC_KITS:
        want = POLYSYNTH_PAD
    else:
        want = WARM_PAD
    from app.arrange.suggest import choose_program  # 곡 읽기 (늦게 — app.arrange도 app.generate를 부른다)

    return choose_program(project, "pad", [want, WARM_PAD, POLYSYNTH_PAD, *OTHER_PADS])


def _percentile(values: list[int], q: float) -> int:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(q * len(ordered)))]


def pad_window(project: Project, start: float, end: float) -> tuple[int, int]:
    """패드가 머무를 [가장 낮은, 가장 높은] 음. 베이스(따로 있을 때) 위쪽 · 멜로디 아래쪽 사이 빈 곳."""
    pitched = [t for t in project.tracks if not t.is_drum and t.notes]
    melody = melody_ids(project)
    harmonic = [t for t in pitched if t.id not in melody]

    def heard(t: Track) -> list[int]:
        return [n.pitch for n in t.notes if n.start < end and n.start + n.duration > start]

    low, high = LOW, HIGH
    # 베이스 트랙: 베이스 악기이거나 실제로 낮게 치는 화음 트랙. 그냥 가장 낮은 트랙으로 고르면 이미 깐 패드를 베이스로 보고
    # 그 위에 깔아서 "낮은 패드"가 원래 패드보다 높게 나왔다 (Alarma: 패드 G3~G4 위에 C4~G5)
    basses = [t for t in harmonic if 32 <= heard_program(t) <= 39 or median(n.pitch for n in t.notes) < BASS_BELOW]
    # 베이스가 여럿이면(원래 베이스 + 새로 만든 베이스) 모두의 위로 — 가장 낮은 것 하나만 보면 원래 베이스 높이에 깔렸다 (lofi 52 → 43)
    if len(harmonic) > 1:
        for bass in basses:
            if pitches := heard(bass):
                low = max(low, _percentile(pitches, 0.9) + GAP)
    tune = [p for t in pitched if t.id in melody for p in heard(t)]
    if tune:
        below = _percentile(tune, 0.1) - GAP
        above = max(tune) + GAP  # 위로 올릴 땐 가장 높은 음 위로 (짧게 찍는 꼭대기 음 D4 · Eb4와도 겹쳤다)
        # 멜로디가 낮아 그 아래로는 탁한 높이밖에 안 남으면 멜로디 위로 (Sphinx 후반 4마디: 멜로디 F3~Eb4 아래에 깔 자리가 없어
        # 반주가 멜로디와 같은 G3~G4에 깔렸다)
        if below - max(low, CLEAR) < NARROW and above + NARROW <= HIGH:
            return above, min(HIGH, above + UP)
        high = min(high, below)
        if basses and high - CLEAR >= NARROW:  # 베이스가 낮은 곳을 받치면 화음은 탁하지 않은 높이부터
            low = max(low, CLEAR)
    if high - low < NARROW:  # 좁으면 멜로디 바로 아래 한 옥타브 (멜로디를 가리지 않게, 베이스와는 조금 겹쳐도)
        high = max(LOW + 12, min(HIGH, high))
        low = high - 12
    return low, high


def _must(chord: ChordSpan) -> set[int]:
    """꼭 넣을 음: 코드 색을 정하는 3음 · 7음(6음) · 9음 · 변한 5음. 7음이 없는 3화음이면 세 음 모두."""
    ivs = INTERVALS.get(chord.quality, (0, 4, 7))
    color = {i for i in ivs if i in (2, 3, 4, 6, 8, 9, 10, 11)}  # 9음(2)도 — Cm9라고 해 놓고 9음 없이 Eb를 겹쳐 쌓았다
    picked = color if any(i in (9, 10, 11) for i in ivs) else set(ivs)
    return {(chord.root + i) % 12 for i in picked}


def heard_with(project: Project, chords: list[ChordSpan], start: float, end: float) -> list[dict[int, float]]:
    """코드마다 그동안 같이 울리는 다른 트랙(드럼 말고) 음: {음 높이: 겹친 박}. 같은 높이를 다 합쳐 OVERLAP보다 짧으면 뺀다
    (지나가는 음). 음 하나씩 따지면 0.1~0.25박짜리 Ab을 마디마다 여러 번 찍는 멜로디(Sphinx)와 G가 계속 부딪혀도 몰랐다."""
    notes = sorted((n for t in project.tracks if not t.is_drum for n in t.notes), key=lambda n: n.start)
    out = []
    for c in chords:
        s, e = max(c.start, start), min(c.end, end)
        heard: dict[int, float] = {}
        for n in notes:
            if n.start >= e:
                break
            ov = min(e, n.start + n.duration) - max(s, n.start)
            if ov > 0:
                heard[n.pitch] = heard.get(n.pitch, 0.0) + ov
        out.append({m: beats for m, beats in heard.items() if beats >= OVERLAP})
    return out


def _sounding(notes: list[Note], start: float, end: float) -> dict[int, float]:
    """[start, end) 동안 울리는 음: {음 높이: 겹친 박} (짧은 음도 빼지 않는다)."""
    heard: dict[int, float] = {}
    for n in notes:
        ov = min(end, n.start + n.duration) - max(start, n.start)
        if ov > 0:
            heard[n.pitch] = heard.get(n.pitch, 0.0) + ov
    return heard


def rub(pitch: int, heard: dict[int, float]) -> float:
    """pitch가 heard의 음들과 반음(단2 · 단9 — 위 음이 아래 음보다 반음 + 옥타브들)으로 같이 울리는 박."""
    return sum(beats for m, beats in heard.items() if abs(m - pitch) % 12 == 1)


def lead(prev: list[int], chord: ChordSpan, low: int, high: int, heard: dict[int, float] | None = None) -> list[int]:
    """prev(4음)에서 가장 덜 움직여 chord로 가는 4음. 목소리마다 코드 음 중 가까운 후보를 두고, 겹치지 않고 음역 안이며
    꼭 넣을 음을 다 넣는 조합 중 움직임 합이 가장 작은 것 (후보가 적어 다 따져 본다).
    v0.2 보이싱 규칙(3음부터 겹치기)을 그대로 쓰면 Am에서 C를 겹치느라 한 음이 음역 밖으로 뛰고, 안으로 들이면 같은 음이 둘이 됐다.
    heard(같이 울리는 다른 트랙 음)가 있으면 그 음들과 반음으로 부딪히는 음에 벌점을 주고, 어느 높이에 둬도 많이 부딪히는
    꼭 넣을 음은 뺀다 (멜로디가 C를 끄는 G 코드면 B를 빼 G · D만)."""
    ivs = INTERVALS.get(chord.quality, (0, 4, 7))
    pcs = {(chord.root + i) % 12 for i in ivs}
    must = _must(chord)
    heard = heard or {}
    if heard:  # 근음 · 5음은 베이스가 받치니 조금만 부딪혀도 빼도 된다 (B 코드 위 멜로디 C에 패드 B), 3음 · 7음은 많이 부딪힐 때만
        color = {(chord.root + i) % 12 for i in ivs if i not in (0, 7)}
        dropped = {pc for pc in must
                   if min((rub(q, heard) for q in range(low - GAP, high + GAP + 1) if q % 12 == pc), default=0.0)
                   >= (HEAVY if pc in color else OVERLAP)}
        must -= dropped
        # 장3음을 뺐으면 그 위에서 울리던 4음(멜로디)을 넣을 수 있게 — G 코드 위 멜로디 C면 B 대신 C로 Gsus4.
        # 단3음은 반음 위가 장3음이라 넣으면 장조가 돼서 빼기만 한다
        fourth = (chord.root + 5) % 12
        if chord.quality in SUS and (chord.root + 4) % 12 in dropped and any(m % 12 == fourth for m in heard):
            pcs.add(fourth)
    options = []
    for p in prev:
        near = {p - (p - pc) % 12 for pc in pcs} | {p - (p - pc) % 12 + 12 for pc in pcs}
        options.append(sorted((q for q in near if low - GAP <= q <= high + GAP), key=lambda q: abs(q - p))[:4])
    rubs = {q: rub(q, heard) for opts in options for q in opts} if heard else {}
    best = None
    for combo in product(*options):
        if len(set(combo)) < len(combo) or not must <= {q % 12 for q in combo}:
            continue
        cost = sum(abs(a - b) for a, b in zip(combo, prev)) + RUB * sum(rubs.get(q, 0.0) for q in combo)
        voiced = sorted(combo)  # 이웃한 두 음이 반음이면 탁하다 (Dm9의 E F를 붙여 쌓던 것) — 반음 6개 움직임만큼 피한다
        cost += CLUSTER * sum(1 for x, y in zip(voiced, voiced[1:]) if y - x == 1)
        if best is None or cost < best[0]:
            best = (cost, combo)
    return sorted(best[1]) if best else sorted(revoice(prev, chord))


def shape(version: int) -> list[int]:
    """version번째 첫 코드 모양. 모양을 다 쓰면 조금씩 흔들어 새 모양을 만든다."""
    base = SHAPES[(version - 1) % len(SHAPES)]
    if version <= len(SHAPES):
        return list(base)
    rng = Random(version)
    return [x + rng.choice((-2, -1, 1, 2)) for x in base]


def voicings(chords: list[ChordSpan], windows: list[tuple[int, int]], version: int = 1,
             heard: list[dict[int, float]] | None = None) -> list[list[int]]:
    """코드마다 4음. 앞 코드에서 가장 덜 움직이게 잇고, 가운데에서 너무 멀어지면 다시 가운데에서. 코드마다 음역 windows 안
    (음역이 바뀌면 — 멜로디가 옥타브를 바꾼 묶음 — 새 음역 가운데에서 다시 짠다).
    heard(코드마다 같이 울리는 다른 트랙 음, heard_with)가 있으면 그 음들과 반음으로 부딪히지 않게 고른다."""
    out: list[list[int]] = []
    prev: list[int] = []
    for i, (c, (low, high)) in enumerate(zip(chords, windows)):
        center = (low + high) // 2
        seed = [center + x for x in shape(version)]
        h = heard[i] if heard else None
        v = lead(prev if prev and windows[i - 1] == (low, high) else seed, c, low, high, h)
        if abs(mean(v) - center) > DRIFT:
            v = lead(seed, c, low, high, h)
        out.append(v)
        prev = v
    return out


# 끊어 치기에서 칠 때마다 화음 모양 다시 고르기 (top_line — 패드는 길게 끄는 바탕이라 코드마다 덜 움직이는 voicings 그대로). 같은 모양을 되풀이하면 "코드 치는 것도 너무 재미없게 친다" (2026-12-07):
# 징글벨 1~4마디 내내 G3/B3/D4, 환희의 송가 C4/D4/E4(폭 4반음). 샘플팩 프로듀서 화음 MIDI 148개는 칠 때마다 맨 윗음이
# 90% 바뀌고 폭이 중간 21반음 (지금 반주 4~15)
SPREAD = 15  # 반음. 화음 폭(맨 아래 ~ 맨 위)을 음역이 허락하는 만큼 이만큼까지 벌린다
NARROWER = 0.5  # SPREAD보다 좁은 반음마다 벌점 — 윗음 움직임보다 약하게 (3음 · 좁은 음역은 넓히면 윗음이 한 음에 묶였다: 트랩 G4 37%)
LINE_STEP = 2  # 반음. 칠 때마다 맨 윗음이 움직일 목표 (한두 음)
SAME_TOP = 8  # 반음 움직임 몇 개만큼의 벌점: 맨 윗음이 앞에서 친 것과 같을 때
MUD = 7  # 반음. CLEAR 아래 두 음이 이보다 가까우면 탁하다
STAY = 0.25  # 앞 모양에서 움직인 반음마다 벌점 (윗음만 움직이고 나머지는 덜 뛰게)
ROOM = 9  # 반음. voicings가 고른 모양의 위아래 이만큼 안에서만 다시 고른다 — 음역 끝까지 벌렸더니 곡에 원래 있던 화음 악기
# 높이를 덮어 점검에 걸렸다 (demo: Chords B2~E5가 Piano G3~E4와 9반음 겹침. 음역은 베이스 · 멜로디만 피한다)


def top_line(hits: list[tuple[list[int], tuple[int, int], dict[int, float]]], version: int = 1) -> list[list[int]]:
    """칠 때마다(hits: 고른 음, 음역, 같이 울리는 음) 같은 음이름을 옥타브 자리만 다시 골라, 맨 윗음이 한두 음씩 움직이는 선율이
    되고 폭은 SPREAD까지 벌어지게. 음이름 · 부딪힘 벌점은 voicings와 같고 음역은 그 안쪽이라 코드 검사 · 멜로디 비키기는 그대로.
    윗음은 한 방향으로 가다가 음역 끝에 닿거나 그쪽으로 못 가면(제자리 포함) 돌아선다 (버전마다 처음 방향이 다르다)."""
    up = Random(version).random() < 0.5
    out: list[list[int]] = []
    for voicing, (low, high), heard in hits:
        base = out[-1] if out and len(out[-1]) == len(voicing) else sorted(voicing)
        # 음역 밖에 받친 근음(_with_root)처럼 다른 자리가 없는 음은 그대로.
        # 음역 안쪽만 — voicings의 ± GAP 여유까지 쓰면 넓게 벌리느라 베이스 · 멜로디와 같은 높이에 닿는다
        lo, hi = max(low, min(voicing) - ROOM), min(high, max(voicing) + ROOM)
        options = [[q for q in range(lo, hi + 1) if q % 12 == p % 12] or [p] for p in voicing]

        def pick(rising: bool) -> list[int]:
            want = out[-1][-1] + (LINE_STEP if rising else -LINE_STEP) if out else None
            best = None
            for combo in product(*options):
                v = sorted(combo)
                if len(set(v)) < len(v):
                    continue
                pairs = list(zip(v, v[1:]))
                cost = (RUB * sum(rub(q, heard) for q in v) + CLUSTER * sum(1 for x, y in pairs if y - x == 1)
                        + CLUSTER * sum(1 for x, y in pairs if x < CLEAR and y - x < MUD)
                        + NARROWER * max(0, SPREAD - (v[-1] - v[0])) + STAY * sum(abs(a - b) for a, b in zip(v, base)))
                if want is not None:
                    cost += abs(v[-1] - want) + (SAME_TOP if v[-1] == out[-1][-1] else 0)
                if best is None or cost < best[0]:
                    best = (cost, v)
            return best[1] if best else sorted(voicing)

        v = pick(up)
        if out and (v[-1] - out[-1][-1]) * (1 if up else -1) <= 0:  # 그쪽으로 못 가면 바로 돌아서 본다
            other = pick(not up)
            if other[-1] != out[-1][-1]:
                v = other
            up = not up
        elif out and (v[-1] >= hi - 1 or v[-1] <= lo):
            up = not up
        out.append(v)
    return out


# 끊어 치기 리듬: 한 마디(4박) 안의 (시작 박, 길이). 버전마다 다음 리듬. 3/4처럼 짧은 마디는 마디 안에 드는 것만
STAB_RHYTHMS = [
    ((0, 0.5), (1, 0.5), (2, 0.5), (3, 0.5)),  # 박마다
    ((0.5, 0.5), (1.5, 0.5), (2.5, 0.5), (3.5, 0.5)),  # 뒷박 (하우스 · 레게)
    ((0, 1), (1.5, 0.5), (2.5, 1)),  # 당겨서
    ((0, 0.75), (1.5, 0.75), (3, 0.5)),  # 3-3-2
]
ARP_STYLES = [("up", 0.5), ("updown", 0.5), ("up", 0.25), ("updown", 0.25), ("down", 0.5), ("skip", 0.5)]  # 아르페지오: (순서, 한 음 길이 박)
# 결과 요약에 적을 리듬 (LLM이 짐작해 말하지 않게)
STAB_NAMES = ["박마다", "뒷박", "당겨서", "3-3-2"]
ARP_NAMES = ["8분음표 올라가기", "8분음표 오르내리기", "16분음표 올라가기", "16분음표 오르내리기", "8분음표 내려가기", "8분음표 건너뛰기"]
# 장르별 반주 리듬: 두 마디(4/4 여덟 박) 안의 (시작 박, 길이). 장르를 말하면 위 리듬 대신 (버전마다 다음 것).
# "소울 느낌으로 피아노 반주"에 박마다 8분음표로 뚝뚝 끊어 쳐서 "절대 소울 느낌이 아닌데"를 들었다 (2026-11-15).
# 다음 코드 바로 앞(반 박 안)에서 시작해 코드가 바뀌는 자리를 넘어 끄는 음은 다음 코드를 미리 친다 (당겨 치기)
GENRE_COMP: dict[str, list[tuple[tuple[float, float], ...]]] = {
    "soul": [((0, 1.5), (1.5, 0.5), (2.5, 1.0), (4, 1.0), (5.5, 1.0), (7.5, 1.5)),
             ((0, 0.75), (0.75, 0.75), (2, 0.5), (2.5, 1.5), (4, 1.5), (5.5, 0.5), (6.5, 1.0), (7.5, 1.0))],
    "jazz": [((0, 1.0), (1.5, 0.5), (4.5, 0.5), (6, 1.0), (7.5, 1.0))],  # 찰스턴 · 당겨 치기
    "funk": [((0, 0.25), (0.75, 0.25), (1.5, 0.5), (2.5, 0.25), (3.25, 0.25), (3.75, 0.25),
              (4, 0.25), (4.75, 0.25), (5.5, 0.25), (6.5, 0.5), (7.25, 0.25))],  # 16분음표로 짧게
    "lofi": [((0, 2.5), (2.5, 1.5), (4, 3.5), (7.5, 1.0))],  # 길게 늘어지게
    "boombap": [((0, 1.5), (1.5, 2.0), (4, 2.5), (6.5, 1.5))],
    "pop": [((0, 1.5), (1.5, 1.0), (2.5, 1.5), (4, 1.5), (5.5, 1.0), (6.5, 1.5))],
    "rock": [tuple((i * 0.5, 0.5) for i in range(16))],  # 8분음표로 고르게
    "house": [tuple((i + 0.5, 0.5) for i in range(8))],  # 뒷박
    "trap": [((0, 2.0), (2.5, 1.5), (4, 4.0))],
    "latin": [((0, 0.5), (1.5, 0.5), (3, 0.5), (5, 0.5), (6, 0.5), (7.5, 1.0))],  # 클라베 자리
}
# 같은 장르의 다른 리듬: 곡마다 앞 마디 · 뒤 마디를 따로 골라 쓴다 (comp_feel). 하나뿐이라 장르가 같으면 베이스 · 반주가 늘 같은 리듬이었다 ([듣기110])
FEELS: dict[str, list[tuple[tuple[float, float], ...]]] = {
    "soul": [((0, 2.0), (2.5, 1.0), (3.5, 1.0), (4, 1.5), (5.5, 1.5), (7, 1.0)), ((0, 1.5), (1.5, 1.5), (3, 1.0), (4, 2.5), (6.5, 1.5))],
    "jazz": [((1.5, 0.5), (3.5, 1.0), (4, 1.0), (5.5, 0.5)), ((0, 0.5), (2.5, 1.0), (5.5, 1.0), (7.5, 1.0)), ((1, 1.0), (2.5, 0.5), (4.5, 1.0), (7, 0.5))],
    "lofi": [((0, 1.5), (1.5, 2.5), (4, 2.5), (6.5, 1.5)), ((0, 3.0), (3, 1.0), (4, 1.5), (5.5, 2.5)), ((0, 2.0), (2, 2.0), (4, 4.0))],
    "boombap": [((0, 2.5), (2.5, 1.5), (4, 1.5), (5.5, 2.5)), ((0, 1.0), (1, 1.5), (2.5, 1.5), (4, 3.0), (7, 1.0)), ((0, 3.5), (3.5, 0.5), (4, 2.0), (6, 2.0))],
    "pop": [((0, 1.5), (1.5, 1.5), (3, 1.0), (4, 1.5), (5.5, 1.5), (7, 1.0)), ((0, 2.5), (2.5, 1.5), (4, 2.5), (6.5, 1.0), (7.5, 1.0))],
    "rock": [((0, 1.0), (1, 0.5), (1.5, 0.5), (2, 1.0), (3, 0.5), (3.5, 0.5), (4, 1.0), (5, 0.5), (5.5, 0.5), (6, 1.0), (7, 0.5), (7.5, 0.5)),
             ((0, 0.5), (0.5, 1.0), (1.5, 0.5), (2, 0.5), (2.5, 1.0), (3.5, 0.5), (4, 0.5), (4.5, 1.0), (5.5, 0.5), (6, 0.5), (6.5, 0.5), (7, 1.0)),
             ((0, 1.5), (1.5, 0.5), (2, 1.0), (3, 0.5), (3.5, 0.5), (4, 1.5), (5.5, 1.0), (6.5, 0.5), (7, 0.5), (7.5, 0.5))],
    "house": [((0.5, 0.5), (1.5, 0.5), (2.25, 0.25), (3.5, 0.5), (4.5, 0.5), (5.5, 0.5), (6.25, 0.25), (7.5, 0.5)),
              ((0, 0.5), (0.75, 0.5), (1.5, 0.5), (2.5, 0.5), (3.5, 0.5), (4.5, 0.5), (5.25, 0.25), (6.5, 0.5), (7.5, 0.5)),
              ((0.5, 0.5), (1.25, 0.25), (2.5, 0.5), (3.5, 0.5), (4, 0.5), (4.75, 0.5), (5.5, 0.5), (6.5, 0.5), (7.25, 0.25))],
    "trap": [((0, 3.5), (3.5, 0.5), (4, 2.5), (6.5, 1.5)), ((0, 1.5), (1.5, 2.5), (4, 3.0), (7, 1.0))],
    "latin": [((0, 0.5), (1.5, 0.5), (3, 1.0), (4, 0.5), (5.5, 0.5), (7, 1.0)), ((1, 0.5), (2, 0.5), (3.5, 0.5), (4, 0.5), (5.5, 0.5), (7, 0.5)),
              ((0, 0.5), (1, 0.5), (2.5, 0.5), (3.5, 0.5), (4.5, 0.5), (6, 0.5), (7.5, 1.0))],
}
GENRE_COMP_NAMES = {
    "soul": "소울 당겨 치기", "jazz": "재즈 컴핑(찰스턴)", "funk": "펑크 16분 끊어 치기", "lofi": "로파이 길게 늘어지게",
    "boombap": "붐뱁 길게", "pop": "팝 3-3-2", "rock": "록 8분음표", "house": "하우스 뒷박", "trap": "트랩 길게", "latin": "라틴 클라베",
}
GENRE_COMP_KO = {"lofi": "로파이", "pop": "팝", "trap": "트랩"}
COVERED = 0.9  # 장르 반주 자리 중 이만큼을 베이스가 치면 반주는 장르 리듬 그대로 (코드 첫 박 앞 당겨 치기로 몇 자리는 빠진다)
PUSH = 0.5  # 박. 코드가 바뀌기 이만큼 안쪽에서 시작해 넘어가는 음 = 다음 코드를 당겨 친 것
# 페달을 밟은 것처럼 다음 칠 때까지 끄는 장르 (리듬의 길이는 치는 자리만 정한다). 소울 리듬을 적힌 길이대로 끊었더니
# 사이사이 반 박 ~ 1박씩 비어 "끊기는 소리처럼 코드가 찍힌다"를 들었다 (2026-11-17). 펑크 · 록 · 하우스 · 라틴 · 재즈는 끊어 친다
HELD = {"soul", "lofi", "boombap", "pop", "trap"}
# 7 · 9음을 넣는 장르. 음계 화음마다 넣을 텐션(reharm.TENSION)부터, 멜로디와 반음으로 부딪히면 한 단계씩 덜어 낸다
COLORFUL = {"soul", "jazz", "lofi", "boombap", "funk"}
LIGHTER = {"maj9": ["maj9", "maj7", "add9", "6"], "m9": ["m9", "m7", "madd9"], "9": ["9", "7"], "7": ["7"], "m7": ["m7"],
           "m7b5": ["m7b5"]}
HUMAN = 4  # 끊어 치기 세기를 치는 자리마다 ±이만큼 흔든다 (기계처럼 같은 세기로 들리지 않게)
PUSH_ACCENT = 4  # 당겨 친 음은 조금 세게
BUSY = 1.3  # 멜로디가 곡 가운데값의 이만큼 넘게 새 음을 내는 마디 = 바쁜 마디 (반주를 덜 친다)
FREE = 1.5  # 박. 마디 뒤쪽에서 멜로디가 이만큼 넘게 새 음을 안 내면 반주가 그 자리를 채운다
# 정박 멜로디: 새 음 중 이만큼이 박 위면 반주가 멜로디가 노래하는 반 마디의 센박을 같이 친다 — 장르 리듬(팝 1 · 2.5 · 3.5박)만
# 쳤더니 징글벨 · 작은 별처럼 박에 딱딱 들어가는 멜로디와 엇갈려 "반주가 멜로디랑 따로 논다" (반주 61자리 중 박 사이 40 · 멜로디와 같이 16, 2026-12-06)
STRAIGHT = 0.8
ON_BEAT = 0.13  # 박. 이만큼 안쪽이면 박 위 (사람이 친 MIDI의 밀고 당김)
# 당겨 치기가 장르 맛인 리듬. 록 8분 · 하우스 뒷박 · 펑크 16분은 박 자체가 장르라 그대로
SUPPORT = {"soul", "jazz", "lofi", "boombap", "pop", "trap", "latin"}


def lead_ids(project: Project) -> set[str]:
    """멜로디 트랙. 멜로디만 있는 곡은 그 트랙이 가장 낮은 트랙이라 melody_ids가 비어, 베이스를 깔기 전 · 뒤 자리가 달라졌다.
    비면 베이스 · 드럼이 아닌 한 줄 트랙 중 가장 높은 것 (화음 트랙은 빼야 반주를 다시 깔 때 그 반주를 멜로디로 읽지 않는다)."""
    def single(t: Track) -> bool:
        starts = [round(n.start, 1) for n in t.notes]
        return len(set(starts)) >= 0.8 * len(starts)

    return melody_ids(project) or {max((t for t in project.tracks if not t.is_drum and t.notes and not _is_bass(t) and single(t)),
                                       key=lambda t: mean(n.pitch for n in t.notes), default=Track(id="", name="")).id}


def comp_feel(project: Project, genre: str) -> tuple[tuple[float, float], ...]:
    """이 곡이 쓰는 그 장르의 두 마디 리듬: 앞 마디와 뒤 마디를 곡마다 고른다. 베이스와 반주가 따로 깔려도 같게 곡 번호로만 정한다"""
    options = [GENRE_COMP[genre][0], *FEELS.get(genre, ())]
    r = Random(f"{project.id}:{genre}:comp")
    first, second = r.choice(options), r.choice(options)
    return (*((o, d) for o, d in first if o < 4), *((o, d) for o, d in second if o >= 4))


def second_spots(project: Project, genre: str) -> tuple[float, float]:
    """대답하는 건반이 첫 박 다음에 칠 자리 (앞 마디, 뒤 마디): 베이스가 치는 그 곡의 리듬에서"""
    feel = [o for o, _ in comp_feel(project, genre)]
    return tuple(next((o - bar for o in feel if 1.25 <= o - bar <= 3), SECOND[genre]) for bar in (0, 4))  # type: ignore[return-value]


def comp_grid(project: Project, genre: str, start: float, end: float) -> list[tuple[float, float]]:
    """장르 반주(comp_feel)의 치는 자리 [(박, 길이)] — 4마디 묶음 안에서 마디마다 바꾸고 멜로디와 주고받는다 (4/4).
    두 마디 리듬을 곡 내내 되풀이했더니 "코드만 뚝딱뚝딱 같은 리듬으로 친다" (2026-12-04, 팝은 16마디 내내 마디 리듬 1가지).
    - 묶음 1 · 2마디: 장르 리듬 그대로 (장르가 들리게). 3마디: 멜로디가 바쁘면 가운데 자리를 빼고, 아니면 4박 뒤 반 박에 당겨 치기를 더한다.
    - 묶음 끝 마디: 멜로디가 뒤쪽에서 FREE박 넘게 쉬거나 끌면 그 빈 곳을 8분음표로 채우고(최대 셋), 아니면 첫 박에 길게.
    - 멜로디가 바쁜 마디(BUSY)는 첫 박 · 당겨 치는 자리 말고 멜로디가 새 음을 내는 자리를 비킨다.
    베이스(bass_notes genre)도 이 자리를 같이 친다 — 반주와 베이스가 같은 자리를 치는 건 그대로."""
    bpb = project.beats_per_bar
    rhythm = comp_feel(project, genre)
    halves = [[(o, d) for o, d in rhythm if o < bpb - 1e-6], [(o - bpb, d) for o, d in rhythm if o >= bpb - 1e-6]]
    melody = lead_ids(project)
    onsets = sorted(n.start for t in project.tracks if t.id in melody for n in t.notes)
    first, last = int(start // bpb), math.ceil(end / bpb - 1e-9) - 1
    per_bar = {b: [x - b * bpb for x in onsets if b * bpb - 1e-6 <= x < (b + 1) * bpb - 1e-6] for b in range(first, last + 1)}
    mid = median([len(v) for v in per_bar.values() if v] or [0])
    straight = genre in SUPPORT and bool(onsets) and sum(abs(x - round(x)) < ON_BEAT for x in onsets) >= STRAIGHT * len(onsets)
    strong = [0.0, bpb / 2] if abs(bpb - 4) < 1e-6 else [0.0]
    out: list[tuple[float, float]] = []
    for b in range(first, last + 1):
        base, sung, q = list(halves[b % 2]), per_bar[b], (b - first) % PHRASE
        if straight and q != PHRASE - 1:
            base = _support(base, sung, strong, bpb)
        busy = bool(sung) and len(sung) > max(3, mid * BUSY) and not straight  # 정박이면 멜로디와 같이 치는 게 목적
        tail = max([o for o in sung], default=-1.0)  # 마디 안 멜로디 마지막 새 음
        free_from = max(tail + 0.5, 0.0) if bpb - max(tail, 0.0) >= FREE else None
        if q == 2:
            if busy and len(base) > 2:
                base = [base[0], *base[2:]]
            elif all(abs(o - (bpb - 0.5)) > 1e-6 for o, _ in base):
                base.append((bpb - 0.5, 1.0))
        elif q == PHRASE - 1:
            if free_from is not None and sung:
                spots = [x / 2 for x in range(math.ceil(free_from * 2), int(bpb * 2)) if all(abs(x / 2 - o) > 1e-6 for o, _ in base)]
                base += [(x, 0.5) for x in spots[:3]]
            elif sung:
                base = [(0.0, bpb)] + [(o, d) for o, d in base if o >= bpb - 0.5 - 1e-6]
        if busy and q != 0:
            base = [(o, d) for o, d in base if o < 1e-6 or o >= bpb - 0.5 - 1e-6 or all(abs(o - x) > 0.13 for x in sung)]
        out += [(round(b * bpb + o, 4), d) for o, d in sorted(set(base)) if start - 1e-6 <= b * bpb + o < end - 1e-6]
    if genre == "funk":  # 16분 자리는 킥이나 멜로디가 같이 칠 때만 (따로 치면 셋이 다 다른 리듬이 된다, [듣기78])
        kicks = [n.start for t in project.tracks if t.is_drum for n in t.notes if n.pitch in (35, 36)]
        if kicks:
            out = [(o, d) for o, d in out if abs(o * 2 - round(o * 2)) < 0.1 or any(abs(o - x) < ON_BEAT for x in kicks + onsets)]
    return out


def _support(base: list[tuple[float, float]], sung: list[float], strong: list[float], bpb: float) -> list[tuple[float, float]]:
    """정박 멜로디의 한 마디: 장르 리듬은 그대로 두고, 멜로디가 새 음을 내는 반 마디에 센박 근처(반 박 안) 장르 자리가 없을 때만
    센박을 더한다(받쳐 주기). 처음엔 노래하는 반 마디를 센박 하나로 바꿨더니 팝 · 로파이 · 트랩 반주가 다 1 · 3박이 됐다
    ("장르대로 달라야 할 거 아니야", 2026-12-07)."""
    out = list(base)
    for i, s in enumerate(strong):
        e = strong[i + 1] if i + 1 < len(strong) else bpb
        mine = [(o, d) for o, d in base if s - 1e-6 <= o < e - 1e-6]
        if any(s - ON_BEAT <= o < e - ON_BEAT for o in sung) and not any(abs(o - s) <= 0.5 + 1e-6 for o, _ in mine):
            out.append((s, min([o for o, _ in mine], default=e) - s))
    return sorted(out)


# 대답하는 건반 (4/4, 장르 말 없음 · 로파이 · 팝 · 트랩): 장르 리듬을 마디마다 되풀이하지 않고 덜 치고 비워 둔다.
# "코드가 너무 다 치는 거 아니야?" · "건반도 너무 똑같이 계속 치는 거 같아" (2026-12-15) — 반주가 곡의 100% 동안 울렸고(사람 가운데값 63%)
# 팝 · 트랩은 4마디가 네 번 똑같았다. 이 규칙으로 만든 [듣기33~35]는 "다 괜찮아". 못 들어 본 장르는 예전 리듬 그대로
SECOND: dict[str | None, float | None] = {None: None, "lofi": 2.5, "pop": 1.5, "trap": 2.5}  # 첫 박 다음에 치는 자리 (None = 베이스가 자주 치는 자리)
# 4마디 묶음마다 한 줄: A = 첫 박 · B = 둘째 자리(AB면 맨 아래 음 빼고) · r = 아래부터 풀어서 · ? = 멜로디가 쉬면 대답 · hold = 길게
ANSWER_PLAN = [["AB", "A", "AB", "A?"], ["A", "AB", "r", "A?"], ["r", "B", "AB", "A?"], ["AB", "AB", "A", "hold"]]
KEYS_LOW, KEYS_HIGH = 48, 67  # 건반이 머무를 높이 (C3 ~ G4). 멜로디보다 높아지면 벌점
KEYS_LIFT = 3  # 세기. 예전 반주는 첫 박 강조(ACCENT)로 평균이 이만큼 셌다 — 같은 크기로 들리게
RING = 2.0  # 박. 한 번 치면 이만큼까지만 울린다 (둘째 자리가 3박 뒤면 조금 더)


@dataclass
class _Hit:
    beat: float
    part: str | int  # all · hold(길게) · upper(맨 아래 빼고) · low · mid · high · 숫자 = 그 음 하나
    accent: int
    rolls: bool = False  # 풀어 치는 음 — 다음 음이 나와도 이어 울린다


def answer_hits(project: Project, second: tuple[float, float], start: float, end: float, version: int = 1) -> list[_Hit]:
    """대답하는 건반이 치는 자리 (4/4). 버전마다 4마디 줄의 순서가 바뀐다. 베이스가 반주 장르를 알아낼 때도 쓴다."""
    bpb, melody = 4, lead_ids(project)
    onsets = sorted(n.start for t in project.tracks if t.id in melody for n in t.notes)
    first, last = int(start // bpb), math.ceil(end / bpb - 1e-9)
    out: list[_Hit] = []
    for k in range(last - first):
        s0, row = (first + k) * bpb, k // PHRASE
        kind = ANSWER_PLAN[(row + version - 1) % len(ANSWER_PLAN)][k % PHRASE]
        tail = max((x - s0 for x in onsets if s0 - 1e-6 <= x < s0 + bpb - 1e-6), default=0.0)
        hits = []
        if kind[0] == "A":
            hits.append(_Hit(0, "all", 0))
        if kind == "hold":
            hits.append(_Hit(0, "hold", 2))
        if "B" in kind:
            hits.append(_Hit(second[(first + k) % 2], "upper" if kind == "AB" else "all", -8))
        if kind == "r":
            hits += [_Hit(0, "low", -2, True), _Hit(0.5, "mid", -8, True), _Hit(1, "high", -5, True)]
        if kind.endswith("?") and bpb - tail >= FREE:
            free = [x / 2 for x in range(int(tail * 2) + 1, 2 * bpb) if x / 2 >= max(tail + 0.5, FREE)]
            if row % 2 == 0:
                hits += [_Hit(x, "upper", -10) for x in free[:2]]
            else:
                hits += [_Hit(x, i, -10, True) for i, x in enumerate(free[:3])]
        lift = 5 if row % 4 == 3 else 0
        out += [replace(h, beat=round(s0 + h.beat, 4), accent=h.accent + lift) for h in hits if start - 1e-6 <= s0 + h.beat < end - 1e-6]
    return out


def _second(project: Project, style: str | None, start: float, end: float) -> tuple[float, float]:
    """첫 박 다음에 칠 자리. 장르 말이 없으면 베이스가 1.25 ~ 3박 사이에 가장 자주 치는 자리, 베이스가 없으면 1.5박."""
    if SECOND[style] is not None:
        return second_spots(project, style)  # type: ignore[arg-type]
    spots = [h % 4 for h in _bass_hits(project, start, end) or [] if 1.25 <= h % 4 < 3]
    return (max(sorted(set(spots)), key=spots.count) if spots else 1.5,) * 2  # type: ignore[return-value]


def _answer(project: Project, chords: list[ChordSpan], voiced: list[list[int]], windows: list[tuple[int, int]],
            start: float, end: float, second: tuple[float, float], version: int, velocity: int, shift: int, limits: tuple[int, int],
            rooted: bool) -> list[Note]:
    """answer_hits 자리에 화음. 같은 코드가 다시 와도 음이름은 그대로 두고 옥타브 자리를 바꿔 다른 모양으로 친다.
    rooted면 맨 아래 근음(곡에 베이스가 없음)을 늘 같이 친다."""
    bpb = 4
    others = [n for t in project.tracks if not t.is_drum for n in t.notes]
    melody = lead_ids(project)
    tune = [n for t in project.tracks if t.id in melody for n in t.notes]
    ring = RING + (0.25 if max(second) >= 2 else 0)
    hits = answer_hits(project, second, start, end, version)
    at = lambda beat: next((i for i, c in enumerate(chords) if c.start - 1e-6 <= beat < c.end - 1e-6), None)  # noqa: E731
    # 칠 자리가 하나도 없는 코드(반 마디 코드)는 첫 박에 한 번
    played = {at(h.beat) for h in hits}
    hits += [_Hit(max(c.start, start), "all", -3) for i, c in enumerate(chords) if i not in played and c.start < end - 1e-6 and c.end > start + 1e-6]
    hits.sort(key=lambda h: h.beat)
    rng = Random(version)
    used: dict[tuple[int, ...], list[list[int]]] = {}
    shapes: dict[tuple[int, int], list[int]] = {}
    prev = sorted(voiced[0]) if version > 1 else None  # 버전마다 첫 모양(SHAPES)에서 이어 간다
    out: list[Note] = []

    def choose(i: int, s: float, e: float) -> list[int]:
        root, rest = (voiced[i][:1], voiced[i][1:]) if rooted else ([], voiced[i])
        pcs = list(dict.fromkeys(p % 12 for p in rest))
        low, high = windows[i]
        mine = [n for n in tune if n.start < e and n.start + n.duration > s]
        over = bool(mine) and low > median(n.pitch for n in mine)  # 멜로디가 낮아 위로 올린 음역
        lo, hi = (low, high) if over else (low - GAP, max(KEYS_HIGH + shift, low + UP))
        lo, hi = max(lo, limits[0], *(p + 1 for p in root)), min(hi, limits[1])
        heard, key = _sounding(others, s, e), tuple(sorted(pcs))
        best = None
        for combo in product(*[[q for q in range(lo, hi + 1) if q % 12 == pc] or [min(p for p in rest if p % 12 == pc)] for pc in pcs]):
            v = sorted(combo)
            wide = v[-1] - v[0]
            cost = 6 * sum(rub(q, heard) for q in v) + 4 * sum(x < KEYS_LOW + 4 and y - x < 5 for x, y in zip(v, v[1:]))
            cost += (3 if wide < MUD else 0) + (4 if wide > 16 else 0) + 6 * sum(u == v for u in used.get(key, [])[-2:])
            if not over:
                cost += 25 * sum(min(e, n.start + n.duration) - max(s, n.start) for q in v for n in mine if q >= n.pitch)
            if prev is not None:
                cost += 0.35 * sum(abs(x - y) for x, y in zip(v, prev)) + (2 if v[-1] == prev[-1] else 0)
            if best is None or cost < best[0]:
                best = (cost, v)
        used.setdefault(key, []).append(best[1])
        return root + best[1]

    for n, h in enumerate(hits):
        i = at(h.beat)
        if i is None:
            continue
        bar = int(h.beat // bpb)
        stop = min(chords[i].end, end, (bar + 1) * bpb)
        if (bar, i) not in shapes:
            s = max(chords[i].start, bar * bpb)
            shapes[bar, i] = choose(i, s, min(s + ring, stop))
            prev = shapes[bar, i][1:] if rooted else shapes[bar, i]
        v = shapes[bar, i]
        if isinstance(h.part, int):
            mine = v[h.part:h.part + 1]
        else:
            mine = {"all": v, "hold": v, "upper": v if rooted else v[1:], "low": v[:1], "mid": v[1:2], "high": v[2:]}[h.part]
        nxt = next((x.beat for x in hits[n + 1:] if x.beat > h.beat + 1e-6), end)
        length = min(ring, stop - h.beat) if h.rolls else min(ring, nxt - h.beat, stop - h.beat)
        if h.part == "hold":
            length = min(bpb - 0.25, stop - h.beat)
        vel = max(1, min(127, velocity + h.accent + rng.randint(-5, 5)))
        # 멜로디와 오래 반음이면 그 음만 뺀다 (편곡 점검과 같은 잣대 — 단2 · 단9 · 장7). 패드의 7음과는 화음 색이라 빼지 않는다
        sung = _sounding(tune, h.beat, h.beat + length)
        out += [Note(pitch=p, start=h.beat, duration=round(length, 4), velocity=vel) for p in mine
                if sum(b for m, b in sung.items() if abs(m - p) % 12 in (1, 11)) <= OVERLAP]
    return out


ACCENT = 8  # 끊어 치기에서 마디 첫 박을 이만큼 세게
STAB_SOFTER = 0.85  # 끊어 치기는 패드보다 덜 줄인다 (짧게 치는 소리라 묻힌다)

# 아르페지오는 뒤에서 받치는 소리 — 쉬지 않고 같은 세기로 치니 패드만큼 줄여도 멜로디 앞으로 나왔다
# ("아르페지오가 너무 별로야, 앞으로 나온다고 해야 하나", 2026-12-15). 멜로디 · 곡 세기 중 작은 쪽에 곱한다
ARP_SOFTER = 0.5
ARP_LOWEST = 22  # 세기. 이보다 작으면 안 들린다
ARP_WEAK = 0.8  # 정박 아닌 음은 더 여리게

PIANO, E_PIANO, VIBES, HARP, CRYSTAL = 0, 4, 11, 46, 98


def comp_program(project: Project, pattern: str) -> int:
    """무늬별 소리. 패드는 pad_program. 끊어 치기 · 아르페지오는 신스 리드 · 일렉트로닉 킷이 있으면 폴리신스 · 크리스털,
    스트링 · 관악기 편성이면 피아노 · 하프, 그 밖(건반 · 로파이)은 전자 피아노 · 비브라폰. 이미 같은 소리가 있으면 다음 후보.
    신스 베이스만으로는 신스 편성으로 보지 않는다 (로파이 곡 아르페지오가 톱니파 리드로 나왔다)."""
    if pattern == "pad":
        return pad_program(project)
    heard = [heard_program(t) for t in project.tracks if not t.is_drum]
    kits = {t.program for t in project.tracks if t.is_drum}
    electronic = any(80 <= p <= 87 for p in heard) or bool(kits & ELECTRONIC_KITS)
    acoustic = any(40 <= p <= 79 for p in heard)
    if pattern == "stab":
        want = [POLYSYNTH_PAD, E_PIANO] if electronic else [PIANO, E_PIANO] if acoustic else [E_PIANO, PIANO]
    else:
        want = [CRYSTAL, E_PIANO] if electronic else [HARP, PIANO] if acoustic else [E_PIANO, VIBES, HARP]
    from app.arrange.suggest import choose_program

    # 이미 쓴 소리 · 같은 높이의 같은 계열(로즈 옆 피아노 반주)은 피해 같은 역할의 후보 묶음에서 다음 것 (app/arrange/suggest.py)
    flavor = "electronic" if electronic else "acoustic" if acoustic else "neutral"
    return choose_program(project, "keys" if pattern == "stab" else "pluck", [*want, PIANO, VIBES], flavor)


# ---------- 직접 말한 진행 ----------

_CHORD = re.compile(r"^([A-G])([#b]?)(.*?)(?:/([A-G])([#b]?))?$")
QUALITY_ALIASES = {
    "maj": "", "M": "", "min": "m", "mi": "m", "-": "m", "M7": "maj7", "Maj7": "maj7", "ma7": "maj7", "Δ": "maj7", "Δ7": "maj7",
    "-7": "m7", "min7": "m7", "mi7": "m7", "ø": "m7b5", "ø7": "m7b5", "m7-5": "m7b5", "°": "dim", "o": "dim", "°7": "dim7",
    "o7": "dim7", "+": "aug", "sus": "sus4", "add2": "add9", "M9": "maj9", "Maj9": "maj9", "69": "6/9", "dom7": "7",
}
_PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_ACC = {"#": 1, "b": -1}


def parse_chord(text: str) -> tuple[int, str, int | None]:
    """"Am7" · "F#m7b5" · "C/E" · "Bbmaj7" → (근음, 종류, 베이스 또는 None). 모르는 이름이면 ValueError."""
    m = _CHORD.match(text.strip().replace("(", "").replace(")", "").replace("♯", "#").replace("♭", "b"))
    quality = QUALITY_ALIASES.get(m[3], m[3]) if m else None
    if not m or quality not in INTERVALS:
        raise ValueError(text)
    root = (_PC[m[1]] + _ACC.get(m[2], 0)) % 12
    bass = (_PC[m[4]] + _ACC.get(m[5], 0)) % 12 if m[4] else None
    return root, quality, bass


def place(progression: list[str], start: float, end: float, beats: float) -> list[ChordSpan]:
    """진행을 [start, end) 박에 한 코드 beats박씩 되풀이해 놓는다 (끝에서 자른다)."""
    parsed = [parse_chord(c) for c in progression]
    out = []
    t, i = start, 0
    while t < end - 1e-6:
        root, quality, bass = parsed[i % len(parsed)]
        name = progression[i % len(progression)].strip()
        out.append(ChordSpan(t, min(t + beats, end), root, root if bass is None else bass, name, quality, "", "", 1.0))
        t, i = t + beats, i + 1
    return out


FILL_MAX = 8  # 마디. 곡 중간에 이보다 길게 아무 음도 없는 곳은 일부러 비운 구간(브레이크)일 수 있어 채우지 않는다
PHRASE, BLOCK = 4, 8  # 마디. 루프 음악은 4마디 진행을 8마디 묶음 안에서 되풀이하는 일이 많다


def fill_rests(chords: list[ChordSpan], bpb: float) -> tuple[list[ChordSpan], list[tuple[int, int, int | None]]]:
    """곡 중간에 아무 음도 없어 코드를 못 읽은 마디(N.C. — 멜로디만 있는 곡에서 멜로디가 쉬는 곳)를 채운다.
    마디마다 같은 8마디 묶음의 다른 4마디(뒤 먼저, 그다음 앞) → 8마디 앞 · 뒤의 같은 자리 진행을 옮겨 오고, 그것도 없으면
    앞 코드를 이어 끈다. 곡 앞뒤의 빈 곳(멜로디가 아직 안 나옴 · 끝난 뒤)과 FILL_MAX마디보다 긴 빈 곳은 그대로.
    lofi_groove 멜로디만 남기면 9~12마디가 비는데, 원래 곡은 9~12마디가 13~16마디와 같은 진행(Dm9 · G13 · Cmaj9)이었다.
    반환: (N.C.를 뺀 코드들, 채운 구간 [(시작 마디, 끝 마디, 옮겨 온 거리(마디) 또는 None — 이어 끔 · 섞임)])."""
    known = [c for c in chords if c.root is not None]
    if not known:
        return [], []

    def whole(bar: int) -> bool:  # 그 마디(0부터)가 읽은 코드로 꽉 덮였나
        s, e = bar * bpb, (bar + 1) * bpb
        return sum(max(0.0, min(e, c.end) - max(s, c.start)) for c in known) >= bpb - 1e-6

    out = list(known)
    filled: list[tuple[int, int, int | None]] = []
    for gap in (c for c in chords if c.root is None and c.start > known[0].start and c.end < known[-1].end + 1e-6):
        a, b = math.ceil(gap.start / bpb - 1e-6), math.floor(gap.end / bpb + 1e-6)  # 빈 곳에 통째로 든 마디 [a, b)
        if not 1 <= b - a <= FILL_MAX:
            continue
        moves = set()
        for bar in range(a, b):
            near = [bar + PHRASE, bar - PHRASE] if (bar % BLOCK) < PHRASE else [bar - PHRASE, bar + PHRASE]
            near = [s for s in near if s // BLOCK == bar // BLOCK] + [bar - BLOCK, bar + BLOCK]
            src = next((s for s in near if s >= 0 and whole(s)), None)
            if src is None:  # 옮겨 올 진행이 없으면 앞 코드를 이어 끈다
                prev = max((c for c in out if c.start < bar * bpb - 1e-6), key=lambda c: c.start)
                out.append(replace(prev, start=bar * bpb, end=(bar + 1) * bpb))
                moves.add(None)
                continue
            shift = (bar - src) * bpb
            for c in known:
                s, e = max(c.start, src * bpb), min(c.end, (src + 1) * bpb)
                if e - s > 1e-6:
                    out.append(replace(c, start=s + shift, end=e + shift))
            moves.add(src - bar)
        filled.append((a + 1, b, moves.pop() if len(moves) == 1 else None))
    return sorted(out, key=lambda c: c.start), filled


def filled_text(filled: list[tuple[int, int, int | None]], start: float, end: float, bpb: float) -> str:
    """결과 요약에 적을 말: 멜로디가 쉬어 코드를 못 읽어 채운 마디 (그 범위에 걸친 것만)."""
    words = []
    for a, b, move in filled:
        if (b * bpb) <= start + 1e-6 or (a - 1) * bpb >= end - 1e-6:
            continue
        how = (f"{a + move}~{b + move}마디 진행을 되풀이해" if move is not None else "앞뒤 진행으로")
        words.append(f"{a}~{b}마디는 멜로디가 쉬어 코드를 못 읽어 {how} 채웠어요")
    return " · ".join(words)


def follow(
    project: Project, start: float, end: float | None, progression: list[str] | None, bars_per_chord: float = 1.0,
) -> tuple[list[ChordSpan], float, str]:
    """따라갈 코드와 끝 박, 채운 마디 말. progression(직접 말한 진행)이 있으면 곡 길이만큼 되풀이하고(곡이 한 바퀴보다 짧으면 한 바퀴),
    없으면 곡의 코드(분석)에서 [start, end)에 걸친 것 — 곡 중간에 멜로디가 쉬어 못 읽은 마디는 fill_rests로 채운다.
    반주 · 베이스 생성기가 같이 쓴다."""
    if progression:
        beats = bars_per_chord * project.beats_per_bar
        if end is None:
            end = max(song_end(project), start + len(progression) * beats)
        return place(progression, start, end, beats), end, ""
    a = song_chords(project)  # 화음 트랙이 없는(멜로디 · 베이스만 있는) 곡은 멜로디에 코드를 붙인다 (app/harmony/harmonize.py)
    bpb = project.beats_per_bar
    chords, filled = fill_rests(a.chords, bpb)
    end = a.chords[-1].end if end is None and a.chords else (end or 0.0)
    return ([c for c in chords if c.end > start + 1e-6 and c.start < end - 1e-6], end,
            filled_text(filled, start, end, bpb))


def heard_velocity(project: Project) -> float | None:
    """곡에서 들리는 세기 (드럼 뺀 음 세기 가운데값). 트랙 볼륨까지 넣는다 — 재생은 볼륨 100이 0dB이고 40·log10 곡선이라
    소리 크기가 (볼륨/100)²배다. 멜로디 볼륨이 127인 곡에 세기만 보고 반주를 깔아 반주가 멜로디보다 4dB 넘게 작았다 (2026-11-17).
    반주 · 베이스 생성기가 새 트랙(볼륨 100)의 세기를 정할 때 쓴다. 음이 없으면 None."""
    played = [n.velocity * (t.volume / 100) ** 2 for t in project.tracks if not t.is_drum for n in t.notes]
    return median(played) if played else None


def song_end(project: Project) -> float:
    """곡 끝 박 (마디 단위로 올림). 음이 없으면 0."""
    last = max((n.start + n.duration for t in project.tracks for n in t.notes), default=0.0)
    bpb = project.beats_per_bar
    return math.ceil(last / bpb - 1e-9) * bpb


# ---------- 무늬 ----------

def _stab(chords: list[ChordSpan], voiced: list[list[int]], start: float, end: float, bpb: float, version: int,
          velocity: int, style: str | None = None, along: list[float] | None = None,
          varied: list[tuple[float, float]] | None = None, windows: list[tuple[int, int]] | None = None,
          others: list[Note] | None = None) -> tuple[list[Note], list[ChordSpan]]:
    """리듬으로 화음을 끊어 친다. 장르가 있으면(4/4) 그 장르의 두 마디 리듬(첫 리듬이면 마디마다 바꾼 grid — comp_grid),
    없으면 마디마다 같은 리듬(STAB_RHYTHMS).
    코드가 바뀌기 바로 앞에서 시작해 넘어가는 음은 다음 코드를 당겨 치고, 그 코드의 첫 박은 이어 끄니 다시 치지 않는다.
    리듬 자리가 없는 짧은 코드(반 마디 · 뒷박 리듬)도 첫 박에 한 번은 친다. 같은 높이가 겹치지 않게 다음 칠 때까지만 끈다.
    (음, 검사용 코드 — 당겨 친 자리부터 다음 코드로 본다)."""
    patterns = GENRE_COMP.get(style or "") if abs(bpb - 4) < 1e-6 else None
    if along:  # 베이스와 같은 자리에서 치고 다음 칠 때까지 끈다 (당겨 치기 없음 — 베이스가 이미 코드 첫 박을 친다)
        grid, lengths, patterns, style = along, {round(h, 4): 0.0 for h in along}, [()], "soul"  # soul = HELD
    elif patterns:
        rhythm, cycle = patterns[(version - 1) % len(patterns)], 2 * bpb
    else:
        rhythm, cycle = tuple((o, d) for o, d in STAB_RHYTHMS[(version - 1) % len(STAB_RHYTHMS)] if o < bpb - 1e-6), bpb
    if varied and patterns and (version - 1) % len(patterns) == 0:
        grid, lengths = [h for h, _ in varied], {round(h, 4): d for h, d in varied}
    elif not along:
        grid = sorted(k * cycle + o for k in range(int(start // cycle), math.ceil(end / cycle)) for o, _ in rhythm)
        lengths = {round(k * cycle + o, 4): d for k in range(int(start // cycle), math.ceil(end / cycle)) for o, d in rhythm}
    hits: list[tuple[float, int, bool]] = []  # (시작, 코드 번호, 당겨 침)
    pushed: set[int] = set()
    for h in grid:
        if not start - 1e-6 <= h < end - 1e-6:
            continue
        i = next((k for k, c in enumerate(chords) if c.start - 1e-6 <= h < c.end - 1e-6), None)
        if i is None:
            continue
        nxt = i + 1 if i + 1 < len(chords) and abs(chords[i + 1].start - chords[i].end) < 1e-6 else None
        if (nxt is not None and chords[i].end - h <= PUSH + 1e-6 and h + lengths[round(h, 4)] > chords[i].end + 1e-6
                and chords[i].end < end - 1e-6):
            hits.append((h, nxt, True))
            pushed.add(nxt)
        elif not (i in pushed and abs(h - chords[i].start) < 1e-6):
            hits.append((h, i, False))
    for k, c in enumerate(chords):  # 리듬 자리가 하나도 없는 코드
        if k not in pushed and not any(i == k for _, i, _ in hits) and c.start < end - 1e-6 and c.end > start + 1e-6:
            hits.append((max(c.start, start), k, False))
    hits.sort()
    played = []  # 치는 자리마다 (시작, 코드 번호, 당겨 침, 길이)
    for n, (h, i, push) in enumerate(hits):
        stop = min(chords[i].end, end, hits[n + 1][0] if n + 1 < len(hits) else end)
        played.append((h, i, push, stop - h if patterns and style in HELD else min(lengths.get(round(h, 4), 1.0), stop - h)))
    # 칠 때마다 그동안 실제로 같이 울리는 음으로 모양을 고른다 — 코드 전체로 모은 heard_with는 0.5박 안 되는 멜로디 음을 빼서
    # 넓게 벌린 윗음이 짧게 스치는 곳이 늘었다 (B4 · C5, E4 · F5)
    shaped = (top_line([(voiced[i], windows[i], _sounding(others, h, h + length)) for h, i, _, length in played], version)
              if windows is not None and others is not None else [voiced[i] for _, i, _, _ in played])
    rng = Random(version)
    notes: list[Note] = []
    spans = [replace(c) for c in chords]
    for n, (h, i, push, length) in enumerate(played):
        if push:
            spans[i - 1].end, spans[i].start = h, h
        vel = velocity + (ACCENT if abs(h % bpb) < 1e-6 else 0) + (PUSH_ACCENT if push else 0) + rng.randint(-HUMAN, HUMAN)
        vel = max(1, min(127, vel))
        notes += [Note(pitch=p, start=round(h, 4), duration=round(length, 4), velocity=vel) for p in shaped[n]]
    return notes, spans


def _arpeggio(chords: list[ChordSpan], voiced: list[list[int]], start: float, end: float, version: int,
              velocity: int, sung: set[float] = frozenset()) -> list[Note]:
    """코드마다 고른 음을 아래부터 한 음씩 (버전마다 올라가기 · 오르내리기, 8분 · 16분음표). 코드가 바뀌면 처음부터.
    멜로디가 치는 자리(sung, 16분 격자)는 비워 멜로디 사이를 메운다."""
    order, rate = ARP_STYLES[(version - 1) % len(ARP_STYLES)]
    notes = []
    for c, v in zip(chords, voiced):
        seq = v + v[-2:0:-1] if order == "updown" else v[::-1] if order == "down" else [*v[::2], *v[1::2]] if order == "skip" else v
        s, e = max(c.start, start), min(c.end, end)
        k, t = 0, s
        while t < e - 1e-6:
            if round(t * 4) / 4 not in sung:
                vel = velocity if abs(t - round(t)) < 1e-6 else max(1, round(velocity * ARP_WEAK))
                notes.append(Note(pitch=seq[k % len(seq)], start=round(t, 4), duration=round(min(rate, e - t), 4), velocity=vel))
            k, t = k + 1, t + rate
    return notes


def _with_root(voicing: list[int], chord: ChordSpan, floor: int) -> list[int]:
    """맨 아래에 근음을 받친다 (곡에 음이 하나도 없어 베이스가 없을 때). 악기가 못 내는 높이면 그대로."""
    low = min(voicing)
    root = low - 1 - (low - 1 - chord.root) % 12
    return [root, *voicing] if root >= floor else voicing


def _bounds(window: tuple[int, int], height: str | None, floor: int, ceil: int) -> tuple[int, int]:
    """음역에 높이 말(low · high)을 더하고, 고른 악기로 낼 수 있는 높이 안으로 (보이싱이 GAP만큼 넘칠 수 있어 그만큼 안쪽)."""
    shift = HEIGHT_SHIFT.get(height or "mid", 0)
    low, high = max(LOW - 7, window[0] + shift), min(HIGH + 7, window[1] + shift)
    low, high = max(low, floor + GAP), min(high, ceil - GAP)
    if high - low < 12:
        low, high = max(floor + GAP, min(low, ceil - GAP - 12)), min(ceil - GAP, max(high, floor + GAP + 12))
    return low, high


def _windows(project: Project, chords: list[ChordSpan], start: float, end: float, height: str | None,
             floor: int, ceil: int) -> tuple[list[ChordSpan], list[tuple[int, int]]]:
    """코드마다 음역. PHRASE마디 묶음마다 그 안의 멜로디로 정한다 — 곡 전체로 한 번만 정하면 멜로디가 옥타브를 내려
    되풀이하는 곡에서 낮은 쪽에 맞춰져 높은 쪽 멜로디와 겹쳤다. 묶음에 멜로디가 없으면 곡 전체로.
    묶음 경계를 넘는 코드는 음역이 바뀌면 경계에서 나눈다 (4~5마디에 걸친 Gm이 4마디 음역 그대로 낮은 멜로디와 겹쳤다).
    (나눈 코드들, 코드마다 음역)."""
    whole = pad_window(project, start, end)
    melody = melody_ids(project)
    span = PHRASE * project.beats_per_bar
    cache: dict[int, tuple[int, int]] = {}

    def window(k: int) -> tuple[int, int]:
        if k not in cache:
            s, e = max(start, k * span), min(end, (k + 1) * span)
            sings = any(n.start < e and n.start + n.duration > s for t in project.tracks if t.id in melody for n in t.notes)
            cache[k] = _bounds(pad_window(project, s, e) if sings else whole, height, floor, ceil)
        return cache[k]

    out_chords, out = [], []
    for c in chords:
        piece, e = c, min(c.end, end)
        while True:
            k = int((max(piece.start, start) + 1e-6) // span)
            last = k
            while (last + 1) * span < e - 1e-6 and window(last + 1) == window(k):
                last += 1
            cut = (last + 1) * span
            if cut >= e - 1e-6:
                out_chords.append(piece)
                out.append(window(k))
                break
            out_chords.append(replace(piece, end=cut))  # 다음 묶음에서 음역이 바뀐다 — 나머지는 새 음역으로
            out.append(window(k))
            piece = replace(piece, start=cut)
    return out_chords, out


def _lighter(voicing: list[int], chord: ChordSpan) -> list[int]:
    """베이스가 근음을 치는 반주는 3음으로: 같은 음이름은 위의 것만 남기고, 그래도 넷이면 가장 낮은 근음 · 5음을 뺀다 (3음 · 7음 ·
    텐션은 그대로). 4음을 D3부터 쌓아 다음 칠 때까지 끌었더니 \"코드도 너무 무겁다\" (2026-12-04, 곡의 95~100% 동안 4음)."""
    fifth = (chord.root + next((i for i in INTERVALS.get(chord.quality, (0, 4, 7)) if i in (6, 7, 8)), 7)) % 12
    out = sorted({p % 12: p for p in sorted(voicing)}.values())
    if len(out) > 3:
        drop = next((p for p in out if p % 12 in (chord.root % 12, fifth)), None)
        out = [p for p in out if p != drop] if drop is not None else out
    return out if len(out) >= 2 else voicing


def chord_notes(
    project: Project, start: float = 0.0, end: float | None = None, height: str | None = None,
    program: int | None = None, version: int = 1, pattern: str = "pad", progression: list[str] | None = None,
    bars_per_chord: float = 1.0, style: str | None = None,
) -> tuple[list[Note], PadPlan]:
    """[start, end) 박에 코드대로 화음 음. 코드는 progression(직접 말한 진행)이 있으면 그것을 곡 길이만큼 되풀이하고
    (곡이 진행 한 바퀴보다 짧으면 한 바퀴), 없으면 곡의 코드(분석) — 코드가 없는 구간(N.C.)은 비운다.
    program이 없으면 곡 편성에 맞춰 고른다. 곡에 음이 하나도 없으면(드럼만) 맨 아래에 근음을 받친다.
    progression의 모르는 코드 이름은 ValueError."""
    program = comp_program(project, pattern) if program is None else program
    bpb = project.beats_per_bar
    chords, end, filled = follow(project, start, end, progression, bars_per_chord)
    if not chords:
        return [], PadPlan(program, 0, 0)
    # 장르 색(7 · 9음)은 곡에서 읽거나 붙인 코드에만 — 사용자가 말한 진행은 말한 그대로
    chords, colors = _colored(project, chords, start, end) if style in COLORFUL and not progression else (chords, "")
    floor, ceil = playable(program)
    chords, windows = _windows(project, chords, start, end, height, floor, ceil)
    played = heard_velocity(project)
    # 장르 리듬은 길게 끄는 음이 많아 패드만큼 줄인다 (짧게 끊어 치는 기본 리듬만 덜 줄임)
    softer = STAB_SOFTER if pattern == "stab" and style not in GENRE_COMP else SOFTER
    velocity = max(35, min(90, round(played * softer))) if played else 64
    voiced = voicings(chords, windows, version, heard_with(project, chords, start, end))
    rooted = not any(n.start < end and n.start + n.duration > start for t in project.tracks if not t.is_drum for n in t.notes)
    if rooted:
        voiced = [_with_root(v, c, floor) for c, v in zip(chords, voiced)]
    chords, eased = _eased(chords, voiced)
    # 베이스가 있으면 첫 버전은 베이스 리듬을 따라 친다 — 장르 리듬(팝 3-3-2)을 따로 쳤더니 킥에 맞춘 베이스와 치는 자리가
    # 24~33%만 겹쳐 "베이스랑 코드랑 리듬이 안 맞는다"는 말을 들었다 (2026-11-29). "다른 버전"은 장르 리듬
    bass = _bass_hits(project, start, end) if pattern == "stab" else None
    if bass:
        voiced = [_lighter(v, c) for c, v in zip(chords, voiced)]
    answering = pattern == "stab" and style in SECOND and abs(bpb - 4) < 1e-6
    covered = False
    comp = GENRE_COMP.get(style or "") if abs(bpb - 4) < 1e-6 else None
    if bass and comp and not answering:  # 베이스가 장르 반주 자리를 이미 같이 치면(bass_notes genre) 장르 리듬 그대로 — 따라 치면 킥 자리까지 빽빽해진다
        want = [h for h, _ in comp_grid(project, style, start, end)]
        if want and sum(h in set(bass) for h in want) >= COVERED * len(want):
            bass = None
            covered = True  # "다른 버전"도 베이스가 치는 그 장르 리듬(첫 리듬) — 버전은 보이싱만 바꾼다 (소울 2번 리듬으로 바꿨더니 62%)
    if bass and comp and sum(abs(h - round(h)) < 0.01 for h in bass) >= 0.9 * (end - start):  # 워킹 베이스: 따라 치면 피아노도 네 박을 다 친다
        bass = None
    along = bass if version == 1 and not answering else None
    if bass and version > 1 and not answering:  # 버전 2부터 장르 리듬 1번부터 (베이스를 따르는 게 버전 1을 차지)
        version -= 1
    if answering:
        notes = _answer(project, chords, voiced, windows, start, end, _second(project, style, start, end), version, velocity + KEYS_LIFT,
                        HEIGHT_SHIFT.get(height or "mid", 0), (floor, ceil), rooted)
    elif pattern == "stab":
        varied = comp_grid(project, style, start, end) if comp and not along else None
        notes, chords = _stab(chords, voiced, start, end, bpb, 1 if covered else version, velocity, style, along, varied,
                              None if rooted else windows, [n for t in project.tracks if not t.is_drum for n in t.notes])  # 받친 근음은 맨 아래 그대로
        if style == "jazz":
            notes = _swung(project, notes)
    elif pattern == "arpeggio":
        lead = [t for t in project.tracks if t.id in melody_ids(project)]
        if played:
            loud = min(played, heard_velocity(project.model_copy(update={"tracks": lead})) or played)
            velocity = max(ARP_LOWEST, min(90, round(loud * ARP_SOFTER)))
        sung = {round(n.start * 4) / 4 for t in lead for n in t.notes}
        notes = _arpeggio(chords, voiced, start, end, version, velocity, sung)
    else:
        notes = []
        for c, voicing in zip(chords, voiced):
            s, e = max(c.start, start), min(c.end, end)
            notes += [Note(pitch=p, start=round(s, 4), duration=round(e - s, 4), velocity=velocity) for p in voicing]
    if program in DRIVEN and pattern != "arpeggio":
        notes = power_chords(notes, chords)
    pitches = [n.pitch for n in notes]
    names = {"stab": STAB_NAMES, "arpeggio": ARP_NAMES}.get(pattern)
    rhythm = names[(version - 1) % len(names)] if names else ""
    if pattern == "stab" and style in GENRE_COMP and abs(bpb - 4) < 1e-6:
        rhythm = GENRE_COMP_NAMES[style]
    if along:
        rhythm = "베이스와 같은 리듬"
    if answering:
        rhythm = (GENRE_COMP_KO[style] + " " if style else "") + "건반: 마디마다 리듬과 화음 모양을 바꾸고, 멜로디가 쉬면 대답하듯 친다"
    feel = " · ".join(x for x in (rhythm, colors, eased, filled) if x)
    return notes, PadPlan(program, min(pitches), max(pitches), chords, feel)


def _swung(project: Project, notes: list[Note]) -> list[Note]:
    """반 박 음을 멜로디가 반 박을 치는 자리로 (스윙 멜로디면 0.67박쯤). 드럼은 drums._sit이 같은 자리로 맞춘다."""
    lead = lead_ids(project)
    sung = [n.start % 1 for t in project.tracks if t.id in lead for n in t.notes if 0.4 <= n.start % 1 <= 0.7]
    late = median(sung) - 0.5 if len(sung) >= 4 else 0.0
    return [n.model_copy(update={"start": round(n.start + late, 4), "duration": round(max(0.1, n.duration - late), 4)})
            if abs(n.start % 1 - 0.5) < 0.01 else n for n in notes]


def _bass_hits(project: Project, start: float, end: float) -> list[float] | None:
    """베이스 트랙이 치는 자리 (16분음표 격자로 묶음). 베이스가 없거나 너무 성기면(마디당 1번 미만) None."""
    bass = [t for t in project.tracks if not t.is_drum and t.notes and _is_bass(t)]
    if not bass:
        return None
    hits = sorted({round(n.start * 4) / 4 for t in bass for n in t.notes if start - 1e-6 <= n.start < end - 1e-6})
    return hits if len(hits) >= (end - start) / project.beats_per_bar else None


def _colored(project: Project, chords: list[ChordSpan], start: float, end: float) -> tuple[list[ChordSpan], str]:
    """음계 화음(3화음)에 7 · 9음을 더한다 (소울 · 재즈 · 로파이처럼 COLORFUL 장르). 더한 음이 그동안 울리는 다른 트랙 음과
    반음(위아래 어느 쪽이든)으로 OVERLAP박 넘게 같이 울리면 한 단계 덜어 낸다 (Gm9 → Gm7). 짧은 음도 합쳐 센다 — Sphinx는
    0.1~0.25박짜리 Ab을 마디마다 여러 번 찍어, 하나씩 보면 지나가는 음이지만 Gm9의 A와 계속 부딪힌다. (코드들, 결과에 적을 말)."""
    key = song_chords(project).key
    notes = [n for t in project.tracks if not t.is_drum for n in t.notes]
    out, names = [], []
    for c in chords:
        rich = TENSION[key.mode].get((c.root - key.tonic) % 12) if c.root is not None and c.quality in ("", "m") else None
        if rich is None or (rich.startswith("m") and not rich.startswith("maj")) != (c.quality == "m"):
            out.append(c)
            continue
        s, e = max(c.start, start), min(c.end, end)
        heard: dict[int, float] = {}
        for n in notes:
            ov = min(e, n.start + n.duration) - max(s, n.start)
            if ov > 0:
                heard[n.pitch % 12] = heard.get(n.pitch % 12, 0.0) + ov
        base = {(c.root + i) % 12 for i in INTERVALS[c.quality]}
        for q in LIGHTER.get(rich, [rich]):
            added = {(c.root + i) % 12 for i in INTERVALS[q]} - base
            if all(heard.get((pc + 1) % 12, 0.0) < OVERLAP and heard.get((pc - 1) % 12, 0.0) < OVERLAP for pc in added):
                head, *slash = c.name.split("/")
                head = head[: len(head) - len(c.quality)] if c.quality else head
                c = replace(c, quality=q, name="/".join([head + q, *slash]))
                names.append(c.name)
                break
        out.append(c)
    return out, ("7 · 9음 " + " · ".join(dict.fromkeys(names))) if names else ""


def _eased(chords: list[ChordSpan], voiced: list[list[int]]) -> tuple[list[ChordSpan], str]:
    """부딪힘을 피하느라 바뀐 코드: 3음 대신 4음을 넣은 코드는 sus4 이름으로 바꾸고(검사가 4음을 코드 밖으로 보지 않게),
    3음 · 7음을 뺀 코드와 함께 결과에 적을 말 (LLM이 "코드대로 깔았다"고만 하지 않게)."""
    out, sus, thin = [], 0, 0
    for c, v in zip(chords, voiced):
        have = {p % 12 for p in v}
        if c.quality in SUS and (c.root + 4) % 12 not in have and (c.root + 5) % 12 in have:
            base, *slash = c.name.split("/")
            c = replace(c, quality=SUS[c.quality], name="/".join([base + "sus4", *slash]))
            sus += 1
        elif {pc for pc in _must(c) if (pc - c.root) % 12 not in (0, 7)} - have:
            thin += 1
        out.append(c)
    words = ([f"멜로디와 부딪히지 않게 sus4로 바꾼 코드 {sus}개"] if sus else []) + ([f"3음 · 7음을 뺀 코드 {thin}개"] if thin else [])
    return out, " · ".join(words)


DRIVEN = {29, 30}  # 오버드라이브 · 디스토션 기타
LOW_E = 40  # 기타 맨 아랫줄


def power_chords(notes: list[Note], chords: list[ChordSpan]) -> list[Note]:
    """찌그러뜨린 기타는 파워 코드로: 치는 자리 · 길이는 그대로, 음은 근음 · 5음 · 옥타브 (E2부터). 3음이 끼면 소리가 뭉개진다."""
    hits: dict[float, list[Note]] = {}
    for n in notes:
        hits.setdefault(round(n.start, 3), []).append(n)
    out: list[Note] = []
    for hit in hits.values():
        top = max(hit, key=lambda n: n.duration)
        chord = _at(chords, top.start + top.duration / 2) or _at(chords, top.start)  # 당겨 친 음은 넘어간 코드로
        if chord is None or chord.root is None:
            out += hit
            continue
        steps = INTERVALS.get(chord.quality, (0, 4, 7))
        fifth = 7 if 7 in steps else next((i for i in (6, 8) if i in steps), 7)
        root = LOW_E + (chord.root - LOW_E) % 12
        loud = max(n.velocity for n in hit)
        out += [top.model_copy(update={"pitch": root + i, "velocity": loud}) for i in (0, fifth, 12)]
    return sorted(out, key=lambda n: (n.start, n.pitch))


def _at(chords: list[ChordSpan], beat: float) -> ChordSpan | None:
    return next((c for c in chords if c.start - 1e-6 <= beat < c.end - 1e-6), None)


def pad_notes(
    project: Project, start: float = 0.0, end: float | None = None, height: str | None = None,
    program: int | None = None, version: int = 1,
) -> tuple[list[Note], PadPlan]:
    """곡의 코드대로 패드 (chord_notes의 pattern pad)."""
    return chord_notes(project, start, end, height, program, version)
