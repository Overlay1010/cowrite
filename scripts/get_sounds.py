"""앱 기본 소리를 채운다: 드럼 44개(frontend/public/samples/drums)와 원샷 9개(frontend/public/samples/oneshots), 기타(frontend/public/samples/guitar).
소리 파일은 저장소에 올리지 않는다 (2026-12-26). 이미 있는 파일은 그대로 둔다. 신스 패드는 받지 않고 앱이 주소에서 바로 읽는다(scripts/hq_soundset.py).

- 드럼 42개: Sonic Pi(CC0). 클랩 둘은 직접 합성(저작권 없음): 잡음을 손뼉처럼 10ms 남짓 간격으로 서너 번 터뜨리고 짧은 꼬리를 붙인다.
  Sonic Pi 샘플에는 클랩이 없어 손가락 스냅(perc_snap)을 클랩이라고 써 왔다 — "애초에 스냅이 나오는게 말이안되잖아" (2026-12-23).
- 808 · 로그 드럼 · 플럭 · 커지는 잡음 · 쿵: 직접 합성. 배음 비율과 줄어드는 시간은 귀로 통과한 샘플들을 재서 맞췄다 (docs/devlog.md).
- 보컬 원샷 셋 · 거꾸로 커지는 보컬: Freesound 817609 "Beautiful Soul Woman Vocal Shots"(CVLTIV8R, CC0)에서 높이가 고른 곳을 자른 것.
  Freesound는 로그인해야 받을 수 있어, 네 토막으로 나눠 다시 올린 CC0 저장소(XSXB-Band-Samples)에서 받는다.
- 일렉 기타: FreePats "Electric Guitar FSBS"의 clean · dist2(CC0). 한 음을 세게 · 여리게 여러 번 친 녹음이라, 되풀이해도 같은 소리가 나지 않는다
  — 음마다 한 번 녹음한 기타는 "기타소리가 너무 촌스럽고 가짜같은데" (2026-12-30). 116MB를 받아 앞을 자르고 6초만 남긴 mp3로 줄인다.
- 통기타 · 나일론 기타: Meta "Meta Steel Guitar" · "Meta Nylon Guitar"(CC0). 여섯 줄을 프렛마다 세 가지 세기로 친 녹음. 압축본 42MB를 받아 음마다 한 줄씩 고르고,
  20 ~ 40센트 어긋난 나일론 음은 재서 바로잡는다.
실행: backend\\compose_venv\\Scripts\\python scripts\\get_sounds.py
"""
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

import numpy as np
import soundfile as sf

SR = 44100
SAMPLES = Path(__file__).parents[1] / "frontend/public/samples"
OUT, SHOTS = SAMPLES / "drums", SAMPLES / "oneshots"
SONIC_PI = "https://raw.githubusercontent.com/sonic-pi-net/sonic-pi/7fefaeb318c8d0c99c5e2d18233709866ca546c1/etc/samples"
VOCALS = "https://raw.githubusercontent.com/sparklecatta-lang/XSXB-Band-Samples/4ce222ecff5f6f1e38470b1e8b22eb31b1a3a040/samples/crate-vocals"
NAMES = """bd_808 bd_fat bd_gas bd_haus bd_klub bd_pure
drum_bass_hard drum_bass_soft drum_cymbal_closed drum_cymbal_hard drum_cymbal_open drum_cymbal_pedal drum_cymbal_soft drum_heavy_kick
drum_snare_hard drum_snare_soft drum_splash_hard drum_tom_hi_hard drum_tom_lo_hard drum_tom_mid_hard
elec_cymbal elec_fuzz_tom elec_hi_snare elec_hollow_kick elec_lo_snare elec_snare elec_soft_kick
hat_bdu hat_cats hat_gump hat_len hat_noiz hat_raw hat_sci hat_tap hat_zild ride_tri ride_via sn_dolf sn_dub sn_generic sn_zome""".split()


GUITARS = "https://raw.githubusercontent.com/freepats/electric-guitar-FSBS-{}/{}/samples/bridge/{}.flac"
GUITAR_AT = {"clean": "192cf0d9bf2c4ba6ead8e3524ba3f78818e4fe91", "dist": "21261b8bcb02d1cbf52dc02f1b1636df52d4a947"}
STRUCK = {36: "C2_s1", 40: "E2_s1", 41: "F2_s1", 45: "A2_s2", 48: "C3_s2", 50: "D3_s3", 52: "E3_s3", 55: "G3_s4", 59: "B3_s5", 61: "C#4_s5", 64: "E4_s6",
          67: "G4_s6", 71: "B4_s6", 72: "C5_s6", 74: "D5_s6", 77: "F5_s6"}  # 음 → 파일 이름 (뒤는 몇 번째 줄에서 쳤나)
ACOUSTIC = "https://github.com/facebookincubator/Meta-open-sound/releases/download/meta-{0}-guitar-v1.0.1/meta-open-sound-meta-{0}-guitar-ogg.zip"
OPEN = {"LowE": 40, "A": 45, "D": 50, "G": 55, "B": 59, "HighE": 64}  # 줄 → 아무것도 안 짚은 음
LAYERS = {"s": "Vel01", "m": "Vel02", "h": "Vel03"}
SOFT_TOP, DIST_TOP = 64, 64  # 여리게 친 녹음 · 디스토션 녹음은 이 음까지만 쓴다


def guitar_files() -> dict[str, str]:
    """앱 파일 이름(clean/45_s1) → 녹음 주소. h = 세게, s = 여리게"""
    out = {}
    for note, name in STRUCK.items():
        takes = {("clean", "h"): (1, 2, 3)}
        if note <= SOFT_TOP:
            takes["clean", "s"] = (3, 4) if note == 45 else (1, 2, 3)  # A2의 앞 둘은 20센트 낮다
        if note <= DIST_TOP:
            takes["dist", "h"] = (2, 3) if note == 55 else (1, 2)  # G3의 첫 녹음은 47센트 낮다
        for (kind, how), nums in takes.items():
            for i, n in enumerate(nums, 1):
                file = f"{name}_{'soft_' if how == 's' else ''}{n:02}".replace("#", "%23")
                out[f"{kind}/{note}_{how}{i}"] = GUITARS.format("dist2" if kind == "dist" else kind, GUITAR_AT[kind], file)
    return out


def guitar(name: str, url: str) -> None:
    if (path := SAMPLES / "guitar" / f"{name}.mp3").exists():
        return
    with urlopen(url, timeout=60) as r:
        x, rate = sf.read(BytesIO(r.read()), always_2d=True)
    save_guitar(path, x, rate, .8 / np.abs(x).max())


def save_guitar(path: Path, x: np.ndarray, rate: int, gain: float) -> None:
    """앞의 빈 곳을 자르고 6초만 남긴다"""
    loud = np.abs(x).max(axis=1)
    first = max(0, int(np.argmax(loud > loud.max() * .05)) - round(rate * .003))
    x = x[first:first + round(rate * 6)]
    x[-round(rate * .8):] *= np.linspace(1, 0, round(rate * .8))[:, None]
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, x * gain, rate)


@cache
def acoustic_zip(kind: str) -> ZipFile:
    with urlopen(ACOUSTIC.format(kind), timeout=60) as r:
        return ZipFile(BytesIO(r.read()))


def acoustic(kind: str, note: int, how: str) -> None:
    """kind: steel · nylon. 그 음이 나는 줄 가운데 가장 가는 줄 — 손이 낮은 프렛에 있을 때 나는 소리"""
    if (path := SAMPLES / "guitar" / kind / f"{note}_{how}.mp3").exists():
        return
    string = max((s for s in OPEN if OPEN[s] <= note), key=OPEN.get)
    name = f"{'C Cs D Ds E F Fs G Gs A As B'.split()[note % 12]}{note // 12 - 1}_01.ogg"
    files = acoustic_zip(kind)
    x, rate = sf.read(BytesIO(files.read(next(f for f in files.namelist() if f"_String{string}_{LAYERS[how]}" in f and f.endswith(f"_{name}")))), always_2d=True)
    n = round(len(x) * 2 ** (cents(x[:, 0], rate, note) / 1200))
    # 여린 녹음은 방 울림 · 손 소리가 음만큼 크다 (B4에서 -2dB): 제 음보다 낮은 소리를 뺀다
    low = .7 * 440 * 2 ** ((note - 69) / 12) / (np.fft.rfftfreq(len(x), 1 / rate) + 1e-6)
    spectrum = np.fft.rfft(x, axis=0) / np.sqrt(1 + low[:, None] ** 12)
    fixed = np.zeros((n // 2 + 1, x.shape[1]), complex)
    fixed[:len(spectrum)] = spectrum[:len(fixed)]
    x = np.fft.irfft(fixed, n, axis=0)
    at = int(np.argmax(np.abs(x[:, 0]) > np.abs(x[:, 0]).max() * .05))
    body = np.sqrt((x[at:at + rate // 2] ** 2).mean())  # 음마다 봉우리가 달라 울림 크기로 맞춘다 (옆 음의 녹음과 번갈아 쓰므로)
    save_guitar(path, x, rate, min(.09 / body, .95 / np.abs(x).max()))


def cents(x: np.ndarray, rate: int, note: int) -> float:
    """제 음에서 얼마나 벗어났나 (+면 높다)"""
    at = int(np.argmax(np.abs(x) > np.abs(x).max() * .05)) + round(rate * .15)
    y, size, want = x[at:at + rate], 1 << 18, 440 * 2 ** ((note - 69) / 12)
    level, f = np.abs(np.fft.rfft(y * np.hanning(len(y)), size)), np.fft.rfftfreq(size, 1 / rate)
    heard = []
    for k in (1, 2):  # 낮은 음은 배음이 더 크다
        near = (f > k * want * .94) & (f < k * want * 1.06)
        heard.append((level[near].max(), f[near][level[near].argmax()] / k))
    return 1200 * np.log2(max(heard)[1] / want)


def band(x: np.ndarray, low: float, high: float, order: int) -> np.ndarray:
    f = np.fft.rfftfreq(len(x), 1 / SR) + 1e-6
    shape = 1 / np.sqrt((1 + (low / f) ** (2 * order)) * (1 + (f / high) ** (2 * order)))
    return np.fft.irfft(np.fft.rfft(x) * shape, len(x))


def clap(hits: list[float], burst: float, tail: float, low: float, high: float, seed: int, wet: float) -> np.ndarray:
    """hits: 손뼉이 닿는 시각(ms), burst · tail: 한 번 터짐 · 마지막 꼬리가 줄어드는 시간(ms), wet: 꼬리 크기"""
    rng, t = np.random.default_rng(seed), np.arange(int(SR * 0.45)) * 1000 / SR
    env = np.zeros_like(t)
    for i, at in enumerate(hits):
        on = t >= at
        env[on] = np.maximum(env[on], (1 if i == len(hits) - 1 else 0.8) * np.exp(-(t[on] - at) / burst))
    last = t >= hits[-1]
    env[last] += wet * np.exp(-(t[last] - hits[-1]) / tail)
    x = band(rng.standard_normal(len(t)) * env, low, high, 2)
    x *= np.minimum(1, (450 - t) / 40)
    x = np.tanh(x / np.abs(x).max() * 4)  # 봉우리를 눌러 스네어 옆에서 묻히지 않게
    return x / np.abs(x).max() * 0.9


def bass808() -> np.ndarray:
    """C1 사인. 처음 50ms만 높은 데서 떨어지고, 홀수 배음이 살짝 섞이게 찌그러뜨린다 (폰 스피커에서도 음이 들리게)."""
    t = np.arange(SR * 3) / SR
    freq = 440 * 2 ** ((24 - 69) / 12) * (1 + 3.5 * np.exp(-t / 0.012) + 0.35 * np.exp(-t / 0.045))
    env = np.exp(-t / 2.2) * np.minimum(1, t / 0.002)
    x = np.tanh(3 * np.sin(2 * np.pi * np.cumsum(freq) / SR) * (0.35 + 0.65 * env) + 0.18) - np.tanh(0.18)
    x = (x - x.mean()) * env + np.random.default_rng(8).standard_normal(len(t)) * np.exp(-t / 0.004) * 0.12
    return _finish(x, 0.25)


def log_drum() -> np.ndarray:
    """C2. 아마피아노의 로그 드럼: 두드릴 때 배음이 확 섰다가 0.1초 만에 둥근 저음만 남는다 (FM). 처음에 음이 살짝 떨어진다."""
    t = np.arange(round(SR * 1.4)) / SR
    phase = 2 * np.pi * np.cumsum(440 * 2 ** ((36 - 69) / 12) * (1 + 0.6 * np.exp(-t / 0.018))) / SR
    x = np.sin(phase + 3.2 * np.exp(-t / 0.05) * np.sin(2 * phase) + 0.5 * np.exp(-t / 0.3) * np.sin(phase))
    knock = band(np.random.default_rng(4).standard_normal(len(t)), 500, 2500, 2) * np.exp(-t / 0.008)
    x = np.tanh(1.6 * x * np.exp(-t / 0.38)) + 0.25 * knock / np.abs(knock).max()
    return _finish(x * np.minimum(1, t / 0.001), 0.2)


def pluck() -> np.ndarray:
    """C4 톱니파 다섯을 살짝 어긋나게 겹치고, 높은 배음일수록 빨리 사라지게 (필터가 닫히는 소리)."""
    t = np.arange(int(SR * 2.4)) / SR
    r, x = np.random.default_rng(3), np.zeros((len(t), 2))
    for cents, pan in ((-9, -0.8), (-4, 0.5), (0, 0), (5, -0.5), (10, 0.8)):
        freq = 440 * 2 ** ((60 - 69) / 12 + cents / 1200)
        for k in range(1, 40):
            wave = np.exp(-t * (1.1 + 0.55 * k**1.1)) / k / (1 + (k / 9) ** 2) * np.sin(2 * np.pi * k * freq * t + r.uniform(0, 2 * np.pi))
            x += wave[:, None] * np.sqrt([(1 - pan) / 2, (1 + pan) / 2])
    return _finish(x * np.minimum(1, t / 0.003)[:, None], 0.3)


def _finish(x: np.ndarray, out: float, start: float = 0.0) -> np.ndarray:
    """양 끝을 부드럽게 하고 가장 큰 곳을 0.9로"""
    x = x.reshape(len(x), -1).copy()
    n = round(out * SR)
    x[-n:] *= np.linspace(1, 0, n)[:, None]
    if n := round(start * SR):
        x[:n] *= np.linspace(0, 1, n)[:, None]
    return x / np.abs(x).max() * 0.9


def vocal(shot: int, start: float, end: float, heard: float, root: int) -> np.ndarray:
    """토막의 start~end초. heard는 거기서 잰 음 높이 — root에 딱 맞게 재생 속도로 옮긴다."""
    with urlopen(f"{VOCALS}/soul-shot-{shot}.flac", timeout=60) as r:
        x, sr = sf.read(BytesIO(r.read()), always_2d=True)
    x = x[round(start * sr):round(end * sr)]
    at = np.arange(0, len(x) - 1, sr / SR * 2 ** ((root - heard) / 12))
    return np.stack([np.interp(at, np.arange(len(x)), c) for c in x.T], axis=1)


def riser() -> np.ndarray:
    """잡음이 3초 동안 커지면서 밝아지다 뚝 끊긴다 (구간을 넘기는 소리)."""
    t, r = np.arange(SR * 3) / SR, np.random.default_rng(11)
    x = np.zeros((len(t), 2))
    for i, low in enumerate(np.geomspace(300, 8000, 10)):  # 대역마다 차례로 들어온다
        noise = np.stack([band(r.standard_normal(len(t)), low, low * 1.5, 2) for _ in range(2)], axis=1)
        x += noise * (np.clip((t - i * .2) / (3 - i * .2), 0, 1) ** 2)[:, None]
    return _finish(x, 0.02, 0.2)


def impact() -> np.ndarray:
    """90Hz에서 38Hz로 떨어지는 낮은 소리에 짧은 잡음을 얹은 쿵."""
    t, r = np.arange(round(SR * 2.5)) / SR, np.random.default_rng(12)
    low = np.sin(2 * np.pi * np.cumsum(38 + 52 * np.exp(-t / .09)) / SR) * np.exp(-t / .7)
    air = np.stack([band(r.standard_normal(len(t)), 200, 3500, 2) for _ in range(2)], axis=1) * np.exp(-t / .35)[:, None]
    return _finish(low[:, None] + .5 * air / np.abs(air).max(), 0.3)


def vocal_reverse() -> np.ndarray:
    """짧은 토막에 3초 울림을 걸고 거꾸로 돌린다 — 조용히 시작해 끝에서 가장 커진다."""
    x, t = vocal(4, 0.24, 0.5, 58.3, 58), np.arange(SR * 3) / SR
    n, r = len(x) + len(t), np.random.default_rng(5)
    tail = [band(r.standard_normal(len(t)) * np.exp(-t / 0.75), 250, 5000, 2) for _ in range(2)]
    wet = np.stack([np.fft.irfft(np.fft.rfft(c, n) * np.fft.rfft(h, n), n) for c, h in zip(x.T, tail)], axis=1)
    return _finish((wet / np.abs(wet).max())[: round(2.6 * SR)][::-1], 0.03, 0.3)


ONESHOTS = {
    "808": bass808,
    "log": log_drum,
    "pluck": pluck,
    "vocal_1": lambda: _finish(vocal(4, 0, 1.12, 58.3, 58), 0.15),
    "vocal_2": lambda: _finish(vocal(2, 0.7, 1.66, 64.9, 65), 0.15, 0.015),
    "vocal_3": lambda: _finish(vocal(3, 0, 0.56, 71.5, 71), 0.12),
    "vocal_reverse": vocal_reverse,
    "riser": riser,
    "impact": impact,
}


if __name__ == "__main__":
    for name in NAMES:
        if not (path := OUT / f"{name}.flac").exists():
            with urlopen(f"{SONIC_PI}/{name}.flac", timeout=30) as r:
                path.write_bytes(r.read())
    for name, x in {
        "clap_808": clap([0, 11, 22, 34], 6, 70, 700, 3200, 8, 0.35),
        "clap_909": clap([0, 9, 19, 30], 7, 55, 900, 6500, 9, 0.45),
    }.items():
        if not (path := OUT / f"{name}.flac").exists():
            sf.write(path, (x * 32767).astype("<i2"), SR)
    SHOTS.mkdir(exist_ok=True)
    for name, make in ONESHOTS.items():
        if not (path := SHOTS / f"{name}.flac").exists():
            sf.write(path, (make() * 32767).astype("<i2"), SR)
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda kv: guitar(*kv), guitar_files().items()))
    for kind in ("steel", "nylon"):
        for note in range(40, 84):
            for how in LAYERS:
                acoustic(kind, note, how)
    print(f"기타 {len(list((SAMPLES / 'guitar').glob('*/*.mp3')))}개")
    print(f"드럼 {len(list(OUT.glob('*.flac')))}개 · 원샷 {len(list(SHOTS.glob('*.flac')))}개 준비됨: {SAMPLES}")
