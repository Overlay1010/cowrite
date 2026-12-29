"""샘플팩의 멜로디 미디 → 메인 루프로 쓸 네 마디 멜로디 한 줄.

"가 다가 좋네"([듣기119]) · "알앤비랑 트랩은 좋다"([듣기125])는 샘플팩 미디에 든, 사람이 지은 멜로디였다 (2026-12-29).
미디에는 화음 · 베이스까지 한 트랙에 섞여 있는 일이 많아 윗줄만 뽑는다. 화음만 있거나 드럼이면 None.
"""

from __future__ import annotations

import re

from app.harmony.harmonize import song_chords
from app.midi_io.convert import midi_bytes_to_project
from app.midi_io.transcribe import bpm_from_name
from app.models.phrase import CELLS, Phrase

FLOOR = 60  # 이 아래는 화음 · 베이스로 본다
EMPTY = 20  # 칸. 이보다 오래 비면
MOVING = .5  # 앞 음과 다른 음으로 가는 비율이 이보다 낮으면
LOW = 57  # 왼손
FULL = 2.5  # 멜로디 밑에서 평균 이만큼은 울려야 두 손 연주로 본다
PADDED = 3.0  # 박. 다른 음과 같이 치면서 이보다 길게 누르는 음은 화음
PITCH = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def _key_in_name(name: str) -> tuple[int, str] | None:
    """'… - 140 BPM D# Min' → (3, minor)"""
    m = re.search(r"\b([A-G])([#b]?) ?(Maj|Min)", name, re.I)
    return ((PITCH[m[1].upper()] + {"#": 1, "b": -1}.get(m[2], 0)) % 12, "major" if m[3].lower() == "maj" else "minor") if m else None


def _under(notes: list, line: list[tuple[int, int, int]], chords: list, size: int) -> list[tuple[int, int, int, int]]:
    """멜로디를 뺀 나머지: 두 손으로 친 미디의 화음 · 왼손. 마디마다 왼손과 화음이 있지 않으면 빈 목록 (그런 것을 옮기니 피아노가 비었다)"""
    out, tops = {}, {(c, p) for c, _, p in line}
    for n in notes:
        cell = round(n.start * 4)
        root = next((c.root for c in chords if c.root is not None and c.start - .05 <= n.start + .06 < c.end), None)
        if cell < size and (cell, n.pitch) not in tops and root is not None:
            out[cell, n.pitch] = (cell, max(1, min(round(n.duration * 4), size - cell)), n.pitch, root)
    bars, low = size // 16, [c // 16 for c, p in out if p < LOW]
    drummed = sum((c + 1, p) in out for c, p in out)  # 한 음을 16분으로 두드리는 것은 피아노가 아니다
    over = sum(any(at <= c < at + held and p > tune for at, held, tune in line) for c, p in out)  # 멜로디 위에 얹힌 화음은 멜로디를 덮는다
    if max(drummed, over) > len(out) / 8:
        return []
    return sorted(out.values()) if len(set(low)) >= bars * .75 and len(out) - len(low) >= bars * 2 and sum(held for _, held, *_ in out.values()) >= FULL * size else []


def phrase_of(data: bytes, name: str) -> Phrase | None:
    """MidiParseError는 그대로 올려 보낸다"""
    project = midi_bytes_to_project(data, name)
    notes = [n for t in project.tracks if not t.is_drum for n in t.notes if n.start < CELLS / 4 - .1]
    if not notes or project.time_signature != (4, 4):
        return None
    at: dict[int, list] = {}
    for n in notes:
        at.setdefault(round(n.start * 4), []).append(n)
    line, alone = [], 0
    for cell in sorted(at):
        if tops := [n for n in at[cell] if n.pitch >= FLOOR and (n.duration <= PADDED or all(m.duration > PADDED or m.pitch < FLOOR for m in at[cell]))]:
            line.append((cell, max(tops, key=lambda n: n.pitch)))
            alone += len(at[cell]) <= 2
    if not line:
        return None
    high = sorted(n.pitch for _, n in line)[int(len(line) * .8)]
    line = [(c, n) for c, n in line if n.pitch >= high - 12]  # 멜로디 사이에 치는 반주의 낮은 음
    size = CELLS if any(c >= CELLS // 2 for c, _ in line) else CELLS // 2  # 두 마디짜리는 두 번
    if len({n.pitch for _, n in line}) < 3 or alone < len(line) / 2 or not 1.5 <= len(line) / (size / 16) <= 8:
        return None
    starts, pitches = [c for c, _ in line], [n.pitch for _, n in line]
    if max(b - a for a, b in zip(starts, [*starts[1:], starts[0] + size])) > EMPTY or sum(a != b for a, b in zip(pitches, pitches[1:])) < MOVING * (len(line) - 1):
        return None  # 몇 음 치고 두 마디를 비우거나 한 음만 두드리는 것은 메인 루프가 못 된다
    ends = [*starts[1:], size]
    once = [(c, max(1, min(round(n.duration * 4), end - c)), n.pitch) for (c, n), end in zip(line, ends)]
    out = [(c + again, held, p) for again in range(0, CELLS, size) for c, held, p in once]
    found = song_chords(project)
    tonic, mode = _key_in_name(name) or (found.key.tonic, found.key.mode)
    under = _under(notes, once, found.chords, size)
    return Phrase(tempo=bpm_from_name(name), tonic=tonic, mode=mode, notes=out, under=[(c + again, *rest) for again in range(0, CELLS, size) for c, *rest in under])


__all__ = ["Phrase", "phrase_of"]
