"""편곡 한 번에 = 오케스트레이션: arrange(계획표) → 순서대로 실행 → 점검.

LLM은 계획표(어떤 파트를 어느 마디에, 장르 · 진행 · 더 꽉 차게 할 구간)만 쓰고, 순서 · 실행 · 점검은 코드가 한다.
한 번에 여러 파트를 LLM이 생성 도구를 하나씩 이어 부르던 때는 (평가 전 기준선, docs/devlog.md v0.3-9)
- 베이스를 드럼보다 먼저 만들어 킥에 못 맞추고, "5마디부터 드럼이랑 베이스도"에서 패드를 지우고,
- "9마디부터 더 꽉 차게"라고 해 놓고 실제로 더 촘촘한지 보지 않았고, 새 트랙이 멜로디 · 다른 트랙과 반음으로 부딪혀도 몰랐다.

실행 순서: 드럼 → 멜로디 → 베이스(킥에 맞추려고 드럼 다음) → 패드 → 반주 → 아르페지오 (위 화음 트랙은 앞 트랙을 피해 높이를 고른다).
멜로디는 새로 짓는 파트라 사용자가 멜로디를 말했을 때만 — 베이스 · 화음은 멜로디와 부딪히지 않게 음을 고르니 멜로디가 먼저.
장르를 말하면 그 장르에 어울리는 베이스 무늬 · 악기와 반주 악기를 기본으로 (재즈 = 워킹 · 어쿠스틱 베이스 · 피아노).
화음 트랙이 둘 넘게 쌓이면 높이를 나눈다 (패드 아래 · 반주 가운데 · 아르페지오 위).
"더 꽉 차게 · 덜어 내게"(lift) 구간은 드럼 밀도를 한 단계 올리거나 내려 그 구간만 다시 깐다.
말이 없으면 앞은 단순하게 · 뒤로 갈수록 파트마다 조금씩 더 치게 한다 (app/arrange/build.py).
그래도 점검에서 "더 꽉 차게"가 안 찼으면 그 구간에만 반주(또는 아르페지오) 한 겹을 더한다 — 코드가 하는 첫 고치기.
점검은 app/arrange/review.py. 결과는 다른 편집처럼 미리보기 → 적용, 파트마다 "다른 버전"은 지금처럼 generate_* 도구로.
나중에 붙일 파트(대선율 · 내 루프)는 ROLES · _run_part에 한 줄씩 더한다.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.arrange.build import LONG, develop, levels, spans
from app.arrange.read import read_song
from app.arrange.review import CLASH_LIMIT, OVERLAP, review as run
from app.generate.chords import GENRE_COMP
from app.harmony.analyze import melody_ids
from app.models.project import Project
from app.tools.base import Bar, ToolError, ToolResult
from app.tools.samples import auto_samples
from app.tools.generate import (
    DRUM_STYLES, GenerateBasslineArgs, GenerateChordsArgs, GenerateDrumsArgs, GenerateMelodyArgs, generate_bassline,
    generate_chords, generate_drums, generate_melody,
)

Role = Literal["drums", "melody", "bass", "pad", "keys", "arp"]
ROLES: tuple[Role, ...] = ("drums", "melody", "bass", "pad", "keys", "arp")  # 실행 순서
ROLE_KO = {"drums": "드럼", "melody": "멜로디", "bass": "베이스", "pad": "패드", "keys": "반주", "arp": "아르페지오"}
PATTERN = {"pad": "pad", "keys": "stab", "arp": "arpeggio"}
STACK = {"pad": "low", "keys": "mid", "arp": "high"}  # 화음 트랙이 둘 넘으면 이 높이로 나눈다
DensityLevel = Literal["low", "mid", "high"]
LEVELS: tuple[DensityLevel, ...] = ("low", "mid", "high")

# 장르마다 어울리는 기본값 (계획에 말이 없을 때만). 생성기는 곡 편성으로 소리를 고르는데, 신스 리드가 있는 곡에서 "재즈풍"이라고
# 해도 신스 베이스가 나왔다 (기준선 L4) — 장르를 말했으면 장르를 먼저 본다
GENRE_BASS_STYLE = {"jazz": "walking", "house": "octave"}
GENRE_BASS = {"jazz": 32, "soul": 33, "funk": 36, "rock": 34, "latin": 32, "house": 38, "trap": 38,
              "lofi": 33}  # 어쿠스틱 · 핑거 · 슬랩 · 피크 · 신스
GENRE_KEYS = {"jazz": 0, "soul": 4, "lofi": 0, "boombap": 4, "rock": 0, "latin": 0, "funk": 4}  # 피아노 · 전자 피아노
# 로파이: 사각파 리드 멜로디 곡에 "로파이 느낌으로"라고 했더니 편성을 전자 음악으로 보고 신스 베이스 · 헤일로 패드 · 전자 피아노가
# 깔려 "진짜 유치한 악기들"이라는 말을 들었다 (2026-11-13). 고음질 녹음이 있는 피아노(Salamander) · 핑거 베이스로,
# 패드는 고음질 녹음이 없어 신스 느낌이 덜한 따뜻한 패드로
GENRE_PAD = {"lofi": 89}
SPARSE_COMP = {"lofi", "trap", "boombap"}  # 반주 리듬이 성긴 장르 (app/generate/chords.py GENRE_COMP)
# 꽉 채우려고 더하는 아르페지오는 16분음표로 (chords.ARP_STYLES 3번째). 8분음표로는 예전 반주(마디당 16음)보다 덜 차서
# 드럼이 촘촘하게 나온 날엔 "더 꽉 차게"가 안 찼다
LIFT_ARP = 3


class PartPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Role = Field(description="drums · melody(새 멜로디 — 멜로디를 만들어 달라고 했을 때만) · bass · pad(길게 누르는 화음) · keys(끊어 치는 반주 · 컴핑) · arp(아르페지오)")
    bars: tuple[Bar, Bar] | None = Field(default=None, description="[시작, 끝] 마디, 끝 포함. 없으면 곡 전체")
    program: int | None = Field(default=None, ge=0, le=127,
                                description="악기(GM). 악기 이름을 말했으면 꼭 넣어 ('피아노 반주' → 0, '전자 피아노' → 4). 말이 없으면 비워 둬")
    bass_style: Literal["root", "root_fifth", "octave", "walking"] | None = Field(
        default=None, description="bass만. 말이 없으면 비워 둬 (장르에 맞춰)")
    density: DensityLevel | None = Field(default=None, description="drums만. 하이햇 밀도. 말이 없으면 비워 둬")
    style: Literal["lofi", "boombap", "house", "trap", "pop", "rock", "funk", "soul", "jazz", "latin"] | None = Field(
        default=None, description="drums만. 드럼 장르가 전체 style과 다를 때만")  # 모델이 파트 안에 넣는 일이 있어 받아 준다 (기준선 L4)
    height: Literal["low", "mid", "high"] | None = Field(default=None, description="pad · keys · arp만. 말이 없으면 비워 둬")

    @model_validator(mode="after")
    def _check(self) -> "PartPlan":
        if self.bars and self.bars[0] > self.bars[1]:
            raise ValueError("bars는 [시작, 끝] 순서여야 해요 (시작 <= 끝).")
        return self


class LiftPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    bars: tuple[Bar, Bar] = Field(description="[시작, 끝] 마디, 끝 포함")
    energy: Literal["higher", "lower"] = Field(description="higher = 더 꽉 차게 · 세게, lower = 덜어 내게 · 조용하게")


class ArrangeArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")

    parts: list[PartPlan] = Field(min_length=1, max_length=8, description="깔 파트들. 순서는 상관없다 (코드가 드럼 → 멜로디 → 베이스 → 화음 순으로)")
    style: Literal["lofi", "boombap", "house", "trap", "pop", "rock", "funk", "soul", "jazz", "latin"] | None = Field(
        default=None, description="장르. 말이 없으면 비워 둬")
    progression: list[str] | None = Field(
        default=None, min_length=1, max_length=16, description='사용자가 말한 코드 진행. 없으면 비워 둬 — 곡의 코드를 따른다')
    bars_per_chord: Literal[0.5, 1, 2, 4] = Field(default=1, description="progression에서 한 코드의 마디 수")
    lift: list[LiftPlan] | None = Field(default=None, max_length=4, description="더 꽉 차게 · 덜어 내게 할 구간. 말이 없으면 비워 둬")


def review(project: Project, new_ids: set[str], wanted: list):  # noqa: ANN201
    # app.arrange는 app.tools를 불러서(악기 이름), 여기서 맨 위에 부르면 app.arrange를 먼저 부를 때 순환 import가 된다
    return run(project, new_ids, wanted)


def _new_ids(before: Project, after: Project) -> list[str]:
    old = {t.id for t in before.tracks}
    return [t.id for t in after.tracks if t.id not in old]


def _segments(bars: tuple[int, int], lifts: list[LiftPlan]) -> list[tuple[tuple[int, int], str | None]]:
    """파트 범위를 lift 구간으로 쪼갠다: [((시작, 끝), None | higher | lower)]."""
    cuts = sorted({bars[0], bars[1] + 1, *(b for lf in lifts for b in (lf.bars[0], lf.bars[1] + 1) if bars[0] < b <= bars[1])})
    out = []
    for a, b in zip(cuts, cuts[1:]):
        energy = next((lf.energy for lf in lifts if lf.bars[0] <= a and b - 1 <= lf.bars[1]), None)
        out.append(((a, b - 1), energy))
    return out


def _shift(level: DensityLevel, energy: str | None) -> DensityLevel:
    i = LEVELS.index(level)
    return LEVELS[min(2, i + 1)] if energy == "higher" else LEVELS[max(0, i - 1)] if energy == "lower" else level


def _drums(project: Project, part: PartPlan, args: ArrangeArgs, song_bars: int) -> ToolResult:
    """드럼. lift 구간이 걸치면 처음엔 범위 전체를 깔고, lift 구간만 밀도를 바꿔 같은 트랙들에 다시 깐다."""
    bars = part.bars or (1, song_bars)
    style = part.style or args.style
    first = generate_drums(project, GenerateDrumsArgs(style=style, density=part.density, bars=part.bars))
    lifted = [(seg, e) for seg, e in _segments(bars, args.lift or []) if e]
    if not lifted:
        return first
    assert first.project is not None
    made = _new_ids(project, first.project)
    out, lines = first.project, [first.summary]
    for seg, energy in lifted:
        level = _shift(part.density or "mid", energy)
        again = generate_drums(out, GenerateDrumsArgs(style=style, density=level, bars=seg, track_ids=made))
        assert again.project is not None
        out = again.project
        lines.append(f"{seg[0]}~{seg[1]}마디는 하이햇 {'촘촘하게' if level == 'high' else '단순하게' if level == 'low' else '보통'}")
    return ToolResult(project=out, changed_notes=sum(len(t.notes) for t in out.tracks if t.id in made),
                      summary=" · ".join(lines), checks=first.checks)


def _run_part(project: Project, part: PartPlan, args: ArrangeArgs, song_bars: int, height: str | None,
              version: int = 1) -> ToolResult:
    if part.role == "drums":
        return _drums(project, part, args, song_bars)
    res = _melodic(project, part, args, height, version)
    if part.program is not None:  # 사용자가 악기를 말했으면 그 악기 (장르 기본 악기는 내 샘플로 바꾼다)
        return res
    assert res.project is not None
    out, mine = auto_samples(res.project, _new_ids(project, res.project), args.style)
    return res.model_copy(update={"project": out, "summary": res.summary + mine})


def _melodic(project: Project, part: PartPlan, args: ArrangeArgs, height: str | None, version: int) -> ToolResult:
    if part.role == "melody":
        return generate_melody(project, GenerateMelodyArgs(
            program=part.program, progression=args.progression, bars_per_chord=args.bars_per_chord, bars=part.bars, genre=args.style,
        ))
    if part.role == "bass":
        return generate_bassline(project, GenerateBasslineArgs(
            style=part.bass_style or GENRE_BASS_STYLE.get(args.style or "", "root"),
            program=part.program if part.program is not None else GENRE_BASS.get(args.style or ""),
            progression=args.progression, bars_per_chord=args.bars_per_chord, bars=part.bars, genre=args.style,
        ))
    program = part.program
    if program is None:
        program = {"keys": GENRE_KEYS, "pad": GENRE_PAD}.get(part.role, {}).get(args.style or "")
    return generate_chords(project, GenerateChordsArgs(
        pattern=PATTERN[part.role], height=part.height or height, program=program,  # type: ignore[arg-type]
        progression=args.progression, bars_per_chord=args.bars_per_chord, bars=part.bars, style=args.style, version=version,
    ))


def _fill_lifts(project: Project, args: ArrangeArgs, parts: list[PartPlan], new_ids: set[str],
                wanted: list) -> tuple[Project, list[dict], list[str]]:
    """점검에서 "더 꽉 차게" 구간이 안 찼으면 그 구간에만 반주(없으면) · 아르페지오를 더한다. 이미 둘 다 있으면 그대로 (점검에 남음)."""
    rows: list[dict] = []
    made: list[str] = []
    used = {p.role for p in parts}
    for lf in review(project, new_ids, wanted).lifts:
        if lf.ok or lf.energy != "higher":
            continue
        # 로파이 · 트랩 · 붐뱁 반주는 일부러 성기게(두 마디에 네 번쯤) 쳐서 더해도 안 찬다 → 8분음표 아르페지오부터
        order = ("arp", "keys") if args.style in SPARSE_COMP else ("keys", "arp")
        role: Role | None = next((r for r in order if r not in used), None)
        if role is None:
            continue
        part = PartPlan(role=role, bars=lf.bars)
        try:
            res = _run_part(project, part, args, 0, STACK[role], LIFT_ARP if role == "arp" else 1)
        except ToolError:
            continue
        assert res.project is not None
        ids = _new_ids(project, res.project)
        project = res.project
        made += ids
        new_ids |= set(ids)
        used.add(role)
        rows.append({"role": role, "bars": f"{lf.bars[0]}~{lf.bars[1]}마디", "ok": True, "auto": True,
                     "summary": f"{lf.bars[0]}~{lf.bars[1]}마디가 드럼만으로는 꽉 차지 않아 그 구간에만 더했어요 — {res.summary}",
                     "tracks": [t.name for t in project.tracks if t.id in ids]})
    return project, rows, made


def _score(report) -> tuple[int, float, int]:  # noqa: ANN001
    return len(report.problems), round(report.clash_beats, 2), len(report.overlaps)


def _fix(project: Project, args: ArrangeArgs, song_bars: int, done: list[dict], new_ids: list[str], wanted: list,
         report):  # noqa: ANN001, ANN202
    """고치기 (점검 → 고치기 → 다시 점검): 점검에 걸리면 새로 깐 화음 트랙을 다른 높이 · 보이싱으로 다시 깔아 보고 가장 덜 걸리는 것을 남긴다.
    생성기가 음을 고를 때 이미 부딪힘을 피하지만 남는 게 많았다 — "드럼 · 베이스 · 반주"를 허밍 노래 40곡에 깔면 15~21곡,
    저장소 샘플 MIDI 8곡 중 5~6곡이 점검에 걸렸다(반음 부딪힘 · 반주가 멜로디 음역에 겹침, 2026-11-26).
    LLM에 맡기지 않는 건 결과가 매번 같고 숫자로 잴 수 있어서. 사용자가 높이를 말한 파트는 보이싱만 바꾼다. 화음 트랙 뒤쪽부터."""
    lines: list[str] = []
    for d in reversed([d for d in done if d["part"].role in PATTERN]):
        if not report.problems:
            break
        part: PartPlan = d["part"]
        heights = [part.height] if part.height else ["low", "mid", "high"]
        best = (_score(report), project, d["ids"], report, None, None, d["height"], 1)
        base = project.model_copy(update={"tracks": [t for t in project.tracks if t.id not in d["ids"]]})
        others = [i for i in new_ids if i not in d["ids"]]
        for h in heights:
            for version in (1, 2):
                if (h, version) == (d["height"] or part.height, 1):
                    continue  # 처음 깐 것
                try:
                    res = _run_part(base, part, args, song_bars, h, version)
                except ToolError:
                    continue
                assert res.project is not None
                ids = _new_ids(base, res.project)
                r = review(res.project, set(others + ids), wanted)
                if _score(r) < best[0]:
                    best = (_score(r), res.project, ids, r, res.summary, res.checks, h, version)
        if best[4] is None:
            continue
        before = report
        _, project, ids, report, summary, checks, h, version = best
        new_ids[:] = [i for i in new_ids if i not in d["ids"]] + ids
        d.update(ids=ids, height=h, summary=summary, checks=checks)
        how = {"low": "낮게", "mid": "가운데로", "high": "높게"}.get(h or "", "")
        lines.append(f"{ROLE_KO[part.role]}가 점검에 걸려 {how + ' · ' if how else ''}{'다른 보이싱으로 ' if version > 1 else ''}다시 깔았어요"
                     f" (부딪힘 {before.clash_beats:.1f} → {report.clash_beats:.1f}박, 걸린 것 {len(before.problems)} → {len(report.problems)})")
    if report.problems:
        project, report, line = _drop_rubs(project, done, new_ids, wanted, report)
        lines += [line] if line else []
    return project, report, lines


def _drop_rubs(project: Project, done: list[dict], new_ids: list[str], wanted: list, report):  # noqa: ANN001, ANN202
    """그래도 걸리면 새 화음 트랙에서 다른 트랙(멜로디 · 베이스)과 반음으로 오래 부딪히는 음만 뺀다 — 점검과 같은 잣대(겹침 0.5박 · 단2/단9).
    다시 깔아도 안 풀리는 건 화음 음 자체가 멜로디와 반음이라서였다(허밍 노래: 멜로디 D 위에 Eb 화음). 같은 자리에 두 음 넘게 남을 때만 뺀다."""
    harm = {i for d in done if d["part"].role in PATTERN for i in d["ids"]}
    others = [(t.name, n) for t in project.tracks if t.id not in harm and not t.is_drum for n in t.notes]
    dropped: dict[tuple[str, str], int] = {}  # (화음 트랙, 부딪힌 트랙) → 뺀 음 수 — 답이 다른 부딪힘과 섞어 말하지 않게 짝을 적는다
    tracks = []
    for t in project.tracks:
        if t.id not in harm:
            tracks.append(t)
            continue
        at: dict[float, int] = {}
        for n in t.notes:
            at[n.start] = at.get(n.start, 0) + 1
        keep = []
        for n in sorted(t.notes, key=lambda n: (n.start, n.pitch)):
            rub = next((name for name, o in others if abs(n.pitch - o.pitch) % 12 in (1, 11)
                        and min(n.start + n.duration, o.start + o.duration) - max(n.start, o.start) >= OVERLAP), None)
            if rub and at[n.start] > 2:
                at[n.start] -= 1
                dropped[(t.name, rub)] = dropped.get((t.name, rub), 0) + 1
                continue
            keep.append(n)
        tracks.append(t.model_copy(update={"notes": keep}))
    if not dropped:
        return project, report, None
    fixed = project.model_copy(update={"tracks": tracks})
    after = review(fixed, set(new_ids), wanted)
    if _score(after) >= _score(report):
        return project, report, None
    by_track: dict[str, list[str]] = {}
    for (h, o), k in dropped.items():
        by_track.setdefault(h, []).append(f"{o}({k}개)")
    # 이유를 먼저 쓴다 — 뒤에 이유를 붙이면 답이 남은 다른 문제(원래 패드와 음역 겹침)를 이유로 바꿔 말했다
    what = " / ".join(f"{', '.join(v)}가 반음으로 부딪혀서 {h}의 그 음 {sum(k for (hh, _), k in dropped.items() if hh == h)}개를 뺐어요"
                      for h, v in by_track.items())
    return fixed, after, f"{what} (부딪힘 {report.clash_beats:.1f} → {after.clash_beats:.1f}박)"


def _build(song: Project, project: Project, args: ArrangeArgs, done: list[dict], song_bars: int) -> tuple[Project, str | None]:
    """구간마다 연주가 자라게. lift를 말했으면 그 말대로 두고, 마디 · 밀도 · 베이스 무늬를 말한 파트는 건드리지 않는다."""
    level = [] if args.lift else levels(song, song_bars)
    if not level:
        return project, None
    free = [d for d in done if d["part"].bars is None]
    # 화음이 패드뿐이면 쉬지 않는다 — 앞이 멜로디 · 베이스만 남아 비어 보인다
    if not (any(d["part"].role in ("keys", "arp") for d in done) or any(t.role in ("pad", "keys", "pluck") for t in read_song(song).melodic)):
        level = [max(1, x) for x in level]
    ids = lambda role, ok=lambda p: True: {i for d in free if d["part"].role == role and ok(d["part"]) for i in d["ids"]}
    walks = GENRE_BASS_STYLE.get(args.style or "") == "walking"
    pads, drums, bass = ids("pad"), ids("drums", lambda p: p.density is None), ids("bass", lambda p: p.bass_style is None and not walks)
    if song_bars < LONG:
        drums, bass = set(), set()
    out = develop(project, level, pads, drums, bass)
    before = {t.id: t.notes for t in project.tracks}
    changed = {t.id for t in out.tracks if t.notes != before[t.id]}
    what = [text for i, text in ((pads, "패드"), (drums, "드럼"), (bass, "베이스")) if i & changed]
    if not what:
        return project, None
    return out, f"{spans({b + 1 for b, x in enumerate(level) if x < 2})}는 단순하게, 뒤로 갈수록 {' · '.join(what)}가 조금씩 더 치게 했어요"


def _review_for_llm(report) -> dict:  # noqa: ANN001
    """문제 기준 아래 반음 부딪힘은 이름을 바꿔 보낸다 — "clashes"로 보내면 걸린 것으로 세어 "두 가지가 걸렸어요"라고 했다."""
    data = report.data()
    if report.clash_beats <= CLASH_LIMIT:
        data["짧게 스치는 곳 (문제 아님)"] = data.pop("clashes")
    return data


def _bars_text(part: PartPlan, song_bars: int) -> str:
    a, b = part.bars or (1, song_bars)
    return "전체" if (a, b) == (1, song_bars) else f"{a}~{b}마디"


def arrange(project: Project, args: ArrangeArgs) -> ToolResult:
    song = read_song(project)
    song_bars = song.bars
    for lf in args.lift or []:
        if lf.bars[0] > lf.bars[1]:
            raise ToolError("lift의 bars는 [시작, 끝] 순서여야 해요.", code="invalid_args")
    parts = sorted(args.parts, key=lambda p: ROLES.index(p.role))
    # 화음 트랙이 곡에 이미 있는 것과 합쳐 둘 넘으면 높이를 나눈다 (있는 패드 위에 아르페지오 → 아르페지오는 위로)
    harmonic = sum(1 for t in song.melodic if t.role in ("pad", "keys", "pluck")) + sum(1 for p in parts if p.role in PATTERN)
    out = project
    new_ids: list[str] = []
    rows, failed = [], []
    done: list[dict] = []  # 깐 파트마다 {part, row, ids, height, summary, checks} — 고치기에서 다시 깔 때 바뀐다
    for part in parts:
        height = STACK.get(part.role) if harmonic >= 2 else None
        if part.role == "arp" and melody_ids(out):  # 위로 올리면 멜로디와 같은 높이에서 다툰다 — 멜로디를 비킨 자리 그대로
            height = None
        try:
            res = _run_part(out, part, args, song_bars, height)
        except ToolError as e:
            failed.append(f"{ROLE_KO[part.role]}: {e.message}")
            rows.append({"role": part.role, "bars": _bars_text(part, song_bars), "ok": False, "summary": e.message})
            continue
        assert res.project is not None
        made = _new_ids(out, res.project)
        out = res.project
        new_ids += made
        rows.append({"role": part.role, "bars": _bars_text(part, song_bars), "ok": True, "summary": res.summary})
        done.append({"part": part, "row": rows[-1], "ids": made, "height": height, "summary": res.summary, "checks": res.checks})
    if not new_ids:
        raise ToolError("계획한 파트를 하나도 깔지 못했어요 — " + " / ".join(failed), code="arrange_failed")
    wanted = [(tuple(lf.bars), lf.energy) for lf in args.lift or []]
    # 고치기 (코드가 하는 것): "더 꽉 차게"가 드럼 밀도만으로 안 됐으면 그 구간에만 화음 한 겹을 더한다.
    # 멜로디가 앞쪽에 몰린 곡은 9~16마디 하이햇을 촘촘하게 해도 박당 음 수가 앞보다 적었다 (브라우저 확인)
    out, extra_rows, extra_ids = _fill_lifts(out, args, parts, set(new_ids), wanted)
    rows += extra_rows
    new_ids += extra_ids
    report = review(out, set(new_ids), wanted)  # type: ignore[arg-type]
    # shortcut: 꽉 채우려고 더한 화음(_fill_lifts)은 고치기에서 다시 깔지 않는다 — 그쪽이 점검에 자주 걸리면 done에 넣기
    out, report, fixes = _fix(out, args, song_bars, done, new_ids, wanted, report)
    out, built = _build(project, out, args, done, song_bars)
    if built:
        report = review(out, set(new_ids), wanted)  # type: ignore[arg-type]
    checks = [c for d in done for c in d["checks"]]
    for d in done:
        d["row"].update(summary=d["summary"], tracks=[t.name for t in out.tracks if t.id in d["ids"]])
    walking = any(p.role == "bass" and (p.bass_style or GENRE_BASS_STYLE.get(args.style or "")) == "walking" for p in parts)
    # 워킹 베이스는 킥을 따르지 않는다 (4분음표로 걸음). 장르 베이스는 반주 자리 + 1 · 3박 킥이라(bass_notes) 비율이 17~53%로
    # 낮게 나와 에이전트가 "킥에 맞춰 움직여요"라고 틀리게 말했다 — 둘 다 문제처럼 읽히지 않게 뺀다
    if walking or args.style in GENRE_COMP:
        report.kick_lock = None
    plan = " → ".join(f"{ROLE_KO[r['role']]}({r['bars']})" for r in rows if r["ok"] and not r.get("auto"))
    head = f"계획대로 깔았어요: {plan}" + (f" · 장르 {DRUM_STYLES[args.style]}" if args.style else "")
    for r in rows:
        if r.get("auto"):
            head += f" · {r['bars']}가 드럼만으로는 꽉 차지 않아 그 구간에만 {ROLE_KO[r['role']]}를 더했어요"
    if failed:
        head += " · 못 깐 파트: " + " / ".join(failed)
    for line in [*fixes, *([built] if built else [])]:
        head += f" · {line}"
    # 문제 기준(CLASH_LIMIT) 아래라도 짧게 스치는 곳이 있으면 "없음"이라 하지 않는다 (에이전트는 세부 목록을 보고 말해서 앞뒤가 안 맞았다)
    rub = f" (짧게 스치는 반음 합쳐 {report.clash_beats:.1f}박)" if report.clashes else ""
    tail = (f"점검: 크게 부딪히는 곳 · 겹치는 음역 없음{rub}" if not report.problems
            else ("고친 뒤에도 남은 것: " if fixes else "점검에서 걸린 것: ") + " / ".join(report.problems))
    if report.kick_lock is not None:
        tail += f" · 베이스가 킥과 같이 친 비율 {report.kick_lock:.0%}"
    return ToolResult(
        project=out,
        changed_notes=sum(len(t.notes) for t in out.tracks if t.id in new_ids),
        changed_settings=True,
        summary=f"{head}. {tail}",
        data={"parts": [{k: v for k, v in r.items() if k != "tracks"} for r in rows], "review": _review_for_llm(report),
              # 고쳐 놓고도 답에서 말하지 않고, 이미 해 본 "반주 옥타브 옮기기"를 남은 문제의 해법으로 제안했다 (브라우저, 2026-11-26)
              **({"fixes": fixes, "note": "점검에 걸려 코드가 이미 고쳤어요(fixes). 답은 이 순서로: 고친 것을 fixes 그대로 한 문장(예: '리드와 반음으로 부딪히던 반주 음 13개를 뺐어요'), "
                  "남은 것이 있으면 새 문장으로 '다만 … 남았어요' — 남은 것을 고친 이유처럼 '그래서'로 잇지 마. "
                  "고친 것과 review의 남은 부딪힘은 따로라 섞지 마. 새 화음 트랙의 높이 · 옥타브 · 보이싱은 "
                  "이미 바꿔 봤으니 남은 문제의 해법으로 제안하지 마 (남은 음역 겹침은 원래 트랙과의 겹침)"} if fixes else {})},
        view={"arrange": {
            "style": DRUM_STYLES[args.style] if args.style else None, "progression": args.progression,
            "parts": rows, "lift": [{"bars": list(lf.bars), "energy": lf.energy} for lf in args.lift or []],
            "problems": report.problems, "kick_lock": report.kick_lock, "rub_beats": round(report.clash_beats, 1) if report.clashes else 0,
            "fixes": fixes,
        }},
        checks=checks,
    )
