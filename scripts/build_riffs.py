"""사람이 만든 반주 루프가 네 마디를 어떻게 되풀이하는지 세고, 여러 곡이 같이 쓰는 한 마디의 모양과 리듬을 뽑는다
→ backend/app/generate/riffs.json

  python scripts/build_riffs.py <MidiCaps train.json> <lmd_full 폴더> <노래 멜로디 트랙 목록 picks.jsonl> [초]

- Lakh MIDI(CC BY 4.0)의 전자음악 · 팝 곡마다 노래 멜로디도 베이스도 아닌 트랙에서 가장 많이 되풀이된 네 마디의 윗줄 하나. 조는 MidiCaps(CC BY-SA 4.0)
- 한 곡에만 있는 멜로디는 담지 않는다: 음 모양은 SHAPE_SONGS곡, 리듬은 RHYTHM_SONGS곡 넘게 쓰는 것만, 둘을 떼어서. 같은 곡이 여러 파일로 있는 것은 한 번만 센다
8분쯤 걸린다. numpy · pretty_midi가 있어야 한다.
"""

import collections
import json
import random
import sys
import time
import warnings
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np

SHAPE_SONGS, RHYTHM_SONGS = 3, 8
GENRES = ("electronic", "pop", "hiphop", "rnb")
PITCH = {n: i for i, names in enumerate(("C", "C# Db", "D", "D# Eb", "E", "F", "F# Gb", "G", "G# Ab", "A", "A# Bb", "B")) for n in names.split()}
SCALE = {"major": (0, 2, 4, 5, 7, 9, 11), "minor": (0, 2, 3, 5, 7, 8, 10)}


def tuneful(shape):
    """두 음만 오가거나 멀리 뛰기를 되풀이하는 반주 무늬가 아닌가"""
    return len(set(shape)) >= min(3, len(shape) - 1) and max(shape) - min(shape) <= 7 and sum(abs(b - a) >= 4 for a, b in zip(shape, shape[1:])) <= 1


def loop(root, job):
    """(조, 네 마디의 [(칸, 음)]). 없으면 None"""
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
        if k == job["i"] or inst.is_drum or len(inst.notes) < 40 or 32 <= inst.program <= 39 or np.median([n.pitch for n in inst.notes[:1500]]) < 55:
            continue
        top = {}
        for n in inst.notes[:1500]:
            q = round(midi.time_to_tick(n.start) / midi.resolution * 4)
            top[q] = max(top.get(q, 0), n.pitch)
        bars = collections.defaultdict(list)
        for q in sorted(top):
            bars[q // 16].append((q % 16, top[q]))
        four = collections.Counter(tuple(tuple(bars.get(b + i, ())) for i in range(4)) for b in range(0, max(bars) - 2, 4) if all(len(bars.get(b + i, ())) >= 2 for i in range(4)))
        if len(bars) < 12 or not four:
            continue
        line, count = four.most_common(1)[0]
        pitches = [p for bar in line for _, p in bar]
        moving = float(np.mean(np.diff(pitches) != 0))  # 같은 음만 찍는 화음 반주는 뺀다
        if count >= 2 and 8 <= len(pitches) <= 36 and len(set(pitches)) >= 3 and moving >= .45:
            best = max(best, (count * moving, line), key=lambda x: x[0])
    return (job["key"], best[1]) if best[1] else None


def main():
    captions, root, picks, seconds = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]) if len(sys.argv) > 4 else 1e9
    keys = {}
    for text in open(captions, encoding="utf-8"):
        x = json.loads(text)
        name, _, mode = (x.get("key") or "").partition(" ")
        if x["genre"] and x["genre"][0] in GENRES and name in PITCH and mode in SCALE:
            keys[x["location"].split("/")[-1][:-4]] = (PITCH[name], mode)
    jobs = [{**j, "key": keys[j["id"]]} for j in map(json.loads, open(picks, encoding="utf-8")) if j["id"] in keys]
    random.Random(1).shuffle(jobs)
    start, found = time.time(), {}
    with ProcessPoolExecutor() as pool:
        for k in range(0, len(jobs), 600):
            for x in pool.map(partial(loop, root), jobs[k:k + 600], chunksize=20):
                if x:
                    first = x[1][0][0][1]
                    found.setdefault(tuple(tuple((at, p - first) for at, p in bar) for bar in x[1]), x)
            if time.time() - start > seconds:
                break
    shapes, rhythms = collections.defaultdict(set), collections.defaultdict(set)
    for n, ((tonic, mode), line) in enumerate(found.values()):
        for bar in line:
            rhythms[tuple(at for at, _ in bar)].add(n)
            if all((p - tonic) % 12 in SCALE[mode] for _, p in bar):
                steps = [(p - tonic) // 12 * 7 + SCALE[mode].index((p - tonic) % 12) for _, p in bar]
                shapes[tuple(s - steps[0] for s in steps)].add(n)
    common = lambda table, least: sorted(([len(who), list(what)] for what, who in table.items() if len(who) >= least and len(what) >= 3), reverse=True)  # noqa: E731
    out = {"source": f"Lakh MIDI Dataset (CC BY 4.0) {len(found)}곡의 반주 루프, 조는 MidiCaps. shapes: 첫 음에서 음계로 몇 칸, rhythms: 한 마디의 16분 칸. [쓴 곡 수, 모양]",
           "shapes": [x for x in common(shapes, SHAPE_SONGS) if tuneful(x[1])], "rhythms": common(rhythms, RHYTHM_SONGS)}
    path = Path(__file__).parents[1] / "backend/app/generate/riffs.json"
    path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(found), "곡 · 모양", len(out["shapes"]), "· 리듬", len(out["rhythms"]), "·", path.stat().st_size, "바이트")


if __name__ == "__main__":
    main()
