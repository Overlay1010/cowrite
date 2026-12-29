"""K-POP · 팝 · R&B · 하우스의 갈래와 트랩 록 (글자의 뜻은 sheet.py). 힙합의 갈래는 hiphop.py.

"힙합뿐만아니라 다른장르도 여러가지있는거아니야??" (2026-12-29). 뼈대는 공개된 설명과 사람이 찍은 미디에서 센 자리에 맞추고 줄은 직접 썼다 (devlog v0.4 "다른 장르의 갈래").
- K-POP 힙합 댄스: 벌스는 808과 킥만 남기고 후렴에서 금관처럼 찍는 신스와 떼창 자리. 프리는 손뼉으로 몰다가 후렴에서 반으로 느려진다
- 신스팝: 박마다 킥, 8분으로 구르는 신스 베이스, 아르페지오
- 발라드: 두 손 피아노(8분으로 펼친 화음)와 현. 드럼은 1 · 3박 킥, 2 · 4박 스네어 (Lakh 890곡)
- 어쿠스틱 팝: 좌우로 벌린 어쿠스틱 기타 둘이 긁는다 (947곡의 기타 자리)
- 트랩소울: 반으로 느린 3박 스네어, 잘게 구르는 햇, 미끄러지는 808, 9음까지 쌓은 전자 피아노
- 네오소울: 늦게 떨어지는 스네어, 두 손 전자 피아노, 킥에 붙은 베이스
- 딥 하우스: 킥 사이의 베이스, m7 화음, 늘 깔린 패드 · 테크 하우스: 베이스가 얼굴, 화음은 한두 번만
- 아마피아노: 여린 킥, 쉼 없는 셰이커, 로그 드럼이 베이스 (두 마디씩 묻고 답한다)
- UK 개러지: 킥이 첫 박과 11번째 칸뿐인 투스텝
- 트랩 록: "드럼은 트랩드럼으로하고 반주는 록으로하고" (2026-12-29) — 트랩 드럼 · 808. 벌스는 뜯는 기타, 훅은 길게 울리는 디스토션 기타 둘과 어쿠스틱 스트럼
"""

from dataclasses import replace

from app.generate.sheet import CLAP, COUNTER, HAT, KICK, RIM, SNARE, VOX, Part, Sheet

CONGA, SHAKER, OPEN, TOM = 63, 44, 46, 45

def _pad(program: int = 89, volume: int = 70, voice: tuple[str, ...] = ("1", "5"), **tone: int) -> Part:
    return Part("Pad", "pad", "chord", program=program, low=52, voice=voice, volume=volume, velocity=70, gate=1.0,
                tone={"bright": 2, "slow": 3, "moving": 3, "wide": 5, "rough": 1, **tone}, rows={"all": ("x---------------",)})

KPOP_HIPHOP = Sheet("K-POP 힙합 밴드", kit=25, half=True, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=106, velocity=116, rows={
        "all": ("X..x..x.........", "X.....x...x..x..", "X..x..x.........", "X..x..x...x.x..."),
        "verse": ("X.....x.........", "X.........x....."), "pre": ("X.......X.......",),
        "fill": ("X..x..x.........",), "stop": ("X..x..x.........",)}),
    Part("Clap", "drums", "drum", low=CLAP, volume=106, velocity=110, rows={
        "all": ("........x.......", "........x.......", "........x.......", "........x...x.x."), "verse": ("........x.......",),
        "pre": ("....x.......x...",) * 4 + ("....x.......x...", "....x.......x...", "x...x...x...x...", "x.x.x.x.xxxxxxxx")}),
    Part("Snare", "drums", "drum", low=SNARE, volume=88, velocity=98, rows={
        "all": ("........x.......", "........x......g"), "verse": ("........o.......",), "pre": ("....o.......o...",), "fill": ("........x..x.xxx", "........x.xxrrrr")}),
    Part("Toms", "drums", "drum", low=TOM, volume=96, velocity=96, rows={"all": ("................", "..........o..o..", "................", "............x.xx"), "verse": ("............o.o.", "................")}),
    Part("Hats", "drums", "drum", low=HAT, volume=100, velocity=84, rows={
        "all": ("x.x.x.x.x.x.x.x.", "x.x.x.x.x.xrx.+.", "x.x.x.x.x.x.x.x.", "x.x.x.t.x.x.xrr."), "verse": ("x...x...x...x...", "x...x...x...x.x."), "pre": ("x.x.x.x.x.x.x.x.",)}),
    Part("808", "bass", "line", program=38, low=26, volume=106, velocity=112, gate=.92, slide=True, sample="808", tone={"bright": 3, "long": 4, "rough": 3}, rows={
        "all": ("R--R--R---------", "R-----R---R--O--", "R--R--R---------", "R--R--R---R-5->."),
        "verse": ("R-----R---------", "R---------R---5-"), "pre": ("R-------R-------",), "fill": ("R--R--R---------",), "stop": ("R--R--R---------",)}),
    Part("Brass Stab", "keys", "chord", program=62, low=57, voice=("1", "3", "5"), volume=72, velocity=96, gate=.6, rows={
        "all": ("x..x..x.........", "..........x..x..", "x..x..x.........", "..........x.x-.."), "verse": ("x-..............", "................"), "pre": ("x-------x-------",), "stop": ("x..x..x.........",)}),
    Part("Pluck", "arp", "arp", program=81, low=69, volume=66, velocity=80, gate=.8, pan=22, sample="pluck", rows={"all": ("1.3.2.1.1.3.2.1.",)}),
    _pad(90, 62, bright=3, rough=3), replace(COUNTER, program=81, volume=80),
    replace(VOX, rows={**VOX.rows, "all": ("................", "........2-2-3-..", "................", "........2-2-1-1-")}),
))

SYNTHPOP = Sheet("신스팝 밴드", kit=24, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=106, velocity=112, rows={
        "all": ("X...X...X...X...",) * 3 + ("X...X...X...X.x.",), "verse": ("X.......X.......", "X.......X.x....."),
        "pre": ("X.......X.......",) * 4 + ("X...X...X...X...",) * 4, "fill": ("X...X...X.......",), "stop": ("X...X...X.......",)}),
    Part("Snare", "drums", "drum", low=SNARE, volume=104, velocity=106, rows={
        "all": ("....x.......x...",), "pre": ("....x.......x...",) * 7 + ("....x...x.x.xxxx",), "fill": ("....x.......xxxx", "....x..x..x.x.xx"), "stop": ("....x...x.......",)}),
    Part("Clap", "drums", "drum", low=CLAP, volume=84, velocity=94, rows={"all": ("....x.......x...",), "verse": ("....o.......o...",), "stop": ("....x...x.......",)}),
    Part("Hats", "drums", "drum", low=HAT, volume=108, velocity=82, rows={
        "all": ("xo+oxo+oxo+oxo+o",), "verse": ("xoxoxoxoxoxoxoxo", "xoxoxoxoxoxoxo+o"), "stop": ("xo+oxo+ox.......",)}),
    Part("Toms", "drums", "drum", low=TOM, volume=90, velocity=90, rows={"all": ("................", "................", "................", "..........o.oo.."), "stop": ()}),
    Part("Bass", "bass", "line", program=38, low=28, volume=98, velocity=102, gate=.7, rows={
        "all": ("R.R.R.R.R.R.R.R.", "R.R.R.R.R.R.O.O."), "verse": ("R-....R-..R-....", "R-....R-..5-...>"), "stop": ("R.R.R.R.R.......",)}),
    Part("Keys", "keys", "chord", program=90, low=57, voice=("1", "3", "5"), volume=72, velocity=86, gate=.8, pan=-14, rows={
        "all": ("x-----x---x-----", "x-----x---x-x---"), "verse": ("x---------------",), "stop": ("x-----x-x.......",)}),
    Part("Pluck", "arp", "arp", program=81, low=69, volume=66, velocity=78, gate=.7, pan=24, sample="pluck", rows={"all": ("1.2.3.2.1.2.3.2.",)}),
    _pad(90, 70, ("1", "3", "5"), bright=3, slow=2, rough=2), replace(COUNTER, program=81, volume=86), VOX,
), sets=({},
    {"Bass": ("RRRRRRRRRRRRRRRR", "RRRRRRRRRRRROOOO"), "Keys": ("x---x---x---x---", "x---x---x---x-x-")},
    {"Bass": ("R.O.R.O.R.O.R.O.", "R.O.R.O.5.O.5.7>"), "Keys": ("x-..x-..x-x-..x-", "x-..x-..x-x-x---")},
    {"Bass": ("R.RRR.RRR.RRR.RR", "R.RRR.RRR.RR5.77"), "Keys": ("x-------x-------", "x-------x---x---")},
    {"Bass": ("R-RRR-RRR-RRR-O.", "R-RRR-RRR-RR5-O."), "Keys": ("..x-..x-..x-..x-", "..x-..x-..x-x---")},
    {"Bass": ("R.R.R.R.R.R.R.O.", "R.R.R.R.5.5.5.7>"), "Keys": ("x--x--x-x-------", "x--x--x-x--x--x-")},
    {"Bass": ("R..RR..RR..RR.O.", "R..RR..RR..R5.O."), "Keys": ("x-....x-x-....x-", "x-....x-x---x---")}))

BALLAD = Sheet("발라드 밴드", kit=0, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=98, velocity=100, rows={
        "all": ("X......xx.......", "X.....x.x.....x.", "X......xx.......", "X.....x.x......."),
        "verse": ("X.......x.......", "X.......x......."), "pre": ("X.......x.......",) * 4 + ("X.....x.x.......",) * 4, "fill": ("X.......x.......",), "stop": ("X.......x.......",)}),
    Part("Snare", "drums", "drum", low=SNARE, volume=96, velocity=96, rows={
        "all": ("....x.......x...", "....x.......x..g"), "verse": ("....o.......o...",), "fill": ("....x.......xoxx", "....x...o.o.xxxx"), "stop": ("....x...........",)}),
    Part("Hats", "drums", "drum", low=HAT, volume=96, velocity=72, rows={
        "all": ("x.o.x.oox.o.x.o.", "x.oox.+.x.oox.+."), "verse": ("x...o...x...o...", "x...o...x...o.o."), "stop": ("x.o.x...........",)}),
    Part("Bass", "bass", "line", program=33, low=28, volume=106, velocity=92, gate=.96, rows={
        "all": ("R------RR-----5-", "R-----R-R-----7-", "R------RR-----5-", "R-----R-R---5-->"),
        "verse": ("R---------------", "R-------R------>"), "pre": ("R-------R-------",), "stop": ("R-------R.......",)}),
    Part("Piano", "keys", "arp", program=0, low=55, voice=("1", "3", "5"), volume=88, velocity=78, gate=1.0, rows={"all": ("1-2-3-4-3-2-3-2-",)}),
    Part("Harp", "arp", "arp", program=46, low=67, volume=84, velocity=72, gate=1.0, pan=24, rows={"all": ("1-2-3-2-1-2-3-2-",)}),
    _pad(48, 92, ("1", "3", "5"), slow=4), replace(COUNTER, program=40, volume=78), VOX,
))

# 통기타 두 대: 벌스는 왼쪽이 손가락으로 뜯고 오른쪽은 마디마다 한 번 훑는다. 후렴은 둘 다 스트럼, 카포 자리가 달라 같은 코드가 다른 높이에서 울린다 (글자는 guitar.py)
STRUMMED = Part("Strum Guitar", "keys", "guitar", program=25, low=0, volume=67, velocity=80, pan=-42, rows={
    "all": ("B---D-U---U-D-U-",), "verse": ("P---t-2-T-3-t-1-",), "pre": ("B-------D---U-U-", "B-------D-U-D-U-"), "stop": ("B---D-U-#.......",)})
PICKS = (  # 네 박에 엄지가 굵은 줄을 오가는 것(트래비스)부터 차례로 펼치는 것까지
    ("P---t-2-T-3-t-1-", "T---t-2-T-h-t-1-"), ("T-3-2-1-2-3-2-3-", "T-3-2-1-t-h-1-2-"), ("P---3-2-t---3-2-", "P---3-2-t-h-1-2-"),
    ("T-3-2-1-t-3-2-1-", "T-h-2-1-t-3-2-1-"), ("P-3-2-3-t-3-2-3-", "P-3-2-3-t-3-1-2-"), ("T---3-2-1---2-3-", "T---h-1-2---3-2-"))


def _strums(kick: tuple[str, ...], bass: tuple[str, ...], strum: tuple[str, ...]) -> list[dict[str, tuple[str, ...]]]:
    return [{"Kick": kick, "Bass": bass, "Strum Guitar": strum, "Strum Guitar R": strum, "Strum Guitar/verse": p} for p in PICKS]


ACOUSTIC = Sheet("어쿠스틱 팝 밴드", kit=0, swing=.02, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=100, velocity=100, rows={
        "all": ("X.....x.x.......", "X.....x.x.....x."), "verse": ("X.......x.......",), "pre": ("X.......x.......",) * 4 + ("X.....x.x.......",) * 4, "fill": ("X.....x.x.......",), "stop": ("X.....x.x.......",)}),
    Part("Snare", "drums", "drum", low=SNARE, volume=90, velocity=90, rows={"all": ("....x.......x...", "....x....g..x..."), "verse": ("....o.......o...",), "fill": ("....x.......xoxx", "....x..o..o.x.xx"), "stop": ("....x...........",)}),
    Part("Clap", "drums", "drum", low=CLAP, volume=72, velocity=82, rows={"all": ("....x.......x...",), "verse": ("............o...",), "stop": ("....x...........",)}),
    Part("Hats", "drums", "drum", low=HAT, volume=92, velocity=72, rows={"all": ("x.oox.o.x.oox.o.", "x.oox.+.x.oox.+."), "verse": ("x...o...x...o...",), "stop": ("x.o.x...........",)}),
    Part("Shaker", "drums", "drum", low=SHAKER, volume=74, velocity=70, rows={"all": ("o.xoo.xoo.xoo.xo",)}),
    Part("Bass", "bass", "line", program=33, low=28, volume=106, velocity=94, gate=.92, rows={
        "all": ("R-----R-R-------", "R-----R-R---5-->"), "verse": ("R-------R-------", "R-------R-----5-"), "stop": ("R-----R-R.......",)}),
    STRUMMED, replace(STRUMMED, name="Strum Guitar R", low=5, velocity=76, late=.015, pan=42, rows={**STRUMMED.rows, "verse": ("D---------------",)}),
    Part("Picked Guitar", "arp", "arp", program=24, low=64, volume=86, velocity=74, gate=.95, ring=True, rows={"all": ("1.2.3.2.4.2.3.2.",)}),
    _pad(48, 66, ("1", "5"), slow=4), replace(COUNTER, program=40, volume=72), VOX,
), sets=(
    *_strums(("X.....x.x.......", "X.....x.x.....x."), ("R-----R-R-------", "R-----R-R---5-->"), ("B---D-U---U-D-U-", "B---D-U---U-D-UU")),
    *_strums(("X.......X.......", "X.......X.....x."), ("R-------R-------", "R-------R---5-7-"), ("B---D-U-B---D-U-", "B---D-U-B-U-D-U-")),
    *_strums(("X.....x...x.....", "X.....x...x....."), ("R-----R---R-----", "R-----R---R-5---"), ("B-----U---U---U-", "B-----U---U-D-U-")),
    *_strums(("X......xx.......", "X......xx.....x."), ("R------RR-------", "R------RR-----5-"), ("B---#--UD---#--U", "B---#--UD---#-UU")),
    *_strums(("X...X...X...X...", "X...X...X...X..."), ("R---R---R---R---", "R---R---R---5---"), ("B-U-D-U-B-U-D-U-", "B-U-D-UUB-U-D-UU")),
    *_strums(("X.....x.x.....x.", "X.....x.x..x...."), ("R-----R-R-----R-", "R-----R-R--5----"), ("B---#-U-B---#-U-", "B---#-U-B-U-#-U-")),
    *_strums(("X..x....X..x....", "X..x....X..x..x."), ("R--R----R--R----", "R--R----R--R--5-"), ("B--UD-U-B--UD-U-", "B--UD-U-B--UD-UU"))))

TRAPSOUL = Sheet("트랩소울 밴드", kit=25, half=True, sounds={KICK: "kick_soft"}, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=98, velocity=104, rows={
        "all": ("X.........x.....", "X..x......x.....", "X.........x..x..", "X.....x...x....."), "verse": ("X...............", "X.........x....."),
        "pre": ("X...............",) * 4 + ("X.........x.....",) * 4, "fill": ("X.........x.....",), "stop": ("X..x............",)}),
    Part("Snare", "drums", "drum", low=SNARE, volume=98, velocity=98, late=.015, rows={
        "all": ("........x.......", "........x.....g."), "verse": ("........x.......",), "fill": ("........x...o.xx", "........x..o.oxx")}),
    Part("Rim", "drums", "drum", low=RIM, volume=74, velocity=80, rows={"all": ("......o.....o...", "...o......o.....")}),
    Part("Hats", "drums", "drum", low=HAT, volume=100, velocity=76, rows={
        "all": ("x.x.x.xrx.x.x.x.", "x.x.t.x.x.x.xrr.", "x.x.x.xrx.x.x.x.", "x.xrx.x.x.x.rrrr"), "verse": ("x...x...x...x...", "x...x...x...xrx."), "pre": ("x...x...x...x...",) * 4 + ("x.x.x.x.x.x.xrx.",) * 4}),
    Part("808", "bass", "line", program=38, low=26, volume=102, velocity=102, gate=.98, slide=True, sample="808", tone={"long": 5, "bright": 1}, rows={
        "all": ("R---------R-----", "R--R------R---5-", "R---------R--O--", "R-----R---R---->"), "verse": ("R---------------", "R---------R-----"),
        "pre": ("R---------------",) * 4 + ("R---------R-----",) * 4, "fill": ("R---------R-----",), "stop": ("R--R------------",)}),
    Part("Soft Keys", "keys", "chord", program=4, low=55, voice=("3", "5", "7", "9"), volume=70, velocity=76, gate=.97, strum=.02, pan=-12, rows={
        "all": ("x---------x-----", "x-------------x-"), "verse": ("x---------------",)}),
    Part("Clean Guitar", "arp", "arp", program=27, low=64, voice=("1", "3", "5", "7"), volume=82, velocity=72, gate=.95, ring=True, pan=26, rows={"all": ("1---3---2---4---",)}),
    _pad(89, 78, ("1", "5", "7"), slow=4, moving=4), COUNTER,
    replace(VOX, rows={**VOX.rows, "all": ("............3-2-", "................", "......1---2-....", "................")}),
))

NEOSOUL = Sheet("네오소울 밴드", kit=24, swing=.05, sounds={SNARE: "snare_soft", KICK: "kick_soft"}, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=104, velocity=104, rows={
        "all": ("X.x....x..x.....", "X......x..x..x..", "X.x....x..x.....", "X..x...x..x....."), "verse": ("X......x..x.....", "X.........x....."),
        "pre": ("X.......x.......",) * 4 + ("X......x..x.....",) * 4, "fill": ("X......x..x.....",), "stop": ("X......x........",)}),
    Part("Snare", "drums", "drum", low=SNARE, volume=106, velocity=98, late=.04, rows={
        "all": (".g..x..g.g..x...", "....x..g.g..x.g."), "verse": ("....x.......x...", "....x....g..x..."), "fill": ("....x..g.go.x.oo", "....x..g..o.x.xx"), "stop": ("....x...........",)}),
    Part("Hats", "drums", "drum", low=HAT, volume=106, velocity=74, late=.01, rows={
        "all": ("x.oox.o.xoo.x.+.", "x.o.x.oox.+.x.oo"), "verse": ("x.o.x.o.x.o.x.o.",), "stop": ("x.o.x...........",)}),
    Part("Rim", "drums", "drum", low=RIM, volume=66, velocity=74, rows={"all": ("...o......o.....", "......o....o....")}),
    Part("Bass", "bass", "line", program=33, low=28, volume=112, velocity=98, gate=.9, late=.015, slide=True, rows={
        "all": ("R-R----R--5-.7O.", "R------R--5--7->", "R-R----R--5-.7O.", "R--O---R--5-7-.>"), "verse": ("R------R--5-----", "R---------5--7->"), "stop": ("R------R........",)}),
    Part("Electric Piano", "keys", "chord", program=4, low=55, voice=("3", "5", "7", "9"), volume=68, velocity=80, gate=.95, strum=.02, late=.015, rows={"all": ("x-----.x--------", "x-----..x---o---")}),
    Part("Clean Guitar", "arp", "arp", program=27, low=64, voice=("1", "3", "5", "7"), volume=84, velocity=72, gate=.9, pan=28, answer=True, rows={"all": ("....4.3.2-1.3--.",)}),
    _pad(89, 60), replace(COUNTER, volume=72), VOX,
))

FLOOR = {"all": ("X...X...X...X...",), "pre": ("X...X...X...X...",) * 3 + ("X...X...........",) + ("X...X...X...X...",) * 4, "stop": ("X...X...X.......",), "fill": ("X...X...X.......", "X...X...X...X..x")}
DEEPHOUSE = Sheet("딥 하우스 밴드", kit=26, swing=.03, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=104, velocity=108, rows=FLOOR),
    Part("Clap", "drums", "drum", low=CLAP, volume=88, velocity=94, rows={"all": ("....x.......x...",), "fill": ("....x.......x..x", "....x.......x.xx"), "stop": ("....x...x.......",)}),
    Part("Rim", "drums", "drum", low=RIM, volume=78, velocity=78, rows={"all": ("...o......o..o..", "...o...o..o.....")}),
    Part("Shaker", "drums", "drum", low=SHAKER, volume=84, velocity=68, late=.02, rows={"all": ("xoxoxoxoxoxoxoxo",), "verse": ("..o...o...o...o.",)}),
    Part("Hats", "drums", "drum", low=HAT, volume=100, velocity=82, rows={"all": ("..+o..+o..+o..+o", "..+o..+o..+o..+x"), "verse": ("..x...x...x...x.", "..x...x...x..ox."), "stop": ("..+...+.........",)}),
    Part("Bass", "bass", "line", program=38, low=28, volume=102, velocity=100, gate=.9, tone={"bright": 1}, rows={
        "all": ("..R--.R-..R-..O.", "..R--.R-..5-..7>"), "verse": ("..R-..R-..R-....", "..R-..R-..5-...."), "stop": ("..R-..R.........",)}),
    Part("Stab", "keys", "chord", program=4, low=55, voice=("3", "5", "7", "9"), volume=76, velocity=82, gate=.8, pan=-10, rows={
        "all": ("...x--....x-....", "...x--....x-..x-"), "verse": ("x-------........",), "stop": ("...x--..........",)}),
    Part("Pluck", "arp", "arp", program=81, low=67, volume=64, velocity=74, gate=.8, pan=24, sample="pluck", rows={"all": ("1..3..2...1..3..",)}),
    _pad(89, 80, ("1", "5", "7"), slow=4, moving=4), replace(COUNTER, volume=78), VOX,
), sets=({},
    {"Bass": (".R-..R-..R-..R-.", ".R-..R-..5-..7.>"), "Stab": ("x-----x---......", "x-----x---..x-..")},
    {"Bass": ("..R...R--.R...O.", "..R...R--.5...7>"), "Stab": ("..x-..x-......x-", "..x-..x-..x-....")},
    {"Bass": ("..RR-.....RR-.O.", "..RR-.....55-.7>"), "Stab": ("x--x--......x---", "x--x--....x-x---")},
    {"Bass": ("..R-..R-.R-..R-.", "..R-..R-.5-..7.>"), "Stab": ("......x---..x---", "......x---..x-x-")},
    {"Bass": ("...R--R...R--.O.", "...R--R...5--.7>"), "Stab": ("x---..x---......", "x---..x---..x-x-")},
    {"Bass": ("..R---....R-R-..", "..R---....5-7-.>"), "Stab": ("...x-..x-....x--", "...x-..x-..x-x--")}))

TECHHOUSE = Sheet("테크 하우스 밴드", kit=26, swing=.05, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=110, velocity=116, rows=FLOOR),
    Part("Clap", "drums", "drum", low=CLAP, volume=98, velocity=102, rows={"all": ("....x.......x...",), "pre": ("....x.......x...",) * 7 + ("x.x.x.x.xxxxxxxx",), "fill": ("....x.......xxxx", "....x..x..x.xxxx"), "stop": ("....x...x.......",)}),
    Part("Snare", "drums", "drum", low=SNARE, volume=66, velocity=80, rows={"all": ("....o..g.g..o..g", "....o..g..g.o..."), "fill": ("........oooooooo", "....o...o.o.oooo"), "stop": ()}),
    Part("Conga", "drums", "drum", low=CONGA, volume=112, velocity=98, rows={"all": ("..o..o....oo..o.", "..o..o..o..o..o."), "verse": ("..o.......o.....",)}),
    Part("Shaker", "drums", "drum", low=SHAKER, volume=88, velocity=70, rows={"all": ("oxoxoxoxoxoxoxox",)}),
    Part("Hats", "drums", "drum", low=HAT, volume=106, velocity=88, rows={"all": ("x.+ox.+ox.+ox.+o",), "verse": ("..+...+...+...+.",), "stop": ("..+...+.........",)}),
    Part("Bass", "bass", "line", program=38, low=28, volume=108, velocity=110, gate=.75, slide=True, tone={"rough": 3, "bright": 3}, rows={
        "all": ("..RR.R..O.RR.R..", "..RR.R..O.R.7.O."), "verse": ("..R..R....R..R..", "..R..R....R...7."), "stop": ("..RR.R..........",)}),
    Part("Stab", "keys", "chord", program=4, low=57, voice=("1", "3", "5", "7"), volume=70, velocity=88, gate=.5, pan=-8, rows={
        "all": ("......x.........", "......x......x.."), "verse": ("......x.........", "................"), "stop": ("......x.........",)}),
    Part("Pluck", "arp", "arp", program=81, low=69, volume=64, velocity=78, gate=.5, pan=20, sample="pluck", rows={"all": ("1..1..3....1..2.",)}),
    _pad(89, 58, bright=1), replace(COUNTER, program=81, volume=74),
    replace(VOX, rows={**VOX.rows, "all": ("................", "..........1.1.3.", "................", "............2-1-")}),
), sets=({},
    {"Bass": ("..R.O.R...R.O.7.", "..R.O.R...R.7.O."), "Stab": ("...x............", "...x.........x..")},
    {"Bass": (".R.R..RR.R.R..O.", ".R.R..RR.R.R7.O."), "Stab": ("..........x.....", "..x.......x.....")},
    {"Bass": ("..R..RR...R..RO.", "..R..RR...7..5>."), "Stab": ("x..x............", "x..x......x.....")},
    {"Bass": ("...R.R.O...R.R.O", "...R.R.O...5.7.O"), "Stab": ("......x..x......", "......x..x....x.")},
    {"Bass": ("..RR..RR..RR..O-", "..RR..RR..77..O-"), "Stab": (".............x..", ".....x.......x..")},
    {"Bass": (".RR..R-..RR..R7.", ".RR..R-..RR..O7."), "Stab": ("..x...x.........", "..x...x...x.....")}))

AMAPIANO = Sheet("아마피아노 밴드", kit=24, swing=.025, sounds={KICK: "kick_soft"}, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=92, velocity=94, rows=FLOOR),
    Part("Snare", "drums", "drum", low=SNARE, volume=78, velocity=84, rows={"all": ("....x.......x...", "....x..g....x.g."), "verse": ("............o...",), "fill": ("....x..o..o.x.oo", "....x..x..x.x..x"), "stop": ()}),
    Part("Rim", "drums", "drum", low=RIM, volume=88, velocity=86, rows={"all": ("...x..x....x..x.", "...x..x...x..x.."), "verse": ("...o..o....o....",)}),
    Part("Conga", "drums", "drum", low=CONGA, volume=110, velocity=94, rows={"all": (".......o..o....o", "..o....o..o..o.."), "verse": (".......o........", "..........o..o..")}),
    Part("Shaker", "drums", "drum", low=SHAKER, volume=100, velocity=80, rows={"all": ("xoxoxoxoxoxoxoxo",)}),
    Part("Hats", "drums", "drum", low=HAT, volume=92, velocity=76, rows={"all": ("..+o..+...+o..+.", "..+...+o..+..o+o"), "verse": ("..o...o...o...o.", "..o...o...o..oo."), "stop": ("..+...+.........",)}),
    # 로그 드럼: 두 마디 묻고 두 마디 답한다
    Part("Log Bass", "bass", "line", program=38, low=31, volume=112, velocity=110, gate=.9, slide=True, sample="log", tone={"rough": 2, "bright": 3}, rows={
        "all": ("...R..R-..R.....", "..R..O..R.5-....", "...R..R-..R..R..", "..O.O..R..5.7->."), "verse": ("...R..R-........", "..........R.5-..", "...R..R-........", "..R...5-..7.>..."), "stop": ("...R..R.........",)}),
    Part("Soft Keys", "keys", "chord", program=4, low=57, voice=("3", "5", "7", "9"), volume=76, velocity=82, gate=.7, strum=.008, pan=-14, rows={
        "all": ("x-..x-....x-....", "......x-..x-..x-"), "verse": ("x-------........", "........x-------"), "stop": ("x-..x-..........",)}),
    Part("Marimba", "arp", "arp", program=12, low=67, volume=78, velocity=76, gate=.8, pan=26, sample="12", rows={"all": ("1..3..2.........",)}),
    _pad(89, 78, ("1", "5", "7"), slow=4), replace(COUNTER, volume=76), VOX,
), sets=({},
    {"Log Bass": ("..R...R.R-......", ".....R..O.5.R-..", "..R...R.R-....R.", "..O..O..R.7.5->."), "Soft Keys": ("x-....x-....x-..", "..x-....x-......")},
    {"Log Bass": (".R.R..R-........", "..R..R-..O.O.R-.", ".R.R..R-......R.", "..5..5-..7.7.O>."), "Soft Keys": ("..x-..x-..x-....", "..x-..x-......x-")},
    {"Log Bass": ("......R..R..R-..", "...R..O-..5..R..", "......R..R..R-O.", "...R..O-..7..5>."), "Soft Keys": ("x---..x-..x-....", "x---........x-x-")},
    {"Log Bass": ("..RR...R..R-....", "..RR...O..5-..7.", "..RR...R..R-..R.", "..OO...5..7-..>."), "Soft Keys": ("....x-..x-....x-", "....x-..x-......")},
    {"Log Bass": ("...R-...R..R-...", ".....O..R..5-.R.", "...R-...R..R-.O.", ".....O..5..7-.>."), "Soft Keys": ("x-..x-..x-......", "..x-..x-..x---..")},
    {"Log Bass": (".....R-....R-..R", "..O..R-....5-...", ".....R-..R.R-..R", "..O..7-..5.R-.>."), "Soft Keys": ("x-....x-..x-....", "x-....x-......x-")}))

UKGARAGE = Sheet("UK 개러지 밴드", kit=26, swing=.055, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=106, velocity=110, fixed=True, rows={
        "all": ("X.........x.....",) * 2, "pre": ("X...............",), "fill": ("X.........x.....",), "stop": ("X......x........",)}),
    Part("Snare", "drums", "drum", low=SNARE, volume=98, velocity=100, rows={
        "all": ("....x..g.g..x...", "....x..g.g..x..g"), "verse": ("....x.......x...",), "pre": ("....x.......x...",) * 7 + ("....x...x.x.xxxx",), "fill": ("....x..x.x..x.xx", "....x..x..x.xxxx"), "stop": ("....x...........",)}),
    Part("Rim", "drums", "drum", low=RIM, volume=84, velocity=84, rows={"all": (".o.......o...o..", ".o.....o.....o..")}),
    Part("Shaker", "drums", "drum", low=SHAKER, volume=80, velocity=68, rows={"all": ("...o...o...o...o",)}),
    Part("Hats", "drums", "drum", low=HAT, volume=104, velocity=86, rows={"all": ("x.+xx.+.x.+xx.+.", "x.+xx.+.x.+xx.+x"), "verse": ("..x...x...x...x.", "..x..ox...x..ox."), "stop": ("x.+xx.+.........",)}),
    Part("Bass", "bass", "line", program=38, low=28, volume=106, velocity=106, gate=.85, slide=True, tone={"bright": 2, "rough": 2}, rows={
        "all": ("..R--R...R-..R..", "..R--R...5-..7>."), "stop": ("..R--R..........",)}),
    Part("Stab", "keys", "chord", program=4, low=57, voice=("3", "5", "7", "9"), volume=76, velocity=86, gate=.55, pan=-12, rows={
        "all": ("..x..x.....x..x.", "..x..x..x..x...."), "verse": ("x-------........", "x-------..x-...."), "stop": ("..x..x..........",)}),
    Part("Pluck", "arp", "arp", program=81, low=69, volume=64, velocity=78, gate=.6, pan=24, sample="pluck", rows={"all": ("1..3..2...1..3..",)}),
    _pad(89, 68, ("1", "5", "7")), replace(COUNTER, program=81, volume=78),
    replace(VOX, rows={**VOX.rows, "all": ("......3..2......", "..........1..3..", "......3..2......", "..2..1......3-..")}),
), sets=({},
    {"Kick": ("X......x..x.....", "X.........x....."), "Bass": ("R-.R-..R.....R-.", "R-.R-........7.>"), "Stab": ("...x-....x-...x-", "...x-....x-.x-..")},
    {"Kick": ("X.........x.....", "X.........x....."), "Bass": ("...R--..R-..R-..", "...R--..5-..7.O>"), "Stab": ("x-....x-.....x..", "x-....x-..x..x..")},
    {"Kick": ("X.........x..x..", "X.........x....."), "Bass": ("R.....R-..R..R..", "R.....R-..5...7>"), "Stab": ("..x...x....x....", "..x...x....x..x.")},
    {"Kick": ("X......x..x.....", "X......x..x....."), "Bass": ("..R..R.R-...O-..", "..R..R.5-...7->."), "Stab": ("x..x......x..x..", "x..x......x...x.")},
    {"Kick": ("X.........x.....", "X......x..x....."), "Bass": (".R-..R-...R-.O..", ".R-..R-R..5-.7.>"), "Stab": ("....x-..x-....x-", "....x-..x-..x...")},
    {"Kick": ("X.........x...x.", "X.........x....."), "Bass": ("R--...R..R....R-", "R--...R..5..7..>"), "Stab": ("...x..x-....x...", "...x..x-....x.x.")}))

# 트랩 록의 기준은 "애쉬아일랜드노래나 스키니브라운" (2026-12-30). 두 가수의 곡 7곡과 타입비트 4곡을 재고 기타 타브 7곡을 봤다 (devlog v0.4 "트랩 록 다시")
# 후렴 줄이 비면 짧은 루프에서 트랙이 안 생겨 벌스에서도 못 친다: 모든 파트가 후렴에서 한 번은 울린다
# 훅: 디스토션 기타는 리프를 치지 않고 코드를 길게 울린다. 킥은 첫 박과 둘째 박, 스네어는 셋째 박
WALLS = (
    {"Kick": ("X...X.....x.....", "X...X.....x...x."), "808": ("R---R-----R-----", "R---R-----R---5-"), "Dist Guitar L": ("x---------------",) * 3 + ("x-------x---x---",), "Strum Guitar": ("x---x-o-x-o-x-o-", "x---x-o-x-o-x-oo")},
    {"Kick": ("X...X.........x.", "X...X.....x....."), "808": ("R---R---------R-", "R---R-----O-----"), "Dist Guitar L": ("x-----x---------", "x---------------"), "Strum Guitar": ("x-----x-x-----x-", "x-----x-x---x-o-")},
    {"Kick": ("X.........x.....", "X.....x...x....."), "808": ("R---------R-----", "R-----R---R---O-"), "Dist Guitar L": ("x---------x-----", "x-----x---x-x-x-"), "Strum Guitar": ("x---------------",)},
    {"Kick": ("X...x.x.........", "X...x.x...x....."), "808": ("R---R-R---------", "R---R-R---5-----"), "Dist Guitar L": ("x-x-x-x-x-x-x-x-",), "Strum Guitar": ("x---------------",)},  # 8분으로 내려 긋는 팝 펑크
    {"Kick": ("X...............", "X...........x..."), "808": ("R---------------", "R-----------R---"), "Dist Guitar L": ("x-------x-------", "x-------x---x-x-"), "Strum Guitar": ("x---x---x---x---", "x---x---x---x-o-")},
    {"Kick": ("X..x......x..x..", "X..x......x....."), "808": ("R--R------R--R--", "R--R------R---5-"), "Dist Guitar L": ("x--x------------", "x--x------x-----"), "Strum Guitar": ("x--x--x-x--x--x-", "x--x--x-x-o-x-o-")},
)
# 벌스: 기타 한 대가 드러난다. 넓게 뛰는 단음 리프 · 손가락으로 뜯기 · 줄을 눌러 두 번씩 끊기 (내내 8분으로 치면 메인 루프를 덮는다) · 한 번 훑고 울리기 · 짧게 끊고 쉬기
PICKED = (
    {"Clean Guitar/verse": ("R-----5-O---7---", "R---5-----9---5-", "R-----5-O---9---", "O---7---5-------")},
    {"Clean Guitar/verse": ("R-5-O---R-5-O---", "R-5-O---R-5-9---")},
    {"Clean Guitar/verse": ("R-5-O-5-3-5-O-5-", "R-5-9-5-3-5-7-5-")},
    {"Clean Guitar/verse": ("................", "........O---7-5-", "................", "......9-O-9-5---"), "Dist Guitar L/verse": ("g.g.....g.g.....", "g.g.....g.g.g.g.")},
    {"Clean Guitar/verse": ("....5---9-----O-", "5---------------"), "Strum Guitar/verse": ("x---------------",)},
    {"Clean Guitar/verse": ("................", "................", "................", "........5-7-O---"), "Strum Guitar/verse": ("x-x.....x-x.....", "x-x.....x---x-o-")},
)
DRIVEN = Part("Dist Guitar L", "keys", "chord", program=30, low=40, volume=112, velocity=92, gate=.99, strum=.012, shape="power", pan=-46, rows={
    "all": ("x---------------",), "verse": ("................",), "pre": ("................",) * 2 + ("g.g.g.g.g.g.g.g.",) * 2, "fill": ("x-------x-------",), "stop": ("x-------........",)})
TRAPROCK = Sheet("트랩 록 밴드", kit=25, half=True, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=106, velocity=114, rows={
        "all": ("X...X.....x.....",), "verse": ("X...X.....x.....", "X...X.........x."),
        "pre": ("X...............",) * 2 + ("X.........x.....",) * 2, "fill": ("X...X.....x.....",), "stop": ("X...X...........",)}),
    Part("Clap", "drums", "drum", low=CLAP, volume=98, velocity=104, rows={"all": ("........x.......",)}),
    Part("Snare", "drums", "drum", low=SNARE, volume=100, velocity=108, rows={
        "all": ("........x.......", "........x......g"), "verse": ("........o.......",), "fill": ("........x.xxoxxx", "........xxxxxxxx", "........x...rrrr")}),
    Part("Hats", "drums", "drum", low=HAT, volume=104, velocity=84, rows={
        "all": ("x.x.x.x.x.x.x.x.", "x.x.x.t.x.x.xrr.", "x.x.x.x.x.xrx.+.", "x.x.x.x.x.x.rrrr"), "verse": ("x.x.x.x.x.x.x.x.", "x.x.x.x.x.x.xrr."), "pre": ("x...x...x...x...",)}),
    Part("808", "bass", "line", program=38, low=26, volume=104, velocity=110, gate=.95, slide=True, sample="808", tone={"rough": 3, "long": 4, "bright": 3}, rows={
        "all": ("R---R-----R-----",), "verse": ("R---R-----R-----", "R---R---------R-"), "pre": ("R---------------",) * 2 + ("R---------R-----",) * 2,
        "fill": ("R---R-----R-----",), "stop": ("R---R---........",)}),
    DRIVEN, replace(DRIVEN, name="Dist Guitar R", program=29, volume=112, late=.012, pan=46, follow="Dist Guitar L"),
    Part("Strum Guitar", "keys", "chord", program=27, low=40, volume=78, velocity=84, gate=.98, strum=.035, shape="barre", pan=-30, rows={
        "all": ("x---x-o-x-o-x-o-", "x---x-o-x-o-x-oo"), "verse": ("................",), "pre": ("x---------------",), "stop": ("x---x---........",)}),
    Part("Clean Guitar", "keys", "line", program=27, low=50, volume=100, velocity=80, gate=.98, ring=True, pan=24, rows={
        "all": ("O---------------", "................"), "verse": ("R-5-O---R-5-O---",), "pre": ("R-----5-O---9---",)}),
    _pad(89, 62), replace(COUNTER, program=81, volume=74), VOX,
), sets=tuple({**wall, **verse, "Dist Guitar L/pre": DRIVEN.rows["pre"]} for wall in WALLS for verse in PICKED))

OTHERS = {"kpop_hiphop": KPOP_HIPHOP, "synthpop": SYNTHPOP, "ballad": BALLAD, "acoustic": ACOUSTIC, "trapsoul": TRAPSOUL, "neosoul": NEOSOUL,
          "deephouse": DEEPHOUSE, "techhouse": TECHHOUSE, "amapiano": AMAPIANO, "ukgarage": UKGARAGE, "traprock": TRAPROCK}

__all__ = ["OTHERS"]
