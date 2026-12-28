"""베이스라인 만들기 (generate_bassline). 코드는 반주와 같이 곡의 코드(분석) 또는 사용자가 말한 진행을 따른다 (chords.follow).

- 리듬: 드럼에 킥이 있으면 킥 자리에 친다 (16분음표 격자에 맞춰서, 다음 킥까지 누름). 킥이 없거나 다른 버전이면 정해 둔 리듬.
  장르를 주면 그 장르 반주가 치는 자리 + 1 · 3박 킥에 치고(반주와 같이), 반주가 다음 코드를 당겨 치는 자리에선 다음 근음을
  당긴다. 같이 치는 자리는 근음 · 5음 · 옥타브를 섞고, 사이가 1.5박 넘게 비면 짧고 약한 라인 음(이어 주는 음 · 옥타브 튕기기)
- 음: 코드가 바뀌는 첫 음은 근음 (슬래시 코드면 그 베이스 음). 나머지는 스타일대로
  - root: 근음만 · root_fifth: 근음과 5음을 번갈아 · octave: 근음과 한 옥타브 위를 번갈아
  - walking: 4분음표로 근음 → 코드 음 → 코드 음 → 다음 근음으로 이어 주는 음 (재즈)
- 이어 주는 음: 코드의 마지막 음이 짧으면(1박 이하) 다음 근음의 반음 · 온음 위나 아래 중 조성 음계에 드는 음으로 (워킹은 늘).
  그때 울리는 코드 음 · 멜로디와 반음으로 부딪히는 음은 되도록 피한다 (Am 위에서 C로 가는 B 대신 D에서 내려오기)
- 음역: 근음은 E1 ~ D#2 (4현 베이스가 편한 자리), 5음 · 옥타브 · 코드 음은 그 위로. 워킹은 근음을 바로 앞 음에서 가장 가까운
  옥타브(E1 ~ B2)로 골라 선이 이어지게 한다 (늘 같은 높이면 G2까지 올라갔다가 다음 근음 F1로 한 옥타브 넘게 떨어졌다)
- 소리: 신스 리드 · 일렉트로닉 킷 · 신스 베이스가 있으면 신스 베이스(옥타브는 신스 베이스 2), 스트링 · 관악기 편성이면
  어쿠스틱(콘트라) 베이스, 그 밖은 스타일대로 — 근음 핑거 · 근음+5음 피크 · 옥타브 슬랩 · 워킹 콘트라베이스
  (늘 핑거 베이스 하나라 "베이스 악기가 여러 가지면 좋겠다"는 말을 들었다)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from app.generate.check import SCALES
from app.generate.chords import (
    ANSWER_PLAN, ELECTRONIC_KITS, GENRE_COMP, GENRE_COMP_NAMES, OVERLAP, PUSH, SECOND, answer_hits, comp_grid, follow, heard_velocity, second_spots,
)
from app.harmony import ChordSpan
from app.harmony.harmonize import song_chords
from app.harmony.analyze import KeyInfo, decide_key
from app.harmony.reharm import INTERVALS
from app.midi_io.convert import KICKS
from app.models.project import Note, Project
from app.models.sound import heard_program

ROOT_LOW = 28  # E1. 근음은 E1 ~ D#2
WALK_HIGH = 47  # B2. 워킹 베이스의 근음은 E1 ~ B2에서 앞 음과 가까운 옥타브
GRID = 0.25
LONGEST = 2.0  # 박. 킥을 따라 칠 때 한 음을 이보다 길게 누르지 않는다
DENSE = 8  # 한 마디에 킥이 이보다 많으면(드럼 앤 베이스 · 트랩 롤) 킥 대신 정해 둔 리듬
TRAP_TEMPO = 120  # BPM. 로파이 · 트랩 반주는 치는 자리가 같아 이보다 빠르면 트랩으로 본다
APPROACH = 1.0  # 박. 코드의 마지막 음이 이 이하이면 다음 근음으로 이어 주는 음

# 킥이 없을 때 · 다른 버전의 리듬: 한 마디(4박) 안의 (시작 박, 길이). 3/4는 마디 안에 드는 것만
BASS_RHYTHMS = [
    ((0, 1.5), (1.5, 1), (2.5, 1.5)),  # 쿵 - 따 쿵
    ((0, 1), (1, 1), (2, 1), (3, 1)),  # 4분음표
    ((0, 2), (2, 2)),  # 2분음표
    ((0, 0.75), (0.75, 0.75), (1.5, 1), (2.5, 0.5), (3, 1)),  # 당겨서
]
RHYTHM_NAMES = ["쿵 - 따 쿵 리듬", "4분음표 리듬", "2분음표 리듬", "당긴 리듬"]  # 결과 요약에 (LLM이 리듬을 짐작해 말하지 않게)
WALK = ((0, 1), (1, 1), (2, 1), (3, 1))

ACOUSTIC_BASS, FINGER, PICK, SLAP, SYNTH_BASS, SYNTH_BASS_2 = 32, 33, 34, 36, 38, 39
STYLE_SOUNDS = {"root": FINGER, "root_fifth": PICK, "octave": SLAP, "walking": ACOUSTIC_BASS}
AUTO_SOUNDS = {ACOUSTIC_BASS, FINGER, PICK, SLAP, SYNTH_BASS, SYNTH_BASS_2}  # 생성기가 스스로 고르는 소리


@dataclass
class BassPlan:
    program: int
    low: int
    high: int
    chords: list[ChordSpan] = field(default_factory=list)
    key: KeyInfo | None = None
    feel: str = ""  # 쓴 리듬 ("킥에 맞춤" · "쿵 - 따 쿵 리듬" …)


def bass_program(project: Project, style: str = "root") -> int:
    heard = [heard_program(t) for t in project.tracks if not t.is_drum]
    kits = {t.program for t in project.tracks if t.is_drum}
    if any(80 <= p <= 87 or p in (38, 39) for p in heard) or kits & ELECTRONIC_KITS:
        want = SYNTH_BASS_2 if style == "octave" else SYNTH_BASS
    elif any(40 <= p <= 79 for p in heard):
        want = ACOUSTIC_BASS
    else:
        want = STYLE_SOUNDS.get(style, FINGER)
    from app.arrange.suggest import choose_program  # 곡 읽기 (늦게)

    # 베이스를 하나 더 깔 때 같은 소리가 겹치지 않게 (지금 베이스가 핑거면 다음 후보)
    return choose_program(project, "bass", [want])


def kick_hits(project: Project, start: float, end: float) -> list[float]:
    """[start, end)의 킥 자리 (16분음표 격자에 맞춤, 같은 자리는 하나로). 킥이 없거나 너무 빽빽하면 []."""
    hits = sorted({round(n.start / GRID) * GRID for t in project.tracks if t.is_drum for n in t.notes
                   if n.pitch in KICKS and start - 1e-6 <= n.start < end - 1e-6})
    bars = max(1, math.ceil((end - start) / project.beats_per_bar - 1e-9))
    return [h for h in hits if h < end - 1e-6] if hits and len(hits) / bars <= DENSE else []


def _root_pitch(pc: int, near: int | None = None) -> int:
    """pc의 근음 높이: E1 ~ D#2. near를 주면 E1 ~ B2 중 near에서 가장 가까운 옥타브 (워킹)."""
    low = ROOT_LOW + (pc - ROOT_LOW) % 12
    if near is None:
        return low
    return min((q for q in (low, low + 12) if q <= WALK_HIGH), key=lambda q: abs(q - near))


def _approach(next_root: int, scale: set[int], above: bool = False, avoid: int | None = None,
              rubs: frozenset[int] = frozenset()) -> int:
    """다음 근음(음 높이)으로 이어 주는 음: 반음 아래 · 위, 온음 아래 · 위 중 음계에 드는 첫 음.
    above: 위에서 내려오며 다가갈 때 (위 음부터 본다). avoid: 바로 앞 음 (같은 음을 두 번 치지 않게).
    rubs: 그때 위에서 울리는 음과 반음으로 부딪히는 음 이름(0~11) — 되도록 피한다. 다음 근음 C로 가는 B가
    지금 코드(Am)의 C · 멜로디의 C와 같이 울려 편곡 점검에 걸렸다."""
    fits = [next_root + d for d in ((1, -1, 2, -2) if above else (-1, 1, -2, 2))
            if (next_root + d) % 12 in scale and next_root + d != avoid]
    return next((q for q in fits if q % 12 not in rubs), fits[0] if fits else next_root - 1)


def _rubs(chord: ChordSpan, others: list[Note], start: float, end: float) -> frozenset[int]:
    """[start, end)에 칠 베이스 음이 피할 음 이름: 지금 코드 음 · 그동안 0.5박 넘게 같이 울리는 다른 트랙 음의 반음 아래
    (베이스가 가장 낮아서, 위 음이 반음 + 옥타브들 위면 단2 · 단9로 부딪힌다)."""
    above = {(chord.root + i) % 12 for i in INTERVALS.get(chord.quality, (0, 4, 7))}
    above |= {n.pitch % 12 for n in others if min(end, n.start + n.duration) - max(start, n.start) >= OVERLAP}
    return frozenset((pc - 1) % 12 for pc in above)


def _bass_pc(chord: ChordSpan) -> int:
    """코드가 바뀔 때 칠 음: 슬래시 코드면 그 베이스, 아니면 근음."""
    return chord.bass if chord.bass is not None else chord.root


def _pitches(chord: ChordSpan, n: int, style: str) -> list[int]:
    """코드 하나 안의 n개 음 (워킹 말고, 이어 주는 음 자리는 나중에 바꾼다)."""
    ivs = INTERVALS.get(chord.quality, (0, 4, 7))
    root = _root_pitch(chord.root)
    first = _root_pitch(_bass_pc(chord)) if _bass_pc(chord) != chord.root else root
    fifth = root + next((i for i in ivs if i in (6, 7, 8)), 7)
    if style == "root_fifth":
        cycle = [root, fifth]
    elif style == "octave":
        cycle = [root, root + 12]
    else:
        cycle = [root]
    out = [cycle[k % len(cycle)] for k in range(n)]
    out[0] = first
    return out


def _walk(chord: ChordSpan, n: int, root: int, target: int | None, scale: set[int],
          rubs: frozenset[int] = frozenset()) -> list[int]:
    """워킹 베이스 한 코드 (4분음표 n개): 근음 → 다음 근음(target) 쪽으로 한 방향으로 걷고 → 마지막은 target 바로 옆 음.
    가운데 음은 코드 음을 먼저, 없으면 음계 음(지나가는 음). 다음 근음이 가까우면(4도 안쪽) 다른 옥타브의 근음으로 걸어가고,
    그것도 음역 밖이거나 사이에 디딜 음이 없으면 한 번 돌아 온다 (낮은 자리면 위로).
    근음 · 3음 · 5음을 늘 올라가며 치면 다음 근음 앞에서 한 옥타브씩 떨어졌다."""
    pcs = {(chord.root + i) % 12 for i in INTERVALS.get(chord.quality, (0, 4, 7))}
    steps = [q for q in range(ROOT_LOW - 4, WALK_HIGH + 9) if q % 12 in pcs | scale]

    def nearest(aim: float, ok=lambda q: True) -> int | None:
        found = [q for q in steps if q != line[-1] and ok(q)]
        return min(found, key=lambda q: abs(q - aim) + (0 if q % 12 in pcs else 1)) if found else None

    line = [root]
    middle = n - 2 if target is not None else n - 1
    goal = target if target is not None else root
    if target is not None and abs(goal - root) < 5:
        goal = next((q for q in (goal + 12, goal - 12) if ROOT_LOW <= q <= WALK_HIGH and 5 <= abs(q - root) <= 12), goal)
    last = _approach(goal, scale, above=root > goal, rubs=rubs) if target is not None else None
    if last is not None and abs(last - root) > middle:  # 한 방향으로 걷기: 근음과 이어 주는 음 사이에서
        lo, hi = sorted((root, last))
        for k in range(1, middle + 1):
            q = nearest(root + (last - root) * k / (middle + 1), lambda q: lo < q < hi and (q - line[-1]) * (last - root) > 0)
            if q is None:
                break
            line.append(q)
    if len(line) < middle + 1:  # 돌아 오기: 근음 → 4도쯤 → 2도쯤
        line = [root]
        turn = 5 if root < 40 else -5
        for k in range(1, middle + 1):
            line.append(nearest(root + turn * (1 - (k - 1) / max(1, middle) * 0.6)))
    if last is not None and n > 1:
        line.append(_approach(goal, scale, above=line[-1] > goal, avoid=line[-1], rubs=rubs))
    return line[:n]


LINE_SOFTER = 15  # 라인 음(반주가 같이 치지 않는 음)은 이만큼 약하게
LINE_LEN = 0.5  # 박. 라인 음 길이 — 다음 음 바로 앞에서 짧게
LINE_GAP = 1.5  # 박. 다음 음까지 이만큼 비어야 라인 음을 넣는다


def _line(notes: list[Note], chords: list[ChordSpan], scale: set[int], others: list[Note], end: float) -> list[Note]:
    """같이 치는 음 사이가 LINE_GAP박 넘게 비면 다음 음 바로 앞에 짧고 약한 음 하나 — 다음 음이 마디 첫 박에서 코드가 바뀌는
    자리일 때만 그리로 이어 주는 음(음계 · 부딪힘 피하기, _approach). 반주는 이 음을 치지 않는다 — "같이 치면서도 라인도 추가할
    수 있는 거 아니야?" (2026-11-29). 옥타브 튕기기 · 반 마디마다 이어 주는 음까지 넣었더니 "베이스가 너무 화려하다" (2026-12-04,
    작은 별 한 마디에 옥타브를 세 번 오르내림)."""
    out: list[Note] = []
    changes = {round(c.start, 4) for c in chords if abs(c.start % 4) < 1e-6}  # 마디 첫 박에서 바뀌는 코드 (장르 베이스는 4/4)
    for n, nxt in zip(notes, [*notes[1:], None]):
        upto = nxt.start if nxt is not None else end
        spot = round(upto - LINE_LEN, 4)
        if nxt is None or upto - n.start < LINE_GAP - 1e-6:
            out.append(n)
            continue
        chord = next((c for c in chords if c.start - 1e-6 <= spot < c.end - 1e-6), None)
        if chord is None:
            out.append(n)
            continue
        if round(nxt.start, 4) in changes:
            rubs = _rubs(chord, others, spot, upto)
            pitch = _approach(nxt.pitch, scale, above=n.pitch > nxt.pitch, avoid=n.pitch, rubs=rubs)
            if pitch % 12 in rubs:  # 이어 줄 음이 모두 부딪히면 넣지 않는다 (Agony: G 위 멜로디 C에 B · Bb 둘 다 반음)
                pitch = None
        else:
            pitch = None
        if pitch is None:
            out.append(n)
            continue
        out.append(n.model_copy(update={"duration": round(min(n.duration, spot - n.start), 4)}))
        out.append(Note(pitch=pitch, start=spot, duration=LINE_LEN, velocity=max(1, n.velocity - LINE_SOFTER)))
    return out


def _comp_genre(project: Project, start: float, end: float, bpb: float) -> str | None:
    """이미 깔린 끊어 치는 반주(3음 넘게 치는 자리가 넷 중 하나는 있는 트랙)가 어느 장르 리듬(GENRE_COMP 첫 리듬)인지. "베이스 다른 버전"에 LLM이
    장르를 빼먹어도 반주와 같은 자리를 치게. 치는 자리와 그 장르 자리가 서로 가장 많이(8할 넘게) 겹치는 장르, 없으면 None."""
    if abs(bpb - 4) > 1e-6:
        return None
    for t in project.tracks:
        if t.is_drum or 32 <= t.program <= 39:
            continue
        hits: dict[float, int] = {}
        for n in t.notes:
            if start - 1e-6 <= n.start < end - 1e-6:
                hits[round(n.start, 4)] = hits.get(round(n.start, 4), 0) + 1
        if len(hits) < 4 or sum(v >= 3 for v in hits.values()) < len(hits) / 4:  # 대답하는 건반은 한두 음만 치는 자리가 많다
            continue
        lo, hi = min(hits), max(hits) + 1e-6
        score = {}
        for g in GENRE_COMP:
            want = {h for h, _ in comp_grid(project, g, lo, hi)}
            score[g] = len(want & hits.keys()) / max(len(want), len(hits))
        for g in SECOND:  # 대답하는 건반 — 풀어 치는 음이 있어 한 자리에 한 음일 때도 있다
            if g is None:
                continue
            for version in range(1, len(ANSWER_PLAN) + 1):
                want = {h.beat for h in answer_hits(project, second_spots(project, g), lo, hi, version)}
                # 마디 가운데서 바뀌는 코드마다 한 번 더 쳐서 자리가 조금 많다 — 서로 겹친 비율의 평균으로
                score[g] = max(score[g], 2 * len(want & hits.keys()) / (len(want) + len(hits)))
        if score["lofi"] == score["trap"] and project.tempo >= TRAP_TEMPO:  # 둘은 치는 자리가 같다
            score["lofi"] = 0.0
        best = max(score, key=score.get)  # 가장 잘 맞는 것 — 팝 · 소울은 여섯 자리 중 다섯이 같다
        if score[best] >= 0.8:
            return best
    return None


def bass_notes(
    project: Project, start: float = 0.0, end: float | None = None, style: str = "root", program: int | None = None,
    version: int = 1, progression: list[str] | None = None, bars_per_chord: float = 1.0, genre: str | None = None,
    key: KeyInfo | None = None,
) -> tuple[list[Note], BassPlan]:
    """[start, end) 박에 코드대로 베이스. 코드가 없는 구간(N.C.)은 비운다. progression의 모르는 코드 이름은 ValueError."""
    program = bass_program(project, style) if program is None else program
    bpb = project.beats_per_bar
    chords, end, filled = follow(project, start, end, progression, bars_per_chord)
    if not chords:
        return [], BassPlan(program, 0, 0)
    if progression and key is None:  # key는 곡의 일부만 진행을 줄 때 곡의 조성 (melody_notes와 같게)
        hist = [0.0] * 12
        for c in chords:
            for i in INTERVALS.get(c.quality, (0, 4, 7)):
                hist[(c.root + i) % 12] += c.end - c.start
        key = decide_key(hist, chords)
    elif key is None:
        key = song_chords(project).key  # 코드를 붙인 곡이면 붙일 때 쓴 조성 (follow와 같게)
    scale = {(key.tonic + i) % 12 for i in SCALES[key.mode]}

    # 리듬: 킥 → 정해 둔 리듬 순으로 버전마다 다음 (워킹은 늘 4분음표)
    kicks = kick_hits(project, start, end) if style != "walking" else []
    options: list[list[tuple[float, float]] | None] = ([None] if kicks else []) + [list(r) for r in BASS_RHYTHMS]
    pick = [list(WALK)] if style == "walking" else options
    genre = genre or _comp_genre(project, start, end, bpb)
    if style != "walking" and genre in GENRE_COMP and abs(bpb - 4) < 1e-6:
        # 장르 베이스는 "다른 버전"에도 반주와 같은 자리 — 정해 둔 리듬(쿵 - 따 쿵)으로 바꿨더니 반주와 같이 치는 비율이 27~83%로
        # 떨어졌다. 버전은 같이 치는 자리의 음 순서(근음 · 5음 · 옥타브)를 바꾼다
        pick = [None]
    rhythm = pick[(version - 1) % len(pick)]
    bar_range = range(int(start // bpb), math.ceil(end / bpb))
    comp = GENRE_COMP.get(genre or "") if rhythm is None and abs(bpb - 4) < 1e-6 else None
    if rhythm is None:
        # 킥이 없는 마디(드럼 없는 인트로)는 첫 리듬으로 채운다 — 비워 두면 마디마다 2박 하나만 치고 쉬었다
        empty = [b for b in bar_range if not any(b * bpb - 1e-6 <= h < (b + 1) * bpb - 1e-6 for h in kicks)]
        fill = [b * bpb + o for b in empty for o, _ in BASS_RHYTHMS[0] if o < bpb - 1e-6 and start - 1e-6 <= b * bpb + o < end - 1e-6]
        # 장르를 말했으면 그 장르 반주(chords.GENRE_COMP 첫 리듬)가 치는 자리도 친다 — 킥만 따랐더니 반주와 치는 자리가 24~33%만
        # 겹쳤다 (2026-11-29 "베이스도 반주 당겨 치는 자리 같이 치게"). 반주가 다음 코드를 당겨 치는 자리는 베이스도 다음 근음을 당긴다
        if comp:  # 킥은 1 · 3박에 오는 것만 — 킥이 바쁜 드럼 연주(8분 킥)에선 베이스가 마디당 7~8음이 됐다. 빈 곳은 _line이 채운다
            kicks, fill = [h for h in kicks if h % 2 < 1e-6], []  # 장르 자리가 마디마다 있어 빈 마디 채우기는 필요 없다
        genre_hits = comp_grid(project, genre, start, end) if comp else []  # 반주와 같은 자리 (마디마다 바뀐다)
        starts = sorted({round(h, 4) for h in [*kicks, *fill, *(h for h, _ in genre_hits)] if start - 1e-6 <= h < end - 1e-6})
        chords = list(chords)
        for h, d in genre_hits:  # chords._stab의 당겨 치기와 같은 조건
            for k in range(len(chords) - 1):
                b = chords[k].end
                if (abs(chords[k + 1].start - b) < 1e-6 and chords[k].start < h and 0 < b - h <= PUSH + 1e-6
                        and h + d > b + 1e-6 and start - 1e-6 <= h and b < end - 1e-6):
                    chords[k], chords[k + 1] = replace(chords[k], end=h), replace(chords[k + 1], start=h)
        hits = [(h, min(LONGEST, nxt - h)) for h, nxt in zip(starts, [*starts[1:], end])]
    else:
        bar_rhythm = [(o, d) for o, d in rhythm if o < bpb - 1e-6]
        hits = [(b * bpb + o, d) for b in bar_range for o, d in bar_rhythm]

    played = heard_velocity(project)
    velocity = max(60, min(110, round(played))) if played else 90
    notes: list[Note] = []
    others = [n for t in project.tracks if not t.is_drum for n in t.notes]  # 위에서 울리는 음 (이어 주는 음이 부딪히지 않게)
    prev: int | None = None  # 워킹: 바로 앞 음
    for k, c in enumerate(chords):
        s, e = max(c.start, start), min(c.end, end)
        mine = [(h, d) for h, d in hits if s - 1e-6 <= h < e - 1e-6]
        if not mine or mine[0][0] > s + 1e-6:  # 코드가 바뀌는 자리엔 늘 친다 (킥이 그 자리에 없어도)
            first_len = (mine[0][0] if mine else e) - s
            mine = [(s, min(first_len, LONGEST if rhythm is None else first_len))] + mine
        nxt = chords[k + 1] if k + 1 < len(chords) and abs(chords[k + 1].start - c.end) < 1e-6 else None
        last_start, last_len = mine[-1]
        rubs = _rubs(c, others, last_start, min(last_start + last_len, e))  # 이어 주는 음(마지막 음) 자리에서 피할 음
        if style == "walking":
            root = _root_pitch(_bass_pc(c), prev)
            target = _root_pitch(_bass_pc(nxt), root) if nxt is not None else None  # 다음 코드는 이어 주는 음에서 가까운 옥타브로 시작
            pitches = _walk(c, len(mine), root, target, scale, rubs)
        else:
            pitches = _pitches(c, len(mine), style)
            if comp and style == "root" and version > 1:  # "다른 버전"은 같이 치는 자리에 5음 · 옥타브를 섞는다 (부딪히면 근음).
                # 버전 1은 근음만 — 근음 → 5음 → 근음 → 옥타브를 돌렸더니 "베이스가 너무 화려하다" (2026-12-04)
                root, ivs = pitches[0] if _bass_pc(c) == c.root else _root_pitch(c.root), INTERVALS.get(c.quality, (0, 4, 7))
                fifth = root + next((i for i in ivs if i in (6, 7, 8)), 7)
                moves = [[fifth, root], [root + 12, root]][version % 2]
                for j, (h, d) in enumerate(mine[1:], 1):
                    want = moves[(j - 1) % len(moves)]
                    pitches[j] = root if want % 12 in _rubs(c, others, h, min(h + d, e)) else want
            if nxt is not None and len(mine) > 1 and min(last_len, e - last_start) <= APPROACH and not comp:  # 장르 베이스는 _line이
                pitches[-1] = _approach(_root_pitch(_bass_pc(nxt)), scale, rubs=rubs)
        prev = pitches[-1]
        for (h, d), p in zip(mine, pitches):
            dur = min(d, e - h)
            if dur > 1e-6:
                notes.append(Note(pitch=p, start=round(h, 4), duration=round(dur, 4), velocity=velocity))
    if comp:
        notes = _line(notes, chords, scale, others, end)
    pitches_all = [n.pitch for n in notes]
    if style == "walking":
        feel = "4분음표"
    elif rhythm is None:
        feel = (f"반주와 같은 리듬({GENRE_COMP_NAMES[genre]}) + 1 · 3박 킥, 근음 위주 · 마디가 바뀔 때 이어 주는 음" if comp  # "킥에 맞춰 3-3-2"로 답했다
                else "드럼 킥에 맞춤")
    else:
        feel = RHYTHM_NAMES[BASS_RHYTHMS.index(tuple(rhythm))] + (" (킥 없음)" if not kicks else "")
    feel = " · ".join(x for x in (feel, filled) if x)  # 멜로디가 쉬어 채운 마디도 결과에 (chords.fill_rests)
    return notes, BassPlan(program, min(pitches_all), max(pitches_all), chords, key, feel)
