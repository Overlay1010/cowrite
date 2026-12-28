// 앱 기본 드럼 소리의 특징을 재서 backend/app/tools/drum_prints.json에 적는다: 레인마다 그 킷과 닮은 드럼 샘플을 찾는 기준 (app/tools/samples.py).
// 실행: node scripts/drum_prints.mjs  (ffmpeg와 frontend/public/samples/drums가 있어야 한다 — scripts/get_sounds.py)
import { execFileSync } from 'node:child_process'
import { writeFileSync } from 'node:fs'
import { DRUM_KITS, DRUM_ROLES, DRUM_SOUNDS, drumSoundOf } from '../frontend/src/audio/catalog.ts'
import { hitOf } from '../frontend/src/samples/analyze.ts'

const RATE = 44100
// 기본 소리가 그 이름의 보통 소리와 달라 기준이 못 되는 것 → 대신 쓸 것 (909 하이햇은 라이드처럼 길고, 808 오픈햇은 스네어와 닮았다)
const STAND_IN = { hat_909: 'hat_808', hat_electro: 'hat_808', openhat_808: 'openhat_909', openhat_acoustic: 'openhat_909', openhat_electro: 'openhat_909' }

const sounds = {}
for (const [id, s] of Object.entries(DRUM_SOUNDS)) {
  if (STAND_IN[id]) continue
  const all = Array.isArray(s.sample[0]) ? s.sample : [s.sample]
  const [file, speed] = all[all.length >> 1]
  const raw = execFileSync('ffmpeg', ['-v', 'error', '-i', new URL(`../frontend/public/samples/drums/${file}.flac`, import.meta.url).pathname.replace(/^\/(\w:)/, '$1'),
    '-ac', '1', '-af', `asetrate=${Math.round(RATE * speed)},aresample=${RATE}`, '-f', 'f32le', '-'], { maxBuffer: 1e9 })
  sounds[id] = hitOf(new Float32Array(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.length)), RATE)
}
const stand = (id) => STAND_IN[id] ?? id
const kits = Object.fromEntries(DRUM_KITS.map((k) => [k.program, Object.fromEntries(Object.keys(DRUM_ROLES).map((p) => [p, stand(drumSoundOf(k.program, Number(p)))]))]))
writeFileSync(new URL('../backend/app/tools/drum_prints.json', import.meta.url), JSON.stringify({ kits, sounds }))
console.log(Object.keys(sounds).length, '소리')
