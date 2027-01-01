"""밴드에 더하는 악기: 곡마다 묶음(타악기 · 짧게 치는 악기 · 길게 까는 악기)에서 하나씩.

"악기 구성도 좀더 다양하고 많게 할수있엇으면 좋겠어" (2026-12-29) — 악기의 소리는 곡마다 달라도 편성(건반 · 패드 · 메인 루프 · 대선율)은 늘 같았다.
- 처음부터 끝까지 친다: 짧은 곡에서 넣고 빼지 않는다
- 조용하게, 성기게: 밴드 뒤에서 들리게 볼륨을 음원으로 재서 맞췄다 (음악 소리는 전체보다 14dB, 타악기는 17 ~ 20dB쯤 작게)
"""

from dataclasses import replace

from app.generate import guitar
from app.generate.sheet import Part

PERC, TOM, RIDE, OPEN = 63, 45, 51, 46
SAMPLED = 72  # 샘플팩 소리일 때의 볼륨: 샘플은 이미 서로 크기를 맞춰 튼다 (arrange._pack_sounds)
PICKED = 55  # 샘플팩 소리 사이의 뜯는 통기타. 그 자리의 샘플과 같은 크기 (-29.9 LUFS)


def _drum(name: str, low: int, volume: int, *rows: str) -> Part:
    return Part(name, "extra", "drum", low=low, volume=volume, velocity=88, rows={"all": rows, "stop": ()})


def _hit(name: str, program: int, low: int, volume: int, pan: int, *rows: str, voice: tuple[str, ...] = ("1", "3", "5"), gate: float = .6) -> Part:
    return Part(name, "extra", "chord", program=program, low=low, voice=voice, volume=volume, velocity=88, gate=gate, pan=pan, rows={"all": rows, "stop": ()})


def _line(name: str, program: int, low: int, volume: int, pan: int, *rows: str, gate: float = .85, sample: str = "") -> Part:
    return Part(name, "extra", "arp", program=program, low=low, volume=volume, velocity=80, gate=gate, pan=pan, sample=sample, rows={"all": rows, "stop": ()})


def _picked(name: str) -> Part:
    """통기타는 손가락으로 뜯는다 (guitar.py). 숫자 줄로 찍으면 같은 음을 바로 또 치는 것이 35%, 다음 음까지 울리는 음이 0% — 사람 통기타 384줄은 1% · 91%였다 ("그멜로디자체가 좀 별로", 2027-01-01)"""
    return Part(name, "extra", "guitar", program=25, low=2, volume=68, velocity=80, pan=-30, rows={"all": guitar.PICKS[0], "stop": ()})


CHOIR = _hit("Choir", 52, 60, 80, 0, "x---------------", voice=("1", "5"), gate=1.0)
HIGH = _line("High Strings", 49, 74, 80, -30, "3---------------", "1---------------", "2---------------", "1---------------", gate=1.0)
CHIME = _line("Music Box", 10, 79, 80, 34, "1-----------3---", "................", "2-----------1---", "................", sample="11")  # 오르골 · 종 · 칼림바와 닮은 샘플은 드물어 벨 · 마림바를 닮은 것으로
RIDES = _drum("Ride", RIDE, 115, "..o...o...o...o.", "..o...o...o..oo.")
TOMS = _drum("Toms", TOM, 88, "..............o.", "..........o..oo.", "..............o.", "......o...o.o.oo")
PERCS = _drum("Perc", PERC, 125, "...o......o.....", "...o..o......o..")
OPENS = _drum("Open Hat", OPEN, 120, "......o.........", "......o.......o.")
BRASS = _hit("Brass", 61, 55, 83, 20, "x...............", "................", "x..x............", "..............x.")
MARIMBA = _line("Marimba", 12, 67, 77, 30, "1..2..3...2..1..", "1..2..3...3.2...")
ORGAN = _hit("Organ", 17, 60, 72, 24, "..x...x...x.....", "..x...x.....x...")
MUTED = _line("Muted Guitar", 28, 55, 63, -32, "1.1..1.1.1..1.1.", "1.1..1.1.1.2..1.", gate=.5)

# "드릴에는 스트링루프 총소리 이런게많이들어가고 808이랑 리드베이스같이나오는것도 많으니까" (2026-12-29). 셋 중 둘꼴로 들어간다
NONE = Part("", "extra", "drum", rows={})
GUNSHOTS = tuple(Part("Gunshot", "extra", "line", program=127, low=48, volume=78, velocity=104, gate=1.0, pan=pan, fixed=True, rows={"all": rows, "stop": ()}) for pan, rows in (
    (16, ("................", "............R---", "................", "................")),
    (-16, ("R---............", "................", "................", "..........R---..")),
    (12, ("................", "......R---......", "................", "............R-R-"))))
# 808은 한 옥타브 아래(low=24)라 낮은 소리가 겹치지 않는다
LEAD_BASS = Part("Lead Bass", "extra", "line", program=87, low=36, volume=90, velocity=98, gate=.95, slide=True, fixed=True, follow="808", rows={})

# 발라드 · 어쿠스틱 팝: 녹음된 현 · 호른 · 하프로 길게 (arrange.RECORDED)
CELLO = _line("Cello", 42, 48, 84, 22, "1---------------", "2---------------", "1---------------", "3-------2-------", gate=1.0)
HORN = _hit("Horn", 60, 55, 70, -24, "x---------------", voice=("1", "5"), gate=1.0)
VIOLIN = _line("Violin", 40, 72, 76, -28, "3---------------", "2-------3-------", "4---------------", "3---------------", gate=1.0)
HARP = _line("Harp", 46, 64, 84, 28, "1-2-3-4---------", "................", "1-2-3-4-5-------", "................", gate=1.0)

EXTRAS: dict[str, tuple[tuple[Part, ...], ...]] = {
    "kpop": ((PERCS, RIDES, TOMS), (BRASS, MUTED, ORGAN, MARIMBA), (CHOIR, HIGH, CHIME)),
    "pop": ((PERCS, RIDES, TOMS), (MARIMBA, ORGAN, BRASS, _picked("Banjo Pick")), (CHOIR, HIGH, CHIME)),
    "rnb": ((PERCS, OPENS, TOMS), (MUTED, ORGAN, _line("Vibraphone", 11, 67, 82, 30, "....1..2........", "..........3.2.1.")), (CHOIR, HIGH, CHIME)),
    "trap": ((PERCS, OPENS, TOMS), (BRASS, _line("Pizzicato", 45, 62, 76, 30, "1..2..3...2.....", "1..2..3.....1..."), _picked("Steel Guitar")),
             (CHOIR, HIGH, CHIME)),
    "house": ((RIDES, TOMS), (ORGAN, MARIMBA, BRASS, _hit("Cut Guitar", 27, 62, 71, -30, "..x..x....x..x..", "..x..x....x.x...", gate=.4)), (CHOIR, HIGH, CHIME)),
    # 드릴: 짧게 끊는 낮은 현 · 첫 박을 때리는 금관 · 합창 · 멀리서 울리는 종
    "drill": ((PERCS, OPENS, TOMS),
              (_hit("Staccato Strings", 48, 55, 94, -28, "x...x...x...x...", "x...x...x.x.x...", voice=("1", "5"), gate=.45),
               _line("Cello", 42, 48, 102, 24, "1.1.1.1.2.2.1.1.", "1.1.1.1.3.3.2.2.", gate=.55),
               _line("Pizzicato", 45, 62, 76, 30, "1.2.3.2.1.2.3.2.", "1.2.3.2.1.......", gate=.6), BRASS),
              (CHOIR, replace(HIGH, name="Strings", low=60), _line("Church Bell", 14, 60, 95, 30, "1---------------", "................", "................", "................", gate=1.0, sample="11")),
              (*GUNSHOTS, NONE), (LEAD_BASS, LEAD_BASS, NONE)),
    # 힙합의 갈래: 스트링 · 오르골을 닮은 샘플은 흉내 소리뿐이라("촌스러운데", [듣기129]) 길게 까는 묶음은 신스 층(stack.py)에 맡긴다
    "melodic": ((PERCS, OPENS, TOMS), (_line("Pizzicato", 45, 62, 76, 30, "1..2..3...2.....", "1..2..3.....1..."), _line("Vibraphone", 11, 67, 82, 30, "....1..2........", "..........3.2.1."), _picked("Steel Guitar"))),
    "rage": ((PERCS, OPENS, RIDES), (BRASS, ORGAN)),
    "plugg": ((PERCS, OPENS, TOMS), (MARIMBA, _line("Vibraphone", 11, 67, 82, 30, "....1..2........", "..........3.2.1."), MUTED)),
    "boombap": ((PERCS, RIDES, OPENS), (BRASS, MUTED, ORGAN, _line("Pizzicato", 45, 62, 76, 30, "1..2..3...2.....", "1..2..3.....1..."))),
    "jersey": ((RIDES, TOMS, PERCS), (BRASS, MARIMBA, ORGAN)),
    "reggaeton": ((RIDES, TOMS, OPENS), (MARIMBA, BRASS, _picked("Steel Guitar"), _hit("Accordion", 21, 60, 72, 24, "......x-......x-", "......x-....x-..")),
                  (CHOIR, HIGH, CHIME)),
    "afrobeats": ((RIDES, TOMS, OPENS), (MARIMBA, BRASS, ORGAN, _line("Kalimba", 108, 67, 79, 30, "1..3..2...3..1..", "..2..3..1...2...", sample="12")), (CHOIR, HIGH, CHIME)),
    # K-POP · 팝 · R&B · 하우스의 갈래 (kinds.py)
    "kpop_hiphop": ((PERCS, OPENS, RIDES), (BRASS, ORGAN, MARIMBA)),
    "synthpop": ((PERCS, RIDES), (MARIMBA, MUTED, BRASS)),
    "ballad": ((RIDES, TOMS), (CELLO, HORN), (VIOLIN, HARP)),
    "acoustic": ((PERCS, TOMS), (CELLO, HARP, MARIMBA)),
    "trapsoul": ((PERCS, OPENS), (MUTED, MARIMBA, _line("Vibraphone", 11, 67, 82, 30, "....1..2........", "..........3.2.1."))),
    "neosoul": ((PERCS, OPENS), (MUTED, ORGAN, BRASS)),
    "deephouse": ((PERCS, RIDES, TOMS), (ORGAN, MARIMBA, MUTED)),
    "techhouse": ((RIDES, PERCS, TOMS), (ORGAN, MARIMBA, BRASS)),
    "amapiano": ((PERCS, OPENS, TOMS), (ORGAN, BRASS, _line("Kalimba", 108, 67, 79, 30, "1..3..2...3..1..", "..2..3..1...2...", sample="12"))),
    "ukgarage": ((PERCS, RIDES, TOMS), (ORGAN, MARIMBA, BRASS)),
    "traprock": ((PERCS, RIDES, TOMS), (CELLO, ORGAN)),
}

__all__ = ["EXTRAS", "PICKED", "SAMPLED"]
