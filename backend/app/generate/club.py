"""요즘 춤 장르의 연주표: 하우스 · 드릴 · 레게톤 · 아프로비츠 (글자의 뜻은 sheet.py). "병렬로 진행할순없나??" (2026-12-28)로 한꺼번에.

뼈대는 공개된 설명과 맞춰 봤고, 드릴 · 아프로비츠는 분리된 루프가 치는 칸도 재서 확인했다 (devlog v0.4 "네 장르 밴드"). 줄은 직접 썼다.
- 하우스: 박마다 킥, 2 · 4박 클랩, 뒷박 오픈햇. 화음은 짧게 찍고 베이스는 킥 사이에서 구른다. 벌스에도 킥이 멈추지 않는다 (K-POP과 다른 점)
- 드릴: "좀더 어둡고 공격적인 음악이야" ([듣기115]) — 악기 · 메인 루프는 어두운 쪽이 기본(arrange.DARK), 거친 808이 옥타브로 미끄러진다. 코드는 밝아도 된다. 두 마디가 한 묶음 — 클랩이 첫 마디 3박, 둘째 마디 4박. 하이햇은 3-3-2, 둘째 마디 첫 박에는 킥이 없다
- 레게톤: 뎀보. 박마다 킥, 스네어는 네 칸 가운데 3-3-2로 (4 · 7 · 12 · 15번째 칸)
- 아프로비츠: 림이 3-2 클라베, 타악기가 7 · 15번째 칸, 베이스는 첫 박과 4번째 칸
sets: 후렴에서 맞물리는 악기들의 리듬 묶음. 곡마다 하나 (vary.py SETS와 같음). fixed: 그 장르의 얼굴이라 옮기지 않는 파트
"""

from dataclasses import replace

from app.generate.sheet import CLAP, COUNTER, HAT, KICK, RIM, SNARE, VOX, Part, Sheet

CONGA = 63

HOUSE = Sheet("하우스 밴드", kit=26, swing=.035, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=108, velocity=114, rows={
        "all": ("X...X...X...X...",), "pre": ("X...X...X...X...",) * 3 + ("X...X...........",) + ("X...X...X...X...",) * 4,
        "stop": ("X...X...X.......",), "fill": ("X...X...X.......", "X...X...X...X..x")}),
    Part("Clap", "drums", "drum", low=CLAP, volume=98, velocity=102, rows={
        "all": ("....x.......x...",), "pre": ("....x.......x...",) * 3 + ("....x...x.x.xxxx",), "fill": ("....x.......x.xx", "....x.......x..x"), "stop": ("....x...x.......",)}),
    Part("Rim", "drums", "drum", low=RIM, volume=78, velocity=80, rows={"all": ("...o...o..o.....", "...o...o..o..o..")}),
    Part("Conga", "drums", "drum", low=CONGA, volume=110, velocity=102, rows={"all": ("......o..o....oo", "......o..o....o."), "verse": ("..............o.",)}),
    Part("Hats", "drums", "drum", low=HAT, volume=106, velocity=88, rows={
        "all": ("x.+ox.+ox.+ox.+o",), "verse": ("..x...x...x...x.", "..x...x...x..ox."), "stop": ("x.+ox.+ox.......",)}),
    Part("Bass", "bass", "line", program=38, low=28, volume=98, velocity=102, gate=.8, rows={
        "all": ("..R-..R-..R-.R..", "..R-..R-..5-.7.>"), "verse": ("..R-..R-..R-..R-", "..R-..R-..5-..R-"), "stop": ("..R-..R-R.......",)}),
    Part("Stab", "keys", "chord", program=4, low=55, voice=("3", "5", "7", "9"), volume=78, velocity=88, gate=.6, pan=-12, rows={
        "all": ("x..x..x...x..x..", "x..x..x...x..xx."), "verse": ("x..x......x.....", "x..x......x..x.."), "stop": ("x..x..x.........",)}),
    Part("Pluck", "arp", "arp", program=81, low=67, volume=67, velocity=78, gate=.8, pan=26, sample="pluck", rows={"all": ("1..3..2...1..3..",)}),
    Part("Pad", "pad", "chord", program=89, low=52, voice=("1", "5", "7"), volume=72, velocity=72, gate=1.0,
         tone={"bright": 2, "slow": 3, "moving": 4, "wide": 5, "rough": 2}, rows={"all": ("x---------------",)}),
    replace(COUNTER, program=48, volume=88), VOX,
), sets=({},
    {"Bass": ("R..R..R-..R-.R..", "R..R..R-..5-.7.>"), "Stab": ("....x--.....x--.", "....x--...x.x--.")},
    {"Bass": ("...R..R-..R...O.", "...R..R-..5...7>"), "Stab": ("..x...x...x..x..", "..x...x...x.x.x.")},
    {"Bass": ("R.....R-R..R..O.", "R.....R-5..5..7>"), "Stab": ("x-....x-...x-...", "x-....x-...x-.x.")},
    {"Bass": ("..RR..R-..RR..O-", "..RR..R-..55..7>"), "Stab": ("x.x..x....x..x..", "x.x..x....x.x...")},
    {"Bass": ("R-.R-..R-..R..O.", "R-.R-..R-..5..7>"), "Stab": ("..x..x....x..x..", "..x..x....x..x.x")},
    {"Bass": ("..R...R..R..R.O.", "..R...R..5..5.7>"), "Stab": ("x...x..x....x..x", "x...x..x..x.x..x")}))

# "드릴베이스는 좀더 마지막에 쪼갠다니까 다른노랠좀 들어봐" (2026-12-30). 드릴 반주 열여섯 곡(Dior · Loading · Gun Lean · Woi · Body …)을 재생하며 읽었다: 두 마디 묶음에서
# 첫 마디는 근음 하나를 길게 끌고, 둘째 마디 앞은 비우고, 뒤에서 짧은 음 2 ~ 5개를 두 칸 간격으로 몰아 치며 옥타브 위 근음 · 3음 · 5음(+12 ~ +20)까지 미끄러졌다 떨어진다. 낮은 데서 근음 · 3음 · 5음으로 걷는 곡도 있다 (18HUNNA)
DRILL_ENDS = ("R-R-O-f-r-", "R-R-s-f-r-", "..R---f-O-", "..R-t-O-f-", "R-R--O--f-", "..R--f--O-", "..R-f-t-Or", "..R-R-s-fr", "..R---RROf", "..R-O--tOr", "..R-R-O-tf", "..R--R--Of", "R-R-R-O-f-", "..R-O-R-sf",
              "..R-R-3-5-", "..R--3--5-", "R-R-5-3-R-", "..R-3-5-O-", "..R--3-5-O", "R-R-3-5-fr")

DRILL = Sheet("드릴 밴드", kit=25, half=True, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=108, velocity=118, rows={
        "all": ("X...........x...", "........X.....x.", "X.....x.....x...", "......x.X.x....."),
        "verse": ("X...............", "........X.......", "X...........x...", "........X.....x."),
        "pre": ("X...............", "........X.......", "X...............", "........X.......", "X...........x...", "........X.......", "X.....x.....x...", "........X.x....."),
        "fill": ("X..x............", "........X..x...."), "stop": ("X..x............",)}),
    Part("Clap", "drums", "drum", low=CLAP, volume=108, velocity=112, fixed=True, rows={"all": ("........x.......", "............x..."), "stop": ()}),
    Part("Snare", "drums", "drum", low=SNARE, volume=96, velocity=102, fixed=True, rows={
        "all": ("........o.......", "............o...", "........o.....g.", "......g.....o..."), "verse": ("........o.......", "............o..."),
        "fill": ("............x.xx", "........x..o.oxx", "............rrrr"), "stop": ()}),
    Part("Hats", "drums", "drum", low=HAT, volume=106, velocity=88, fixed=True, rows={
        "all": ("x..x..x.x..x..x.", "x..x..x.x..xr.x.", "x..x..t.x..x..x.", "x..x..x.x..x.rrr"), "verse": ("x..x..x.x..x..x.", "x..x..x.x..x.rr."),
        "pre": ("x.....x.........", "x.....x.....x...", "x.....x.........", "x..x..x.x..x..rr", "x..x..x.x..x..x.", "x..x..x.x..xr.x.", "x..x..x.x..x..x.", "x..x..x.rrrrrrrr")}),
    Part("Rim", "drums", "drum", low=RIM, volume=74, velocity=80, rows={"all": ("......o...o.....", "..o......o......", "......o.........", "..o...o.........")}),
    Part("808", "bass", "line", program=39, low=24, volume=108, velocity=112, gate=.97, slide=True, sample="808", tone={"bright": 4, "long": 5}, rows={
        "all": ("R-----------R---", "........R---O-5-", "R-----R-----R---", "......R-R-O---7>"),
        "verse": ("R---------------", "........R-------", "R-----------R---", "........R-----O-"),
        "pre": ("R---------------", "........R-------", "R---------------", "........R-------", "R-----------R---", "........R-------", "R-----R-----R---", "........R-O-----"),
        "fill": ("R--R----R-O-s-fr", "........R--f-tOr"), "stop": ("R--R------------",)}, ends=DRILL_ENDS),
    Part("Dark Keys", "keys", "chord", program=0, low=53, voice=("1", "3", "5"), volume=66, velocity=80, gate=.95, rows={
        "all": ("x-----------x---", "x---------------"), "verse": ("x---------------",)}),
    Part("Bell", "arp", "arp", program=11, low=72, volume=66, velocity=76, gate=1.0, pan=22, rows={"all": ("1--3--2---1--3--",)}),
    Part("Pad", "pad", "chord", program=48, low=48, voice=("1", "5"), volume=84, velocity=70, gate=1.0,
         tone={"bright": 1, "slow": 3, "moving": 3, "wide": 4, "rough": 2}, rows={"all": ("x---------------",)}),
    COUNTER, VOX,
), sets=({},
    {"Kick": ("X.....x.........", "........X..x....", "X.....x.....x...", "........X..x..x."), "808": ("R-----R---------", "........R--R--O-", "R-----R-----R---", "........R--R--O>"),
     "Hats": ("x..x..x...x..x..", "x..x..x...x..xrr", "x..x..x...x..x..", "x..x..t...x..x.r"), "Dark Keys": ("x-------x-------", "x---------------")},
    {"Kick": ("X.x.........x...", "......X.x.......", "X.x.........x...", "......X.x.....x."), "808": ("R-R---------R---", "......R-R---O-5-", "R-R-------------", "......R-R---O-R>"),
     "Hats": ("x..x..x.x..xx...", "x..x..x.x..xx.r.", "x..x..x.x..xx...", "x..x..x.x.rrr..."), "Dark Keys": ("x---------------", "x-------x---x---")},
    {"Kick": ("X.........x.....", "........X...x...", "X.........x..x..", "....x...X......."), "808": ("R---------R-----", "........R---R-O-", "R---------R--R--", "....R---R---O-->"),
     "Hats": ("x..x..x..x..x.x.", "x..x..x..x..r.x.", "x..x..x..x..x.x.", "x..x..x..x..rrr."), "Dark Keys": ("x-----------x---", "x-----------x---")},
    {"Kick": ("X......x........", "......x.X.......", "X......x....x...", "........X.x...x."), "808": ("R------R--------", "......R-R---O-7-", "R------R----R---", "........R-R-O-R>"),
     "Hats": ("x..x..x.x..x..x.", "xr.x..x.x..x..x.", "x..x..x.x..x..x.", "x..x..x.x..rr.rr"), "Dark Keys": ("x-------x---x---", "x---------------")},
    {"Kick": ("X..x............", "........X.....x.", "X..x........x...", "........X..x...."), "808": ("R--R------------", "........R---O-R-", "R--R--------R---", "........R--R-O->"),
     "Hats": ("x..x..x.x..x..x.", "x..x..x...x..x..", "x..x..x.x..x..t.", "x..x..x...x..xrr"), "Dark Keys": ("x---x-----------", "x---------------")}))

REGGAETON = Sheet("레게톤 밴드", kit=26, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=106, velocity=112, rows={
        "all": ("X...x...X...x...",), "verse": ("X...x...X...x...",), "pre": ("X.......X.......",) * 4 + ("X...x...X...x...",) * 4,
        "stop": ("X...x...X.......",), "fill": ("X...x...X.......",)}),
    Part("Snare", "drums", "drum", low=SNARE, volume=100, velocity=100, fixed=True, rows={
        "all": ("...x..x....x..x.",), "pre": ("...o..o....o..o.",) * 4 + ("...x..x....x..x.",) * 3 + ("...x..x....x.xxx",),
        "fill": ("...x..x....x.xxx", "...x..x...xx.xxx"), "stop": ("...x..x.........",)}),
    Part("Clap", "drums", "drum", low=CLAP, volume=84, velocity=92, fixed=True, rows={"all": ("......x.......x.",), "verse": ("......o.......o.",), "pre": ("......o.......o.",), "stop": ()}),
    Part("Hats", "drums", "drum", low=HAT, volume=106, velocity=84, rows={
        "all": ("xoxox.xoxoxox.+.", "xoxox.xoxoxox.xo"), "verse": ("..x...x...x...x.", "..x...x...x.x.x."), "stop": ("xoxox.xox.......",)}),
    Part("Conga", "drums", "drum", low=CONGA, volume=110, velocity=102, rows={"all": ("..o..o....o..o..", "..o..o....o.oo.."), "verse": ("..........o..o..",)}),
    Part("Bass", "bass", "line", program=38, low=28, volume=100, velocity=106, gate=.85, rows={
        "all": ("R--R--R-R--R--O-", "R--R--R-5--5--7>"), "verse": ("R-----R-R-------", "R-----R-R-----5-"), "stop": ("R--R--R-R.......",)}),
    Part("Chop Keys", "keys", "chord", program=0, low=57, voice=("1", "3", "5"), volume=70, velocity=84, gate=.6, pan=-14, rows={
        "all": ("..x...x...x...x.", "..x...x...x..xx."), "verse": ("x---------------", "x-------x-------"), "stop": ("..x...x.........",)}),
    Part("Pluck", "arp", "arp", program=24, low=64, volume=70, velocity=78, gate=.8, pan=24, sample="pluck", rows={"all": ("1..3..2.1..3..2.",)}),
    Part("Pad", "pad", "chord", program=90, low=52, voice=("1", "3", "5"), volume=66, velocity=72, gate=1.0,
         tone={"bright": 3, "slow": 2, "moving": 3, "wide": 4, "rough": 2}, rows={"all": ("x---------------",)}),
    replace(COUNTER, volume=80), VOX,
), sets=({},
    {"Bass": ("R-----R-R-----R-", "R-----R-5-----7>"), "Chop Keys": ("x..x..x.x..x..x.", "x..x..x.x..x.xx.")},
    {"Bass": ("R--R----R--R--O-", "R--R----5--5--7>"), "Chop Keys": ("......x-......x-", "......x-....x-x-")},
    {"Bass": ("R---R-R-R---R-O-", "R---R-R-5---5-7>"), "Chop Keys": ("..x..x....x..x..", "..x..x....x..x.x")},
    {"Bass": ("R.....R.R..R....", "R.....R.5..7...>"), "Chop Keys": ("x-....x-..x-....", "x-....x-..x-..x-")},
    {"Bass": ("R--R--R-....R-O-", "R--R--R-....5-7>"), "Chop Keys": ("..x...x-..x...x-", "..x...x-..x.x.x-")},
    {"Bass": ("R-.R-.R-R-.R-.R-", "R-.R-.R-5-.5-.7>"), "Chop Keys": ("....x-......x-..", "....x-....x.x-..")}))

AFROBEATS = Sheet("아프로비츠 밴드", kit=24, swing=.045, sounds={KICK: "kick_soft", SNARE: "snare_soft"}, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=106, velocity=108, rows={
        "all": ("X.....x...x.....", "X.....x.......x."), "verse": ("X.....x.........", "X.........x....."),
        "pre": ("X...............", "X.....x.........", "X...............", "X.........x.....") + ("X.....x...x.....", "X.....x.......x.") * 2,
        "fill": ("X.....x...x.x...",), "stop": ("X.....x.........",)}),
    Part("Rim", "drums", "drum", low=RIM, volume=96, velocity=96, fixed=True, rows={"all": ("x..x..x...x.x...",), "verse": ("...x..x.....x...",), "stop": ("x..x..x.........",)}),
    Part("Snare", "drums", "drum", low=SNARE, volume=92, velocity=92, fixed=True, rows={
        "all": ("....g..g....x...", "....g..g....x..g"), "verse": ("............x...",), "pre": ("............x...",) * 3 + ("............x.oo",),
        "fill": ("....g..g.o.oxoxx", "......o..o.ox.xx"), "stop": ()}),
    Part("Conga", "drums", "drum", low=CONGA, volume=116, velocity=106, fixed=True, rows={"all": ("......x...o...x.", "..o...x...oo..x."), "verse": ("......o.......o.",)}),
    Part("Hats", "drums", "drum", low=HAT, volume=108, velocity=78, rows={
        "all": ("xoxoxoxoxoxoxoxo", "xoxoxoxoxoxoxo+."), "verse": ("x.x.x.x.x.x.x.xo", "x.x.x.x.x.xox.x.")}),
    Part("Bass", "bass", "line", program=33, low=28, volume=114, velocity=102, gate=.88, rows={
        "all": ("R--R--R...R-5-..", "R--R--R...5-7-.>"), "verse": ("R--R------R-....", "R--R------5-...>"), "stop": ("R--R--R.........",)}),
    Part("Soft Keys", "keys", "chord", program=4, low=55, voice=("3", "5", "7", "9"), volume=76, velocity=82, gate=.75, strum=.012, pan=-14, rows={
        "all": ("...x--x-....x--.", "...x--x-..x-x--."), "verse": ("x-----------....", "x-------..x---..")}),
    Part("Highlife Guitar", "arp", "arp", program=27, low=64, voice=("1", "3", "5", "7"), volume=85, velocity=76, gate=.8, pan=26, rows={
        "all": ("1.3.2.4.3.2.1.3.",)}),
    Part("Pad", "pad", "chord", program=89, low=52, voice=("1", "5"), volume=68, velocity=70, gate=1.0,
         tone={"bright": 3, "slow": 3, "moving": 2, "wide": 4, "rough": 1}, rows={"all": ("x---------------",)}),
    replace(COUNTER, volume=78), VOX,
), sets=({},
    {"Kick": ("X..x..x.........", "X..x..x...x....."), "Bass": ("R--R--R-----R-O-", "R--R--R---5-..7>"), "Soft Keys": ("..x...x-..x...x-", "..x...x-..x.x.x-")},
    {"Kick": ("X......x..x.....", "X......x..x...x."), "Bass": ("R--R---R--R-....", "R--R---R--5-..7>"), "Soft Keys": ("x--x------x--x--", "x--x------x-x---")},
    {"Kick": ("X.........x...x.", "X.........x..x.."), "Bass": ("R--.R-....R---O-", "R--.R-....5--7.>"), "Soft Keys": ("...x-..x-...x-..", "...x-..x-.x.x-..")},
    {"Kick": ("X..x......x.....", "X..x......x..x.."), "Bass": ("R--R----..R-R-..", "R--R----..5-7-.>"), "Soft Keys": ("......x--.....x-", "......x--...x-x-")},
    {"Kick": ("X.....x.....x...", "X.....x...x.x..."), "Bass": ("R-.R-.R-....5-R-", "R-.R-.R-....5-7>"), "Soft Keys": ("..x--...x-..x--.", "..x--...x-..x-x-")}))

CLUB = {"house": HOUSE, "drill": DRILL, "reggaeton": REGGAETON, "afrobeats": AFROBEATS}

__all__ = ["CLUB"]
