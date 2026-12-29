import type { SampleMeta } from './analyze'
import { ANALYSIS_VERSION } from './analyze'

// 앱 기본 원샷: 샘플팩이 없어도 요즘 장르의 808 · 플럭 · 보컬 찹이 나게. 내 샘플과 같은 길로 재생한다 (audio/instruments.ts UserSampleVoice).
// 파일은 저장소에 없다 — scripts/get_sounds.py가 public/samples/oneshots에 채운다 (808 · 로그 드럼 · 플럭 · 커지는 잡음 · 쿵은 직접 합성, 보컬은 CC0).
// 값은 analyze()로 잰 것 (vocal_3 기준음만 목소리가 흔들려 직접 정함). 백엔드 app/tools/samples.py BUILTIN과 id · 이름 · 기준음 · 길이가 같아야 한다.
const shot = (file: string, name: string, kind: SampleMeta['kind'], root: number | null, length: number, brightness: number, gain: number): SampleMeta => ({
  id: `builtin:${file}`, name, folder: '', kind, root, length, sustained: file === '808', brightness, gain, peak: 0.9, drum: null,
  v: ANALYSIS_VERSION, rootFrom: 'audio', kindFrom: 'name',
})

export const BUILTIN: SampleMeta[] = [
  shot('808', '808 Long', 'bass', 24, 2.99, 0, 0.079),
  shot('log', 'Log Drum', 'bass', 36, 1.35, 0, 0.1), // 아마피아노의 베이스
  shot('pluck', 'Pluck', 'pluck', 60, 2.17, 0.37, 0.113),
  shot('vocal_1', 'Vocal One Shot 1', 'lead', 58, 1.14, 0.71, 0.133),
  shot('vocal_2', 'Vocal One Shot 2', 'lead', 65, 0.96, 0.84, 0.17),
  shot('vocal_3', 'Vocal One Shot 3', 'lead', 71, 0.58, 0.63, 0.136),
  { ...shot('vocal_reverse', 'Vocal Reverse', 'lead', 58, 2.59, 0.55, 0.189), fx: 'rise' },
  { ...shot('riser', 'Noise Riser', 'other', null, 3, 0.8, 0.2), fx: 'rise' },
  { ...shot('impact', 'Impact', 'other', null, 2.5, 0.1, 0.1), fx: 'hit' },
]

/** 기본 원샷이면 파일 주소, 아니면 null */
export const builtinUrl = (id: string) => (id.startsWith('builtin:') ? `/samples/oneshots/${id.slice(8)}.flac` : null)
