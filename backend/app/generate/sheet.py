"""연주표: 장르마다 "몇 번째 칸에 무엇을 치나"만 적으면 밴드가 되는 공통 틀. 표는 app/generate/sheets.py.

장르마다 코드를 새로 짜면(jpop.py · funk.py) 끝이 없다 — "더많은 장르가있는데 이걸 다 할순없나???" (2026-12-23).
한 마디는 16분음표 칸 16자. 파트마다 구간(verse · pre · chorus …)별로 마디 줄을 적고, 없으면 all을 쓴다. 빈 줄 묶음 ()은 쉼.
- drum : X 아주 세게 · x 세게 · o 여리게 · g 고스트 · + 오픈햇 · r 한 칸에 두 번 · t 두 칸에 세 번 (뒤 칸은 .)
- line : R 근음 · O 옥타브 위 · 3 5 7 코드 음 · 9 옥타브 위의 9음 (곡에 없는 음이면 5음) · > 다음 근음으로 다가가는 음 · - 이어 누름
         t f s 옥타브 위의 3음 · 5음 · 5음 바로 위 음계 음 · r 미끄러져 내려온 근음 (드릴 808의 묶음 끝)
- chord: x 세게 · o 여리게 · g 아주 여리게 · - 이어 누름 (음은 voice)
- arp  : 1~6 코드 음을 아래부터 센 번호 · - 이어 누름
- guitar: 통기타의 오른손 (글자는 guitar.py)
음 높이 · 멜로디와 부딪힘은 여기서 맡고, 표에는 적지 않는다.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from math import ceil
from random import Random

from app.generate import guitar
from app.generate.hands import chord_scale
from app.generate.jpop import BAR, _Band, _near, _note
from app.generate.links import TOMS, link
from app.harmony import ChordSpan
from app.harmony.reharm import INTERVALS
from app.models.project import Note, Project, Track

LOUD = {"X": 1.12, "x": 1.0, "o": 0.72, "g": 0.42, "+": 0.95, "r": 0.78, "t": 0.78}
OPEN_HAT = 46
SLOW = 105  # 이보다 느린 곡에서는 half 표(트랩)를 두 마디씩 한 마디에 넣는다 (70과 140은 같은 트랩)
SOFT = {"verse": 0.8, "pre": 0.9}  # 화음 · 아르페지오의 세기: 악기를 넣고 빼지 않고 후렴이 커지게
REST = 1.45  # 박. 노래가 이만큼 쉬면 보컬 찹이 답한다
TIED, SLIDE = 0.12, 0.1  # 박. 앞 음이 이만큼 안에서 끝났으면 이어진 것 · 미끄러질 때 겹치는 길이
RUB = 0.4  # 박. 멜로디와 반음으로 이만큼 겹치는 7 · 9음은 뺀다


@dataclass(frozen=True)
class Part:
    name: str
    role: str  # arrange의 역할 (drums · bass · keys · arp · pad), 밴드 전체를 깔 때만 더하는 것: color = 후렴의 색깔 소리 (대선율 · 보컬 찹), extra = 처음부터 끝까지 치는 악기 (extras.py)
    kind: str  # drum · line · chord · arp · guitar
    rows: dict[str, tuple[str, ...]]
    program: int = 0
    volume: int = 90
    pan: int = 0
    velocity: int = 92
    low: int = 48  # 이 음부터 한 옥타브 안에서 (드럼은 음 번호, guitar는 카포를 끼울 수 있는 첫 프렛)
    voice: tuple[str, ...] = ("1", "3", "5")
    gate: float = 0.9  # 적은 길이 가운데 실제로 누르는 비율
    late: float = 0.0  # 박. 뒤로 밀어 치기
    strum: float = 0.0  # 박. 화음을 아래부터 훑기
    answer: bool = False  # 멜로디가 노래하는 동안은 쉰다
    reply: tuple[tuple[float, str], ...] = ((0, "2"), (.5, "3"))  # 노래가 쉬는 자리에 답하는 모양: (쉼이 시작하고 몇 박, 몇째 화음 음)
    skip: int = 1  # 쉬는 자리 몇 번에 한 번 답하나
    tone: dict[str, int] = field(default_factory=dict)  # 바라는 소리 성격 (app/tools/samples.py Character). LLM이 적으면 그쪽이 먼저
    fixed: bool = False  # 그 장르의 얼굴이 되는 리듬 (레게톤의 뎀보 …). 곡마다 다르게 할 때 옮기지 않는다
    slide: bool = False  # line만: 이어 누르다 다른 음(O 5 7 >)으로 갈 때 미끄러진다. 앞 음을 다음 음과 겹쳐 두면 화면이 다시 치지 않고 음 높이만 옮긴다 (instruments.ts)
    ring: bool = False  # line · arp만: 기타처럼 뜯은 줄이 계속 울린다 (같은 줄을 다시 뜯거나 코드가 바뀔 때까지)
    shape: str = ""  # chord만: 기타로 짚는 모양 (voice 대신). barre = 다섯 줄(1 5 1 3 5), 뒷박은 가는 세 줄만 올려 친다 · power = 근음 · 5음 · 옥타브
    ends: tuple[str, ...] = ()  # line만: 두 마디 묶음의 끝을 잘게 쪼개는 모양들 (7번째 칸부터 열 칸). 곡마다 둘을 골라 번갈아 (vary.py)
    follow: str = ""  # 이 이름의 파트와 같은 리듬으로 (드릴의 리드 베이스 = 808)
    sample: str = ""  # program 말고 이 소리와 닮은 것을 찾는다 (808 · pluck · voice, app/tools/samples.py prints)


@dataclass(frozen=True)
class Sheet:
    title: str
    parts: tuple[Part, ...]
    kit: int = 24
    sounds: dict[int, str] = field(default_factory=dict)
    swing: float = 0.0  # 박. 짝 없는 16분을 늦게
    half: bool = False
    sets: tuple[dict[str, tuple[str, ...]], ...] = ()  # 후렴의 리듬 묶음, 곡마다 하나 (vary.py)
    extra: tuple[tuple[Part, ...], ...] = ()  # 더하는 악기의 묶음들, 곡마다 묶음에서 하나씩 (extras.py)


KICK, RIM, SNARE, CLAP, HAT = 36, 37, 38, 39, 42

# 대선율: 메인 루프가 짧게 움직이는 동안 길게 움직이는 한 줄. 두 번째 박에서 들어와 루프와 같은 때에 치지 않는다
COUNTER = Part("Counter", "color", "arp", program=73, low=67, voice=("3", "5", "1"), volume=76, velocity=78, gate=.96, late=.02, pan=-24, rows={
    "all": ("....2-------1---", "3---------------", "....3-------2---", "1-----------...."), "verse": (),
    "pre": (), "stop": ()})
# 보컬 찹: 두 마디 · 네 마디 끝에서 짧게 답한다. 노래가 있는 곡에서는 줄 대신 노래가 쉬는 자리마다 (sheet.replies)
VOX = Part("Vox", "color", "arp", program=85, low=60, voice=("1", "3", "5"), volume=96, velocity=86, gate=.9, pan=18, sample="voice", answer=True, rows={
    "all": ("................", "..........3-.2..", "................", "......2-..3-1---"), "verse": (), "pre": (), "stop": ()})


def tone(c: ChordSpan, name: str) -> int | None:
    """코드에서 그 음의 음 이름. 없는 7음은 None"""
    steps = INTERVALS.get(c.quality, (0, 4, 7))
    pick = {"1": 0, "R": 0, "O": 0, "3": next((i for i in (3, 4, 5, 2) if i in steps), 4),
            "5": 6 if 6 in steps and 7 not in steps else 7, "7": next((i for i in (10, 11, 9) if i in steps), None), "9": 2}[name]
    return None if pick is None else (c.root + pick) % 12  # type: ignore[operator]


def _colored(part: Part, c: ChordSpan) -> tuple[str, ...]:
    """코드에 7음 · 9음이 있는데 표에 없으면 근음 대신 친다 (근음은 베이스가 친다)"""
    if part.kind != "chord" or "1" not in part.voice or part.program in (29, 30):  # 디스토션 기타는 근음과 5음만 (7 · 9음은 뭉개진다)
        return part.voice
    steps = set(INTERVALS.get(c.quality, ())) if c.quality != "sus2" else set()
    more = [n for n, own in (("9", {2}), ("7", {9, 10, 11})) if n not in part.voice and own & steps]
    return (*(n for n in part.voice if n != "1"), more[0]) if more else part.voice


class _Player:
    def __init__(self, z: _Band, sheet: Sheet, tempo: float):
        self.z, self.sheet, self.tempo = z, sheet, tempo
        self.squeeze = 2 if sheet.half and tempo < SLOW else 1  # 한 마디에 표 몇 줄
        self.step = 0.25 / self.squeeze
        self.key = {p for c in z.chords for n in ("1", "3", "5", "7") if (p := tone(c, n)) is not None}  # 9음은 곡에 나오는 음일 때만

    def section(self, b: int) -> str:
        z = self.z
        if z.stop(b):
            return "stop"
        if b + 1 < z.n and (z.fresh[b + 1] or z.into[b] % 8 == 7):
            return "fill"
        return z.kinds[b]

    def cells(self, part: Part):  # noqa: ANN201
        """(마디, 시작 박, 글자, 누르는 길이(박) — 늦게 쳐도 다음 칸을 넘지 않는다)"""
        rows = part.rows
        for b in range(self.z.n):
            kind = self.z.kinds[b]
            normal = rows.get(kind, rows.get("all", ()))
            mine = rows.get(self.section(b), normal) if normal else normal
            for half in range(self.squeeze if mine else 0):
                turn = self.z.into[b] * self.squeeze + half
                if mine is not normal:  # 필인 · 멈춤은 나올 때마다 다음 줄로
                    turn = sum(self.z.start[:b + 1]) + self.z.into[b] // 8
                row = mine[turn % len(mine)]
                for i, ch in enumerate(row):
                    if ch in ".-":
                        continue
                    held = 1
                    while i + held < len(row) and row[i + held] == "-":
                        held += 1
                    lag = (self.sheet.swing if i % 2 else 0) + part.late
                    yield b, b * BAR + (half * 16 + i) * self.step + lag, ch, min(held * self.step * part.gate, held * self.step - lag)

    def replies(self, part: Part):  # noqa: ANN201
        """노래가 한 숨(REST) 넘게 쉬는 자리에 짧게 답한다 (cells와 같은 모양)"""
        tune = sorted(self.z.tune, key=lambda n: n.start)
        until, gaps = 0.0, 0
        for n in tune:
            if REST <= n.start - until < 2 * BAR and until:
                t = ceil(until * 2 + .3) / 2
                gaps += 1
                spots = [(t + x, ch) for x, ch in part.reply if t + x < n.start - .2] if (gaps - 1) % part.skip == 0 else []
                ends = [*(x - .05 for x, _ in spots[1:]), n.start - .05]
                yield from ((min(self.z.n - 1, int(x // BAR)), x, ch, min(1.0, end - x)) for (x, ch), end in zip(spots, ends))
            until = max(until, n.start + n.duration)

    def voicing(self, part: Part, c: ChordSpan, start: float, end: float) -> list[int]:
        """반음으로 붙는 두 음은 아래 음을 한 옥타브 올려 벌리고(라♭maj7의 솔 · 라♭ → 라♭ … 솔), 표에서 앞에 적힌 화음 파트의 음과 반음인 음은 뺀다."""
        out = []
        above = self.sheet.parts[:self.sheet.parts.index(part)]
        others = {tone(c, n) for p in above if p.kind == "chord" for n in _colored(p, c)} - {None}
        mine = {(c.root + i) % 12 for i in INTERVALS.get(c.quality, (0, 4, 7))}  # type: ignore[operator]
        if any(p.kind == "guitar" for p in above):  # 통기타는 코드 음을 다 친다
            others |= mine
        for name in _colored(part, c):
            pc = tone(c, name)
            if pc is None or (name == "9" and pc not in self.key and 2 not in INTERVALS.get(c.quality, ())) or (name in "79" and self.z.rub(pc, start, end, chord=mine) >= RUB):
                continue
            out.append(_near(pc, part.low))
        out = sorted(set(out))
        clear = [p for p in out if not any((p - o) % 12 in (1, 11) for o in others)] or out  # type: ignore[operator]
        close = {m.pitch for m in self.z.tune if min(end, m.start + m.duration) - max(start, m.start) > RUB} if part.kind == "chord" else set()  # 올린 화음의 3음 바로 아래에 9음을 붙이지 않게
        return sorted(p + 12 if p + 1 in clear or {p - 1, p + 1} & close else p for p in clear)

    def play(self, part: Part, r: Random) -> list[Note]:
        out: list[Note] = []
        z = self.z
        if part.kind == "guitar":
            cells = [(t, ch, SOFT.get(z.kinds[b], 1.0) * (1.08 if abs(t % BAR) < .1 else 1)) for b, t, ch, _ in self.cells(part)]
            return guitar.play(cells, z.chords, part.low, part.velocity, self.tempo, z.n * BAR, self.key, r)
        for b, t, ch, length in self.replies(part) if part.role == "color" and part.answer and z.sung else self.cells(part):
            weight = 1.08 if abs(t % BAR) < 0.1 else 1.0 if round(t / self.step) % 2 == 0 else 0.9
            t += r.uniform(-0.004, 0.004) if t > 0.01 else 0
            soft = SOFT.get(z.kinds[b], 1.0) if part.kind in ("chord", "arp") else 1.0
            v = lambda k=1.0: part.velocity * soft * k + r.randint(-3, 3)  # noqa: B023, E731
            if part.kind == "drum":
                pitch = OPEN_HAT if ch == "+" else part.low
                times = {"r": (0, .5), "t": (0, 2 / 3, 4 / 3)}.get(ch, (0,))
                out += [_note(pitch, t + x * self.step, .1, v(LOUD[ch]) + 6 * i) for i, x in enumerate(times)]
                continue
            c = z.at(t + 0.06)
            if part.kind == "line":
                if ch == ">":
                    following = z.at(min(z.n - 1, b + 1) * BAR)
                    p = _near(following.root, part.low) - 1 if following.root != c.root else _near(tone(c, "5"), part.low)  # type: ignore[arg-type]
                elif ch in "rtfs":
                    steps = INTERVALS.get(c.quality, (0, 4, 7))
                    third, fifth = next((i for i in (3, 4, 5, 2) if i in steps), 4), 6 if 6 in steps and 7 not in steps else 7
                    above = next(i for i in (1, 2, 3) if i == 3 or (c.root + fifth + i) % 12 in chord_scale(z, c))  # type: ignore[operator]
                    p = _near(c.root, part.low) + {"r": 0, "t": 12 + third, "f": 12 + fifth, "s": 12 + fifth + above}[ch]  # type: ignore[arg-type]
                else:
                    low = _near(c.root, part.low)  # type: ignore[arg-type]
                    pc = tone(c, ch)
                    if ch in "79" and part.role != "bass" and (pc not in self.key or z.rub(pc, t, t + length) >= RUB):  # type: ignore[arg-type]
                        ch, pc = "5", tone(c, "5")
                    p = low + 12 if ch == "O" else low + 14 if ch == "9" else _near(pc if pc is not None else tone(c, "5"), low)  # type: ignore[arg-type]
                if part.slide and ch in "O57>tfsr" and out and out[-1].pitch != p and t - out[-1].start - out[-1].duration < TIED:
                    out[-1] = out[-1].model_copy(update={"duration": round(t - out[-1].start + SLIDE, 4)})
                turns, root = [], c.root  # 누르는 동안 코드가 바뀌면(루프가 당겨 치거나 지나가는 곡) 새 근음을 다시 친다
                for x in z.chords:
                    if t + .3 < x.start < t + length - .2 and x.root != root:
                        turns.append(x)
                        root = x.root
                ends = [*(x.start for x in turns), t + length]
                out.append(_note(p, t, ends[0] - t, v(weight)))
                out += [_note(_near(x.root, part.low), x.start, stop - x.start, v(weight)) for x, stop in zip(turns, ends[1:])]  # type: ignore[arg-type]
                continue
            if part.answer and z.sung and any(m.start < t + length and m.start + m.duration > t + 0.05 for m in z.tune):
                continue
            if part.kind == "arp":
                ps, i = self.voicing(part, c, t, t + length), int(ch) - 1
                p = ps[i % len(ps)] + 12 * (i // len(ps))
                if part.role in ("color", "extra"):  # 가락(올린 루프 · 노래)과 반음으로 붙으면 가까운 다른 코드 음으로
                    p = min(ps, key=lambda q: (z.rub(q, t, t + length) >= .2, abs(q - p)))  # noqa: B023
                out.append(_note(p, t, length, v(weight)))
                continue
            cuts = [t, *(x.start for x in z.chords if t + .3 < x.start < t + length - .3), t + length]  # 누르는 동안 코드가 바뀌면 새로 짚는다
            for s, e in zip(cuts, cuts[1:]):
                ps = _fretted(z.at(s + 0.06), part.low, part.shape) if part.shape else self.voicing(part, z.at(s + 0.06), s, e)
                if part.shape == "barre" and round(s / self.step) % 4 == 2:
                    ps = ps[:1:-1]
                if part.role == "extra":  # 더한 악기가 노래와 반음으로 부딪히면 그 음은 빼고
                    ps = [p for p in ps if z.rub(p, s, e) < RUB]
                out += [_note(p, s + i * part.strum, max(.05, e - s - i * part.strum), v(LOUD[ch]) - 2 * i) for i, p in enumerate(ps)]
        return _ringing(out, z.chords, z.n * BAR) if part.ring else out


def _fretted(c: ChordSpan, low: int, shape: str) -> list[int]:
    """굵은 줄부터. 넓게 벌려 짚어야 건반이 아니라 기타로 들린다"""
    tones = INTERVALS.get(c.quality, (0, 4, 7))  # type: ignore[arg-type]
    third = next((i for i in (3, 4, 2, 5) if i in tones), 12)
    fifth = next((i for i in (7, 6, 8) if i in tones), 7)
    root = _near(c.root, low)  # type: ignore[arg-type]
    return [root, root + fifth, root + 12, root + 12 + third, root + 12 + fifth][:3 if shape == "power" else 5]


STRING = 2  # 반음. 이만큼 가까운 음은 같은 줄에서 뜯은 것으로 본다


def _ringing(notes: list[Note], chords: list[ChordSpan], end: float) -> list[Note]:
    turns = sorted({c.start for c in chords if c.start} | {end})
    out = []
    for i, n in enumerate(notes):
        stop = next((t for t in turns if t > n.start + .3), end)
        stop = min(stop, next((m.start for m in notes[i + 1:] if abs(m.pitch - n.pitch) <= STRING), stop))
        out.append(n.model_copy(update={"duration": round(max(n.duration, stop - n.start - .02), 4)}))
    return out


def band(sheet: Sheet, project: Project, chords: list[ChordSpan], kinds: list[str], roles: list[str], ids: Callable[[], str]) -> list[Track]:
    """roles(drums · bass · keys · arp · pad)의 트랙들 (jpop.band와 같은 모양). 드럼에는 구간 첫 박 크래시를 더한다."""
    z = _Band(project, chords, kinds)
    z.varied = True
    player = _Player(z, sheet, project.tempo)
    end = z.n * BAR
    out = []
    for part in sheet.parts:
        if part.role not in roles:
            continue
        notes = player.play(part, Random(f"{project.id}:{sheet.title}:{part.name}"))
        kept = [n.model_copy(update={"duration": round(min(n.duration, end - n.start), 4)}) for n in notes if n.start < end - .05]
        if kept:
            drum = part.kind == "drum"
            out.append(Track(id=ids(), name=part.name, program=sheet.kit if drum else part.program, program_set=True, is_drum=drum,
                             volume=part.volume, pan=part.pan, drum_sounds=sheet.sounds if drum else {},
                             use="chords" if part.role in ("color", "extra") and not drum or (part.role == "keys" and part.kind in ("arp", "line", "guitar")) else None,  # 멜로디로 읽지 않게
                             notes=sorted(kept, key=lambda n: (n.start, n.pitch))))
    if "drums" in roles and out:
        turns = [(b, link(project.id, b, z.kinds[b])) for b in range(z.n) if z.start[b]]
        crash = [_note(49, b * BAR, .2, 96) for b, how in turns if how.crash or not b and z.kinds[0] != "pre"]
        crash += [_note(p, (b - 1) * BAR + at * .25, .2, 78 + at) for b, how in turns if b and how.fill for at, p in Random(f"{project.id}:{b}:toms").choice(TOMS)]
        out.append(Track(id=ids(), name="Drum FX", program=sheet.kit, program_set=True, is_drum=True, volume=84, drum_sounds=sheet.sounds, notes=sorted(crash, key=lambda n: (n.start, n.pitch))))
    return out


__all__ = ["Part", "Sheet", "band"]
