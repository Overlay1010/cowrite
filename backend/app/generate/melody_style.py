"""멜로디를 장르 리듬으로 (restyle_melody). 음 높이 · 순서는 그대로, 그 장르 반주가 당겨 치는 자리로 멜로디 음을 반 박 당긴다.

정박 4분음표 멜로디(작은 별 · 징글벨 · 환희의 송가)에 장르만 바꿔 반주를 깔면 반주가 다 1 · 3박이 됐다 — 정박 멜로디엔
센박을 같이 치게 해서(2026-12-06). "멜로디도 장르대로 바꿔서 해봐, 지금 멜로디가 너무 똑같아서 그런 거 아니야?" (2026-12-07).
반주 리듬(GENRE_COMP 첫 리듬)이 박 바로 앞 반 박을 치고 그 박은 안 치면(팝 3-3-2의 2.5 · 3.5박, 로파이의 마디 끝 3.5박 …)
멜로디도 그 박의 음을 반 박 앞으로 — 반주와 같은 자리에서 당기니 따로 놀지 않고, 장르마다 멜로디 리듬이 달라진다.
"""

from __future__ import annotations

from app.generate.chords import GENRE_COMP, ON_BEAT, comp_feel
from app.models.project import Note, Project

# 당겨 치는 리듬이 있는 장르. 록(8분 고르게) · 하우스(뒷박마다)는 모든 박을 당기게 돼서 뺀다
RESTYLE = {"pop", "lofi", "trap", "boombap", "soul", "funk", "jazz", "latin"}
PUSH = 0.5  # 박. 이만큼 당긴다
SHORTEST = 0.25  # 박. 앞 음을 줄여도 이만큼은 남긴다 (못 남기면 그 음은 안 당긴다)


def pushed_spots(project: Project, genre: str) -> set[float]:
    """두 마디 안에서 멜로디를 당길 박 (그 박 바로 앞 반 박을 반주가 치고, 그 박은 안 치는 자리). 이 곡의 반주 리듬에 없으면 장르의 첫 리듬에서."""
    cycle = 2 * project.beats_per_bar

    def spots(rhythm: tuple[tuple[float, float], ...]) -> set[float]:
        hits = {round(o % cycle, 4) for o, _ in rhythm}
        return {float(b) for b in range(int(cycle)) if round((b - PUSH) % cycle, 4) in hits and float(b) not in hits}
    return spots(comp_feel(project, genre)) or spots(GENRE_COMP[genre][0])


def restyle(project: Project, notes: list[Note], genre: str) -> tuple[list[Note], int]:
    """notes(한 트랙, 고른 범위)를 genre 리듬으로. 박 위 음 중 pushed_spots 박의 음을 반 박 당기고(끝은 그대로 — 길어진다),
    그 사이에 다른 음이 있으면 건너뛴다. 당긴 자리에 걸치는 앞 음은 거기서 끊는다. (새 음들, 당긴 음 수)."""
    spots, cycle = pushed_spots(project, genre), 2 * project.beats_per_bar
    out = sorted((n.model_copy() for n in notes), key=lambda n: (n.start, n.pitch))
    onsets = sorted({n.start for n in out})
    moved = 0
    for t in onsets:
        beat = round(t)
        to = beat - PUSH
        if abs(t - beat) >= ON_BEAT or float(beat % cycle) not in spots or to < 0:
            continue
        if any(to - 1e-6 <= o < t - 1e-6 for o in onsets):  # 그 반 박 안에 다른 음이 있으면 (이미 당긴 리듬)
            continue
        before = [n for n in out if n.start < to - 1e-6 and n.start + n.duration > to + 1e-6]
        if any(to - n.start < SHORTEST for n in before):
            continue
        for n in before:
            n.duration = round(to - n.start, 4)
        for n in out:
            if abs(n.start - t) < 1e-6:
                n.duration, n.start = round(n.duration + (t - to), 4), round(to, 4)
                moved += 1
    return sorted(out, key=lambda n: (n.start, n.pitch)), moved
