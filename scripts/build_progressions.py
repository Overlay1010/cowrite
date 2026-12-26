"""분위기 · 장르에 맞는 코드 진행 표 만들기 → backend/app/harmony/progressions.json

  python scripts/build_progressions.py <MidiCaps train.json> <NRG-CP nrgcp_midi_dataset.tar.gz>

- MidiCaps (CC BY-SA 4.0, https://huggingface.co/datasets/amaai-lab/MidiCaps): 곡마다 조성 · 코드 · 장르 · 분위기. 세 바퀴 넘게 되풀이되는 진행을 네 마디로 맞춘다
- WaivOps NRG-CP (CC BY 4.0, https://zenodo.org/records/15304989): 댄스 코드 진행 MIDI. 압축을 풀지 않고 읽는다
- 분위기 점수 = 그 조성에서 코드마다 분위기 곡에 더 나오는 정도(장르를 맞춘 비율의 로그, 네 마디 합) + 코드 가짓수 · 바뀌는 횟수
  + 그 진행이 분위기 곡에 몇 배 나오나(곡 수가 적으면 1배로 당김)
numpy만 있으면 된다. 1분 반쯤 걸린다.
"""

import json
import math
import re
import sys
import tarfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[1] / "backend/app/harmony/progressions.json"
NOTE = {n: i for i, n in enumerate("C C# D D# E F F# G G# A A# B".split())} | {"Db": 1, "Eb": 3, "Gb": 6, "Ab": 8, "Bb": 10, "Cb": 11, "Fb": 4}
ROMAN = "I bII II bIII III IV bV V bVI VI bVII VII".split()
SCALE = {"major": {(0, ""), (2, "m"), (4, "m"), (5, ""), (7, ""), (9, "m")}, "minor": {(0, "m"), (3, ""), (5, "m"), (7, "m"), (7, ""), (8, ""), (10, "")}}
# 표에 넣는 코드 (앱이 깔 수 있는 것)
USED = {"minor": SCALE["minor"] | {(1, ""), (5, "")}, "major": SCALE["major"] | {(2, ""), (4, ""), (5, "m"), (8, ""), (10, "")}}
HOME = {"minor": {(0, "m")}, "major": {(0, ""), (9, "m")}}
SEEN = .08  # 이름표의 확률이 이보다 높아야 그 분위기로 본다
FEW = 25  # 이보다 적은 곡에 나온 진행은 뺀다
# 앱의 분위기 → (MidiCaps 이름표: 코드마다, 진행마다, 특징의 무게: 으뜸 비율 · 코드 가짓수 · 바뀌는 횟수). 무게는 장르를 맞춰 잰 차이(표준편차 단위)
MOODS = {
    "어두움": (("dark",), ("dark",), (-.13, .05, -.01)), "몽환": (("dream", "space"), ("dream", "space"), (.01, -.19, -.18)),
    "잔잔함": (("relaxing", "meditative"), ("relaxing meditative",), (-.05, .10, .23)), "신남": (("energetic",), ("energetic",), (-.05, -.05, -.19)),
    "밝음": (("happy",), ("happy",), (.19, -.22, -.19)), "웅장함": (("epic",), ("epic",), (-.22, .18, -.06)),
    "애틋함": (("love", "emotional"), ("love",), (-.04, .03, .26))}
# 장르마다 어느 묶음에서 얼마나 세나 (MidiCaps에 힙합 · R&B 이름표는 없다)
GENRES = {"힙합": {"electronic": 1}, "K-POP": {"pop": 1, "dance": 3, "nrg": .5}, "팝": {"pop": 1}, "R&B": {"jazz": 6, "pop": .3}, "록": {"rock": 1},
          "하우스": {"nrg": 1, "house": 5}}


def read_songs(path):
    songs, parsed = [], {}

    def chord(text):
        if text not in parsed:
            m = re.match(r"^([A-G][#b]?)([^/]*)", text or "")
            q = m[2] if m else ""
            kind = "dim" if "dim" in q or "b5" in q else "m" if q.startswith("m") and not q.startswith("maj") else ""
            parsed[text] = (NOTE[m[1]], kind) if m and m[1] in NOTE else None
        return parsed[text]

    with open(path, encoding="utf-8") as f:
        for line in f:
            x = json.loads(line)
            key = (x["key"] or "").split()
            if len(key) != 2 or key[0] not in NOTE:
                continue
            seq = []
            for name, at in zip(x["all_chords"] or [], x["all_chords_timestamps"] or []):
                if c := chord(name):
                    c = ((c[0] - NOTE[key[0]]) % 12, c[1])
                    if not seq or seq[-1][0] != c:
                        seq.append((c, float(at)))
            if len(seq) >= 6:
                songs.append((key[1], x["tempo"], x["genre"], {m for m, p in zip(x["mood"], x["mood_prob"]) if p >= SEEN}, seq))
    return songs


def loops(seq):
    """세 바퀴 넘게 도는 진행 (한 바퀴 → 처음 시작하는 자리)"""
    c, found = [x[0] for x in seq], {}
    for p in (2, 3, 4, 5, 6, 8):
        i = 0
        while i + 2 * p <= len(c):
            j = i
            while j + p < len(c) and c[j] == c[j + p]:
                j += 1
            if j - i < 2 * p:
                i += 1
                continue
            lap = tuple(c[i:i + p])
            if len(set(lap)) > 1 and not any(p % q == 0 and lap == lap[:q] * (p // q) for q in range(1, p)):
                found.setdefault(lap, None)
            i = j + 1
    return {lap: k for lap in found
            if (k := next((k for k in range(len(c) - 2 * len(lap)) if tuple(c[k:k + 2 * len(lap)]) == lap * 2), None)) is not None}


def four_bars(seq, lap, at, bpm):
    """한 바퀴를 실제 길이 비율로 반 마디 여덟 칸에. 마디 수가 2 · 4 · 8에서 멀면 None"""
    t, p = [x[1] for x in seq], len(lap)
    lengths = [t[at + j + 1] - t[at + j] for j in range(p)]
    bars = sum(lengths) * bpm / 240
    if bars <= 0:
        return None
    n = min((2, 4, 8), key=lambda n: abs(math.log(bars / n)))
    if abs(math.log(bars / n)) > .12:
        return None
    cells = 8 if n <= 4 else 16
    edge = np.round(np.cumsum([0] + lengths) / sum(lengths) * cells).astype(int)
    out = [None] * cells
    for j in range(p):
        out[edge[j]:edge[j + 1]] = [lap[j]] * (edge[j + 1] - edge[j])
    if n == 8 and all(out[q] == out[q + 1] for q in range(0, 16, 2)):
        out = out[::2]
    return tidy(out)


def tidy(cells):
    return tuple(cells) if len(cells) == 8 and None not in cells and len(set(cells)) > 1 else None


def read_notes(b):
    """MIDI 바이트 → (음, 시작 박, 끝 박)"""
    def number(i):
        v = 0
        while True:
            v, i = v << 7 | b[i] & 127, i + 1
            if b[i - 1] < 128:
                return v, i

    div, i, out = b[12] << 8 | b[13], 14, []
    while b[i:i + 4] == b"MTrk":
        end, t, status, on = i + 8 + int.from_bytes(b[i + 4:i + 8], "big"), 0, 0, {}
        i += 8
        while i < end:
            d, i = number(i)
            t += d
            if b[i] >= 128:
                status, i = b[i], i + 1
            if status in (240, 247, 255):
                n, i = number(i + (status == 255))
                i += n
                continue
            kind, a, v = status >> 4, b[i], 0
            i += 1
            if kind not in (12, 13):
                v, i = b[i], i + 1
            if kind == 9 and v:
                on[a] = t
            elif kind in (8, 9) and a in on:
                out.append((a, on.pop(a) / div, t / div))
    return out


def dance(path):
    """NRG-CP의 8마디마다 (조성, 반 마디 코드 16칸)"""
    shapes = {"": (0, 4, 7), "m": (0, 3, 7), "dim": (0, 3, 6)}
    with tarfile.open(path) as tar:
        for member in tar:
            notes = read_notes(tar.extractfile(member).read()) if member.isfile() else []
            if not notes:
                continue
            cells = []
            for h in range(16):
                weight, low = [0] * 12, None
                for p, a, z in notes:
                    over = min(z, h * 2 + 2) - max(a, h * 2)
                    if over > 0:
                        weight[p % 12] += over
                        low = p if low is None or p < low else low
                cells.append(None if low is None else max(((r, q) for r in range(12) for q in shapes), key=lambda c: (
                    sum(weight[(c[0] + x) % 12] for x in shapes[c[1]]) - .6 * sum(weight[x] for x in range(12) if (x - c[0]) % 12 not in shapes[c[1]])
                    + (.3 if low % 12 == c[0] else 0))))
            count = Counter(c for c in cells if c)
            tonic, mode = max(((k, m) for k in range(12) for m in ("major", "minor")), key=lambda km: sum(
                n * ((((r - km[0]) % 12, q) in SCALE[km[1]]) + (1.2 if (r, q) == (km[0], "" if km[1] == "major" else "m") else 0)) for (r, q), n in count.items())
                + (1 if cells[0] and cells[0][0] == km[0] else 0))
            yield mode, [None if c is None else ((c[0] - tonic) % 12, c[1]) for c in cells]


def chord_weights(songs):
    """(분위기, 조성) → 코드마다 그 분위기 곡에 더 나오는 정도 (첫째 장르를 맞춘 비율의 로그)"""
    out = {}
    for mode in ("minor", "major"):
        rows = [s for s in songs if s[0] == mode]
        share, genre = np.zeros((len(rows), 24), np.float32), np.array([s[2][0] for s in rows])
        for n, s in enumerate(rows):
            c = [x[0] for x in s[4] if x[0][1] != "dim"]
            for r, q in c:
                share[n, r + 12 * (q == "m")] += 1 / len(c)
        for mood, (tags, _, _) in MOODS.items():
            felt, seen, usual = np.array([bool(s[3] & set(tags)) for s in rows]), np.zeros(24), np.zeros(24)
            for g in set(genre):
                here = genre == g
                n = (felt & here).sum()
                if n >= 5:
                    seen += share[felt & here].sum(0)
                    usual += share[here].mean(0) * n
            out[mood, mode] = {(i % 12, "m" if i > 11 else ""): round(float(np.log((seen[i] + 3) / (usual[i] + 3))), 3) for i in range(24)}
    return out


def name(c):
    text = ROMAN[c[0]]
    return (text[0] + text[1:].lower() if text[0] == "b" else text.lower()) if c[1] else text


def main(midicaps, nrgcp):
    songs = read_songs(midicaps)
    weights = chord_weights(songs)
    seen, bank, about = set(), defaultdict(lambda: defaultdict(set)), {}
    for i, (mode, bpm, genres, moods, seq) in enumerate(songs):
        same = (mode, tuple(x[0] for x in seq))
        if same in seen or not bpm:
            continue
        seen.add(same)
        for lap, at in loops(seq).items():
            if u := four_bars(seq, lap, at, bpm):
                about[i] = (genres[0], moods)
                for g in ["*", *genres]:
                    bank[g, mode][u].add(i)
    for i, (mode, cells) in enumerate(dance(nrgcp)):
        for k in (0, 8):
            if u := tidy(cells[k:k + 8]):
                bank["nrg", mode][u].add(i)

    rows = []
    for mode in ("minor", "major"):
        by = defaultdict(list)
        for i in set().union(*bank["*", mode].values()):
            by[about[i][0]].append(i)
        tags = {t for m in MOODS.values() for t in m[1]}
        usual = {t: {g: np.mean([bool(about[i][1] & set(t.split())) for i in v]) for g, v in by.items()} for t in tags}
        for u, ids in bank["*", mode].items():
            bars = u[::2]
            if len(ids) < FEW or not set(u) <= USED[mode] or not HOME[mode] & set(u) or any(u[i] != u[i + 1] for i in range(0, 8, 2)) or max(Counter(bars).values()) > 2:
                continue
            times = {t: (sum(bool(about[i][1] & set(t.split())) for i in ids) + 4) / (sum(usual[t][about[i][0]] for i in ids) + 4) for t in tags}
            rows.append((mode, u, len(ids), times, (sum(c[0] == 0 for c in bars) / 4, len(set(bars)), sum(bars[i] != bars[i - 1] for i in range(4)))))
    shape = np.array([r[4] for r in rows], float)
    shape = (shape - shape.mean(0)) / shape.std(0)
    out = {}
    for (mode, u, n, times, _), z in zip(rows, shape):
        moods = {m: round(float(np.mean([math.log(times[t]) for t in tags]) * n / (n + 60) + np.dot(w, z) * .5 + sum(weights[m, mode][c] for c in u[::2])), 2)
                 for m, (_, tags, w) in MOODS.items()}
        genres = {g: round(sum(w * len(bank[s, mode].get(u, ())) for s, w in src.items())) for g, src in GENRES.items()}
        out[" ".join(name(c) for c in u[::2])] = {"mode": mode, "songs": n, "genres": genres, "moods": moods}
    OUT.write_text(json.dumps({"source": "MidiCaps (AMAAI-Lab, CC BY-SA 4.0) + WaivOps NRG-CP (CC BY 4.0). This table: CC BY-SA 4.0", "progressions": dict(sorted(out.items()))},
                              ensure_ascii=False, indent=0, separators=(",", ":")), encoding="utf-8", newline="\n")
    print(f"곡 {len(songs)} · 겹침 뺀 곡 {len(seen)} · 진행 {len(out)}개")


if __name__ == "__main__":
    main(*sys.argv[1:3])
