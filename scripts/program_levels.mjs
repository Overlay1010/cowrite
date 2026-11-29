// 악기(GM 128개)마다 같은 악구를 재생 엔진(renderMix)으로 렌더해 크기(LUFS)를 재고, 같은 크기로 들리게 더할 dB를
// frontend/src/audio/programlevels.ts에 적는다. 개발 서버(5174)가 켜져 있어야 한다.
//   PLAYWRIGHT_CORE=<playwright-core 폴더> node scripts/program_levels.mjs
// 악구: 4분음표 16개(도레미파솔라시도 올라갔다 내려오기) · 세기 100 · 120bpm. 베이스 · 콘트라베이스는 C2, 첼로 · 트롬본 · 튜바 ·
// 바순은 C3, 나머지는 C4에서. FluidR3로 잰다 — 다른 세트는 FluidR3 크기에 맞춰 두었다 (levels.ts · hqset.ts).
// 베이스 트랙에 따로 키우는 BASS_GAIN(instruments.ts)은 빼고 잰다. 타악기 · 효과음(112~127)은 맞추지 않는다.
import { createRequire } from 'module'
import { writeFileSync } from 'fs'

const require = createRequire(import.meta.url)
const { chromium } = require(process.env.PLAYWRIGHT_CORE || 'playwright-core')
const OUT = new URL('../frontend/src/audio/programlevels.ts', import.meta.url)
const BASS_DB = 3 // instruments.ts BASS_GAIN
const LIMIT = 12

const browser = await chromium.launch({ channel: 'chrome', headless: true })
const page = await browser.newPage()
await page.goto('http://localhost:5174')
const measured = await page.evaluate(async () => {
  const { useSoundSet } = await import('/src/audio/soundset.ts')
  const before = useSoundSet.getState().id
  useSoundSet.getState().choose('fluid')
  const { renderMix } = await import('/src/audio/render.ts')
  const { bufferIntegratedLoudness } = await import('/src/audio/loudness.ts')
  const scale = [0, 2, 4, 5, 7, 9, 11, 12, 12, 11, 9, 7, 5, 4, 2, 0]
  const out = []
  for (let prog = 0; prog < 128; prog++) {
    const base = (prog >= 32 && prog <= 39) || prog === 43 ? 36 : [42, 57, 58, 70].includes(prog) ? 48 : 60
    const notes = scale.map((s, i) => ({ pitch: base + s, start: i, duration: 1, velocity: 100 }))
    const project = { id: 'm', name: 'm', tempo: 120, time_signature: [4, 4], tracks: [
      { id: 't1', name: 'x', program: prog, is_drum: false, volume: 100, pan: 0, mute: false, solo: false, notes }] }
    out.push(bufferIntegratedLoudness(await renderMix(project)))
  }
  useSoundSet.getState().choose(before)
  return out
})
await browser.close()

const raw = measured.map((v, prog) => (prog >= 32 && prog <= 39 ? v - BASS_DB : v))
const tuned = raw.filter((v, prog) => prog < 112 && Number.isFinite(v)).sort((a, b) => a - b)
const target = tuned[Math.floor(tuned.length / 2)]
const db = raw.map((v, prog) => (prog >= 112 || !Number.isFinite(v) ? 0 : Math.max(-LIMIT, Math.min(LIMIT, Math.round((target - v) * 2) / 2))))
const rows = Array.from({ length: 8 }, (_, i) => '  ' + db.slice(i * 16, i * 16 + 16).join(', ') + ',').join('\n')
writeFileSync(OUT, `// 악기끼리 크기 맞춤 (dB, GM 악기 번호 순서). 같은 악구를 쳐도 FluidR3 악기끼리 11dB 넘게 달랐다 (피아노 -37.6 ·
// 전자 피아노 -27.1 LUFS) — 피아노 멜로디 곡에서 베이스가 멜로디보다 7~10dB 크게 깔렸다 (2026-11-29).
// scripts/program_levels.mjs가 만든 파일이라 손으로 고치지 않는다. 가운데값 ${target.toFixed(1)} LUFS에 맞춘다.
export const PROGRAM_DB: number[] = [
${rows}
]
`)
console.log(`가운데 ${target.toFixed(1)} LUFS · 보정 ${Math.min(...db)} ~ ${Math.max(...db)}dB → ${OUT.pathname}`)
