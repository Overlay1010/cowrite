"""구간마다 연주가 자라게: 말이 없어도 편곡이 앞은 단순하게 · 뒤는 꽉 차게, 파트마다 다른 때에 조금씩.

처음엔 앞 8마디에서 패드를 쉬고 하이햇만 덜었다 → "너무 들어왔다 나갔다가 일정한거아니야?? 그냥 패드 넣고 빼고 같은데" (2026-12-20).
재 보니 패드 세기가 한 값이고 킥 · 스네어는 4마디 전과 100% 같았다 (사람 곡 572곡은 패드 세기 차 4.7, 킥 · 스네어 76%).
- 단계 0~3을 4마디마다 정한다 (levels). 패드는 한 번 들어오면 빠지지 않고, 곡 끝까지 단계가 오른다
- 패드: 0 쉼 → 1 두 음 여리게 → 2 세 음 → 3 다 세게. 베이스: 0에서만 마디에 두 번으로. 하이햇: 2부터 다 친다.
  킥: 3에서 한 마디 걸러 하나 더. 스네어: 꽉 차는 구간 바로 앞에만 짧은 필인 (늘 넣으면 "무조건적으로 필인을 넣으면 안 된다")
- 짧은 곡(32마디 아래)은 넣고 빼지 않는다: 패드가 처음부터 여리게 나와 조금씩 커지기만 하고, 드럼 · 베이스는 그대로
  ("너무 짧은곡에서 빼고 넣고가있으면 안돼", 2026-12-21)
- 다시 깔지 않고 깔린 음을 고친다 — 하이햇만 다시 깔면 다른 드러머 연주가 섞여 킥 · 스네어와 어긋났다
"""

from __future__ import annotations

from app.arrange.sections import read_structure
from app.models.project import Note, Project

STEP = 4  # 마디. 단계가 바뀔 수 있는 자리
BLOCK = 8
SHORTEST = 16  # 마디. 이보다 짧은 곡은 루프로 보고 그대로 둔다
LONG = 32  # 마디. 이보다 짧으면 악기를 넣고 빼지 않는다
KICKS, SNARES, HATS = (35, 36), (38, 39, 40), (42, 44)
TOMS = (41, 43, 45, 47, 48, 50)
NEAR = 0.17  # 박. 8분음표 자리에서 이만큼 안이면 그 자리로 친 것 (스윙으로 늦춘 뒷 8분까지)
PICKUP = 0.5  # 박. 바로 앞에서 당겨 친 음은 다음 구간의 것
PAD = {1: (2, 0.78), 2: (1, 0.94), 3: (0, 1.1)}  # 단계 → (화음에서 몇 음을 덜지, 세기)
EXTRA_KICKS = (2.5, 1.5, 3.5)  # 마디 안 박. 비어 있는 첫 자리에 하나
FILL = ((3.0, 0.65), (3.5, 0.55), (3.75, 0.75))  # 마디 안 박, 스네어 평소 세기의 몇 배


def levels(song: Project, bars: int) -> list[int]:
    """마디마다 단계 0~3. 짧은 곡은 빈 목록. song은 편곡을 깔기 전의 곡"""
    if bars < SHORTEST:
        return []
    sections = read_structure(song, bars, None).sections
    if any(s.label == "chorus" for s in sections):  # 곡이 이미 나뉘어 있으면 후렴만 꽉
        full = [any(s.start <= b <= s.end and s.label == "chorus" for s in sections) for b in range(1, bars + 1)]
    else:  # 8마디씩 단순 · 꽉, 마지막 묶음은 늘 꽉
        full = [b // BLOCK % 2 == 1 or b // BLOCK == (bars - 1) // BLOCK for b in range(bars)]
    first = full.index(True)
    out = []
    for b in range(bars):
        if b < first:
            out.append(0 if b < min(STEP, first) else 1)
        elif b < first + STEP:
            out.append(2 if full[b] else 1)
        else:
            out.append(3 if full[b] else 1)
    return out if bars >= LONG else [max(1, x) for x in out]


def develop(project: Project, level: list[int], pads: set[str], drums: set[str], bass: set[str]) -> Project:
    """단계에 맞게 pads · drums · bass 트랙의 음을 고친다"""
    bpb = project.beats_per_bar
    hits = [n for t in project.tracks if t.id in drums for n in t.notes]
    # 들어가기 바로 앞 마디. 드럼에 탐 필인이 이미 있으면 필인을 또 넣지 않는다
    before = {b for b in range(len(level) - 1) if level[b] < 2 <= level[b + 1]}
    if bpb != 4 or any(n.pitch in TOMS for n in hits):
        before = set()

    def at(beat: float) -> int:
        return level[max(0, min(len(level) - 1, int(beat // bpb)))]

    tracks = []
    for t in project.tracks:
        notes = t.notes
        if t.id in pads:
            notes = _pad(notes, level, bpb, at)
        if t.id in bass:
            notes = _simple(notes, bpb, at)
        if t.id in drums:
            notes = [n for n in notes if n.pitch not in HATS or at(n.start) >= 2 or abs(n.start * 2 - round(n.start * 2)) / 2 <= NEAR]
            notes = _drums(notes, level, before, bpb)
        tracks.append(t if notes is t.notes else t.model_copy(update={"notes": sorted(notes, key=lambda n: (n.start, n.pitch))}))
    return project.model_copy(update={"tracks": tracks})


def _groups(notes: list[Note]) -> list[list[Note]]:
    out: list[list[Note]] = []
    for n in sorted(notes, key=lambda n: n.start):
        if out and n.start - out[-1][0].start < 0.06:
            out[-1].append(n)
        else:
            out.append([n])
    return out


def _pad(notes: list[Note], level: list[int], bpb: float, at) -> list[Note]:  # noqa: ANN001
    enter = next((b for b, x in enumerate(level) if x), len(level)) * bpb
    late = []
    for n in notes:
        if n.start < enter - PICKUP:  # 쉬는 구간에서 눌러 들어오는 자리까지 이어지는 화음은 들어올 때 친다
            rest = n.start + n.duration - enter
            if rest < 1:
                continue
            n = n.model_copy(update={"start": enter, "duration": round(rest, 4)})
        late.append(n)
    out = []
    for g in _groups(late):
        less, gain = PAD[at(g[0].start + PICKUP) or 1]
        out += [n.model_copy(update={"velocity": max(1, min(127, round(n.velocity * gain)))})
                for n in sorted(g, key=lambda n: n.pitch)[:max(1, len(g) - less)]]
    return out


def _simple(notes: list[Note], bpb: float, at) -> list[Note]:  # noqa: ANN001
    """0단계 마디의 베이스는 첫 음과 가운데 뒤의 첫 음만, 다음 음까지 이어서. 다음 마디 첫 박을 당겨 친 음은 남긴다"""
    out = [n for n in notes if at(n.start) > 0]
    quiet: dict[int, list[Note]] = {}
    for n in sorted((n for n in notes if at(n.start) == 0), key=lambda n: n.start):
        quiet.setdefault(int(n.start // bpb), []).append(n)
    for bar, g in quiet.items():
        end = (bar + 1) * bpb
        early = [n for n in g[1:] if n.start >= end - PICKUP and not any(abs(m.start - end) < 0.3 for m in notes)]
        keep = [g[0], *([n for n in g[1:] if n.start - bar * bpb >= bpb / 2 and n not in early][:1]), *early[-1:]]
        ends = [n.start for n in keep[1:]] + [end]
        out += [n.model_copy(update={"duration": round(max(n.duration, min(e - n.start - 0.1, bpb / 2)), 4)}) for n, e in zip(keep, ends)]
    return out


def _drums(notes: list[Note], level: list[int], before: set[int], bpb: float) -> list[Note]:
    out = [n for n in notes if not (n.pitch in KICKS and int(n.start // bpb) in before and n.start % bpb >= 3 - NEAR)]
    kicks = [n for n in out if n.pitch in KICKS]
    snares = [n for n in out if n.pitch in SNARES]
    if kicks and bpb == 4:
        loud = max(n.velocity for n in kicks)
        for b in (b for b, x in enumerate(level) if x == 3 and b % 2):
            near = [n.start - b * bpb for n in [*kicks, *snares]]
            spot = next((s for s in EXTRA_KICKS if all(abs(s - x) >= 0.4 for x in near)), None)
            if spot is not None:
                out.append(kicks[0].model_copy(update={"start": b * bpb + spot, "velocity": round(loud * 0.72)}))
    if snares:
        usual = sorted(n.velocity for n in snares)[len(snares) // 2]
        for b in before:
            out += [snares[0].model_copy(update={"start": b * bpb + s, "velocity": max(1, round(usual * v))})
                    for s, v in FILL if all(abs(n.start - b * bpb - s) >= 0.15 for n in snares)]
    return out


def spans(bars: set[int]) -> str:
    """{1..8, 17..24} → "1~8 · 17~24마디" """
    out: list[list[int]] = []
    for b in sorted(bars):
        if out and b == out[-1][1] + 1:
            out[-1][1] = b
        else:
            out.append([b, b])
    return " · ".join(f"{a}~{b}" if a != b else str(a) for a, b in out) + "마디"
