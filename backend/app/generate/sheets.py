"""장르별 연주표 (읽는 쪽: app/generate/sheet.py, 글자의 뜻도 거기).

K-POP · 힙합 · 팝 · R&B 먼저 — "팝이나 트랩 하우스가 요즘 노래아니야?? rnb도 있고" (2026-12-23).
구간 안에서는 네 마디나 여덟 마디로 돌고, 드럼은 벌스 · 프리 · 후렴이 서로 다르다 — "드럼도 그럴거 아니야 지금 약간 계속 똑같은것만 치는데" (2026-12-24):
무늬 수(16마디에 1.3가지)는 사람 곡(1.4)과 같았는데 힙합은 모든 구간이 같은 네 마디였다. 사람 곡 169곡은 절반이 벌스와 후렴의 킥이 다르다.
pre 줄은 프리(앞 네 마디)와 브리지(여덟 마디)가 같이 쓴다: 앞은 비우고 뒤로 갈수록 채운다. 모든 파트가 처음부터 끝까지 친다 (짧은 곡에서 넣고 빼지 않기). 구간은 무늬와 세기로 나눈다.
색깔 소리(color): 밴드 전체를 깔 때 대선율과 보컬 찹을 더하고 후렴에서만 친다 ("패드가 너무 처음부터 계속 나온다"). 사람 루프 334개는 베이스 · 타악기 말고 4겹(가운데값)이고 보컬 33% · 악센트 16%가
들어 있는데 우리 곡에는 하나도 없었다 — "악기구성이나 이런 퀄리티였어" (2026-12-26).
볼륨은 파트마다 음원으로 뽑아 재고 맞췄다 (멜로디보다 건반 2 · 패드와 하이햇 5dB쯤 작게, 샘플팩 소리로).
"""

from dataclasses import replace

from app.generate.sheet import Part, Sheet

KICK, RIM, SNARE, CLAP, HAT = 36, 37, 38, 39, 42
NOT_808 = r"^(?!.*808).*\bbass\b"

# 대선율: 메인 루프가 짧게 움직이는 동안 길게 움직이는 한 줄. 두 번째 박에서 들어와 루프와 같은 때에 치지 않는다
COUNTER = Part("Counter", "color", "arp", program=73, low=67, voice=("3", "5", "1"), volume=76, velocity=78, gate=.96, late=.02, pan=-24, rows={
    "all": ("....2-------1---", "3---------------", "....3-------2---", "1-----------...."), "verse": (),
    "pre": (), "stop": ()})
# 보컬 찹: 두 마디 · 네 마디 끝에서 짧게 답한다. 노래가 있는 곡에서는 줄 대신 노래가 쉬는 자리마다 (sheet.replies)
VOX = Part("Vox", "color", "arp", program=85, low=60, voice=("1", "3", "5"), volume=96, velocity=86, gate=.9, pan=18, sample=r"\bvo(x|cal) (one ?shot|chop)", answer=True, rows={
    "all": ("................", "..........3-.2..", "................", "......2-..3-1---"), "verse": (), "pre": (), "stop": ()})

# 2026년 K-POP에서 두드러진 하우스 · UK 개러지: 벌스는 킥이 비는 투스텝, 후렴은 박마다 킥 + 뒷박 오픈햇
KPOP = Sheet("K-POP 밴드", kit=26, swing=.03, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=106, velocity=112, rows={
        "all": ("X...X...X...X...",) * 3 + ("X...X...X...X..o",),
        "verse": ("X.........x.....", "X......x..x.....", "X.........x.....", "X......x..x..x.."),
        "pre": ("X...............", "X.......X.......", "X...............", "X.......X.......") + ("X...X...X...X...",) * 4,
        "stop": ("X...X...X.......",), "fill": ("X...X...X.......",)}),
    Part("Clap", "drums", "drum", low=CLAP, volume=100, velocity=104, rows={
        "all": ("....x.......x...", "....x.......x...", "....x.......x...", "....x.......x..x"), "verse": ("....x.......x...",),
        "pre": ("............x...", "....x.......x...") * 2 + ("....x.......x...", "....x...x...x...", "....x.......x...", "x.x.x.x.x.x.xxxx"),
        "fill": ("....x.......x.xx", "....x..x....xxxx"), "stop": ("....x...x.......",)}),
    Part("Rim", "drums", "drum", low=RIM, volume=74, velocity=84, rows={
        "all": (".......o..o....o", ".......o..o..o..")}),
    Part("Hats", "drums", "drum", low=HAT, volume=106, velocity=92, rows={
        "all": ("xo+oxo+oxo+oxo+o",),
        "verse": ("..x..ox...xo.ox.", "..x..ox...xo.o+."), "pre": ("..x...x...x...x.",) * 4 + ("..x.x.x...x.x.x.", "xoxoxoxoxoxoxoxo") * 2,
        "stop": ("xo+oxo+ox.......",)}),
    Part("Bass", "bass", "line", program=38, low=28, volume=96, velocity=102, sample=NOT_808, gate=.85, rows={
        "all": ("R.R-..R-.RR-..O.", "R.R-..R-.R5-.7O.", "R.R-..R-.RR-..O.", "R.R-..R-.R5-.7.>"),
        "verse": ("R-----R--.R-.O..", "R-----R--.5-.7..", "R-----R--.R-.O..", "R-----R--.5-.7.>"),
        "stop": ("R.R-..R-R.......",)}),
    Part("House Piano", "keys", "chord", program=0, low=55, voice=("1", "3", "5", "7"), volume=65, velocity=90, gate=.7, pan=-10, rows={
        "all": ("x-.x-.x-..x-.x-.", "x-.x-.x-..x-x-..", "x-.x-.x-..x-.x-.", "x-.x-.x-..x-xxx."),
        "verse": ("o---..o---..o-..",), "stop": ("x-.x-.x-x.......",)}),
    Part("Pluck", "arp", "arp", program=81, low=67, voice=("1", "3", "5"), volume=67, velocity=78, gate=.8, pan=26, sample=r"\bpluck\b", rows={
        "all": ("1.3.4.3.1.3.4.32", "1.3.4.3.5.4.3.2."), "verse": ("1.....3...2.....", "1.....3...4...3.")}),
    Part("Pad", "pad", "chord", program=90, low=52, voice=("1", "3", "5"), volume=69, velocity=74, gate=1.0, tone={"bright": 4, "slow": 2, "moving": 2, "wide": 5, "rough": 3}, sample=r"\bpad\b", rows={
        "all": ("x---------------",)}),
    replace(COUNTER, program=81, volume=90, sample=r"\blead\b"), VOX,
))

# 힙합: 트랩. 킥 자리에 붙는 808, 3박 클랩, 8분 햇에 잘게 구르는 롤 (70처럼 느린 템포로 적힌 곡은 half로 두 줄씩)
HIPHOP = Sheet("힙합 밴드", kit=25, half=True, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=104, velocity=112, rows={
        "all": ("X.....x...x..x..", "X..x......x.....", "X.....x...x..x..", "X..x..x...x...x.",
                "X.....x...x..x..", "X..x......x.....", "X.....x...x..x..", "X..x..x......x.x"),
        "verse": ("X.........x.....", "X.....x.........", "X.........x.....", "X..x......x.....",
                  "X.........x.....", "X.....x.........", "X.........x..x..", "X..x..x......x.."),
        "pre": ("X...............", "X.........x.....", "X...............", "X.....x.........",
                "X.....x...x.....", "X..x......x.....", "X.....x...x.....", "X..x..x...x....."),
        "fill": ("X..x............", "X..x..x........."), "stop": ("X..x............",)}),
    Part("Clap", "drums", "drum", low=CLAP, volume=104, velocity=106, rows={
        "all": ("........x.......", "........x.......", "........x.......", "........x..x...."), "verse": ("........x.......",), "pre": ("........x.......",)}),
    Part("Snare", "drums", "drum", low=SNARE, volume=86, velocity=92, rows={
        "all": ("........x.......", "........x......o", "........x.......", "........x.....oo"), "verse": ("........o.......", "........o......g"),
        "pre": ("........o.......", "........x......o", "........x...o...", "........x.x.xxxx"),
        "fill": ("........x..o.oxx", "........x.oox.xx", "........x.....rr")}),
    Part("Hats", "drums", "drum", low=HAT, volume=108, velocity=90, rows={
        "all": ("x.x.x.x.x.xrx.x.", "x.x.x.t.x.x.xrr.", "x.x.x.x.x.xrx.+.", "x.xrx.x.t.t.rrrr"),
        "verse": ("x.x.x.x.x.x.x.x.", "x.x.x.t.x.x.x.x.", "x.x.x.x.x.x.x.x.", "x.x.x.x.x.x.rrrr"),
        "pre": ("x...x...x...x...", "x...x...x...x.x.", "x.x.x.x.x.x.x.x.", "x.x.x.x.rrrr....",
                "x.x.x.x.x.x.x.x.", "x.x.x.t.x.x.x.x.", "x.x.x.x.x.xrx.x.", "x.x.x.x.rrrr....")}),
    Part("Rim", "drums", "drum", low=RIM, volume=70, velocity=80, rows={"all": ("...o......o.....", "......o.......o.")}),
    Part("808", "bass", "line", program=38, low=28, volume=104, velocity=108, gate=.96, sample=r"808.*long|long.*808", rows={
        "all": ("R-----R---R--R--", "R--R------R---O-", "R-----R---R--R--", "R--R--R---R---O-",
                "R-----R---R--R--", "R--R------R---O-", "R-----R---R--R--", "R--R--R------5-O"),
        "verse": ("R---------R-----", "R-----R-------O-", "R---------R-----", "R--R------R---O-",
                  "R---------R-----", "R-----R-------O-", "R---------R--R--", "R--R--R------5-O"),
        "pre": ("R---------------", "R---------R-----", "R---------------", "R-----R---------",
                "R-----R---R-----", "R--R------R---O-", "R-----R---R-----", "R--R--R---R-----"),
        "fill": ("R--R------------", "R--R--R---------"), "stop": ("R--R------------",)}),
    Part("Dark Keys", "keys", "chord", program=4, low=53, voice=("1", "3", "5"), volume=64, velocity=78, gate=.95, sample=r"\bkeys\b", rows={
        "all": ("x-------..x-----", "x---------------")}),
    Part("Bell", "arp", "arp", program=11, low=72, voice=("1", "3", "5"), volume=66, velocity=76, gate=1.0, pan=22, sample=r"\bbell\b", rows={
        "all": ("1--.3--.2---....", "4--.3--.1---....")}),
    Part("Pad", "pad", "chord", program=95, low=48, voice=("1", "5"), volume=87, velocity=70, gate=1.0, tone={"bright": 1, "slow": 3, "moving": 5, "wide": 4, "rough": 2}, sample=r"\bpad\b", rows={
        "all": ("x---------------",)}),
    COUNTER, VOX,
))

# 요즘 팝: 복고풍 그루브(베이스가 옥타브로 튕기고 뮤트 기타가 사이를 채움) + 신스
POP = Sheet("팝 밴드", kit=24, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=106, velocity=110, rows={
        "all": ("X...X...X...X...",) * 3 + ("X...X...X...X.x.",), "verse": ("X.....x.x.......", "X.....x.x..x...."),
        "pre": ("X...............", "X.......X.......", "X...............", "X.......X.......") + ("X.......X.......", "X.......X.x.....") * 2,
        "fill": ("X...X...X.......",), "stop": ("X...X...X.......",)}),
    Part("Clap", "drums", "drum", low=CLAP, volume=92, velocity=100, rows={"all": ("....x.......x...",), "stop": ("....x...x.......",)}),
    Part("Snare", "drums", "drum", low=SNARE, volume=94, velocity=98, rows={
        "all": ("....x..g.g..x...", "....x..g.g..x..g"), "pre": ("............x...", "....x.......x...") * 2 + ("....x.......x...", "....x..g....x.oo") * 2,
        "fill": ("....x..g.g..xoxx", "....x..x.x..xxxx"), "stop": ("....x...x.......",)}),
    Part("Hats", "drums", "drum", low=HAT, volume=122, velocity=88, rows={
        "all": ("xoxoxoxoxoxoxo+.",), "verse": ("x.o.x.o.x.o.x.oo", "x.o.x.o.x.o.x.+."), "pre": ("x...x...x...x...",) * 4 + ("x.o.x.o.x.o.x.o.", "x.o.x.o.x.o.x.oo") * 2, "stop": ("xoxoxoxox.......",)}),
    Part("Bass", "bass", "line", program=33, low=28, volume=111, velocity=102, gate=.8, rows={
        "all": ("R.O.R.O.R.ORR.O7", "R.O.R.O.R.OR5.7>"),
        "verse": ("R--...R.R-..O.7.", "R--...R.R-.O5.7>"),
        "stop": ("R.O.R.O.R.......",)}),
    Part("Keys", "keys", "chord", program=4, low=57, voice=("1", "3", "5", "7"), volume=76, velocity=84, gate=.8, pan=-16, sample=r"\bkeys\b", rows={
        "all": ("x-..x-.x-...x-..", "x-..x-.x-..x-.x-"), "verse": ("x-----..x---....",), "stop": ("x-..x-..x.......",)}),
    Part("Cut Guitar", "arp", "chord", program=27, low=64, voice=("3", "5", "7", "1"), volume=74, velocity=84, gate=.45, strum=.008, pan=34, rows={
        "all": ("..xo..x..ox..xo.", "..xo..x..ox.x.o."), "verse": ("..x...o...x...o.",)}),
    Part("Pad", "pad", "chord", program=90, low=55, voice=("1", "3", "5"), volume=61, velocity=74, gate=1.0, tone={"bright": 3, "slow": 3, "moving": 2, "wide": 3, "rough": 2}, sample=r"\bpad\b", rows={
        "all": ("x---------------",)}),
    replace(COUNTER, program=48, volume=92), VOX,
))

# R&B: 느리고 뒤로 눕는 그루브, 9음까지 쌓은 전자 피아노, 멜로디가 쉬는 자리에 답하는 기타
RNB = Sheet("R&B 밴드", kit=24, swing=.045, sounds={SNARE: "snare_soft", KICK: "kick_soft"}, parts=(
    Part("Kick", "drums", "drum", low=KICK, volume=104, velocity=108, rows={
        "all": ("X......x..x.....", "X.....x...x..x..", "X......x..x.....", "X..x...x..x....."),
        "verse": ("X.........x.....", "X......x..x....."),
        "pre": ("X...............", "X.........x.....", "X...............", "X......x........", "X......x..x.....", "X.....x...x.....", "X......x..x.....", "X..x...x..x....."), "stop": ("X......x........",)}),
    Part("Snare", "drums", "drum", low=SNARE, volume=110, velocity=100, late=.02, rows={
        "all": ("....x..g....x...", "....x....g..x..g"), "pre": ("............x...", "....x.......x...") * 2 + ("....x.......x...", "....x....g..x..g") * 2,
        "fill": ("....x..g....x.oo", "....x..g..o.x.xx"), "stop": ("....x...........",)}),
    Part("Hats", "drums", "drum", low=HAT, volume=115, velocity=84, rows={
        "all": ("x.oox.o.x.ooxro.", "x.o.x.oox.t.x.+."), "verse": ("x.o.x.o.x.o.x.oo", "x.o.x.o.x.o.xro."),
        "pre": ("x...x...x...x...",) * 4 + ("x.o.x.o.x.o.x.o.", "x.o.x.o.x.o.xro.") * 2}),
    Part("Rim", "drums", "drum", low=RIM, volume=70, velocity=78, rows={"all": ("...o......o.....", "......o...o...o.")}),
    Part("Bass", "bass", "line", program=33, low=28, volume=112, velocity=98, gate=.95, late=.01, rows={
        "all": ("R-----.R--5-7-..", "R-----R-..5--O-.", "R-----.R--5-7-..", "R--O--.R--5-7-.>"),
        "verse": ("R--------.5---..", "R------R--5---.>")}),
    Part("Electric Piano", "keys", "chord", program=4, low=55, voice=("3", "5", "7", "9"), volume=67, velocity=80, gate=.95, strum=.018, late=.015, pan=-12,
         sample=r"\bkeys\b", rows={"all": ("x-----.x--------", "x-----..x---o---"), "verse": ("x---------------", "x---------o-----")}),
    Part("Clean Guitar", "arp", "arp", program=27, low=64, voice=("1", "3", "5", "7"), volume=85, velocity=74, gate=.9, late=.015, pan=30, answer=True, rows={
        "all": ("....4.3.2-1.3--.", "........1.2.4.3-")}),
    Part("Pad", "pad", "chord", program=89, low=52, voice=("1", "5", "7"), volume=70, velocity=70, gate=1.0, sample=r"\bpad\b", rows={
        "all": ("x---------------",)}),
    replace(COUNTER, volume=74), VOX,
))

SHEETS = {"kpop": KPOP, "trap": HIPHOP, "pop": POP, "rnb": RNB}

__all__ = ["SHEETS"]
