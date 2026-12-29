"""구간마다 연주 짜기: read_rhythm으로 멜로디 · 코드 · 지금 리듬을 읽고, play_sections로 킥 · 스네어 · 하이햇 · 베이스 리듬을 LLM이 직접 적는다.

add_sections는 벌스 연주를 그대로 이어 써서 60마디 내내 패드가 울리고 킥 · 베이스가 똑같았다 — "베이스도 너무 일정하게 치는거같아
송폼상관없이" · "패드가 너무 처음부터 계속 나온다 그리고 드럼도 킥도 너무 일정한거같아" (2026-12-23). 처음엔 연주 모양 4가지 중에 고르게
했다가 "계속 똑같이 채울수도있는거잖아"를 듣고 바꿨다 — 고르기로는 곡이 달라도 같은 리듬이 나온다.
리듬은 LLM이, 음 높이 · 부딪힘 · 세기는 코드가 맡는다. 리듬은 16분음표 한 칸이 글자 하나인 마디 문자열.
사람 곡(Lakh): 벌스와 후렴의 대표 리듬이 같은 곡은 베이스 37% · 킥 52%, 마디당 음 수는 거의 같다. 패드가 거의 없는 곡은 벌스 43% · 후렴 16%.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from itertools import product
from statistics import mean, median
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.arrange.review import review
from app.generate.bass import ROOT_LOW, _approach, _bass_pc, _root_pitch, _rubs
from app.generate.check import SCALES
from app.generate.chords import chord_notes
from app.harmony import ChordSpan, analyze
from app.harmony.analyze import melody_ids
from app.harmony.reharm import INTERVALS
from app.models.project import Note, Project, SongPart, Track
from app.models.sound import heard_program, role_of
from app.tools.base import Bar, ToolError, ToolResult

KO = {"intro": "인트로", "verse": "벌스", "pre": "프리코러스", "chorus": "후렴", "bridge": "브리지", "outro": "아웃트로"}
PART_KO = {"kick": "킥", "snare": "스네어", "hats": "하이햇", "bass": "베이스", "pad": "패드", "keys": "건반"}
KICKS, SNARES, CLOSED, OPEN_HAT = (35, 36), (37, 38, 39, 40), (42, 44), 46
LANES = {"kick": KICKS, "snare": SNARES, "hats": (*CLOSED, OPEN_HAT)}
GHOST = 0.5  # 그 소리의 가장 센 음의 이만큼 아래면 여린 장식음 (o도 이만큼 여리게)
PAD_LEVEL = {1: 0.6, 2: 0.8, 3: 1.0}  # 패드 세기 단계 (가장 찬 구간 대비)
KEYS_AT = {"low": 57, "mid": 62, "high": 67}  # 건반 화음 가운데 높이 (MIDI)
KEYS_LIFT = {"pre": 1, "chorus": 3, "bridge": 2, "outro": 1}  # 후렴에서 조금 높게
KEYS_REACH = 10  # 반음. 가운데에서 이만큼 안쪽의 자리바꿈만
PUSH = 0.55  # 박. 다음 코드를 이만큼 앞당겨 친 화음은 다음 코드로 본다

DrumBar = Annotated[str, StringConstraints(pattern=r"^[xo.]+$")]
HatBar = Annotated[str, StringConstraints(pattern=r"^[xo+.]+$")]
BassBar = Annotated[str, StringConstraints(pattern=r"^[x5>.\-]+$")]


class ReadRhythmArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bars: tuple[Bar, Bar] | None = Field(default=None, description="[시작, 끝] 마디. 구간이 적혀 있지 않은 곡에서만. 없으면 구간 모두")


class SectionPlay(BaseModel):
    model_config = ConfigDict(extra="forbid")

    section: Literal["verse", "pre", "chorus", "bridge", "outro"] | None = Field(default=None, description="구간 이름. nth가 없으면 그 이름의 구간 모두")
    nth: int | None = Field(default=None, ge=1, le=9, description="몇 번째 그 구간인지 (2절 벌스 = verse · 2)")
    bars: tuple[Bar, Bar] | None = Field(default=None, description="[시작, 끝] 마디. section 대신 — 구간이 없는 곡이거나 마디로 말했을 때만")
    kick: list[DrumBar] | None = Field(default=None, min_length=1, max_length=8, description="킥. 마디 하나가 문자열 하나, 구간 끝까지 되풀이. x 세게 · o 여리게 · . 쉼")
    snare: list[DrumBar] | None = Field(default=None, min_length=1, max_length=8, description="스네어 · 클랩. 적는 법은 kick과 같음")
    hats: list[HatBar] | None = Field(default=None, min_length=1, max_length=8, description="하이햇. x 세게 · o 여리게 · + 오픈햇 · . 쉼")
    bass: list[BassBar] | None = Field(
        default=None, min_length=1, max_length=8, description="베이스. x 근음 · 5 = 5음 · > 다음 코드로 이어 주는 음 · - 앞 음을 계속 누름 · . 쉼 (음 높이는 코드에 맞춰 알아서)",
    )
    pad: list[Annotated[int, Field(ge=0, le=3)]] | None = Field(
        default=None, min_length=1, max_length=8, description="패드. 마디마다 0 쉼 · 1 여리게 두 음 · 2 보통 · 3 꽉. 마디가 남으면 마지막 값 그대로",
    )
    keys: Literal["low", "mid", "high"] | None = Field(default=None, description="건반 화음 높이 (코드는 그대로 자리바꿈만). mid = 베이스와 멜로디 사이")

    @model_validator(mode="after")
    def _one_place(self) -> "SectionPlay":
        if (self.section is None) == (self.bars is None):
            raise ValueError("section과 bars 중 하나만 넣어 주세요.")
        if self.bars and self.bars[0] > self.bars[1]:
            raise ValueError("bars는 [시작, 끝] 순서여야 해요.")
        if not any(getattr(self, p) for p in PART_KO):
            raise ValueError("kick · snare · hats · bass · pad · keys 중 하나는 있어야 해요.")
        return self


class PlaySectionsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plays: list[SectionPlay] = Field(min_length=1, max_length=12, description="구간마다 하나. 바꾸지 않을 파트는 비워 둬")


def _swap(project: Project, track_id: str, start: float, end: float, notes: list[Note]) -> Project:
    """트랙의 [start, end) 박을 notes로 바꾼다."""
    def one(t: Track) -> Track:
        if t.id != track_id:
            return t
        rest = [n for n in t.notes if not start - 0.05 <= n.start < end - 0.05]
        return t.model_copy(update={"notes": sorted([*rest, *notes], key=lambda n: (n.start, n.pitch))})
    return project.model_copy(update={"tracks": [one(t) for t in project.tracks]})


def _inside(notes: list[Note], start: float, end: float) -> list[Note]:
    return [n for n in notes if start - 0.05 <= n.start < end - 0.05]


def _within(track: Track, start: float, end: float) -> list[Note]:
    return _inside(track.notes, start, end)


def _chord_at(chords: list[ChordSpan], beat: float) -> ChordSpan | None:
    return next((c for c in chords if c.start - 1e-6 <= beat < c.end - 1e-6 and c.root is not None), None)


def _steps(project: Project) -> int:
    return round(project.beats_per_bar * 4)


def _grid(notes: list[Note], bar: int, steps: int, loud: int = 0) -> str:
    """한 마디에 치는 자리를 16분음표 칸으로. loud(가장 센 음)를 주면 드럼처럼 여린 음 o · 오픈햇 +도 구별한다."""
    row = ["."] * steps
    for n in notes:
        i = round((n.start - bar * steps / 4) * 4)
        if 0 <= i < steps and row[i] in ".o":
            row[i] = "+" if loud and n.pitch == OPEN_HAT else "o" if loud and n.velocity <= loud * GHOST else "x"
    return "".join(row)


def _parts(project: Project) -> tuple[set[str], dict[str, list[Track]], list[Track]]:
    tunes = melody_ids(project)
    role = {t.id: role_of(t) for t in project.tracks if t.notes and not t.is_drum and t.id not in tunes}
    group = {r: [t for t in project.tracks if role.get(t.id) == r] for r in ("pad", "keys", "pluck", "bass")}
    return tunes, group, [t for t in project.tracks if t.is_drum and t.notes]


def _plain(project: Project) -> Project:
    """코드 읽기용: 베이스는 마디 첫 음(과 3박에 바뀐 근음)만 길게 남긴다. 이어 주는 음 A를 C 코드에 섞어 C6로 읽었고,
    짧게 친 음을 그대로 두면 비는 자리에서 Em을 C로 읽어 다시 부를 때마다 코드가 달라졌다."""
    bpb, bass = project.beats_per_bar, {t.id for t in _parts(project)[1]["bass"]}

    def one(t: Track) -> Track:
        if t.id not in bass:
            return t
        keep: list[Note] = []
        for n in sorted(t.notes, key=lambda n: n.start):
            spot = (n.start + 0.05) % bpb
            if spot < 0.1 or abs(spot - 2.05) < 0.1 and keep and (n.pitch - keep[-1].pitch) % 12 not in (0, 7):
                keep.append(n)
        ends = [*(n.start for n in keep[1:]), float("inf")]
        return t.model_copy(update={"notes": [n.model_copy(update={"duration": min(bpb, e - n.start)}) for n, e in zip(keep, ends)] or t.notes})
    return project.model_copy(update={"tracks": [one(t) for t in project.tracks]})


def read_rhythm(project: Project, args: ReadRhythmArgs) -> ToolResult:
    steps, bpb = _steps(project), project.beats_per_bar
    tunes, group, drums = _parts(project)
    chords = (found := analyze(_plain(project))).chords
    form = [] if args.bars else project.song_form
    if not form:
        a, z = args.bars or (1, project.bar_count)
        if a > project.bar_count:
            raise ToolError(f"이 곡은 {project.bar_count}마디까지예요.", code="out_of_range")
        form = [SongPart(kind="verse", start=a, end=min(z, project.bar_count, a + 15))]  # 구간이 없는 긴 곡은 앞 16마디만
    lanes = {"melody": [n for t in project.tracks if t.id in tunes for n in t.notes], "chords": [n for r in ("keys", "pluck") for t in group[r] for n in t.notes],
             "bass": [n for t in group["bass"] for n in t.notes], "pad": [n for t in group["pad"] for n in t.notes],
             **{k: [n for t in drums for n in t.notes if n.pitch in v] for k, v in LANES.items()}}
    out, seen, count = [], {}, defaultdict(int)
    for p in form:
        count[p.kind] += 1
        row = {"section": p.kind, "nth": count[p.kind], "bars": [p.start, p.end]}
        body = {"chord_names": [next((c.name for c in chords if c.start - 1e-6 <= b * bpb + PUSH < c.end), "N.C.") for b in range(p.start - 1, p.end)]}
        for lane, notes in lanes.items():
            if notes and lane != "pad":
                loud = max(n.velocity for n in notes) if lane in LANES else 0
                body[lane] = [_grid(_inside(notes, b * bpb, (b + 1) * bpb), b, steps, loud) for b in range(p.start - 1, p.end)]
        if lanes["pad"]:
            body["pad_bars"] = sum(any(n.start < (b + 1) * bpb - 0.1 and n.start + n.duration > b * bpb + 0.1 for n in lanes["pad"]) for b in range(p.start - 1, p.end))
        if repr(body) in seen:
            row["same_as"] = seen[repr(body)]
        else:
            seen[repr(body)] = f"{p.kind} {count[p.kind]}"
            row.update(body)
        out.append(row)
    return ToolResult(summary=f"구간 {len(out)}개의 멜로디 · 코드 · 리듬을 읽었어요",
                      data={"steps_per_bar": steps, "beat_every": 4, "tempo": project.tempo, "key": found.key.name, "sections": out})


def _bass(song: Project, track: Track, chords: list[ChordSpan], scale: set[int], first: int, last: int, rhythm: list[str], loud: int) -> list[Note]:
    """[first, last] 마디(0부터) 베이스. 칠 자리와 길이는 rhythm대로, 높이는 코드에서 — 옥타브로 뛰는 음은 없다("너무 화려하다", 12-04)."""
    out: list[Note] = []
    bpb = song.beats_per_bar
    others = [n for t in song.tracks if not t.is_drum and t.id != track.id for n in t.notes]
    line = [(b * bpb + i / 4, ch) for b in range(first, last + 1) for i, ch in enumerate(rhythm[(b - first) % len(rhythm)])]
    root_now: int | None = None  # 지금 울리는 음이 선 코드의 근음
    ringing = False
    for at, ch in line:
        chord = _chord_at(chords, at)
        if ch == "." or chord is None:
            ringing = False
            continue
        if ch == "-":
            if ringing and _bass_pc(chord) == root_now:
                out[-1].duration = round(out[-1].duration + 0.25, 4)
                continue
            if not ringing:  # 쉬다가 나온 -는 쉼
                continue
            ch = "x"  # 누르는 동안 코드가 바뀌면 새 근음을 친다
        root = _root_pitch(_bass_pc(chord))
        pitch, rubs = root, _rubs(chord, others, at, at + 0.5)
        after = next((c for c in chords if c.root is not None and c.start > at + 1e-6 and _bass_pc(c) != _bass_pc(chord)), None)
        if ch == ">" and after is not None and after.start - at <= 1 + 1e-6:
            target = _root_pitch(_bass_pc(after))
            near = _approach(target, scale, above=root > target, avoid=root, rubs=rubs)
            pitch = near if near % 12 not in rubs and near >= ROOT_LOW else root
        elif ch == "5":
            fifth = root + next((i for i in INTERVALS.get(chord.quality, (0, 4, 7)) if i in (6, 7, 8)), 7)
            near = [p for p in (fifth, fifth - 12) if ROOT_LOW <= p <= ROOT_LOW + 12 and p % 12 not in rubs]
            pitch = min(near, key=lambda p: abs(p - (out[-1].pitch if out else root)), default=root)
        beat = at % bpb
        soft = 0 if beat in (0, 2) else 6 if beat % 1 == 0 else 10
        out.append(Note(pitch=pitch, start=round(at, 4), duration=0.25, velocity=max(1, loud - soft)))
        root_now, ringing = _bass_pc(chord), True
    return out


def _pad(song: Project, track: Track, first: int, last: int, levels: list[int], loud: int, stacked: bool) -> list[Note]:
    """곡의 코드로 다시 깐다 — 쉬게 했다가 되살릴 때 원래 음이 없어도 되게. 세기 단계가 바뀌는 마디에서 나눈다."""
    bpb = song.beats_per_bar
    level = [levels[min(b - first, len(levels) - 1)] for b in range(first, last + 1)]
    if not any(level):
        return []
    bare = _swap(_plain(song), track.id, first * bpb, (last + 1) * bpb, [])
    made, _ = chord_notes(bare, first * bpb, (last + 1) * bpb, "low" if stacked else None, heard_program(track), 1, "pad")
    chords: dict[float, list[Note]] = defaultdict(list)
    for n in made:
        chords[n.start].append(n)
    out = []
    for start, notes in chords.items():
        notes, end, at = sorted(notes, key=lambda n: n.pitch), start + notes[0].duration, start
        while at < end - 1e-6:
            b = int(at // bpb)
            stop = b + 1
            while stop * bpb < end - 1e-6 and level[stop - first] == level[b - first]:
                stop += 1
            upto, now = min(end, stop * bpb), level[b - first]
            for n in notes[-2:] if now == 1 else notes if now else []:
                out.append(n.model_copy(update={"start": round(at, 4), "duration": round(upto - at, 4), "velocity": max(1, round(loud * PAD_LEVEL[now]))}))
            at = upto
    return out


def _keys(track: Track, chords: list[ChordSpan], tune: list[Note], kind: str, start: float, end: float, how: str) -> list[Note]:
    """건반 화음을 자리바꿈으로 옮긴다 (치는 자리 · 세기 · 코드 톤은 그대로). 앞 화음에서 덜 움직이고 멜로디를 덜 가리는 모양으로.
    통째로 한 옥타브 올렸더니 "코드 톤이 저거밖에 없는것도아닌데 너무 올린거아니야?" (12-23)."""
    strokes: dict[float, list[Note]] = defaultdict(list)
    for n in sorted(_within(track, start, end), key=lambda n: n.start):
        key = next((s for s in strokes if abs(s - n.start) < 0.1), n.start)
        strokes[key].append(n)
    groups: list[tuple[ChordSpan | None, list[Note]]] = []  # 코드 하나 동안 친 음 (풀어 치는 음도 한 모양으로)
    for s, notes in strokes.items():
        chord, after = _chord_at(chords, s), _chord_at(chords, s + PUSH)
        if chord and after and after is not chord and {n.pitch % 12 for n in notes} - {(chord.root + i) % 12 for i in INTERVALS.get(chord.quality, (0, 4, 7))}:
            chord = after
        if groups and groups[-1][0] is chord:
            groups[-1][1].extend(notes)
        else:
            groups.append((chord, list(notes)))
    center = KEYS_AT[how] + KEYS_LIFT.get(kind, 0)
    best: dict[tuple[int, ...], tuple[float, list[tuple[int, ...]]]] = {(): (0.0, [])}
    for _, notes in groups:
        pcs = sorted({n.pitch % 12 for n in notes})
        a, z = min(n.start for n in notes), max(n.start + n.duration for n in notes)
        sung = [(m.pitch, min(z, m.start + m.duration) - max(a, m.start)) for m in tune if m.start < z and m.start + m.duration > a]
        shapes = {tuple(sorted(v)) for v in product(*[[p for p in range(center - KEYS_REACH, center + KEYS_REACH + 1) if p % 12 == pc] for pc in pcs])}
        tight = {v for v in shapes if v[-1] - v[0] <= 12} or shapes
        step = {}
        for v in tight:
            cost = 1.2 * abs(mean(v) - center) + sum(d * (1.5 * (p in v) + 4 * any(abs(x - p) == 1 for x in v) + (v[-1] > p)) for p, d in sung)
            step[v] = min(((c + cost + (0.35 * sum(min(abs(x - y) for y in u) for x in v) + 0.5 * abs(v[-1] - u[-1]) if u else 0), [*way, v])
                           for u, (c, way) in best.items()), key=lambda x: x[0])
        best = step
    out = []
    for (_, notes), shape in zip(groups, min(best.values(), key=lambda x: x[0])[1]):
        old = sorted({n.pitch for n in notes})
        same = len(old) == len(shape)  # 겹친 음(옥타브 겹치기)이 있으면 음이름으로, 아니면 아래부터 차례로
        seen = set()
        for n in notes:
            pitch = shape[old.index(n.pitch)] if same else next(p for p in shape if p % 12 == n.pitch % 12)
            if (round(n.start, 2), pitch) not in seen:
                seen.add((round(n.start, 2), pitch))
                out.append(n.model_copy(update={"pitch": pitch}))
    return out


def _lane(track: Track, part: str, first: int, last: int, rhythm: list[str], bpb: float) -> list[Note]:
    """드럼 트랙의 [first, last] 마디에서 이 소리(킥 · 스네어 · 하이햇)만 rhythm의 자리로 바꾸고 나머지 소리는 둔다.
    세기 · 밀고 당김 · 여린 장식음은 원래 연주에서 가져온다 — 자리마다 같은 세기로 격자에 딱 찍었더니 하이햇 세기 17가지가 1가지가 됐고
    "가가 낫긴한데" (고치기 전 연주가 나음, [듣기76] 12-23)."""
    pitches = LANES[part]
    old = [n for n in track.notes if n.pitch in pitches]
    loud = max((n.velocity for n in old if n.pitch != OPEN_HAT), default=90)

    def usual(notes: list[Note]) -> int | None:
        return Counter(n.pitch for n in notes if n.pitch != OPEN_HAT).most_common(1)[0][0] if any(n.pitch != OPEN_HAT for n in notes) else None

    # 센 음과 여린 음의 소리가 다를 수 있다 (팝: 뒷박 클랩 + 장식음 스네어)
    main = usual([n for n in old if n.velocity > loud * GHOST]) or CLOSED[0]
    light = usual([n for n in old if n.velocity <= loud * GHOST]) or main
    played: dict[int, dict[int, Note]] = defaultdict(dict)  # 칸 → 마디 → 원래 음
    for n in old:
        k = round(n.start * 4)
        played[k % round(bpb * 4)][int(k // (bpb * 4))] = n

    def feel(bar: int, step: int) -> tuple[float, int]:
        """그 칸의 (밀린 박, 세기). 그 마디에 친 음이 있으면 그대로, 없으면 다른 마디의 같은 칸, 그것도 없으면 박 안에서 같은 자리의 가운데값."""
        here = played[step].get(bar)
        like = [here] if here else list(played[step].values()) or [n for s in list(played) if s % 4 == step % 4 for n in played[s].values()]
        if not like:
            return 0.0, round(loud * 0.8)
        return median(n.start * 4 - round(n.start * 4) for n in like) / 4, round(median(n.velocity for n in like))

    out = [n for n in _within(track, first * bpb, (last + 1) * bpb) if n.pitch not in pitches]
    for b in range(first, last + 1):
        row = rhythm[(b - first) % len(rhythm)]
        for i, ch in enumerate(row):
            was = played[i].get(b)
            if ch == ".":
                # 스네어의 여린 장식음은 남긴다 (통째로 쉬는 마디는 빼고)
                if part == "snare" and was and was.velocity <= loud * GHOST and set(row) != {"."}:
                    out.append(was)
                continue
            late, hit = feel(b, i)
            if ch == "o":
                hit = min(hit, round(loud * GHOST))
            elif part != "hats":  # 킥 · 스네어의 x는 장식음 자리였어도 또렷하게. 하이햇의 셈여림은 원래 연주대로
                hit = max(hit, round(loud * 0.8))
            pitch = OPEN_HAT if ch == "+" and part == "hats" else light if ch == "o" else main
            start = max(0.0, round(b * bpb + i / 4 + late, 4))
            out.append(Note(pitch=pitch, start=start, duration=was.duration if was else 0.25, velocity=max(1, min(127, hit))))
    return out


def play_sections(project: Project, args: PlaySectionsArgs) -> ToolResult:
    bpb, steps, form, total = project.beats_per_bar, _steps(project), project.song_form, project.bar_count
    chords, key = (found := analyze(_plain(project))).chords, found.key
    scale = {(key.tonic + i) % 12 for i in SCALES[key.mode]}
    tunes, group, drums = _parts(project)
    tune = [n for t in project.tracks if t.id in tunes for n in t.notes]
    where = {**{k: [t for t in drums if any(n.pitch in v for n in t.notes)] for k, v in LANES.items()}, **group}

    out, lines, touched = project, [], set()
    for play in args.plays:
        if play.bars:
            if play.bars[0] > total:
                raise ToolError(f"이 곡은 {total}마디까지예요.", code="out_of_range")
            places = [("verse", play.bars[0], min(play.bars[1], total))]
        else:
            if not form:
                raise ToolError("이 곡에는 적어 둔 구간이 없어요. add_sections로 구간을 잇거나 section 대신 bars로 마디를 넣어 주세요.", code="no_form")
            same = [p for p in form if p.kind == play.section]
            places = [(p.kind, p.start, p.end) for k, p in enumerate(same, 1) if play.nth in (None, k)]
            if not places:
                have = " · ".join(f"{KO[k]} {sum(p.kind == k for p in form)}개" for k in KO if any(p.kind == k for p in form))
                raise ToolError(f"그 구간이 없어요. 이 곡의 구간: {have}", code="no_section")
        used = [p for p in PART_KO if getattr(play, p)]
        for part in used:
            if not where[part]:
                raise ToolError(f"{PART_KO[part]} 트랙이 없어요. 그 파트를 빼고 다시 부르거나 먼저 깔아 주세요.", code="no_track")
            if part in (*LANES, "bass") and (wrong := [r for r in getattr(play, part) if len(r) != steps]):
                raise ToolError(f"{part}의 마디 \"{wrong[0]}\"가 {len(wrong[0])}칸이에요. 이 곡은 한 마디가 {steps}칸(16분음표)이에요.", code="bad_rhythm")
        if play.pad and 0 in play.pad and not (group["keys"] or group["pluck"]):
            raise ToolError("화음을 치는 트랙이 패드뿐이라 쉬면 코드가 사라져요. pad를 1로 하거나 반주를 먼저 깔아 주세요.", code="only_pad")
        for kind, a, z in places:
            first, last = a - 1, z - 1
            if kind == "outro" and last > first:
                last -= 1  # 곡을 끝맺는 긴 화음은 그대로
            start, end = first * bpb, (last + 1) * bpb
            for part in used:
                for t in where[part]:
                    now = next(x for x in out.tracks if x.id == t.id)
                    if part in LANES:
                        notes = _lane(now, part, first, last, getattr(play, part), bpb)
                    elif part == "bass":
                        loud = max(n.velocity for n in _within(t, start, end) or t.notes)  # 가운데값이면 다시 부를 때마다 여려졌다
                        notes = _bass(out, now, chords, scale, first, last, play.bass, loud)
                    elif part == "pad":
                        loud = round(median(sorted(n.velocity for n in t.notes)[len(t.notes) // 2:]))  # 가장 찬 구간의 세기
                        notes = _pad(out, now, first, last, play.pad, loud, len(group["pad"]) + len(group["keys"]) > 1)
                    else:
                        notes = _keys(now, chords, tune, kind, start, end, play.keys)
                    out = _swap(out, t.id, start, end, notes)
                    touched.add(t.id)
        name = f"{play.bars[0]}~{places[0][2]}마디" if play.bars else (f"{play.nth}번째 " if play.nth else "") + KO[play.section]
        lines.append(f"{name} {' · '.join(PART_KO[p] for p in used)}")
    before = {t.id: {(n.pitch, n.start, n.duration, n.velocity) for n in t.notes} for t in project.tracks}
    changed = sum(len(before[t.id] ^ {(n.pitch, n.start, n.duration, n.velocity) for n in t.notes}) for t in out.tracks if t.id in touched)
    had = review(project, touched).problems
    problems = [p for p in review(out, touched).problems if p not in had]
    same = _still_same(out, form, where)
    summary = "구간마다 연주를 새로 짰어요: " + " / ".join(lines) + (f" · 점검에서 걸린 것: {' / '.join(problems)}" if problems else "")
    return ToolResult(project=out, changed_notes=changed, summary=summary, data={"verse_and_chorus_still_same": same} if same else None)


def _still_same(song: Project, form: list[SongPart], where: dict[str, list[Track]]) -> list[str]:
    """벌스와 후렴의 리듬이 아직 똑같은 파트 (LLM이 보고 더 바꿀지 정하게)."""
    bpb, steps = song.beats_per_bar, _steps(song)
    first = {k: next((p for p in form if p.kind == k), None) for k in ("verse", "chorus")}
    if not all(first.values()):
        return []
    out = []
    for part in ("kick", "bass"):
        ids = {t.id for t in where[part]}
        notes = [n for t in song.tracks if t.id in ids for n in t.notes if part == "bass" or n.pitch in KICKS]
        grids = [{_grid(_inside(notes, b * bpb, (b + 1) * bpb), b, steps) for b in range(p.start - 1, p.end)} for p in first.values()]
        if notes and grids[0] == grids[1]:
            out.append(PART_KO[part])
    return out
