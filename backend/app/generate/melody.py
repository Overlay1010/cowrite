"""멜로디 만들기 (generate_melody). 곡의 코드(분석) 또는 사용자가 말한 진행 위에 새 멜로디 한 줄.

뼈대는 작곡 규칙, 숫자는 실제 곡에서 (Lakh MIDI 26,110곡의 멜로디 트랙 통계 — melody_stats.json, 곡 음은 담지 않음).
- 갈래: 장르 · 템포 · 드럼으로 Lakh 갈래 하나 — 트랩 = 하프타임, 붐뱁 · 로파이 = 느린 백비트, 그 밖은 템포(≤100 · ≤125 · 그 위),
  드럼도 장르도 없으면 드럼 없는 곡. 갈래마다 마디 리듬 · 음정 흐름이 다르다 (느린 갈래는 16분 자리 29%, 빠른 갈래 8%)
- 8마디 묶음: 1 · 2마디 = 동기(리듬 둘), 3마디 = 1마디 리듬 되풀이, 4마디 = 묻는 끝(길게, 5음 · 3음 쪽),
  5 · 6마디 = 1 · 2마디 다시(코드가 같으면 음까지, 다르면 오르내림을 따라), 7마디 = 새 리듬, 8마디 = 답하는 끝(근음 · 으뜸음).
  다음 8마디는 첫 마디만 그대로 두고 다른 초안의 8마디로 이어 간다 — 앞 8마디를 음까지 되풀이했더니
  "멜로디가 너무 별로야" (2026-12-15). 16마디가 지나면 코드가 같은 마디는 되풀이
- 고르기: 초안 POOL개를 만들어 앞 8마디 · 뒤 8마디를 짝지어 보고, 사람 멜로디(Lakh 400곡)의 범위에 가장 가깝고
  코드와 덜 부딪히고 흐름(뛰면 되돌아오기 · 묶음 끝은 길게 · 봉우리는 뒤쪽)이 나은 것
- 음 고르기: 앞 음정 흐름 다음에 올 음정(통계) × 박 세기별 코드음 비율(통계) × 조성 안 음 자리(통계)로 무게를 두고 고른다.
  1박 넘게 끄는 음은 코드음으로 (길게 부딪히면 틀린 음으로 들린다). 음계 · 코드 밖 음은 고르지 않는다 (check와 같은 기준).
  코드음 반음 위 음은 길거나 센 자리에 두지 않고, 크게 뛴 다음 또 크게 뛰는 것은 드물게
- 음역: 다른 트랙(드럼 · 베이스 뺀) 위쪽, 통계의 음역 폭(가운데값 12반음)
- 다른 버전: 리듬 · 음을 다른 씨앗으로. 같은 곡 · 같은 버전이면 늘 같다
"""

from __future__ import annotations

import json
import math
import zlib
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from random import Random

import numpy as np

from app.generate.check import SCALES, playable
from app.generate.chords import ELECTRONIC_KITS, follow, heard_velocity
from app.generate.drums import auto_style
from app.generate.melody_style import RESTYLE, restyle
from app.harmony import ChordSpan
from app.harmony.analyze import KeyInfo, decide_key
from app.harmony.harmonize import song_chords
from app.harmony.reharm import INTERVALS
from app.models.project import Note, Project
from app.models.sound import heard_program

DATA = Path(__file__).with_name("melody_stats.json")
STEP = 0.25  # 박 (16분 한 칸)
PHRASE = 8  # 마디
LOW, HIGH = 60, 72  # 멜로디 아래 끝을 이 사이에서 (C4 ~ C5)
LONG = 4  # 16분 칸. 이만큼 넘게 끄는 음은 코드음으로
LONG_CHORD_TONE = 0.95
FOLLOW = 8.0  # 동기를 되풀이하는 자리에서 원래 음정을 따르는 음의 무게
TEMPERATURE = 1.0  # 1보다 작으면 흔한 음을 더 자주 (0.8이면 같은 음 되풀이가 굳었다)
REPEAT = 0.15  # 같은 음이 이미 두 번 이어졌으면 또 같은 음의 무게에 곱한다 — 통계상 가장 흔한 음정이 0(같은 음)이라
# 앞 1~2음만 보고 고르면 "A4 A4 A4 A4"가 이어졌다 (실제 노래는 가사 음절로 되풀이하지만 악기 멜로디로는 단조롭다)
SAME = 0.5  # 같은 음 무게에 늘 곱한다 — 0.5면 같은 음 잇기 28.5%로 Lakh(28.3%)와 같다 (1.0이면 35.9%)
LEAP, LEAPS = 5, 0.1  # 이만큼(반음) 넘게 뛴 다음 또 뛰는 음의 무게에 곱한다 — 연달아 뛰면 노래처럼 안 들린다 ("로파이 빼고는 괜찮은데")
NOTES = (3, 10)  # 동기 두 마디의 음 수 범위 (너무 성기거나 바쁜 동기를 피한다)
BUCKET_KO = {"half": "하프타임 곡", "slow": "느린 백비트 곡", "mid": "중간 템포 백비트 곡", "fast": "빠른 백비트 곡",
             "none": "드럼 없는 곡"}


@lru_cache(maxsize=1)
def _stats() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))["buckets"]


# 베끼지 않기: Lakh 멜로디 트랙의 8음 조각(음정 7 + 시작 간격 7, 16분 칸) 지문 200만 개, 키와 상관없이.
# 지문 = 파이썬 tuple hash의 아래 32비트 (datasets/lmd/melody_stats/lmd_stats.py · lmd_avoid.py가 만든 것과 같은 식).
# 32비트로 잘라 안 겹친 조각을 겹쳤다고 볼 확률 약 0.05% — 그때는 다시 만들 뿐이다
AVOID = Path(__file__).with_name("melody_avoid.bin")
TRIES = 30  # 점수 좋은 순으로 이만큼 보고 안 겹친 첫 번째 (다 겹치면 가장 적게 겹친 것)

POOL = 100  # 초안 수 (60이면 점수가 2할 나쁘다)
FRONTS = 12  # 앞 8마디로 뒤와 짝지어 볼 초안 수
BLOCK = 2 * PHRASE  # 마디. 이만큼이 한 덩어리 (앞 8 + 뒤 8)
# 사람 멜로디 첫 16마디의 4분의 1 ~ 4분의 3 범위와 무게 (Lakh 400곡, 2026-12-15). 비율은 %
HUMAN = {"range": (11, 16, 1), "kinds": (6, 10, 1), "per_bar": (3.4, 5.5, 1), "repeat": (14, 40.3, 1.5),
         "step": (27.3, 52.8, 1.5), "leap": (5.5, 16.7, 2), "sixteenth": (0, 40.3, 1)}
HUMAN_BLOCK = {"bars": (9, 14, 1), "rhythms": (6, 12, 1), "tops": (2, 6, 1.5), "rise": (0, 2, 1)}  # 16마디가 다 있을 때만


@lru_cache(maxsize=1)
def _lakh() -> np.ndarray:
    raw = zlib.decompress(AVOID.read_bytes())
    first = np.frombuffer(raw[:4], dtype=np.uint32)
    return np.concatenate([first, first + np.cumsum(np.frombuffer(raw[4:], dtype=np.uint16), dtype=np.uint32)])


def fingerprint(pitches: list[int], onsets: list[int]) -> int:
    """8음의 높이 · 시작(16분 칸) → 지문."""
    ivs = tuple(pitches[j + 1] - pitches[j] for j in range(7))
    iois = tuple(onsets[j + 1] - onsets[j] for j in range(7))
    return hash(ivs + iois) & 0xFFFFFFFF


def copied(notes: list[Note]) -> int:
    """Lakh 멜로디와 음정 · 리듬이 똑같은 8음 조각 수."""
    ns = sorted(notes, key=lambda n: (n.start, n.pitch))
    ps, qs = [n.pitch for n in ns], [round(n.start / STEP) for n in ns]
    if len(ns) < 8:
        return 0
    found = np.array([fingerprint(ps[i:i + 8], qs[i:i + 8]) for i in range(len(ns) - 7)], dtype=np.uint32)
    table = _lakh()
    at = np.minimum(np.searchsorted(table, found), len(table) - 1)
    return int((table[at] == found).sum())


@dataclass
class MelodyPlan:
    program: int
    low: int
    high: int
    chords: list[ChordSpan] = field(default_factory=list)
    key: KeyInfo | None = None
    feel: str = ""
    copied: int = 0  # Lakh와 똑같은 8음 조각 (다시 만들어도 남은 것)


def bucket(project: Project, genre: str | None) -> str:
    style = genre or (auto_style(project) if any(t.is_drum and t.notes for t in project.tracks) else None)
    if style is None:
        return "none"
    if style == "trap":
        return "half"
    if style in ("boombap", "lofi"):
        return "slow"
    return "slow" if project.tempo <= 100 else "mid" if project.tempo <= 125 else "fast"


def melody_program(project: Project) -> int:
    from app.arrange.suggest import choose_program  # 곡 읽기 (늦게)

    heard = [heard_program(t) for t in project.tracks if not t.is_drum]
    kits = {t.program for t in project.tracks if t.is_drum}
    electronic = any(80 <= p <= 87 or p in (38, 39) for p in heard) or bool(kits & ELECTRONIC_KITS)
    return choose_program(project, "lead", [81 if electronic else 73])


def _range(project: Project, program: int, span: int) -> tuple[int, int]:
    """다른 트랙(드럼 · 베이스 뺀) 위쪽 10% 높이 바로 위에서 시작. 낼 수 없는 높이는 악기 음역 안으로."""
    others = sorted(n.pitch for t in project.tracks if not t.is_drum and not 32 <= t.program <= 39 for n in t.notes)
    top = others[int(len(others) * 0.9)] if others else LOW
    low = max(LOW, min(HIGH, top + 1))
    lo, hi = playable(program)
    low = max(lo, min(low, hi - span))
    return low, min(hi, low + span)


@lru_cache(maxsize=None)
def _rhythm(text: str, steps: int) -> list[tuple[int, int]]:
    """"0:4 4:2 …" → [(시작 칸, 길이 칸)], 마디(steps칸) 안에 드는 것만."""
    out = []
    for x in text.split():
        s, d = (int(v) for v in x.split(":"))
        if s < steps:
            out.append((s, min(d, steps - s)))
    return out


def _strength(pos: int) -> int:
    """박 세기 (통계와 같은 칸): 0 = 1박 · 1 = 3박 · 2 = 2 · 4박 · 3 = 8분 뒷박 · 4 = 16분."""
    return 0 if pos == 0 else 1 if pos == 8 else 2 if pos % 4 == 0 else 3 if pos % 2 == 0 else 4


def _iv_bucket(iv: int | None) -> str:
    if iv is None:
        return "start"
    a = abs(iv)
    if a == 0:
        return "same"
    return ("up_" if iv > 0 else "down_") + ("step" if a <= 2 else "skip" if a <= 4 else "leap")


def _tones(chord: ChordSpan | None) -> set[int]:
    if chord is None or chord.root is None:
        return set()
    return {(chord.root + i) % 12 for i in INTERVALS.get(chord.quality, (0, 4, 7))}


def _chord_at(chords: list[ChordSpan], beat: float) -> ChordSpan | None:
    return next((c for c in chords if c.start - 1e-6 <= beat < c.end - 1e-6), None)


@dataclass
class _Slot:
    beat: float
    steps: int  # 길이 (16분 칸)
    strength: int
    bar: int  # 8마디 묶음 안 마디 (0 ~ 7)
    end: str = ""  # "question" · "answer" — 프레이즈 끝 음


class _Picker:
    """통계로 음 하나씩 고른다."""

    def __init__(self, stats: dict, key: KeyInfo, low: int, high: int, rng: Random):
        self.iv = {p: {int(k): v for k, v in c.items()} for p, c in stats["intervals"].items()}
        self.ct = {int(k): v for k, v in stats["chord_tone"].items()}
        self.deg = stats["degrees"][key.mode]
        self.key, self.low, self.high, self.rng = key, low, high, rng
        self.scale = {(key.tonic + i) % 12 for i in SCALES[key.mode]}

    def pick(self, slot: _Slot, chord: ChordSpan | None, prev: int | None, prev_iv: int | None,
             want: int | None = None) -> int:
        """prev_iv: 바로 앞 음정 (0이 두 번째로 이어지면 같은 음 무게를 낮춘다)."""
        tones = _tones(chord)
        # 단조 이끔음(화성단음계 7음)은 그 음이 든 코드(딸림화음) 위에서만 — C 위에 G#이 나왔다
        lead = (self.key.tonic + 11) % 12 if self.key.mode == "minor" else None
        allowed = [p for p in range(self.low, self.high + 1)
                   if (p % 12 in self.scale and p % 12 != lead) or p % 12 in tones]
        # 코드음 바로 반음 위 음(Cmaj7의 F)은 짧은 약박에만 — 길거나 센박이면 반주와 부딪힌다
        if slot.steps >= 2 or slot.strength <= 1:
            allowed = [p for p in allowed if p % 12 in tones or (p - 1) % 12 not in tones] or allowed
        table = self.iv.get(_iv_bucket(prev_iv), {})
        total = sum(table.values()) or 1
        deg = self.deg["weak" if slot.strength > 1 else "strong"]
        weights: dict[int, float] = {}
        for p in allowed:
            w = deg[(p - self.key.tonic) % 12] + 1e-3
            if prev is not None:
                iv = p - prev
                w *= (table.get(iv, 0) + 1) / total if abs(iv) <= 12 else 1e-6
                if iv == 0:
                    w *= SAME * (REPEAT if prev_iv == 0 else 1)
                elif abs(iv) >= LEAP and prev_iv is not None and abs(prev_iv) >= LEAP:
                    w *= LEAPS
            else:  # 첫 음은 음역 가운데 쪽
                w *= math.exp(-abs(p - (self.low + self.high) / 2) / 4)
            if want is not None and p == want:
                w *= FOLLOW
            if slot.end == "answer":
                w *= 6 if chord and p % 12 == chord.root else 4 if p % 12 == self.key.tonic else 1
            elif slot.end == "question":
                w *= 0.3 if p % 12 == self.key.tonic else 2 if p % 12 in tones else 1
            weights[p] = w
        ct = self.ct.get(slot.strength, 0.65)
        if slot.steps > LONG or slot.end:
            ct = LONG_CHORD_TONE
        group = [p for p in allowed if p % 12 in tones]
        rest = [p for p in allowed if p % 12 not in tones]
        if group and rest:  # 코드음 무리 · 아닌 무리의 몫을 통계 비율대로
            gs, rs = sum(weights[p] for p in group), sum(weights[p] for p in rest)
            for p in group:
                weights[p] *= ct / gs
            for p in rest:
                weights[p] *= (1 - ct) / rs
        cands = list(weights)
        return self.rng.choices(cands, [weights[p] ** (1 / TEMPERATURE) for p in cands])[0]


def repitch(project: Project, notes: list[Note], chords: list[ChordSpan], key: KeyInfo, window: tuple[int, int], genre: str | None,
            before: int | None, rng: Random) -> list[Note]:
    """치는 자리 · 길이 · 세기는 두고 음높이만 새로 고른다 (2절 멜로디, app/tools/form.py). before는 바로 앞 음."""
    picker = _Picker(_stats()[bucket(project, genre)], key, *window, rng)
    out, prev, prev_iv = [], before, None
    for i, n in enumerate(notes):
        steps = max(1, round(n.duration / STEP))
        slot = _Slot(n.start, steps, _strength(round(n.start % project.beats_per_bar / STEP)), 0, "question" if i == len(notes) - 1 else "")
        p = picker.pick(slot, _chord_at(chords, n.start + 0.3), prev, prev_iv)  # 당겨 친 음은 다음 코드
        out.append(n.model_copy(update={"pitch": p}))
        prev_iv, prev = (p - prev if prev is not None else None), p
    return out


def _choose(rng: Random, table: list[list], steps: int) -> list[tuple[int, int]]:
    rhythms = [(_rhythm(text, steps), w) for text, w in table]
    rhythms = [(r, w) for r, w in rhythms if r]
    return rng.choices([r for r, _ in rhythms], [w for _, w in rhythms])[0]


def _phrase_rhythms(stats: dict, rng: Random, steps: int) -> list[list[tuple[int, int]]]:
    """8마디 묶음의 마디 리듬: 동기 A B, A, 묻는 끝, A B, C, 답하는 끝."""
    for _ in range(50):
        a, b = _choose(rng, stats["rhythms"], steps), _choose(rng, stats["rhythms"], steps)
        if NOTES[0] <= len(a) + len(b) <= NOTES[1]:
            break
    c = _choose(rng, stats["rhythms"], steps)
    q, ans = _choose(rng, stats["cadences"], steps), _choose(rng, stats["cadences"], steps)
    return [a, b, a, q, a, b, c, ans]


def song_key(project: Project, chords: list[ChordSpan], progression: list[str] | None) -> KeyInfo:
    """말한 진행이면 그 코드들로, 아니면 곡의 조성 (베이스와 같은 계산)."""
    if progression:
        hist = [0.0] * 12
        for c in chords:
            for i in INTERVALS.get(c.quality, (0, 4, 7)):
                hist[(c.root + i) % 12] += c.end - c.start
        return decide_key(hist, chords)
    return song_chords(project).key


@dataclass
class _Song:
    """초안마다 다시 세지 않게 한 번만 읽은 곡."""

    chords: list[ChordSpan]
    start: float
    end: float
    bpb: float
    key: KeyInfo
    stats: dict
    low: int
    high: int
    base: int  # 음 세기

    def names(self, bar: int) -> list[tuple[str, float]]:
        lo, hi = bar * self.bpb - 1e-6, (bar + 1) * self.bpb - 1e-6
        return [(c.name, round(c.start - bar * self.bpb, 3)) for c in self.chords if lo <= c.start < hi] \
            or [(getattr(_chord_at(self.chords, bar * self.bpb), "name", ""), 0.0)]


def melody_notes(
    project: Project, start: float = 0.0, end: float | None = None, program: int | None = None, version: int = 1,
    progression: list[str] | None = None, bars_per_chord: float = 1.0, genre: str | None = None,
    key: KeyInfo | None = None, window: tuple[int, int] | None = None,
) -> tuple[list[Note], MelodyPlan]:
    """[start, end) 박에 코드를 따라 멜로디. 코드가 없는 구간(N.C.)은 쉰다. progression의 모르는 코드 이름은 ValueError.
    key는 곡의 일부만 진행을 줄 때 — C장조 곡에 Dm – Em – F – G 네 마디만 주면 F장조로 읽어 Bb이 나왔다. window는 음역을 정해 줄 때.
    Lakh 곡과 똑같은 8음 조각이 있는 것은 건너뛴다 — 음 하나씩 고를 때 막지 않는 건
    장르 리듬(restyle)이 다 고른 뒤에 시작 자리를 옮겨서 (마지막 모양을 봐야 한다)."""
    program = melody_program(project) if program is None else program
    chords, end, filled = follow(project, start, end, progression, bars_per_chord)
    if not chords:
        return [], MelodyPlan(program, 0, 0)
    which = bucket(project, genre)
    stats = _stats()[which]
    low, high = window or _range(project, program, stats["span"])
    bpb = project.beats_per_bar
    played = heard_velocity(project)
    base = max(70, min(110, round(played) + 4)) if played else 92
    song = _Song(chords, start, end, bpb, key or song_key(project, chords, progression), stats, low, high, base)
    first, last = int(start // bpb), math.ceil(end / bpb - 1e-9)
    drafts = [_draft(song, Random(f"{project.id}:melody:{genre}:{version}:{k}")) for k in range(POOL)]

    def finish(front: dict[int, list[Note]], back: dict[int, list[Note]], until: int) -> tuple[list[Note], int]:
        notes = [n for bar in _join(song, front, back, first, until) for n in bar]
        if genre in RESTYLE and abs(bpb - 4) < 1e-6:  # 장르 반주가 당겨 치는 자리로 반 박 당긴다 (같은 템포면 팝 · 로파이 갈래가 같아서)
            notes, moved = restyle(project, notes, genre)
            return [n for n in notes if n.start >= start - 1e-6], moved
        return notes, 0

    half = min(last, first + PHRASE)
    fronts = sorted(drafts, key=lambda d: _score(song, finish(d, d, half)[0], first, half))[:FRONTS]
    backs = drafts if last > half else [None]  # 8마디까지는 앞만
    made = []
    for front in fronts:
        for back in backs:
            notes, moved = finish(front, back or front, last)
            made.append((_score(song, notes, first, last), notes, moved))
    made.sort(key=lambda x: x[0])
    best = None
    for _, notes, moved in made[:TRIES]:
        same = copied(notes)
        if best is None or same < best[2]:
            best = notes, moved, same
        if same == 0:
            break
    notes, moved, same = best
    feel = f"{BUCKET_KO[which]} 리듬 · 음정 흐름 (실제 곡 통계) · 8마디마다 묻고 답하기" \
        + (" · 뒤 8마디는 첫 마디만 되풀이하고 새로 이어 감" if last > half else "") \
        + (f" · {moved}음을 장르 반주 자리로 당김" if moved else "") + (f" · {filled}" if filled else "")
    return notes, MelodyPlan(program, low, high, chords, song.key, feel, same)


def _join(song: _Song, front: dict[int, list[Note]], back: dict[int, list[Note]], first: int, last: int) -> list[list[Note]]:
    """앞 8마디는 front, 뒤 8마디는 back. 뒤의 첫 마디는 앞의 첫 마디, 16마디가 지나면 16마디 앞을 되풀이 (코드가 같을 때)."""
    out: list[list[Note]] = []
    for i in range(last - first):
        bar, ago = first + i, BLOCK if i >= BLOCK else PHRASE if i == PHRASE else 0
        whole = (bar - ago) * song.bpb >= song.start - 1e-6 and (bar + 1) * song.bpb <= song.end + 1e-6
        ends = bar * song.bpb + song.bpb >= song.end - 1e-6 and i % PHRASE != PHRASE - 1  # 곡의 마지막 마디는 맺는 끝 그대로
        if ago and whole and not ends and song.names(bar) == song.names(bar - ago):
            out.append([n.model_copy(update={"start": round(n.start + ago * song.bpb, 4)}) for n in out[i - ago]])
        else:
            out.append((back if i % BLOCK >= PHRASE else front)[bar])
    return out


def _score(song: _Song, notes: list[Note], first: int, last: int) -> float:
    """낮을수록 좋다: 사람 멜로디 범위에서 벗어난 만큼 × 2 + 코드와 부딪힘 + 흐름."""
    if len(notes) < 2:
        return 1000.0
    bad = 0.0
    for n in notes:  # 장르 리듬이 당긴 뒤에도 긴 음이 코드음인지 · 코드음 반음 위가 아닌지
        tones = _tones(_chord_at(song.chords, n.start))
        if tones and n.pitch % 12 not in tones:
            bad += (1.2 if n.duration >= 1 else 0) + (1.5 if n.duration >= 0.5 and (n.pitch - 1) % 12 in tones else 0)
    base, size = first * song.bpb, round(song.bpb / STEP)
    count = min(BLOCK, last - first)
    ns = [(round((n.start - base) / STEP), n) for n in notes if n.start < base + count * song.bpb - 1e-6]
    ps = [n.pitch for _, n in ns]
    ivs = [b - a for a, b in zip(ps, ps[1:])]
    share = lambda hits: 100 * sum(hits) / max(1, len(ivs))  # noqa: E731
    top = max(ps)
    got = {"range": top - min(ps), "kinds": len(set(ps)), "per_bar": len(ns) / count, "repeat": share(i == 0 for i in ivs),
           "step": share(0 < abs(i) <= 2 for i in ivs), "leap": share(abs(i) >= LEAP for i in ivs),
           "sixteenth": 100 * sum(s % 2 for s, _ in ns) / len(ns)}
    goal = dict(HUMAN)
    # 뛴 다음 또 뛰거나 같은 쪽으로 가기 · 오르내리며 흔들리기
    bad += 1.5 * sum(abs(a) >= LEAP and (a * b > 0 or abs(b) >= LEAP) for a, b in zip(ivs, ivs[1:]))
    bad += 0.5 * sum(a * b < 0 and min(abs(a), abs(b)) >= 3 for a, b in zip(ivs, ivs[1:]))
    for e in range(4, count + 1, 4):  # 4마디 묶음의 끝은 길게
        tail = [n for s, n in ns if (e - 2) * size <= s < e * size]
        bad += 1.5 if not tail or tail[-1].duration < 1.5 else 0
    if count == BLOCK:
        bars: dict[int, list[tuple[int, int]]] = {}
        for s, n in ns:
            bars.setdefault(s // size, []).append((s % size, n.pitch))
        at = PHRASE * size
        ahead, behind = [n.pitch for s, n in ns if s < at], [n.pitch for s, n in ns if s >= at]
        got |= {"bars": len({tuple(x) for x in bars.values()}), "rhythms": len({tuple(s for s, _ in x) for x in bars.values()}),
                "tops": ps.count(top), "rise": max(behind, default=0) - max(ahead, default=0)}
        goal |= HUMAN_BLOCK
        bad += 0 if 9 <= next(s for s, n in ns if n.pitch == top) / size <= 14 else 2  # 봉우리는 뒤쪽에
        for e in (PHRASE, PHRASE + 1):  # 이어 붙인 자리에서 크게 뛰지 않게
            gap = next((abs(b.pitch - a.pitch) for (x, a), (y, b) in zip(ns, ns[1:]) if x < e * size <= y), 9)
            bad += 0.5 * max(0, gap - LEAP)
    return bad + 2 * sum(w * max(0, lo - got[k], got[k] - hi) / max(1, hi - lo) for k, (lo, hi, w) in goal.items())


def _draft(song: _Song, rng: Random) -> dict[int, list[Note]]:
    """초안 하나: 마디 → 음 (장르 리듬으로 당기기 전)."""
    start, end, bpb, chords = song.start, song.end, song.bpb, song.chords
    rhythms = _phrase_rhythms(song.stats, rng, round(bpb / STEP))
    picker = _Picker(song.stats, song.key, song.low, song.high, rng)
    first, last = int(start // bpb), math.ceil(end / bpb - 1e-9)
    names = {bar: song.names(bar) for bar in range(first, last)}
    made: dict[int, list[int]] = {}  # 마디 → 고른 음 (되풀이할 때 쓴다)
    out: dict[int, list[Note]] = {}
    prev, prev_iv = None, None
    for bar in range(first, last):
        j = (bar - first) % PHRASE
        slots = [_Slot(bar * bpb + s * STEP, d, _strength(s), j) for s, d in rhythms[j]]
        if slots and (j in (3, 7) or bar == last - 1):
            slots[-1].end = "answer" if j == 7 or bar == last - 1 else "question"
        # 되풀이: 8마디 앞 같은 자리 → 없으면 묶음 안 동기 자리 (5 · 6마디 = 1 · 2마디, 3마디 = 1마디)
        src = bar - PHRASE if bar - PHRASE in made else bar - (j - {2: 0, 4: 0, 5: 1}[j]) if j in (2, 4, 5) else None
        same = src is not None and src in made and names[src] == names[bar] and (j != 2 or src == bar - PHRASE)
        pitches: list[int] = []
        for k, slot in enumerate(slots):
            if not start - 1e-6 <= slot.beat < end - 1e-6:
                continue
            chord = _chord_at(chords, slot.beat)
            if chord is None or chord.root is None:
                prev, prev_iv = None, None
                continue
            want = None
            if src is not None and src in made and k < len(made[src]):
                if same:
                    p = made[src][k]
                    if song.low <= p <= song.high:
                        pitches.append(p)
                        prev_iv, prev = (p - prev if prev is not None else None), p
                        continue
                want = prev + (made[src][k] - made[src][k - 1]) if prev is not None and k > 0 else made[src][k]
            p = picker.pick(slot, chord, prev, prev_iv, want)
            pitches.append(p)
            prev_iv, prev = (p - prev if prev is not None else None), p
        made[bar] = pitches
        kept = [s for s in slots if start - 1e-6 <= s.beat < end - 1e-6 and (c := _chord_at(chords, s.beat)) and c.root is not None]
        out[bar] = []
        for slot, p in zip(kept, pitches):
            accent = {0: 8, 1: 4, 2: 3, 3: 0, 4: -6}[slot.strength]
            vel = max(1, min(127, song.base + accent + rng.randint(-3, 3)))
            out[bar].append(Note(pitch=p, start=round(slot.beat, 4), duration=round(min(slot.steps * STEP, end - slot.beat), 4), velocity=vel))
    return out
