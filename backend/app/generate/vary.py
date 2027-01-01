"""연주표의 리듬을 곡마다 다르게. "kpop뿐만아니라 다른 장르곡이나 분위기도 계속 똑같이만들면안되니까" (2026-12-28)

장르 · 분위기가 같으면 곡이 달라도 킥 · 베이스 · 햇 · 건반의 리듬이 한 가지였다. 표는 장르의 본보기로 두고 곡마다 자리를 옮긴다.
- 뼈대는 그대로: 첫 박, 백비트(2 · 4박이나 3박 클랩), 하우스의 박마다 치는 킥, 멈춤 · 필인 줄
- 나머지 자리는 "6칸은 7칸으로" 같은 표 하나(moves)로 옮긴다. 킥과 베이스가 같은 표를 써서 맞물린 것이 풀리지 않고, 한 곡 안에서는 모든 구간이 같은 버릇을 갖는다
- 후보 가운데 노래(올린 가락)의 엇박과 더 같이 치는 것을 고른다: 사람 곡의 베이스는 제 멜로디와 0.44, 남의 멜로디와 0.32 겹친다 (Lakh 58곡, devlog v0.4-4)
- 고른 씨앗은 곡에 적어 둔다(BandPlan.grooves): 구간을 이어도 같은 리듬, 다시 깔면 다른 리듬
"""

from __future__ import annotations

from dataclasses import replace
from random import Random

from app.generate import guitar
from app.generate.sheet import Part, Sheet
from app.models.project import Note

FIXED_ROWS = ("stop", "fill")
TAKES = 12
ALONE = 16  # 볼륨. 화음을 한 음씩 펼치면 작아지는 만큼
MOVE = .65  # 엇박 자리 하나를 옮길 확률
DROPS = (0, 0, 1, 1, 2)  # 킥 · 베이스에서 비우는 자리 수
Moves = dict[int, int]


def _read(row: str) -> list[tuple[int, str, int, bool]]:
    """(칸, 글자, 누르는 칸, 다음 음까지 이어지나)"""
    out = []
    for i, ch in enumerate(row):
        if ch not in ".-":
            held = len(row[i + 1:]) - len(row[i + 1:].lstrip("-")) + 1
            out.append((i, ch, held, i + held == len(row) or row[i + held] != "."))
    return out


def _write(hits: list[tuple[int, str, int, bool]]) -> str:
    row = ["."] * 16
    spots = sorted({at: (ch, held, tied) for at, ch, held, tied in reversed(hits)}.items())
    for (at, (ch, held, tied)), after in zip(spots, [*(s for s, _ in spots[1:]), 16]):
        room = after - at
        row[at:at + (room if tied else min(held, room))] = [ch, *"-" * ((room if tied else min(held, room)) - 1)]
    return "".join(row)


def _rows(part: Part) -> list[set[int]]:
    return [{i for i, *_ in _read(row)} for k, rows in part.rows.items() if k not in FIXED_ROWS for row in rows]


def _close(spots: set[int]) -> int:
    return sum(i + 1 in spots for i in spots)


def moves_for(r: Random, keep: set[int], rows: list[set[int]]) -> Moves:
    """어느 줄에서도 음이 겹쳐 사라지거나 바로 붙는 음이 늘지 않는 표. 8분 자리를 16분 자리보다 자주 고른다"""
    for _ in range(200):
        out = {}
        for i in range(2, 16):
            near = [j for j in (i - 2, i - 1, i + 1, i + 2) if 1 < j < 16 and j not in keep]
            if i not in keep and near and r.random() < MOVE:
                out[i] = r.choices(near, [3 if j % 2 == 0 else 1 for j in near])[0]
        after = [{out.get(i, i) for i in row} for row in rows]
        if any(a != b for a, b in zip(after, rows)) and all(len(a) == len(b) and _close(a) <= _close(b) for a, b in zip(after, rows)):
            return out
    return {}


def _moves(r: Random, keep: set[int], parts: list[Part]) -> Moves:
    return moves_for(r, keep, [row for p in parts for row in _rows(p)])


def _moved(part: Part, moves: Moves, drop: set[int] = frozenset()) -> Part:  # type: ignore[assignment]
    def row(text: str) -> str:
        hits = [(moves.get(i, i) if ch != ">" else i, ch, held, tied) for i, ch, held, tied in _read(text)]
        return _write([h for h in hits if h[0] not in drop or h[1] == ">"])
    return replace(part, rows={k: rows if k in FIXED_ROWS else tuple(row(x) for x in rows) for k, rows in part.rows.items()})


def _bass_tones(part: Part, r: Random, keep: set[int]) -> Part:
    """첫 박 말고 두 자리까지 다른 코드 음으로 (화려해지지 않게: 근음 · 옥타브 · 5음이 대부분)"""
    spots = sorted({i for row in _rows(part) for i in row} - keep)
    new = {i: r.choice("ROO557") for i in r.sample(spots, min(len(spots), r.choice((0, 1, 2, 2))))}
    row = lambda text: "".join(new.get(i, ch) if ch in "RO357" else ch for i, ch in enumerate(text))  # noqa: E731
    return replace(part, rows={k: rows if k in FIXED_ROWS else tuple(row(x) for x in rows) for k, rows in part.rows.items()})


def _split_ends(part: Part, kick: Part, r: Random) -> Part:
    """두 마디마다 끝을 쪼갠다. 후렴 말고는 묶음의 마지막 마디만 다 쪼개고 앞에서는 마지막 박만. 킥 자리에는 늘 808이 있게"""
    ends = r.sample(part.ends, 2)

    def split(kind: str, rows: tuple[str, ...]) -> tuple[str, ...]:
        kicks, out = kick.rows.get(kind, kick.rows["all"]), list(rows)
        for k in range(1, len(rows), 2):
            end, at = ends[k // 2 % 2], 6 if kind == "all" or k == len(rows) - 1 else 12
            row = rows[k][:at].rstrip("-" if at == 6 else "").ljust(at, ".") + end[at - 6:]
            on = {i for i, *_ in _read(kicks[k % len(kicks)])}
            out[k] = "".join("R" if i in on and ch in ".-" else ch for i, ch in enumerate(row))
        return tuple(out)
    return replace(part, rows={k: rows if k in FIXED_ROWS else split(k, rows) for k, rows in part.rows.items()})


# 건반을 화음으로 찍지 않고 한 음씩 펼쳐 치는 줄 (숫자 = 화음의 몇째 음). 대선율은 두 번째 박 언저리에서 들어와 루프와 엇갈린다
BROKEN = (("1-2-3-4-3-2-3-2-",), ("1-3-2-4-1-3-2-4-",), ("1--3--2-4--3--2-",), ("1---3-2---4-3-2-", "1---4-3---2-3-4-"), ("1-2-3---4-3-2---",))
LINES = (
    ("....3-------2---", "1---------------", "....2-------1---", "3-----------...."),
    ("1---------------", "....2-----------", "3-------2-------", "1-----------...."),
    ("....1---2-------", "3-----------2---", "....1---3-------", "4---------------"),
    ("3-------2-------", "1---------------", "4-------3-------", "2-----------...."),
    ("........1---2---", "3---------------", "........4---3---", "2---------------"),
    ("....4-----------", "3-------2-------", "....3-----------", "1---------------"),
)


# 노래가 쉬는 자리에 답하는 보컬 찹. 늘 반 박 간격 두 음이라 "두음 나오는게 모든노래에 똑같은 악기로 나오는거같은데 마디마지막에" (2026-12-28). ()은 찹이 없는 곡
REPLIES = ((), (), ((0, "2"), (.5, "3")), ((0, "3"),), ((0, "3"), (.25, "2"), (.75, "1")), ((.25, "1"), (.5, "2"), (.75, "3")),
           ((0, "2"), (.75, "2")), ((.5, "3"), (.75, "3"), (1.25, "2")))


def _chop(part: Part, r: Random) -> Part:
    reply = r.choice(REPLIES)
    return replace(part, reply=reply, skip=r.choice((1, 1, 2)), rows=part.rows if reply else {})


def _chords(part: Part, r: Random, broken: bool = True) -> Part:
    """화음의 자리바꿈(낮은 음을 어디부터 잡나)과 쌓는 음. 건반은 가끔 펼쳐서 친다"""
    part = replace(part, low=part.low + r.choice((-2, 0, 0, 2, 4)))  # 내리면 808 · 베이스와 높이가 겹친다
    if part.role != "keys":
        return part
    if len(part.voice) == 3 and r.random() < .4:
        part = replace(part, voice=(*part.voice, r.choice(("7", "9"))))
    if broken and r.random() < .3:
        line = r.choice(BROKEN)
        fixed = {k: tuple(x.replace("x", "1").replace("o", "1") for x in rows) for k, rows in part.rows.items() if k in FIXED_ROWS}
        part = replace(part, kind="arp", volume=min(110, part.volume + ALONE), voice=(*part.voice, "7") if len(part.voice) == 3 else part.voice, rows={"all": line, **fixed})
    return part


def _hats(part: Part, r: Random) -> Part:
    """뼈대(박 · 8분)는 두고 사이 16분 · 오픈햇 · 롤을 바꾼다"""
    between = r.choice(((1, 3, 5, 7, 9, 11, 13, 15), (3, 7, 11, 15), (3, 11), (7, 15), (3, 9, 15), ()))
    opens = r.choice(((2, 6, 10, 14), (2, 6, 10, 14), (6, 14), (14,), (2, 10), (6, 10, 14)))
    more = r.sample((3, 5, 7, 9, 11, 13), 1)[0] if r.random() < .5 else None
    turn = r.choice((0, 0, 4, 8, 12))

    def row(text: str) -> str:
        cells = list(text)
        rolls = [i for i, ch in enumerate(text) if ch in "rt"]
        many = text.count("+") > 1
        for i, ch in enumerate(text):
            if ch == "+" and many and i not in opens:
                cells[i] = "x"
            elif i % 2 and ch in "xo" and i not in between:
                cells[i] = "."
        for i in rolls:
            cells[i] = "x" if i % 2 == 0 else "."
        for i in rolls:
            cells[(i + turn) % 16] = text[i]
        if more and rolls and cells[more] == ".":  # 롤이 있는 장르(트랩 · R&B)만: 8분 사이에 하나 더
            cells[more] = "x"
        return "".join(cells)
    return replace(part, rows={k: rows if k in FIXED_ROWS else tuple(row(x) for x in rows) for k, rows in part.rows.items()})


# 박마다 킥을 치는 장르의 후렴 리듬: 베이스 · 건반 · 기타를 한 묶음으로 짜 두고 곡마다 하나. 악기마다 따로 옮겼더니 서로 맞물리던 것이 풀려
# "kpop pop 록 이상해" ([듣기111]), 한 표로 같이 옮기면 겹치는 자리가 많아 10곡이 1~2가지였다. 맨 앞은 연주표 그대로
SETS: dict[str, tuple[dict[str, tuple[str, ...]], ...]] = {
    "K-POP 밴드": ({},
        {"Bass": ("R--R--R-..R-..O.", "R--R--R-..5-.7O."), "House Piano": ("x--x--x-..x-..x-", "x--x--x-..x-x-..")},
        {"Bass": ("..R-..R-..R-..O.", "..R-..R-..5-..7>"), "House Piano": ("x-.x-.x-..x-..x-", "x-.x-.x-..x-x-..")},
        {"Bass": ("R-..R-.R-.R-..O.", "R-..R-.R-.5-..7>"), "House Piano": ("x-..x-.x-.x-..x-", "x-..x-.x-.x-x-..")},
        {"Bass": ("R.R-...R.R-.R.O.", "R.R-...R.5-.7.O."), "House Piano": ("x-x-...x.x-.x-..", "x-x-...x.x-.x-x-")},
        {"Bass": ("R---..R-R-..R-O-", "R---..R-R-..5-7>"), "House Piano": ("..x-..x-..x-..x-", "..x-..x-x-..x-x-")},
        {"Bass": ("R..R-..R-.R-R.O.", "R..R-..R-.5-7.O."), "House Piano": ("x..x-..x-.x-....", "x..x-..x-.x-x-..")}),
    "팝 밴드": ({},
        {"Bass": ("..R-..R-..R-..O-", "..R-..R-..5-..7>"), "Keys": ("x-----x---x-----", "x-----x---x---x-"), "Cut Guitar": ("..x...x...x...x.", "..x...x...x.x.x.")},
        {"Bass": ("R--R--R-R--R--O-", "R--R--R-R--5--7>"), "Keys": ("x--x--x-x-------", "x--x--x-x--x--x-"), "Cut Guitar": ("..x...x...x...x.",)},
        {"Bass": ("R--...R.R-..O.7.", "R--...R.R-.O5.7>"), "Keys": ("x-----x-x-------", "x-----x-x---x---"), "Cut Guitar": ("..x...x...x.x...", "..x...x...x...x.")},
        {"Bass": ("R.O.R.OR..O.R.O.", "R.O.R.OR..O.5.7>"), "Keys": ("x-....xx-...x-..", "x-....xx-...x-x-"), "Cut Guitar": ("..x....x..x...x.",)},
        {"Bass": ("R---..R-R---..O-", "R---..R-R-..5-7>"), "Keys": ("x-----x-------x-", "x-----x-x-------"), "Cut Guitar": ("..xo..x...xo..x.",)},
        {"Bass": ("R..R..R..R..R.O.", "R..R..R..R..5.7>"), "Keys": ("x--x--x--x--x---", "x--x--x--x--x-x-"), "Cut Guitar": ("..x...x..x....x.",)}),
}


def _sets(sheet: Sheet) -> tuple[dict[str, tuple[str, ...]], ...]:
    return sheet.sets or SETS.get(sheet.title, ())


def _keep(sheet: Sheet) -> tuple[set[int], bool]:
    """(킥 · 베이스가 옮기지 않는 자리, 박마다 킥을 치는 장르인가)"""
    drums = {p.name: p for p in sheet.parts if p.kind == "drum"}
    back = set.intersection(*({i for i, ch, _, _ in _read(row) if ch in "xX"} for name in ("Clap", "Snare") if name in drums for row in drums[name].rows["all"]))
    floor = {0, 4, 8, 12} <= set.intersection(*({i for i, *_ in _read(row)} for row in drums["Kick"].rows["all"]))
    return ({0, 4, 8, 12} if floor else {0} | back), floor


def fresh(sheet: Sheet, seeds: dict[str, str]) -> Sheet:
    """seeds: 역할 → 씨앗, "lock" = 킥과 베이스가 같이 쓰는 씨앗. 씨앗이 없는 역할은 표 그대로 (예전에 깐 곡)."""
    if "extra" in seeds:
        sheet = replace(sheet, parts=(*sheet.parts, *(Random(f"{seeds['extra']}:extra{i}").choice(group) for i, group in enumerate(sheet.extra))))
    keep, floor = _keep(sheet)
    sets = _sets(sheet)
    if sets and "lock" in seeds:  # 후렴은 묶음 하나로, 나머지 구간은 한 표로 같이 옮긴다
        r = Random(f"{seeds['lock']}:set")
        mine = r.choice(sets)
        sheet = replace(sheet, parts=tuple(replace(p, rows={**p.rows, "all": mine[p.name]}) if p.fixed and p.name in mine else p for p in sheet.parts))
        band = [p for p in sheet.parts if p.name == "Kick" or p.kind not in ("drum", "guitar") and p.role in ("bass", "keys", "arp")]
        rest = [replace(p, rows={k: v for k, v in p.rows.items() if k != "all"}) for p in band]
        moves = _moves(r, keep, rest)
        told = lambda p: {k.partition("/")[2]: rows for k, rows in mine.items() if k.startswith(f"{p.name}/")}  # noqa: E731  # "기타/verse" = 후렴 말고 그 구간의 줄
        new = {p.name: replace(p, rows={**_moved(q, moves).rows, "all": mine.get(p.name, p.rows["all"]), **told(p)}) for p, q in zip(band, rest)}
        new |= {p.name: replace(p, rows={**p.rows, "all": mine.get(p.name, p.rows["all"]), **told(p)}) for p in sheet.parts if p.kind == "guitar"}  # 손이 오가는 순서가 있어 자리를 옮기지 않는다
        sheet = replace(sheet, parts=tuple(new.get(p.name, p) for p in sheet.parts))
    locked = [p for p in sheet.parts if p.name == "Kick" or p.role == "bass"]
    kick = next(p for p in sheet.parts if p.name == "Kick")
    out = []
    for part in sheet.parts:
        lock = part.name == "Kick" or part.role == "bass"
        seed = seeds.get("lock" if lock else part.role)
        if seed is None:
            out.append(part)
            continue
        if part.name == "Vox":
            out.append(_chop(part, Random(f"{seed}:Vox")))
            continue
        r = Random(f"{seed}:{part.name}")
        if part.fixed or sets and part.name == "Kick":
            out.append(part)
            continue
        if sets and part.kind != "drum" and part.role in ("bass", "keys", "arp"):  # 음만 다르게
            out.append(_split_ends(part, kick, r) if part.ends else _bass_tones(part, r, keep) if part.role == "bass" else _chords(part, r, broken=False) if part.kind == "chord" else part)
            continue
        if lock:
            r = Random(f"{seed}:lock")
            moves = _moves(r, keep, locked)
            busy = {moves.get(i, i) for row in _rows(kick) if floor or len(row) <= 2 for i in row}  # 하우스 베이스는 킥 없는 자리에서만, 킥이 둘뿐인 마디는 그대로
            loose = sorted({moves.get(i, i) for p in locked for row in _rows(p) for i in row} - keep - busy)
            part = _moved(part, moves, set(r.sample(loose, min(len(loose), r.choice(DROPS)))))
            out.append(_bass_tones(part, r, keep) if part.role == "bass" else part)
            continue
        if part.name == "Hats":
            out.append(_hats(part, r))
        elif part.kind == "guitar" and part.role == "extra":  # 손이 오가는 순서가 있어 자리를 옮기지 않고 다른 주법으로
            out.append(replace(part, rows={**part.rows, "all": r.choice(guitar.PICKS)}))
        elif part.kind == "drum":  # 백비트는 두고 여린 장식음 · 림만
            out.append(_moved(part, _moves(r, {0, 4, 8, 12}, [part])))
        elif part.name == "Counter":
            line = r.choice((part.rows["all"], *LINES))
            out.append(replace(part, low=part.low + r.choice((-5, 0, 0, 4)), rows={**part.rows, "all": line}))
        elif part.kind == "chord":
            out.append(_chords(_moved(part, _moves(r, {0}, [part])), r))
        else:
            out.append(_moved(part, _moves(r, {0}, [part])))
    rows = {p.name: p.rows for p in out}
    return replace(sheet, parts=tuple(replace(p, rows=rows[p.follow]) if p.follow else p for p in out))


# 이은 구간에서 반주가 달라지는 길. 기타 · 벨의 표가 한두 마디 한 줄이라 곡 내내 그것만 되풀이했다: 한 악기가 네 마디마다 새로 치는 몫이 사람 곡 69%, 앱 41% (2026-12-31)
# same = 앞에서 치던 대로, turn = 치던 것과 새 줄을 번갈아, more = 촘촘히, less = 성기게
GROW = {"chorus": ("same", "turn", "turn", "more"), "verse2": ("same", "turn", "turn", "less"), "chorus2": ("same", "turn", "more"), "bridge": ("turn", "less"), "last": ("turn", "more", "more")}
FIGURES = {
    "less": (("1-----3---------", "2-----------1---"), ("1-------3-------", "2---------------"), ("....1---3-------", "2-------1-------"), ("1---2-----------", "3-----------....")),
    "turn": (("1...3...2...4...", "1...3...2.3.4..."), ("1..2..3.1..2..3.", "1..2..3.1..3.2.."), ("1..3..2...3..1..", "..2..3..1...2..."), ("..1...3...2...4.", "..1...3...4.3.2."), ("1..2..3...2.....", "3..2..1.....2...")),
    "more": (("1.2.3.4.3.2.3.4.", "1.2.3.4.5.4.3.2."), ("1.3.2.3.4.3.2.3.", "1.3.2.3.4.3.2.1."), ("1..3..2.1..3..4.", "1..3..2.4..3..2."), ("3.1.2.1.4.1.2.1.", "3.1.2.1.5.1.4.1.")),
}
SPARSE, SHORT_GATE = 2, .8  # 마디에 이만큼 넘게 치지 않거나 짧게 끊어 치는 줄은 리듬을 두고 음만 바꾼다 (길게 까는 현 · 뮤트 기타)
TURNED = ("132", "213", "231", "312", "321")
HIGHER = (3, 5)  # 반음. 화음은 자리바꿈만


def grown(sheet: Sheet, slot: str, kind: str, seed: str) -> Sheet:
    """이은 구간(slot, 밴드에게는 kind)에서 다르게 칠 반주 파트만 새 줄로. 베이스 · 킥과 맞물린 건반과 장르의 얼굴 리듬은 두고, 한 파트도 안 바뀔 수 있다"""
    def grow(part: Part, slot: str = slot) -> Part:
        r, at = Random(f"{seed}:{slot}:{part.name}"), kind if kind in part.rows else "all"
        picked = part.kind == "guitar" and part.role == "extra"
        way = r.choice(GROW.get(slot, ("same",)))
        if way == "same" and slot == "chorus2":  # 1절 후렴에서 치던 대로
            return grow(part, "chorus")
        if way == "same" or part.fixed or part.kind not in ("arp", "chord") and not picked or part.answer or not part.rows.get(at):
            return part
        if part.kind == "chord":
            return replace(part, low=part.low + r.choice(HIGHER)) if part.role == "extra" and not part.shape else part  # 패드는 올리면 메인과 같은 높이에서 반음으로 붙는다 (일곱 장르에서 370 -> 902박)
        old = part.rows[at]
        if sum(len(_read(row)) for row in old) <= SPARSE * len(old) or part.gate < SHORT_GATE:
            turned = str.maketrans("123", r.choice(TURNED))
            new = tuple(row.translate(turned) for row in old)
            return replace(part, rows={**part.rows, at: (*old, *new) if way == "turn" else new})
        new = r.choice([f for f in (guitar.PICKS if picked else FIGURES[way]) if f != old])
        return replace(part, rows={**part.rows, at: (old[0], new[0], old[-1], new[1]) if way == "turn" else new})
    return replace(sheet, parts=tuple(grow(p) for p in sheet.parts))


def unplugged(sheet: Sheet, seed: str) -> Sheet:
    """건반 자리를 통기타 한 대가 맡는다 (guitar.py). 화음을 찍던 자리에서 스트럼으로 치거나 손가락으로 뜯는다: 힙합처럼 반으로 세는 장르는 뜯기만, 나머지는 곡마다"""
    r = Random(f"{seed}:guitar")
    picks, only = r.choice(guitar.PICKS), sheet.half or r.random() < .35

    def swap(p: Part) -> Part:
        if p.role != "keys" or p.kind != "chord":
            return p
        rows = {k: tuple(guitar.strummed(x) for x in v) for k, v in p.rows.items()}
        rows = {"all": picks, "stop": rows.get("stop", rows["all"])} if only else {**rows, "verse": picks}
        return replace(p, kind="guitar", program=25, low=0, velocity=80, volume=72, rows=rows)
    return replace(sheet, parts=tuple(swap(p) for p in sheet.parts))


def pick(sheet: Sheet, seed: str, tune: list[Note]) -> str:
    """후보 씨앗 가운데 킥 · 베이스가 노래의 엇박과 가장 잘 만나는 것"""
    sung = {(int(n.start // 4), round(n.start % 4 * 4)) for n in tune if round(n.start % 4 * 4) % 4}
    if not sung or sheet.half:  # 힙합 표는 템포에 따라 한 마디가 두 줄이라 칸이 안 맞는다
        return f"{seed}:0"

    def meet(s: str) -> float:
        parts = [p for p in fresh(sheet, {"lock": s}).parts if p.name == "Kick" or p.role == "bass"]
        score = 0.0
        for p in parts:
            rows = [{i for i, *_ in _read(row) if i % 4} for row in p.rows["all"]]
            hits = [(b, i) for b in {b for b, _ in sung} for i in rows[b % len(rows)]]
            both = sum(h in sung for h in hits)
            score += 2 * both / max(1, len(hits) + len(sung))
        return score
    return max((f"{seed}:{k}" for k in range(2 if _sets(sheet) else TAKES)), key=meet)  # 묶음은 일곱뿐이라 많이 견주면 같은 노래는 늘 같은 것이 된다


__all__ = ["GROW", "fresh", "grown", "moves_for", "pick", "unplugged"]
