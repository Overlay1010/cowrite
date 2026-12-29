import { create } from 'zustand'
import { ANALYSIS_VERSION, KIND_NAMES, analyze, drumFromName, isStale, type SampleMeta } from './analyze'
import { BUILTIN, builtinUrl } from './builtin'
import { readPhrases } from '../api/client'

// 내 샘플팩: 사용자가 넣은 원샷 파일과 분석한 이름표를 이 브라우저(IndexedDB)에만 저장한다.
// 서버 · 저장소에는 올리지 않는다 (남의 샘플이라 라이선스상 퍼뜨리면 안 되고, 크기도 크다).
// 멜로디 미디(.mid)는 서버가 읽어 주기만 하고 저장하지 않는다.
// 서버에는 이름표(종류 · 기준음 · 길이 · 밝기, 멜로디 미디는 네 마디의 음)만 보내 추천 · 채팅에 쓰고, 곡에는 샘플 id와 이름만 남는다.

const DB = 'compose-agent-samples'
const STORE = 'samples'
const FORMATS = /\.(wav|mp3|ogg|flac|m4a)$/i // 브라우저가 풀 수 있는 형식 (AIFF는 Chrome이 못 푼다)
const MIDI = /\.midi?$/i
const MIDI_BATCH = 20 // 서버가 한 번에 읽는 수 (backend app/api/samples.py)
const MAX_BYTES = 30 * 1024 * 1024
export const MAX_SAMPLES = 6000

interface Stored {
  meta: SampleMeta
  blob: Blob
}

function openDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB, 1)
    req.onupgradeneeded = () => req.result.createObjectStore(STORE, { keyPath: 'meta.id' })
    req.onsuccess = () => resolve(req.result)
    req.onerror = () => reject(req.error)
  })
}

async function tx<T>(mode: IDBTransactionMode, run: (store: IDBObjectStore) => IDBRequest<T> | void): Promise<T | undefined> {
  const db = await openDb()
  return new Promise((resolve, reject) => {
    const t = db.transaction(STORE, mode)
    const req = run(t.objectStore(STORE))
    t.oncomplete = () => resolve(req ? req.result : undefined)
    t.onerror = () => reject(t.error)
  })
}

/** 파일 내용으로 만든 id — 같은 파일을 다시 넣거나 다른 브라우저에 넣어도 곡의 샘플과 이어진다 */
async function idOf(bytes: ArrayBuffer): Promise<string> {
  const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))
  return [...hash.slice(0, 12)].map((b) => b.toString(16).padStart(2, '0')).join('')
}

/** 압축을 풀어 소리 데이터로. 재생 · 분석이 같이 쓴다 (44.1kHz로 맞춤) */
async function decode(bytes: ArrayBuffer): Promise<AudioBuffer> {
  return new OfflineAudioContext(1, 1, 44100).decodeAudioData(bytes)
}

/** (왼쪽 - 오른쪽) / 2. 모노면 null */
function sideOf(buffer: AudioBuffer): Float32Array | null {
  if (buffer.numberOfChannels < 2) return null
  const right = buffer.getChannelData(1)
  return buffer.getChannelData(0).map((v, i) => (v - right[i]) / 2)
}

function mono(buffer: AudioBuffer): Float32Array {
  if (buffer.numberOfChannels === 1) return buffer.getChannelData(0)
  const out = new Float32Array(buffer.length)
  for (let c = 0; c < buffer.numberOfChannels; c++) {
    const d = buffer.getChannelData(c)
    for (let i = 0; i < d.length; i++) out[i] += d[i] / buffer.numberOfChannels
  }
  return out
}

export interface ImportResult {
  added: number
  same: number // 이미 있던 파일
  tuneless: number // 멜로디가 없는 미디 (드럼 · 화음뿐)
  other: number // 소리 파일도 미디도 아님 (프리셋 …)
  big: number // 30MB 넘음
  broken: number // 소리 파일인데 풀지 못함
  full: number // 샘플팩이 꽉 차서 못 넣은 새 파일
}

interface LibraryState {
  loaded: boolean
  samples: SampleMeta[]
  importing: { done: number; total: number } | null
  upgrading: { done: number; total: number } | null // 예전 규칙으로 읽은 샘플을 다시 분석하는 중
  load: () => Promise<void>
  add: (files: File[]) => Promise<ImportResult>
  update: (id: string, patch: Partial<Pick<SampleMeta, 'kind' | 'root' | 'drum'>>) => Promise<void>
  remove: (id: string) => Promise<void>
  clear: () => Promise<void>
}

// 목록 순서: 악기로 쓸 수 있는 종류(베이스 → … → 벨)가 먼저, 그다음 코드 원샷 · 루프 · 드럼 · 기타 (KIND_NAMES 순서)
const KIND_ORDER = Object.keys(KIND_NAMES)
const byKindName = (a: SampleMeta, b: SampleMeta) =>
  KIND_ORDER.indexOf(a.kind) - KIND_ORDER.indexOf(b.kind) || a.name.localeCompare(b.name)

let loading: Promise<void> | null = null
let loopsReady: Promise<void> = Promise.resolve() // 루프를 다 다시 읽으면 풀린다 (채팅이 옛 리듬을 보내지 않게)
const buffers = new Map<string, Promise<AudioBuffer | null>>() // 풀어 둔 소리 (id → 재생용)

export const useSamples = create<LibraryState>((set, get) => ({
  loaded: false,
  samples: [],
  importing: null,
  upgrading: null,

  // 이름표만 읽으면 끝난다. 다시 분석은 뒤에서 (샘플이 수천 개면 몇 분 걸려서 재생을 막지 않게)
  load: () => {
    loading ??= tx<Stored[]>('readonly', (s) => s.getAll())
      .then((rows) => {
        set({ samples: (rows ?? []).map((r) => r.meta).sort(byKindName), loaded: true })
        loopsReady = upgrade(rows ?? [])
      })
      .catch(() => set({ loaded: true })) // 사생활 보호 창 등에서 IndexedDB를 못 쓰면 빈 샘플팩
    return loading
  },

  add: async (files) => {
    const result: ImportResult = { added: 0, same: 0, tuneless: 0, other: 0, big: 0, broken: 0, full: 0 }
    const known = new Set(get().samples.map((s) => s.id))
    const usable = files.filter((f) => {
      if (MIDI.test(f.name)) return false
      if (!FORMATS.test(f.name)) {
        if (!f.name.startsWith('.')) result.other++
        return false
      }
      if (f.size > MAX_BYTES) result.big++
      return f.size <= MAX_BYTES
    })
    const midis = files.filter((f) => MIDI.test(f.name) && !f.name.startsWith('.'))
    const total = usable.length + midis.length
    set({ importing: { done: 0, total } })
    const fresh: SampleMeta[] = []
    for (let at = 0; at < midis.length; at += MIDI_BATCH) {
      const part = midis.slice(at, at + MIDI_BATCH)
      try {
        const phrases = await readPhrases(part)
        for (const [i, file] of part.entries()) {
          const id = await idOf(await file.arrayBuffer())
          const old = get().samples.find((x) => x.id === id)
          if (old?.phrase && !old.phrase.under && phrases[i]) {
            // 화음 · 왼손을 읽기 전에 넣은 미디: 다시 넣으면 채운다
            const meta: SampleMeta = { ...old, phrase: phrases[i] }
            await tx('readwrite', (s) => s.put({ meta, blob: file } satisfies Stored))
            set({ samples: get().samples.map((x) => (x.id === id ? meta : x)) })
            result.same++
          } else if (known.has(id)) result.same++
          else if (!phrases[i]) result.tuneless++
          else if (known.size >= MAX_SAMPLES) result.full++
          else {
            const folder = (file.webkitRelativePath || '').split('/').slice(0, -1).join('/')
            const meta: SampleMeta = {
              id, name: file.name.replace(MIDI, ''), folder, kind: 'phrase', phrase: phrases[i], root: null, length: 0, sustained: false, brightness: 0,
              gain: 1, peak: 0, drum: null, v: ANALYSIS_VERSION, rootFrom: null, kindFrom: 'user',
            }
            await tx('readwrite', (s) => s.put({ meta, blob: file } satisfies Stored))
            known.add(id)
            fresh.push(meta)
            result.added++
          }
        }
      } catch {
        result.broken += part.length // 서버에 닿지 못함
      }
      set({ importing: { done: at + part.length, total } })
    }
    for (const [i, file] of usable.entries()) {
      try {
        const bytes = await file.arrayBuffer()
        const id = await idOf(bytes)
        if (known.has(id)) {
          result.same++
        } else if (known.size >= MAX_SAMPLES) {
          result.full++ // 중복을 먼저 거른 뒤에 센다 (이미 있는 파일이 자리를 차지하지 않게)
        } else {
          const buffer = await decode(bytes.slice(0)) // 풀기는 원본 버퍼를 넘겨받아 비워서 사본으로
          const folder = (file.webkitRelativePath || '').split('/').slice(0, -1).join('/')
          const meta = analyze(id, file.name, folder, mono(buffer), buffer.sampleRate, sideOf(buffer))
          await tx('readwrite', (s) => s.put({ meta, blob: file } satisfies Stored))
          known.add(id)
          fresh.push(meta)
          result.added++
        }
      } catch {
        result.broken++
      }
      set({ importing: { done: midis.length + i + 1, total } })
      // 몇 개마다 화면을 다시 그릴 틈을 준다 (큰 팩에서 멈춘 것처럼 보이지 않게)
      if (i % 8 === 7) await new Promise((r) => setTimeout(r, 0))
    }
    set({ samples: [...get().samples, ...fresh].sort(byKindName), importing: null })
    return result
  },

  update: async (id, patch) => {
    const row = await tx<Stored>('readonly', (s) => s.get(id))
    if (!row) return
    const meta: SampleMeta = {
      ...row.meta,
      ...patch,
      ...('kind' in patch || 'drum' in patch ? { kindFrom: 'user' as const } : {}), // 드럼 역할도 종류의 일부
      ...('root' in patch ? { rootFrom: 'user' as const } : {}),
    }
    // 드럼으로 바꿨는데 역할이 없으면 이름으로 짐작한 역할부터 (화면에서 바로 고칠 수 있게)
    if (meta.kind === 'drum' && !meta.drum) meta.drum = drumFromName(meta.name) ?? 'perc'
    if (meta.kind !== 'drum') meta.drum = null
    await tx('readwrite', (s) => s.put({ ...row, meta }))
    set({ samples: get().samples.map((s) => (s.id === id ? meta : s)).sort(byKindName) })
  },

  remove: async (id) => {
    await tx('readwrite', (s) => s.delete(id))
    buffers.delete(id)
    set({ samples: get().samples.filter((s) => s.id !== id) })
  },

  clear: async () => {
    await tx('readwrite', (s) => s.clear())
    buffers.clear()
    set({ samples: [] })
  },
}))

export const sampleMeta = (id: string) => (builtinUrl(id) ? BUILTIN : useSamples.getState().samples).find((s) => s.id === id)

/** 서버에 보내는 이름표 (backend app/tools/samples.py SampleInfo) — 소리 파일은 보내지 않는다. 루프는 리듬(치는 자리 · 세기)도 */
export const sampleInfos = () =>
  useSamples.getState().samples.map(({ id, name, kind, root, length, sustained, brightness, tone, hit, drum, fx, groove, phrase }) => ({
    id, name, kind, root, length, sustained, brightness, tone: tone ?? null, hit: hit ?? null, drum: drum ?? null, fx: fx ?? null,
    // 자르는 자리(cuts)는 브라우저 재생에만 쓰여 서버에는 보내지 않는다
    groove: kind === 'loop' && groove ? { bpm: groove.bpm, beats: groove.beats, hits: groove.hits, role: groove.role ?? null, set: groove.set ?? null, genre: groove.genre ?? null } : null,
    phrase: phrase ?? null,
  }))

/** 채팅에 보낼 이름표. 루프를 다시 읽는 중이면 끝날 때까지 기다린다 — 기다리지 않았더니 새로고침 직후 옛 분석의 리듬
 * (킥 · 스네어까지 하이햇으로 읽은 것)이 서버로 갔다 */
export async function freshSampleInfos() {
  await useSamples.getState().load()
  await loopsReady
  return sampleInfos()
}

/** 다시 읽을 루프가 남았는지 (채팅 진행 문구용) */
export const loopsStale = () => useSamples.getState().samples.some((s) => s.kind === 'loop' && isStale(s))

/** 예전 규칙으로 분석한 샘플(isStale)을 다시 분석한다. 사용자가 고친 종류 · 드럼 역할 · 기준음은 그대로.
 * 루프부터 (리듬이 채팅으로 나가서). 돌려주는 약속은 루프를 다 읽으면 풀리고, 나머지는 그 뒤에 이어서 읽는다 */
function upgrade(rows: Stored[]): Promise<void> {
  const old = rows.filter((r) => isStale(r.meta))
  const loops = old.filter((r) => r.meta.kind === 'loop')
  const rest = old.filter((r) => r.meta.kind !== 'loop')
  if (!old.length) return Promise.resolve()
  let done = 0
  useSamples.setState({ upgrading: { done, total: old.length } })
  const run = async (list: Stored[]) => {
    for (const row of list) {
      await reanalyze(row)
      useSamples.setState({ upgrading: { done: ++done, total: old.length } })
      if (done % 2 === 0) await new Promise((r) => setTimeout(r, 0)) // 화면이 멈추지 않게
    }
  }
  const first = run(loops)
  void first.then(() => run(rest)).finally(() => useSamples.setState({ upgrading: null }))
  return first
}

async function reanalyze(row: Stored) {
  try {
    const buffer = await decode(await row.blob.arrayBuffer())
    const fresh = analyze(row.meta.id, `${row.meta.name}.wav`, row.meta.folder, mono(buffer), buffer.sampleRate, sideOf(buffer))
    const meta: SampleMeta = {
      ...fresh,
      ...(row.meta.kindFrom === 'user' ? { kind: row.meta.kind, drum: row.meta.drum ?? null, kindFrom: 'user' as const } : {}),
      ...(row.meta.rootFrom === 'user' ? { root: row.meta.root, rootFrom: 'user' as const } : {}),
    }
    if (meta.kind !== 'drum') meta.drum = null
    else meta.drum ??= 'perc'
    await tx('readwrite', (s) => s.put({ ...row, meta }))
    useSamples.setState((st) => ({ samples: st.samples.map((s) => (s.id === meta.id ? meta : s)).sort(byKindName) }))
  } catch {
    // 못 읽은 파일은 그대로 둔다 (재생할 때 트랙 악기 · 킷 소리로)
  }
}

/** 재생용 소리 (내 샘플 · 앱 기본 원샷). 이 브라우저에 없으면 null */
export function sampleBuffer(id: string): Promise<AudioBuffer | null> {
  let p = buffers.get(id)
  if (!p) {
    const url = builtinUrl(id)
    const bytes = url
      ? fetch(url).then((r) => (r.ok ? r.arrayBuffer() : null))
      : tx<Stored>('readonly', (s) => s.get(id)).then((row) => row?.blob.arrayBuffer() ?? null)
    p = bytes.then((b) => (b ? decode(b) : null)).catch(() => null)
    buffers.set(id, p)
  }
  return p
}
