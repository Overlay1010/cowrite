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
- 아웃트로(outro): 106곡은 대부분 후렴 뒤, 마지막 근음은 으뜸음 61%, 마지막 음을 4박 넘게 끄는 곡 62%, 멜로디 없는 곡 57%, 드럼은 후렴의 0.74배
  → 후렴 끝 네 마디 반주를 한 번 더 (멜로디 쉼, 오픈햇 · 크래시 빼고), 마지막 마디는 으뜸화음을 한 번 길게
"""

from __future__ import annotations

from itertools import product
from random import Random
from statistics import mean, median
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.arrange.review import review
from app.generate.bass import bass_notes
from app.generate.chords import chord_notes, parse_chord, place, song_end
from app.generate.drums import auto_style
from app.generate.check import SCALES
from app.generate.jpop import BAR, FORM_KINDS, SHORT
from app.generate.melody import copied, melody_notes, repitch
from app.harmony import ChordSpan
from app.harmony.analyze import KeyInfo, melody_ids, pc_name
from app.harmony.harmonize import GENRE_COLOR, PALETTES, song_chords
from app.harmony.reharm import INTERVALS
from app.models.project import Note, Project, SongPart, Track
from app.models.sound import heard_program, role_of
from app.tools.arrange import BORROW, band_mark, continue_band
from app.tools.base import Bar, ToolError, ToolResult
from app.tools.samples import current_library

Kind = Literal["pre", "chorus", "bridge"]  # 새 진행을 까는 구간
Part = Literal["pre", "chorus", "second", "bridge", "outro"]
ORDER = ("pre", "chorus", "second", "bridge", "outro")
KIND_KO = {"pre": "프리코러스", "chorus": "후렴", "bridge": "브리지", "outro": "아웃트로"}
BARS = {"pre": 4, "chorus": 8, "bridge": 8, "outro": 4}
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
TAKES = 12  # 멜로디를 몇 판 만들어 고르나
KICKS, SNARES, CRASHES, OPEN_HAT = (35, 36), (38, 39, 40), (49, 57), 46
DRIVING = ("pop", "house", "rock")  # 프리에서 킥을 박마다 밀어 올리는 장르. 트랩은 스네어만 굴리고, 나머지는 벌스 연주 그대로
ROLL = [(i * 0.5, 0.45 + 0.07 * i) for i in range(6)] + [(3 + i * 0.25, 0.85 + 0.05 * i) for i in range(3)]  # (마디 안 박, 평소 세기의 몇 배)
FRESH = (3, 5, 7)  # 2절에서 멜로디를 바꾸는 마디 (8마디 묶음 안, 0부터)
FRESH_TAKES = 60
PUSH = 0.6  # 박. 이만큼 앞에서 다음 구간으로 넘어가는 음은 앞 구간 화음이라 이음새에서 끊는다


class AddSectionsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sections: list[Part] = Field(
        default=["pre", "chorus"], min_length=1, max_length=5,
        description="이어 붙일 구간, 이 순서대로: pre = 프리코러스 4마디, chorus = 후렴 8마디, second = 2절(벌스부터 후렴까지 한 바퀴 더), "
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
    style: Literal["lofi", "boombap", "house", "trap", "pop", "rock", "funk", "soul", "jazz", "latin", "jpop", "kpop", "rnb"] | None = Field(
        default=None, description="장르. 곡을 그 장르로 깔았거나 말했을 때만",
    )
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


def _chords(kind: Kind, key: KeyInfo, verse: list[int], version: int, style: str | None = None) -> list[str]:
    """벌스와 같은 마디에 같은 근음이 덜 오는 진행부터. 버전마다 다음 진행. style의 장르가 7화음을 쓰면 7화음으로."""
    home = key.tonic if key.mode == "major" else (key.tonic + 3) % 12
    if kind == "bridge":
        options = [[((key.tonic + i) % 12, q) for i, q in p] for p in BRIDGES[key.mode]]
    else:
        options = [[((home + DEGREES[d][0]) % 12, DEGREES[d][1]) for d in p] for p in (PRES if kind == "pre" else CHORUSES[key.mode])]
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


def _melody(song: Project, track: Track, verse: list[Note], kind: Kind, start: float, end: float, chords: list[str], key: KeyInfo,
            args: AddSectionsArgs) -> list[Note]:
    window = (min(n.pitch for n in verse) + UP[kind], max(n.pitch for n in verse) + UP[kind])
    best = None
    for take in range((args.version - 1) * TAKES + 1, args.version * TAKES + 1):
        notes, plan = melody_notes(song, start, end, heard_program(track), take, chords, 1, args.style, key=key, window=window)
        if not notes:
            continue
        rank = (-plan.copied, _rate(kind, notes, start, end, plan.chords, key, sorted(track.notes, key=lambda n: n.start)))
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


def _harmony(song: Project, track: Track, kind: Kind, start: float, end: float, chords: list[str], floor: int, stacked: bool,
             args: AddSectionsArgs) -> Project:
    """화음 트랙 하나. 높이 · 보이싱을 바꿔 가며 깔아 보고 이 구간에서 다른 트랙과 덜 부딪히고 덜 겹치는 것을 쓴다 (arrange의 고치기와 같은 잣대).
    한 번만 깔면 80번 중 68번 패드와 건반 높이가 겹쳤다."""
    role = role_of(track)
    first = HEIGHT[role] if stacked else None
    heights = sorted((None, "low", "mid", "high"), key=lambda h: h != first)
    wide = [True, False] if role == "keys" and kind == "chorus" else [False]  # 넓히면 패드와 겹치는 곡이 48번 중 38번 — 안 겹칠 때만
    best = None
    for widen, version, height in product(wide, (args.version, args.version + 1), heights):
        notes, _ = chord_notes(song, start, end, height, heard_program(track), version, PATTERN[role], chords, 1, args.style)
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


def _second(song: Project, form: list[SongPart], tune: Track | None, style: str, version: int) -> tuple[Project, list[SongPart], list[int]]:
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
        line, changed = _fresh(out, next(t for t in out.tracks if t.id == tune.id), z, added[0].end - added[0].start + 1, style, version)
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


def _outro(song: Project, chorus: SongPart, tune: Track | None, at: int) -> Project:
    """후렴 끝 네 마디 반주를 한 번 더 (멜로디는 쉬고 드럼은 오픈햇 · 크래시 빼고), 마지막 마디는 그 첫 박 화음을 한 마디 내내."""
    bpb = song.beats_per_bar
    a, z = (chorus.end - BARS["outro"]) * bpb, chorus.end * bpb
    last, end = at * bpb + (BARS["outro"] - 1) * bpb, (at + BARS["outro"]) * bpb
    out = song
    for t in song.tracks:
        if tune and t.id == tune.id:
            continue
        notes = [n for n in _span(t, a, z, at * bpb) if n.start < last - 0.05]
        if t.is_drum:
            notes = [n for n in notes if n.pitch not in (OPEN_HAT, *CRASHES)]
            hits = [n for n in t.notes if n.pitch in (*KICKS, *CRASHES)]
            ends = [min((n for n in hits if n.pitch in group), key=lambda n: n.start).model_copy(update={"start": last})
                    for group in (KICKS, CRASHES) if any(n.pitch in group for n in hits)]
        else:
            down = [n for n in t.notes if z - bpb - 0.05 <= n.start < z - bpb + 0.3]  # 후렴 마지막 마디 첫 박 = 으뜸화음
            ends = [n.model_copy(update={"start": last, "duration": end - last}) for n in down]
        out = _with(out, t.id, notes + ends)
    return out


def _with(project: Project, track_id: str, notes: list[Note]) -> Project:
    return project.model_copy(update={"tracks": [
        t.model_copy(update={"notes": sorted([*t.notes, *notes], key=lambda n: (n.start, n.pitch))}) if t.id == track_id else t
        for t in project.tracks]})


def add_sections(project: Project, args: AddSectionsArgs) -> ToolResult:
    bpb = project.beats_per_bar
    total = round(song_end(project) / bpb)
    bars = min(args.after_bar or total, total)
    if bars < 4:
        raise ToolError("이어 붙이려면 벌스가 될 곡이 네 마디는 있어야 해요. 먼저 arrange로 곡을 깔아 주세요.", code="too_short")
    if len(set(args.sections)) < len(args.sections):
        raise ToolError("같은 구간을 두 번 넣을 수는 없어요. 되풀이는 copy_bars로 해 주세요.", code="invalid_args")
    if [ORDER.index(k) for k in args.sections] != sorted(ORDER.index(k) for k in args.sections):
        raise ToolError("구간은 pre → chorus → second → bridge → outro 순서로만 넣을 수 있어요.", code="invalid_args")
    band = project.band if project.band and bpb == BAR and any(t.id in project.band.tracks.values() for t in project.tracks) else None
    args = args.model_copy(update={"style": BORROW.get(args.style or "", args.style)})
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
    alone = ref.model_copy(update={"tracks": [t for t in ref.tracks if t.id not in mine]})  # 밴드의 높은 스트링 · 벨을 멜로디로 읽지 않게
    tunes = (melody_ids(alone) | {t.id for t in pitched if role_of(t) == "lead"}) - mine
    harmony = [t for t in pitched if t.id not in tunes and role_of(t) in PATTERN]
    if kinds and not harmony:
        raise ToolError("화음을 치는 트랙(패드 · 건반)이 없어 구간마다 코드를 바꿀 수 없어요. 먼저 arrange로 반주를 깐 다음 다시 불러 주세요.", code="no_harmony")
    tune = max((t for t in pitched if t.id in tunes), key=lambda t: median(n.pitch for n in t.notes), default=None)
    basses = [t for t in pitched if t.id not in tunes and role_of(t) == "bass"]
    drums = [t for t in ref.tracks if t.is_drum and t.notes]
    key = song_chords(ref).key
    style = args.style or auto_style(ref)
    said = {"pre": args.pre_progression, "chorus": args.chorus_progression, "bridge": None}

    out, at, rows = verse, bars, []
    for kind in args.sections:
        if kind == "second":
            out, added, changed = _second(out, form, tune, style, args.version)
            rows.append({"kind": "second", "name": "2절", "bars": [at + 1, added[-1].end], "after_bar": at, "changed": changed,
                         "parts": [{"name": KIND_KO.get(p.kind, "벌스"), "bars": [p.start, p.end]} for p in added]})
            form += added
            at = added[-1].end
            continue
        if kind == "outro":
            chorus = next(p for p in reversed(form) if p.kind == "chorus")
            out = _outro(out, chorus, tune, at)
            rows.append({"kind": "outro", "name": KIND_KO[kind], "bars": [at + 1, at + BARS[kind]], "after_bar": at, "from": [chorus.end - BARS[kind] + 1, chorus.end]})
            form.append(SongPart(kind="outro", start=at + 1, end=at + BARS[kind]))
            at += BARS[kind]
            continue
        start, end = at * bpb, (at + BARS[kind]) * bpb
        chords = said[kind] or _chords(kind, key, _verse_roots(out, at), args.version, band.style if band else None)
        try:
            for c in chords:
                parse_chord(c)
        except ValueError as e:
            raise ToolError(f"모르는 코드 이름이에요: {e}. \"C · Am7 · F#m7b5\"처럼 적어 주세요.", code="unknown_chord") from None
        for t in (t for t in drums if t.id not in mine):
            out = _with(out, t.id, _drums(t, kind, ref_bars, start, BARS[kind], bpb, style))
        if tune:
            sung = _melody(out, next(t for t in out.tracks if t.id == tune.id), tune.notes, kind, start, end, chords, key, args)
            out = _with(out, tune.id, sung)
        if band:  # 뒤에 후렴이 오면 그 앞에서 멈췄다 들어간다
            following = "chorus" if kind == "bridge" or args.sections[args.sections.index(kind) + 1:][:1] == ["chorus"] else None
            plays = [FORM_KINDS.get(p.kind, "chorus") for p in form for _ in range(p.start, p.end + 1)]
            plays += [FORM_KINDS.get(kind, "chorus")] * BARS[kind] + ["chorus"] * (4 if following else 0)
            out = continue_band(out, plays, [*(c for c in _band_spans(project) if c.start < start), *place(chords, start, end, bpb)], start, end, GAIN["bass"][kind])
        for t in (t for t in basses if t.id not in mine):
            made, _ = bass_notes(out, start, end, "root", heard_program(t), args.version, chords, 1, args.style, key=key)
            out = _with(out, t.id, _settle(made, t.notes, GAIN["bass"][kind]))
        floor = max((n.pitch for t in basses for n in t.notes), default=0)
        for t in sorted((t for t in harmony if t.id not in mine), key=lambda t: role_of(t) != "pad"):
            out = _harmony(out, t, kind, start, end, chords, floor, len(harmony) > 1, args)
        top = max((n.pitch for n in next(t for t in out.tracks if t.id == tune.id).notes if start - PUSH <= n.start < end), default=None) if tune else None
        row = {"kind": kind, "name": KIND_KO[kind], "bars": [at + 1, at + BARS[kind]], "chords": chords, "top": top}
        form.append(SongPart(kind=kind, start=at + 1, end=at + BARS[kind]))
        at += BARS[kind]
        if kind == "bridge":  # 사람 곡은 브리지 뒤 후렴으로 돌아간다 (조 · 세기 모두 앞 후렴 그대로)
            out, last = _repeat(out, next(p for p in reversed(form) if p.kind == "chorus"), at)
            row.update(after_bar=row["bars"][0] - 1, last_chorus=[last.start, last.end])
            form.append(last)
            at = last.end
        rows.append(row)

    # 오디오 루프: 리듬 루프만 이어 틀고, 음이 있는 루프는 바뀐 코드와 어긋나니 벌스까지만
    rhythm = {s.id for s in current_library() if s.kind == "loop" and s.root is None}
    played = {t.id for t in [*drums, *basses, *harmony, *([tune] if tune else [])]}
    tracks, rested = [], []
    for t in out.tracks:
        if t.audio and t.audio.sample.id in rhythm and t.audio.end >= bars * bpb - 0.1:
            t = t.model_copy(update={"audio": t.audio.model_copy(update={"end": (at - ("outro" in args.sections)) * bpb})})  # 마지막 화음은 길게 울리게
        elif t.id not in played and (t.notes or t.audio) and not any(n.start >= bars * bpb for n in t.notes):
            rested.append(t.name)
        tracks.append(t)
    out = out.model_copy(update={"tracks": tracks, "form": form})

    fresh = out.model_copy(update={"tracks": [t.model_copy(update={"notes": [n for n in t.notes if n.start >= bars * bpb - 0.05]}) for t in out.tracks]})
    problems = review(fresh, played).problems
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
            lines.append(f"{span} {r['name']} {' – '.join(r['chords'])}" + (f" (멜로디 최고음 {name(r['top'])})" if r["top"] else ""))
            if r["kind"] == "bridge":
                lines.append(f"{r['last_chorus'][0]}~{r['last_chorus'][1]}마디 마지막 후렴 (앞 후렴 그대로). 브리지만 다른 버전은 sections [\"bridge\"] · after_bar {r['after_bar']}")
    as_verse = any(k in ("pre", "chorus") for k in kinds)
    summary = f"1~{bars}마디는 " + ("멜로디 · 코드는 그대로 두고 연주만 벌스답게 덜고" if thinner else "그대로 벌스로 두고" if as_verse else "그대로 두고") + (f"(멜로디 최고음 {name(low)})" if low and as_verse else "") + " 뒤에 이어 붙였어요: " + " → ".join(lines)
    if total > bars:
        summary += f" · 원래 {bars + 1}~{total}마디는 새 구간으로 바뀌었어요"
    if rested:
        summary += f" · 새 구간에서 안 나오는 트랙: {', '.join(rested)}"
    if args.version > 1:
        summary += f" · 버전 {args.version}"
    summary += f" · 점검에서 걸린 것: {' / '.join(problems)}" if problems else ""
    return ToolResult(
        project=out, changed_notes=sum(len(t.notes) for t in fresh.tracks), changed_settings=True, summary=summary,
        data={"after_bar": bars, "version": args.version, "key": key.name, "sections": rows,
              "next": "구간마다 다른 연주까지 이 밴드가 짰어요. read_rhythm · play_sections를 이어서 부르지 마 (사용자가 연주를 바꿔 달라고 했을 때만)." if band else
              "드럼 · 베이스 · 패드는 아직 모든 구간이 벌스와 같은 연주예요. read_rhythm으로 읽고 play_sections로 구간마다 짜 주세요."},
    )
