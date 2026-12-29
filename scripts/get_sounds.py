"""앱 기본 소리를 채운다: 드럼 44개(frontend/public/samples/drums)와 원샷 8개(frontend/public/samples/oneshots).
소리 파일은 저장소에 올리지 않는다 (2026-12-26). 이미 있는 파일은 그대로 둔다. 신스 패드는 받지 않고 앱이 주소에서 바로 읽는다(scripts/hq_soundset.py).

- 드럼 42개: Sonic Pi(CC0). 클랩 둘은 직접 합성(저작권 없음): 잡음을 손뼉처럼 10ms 남짓 간격으로 서너 번 터뜨리고 짧은 꼬리를 붙인다.
  Sonic Pi 샘플에는 클랩이 없어 손가락 스냅(perc_snap)을 클랩이라고 써 왔다 — "애초에 스냅이 나오는게 말이안되잖아" (2026-12-23).
- 808 · 플럭 · 커지는 잡음 · 쿵: 직접 합성. 배음 비율과 줄어드는 시간은 귀로 통과한 샘플들을 재서 맞췄다 (docs/devlog.md).
- 보컬 원샷 셋 · 거꾸로 커지는 보컬: Freesound 817609 "Beautiful Soul Woman Vocal Shots"(CVLTIV8R, CC0)에서 높이가 고른 곳을 자른 것.
  Freesound는 로그인해야 받을 수 있어, 네 토막으로 나눠 다시 올린 CC0 저장소(XSXB-Band-Samples)에서 받는다.
실행: backend\\compose_venv\\Scripts\\python scripts\\get_sounds.py
"""
from io import BytesIO
from pathlib import Path
from urllib.request import urlopen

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
    print(f"드럼 {len(list(OUT.glob('*.flac')))}개 · 원샷 {len(list(SHOTS.glob('*.flac')))}개 준비됨: {SAMPLES}")
