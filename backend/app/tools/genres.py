"""장르를 말하지 않고 반주를 통째로 부탁했을 때 보여 줄 장르 셋 (화면 카드에서 들어 보고 고른다).

미디만으로는 장르를 알 수 없다 — 같은 멜로디도 힙합이 되고 팝이 된다. 그래서 하나로 정하지 않고 셋을 깔아 보여 준다 (2026-12-28).
고르는 근거는 이미 있는 악기 · 드럼 킷뿐이고, 없으면 곡마다 다르게 낸다. "bpm으로 장르선택은 말도안되는거아니야??" (2026-12-29):
템포는 그 장르의 리듬이 도저히 안 되는 것을 빼는 데만 쓴다. 템포 폭은 장르가 적힌 샘플(트랩 425 · R&B 51 · 로파이 61개)과 실제 드러머 연주(Groove MIDI),
자료가 없는 K-POP · 하우스 · J-POP은 흔히 말하는 폭.
"""

from __future__ import annotations

from collections.abc import Callable
from math import log2
from random import Random

from app.generate.drums import KIT_STYLES
from app.models.project import Project
from app.models.sound import heard_program
from app.tools.base import ToolError, ToolResult
from app.tools.instrument import display_name

TITLE = {"trap": "트랩", "melodic": "멜로딕 트랩", "rage": "레이지", "plugg": "플러그", "jersey": "저지 클럽", "pop": "팝", "kpop": "K-POP", "rnb": "R&B", "jpop": "J-POP", "funk": "펑크", "house": "하우스", "lofi": "로파이",
         "boombap": "붐뱁", "drill": "드릴", "reggaeton": "레게톤", "afrobeats": "아프로비츠", "rock": "록", "soul": "소울", "jazz": "재즈", "latin": "라틴",
         "kpop_hiphop": "K-POP 힙합 댄스", "synthpop": "신스팝", "ballad": "발라드", "acoustic": "어쿠스틱 팝", "trapsoul": "트랩소울", "neosoul": "네오소울", "deephouse": "딥 하우스", "techhouse": "테크 하우스",
         "amapiano": "아마피아노", "ukgarage": "UK 개러지", "traprock": "트랩 록"}
TEMPO = {"trap": (120, 160), "pop": (90, 128), "kpop": (98, 132), "rnb": (62, 100), "jpop": (135, 190), "funk": (88, 114), "house": (116, 130),
         "lofi": (70, 88), "boombap": (84, 100), "rock": (105, 148), "soul": (76, 108), "jazz": (105, 215), "latin": (92, 126),
         "melodic": (120, 165), "rage": (142, 172), "plugg": (130, 165), "jersey": (126, 148), "drill": (136, 150), "reggaeton": (86, 102), "afrobeats": (96, 114),
         "kpop_hiphop": (125, 156), "synthpop": (92, 134), "ballad": (58, 86), "acoustic": (76, 122), "trapsoul": (118, 160), "neosoul": (72, 98), "deephouse": (117, 126), "techhouse": (122, 132),
         "amapiano": (107, 116), "ukgarage": (126, 138), "traprock": (126, 182)}
TOO_FAR = .3  # 옥타브. 템포가 폭에서 이보다(23%쯤) 벗어나면 뺀다
FEEL = {"trap": 2.0, "drill": 2.0, "melodic": 2.0, "rage": 2.0, "plugg": 2.0, "kpop_hiphop": 2.0, "trapsoul": 2.0, "traprock": 2.0, "rnb": .5}  # 적힌 템포의 두 배 · 절반으로도 느끼는 장르 (70 BPM 트랩, 140 BPM R&B)
HIPHOP = ("trap", "melodic", "rage", "drill", "plugg", "boombap", "jersey", "lofi", "traprock")  # "힙합안에 장르가 여러개야" (2026-12-29): 힙합이라고만 하면 이 가운데 셋
KINDS = {"hiphop": HIPHOP, "kpop": ("kpop", "kpop_hiphop", "synthpop", "ballad", "acoustic"), "pop": ("pop", "synthpop", "ballad", "acoustic"), "rnb": ("rnb", "trapsoul", "neosoul"),
         "house": ("house", "deephouse", "techhouse", "amapiano", "ukgarage")}  # "힙합뿐만아니라 다른장르도 여러가지있는거아니야??" (2026-12-29)
NOW = ("trap", "melodic", "rage", "plugg", "boombap", "jersey", "pop", "kpop", "rnb", "house", "drill", "reggaeton", "afrobeats", "kpop_hiphop", "synthpop", "ballad", "acoustic", "trapsoul", "neosoul", "deephouse", "techhouse", "amapiano", "ukgarage", "traprock")  # "팝이나 트랩 하우스가 요즘 노래아니야?? rnb도 있고" (2026-12-23) — 비슷하면 이쪽을 먼저
MOST_HIPHOP = 2  # "힙합이라고안해도 이게 다어울릴순있는거잖아" (2026-12-29): 갈래끼리는 다른 노래로 들리니 둘까지. 셋이 다 힙합이면 다른 장르를 못 들어 본다
FAMILY = ({"kpop", "kpop_hiphop"}, {"kpop", "synthpop"}, {"pop", "synthpop"}, {"pop", "acoustic"}, {"ballad", "acoustic"}, *({a, b} for name in ("rnb", "house") for a in KINDS[name] for b in KINDS[name] if a < b), {"trap", "trapsoul"}, {"rage", "traprock"}, {"trap", "kpop_hiphop"}, {"soul", "neosoul"}, {"rock", "traprock"}, {"boombap", "neosoul"}, {"trap", "melodic"}, {"trap", "rage"}, {"trap", "plugg"}, {"trap", "drill"}, {"boombap", "lofi"}, {"jersey", "house"}, {"reggaeton", "latin"}, {"reggaeton", "afrobeats"}, {"latin", "afrobeats"}, {"pop", "kpop"}, {"rnb", "soul"}, {"rock", "jpop"})  # 셋이 서로 다르게 들리도록 한 갈래에서 하나만
HINTS: dict[str, Callable[[int], bool]] = {  # 이미 있는 악기
    "rock": lambda p: 29 <= p <= 31, "jpop": lambda p: 29 <= p <= 31, "jazz": lambda p: p in (26, 32) or 56 <= p <= 67, "funk": lambda p: p in (7, 28, 36, 37),
    "rnb": lambda p: p in (4, 5), "neosoul": lambda p: p in (4, 5), "acoustic": lambda p: p in (24, 25), "traprock": lambda p: 27 <= p <= 31, "lofi": lambda p: p in (4, 5), "soul": lambda p: 16 <= p <= 18 or 56 <= p <= 67, "latin": lambda p: p in (24, 114),
    "house": lambda p: p in (38, 39), **dict.fromkeys(("trap", "melodic", "rage", "plugg"), lambda p: p in (38, 39))}  # 신스 리드(80 ~ 87)는 어느 장르에나 있다


def score(project: Project, style: str) -> float:
    low, high = TEMPO[style]
    off = min(max(log2(low / t), log2(t / high), 0) for t in (project.tempo, project.tempo * FEEL.get(style, 1)))
    here = {heard_program(t) for t in project.tracks if not t.is_drum and t.notes}
    kits = {KIT_STYLES.get(t.program) for t in project.tracks if t.is_drum}
    chance = Random(f"{project.id}:{style}").random()  # 80 BPM이면 40곡 모두 R&B · 힙합 · 로파이였다
    return chance - 9 * (off > TOO_FAR) + .4 * (style in NOW) + 1 * any(map(HINTS.get(style, lambda p: False), here)) + 3 * (style in kits)


def ranked(project: Project, among: str | None = None) -> list[str]:
    """보여 줄 순서. 앞의 셋은 서로 다른 갈래. among = hiphop · pop …이면 그 갈래만 (KINDS)"""
    if among:
        return sorted(KINDS[among], key=lambda s: -score(project, s))
    order = sorted(TITLE, key=lambda s: -score(project, s))
    first: list[str] = []
    for s in order:
        if len(first) < 3 and not (s in HIPHOP and sum(x in HIPHOP for x in first) >= MOST_HIPHOP) and not any({s, x} <= f for x in first for f in FAMILY):
            first.append(s)
    return first + [s for s in order if s not in first]


def _sounds(before: Project, after: Project) -> str:
    """카드에 적을 악기: 드럼 · 베이스 · 건반 … (소리 이름이 같은 것은 한 번)"""
    old = {t.id for t in before.tracks}
    new = [t for t in after.tracks if t.id not in old and t.notes]
    names = ["드럼"] * any(t.is_drum for t in new) + ["808 베이스" if t.name == "808" else display_name(t.program) for t in new if not t.is_drum]
    return " · ".join(list(dict.fromkeys(names))[:6])


def offer(project: Project, args: dict, run: Callable[[Project, dict], ToolResult]) -> ToolResult:
    """셋을 실제로 깔아 보고 카드로. 곡은 바꾸지 않는다. run(곡, 인자) = arrange"""
    made: list[dict] = []
    failed: ToolError | None = None
    order = ranked(project, args.get("style"))
    for style in order:
        try:
            done = run(project, {**args, "style": style})
        except ToolError as e:
            failed = e
            continue
        assert done.project is not None
        made.append({"style": style, "title": TITLE[style], "sounds": _sounds(project, done.project)})
        if len(made) == 3:
            break
    if not made and failed:  # 어느 장르로도 안 되는 것은 부탁이 잘못된 것 (없는 트랙 …)
        raise failed
    names = " · ".join(m["title"] for m in made)
    return ToolResult(
        summary=f"{f'{TITLE.get(broad, '힙합')}의 갈래' if (broad := args.get('style')) else '장르'}를 말하지 않아서 {names} 반주를 카드로 보여 줬어요 (아직 깔지 않음)",
        data={"offered": made, "tell": "아직 아무것도 깔지 않았다. 카드에서 '들어 보기'로 듣고 '이걸로 깔기'로 고르라고, 다른 장르는 말해 달라고 한두 문장으로만. "
                                       "처음부터 끝까지 한 곡을 부탁했으면, 카드는 반주만 깔아 주니 고른 다음 '끝까지 한 곡으로'라고 말해 달라고 덧붙여. "
                                       "깔았다고 말하지 말고 arrange를 다시 부르지 마"},
        view={"genres": {"version": project.version, "args": args, "options": made,
                         "more": [{"style": s, "title": TITLE[s]} for s in order if s not in {m["style"] for m in made}]}})
