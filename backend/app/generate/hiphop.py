"""힙합의 갈래: 멜로딕 트랩 · 레이지 · 플러그 · 붐뱁 · 저지 클럽 (글자의 뜻은 sheet.py). 트랩은 sheets.py, 드릴은 club.py.

"힙합안에 장르가 여러개야" · "다 만들어야지" (2026-12-29). 레이지라고 해도 트랩 하나로 깔렸다. 줄은 직접 썼고, 뼈대는 공개된 설명과 맞췄다.
- 멜로딕 트랩: 사용자가 만든 피아노 곡 여섯 개의 모양. 두 손 피아노가 앞에 서고(riff.VOICES hands) 드럼 · 808은 뒤에서 성기게
- 레이지: 넓은 신스 리드의 짧은 반복, 찌그러진 808이 촘촘하게 튀고 하이햇은 단순하다
- 플러그: 808이 킥을 대신하고 하이햇이 성기다. 부드러운 신스 화음을 9음까지 쌓고 림이 튄다
- 붐뱁: 1 · 3박 언저리의 킥과 2 · 4박 스네어, 밀리는 16분, 손가락 베이스, 두 손 건반
- 저지 클럽: 한 마디에 다섯 번 치는 킥(1 · 2 · 3박, 그 뒤로 셋으로 쪼갠 둘)이 얼굴이라 곡마다 바꾸지 않는다
"""

from dataclasses import replace

from app.generate.sheet import CLAP, COUNTER, HAT, KICK, RIM, SNARE, VOX, Part, Sheet

PERC = 63
SOFT_PAD = Part("Pad", "pad", "chord", program=89, low=52, voice=("1", "5"), volume=72, velocity=68, gate=1.0,
                tone={"bright": 2, "slow": 4, "moving": 3, "wide": 5, "rough": 1}, rows={"all": ("x---------------",)})

MELODIC = Sheet("멜로딕 트랩 밴드", kit=25, half=True, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=100, velocity=108, rows={
        "all": ("X.........x.....", "X.....x.........", "X.........x..x..", "X..x......x....."),
        "verse": ("X...............", "X.........x.....", "X...............", "X.....x........."),
        "pre": ("X...............", "X...............", "X...............", "X.........x.....", "X.........x.....", "X.....x.........", "X.........x.....", "X..x......x....."),
        "fill": ("X..x............",), "stop": ("X..x............",)}),
    Part("Clap", "drums", "drum", low=CLAP, volume=96, velocity=100, rows={"all": ("........x.......",)}),
    Part("Snare", "drums", "drum", low=SNARE, volume=80, velocity=88, rows={
        "all": ("........x.......", "........x......g"), "verse": ("........o.......",), "pre": ("........o.......", "........o......g"),
        "fill": ("........x...o.oo", "........x.....rr")}),
    Part("Hats", "drums", "drum", low=HAT, volume=100, velocity=82, rows={
        "all": ("x.x.x.x.x.x.x.x.", "x.x.x.t.x.x.x.x.", "x.x.x.x.x.x.xrx.", "x.x.x.x.x.t.x.+."),
        "verse": ("x...x...x...x...", "x...x...x...x.x."),
        "pre": ("x...x...x...x...",) * 4 + ("x.x.x.x.x.x.x.x.", "x.x.x.x.x.x.xrx.") * 2}),
    Part("Rim", "drums", "drum", low=RIM, volume=66, velocity=76, rows={"all": ("......o.........", "..............o.")}),
    Part("808", "bass", "line", program=38, low=28, volume=104, velocity=106, gate=.97, slide=True, sample="808", tone={"long": 5, "bright": 2}, rows={
        "all": ("R---------R-----", "R-----R-------O-", "R---------R--R--", "R--R------R---5-"),
        "verse": ("R---------------", "R---------R-----", "R---------------", "R-----R---------"),
        "pre": ("R---------------", "R---------------", "R---------------", "R---------R-----", "R---------R-----", "R-----R---------", "R---------R-----", "R--R------R-----"),
        "fill": ("R--R------------",), "stop": ("R--R------------",)}),
    Part("Soft Keys", "keys", "chord", program=4, low=55, voice=("3", "5", "7", "9"), volume=64, velocity=76, gate=.96, strum=.02, rows={
        "all": ("x---------x-----", "x---------------"), "verse": ("x---------------",)}),
    Part("Bell", "arp", "arp", program=11, low=72, volume=64, velocity=74, gate=1.0, pan=22, rows={"all": ("1--.3--.2---....", "3--.2--.1---....")}),
    SOFT_PAD, replace(COUNTER, program=48, volume=84), VOX,
))

RAGE = Sheet("레이지 밴드", kit=25, half=True, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=106, velocity=116, rows={
        "all": ("X..x..x...x..x..", "X..x..x...x...x.", "X..x..x...x..x..", "X..x..x.x.x..x.."),
        "verse": ("X.....x...x.....", "X.....x...x..x.."),
        "pre": ("X...............", "X.........x.....", "X...............", "X.....x...x.....") + ("X..x..x...x.....", "X..x..x...x..x..") * 2,
        "fill": ("X..x..x.........",), "stop": ("X..x..x.........",)}),
    Part("Clap", "drums", "drum", low=CLAP, volume=108, velocity=112, rows={"all": ("........x.......", "........x.......", "........x.......", "........x.....x.")}),
    Part("Snare", "drums", "drum", low=SNARE, volume=92, velocity=100, rows={
        "all": ("........x.......",), "verse": ("........o.......",), "pre": ("........o.......", "........x......o"), "fill": ("........x.x.xxxx", "........xxoxxxxx", "........x...rrrr")}),
    Part("Hats", "drums", "drum", low=HAT, volume=106, velocity=90, rows={
        "all": ("x.x.x.x.x.x.x.x.", "x.x.x.x.x.x.x.+.", "x.x.x.x.x.x.x.x.", "x.x.x.x.x.x.xrr."), "verse": ("x.x.x.x.x.x.x.x.",), "pre": ("x...x...x...x...",) * 4 + ("x.x.x.x.x.x.x.x.",) * 3 + ("x.x.x.x.rrrrrrrr",)}),
    Part("Perc", "drums", "drum", low=PERC, volume=92, velocity=88, rows={"all": ("......o.......o.", "..o.......o.....")}),
    Part("808", "bass", "line", program=39, low=26, volume=106, velocity=114, gate=.9, slide=True, sample="808", tone={"rough": 5, "bright": 4, "long": 3}, rows={
        "all": ("R--R--R---R--O--", "R--R--R---R---O-", "R--R--R---R--R--", "R--R--R-R-5--7->"),
        "verse": ("R-----R---R-----", "R-----R---R--O--"),
        "pre": ("R---------------", "R---------R-----", "R---------------", "R-----R---R-----") + ("R--R--R---R-----", "R--R--R---R--O--") * 2,
        "fill": ("R--R--R---------",), "stop": ("R--R--R---------",)}),
    Part("Synth Stab", "keys", "chord", program=81, low=57, voice=("1", "5"), volume=62, velocity=86, gate=.9, rows={"all": ("x-----x---x-----", "x-----x---x--x--"), "verse": ("x---------------",)}),
    Part("Bell", "arp", "arp", program=98, low=74, volume=64, velocity=78, gate=1.0, pan=24, rows={"all": ("1.3.2.3.1.3.2.3.",)}),
    Part("Pad", "pad", "chord", program=90, low=52, voice=("1", "5"), volume=70, velocity=76, gate=1.0, tone={"bright": 4, "slow": 2, "moving": 4, "wide": 5, "rough": 3}, rows={"all": ("x---------------",)}),
    replace(COUNTER, program=81, volume=80), VOX,
))

PLUGG = Sheet("플러그 밴드", kit=25, half=True, sounds={KICK: "kick_soft"}, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=78, velocity=92, rows={
        "all": ("X.....o.........", "X.........o.....", "X.....o.........", "X..o......o....."), "verse": ("X...............",), "stop": ("X...............",), "fill": ("X.....o.........",)}),
    Part("Clap", "drums", "drum", low=CLAP, volume=94, velocity=96, rows={"all": ("........x.......",)}),
    Part("Snare", "drums", "drum", low=SNARE, volume=70, velocity=84, rows={"all": ("........o.......", "........o.....g."), "fill": ("........o...o.oo", "........o..o..o.")}),
    Part("Rim", "drums", "drum", low=RIM, volume=88, velocity=88, rows={"all": ("...x..x.....x...", "..x..x......x.x."), "verse": ("......x.....x...",)}),
    Part("Hats", "drums", "drum", low=HAT, volume=100, velocity=80, rows={
        "all": ("x...x...x...x...", "x...x...x...x.x.", "x...x...x.x.x...", "x...x...x...xrr."), "verse": ("x...x...x...x...",)}),
    Part("808", "bass", "line", program=38, low=28, volume=108, velocity=112, gate=.96, slide=True, sample="808", tone={"long": 4, "bright": 2, "rough": 1}, rows={
        "all": ("R-----R---R--O--", "R--R------R-----", "R-----R---R---5-", "R--R--R---R---O>"),
        "verse": ("R---------R-----", "R-----R---------"), "stop": ("R-----R---------",), "fill": ("R-----R---------",)}),
    Part("Plugg Keys", "keys", "chord", program=4, low=56, voice=("3", "5", "7", "9"), volume=72, velocity=80, gate=.98, strum=.015, rows={
        "all": ("x-----x---------", "x---------x-----"), "verse": ("x---------------",)}),
    Part("Mallet", "arp", "arp", program=12, low=72, voice=("1", "3", "5", "7"), volume=72, velocity=76, gate=.9, pan=26, sample="12", rows={"all": ("1..2..3...4..3..", "1..2..4...3.....")}),
    replace(SOFT_PAD, voice=("1", "5", "9"), volume=78),
    replace(COUNTER, volume=72), VOX,
))

BOOMBAP = Sheet("붐뱁 밴드", kit=28, swing=.06, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=106, velocity=110, rows={
        "all": ("X......x..x.....", "X.x.......x..x..", "X......x..x.....", "X.x....x..x....."),
        "verse": ("X.........x.....", "X......x..x....."),
        "pre": ("X...............", "X.........x.....") * 2 + ("X......x..x.....", "X.x.......x.....") * 2, "fill": ("X......x..x.....",), "stop": ("X......x........",)}),
    Part("Snare", "drums", "drum", low=SNARE, volume=108, velocity=106, late=.012, rows={
        "all": ("....x..g....x...", "....x....g..x..g"), "verse": ("....x.......x...", "....x..g....x..."), "fill": ("....x..g..o.x.oo", "....x.....xox..x"), "stop": ("....x...........",)}),
    Part("Hats", "drums", "drum", low=HAT, volume=108, velocity=82, rows={
        "all": ("x.+.x.oox.o.x.+.", "x.o.x.o.x.oox.+."), "verse": ("x.o.x.o.x.o.x.o.",), "stop": ("x.o.x...........",)}),
    Part("Shaker", "drums", "drum", low=PERC, volume=74, velocity=72, rows={"all": ("..o...o...o...o.", "..o...o...o..oo.")}),
    Part("Bass", "bass", "line", program=33, low=28, volume=112, velocity=100, gate=.86, late=.008, rows={
        "all": ("R------R--5-..7.", "R-O.....R-5--O-.", "R------R--5-..O.", "R-O....R--5--7->"),
        "verse": ("R---------5-----", "R------R--5---7>"), "stop": ("R------R........",)}),
    Part("Electric Piano", "keys", "chord", program=4, low=55, voice=("3", "5", "7", "9"), volume=68, velocity=80, gate=.85, strum=.015, late=.01, pan=-14, rows={
        "all": ("x-----..x--.....", "x-----..x---..x-"), "verse": ("x-------........",)}),
    Part("Vibraphone", "arp", "arp", program=11, low=67, volume=70, velocity=74, gate=.9, pan=24, answer=True, rows={"all": ("....3.2.1---....", "........2.3.1---")}),
    Part("Pad", "pad", "chord", program=48, low=52, voice=("1", "5"), volume=68, velocity=66, gate=1.0, tone={"bright": 1, "slow": 3, "moving": 2, "wide": 3, "rough": 2}, rows={"all": ("x---------------",)}),
    replace(COUNTER, volume=74), VOX,
))

JERSEY = Sheet("저지 클럽 밴드", kit=25, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=108, velocity=116, fixed=True, rows={
        "all": ("X...X...X..X..X.",), "verse": ("X...X...X.......", "X...X...X..X..X."), "pre": ("X...X...X.......",) * 4 + ("X...X...X..X..X.",) * 4, "stop": ("X...X...X.......",), "fill": ("X...X...X..X....",)}),
    Part("Clap", "drums", "drum", low=CLAP, volume=100, velocity=106, rows={
        "all": ("....x.......x...", "....x.......x..x"), "pre": ("....x.......x...",) * 3 + ("....x...x.x.xxxx",), "fill": ("....x..x..x.x.xx", "....x...x.x.xxxx"), "stop": ("....x...x.......",)}),
    Part("Rim", "drums", "drum", low=RIM, volume=80, velocity=88, rows={"all": ("..o..o....o..o..", "..o..o.o..o..o.o")}),
    Part("Hats", "drums", "drum", low=HAT, volume=106, velocity=84, rows={"all": ("x.+ox.+ox.+ox.+o", "x.+ox.+ox.+ox.rr"), "verse": ("..x...x...x...x.", "..x...x...x..ox."), "stop": ("x.+ox.+ox.......",)}),
    Part("Perc", "drums", "drum", low=PERC, volume=100, velocity=96, rows={"all": ("...o..o....o....", "...o..o......o.o")}),
    Part("808", "bass", "line", program=38, low=28, volume=102, velocity=110, gate=.85, slide=True, sample="808", tone={"bright": 3, "long": 3}, rows={
        "all": ("R---R---R--R--O-", "R---R---R--5--7>"), "verse": ("R---------------",), "pre": ("R---------------",), "stop": ("R---R---R.......",), "fill": ("R---R---R--R....",)}),
    Part("Stab", "keys", "chord", program=4, low=57, voice=("1", "3", "5", "7"), volume=74, velocity=88, gate=.6, pan=-12, rows={
        "all": ("x..x..x...x..x..", "x..x..x...x..xx."), "verse": ("x..x..x.........", "x..x..x...x-----"), "stop": ("x..x..x.........",)}),
    Part("Pluck", "arp", "arp", program=81, low=69, volume=66, velocity=80, gate=.7, pan=26, sample="pluck", rows={"all": ("1.3.2.3.1.3.2.3.",)}),
    Part("Pad", "pad", "chord", program=90, low=52, voice=("1", "3", "5"), volume=68, velocity=72, gate=1.0, tone={"bright": 4, "slow": 2, "moving": 3, "wide": 5, "rough": 2}, rows={"all": ("x---------------",)}),
    replace(COUNTER, program=81, volume=80), VOX,
), sets=({},
    {"808": ("R-------R--R--R-", "R-------R--5--O>"), "Stab": ("x-....x-..x-..x-", "x-....x-..x-x-..")},
    {"808": ("R---R---R--O--R-", "R---R---5--5--7>"), "Stab": ("..x...x...x...x.", "..x...x...x.x.x.")},
    {"808": ("R-..R-..R-.R-.R-", "R-..R-..R-.5-.7>"), "Stab": ("x--x--..x--x--..", "x--x--..x--x--x-")},
    {"808": ("R---O---R--R--O-", "R---O---R--5--5>"), "Stab": ("....x-.x....x-.x", "....x-.x....x-x-")},
    {"808": ("R-------..R-..R-", "R-------..5-..7>"), "Stab": ("x---..x-..x---..", "x---..x-..x-x-..")},
    {"808": ("R---R---R-----O-", "R---R---R--R-7->"), "Stab": ("x..x....x..x..x.", "x..x....x..x..xx")}))

HIPHOP = {"melodic": MELODIC, "rage": RAGE, "plugg": PLUGG, "boombap": BOOMBAP, "jersey": JERSEY}

__all__ = ["HIPHOP"]
