"""분위기마다 악기와 메인 루프의 모양이 어떻게 다른지 재서 찍는다 → backend/app/generate/moods.py의 SHARE · LIFT · LINE에 옮겨 적은 값

  python scripts/build_moods.py <MidiCaps train.json> [<lmd_full 폴더> <노래 가락 트랙 목록 picks.jsonl> [초]]

- 악기: MidiCaps(CC BY-SA 4.0)의 곡마다 악기 번호와 분위기 이름표. 첫째 장르를 맞춘 비율의 로그
- 가락: Lakh MIDI(CC BY 4.0)에서 노래 가락도 베이스도 아니고 마디가 되풀이되는 트랙 하나. picks.jsonl은 곡마다 노래 가락이 몇 번째 악기인지({"id", "i"})
  — 그 트랙을 뺀다. 1만 8천 곡에 7분쯤 걸린다 (초를 주면 그만큼만)
numpy, 가락을 잴 때는 pretty_midi도 있어야 한다.
"""

import json
import random
import sys
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from functools import partial

import numpy as np

SEEN = .08
MOODS = {"어두움": ("dark",), "몽환": ("dream", "space"), "잔잔함": ("relaxing", "meditative"), "신남": ("energetic",), "밝음": ("happy",), "웅장함": ("epic",),
         "애틋함": ("love", "emotional")}
FAMILY = {"벨": range(8, 15), "플럭": (45, 98, 104, 106, 107, 108), "피아노": (0, 1), "전자 피아노": (4, 5), "어쿠스틱 기타": (24, 25), "일렉 기타": (26, 27, 28),
          "하프": (46,), "플루트": (72, 73, 74, 75, 77, 78, 79), "신스 리드": (80, 81, 82, 83, 84, 87), "목소리": (52, 53, 54), "오르간": (16, 17, 18, 19),
          "스트링": (48, 49, 50, 51), "신스 패드": range(88, 96), "색소폰": (64, 65, 66, 67), "금관": (56, 57, 60, 61), "신스 브라스": (62, 63), "디스토션": (29, 30)}
SHAPE = ("hits", "length", "voices", "height", "off", "same", "gap")


def songs(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            x = json.loads(line)
            if x["genre"]:
                tags = {m for m, p in zip(x["mood"], x["mood_prob"]) if p >= SEEN}
                yield x["location"].split("/")[-1][:-4], x["genre"][0], [bool(tags & set(t)) for t in MOODS.values()], [int(a) for a in x["instrument_numbers_sorted"] or [] if int(a) < 128]


def instruments(rows):
    rows = [r for r in rows if r[3]]
    has, genre, felt = np.zeros((len(rows), 128), np.float32), np.array([r[1] for r in rows]), np.array([r[2] for r in rows])
    for i, r in enumerate(rows):
        has[i, r[3]] = 1
    half, count = np.random.default_rng(0).random(len(rows)) < .5, has.sum(0)

    def lift(part, k):
        seen, usual = np.zeros(128), np.zeros(128)
        for g in set(genre):
            here = part & (genre == g)
            n = (here & felt[:, k]).sum()
            if n > 4:
                seen += has[here & felt[:, k]].sum(0)
                usual += has[here].mean(0) * n
        return np.log((seen + 10) / (usual + 10))

    print(f"악기: {len(rows)}곡")
    today = np.isin(genre, ("electronic", "pop"))
    print(f"  흔한 정도(%, {today.sum()}곡)", {f: round(100 * float(has[today][:, list(p)].any(1).mean())) for f, p in FAMILY.items()})
    for k, mood in enumerate(MOODS):
        whole, a, b = (lift(p, k) for p in (np.ones(len(rows), bool), half, ~half))
        used = count > 800
        family = {f: float((whole[list(p)] * count[list(p)]).sum() / count[list(p)].sum()) for f, p in FAMILY.items()}
        middle = np.mean(list(family.values()))  # 악기를 많이 쓰는 분위기에서 모든 악기가 올라가는 것을 뺀다
        print(f"  {mood} (두 반쪽 상관 {np.corrcoef(a[used], b[used])[0, 1]:.2f})", {f: round(float(v - middle), 2) for f, v in family.items()})


def shape(notes):
    on = {}
    for s, e, p in notes:
        on.setdefault(round(s * 4), []).append((e - s, p))
    spots, bars = sorted(on), {x // 16 for x in on}
    if len(spots) < 24 or len(bars) < 8:
        return None
    top = [max(p for _, p in on[x]) for x in spots]
    full = {c for s, e, _ in notes for c in range(round(s * 4), max(round(s * 4) + 1, round(e * 4))) if c // 16 in bars}
    return [len(spots) / len(bars), float(np.median([max(d for d, _ in on[x]) for x in spots])), len(notes) / len(spots), float(np.median(top)),
            float(np.mean([x % 4 != 0 for x in spots])), float(np.mean(np.diff(top) == 0)), 1 - len(full) / (16 * len(bars))]


def hook(root, job):
    """되풀이하는 반주 가락 하나의 모양. 없으면 None"""
    warnings.filterwarnings("ignore")
    import pretty_midi
    try:
        midi = pretty_midi.PrettyMIDI(f"{root}/{job['id'][0]}/{job['id']}.mid")
    except Exception:  # 깨진 파일이 섞여 있다
        return None
    if any((t.numerator, t.denominator) != (4, 4) for t in midi.time_signature_changes):
        return None
    best = (0, None)
    for k, inst in enumerate(midi.instruments):
        if k == job["i"] or inst.is_drum or len(inst.notes) < 40 or 32 <= inst.program <= 39 or np.median([n.pitch for n in inst.notes[:1500]]) < 52:
            continue
        beat = lambda t: midi.time_to_tick(t) / midi.resolution  # noqa: E731
        notes, bars = [(beat(n.start), beat(n.end), n.pitch) for n in inst.notes[:1500]], {}
        for s, _, p in notes:
            q = round(s * 4)
            bars.setdefault(q // 16, set()).add((q % 16, p % 12))
        look = shape(notes) if len(bars) >= 16 else None
        if look is None or look[5] > .6 or np.mean([len({a for a, _ in v}) for v in bars.values()]) < 2.5:
            continue  # 패드 · 같은 화음만 찍는 것
        same = np.mean([max(len(v & bars.get(x - d, set())) / len(v | bars.get(x - d, set())) for d in (1, 2, 4, 8)) for x, v in bars.items()])
        if same >= .6:
            best = max(best, (same * min(1, len(bars) / 32), look), key=lambda x: x[0])
    return (job["id"], best[1]) if best[1] else None


def lines(rows, root, picks, seconds):
    about = {r[0]: r for r in rows}
    jobs = [j for j in map(json.loads, open(picks, encoding="utf-8")) if j["id"] in about]
    random.Random(3).shuffle(jobs)
    start, found = time.time(), []
    with ProcessPoolExecutor() as pool:
        for k in range(0, len(jobs), 700):
            found += [x for x in pool.map(partial(hook, root), jobs[k:k + 700], chunksize=25) if x]
            if time.time() - start > seconds:
                break
    look, genre = np.array([x for _, x in found]), np.array([about[i][1] for i, _ in found])
    look = np.clip(look, np.percentile(look, 1, 0), np.percentile(look, 99, 0))
    width, z = look.std(0), look.copy()
    for g in set(genre):
        z[genre == g] -= look[genre == g].mean(0)
    z /= width
    half = np.random.default_rng(0).random(len(found)) < .5
    print(f"가락: {len(found)}곡 · 표준편차", dict(zip(SHAPE, width.round(2).tolist())))
    for k, mood in enumerate(MOODS):
        felt = np.array([about[i][2][k] for i, _ in found])
        whole, a, b = (z[felt & p].mean(0) - z[~felt & p].mean(0) for p in (np.ones(len(found), bool), half, ~half))
        sure = (a * b > 0) & (np.abs(whole) > 2.5 / np.sqrt(felt.sum()))
        print(f"  {mood} ({felt.sum()}곡)", {s: round(float(v), 2) for s, v, ok in zip(SHAPE, whole, sure) if ok})


if __name__ == "__main__":
    everything = list(songs(sys.argv[1]))
    instruments(everything)
    if len(sys.argv) > 3:
        lines(everything, sys.argv[2], sys.argv[3], float(sys.argv[4]) if len(sys.argv) > 4 else 1e9)
