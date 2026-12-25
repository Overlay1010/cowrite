"""앱 기본 드럼 소리 44개를 frontend/public/samples/drums에 채운다. 소리 파일은 저장소에 올리지 않는다 (2026-12-26). 이미 있는 파일은 그대로 둔다.

42개는 Sonic Pi(CC0)에서 받고, 클랩 둘은 직접 합성한다(저작권 없음): 잡음을 손뼉처럼 10ms 남짓 간격으로 서너 번 터뜨리고 짧은 꼬리를 붙인다.
Sonic Pi 샘플에는 클랩이 없어 손가락 스냅(perc_snap)을 클랩이라고 써 왔다 — "애초에 스냅이 나오는게 말이안되잖아" (2026-12-23).
실행: backend\\compose_venv\\Scripts\\python scripts\\get_drums.py
"""
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import soundfile as sf

SR = 44100
OUT = Path(__file__).parents[1] / "frontend/public/samples/drums"
SONIC_PI = "https://raw.githubusercontent.com/sonic-pi-net/sonic-pi/7fefaeb318c8d0c99c5e2d18233709866ca546c1/etc/samples"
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
    print(f"드럼 소리 {len(list(OUT.glob('*.flac')))}개 준비됨: {OUT}")
