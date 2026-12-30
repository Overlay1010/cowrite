"""올린 트랙이 곡에서 무엇인지: 메인 루프(loop) · 노래 멜로디(tune) · 받쳐 주는 코드(chords).

"힙합이나 어떤 노래든 메인 루프같은게 있잖아?" · "올린 루프가 메인이 무조건 되는건아니야" (2026-12-24) → 곡마다 가린다.
사용자가 말했거나 LLM이 정하면 그대로(given), 없으면 여기서 음 모양으로 짐작하고 어떻게 봤는지 답에 알린다.
LLM이 정할 근거(되풀이 · 마디당 음 · 화음인지)도 여기서 재서 곡 정보에 넣는다.

올린 루프 나누기(layers): 루프 팩의 MIDI는 악기 넷다섯의 음이 한 트랙에 합쳐져 있다 (Cymatics에서 스템이 있는 205개 모두). 그대로 두면 피아노 하나가
베이스 · 화음 · 윗가락을 다 친다 — "악기구성이나 이런 퀄리티였어" (2026-12-26). 사람 루프 334개는 베이스 · 타악기 말고도 4겹(가운데값)이다.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import replace
from math import log10

from pydantic import BaseModel, ConfigDict, Field

from app.harmony import ChordSpan
from app.harmony.analyze import is_line, name_chord
from app.harmony.reharm import INTERVALS
from app.models.project import Note, Project, Track, Use
from app.models.sound import role_of
from app.tools.base import ToolError

USE_KO = {"loop": "메인 루프", "tune": "노래 멜로디", "chords": "받쳐 주는 코드"}
NAMES = ((r"vocal|vox|melod|보컬|노래|멜로디|허밍", "tune"), (r"loop|riff|hook|루프|리프", "loop"), (r"chord|pad|코드|화음|패드", "chords"))
SAME = 0.75  # 두 마디의 (16분 칸, 음)이 이만큼 겹치면 되풀이
SUNG = (55, 79, 19)  # 노래 멜로디로 볼 가운데 높이(부터 · 까지)와 가장 넓은 폭
BREATH = 1.5  # 박. 노래는 숨 쉬는 자리가 있다
LOW = 52  # 이 아래는 낮은 음 (sound.role_of의 베이스와 같게)
ONE_PLAYER = re.compile(r"piano|guitar|gtr|rhodes|organ|피아노|기타|건반|오르간", re.I)
LAYER_KO = {"top": "윗줄", "mid": "화음", "low": "낮은 음"}
BLOCK = 1.5  # 마디에 이만큼 이하로 누르기만 하는 화음은 받쳐 주는 코드


class TrackUse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    track_id: str
    use: Use = Field(description="loop = 메인 루프(곡의 얼굴이 되어 도는 리프 · 루프), tune = 노래 · 보컬 멜로디, chords = 받쳐 주는 코드")
    one_player: bool = Field(default=False, description="loop만. 한 사람이 한 악기로 친 연주(피아노 · 기타 곡)라 여러 악기로 나누면 안 되면 true")


def _apart(high: list[Note], low: list[Note]) -> float:
    """서로 다른 때에 치는 비율"""
    a, b = ({round(n.start * 4) for n in x} for x in (high, low))
    return 1 - len(a & b) / len(a | b)


def _full(notes: list[Note]) -> bool:
    return len(notes) >= 6 and len({n.pitch for n in notes}) >= 3


def _single(notes: list[Note]) -> float:
    """혼자 치는 음의 비율 (치는 횟수로 세면 드문드문 나오는 화음이 묻힌다)"""
    hits = Counter(round(n.start * 4) for n in notes)
    return sum(k == 1 for k in hits.values()) / len(notes)


def layers(track: Track) -> dict[str, list[Note]]:
    """여러 악기의 음이 합쳐진 루프를 윗가락(top) · 화음(mid) · 낮은 음(low)으로. 나눌 수 없으면 빈 dict.
    윗가락: 아래와 3반음 넘게 떨어져 거의 한 음씩, 다른 때에 치는 음들. 악기를 정해 둔 트랙과 이름이 한 악기인 트랙은 나누지 않는다."""
    if track.is_drum or track.program or track.program_set or track.sample or ONE_PLAYER.search(track.name):
        return {}
    pitches = sorted({n.pitch for n in track.notes})
    best = None
    for a, b in zip(pitches, pitches[1:]):
        high, below = [n for n in track.notes if n.pitch >= b], [n for n in track.notes if n.pitch < b]
        if b - a < 3 or not _full(high) or not _full(below) or _single(high) < .8 or (apart := _apart(high, below)) < .4:
            continue
        if best is None or apart + min(b - a, 12) / 12 > best[0]:
            best = apart + min(b - a, 12) / 12, high, below
    top, rest = best[1:] if best else ([], track.notes)
    low, mid = [n for n in rest if n.pitch < LOW], [n for n in rest if n.pitch >= LOW]
    if len(low) < 2 or not _full(mid):
        low, mid = [], rest
    out = {k: v for k, v in (("top", top), ("mid", mid), ("low", low)) if v}
    return out if len(out) > 1 else {}


def repeats(project: Project, track: Track) -> int | None:
    """몇 마디마다 되풀이하나 (1 · 2 · 4 · 8). 되풀이하지 않으면 None."""
    bpb = project.beats_per_bar
    bars: list[set] = [set() for _ in range(project.bar_count)]
    for n in track.notes:
        b = min(len(bars) - 1, int((n.start + 0.1) // bpb))
        bars[b].add((round((n.start - b * bpb) * 4), n.pitch))
    for period in (1, 2, 4, 8):
        pairs = [(a, b) for a, b in zip(bars, bars[period:]) if a or b]
        if pairs and sum(2 * len(a & b) / (len(a) + len(b)) >= SAME for a, b in pairs) >= SAME * len(pairs):
            return period
    return None


def strokes(project: Project, track: Track) -> float:
    """마디마다 치는 횟수 (같이 누른 음은 한 번)"""
    return len({round(n.start * 4) for n in track.notes}) / max(1, project.bar_count)


def guess_use(project: Project, track: Track) -> Use:
    for pattern, use in NAMES:
        if re.search(pattern, track.name, re.I):
            return use  # type: ignore[return-value]
    if not is_line(track):
        return "chords" if strokes(project, track) <= BLOCK else "loop"
    # 이름을 가린 사람 곡(Lakh 1,200개 파일)에서 보컬 멜로디의 73%를 노래로 보지만 한 줄 반주도 54%를 노래로 본다 — 음 모양만으로는
    # 못 가른다. 그래서 shape가 "확실하지 않음"이라고 알리고, LLM이 부탁한 말을 보고 정한다
    pitches, starts = sorted(n.pitch for n in track.notes), sorted(n.start for n in track.notes)
    sung = SUNG[0] <= pitches[len(pitches) // 2] <= SUNG[1] and pitches[-1] - pitches[0] <= SUNG[2]
    breath = any(b - a >= BREATH for a, b in zip(starts, starts[1:]))
    return "tune" if sung and breath and (repeats(project, track) or 9) > 2 else "loop"


def candidates(project: Project) -> list[Track]:
    """무엇인지 아직 안 정한 트랙: 드럼 · 베이스 · 앱이 깐 밴드 말고."""
    band = set(project.band.tracks.values()) if project.band else set()
    return [t for t in project.tracks if not t.is_drum and t.notes and t.use is None and t.id not in band and role_of(t) != "bass"]


def shape(project: Project, track: Track) -> str:
    """LLM이 보고 정할 근거 한 줄"""
    if track.use:
        return f"정한 것: {USE_KO[track.use]}"
    period = repeats(project, track)
    kind = "한 줄" if is_line(track) else "화음이 섞임"
    turn = f"{period}마디마다 되풀이" if period else "되풀이 없음"
    sure = "" if not is_line(track) or any(re.search(p, track.name, re.I) for p, _ in NAMES) else " (한 줄이라 확실하지 않음)"
    parts = layers(track)
    kind += f"({' · '.join(LAYER_KO[k] for k in parts)}이 한 트랙에 합쳐져 있음)" if parts else ""
    return f"{kind}, 마디에 {strokes(project, track):.0f}번 침, {turn} → 짐작: {USE_KO[guess_use(project, track)]}{sure}"


def settle(project: Project, given: list[TrackUse] | None, guess: bool) -> tuple[Project, list[str]]:
    """트랙에 쓰임을 적는다: 말한 것(given) 먼저, guess면 남은 것도 짐작해서. (곡, 이번에 정한 것의 말)"""
    known = {t.id: t for t in project.tracks}
    use: dict[str, Use] = {}
    for g in given or []:
        if g.track_id not in known or known[g.track_id].is_drum:
            raise ToolError(f"given의 {g.track_id}는 음이 있는 트랙이 아니에요. 트랙 id를 확인해 주세요.", code="track_not_found")
        use[g.track_id] = g.use
    if guess:
        use |= {t.id: guess_use(project, t) for t in candidates(project) if t.id not in use}
    fresh = {i: u for i, u in use.items() if known[i].use != u}
    out = project.model_copy(update={"tracks": [t.model_copy(update={"use": use[t.id]}) if t.id in use else t for t in project.tracks]})
    return out, [f"'{known[i].name}' 트랙은 {USE_KO[u]}로 봤어요" for i, u in fresh.items()]


def pushed(chords: list[ChordSpan], notes: list[Note]) -> list[ChordSpan]:
    """루프가 다음 코드를 한 박 안쪽으로 먼저 치고 넘어가는 자리에서는 코드도 거기서 바뀐다. 마디선에서 바뀐다고 보면 루프는 이미 Eb인데
    밴드는 D에 머물러 반음으로 부딪혔다 (Cymatics Astroworld: 8마디에 808 17박 · 패드 24박)."""
    out = [replace(c) for c in chords]
    for a, b in zip(out, out[1:]):
        if a.root is None or b.root is None or a.root == b.root or abs(a.end - b.start) > 1e-6:
            continue
        tones = lambda c: {(c.root + i) % 12 for i in INTERVALS.get(c.quality, (0, 4, 7))}  # noqa: E731
        held = [n for n in notes if b.start - 1.05 <= n.start <= b.start - .2 and n.start + n.duration >= b.start + .5]
        new = [n for n in held if n.pitch % 12 in tones(b) - tones(a)]
        if new and all(n.pitch % 12 in tones(b) for n in held) and min(n.start for n in new) > a.start + .5:
            a.end = b.start = round(min(n.start for n in new) * 4) / 4
    fine: list[ChordSpan] = []
    split = False
    for c in out:
        first, *more = _passing(c, notes)
        if split and first.root == fine[-1].root:  # 지나간 다음 코드를 미리 친 것이면 그 코드가 거기서 시작한다
            first = replace(first, start=fine.pop().start)
        fine += [first, *more]
        split = bool(more)
    return fine


def _passing(c: ChordSpan, notes: list[Note]) -> list[ChordSpan]:
    """한 코드로 읽은 마디 안에서 루프의 왼손이 근음과 먼 음으로 옮겨 다른 화음을 한 박 가까이 울리면 그 코드를 끼운다. 왼손이 A → G# → C#로
    가는데 마디를 통째로 A로 읽어 808이 A에 머물렀다 (Cymatics Move Over: 64마디에 25박)."""
    if c.root is None:
        return [c]
    near = {(c.root + i) % 12 for i in (0, *INTERVALS.get(c.quality, (0, 4, 7))) if i not in (2, 5, 9, 11)}  # 7 · 9 · 11음도 왼손이 치면 다른 화음일 때가 많다 (F#m11 안의 G#m)
    lows = sorted((n for n in notes if n.pitch < LOW and c.start - .05 <= n.start < c.end - .05), key=lambda n: (round(n.start * 4), n.pitch))
    steps = [n for i, n in enumerate(lows) if not i or round(n.start * 4) > round(lows[i - 1].start * 4)]  # 칠 때마다 가장 낮은 음
    out, at = [], c.start
    for i, n in enumerate(steps):
        a, z = round(n.start * 4) / 4, min(c.end, n.start + n.duration, steps[i + 1].start if i + 1 < len(steps) else c.end)
        z = round(z * 4) / 4
        after = bool(out) and abs(a - at) < .05  # 지나가는 코드 바로 다음
        if not after and (a < at + .5 or n.pitch % 12 in near) or z - a < .75:
            continue
        w = [0.0] * 12
        for m in notes:
            w[m.pitch % 12] += max(0.0, min(z, m.start + m.duration) - max(a, m.start))
        root, name, quality, _ = name_chord(w, n.pitch % 12, "b" in c.name)
        if root is None or root == c.root or sum(x > .2 for x in w) < 3 or quality not in INTERVALS:
            continue
        out += [*([] if after else [replace(c, start=at, end=a)]), replace(c, start=a, end=z, root=root, bass=root, name=name.split("/")[0], quality=quality)]
        at = z
    return [*out, *([replace(c, start=at)] if at < c.end - .05 else [])]


def level(track: Track) -> int:
    """화음이 섞인 루프의 볼륨: 겹쳐 울리는 음 수만큼 낮춘다 (노래보다 2dB쯤 크게). 여섯 음을 겹친 루프가 드럼보다 3dB, 노래 자리보다 7dB 컸다.
    볼륨을 바꾼 트랙(100이 아님)은 그대로."""
    edges = sorted({x for n in track.notes for x in (n.start, n.start + n.duration)})
    heard = sum(b - a for a, b in zip(edges, edges[1:]) if any(n.start < b - 1e-6 and n.start + n.duration > a + 1e-6 for n in track.notes))
    voices = sum(n.duration for n in track.notes) / heard if heard else 1.0
    return track.volume if track.volume != 100 else min(100, round(100 * 10 ** ((2 - 10 * log10(max(1.0, voices))) / 40)))


def leading(project: Project) -> list[Note]:
    """코드를 이끄는 트랙(메인 루프 · 받쳐 주는 코드)의 음"""
    return [n for t in project.tracks if t.use in ("loop", "chords") and not (project.band and t.id in project.band.tracks.values()) for n in t.notes]


__all__ = ["LAYER_KO", "TrackUse", "USE_KO", "candidates", "guess_use", "layers", "leading", "level", "pushed", "repeats", "settle", "shape", "strokes"]
