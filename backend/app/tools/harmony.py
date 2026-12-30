"""화성 도구: analyze_harmony · suggest_reharmonization · suggest_chords (읽기만) · apply_chords · choose_chords (편집).

- analyze_harmony: 조성 · 코드 · 로마숫자 · 화성 기능을 읽는다
- suggest_reharmonization: 색깔이 다른 대리코드 진행 3개 (멜로디와 센 부딪힘은 뺀 것)
- apply_chords: 그 제안대로 건반 · 패드 · 베이스 음을 바꾼다 (편집 도구 — 미리보기로)
- suggest_chords: 화음 트랙이 없는 멜로디에 붙일 코드 후보. 분위기를 주면 실제 곡에서 뽑은 진행(harmony/progressions.py) 중 멜로디에 맞는 것,
  안 주면 색(기본 · 어둡게 · 밝게 · 세련되게 · 애틋하게)마다 계산한 것
- choose_chords: 그중 하나를 곡의 코드로 정한다 — 이어서 까는 베이스 · 패드 · 반주가 모두 이 코드를 따른다. 고르는 건 LLM

계산은 app/harmony가 하고, 에이전트는 결과를 설명만 한다 (음 목록을 보고 코드를 짐작하지 않게).
"""

from __future__ import annotations

import math
from dataclasses import replace
from random import Random
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.harmony import ChordSpan
from app.harmony.analyze import family
from app.harmony.harmonize import COLORS, GENRE_COLOR, GENRE_LOOPS, STAY_LOOPS, STAYS, drill_loops, harmonize, known_color, loop, needs_harmony, plan_genre, read_chords
from app.harmony.progressions import GENRE, Mood, bank, ranked, rare, turn
from app.harmony.reharm import INTERVALS, Suggestion, suggest
from app.harmony.voicing import apply_progression
from app.models.project import ChordPlan, Project
from app.tools.base import NOTHING_CHANGED, Bar, ToolError, ToolResult

FUNCTION_KO = {
    "T": "토닉",
    "S": "서브도미넌트",
    "D": "도미넌트",
    "부속": "부속 딸림화음",
    "차용": "차용 화음",
    "": "코드 없음",
}


class AnalyzeHarmonyArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bars: tuple[Bar, Bar] | None = Field(
        default=None, description="이 마디 범위의 코드만 [시작, 끝] (끝 포함). 조성은 언제나 곡 전체로 정한다. 없으면 곡 전체"
    )
    beats: tuple[float, float] | None = Field(
        default=None, description="박 범위 [시작, 끝) — 화면에서 고른 부분처럼 마디 중간부터일 때. bars와 함께 쓰지 마"
    )

    @model_validator(mode="after")
    def _check(self) -> "AnalyzeHarmonyArgs":
        if self.bars and self.bars[0] > self.bars[1]:
            raise ValueError("bars는 [시작, 끝] 순서여야 해요 (시작 <= 끝).")
        if self.beats and (self.beats[0] < 0 or self.beats[0] >= self.beats[1]):
            raise ValueError("beats는 [시작, 끝) 순서여야 해요 (0 <= 시작 < 끝).")
        if self.bars and self.beats:
            raise ValueError("bars와 beats는 함께 쓸 수 없어요. 하나만 써요.")
        return self


def certainty(confidence: float) -> str:
    """1등과 2등 조성 점수 차 → 말. 낮으면 다음 후보도 함께 말하게 한다."""
    return "높음" if confidence >= 0.2 else "보통" if confidence >= 0.08 else "낮음"


NO_NOTES = "화음을 읽을 음이 없어요 (드럼만 있거나 음이 없음)."


def _range(args: AnalyzeHarmonyArgs, bpb: float, song_end: float) -> tuple[float, float]:
    if args.bars:
        return (args.bars[0] - 1) * bpb, args.bars[1] * bpb
    if args.beats:
        return args.beats
    return 0.0, song_end


def _where(beat: float, bpb: float) -> str:
    bar = int(beat // bpb) + 1
    rest = beat - (bar - 1) * bpb
    return f"{bar}마디" if abs(rest) < 1e-6 else f"{bar}마디 {rest + 1:g}박"


def analyze_harmony(project: Project, args: AnalyzeHarmonyArgs | None = None) -> ToolResult:
    args = args or AnalyzeHarmonyArgs()
    a = read_chords(project)
    if not a.chords:
        return ToolResult(summary=NO_NOTES, data={"key": None, "chords": []})

    bpb = a.beats_per_bar
    start, end = _range(args, bpb, a.chords[-1].end)
    chords = [c for c in a.chords if c.end > start + 1e-6 and c.start < end - 1e-6]
    if not chords:
        raise ToolError(f"그 범위에는 음이 없어요. 곡은 {project.bar_count}마디예요.", code="empty_range")

    def where(beat: float) -> str:
        return _where(beat, bpb)

    rows = [
        f"{where(c.start)} {c.name}" + (f" ({c.roman}, {FUNCTION_KO[c.function]})" if c.roman else "")
        for c in chords
    ]
    k = a.key
    whole = len(chords) == len(a.chords)
    # 물어본 범위 이름: "9~12마디", "16마디", "5마디 3박~6마디"
    a0, a1 = max(start, chords[0].start), min(end, chords[-1].end)
    first, last = int(a0 // bpb) + 1, int((a1 - 1e-6) // bpb) + 1
    if whole:
        span = "곡 전체"
    elif abs(a0 % bpb) > 1e-6:
        span = f"{where(a0)}~{last}마디"
    else:
        span = f"{first}마디" if first == last else f"{first}~{last}마디"
    return ToolResult(
        summary=f"조성 {k.name} · {span} 코드 {len(chords)}개",
        data={
            "key": k.name,  # 답에도 이 이름 그대로 ("C 장조"로 바꾸지 않음)
            "key_certainty": certainty(k.confidence),
            "other_keys": k.alternatives,  # 확실도가 낮으면 함께 말할 후보
            "chords": rows,  # 같은 코드가 이어지면 하나로 합쳐 있다 (다음 코드 시작 전까지 계속)
            "progression": " → ".join(c.name for c in chords),
        },
    )


class SuggestReharmonizationArgs(AnalyzeHarmonyArgs):
    bars: tuple[Bar, Bar] | None = Field(default=None, description="이 마디 범위의 코드만 바꿔 [시작, 끝] (끝 포함). 없으면 곡 전체")


FEEL = {
    "가볍게": "같은 기능 코드 · 텐션만 더해 원래 느낌 그대로 조금 더 풍성하게",
    "재지하게": "다음 코드로 끌어당기는 딸림7을 끼우고, 으뜸화음 앞은 트라이톤 대리",
    "색다르게": "같은 으뜸음의 반대 조에서 빌려온 화음으로 분위기를 바꿈",
}
MAX_CHANGES = 8  # LLM에 보내는 바꾼 곳 목록 (긴 곡은 되풀이가 많다. 화면에는 모두)


def _chord_view(c: ChordSpan) -> dict:
    return {"start": c.start, "end": c.end, "name": c.name, "roman": c.roman, "function": c.function}


def _suggestions(project: Project, args: SuggestReharmonizationArgs):
    """(분석, 제안들, 범위 [start, end), 범위 이름). suggest_reharmonization · apply_chords가 같은 범위로 같은 제안을 계산한다."""
    bpb = project.beats_per_bar
    start, end = _range(args, bpb, float("inf"))
    a, sugs = suggest(project, start, None if end == float("inf") else end)
    if a.chords and not any(c.root is not None and start - 1e-6 <= c.start < end - 1e-6 for c in a.chords):
        raise ToolError(f"그 범위에서 시작하는 코드가 없어요. 곡은 {project.bar_count}마디예요.", code="empty_range")
    if args.bars:
        span = f"{args.bars[0]}마디" if args.bars[0] == args.bars[1] else f"{args.bars[0]}~{args.bars[1]}마디"
    elif args.beats:
        span = f"{_where(start, bpb)}부터"
    else:
        span = "곡 전체"
    return a, sugs, start, end, span


def _change_lines(s: Suggestion, bpb: float) -> list[str]:
    return [f"{_where(ch.start, bpb)} {ch.before} → {' · '.join(ch.after)} ({ch.kind})" for ch in s.changes]


def suggest_reharmonization(project: Project, args: SuggestReharmonizationArgs | None = None) -> ToolResult:
    args = args or SuggestReharmonizationArgs()
    bpb = project.beats_per_bar
    a, sugs, start, end, span = _suggestions(project, args)
    if not a.chords:
        return ToolResult(summary=NO_NOTES, data={"key": None, "suggestions": []})
    if not sugs:
        return ToolResult(
            summary=f"{span}에 바꿀 만한 대리코드가 없어요",
            data={"key": a.key.name, "suggestions": [], "why": "코드마다 대리코드가 멜로디와 세게 부딪히거나, 이미 텐션이 많은 코드예요"},
        )

    inside = lambda c: start - 1e-6 <= c.start < end - 1e-6  # noqa: E731
    items, views = [], []
    for no, s in enumerate(sugs, 1):
        changes = _change_lines(s, bpb)
        extra = [f"외 {len(changes) - MAX_CHANGES}곳"] if len(changes) > MAX_CHANGES else []
        item = {"no": no, "style": s.style, "feel": FEEL[s.style], "progression": " → ".join(c.name for c in s.chords if inside(c)),
                "changes": changes[:MAX_CHANGES] + extra}
        if s.rubs:
            item["rubs"] = s.rubs[:4]  # 약박에서 살짝 부딪히는 멜로디 음 (센 부딪힘은 이미 뺐다)
        items.append(item)
        views.append({"style": s.style, "feel": FEEL[s.style], "chords": [_chord_view(c) for c in s.chords],
                      "changes": changes, "rubs": s.rubs})
    # 카드의 "이걸로 바꾸기"가 같은 범위로 apply_chords를 부르게 마디 범위를 함께 보낸다 (고른 부분은 마디 단위로)
    bars = list(args.bars) if args.bars else [int(start // bpb) + 1, math.ceil(end / bpb - 1e-6)] if args.beats else None
    return ToolResult(
        summary=f"조성 {a.key.name} · {span} 리하모니 제안 {len(sugs)}개 ({' · '.join(s.style for s in sugs)})",
        # 제안을 설명하다 "분위기를 바꿨어요"라고 해 이미 바꾼 것처럼 들렸다 (평가 R02, 2026-11-26 다섯 번 중 다섯 번)
        data={"key": a.key.name, "suggestions": items, "note": "제안만 했고 음은 아직 그대로 — 답에서 '바꿨어요'가 아니라 '바꿔 볼 수 있어요'"},
        view={"reharm": {"base": [_chord_view(c) for c in a.chords], "suggestions": views, "bars": bars}},
    )


class ApplyChordsArgs(SuggestReharmonizationArgs):
    style: Literal["가볍게", "재지하게", "색다르게"] = Field(description="suggest_reharmonization 제안 이름")


def apply_chords(project: Project, args: ApplyChordsArgs) -> ToolResult:
    """제안을 같은 범위로 다시 계산해 그대로 음을 바꾼다 (LLM이 코드 목록을 옮겨 적지 않게)."""
    a, sugs, _, _, span = _suggestions(project, args)
    if not a.chords:
        raise ToolError(NO_NOTES, code="no_chords")
    s = next((s for s in sugs if s.style == args.style), None)
    if s is None:
        have = " · ".join(x.style for x in sugs) or "없음"
        raise ToolError(f"{span}에는 '{args.style}' 제안이 없어요 (바꿀 만한 대리코드가 없음). 있는 제안: {have}", code="no_suggestion")
    new, counts = apply_progression(project, a.chords, s.chords)
    total = sum(counts.values())
    if not total:
        return ToolResult(project=project, summary=NOTHING_CHANGED)
    new = new.model_copy(update={"chord_plan": None})  # 이제 깔린 화음이 곡의 코드다
    lines = _change_lines(s, project.beats_per_bar)
    shown = ", ".join(lines[:3]) + (f" 외 {len(lines) - 3}곳" if len(lines) > 3 else "")
    return ToolResult(
        project=new,
        changed_notes=total,
        summary=f"{', '.join(counts)} 트랙 {total}개 음을 {args.style} 제안 코드로 바꿨어요 ({shown})",
        data={"changes": lines[:MAX_CHANGES], "tracks": counts},
    )


# ---------- 멜로디에 붙일 코드 고르기 ----------

COLOR_FEEL = {
    "기본": "으뜸 · 딸림 · 버금딸림 중심의 또렷하고 무난한 진행",
    "어둡게": "단화음 중심 — 쓸쓸하고 가라앉은 느낌",
    "밝게": "장화음 중심 — 시원하고 벅찬 느낌",
    "세련되게": "7화음에 조성 밖 코드를 끼워 다음 코드로 끌어당기는, 재즈 · 시티팝 같은 느낌",
    "애틋하게": "버금딸림 → 딸림에서 으뜸으로 안 가고 단화음으로 흐르는, J-POP 후렴에 흔한 진행 — 벅차면서 애틋한 느낌",
}
DEGREE = {0: "근음", 1: "b9", 2: "9음", 3: "단3음", 4: "장3음", 5: "11음", 6: "b5", 7: "5음", 8: "b13", 9: "6음", 10: "b7음", 11: "장7음"}
MAX_REASONS = 6


MAX_CANDIDATES = 6
KEPT = 0.8  # 멜로디와 부딪혀 진행이 이만큼도 안 남으면 후보에서 뺀다
WORSE = 0.15  # 멜로디가 코드 음 위에 있는 비율이 '기본' 코드보다 이만큼 넘게 낮으면 뒤로 미룬다
AT_LEAST = 3  # 그래서 이보다 적게 남으면 미룬 것 중 멜로디에 가장 맞는 것으로 채운다


class SuggestChordsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mood: list[Mood] | None = Field(default=None, min_length=1, max_length=3, description=(
        "사용자가 말한 분위기에 가까운 것. 주면 그 분위기의 곡들에 많이 나오는 진행을 후보로 준다. "
        "\"세련되게 · 재즈바처럼\"같이 여기 없는 느낌이거나 추천만 물으면 비워 둬"))
    style: Literal["lofi", "boombap", "house", "trap", "pop", "rock", "funk", "soul", "jazz", "latin", "jpop", "kpop", "rnb", "drill", "melodic", "rage", "plugg", "jersey", "reggaeton", "afrobeats", "kpop_hiphop", "synthpop", "ballad", "acoustic", "trapsoul", "neosoul", "deephouse", "techhouse", "amapiano", "ukgarage", "traprock"] | None = Field(
        default=None, description="말한 장르 (arrange의 style과 같게)")


class ChooseChordsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    color: str = Field(
        description="suggest_chords 후보의 color 그대로, 또는 그 장르에서 되풀이하는 진행 (록 · 펑크 · 소울 · 재즈 · 라틴 · J-POP · K-POP · 힙합 · R&B — 장르로 arrange · generate_하면 알아서 정해지니 진행만 장르로 바꿀 때만)")

    @field_validator("color")
    @classmethod
    def _known(cls, color: str) -> str:
        if not known_color(color):
            raise ValueError("모르는 color예요. suggest_chords 후보의 color를 그대로 써요.")
        return color


def _needs_tune(project: Project) -> None:
    if needs_harmony(project):
        return
    if any(not t.is_drum and t.notes for t in project.tracks):
        raise ToolError("이미 화음을 치는 트랙이 있어서 코드를 새로 붙이지 않아요. 지금 코드를 바꾸려면 suggest_reharmonization을 써요.",
                        code="has_harmony")
    raise ToolError("코드를 붙일 멜로디가 없어요 (드럼만 있거나 음이 없음).", code="no_melody")


def _bar_names(chords: list[ChordSpan], bpb: float) -> str:
    """마디마다 코드: "Am · Dm–Em · …" (반 마디에 바뀌면 –로)."""
    last = math.ceil(chords[-1].end / bpb - 1e-6)
    bars = []
    for b in range(last):
        bars.append("–".join(c.name for c in chords if c.start < (b + 1) * bpb - 1e-6 and c.end > b * bpb + 1e-6))
    return " | ".join(bars)


def _reasons(project: Project, chords: list[ChordSpan], bpb: float) -> list[str]:
    """코드와 그동안 가장 오래 울리는 멜로디 음의 관계 — LLM이 이유를 지어내지 않고 여기서 골라 말하게. 조성 밖 코드 먼저."""
    tune = [n for t in project.tracks if not t.is_drum for n in t.notes]
    rows: list[tuple[bool, float, str]] = []
    seen = set()
    for c in chords:
        if c.root is None:
            continue
        held: dict[int, float] = {}
        for n in tune:
            over = min(c.end, n.start + n.duration) - max(c.start, n.start)
            if over > 1e-6:
                held[n.pitch % 12] = held.get(n.pitch % 12, 0.0) + over
        if not held or c.name in seen:
            continue
        seen.add(c.name)
        pc = max(held, key=lambda p: held[p])
        outside = c.function in ("부속", "차용")
        rows.append((not outside, c.start, f"{_where(c.start, bpb)} {c.name}({c.roman}{' · ' + FUNCTION_KO[c.function] if outside else ''})"
                     f": 가장 긴 멜로디 음 {NOTE[pc]}가 {DEGREE[(pc - c.root) % 12]}"))
    return [text for *_, text in sorted(sorted(rows)[:MAX_REASONS], key=lambda r: r[1])]


NOTE = ("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")


def _on_chord(project: Project, chords: list[ChordSpan]) -> float:
    """멜로디가 코드 음 위에 있는 시간의 비율."""
    on = total = 0.0
    for c in chords:
        if c.root is None:
            continue
        tones = {(c.root + i) % 12 for i in INTERVALS[c.quality]}
        for n in (n for t in project.tracks if not t.is_drum for n in t.notes):
            over = min(c.end, n.start + n.duration) - max(c.start, n.start)
            if over > 1e-6:
                total += over
                on += over if n.pitch % 12 in tones else 0.0
    return on / total if total else 0.0


def _learned(project: Project, args: SuggestChordsArgs, least: int = AT_LEAST) -> ToolResult | None:
    """분위기 · 장르에 맞는 진행 중 이 멜로디에 거의 그대로 깔리는 것. 하나도 없으면 None."""
    bpb = project.beats_per_bar
    drill = args.style == "drill"  # 자료에 없는 장르지만 제 틀(bII · V)이 있어야 드릴로 들린다
    genre = "드릴" if drill else GENRE.get(args.style or "", "")
    plain = harmonize(project)
    key, floor = plain.key, _on_chord(project, plain.chords) - WORSE
    items: list[dict] = []
    spare: list[tuple[float, dict]] = []
    seen: set = set()
    names = ranked(key.mode, args.mood or [], args.style, f"{project.id}:{project.version}")
    if drill:
        names = drill_loops(key.mode, args.mood or [])
        names = Random(f"{project.id}:{project.version}").sample(names, len(names))
    elif args.style in STAYS:  # 후보의 절반은 한 코드에 머무는 것 (실제 곡 스물넷에 열셋)
        held = Random(f"{project.id}:{project.version}:held").sample(STAY_LOOPS[key.mode], 3)
        names = [*(n for pair in zip(held, names) for n in pair), *names[3:]]
    for name in names:
        color = f"{genre}: {name}" if genre else name
        a = harmonize(project, key=key, color=color)
        real = [c for c in a.chords if c.root is not None]
        want = [(key.tonic + root) % 12 for root, _ in loop(name)]
        same = sum(c.end - c.start for c in _by_half(real, bpb) if c.root == want[round(c.start / bpb * 2) % 8])
        bars, on = _bar_names(a.chords, bpb), _on_chord(project, real)
        if same < KEPT * sum(c.end - c.start for c in real) or bars in seen or turn(name) in seen:  # 시작하는 마디만 다른 것은 이 멜로디에 깔리는 앞선 하나만
            continue
        seen |= {bars, turn(name)}
        minor = sum(c.end - c.start for c in real if family(c.quality) == "min") / sum(c.end - c.start for c in real)
        item = {"color": color, "bars": bars, "단화음 비율": f"{minor:.0%}", **({} if name not in bank() else {"이 진행이 되풀이되는 곡": bank()[name]["songs"]}),
                "멜로디가 코드 음 위에 있는 비율": f"{on:.0%}", "reasons": _reasons(project, a.chords, bpb)}
        if on >= floor:
            items.append(item)
        else:
            spare.append((on, item))
        if len(items) == MAX_CANDIDATES:
            break
    if len(items) < least:
        best = max((on for on, _ in spare), default=0)  # 가장 맞는 것과 비슷하면 분위기 순서대로 — 맞는 순서로만 채우면 어떤 분위기든 같은 셋이었다
        items += [i for _, i in sorted(spare, key=lambda x: x[0] < best - WORSE)[:least - len(items)]]
    if not items:
        return None
    return ToolResult(
        summary=f"조성 {key.name} · {' · '.join(args.mood or [])} 분위기의 곡에 많은 코드 진행 후보 {len(items)}개",
        data={"key": key.name, "candidates": items, "now": project.chord_plan.color if project.chord_plan else "안 고름",
              "note": "아직 아무것도 안 바뀌었어요. 말한 분위기의 곡에 많이 나오는 진행들이고, 비슷하게 어울리면 곡마다 순서가 달라요. 어두운 쪽이면 단화음 비율이 높은 것이 더 어둡게 들려요. 사용자의 말에 맞는 하나를 골라 choose_chords로 정하고, "
                      "같은 차례에 arrange나 generate_로 깔아 (progression은 비워 둬). 답에서 고른 까닭은 이 결과만 근거로 한두 문장"},
    )


ENOUGH = 5  # 후보가 이만큼은 있어야 곡마다 다르게 들린다
FIT = 5  # %p. 멜로디가 코드 음 위에 있는 비율이 가장 맞는 진행보다 이만큼 넘게 낮으면 안 쓴다
FIT_OWN = 8  # 자료가 없어 손으로 짠 틀만 있는 장르는 후보가 적어 더 넓게 (5로는 라틴 여섯 곡이 모두 같은 코드)


def _own(project: Project, genre: str | None) -> list[dict]:
    """자료에서 못 고를 때(J-POP · 펑크 · 소울 · 재즈 · 라틴은 자료에 없다): 그 장르의 틀 하나씩과 틀을 섞어 멜로디에 맞춘 것, 틀도 없는 장르는 코드 색"""
    key = harmonize(project).key
    out = []
    for color in (genre, *(f"{genre}: {text}" for text in GENRE_LOOPS[genre][key.mode])) if genre else COLORS:
        a = harmonize(project, key=key, color=color)
        real = [c for c in a.chords if c.root is not None]
        if not real:
            continue
        minor = sum(c.end - c.start for c in real if family(c.quality) == "min") / sum(c.end - c.start for c in real)
        out.append({"color": color, "단화음 비율": f"{minor:.0%}", "멜로디가 코드 음 위에 있는 비율": f"{_on_chord(project, real):.0%}"})
    return out


def plan_song(project: Project, style: str | None, mood: list[Mood] | None) -> Project:
    """코드를 안 고르고 바로 까는 곡: 장르의 틀 하나로 정하면 같은 노래에 늘 같은 코드라, 그 분위기 · 장르의 진행 가운데 곡마다 하나 (2026-12-28)"""
    plain = plan_genre(project, style if style in GENRE_COLOR else "kpop")  # 틀이 없는 장르는 따라갈 화음이 있는지만 본다
    if not style or project.chord_plan or not plain.chord_plan:  # 이미 골랐거나 따라갈 화음 · 베이스가 있다
        return project
    percent = lambda c, what: int(c[what].rstrip("%"))  # noqa: E731
    found = _learned(project, SuggestChordsArgs(mood=mood, style=style), MAX_CANDIDATES) if style in GENRE else None  # type: ignore[arg-type]
    picks = found.data["candidates"] if found else []
    picks = [c for c in picks if (name := c["color"].rpartition(": ")[2]) not in bank() or not rare(name, style)] or picks
    if len(picks) < ENOUGH:
        picks = [*picks, *(c for c in _own(project, GENRE_COLOR.get(style)) if c["color"] != "어둡게" or not {"밝음", "신남"} & set(mood or []))]
    if not picks:
        return project
    best = max(percent(c, "멜로디가 코드 음 위에 있는 비율") for c in picks)
    picks = sorted(picks, key=lambda c: -percent(c, "멜로디가 코드 음 위에 있는 비율"))
    fit = FIT if style in GENRE else FIT_OWN
    picks = [c for i, c in enumerate(picks) if percent(c, "멜로디가 코드 음 위에 있는 비율") >= best - (fit if i >= ENOUGH else 2 * fit)]  # 다섯까지는 조금 덜 맞아도
    if style == "drill":
        picks = [c for c in picks if {"밝음", "신남"} & set(mood or []) or percent(c, "단화음 비율") >= 50] or picks
    elif "어두움" in (mood or []):  # 단화음이 많은 셋 가운데 하나
        picks = sorted(picks, key=lambda c: -percent(c, "단화음 비율"))[:3]
    color = Random(f"{project.id}:{project.version}:chords").choice(picks)["color"]
    return project.model_copy(update={"chord_plan": plain.chord_plan.model_copy(update={"color": color})})


def _by_half(chords: list[ChordSpan], bpb: float) -> list[ChordSpan]:
    """반 마디씩 자른 코드."""
    half = bpb / 2
    return [replace(c, start=u * half, end=(u + 1) * half) for c in chords for u in range(round(c.start / half), round(c.end / half))]


def suggest_chords(project: Project, args: SuggestChordsArgs | None = None) -> ToolResult:
    _needs_tune(project)
    if args and args.mood and (learned := _learned(project, args)):
        return learned
    bpb = project.beats_per_bar
    items, same = [], []
    by_name: dict[tuple, str] = {}
    key = None
    for color in COLORS:
        a = harmonize(project, color=color)
        key = a.key
        real = [c for c in a.chords if c.root is not None]
        mark = tuple((c.start, c.name) for c in real)
        if mark in by_name:
            same.append(f"{color}는 {by_name[mark]}과 똑같이 나와서 뺐어요")
            continue
        by_name[mark] = color
        time = sum(c.end - c.start for c in real) or 1.0
        minor = sum(c.end - c.start for c in real if family(c.quality) == "min") / time
        outside = [c.name for c in real if c.function in ("부속", "차용")]
        items.append({
            "color": color, "feel": COLOR_FEEL[color], "bars": _bar_names(a.chords, bpb),
            "단화음 비율": f"{minor:.0%}", "조성 밖 코드": " · ".join(dict.fromkeys(outside)) or "없음",
            "멜로디가 코드 음 위에 있는 비율": f"{_on_chord(project, real):.0%}",
            "reasons": _reasons(project, a.chords, bpb),
        })
    assert key is not None
    return ToolResult(
        summary=f"조성 {key.name} · 멜로디에 붙일 코드 후보 {len(items)}개 ({' · '.join(i['color'] for i in items)})",
        data={"key": key.name, "candidates": items, **({"same": same} if same else {}), "now": project.chord_plan.color if project.chord_plan else "안 고름",
              "note": "아직 아무것도 안 바뀌었어요. 사용자가 말한 분위기에 맞는 하나를 골라 choose_chords로 정하고, 같은 차례에 arrange나 generate_로 깔아. "
                      "답에서 고른 까닭은 사용자의 말과 이 결과(feel · reasons)만 근거로 한두 문장"},
    )


def choose_chords(project: Project, args: ChooseChordsArgs) -> ToolResult:
    _needs_tune(project)
    tune = [t.id for t in project.tracks if not t.is_drum and t.notes]
    if project.chord_plan and project.chord_plan.color == args.color:
        return ToolResult(project=project, summary=f"코드는 이미 '{args.color}'예요. 이어서 까는 트랙이 이 코드를 따라요")
    new = project.model_copy(update={"chord_plan": ChordPlan(color=args.color, track_ids=tune)})
    a = harmonize(project, color=args.color)
    return ToolResult(
        project=new, changed_settings=True,
        summary=f"멜로디에 붙일 코드를 '{args.color}'로 정했어요 ({a.key.name}): {_bar_names(a.chords, project.beats_per_bar)}. "
                "소리는 아직 없고, 이어서 까는 베이스 · 패드 · 반주가 이 코드를 따라요",
    )
