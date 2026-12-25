import * as Tone from 'tone'

/**
 * 믹스 크기 (재생 · 음원 내보내기가 같이 쓴다).
 * 악기는 FluidR3 크기에 맞춰 두었는데(levels.ts · hqset.ts) 드럼 샘플은 맞춘 적이 없어서, 재생과 같은 규칙으로 트랙마다 크기(LUFS)를
 * 재 보니 드럼이 멜로디보다 18~21dB 컸다 — "드럼 소리만 너무 크고 다른 피아노 코드는 너무 작게 들린다" (2026-11-17).
 * 드럼을 DRUM_DB만큼 줄이고(소울 · 팝 · 록 · 펑크 · 재즈 · 로파이에서 드럼 전체가 멜로디 +1~5dB), 줄어든 만큼 마스터를 올려
 * 곡 전체 크기는 예전과 비슷하게(-22 ~ -19 LUFS) 두었다. 트랙이 많아 넘치는 곳은 리미터가 막는다.
 * 팬이 두 채널을 그대로 받으면(mix.ts createPanner) 가운데 소리가 3dB 커져서 그만큼 뺐다: 6 → 3 (2026-12-25).
 */
export const MASTER_DB = 3
// 악기끼리 크기를 맞추자(programlevels.ts) 피아노 멜로디가 8.5dB 커져 드럼이 멜로디보다 3~6dB 작아졌다 — 3dB 올림 (2026-11-29)
export const DRUM_DB = -14
const LIMIT_DB = -1

/** 이 오디오 공간(지금 context — 음원 내보내기면 오프라인)에 마스터: 볼륨 → 리미터 → 스피커 */
export function createMaster(): Tone.Volume {
  const limiter = new Tone.Limiter(LIMIT_DB).toDestination()
  return new Tone.Volume(MASTER_DB).connect(limiter)
}

/**
 * Transport가 같은 틱의 이벤트를 부동소수 오차만큼 다른 시각으로 두 번 부를 때가 있다.
 * 1ms 안에 다시 불리면 같은 이벤트로 보고 건너뛴다 (다음 재생에서는 시각이 크게 달라서 영향 없음).
 * 음원 내보내기에는 빠져 있어서 60 · 70 · 90 · 100 BPM 곡은 9마디 첫 박이 모두 두 배 크기로 났다 (2026-12-21).
 */
export function once(fn: (time: number) => void) {
  let last = -Infinity
  return (time: number) => {
    if (Math.abs(time - last) < 0.001) return
    last = time
    fn(time)
  }
}
