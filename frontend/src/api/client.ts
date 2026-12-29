import type { Phrase } from '../samples/analyze'
import type { ChatResponse, Harmony, Note, Project, RecentProject, SessionData, ToolStep, VersionInfo } from './types'

const BASE = '/api/v1'

export class ApiError extends Error {
  code: string
  constructor(code: string, message: string) {
    super(message)
    this.code = code
  }
}

async function parse<T>(res: Response): Promise<T> {
  if (res.ok) return res.json() as Promise<T>
  let code = 'http_error'
  let message = `서버 오류 (${res.status})`
  try {
    const body = await res.json()
    code = body.error?.code ?? code
    message = body.error?.message ?? message
  } catch {
    // 서버가 꺼져 있으면 JSON이 아닌 응답이 온다
    if (res.status === 500 || res.status === 502 || res.status === 504) {
      message = '백엔드 서버에 연결할 수 없습니다. uvicorn이 실행 중인지 확인해 주세요.'
    }
  }
  throw new ApiError(code, message)
}

/** 열 수 있는 파일: MIDI, 또는 음표로 바꿔 여는 오디오 (서버 app/api/projects.py와 같은 목록) */
export const AUDIO_TO_MIDI = /\.(wav|flac|ogg|mp3|aiff?)$/i
export const OPENABLE_ACCEPT = '.mid,.midi,.wav,.flac,.ogg,.mp3,.aif,.aiff'
export const isOpenable = (f: File) => /\.midi?$/i.test(f.name) || AUDIO_TO_MIDI.test(f.name)

/** 파일 이름의 템포 ('Mango - 98 BPM F Min' → 98). 서버 transcribe.bpm_from_name과 같은 규칙 */
export function bpmFromName(name: string): number | null {
  const m = /(?<!\d)(\d{2,3}(?:\.\d+)?)\s*bpm/i.exec(name)
  const bpm = m ? Number(m[1]) : NaN
  return bpm >= 40 && bpm <= 300 ? bpm : null
}

/** MIDI를 열거나 오디오를 음표로 바꿔 연다 (bpm: 오디오를 이 템포로 읽기, 없으면 이름 → 짐작 · mono: 허밍 · 노래를 한 음씩) */
export async function uploadMidi(file: File, bpm?: number, mono = false): Promise<Project> {
  const form = new FormData()
  form.append('file', file)
  if (bpm !== undefined) form.append('bpm', String(bpm))
  if (mono) form.append('mono', 'true')
  return parse<Project>(await fetch(`${BASE}/projects`, { method: 'POST', body: form }))
}

export type StreamEvent =
  | { kind: 'thinking'; round: number }
  | { kind: 'tool_start'; name: string; args: Record<string, unknown> }
  | { kind: 'tool_done'; step: ToolStep }

/**
 * /chat/stream: 에이전트 진행 상황(Server-Sent Events)을 onEvent로 넘기고, 끝나면 ChatResponse를 돌려준다.
 * 스트림 도중 오류는 event: error로 오고, 시작 전 오류(503 등)는 일반 HTTP 오류로 온다.
 */
export async function chatStream(
  projectId: string,
  message: string,
  onEvent: (e: StreamEvent) => void,
  selection?: { track_ids: string[] | null; beats: [number, number]; pitches: number[] | null; label: string } | null,
  samples: SampleInfo[] = [],
): Promise<ChatResponse> {
  const res = await fetch(`${BASE}/projects/${projectId}/chat/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, selection: selection ?? null, samples }),
  })
  if (!res.ok || !res.body) return parse<ChatResponse>(res)

  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += value
    let cut: number
    while ((cut = buffer.indexOf('\n\n')) >= 0) {
      const block = buffer.slice(0, cut)
      buffer = buffer.slice(cut + 2)
      const kind = /^event: (.*)$/m.exec(block)?.[1]
      const data = JSON.parse(/^data: (.*)$/m.exec(block)?.[1] ?? 'null')
      if (kind === 'done') return data as ChatResponse
      if (kind === 'error') throw new ApiError(data.code, data.message)
      if (kind === 'thinking') onEvent({ kind, round: data.round })
      if (kind === 'tool_start') onEvent({ kind, name: data.name, args: data.args })
      if (kind === 'tool_done') onEvent({ kind, step: data as ToolStep })
    }
  }
  throw new ApiError('stream_closed', '서버 연결이 중간에 끊겼어요. 다시 보내 주세요.')
}

export async function chat(projectId: string, message: string): Promise<ChatResponse> {
  return parse<ChatResponse>(
    await fetch(`${BASE}/projects/${projectId}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message }),
    }),
  )
}

const post = (path: string) => fetch(`${BASE}${path}`, { method: 'POST' })

export async function applyPreview(projectId: string): Promise<Project> {
  return parse<Project>(await post(`/projects/${projectId}/preview/apply`))
}

/** 장르 카드를 미리보기로 깐다. 다른 카드를 들어 보던 중이면 그것과 바꾼다 */
export async function tryGenre(
  projectId: string,
  style: string,
  view: { args: Record<string, unknown>; version: number },
  samples: SampleInfo[],
): Promise<{ preview: Project; base_version: number }> {
  return parse(
    await fetch(`${BASE}/projects/${projectId}/genre`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ style, args: view.args, version: view.version, samples }),
    }),
  )
}

export async function cancelPreview(projectId: string): Promise<void> {
  const res = await post(`/projects/${projectId}/preview/cancel`)
  if (!res.ok) await parse(res)
}

export async function listVersions(projectId: string): Promise<VersionInfo[]> {
  return parse<VersionInfo[]>(await fetch(`${BASE}/projects/${projectId}/versions`))
}

export async function restoreVersion(projectId: string, version: number): Promise<Project> {
  return parse<Project>(await post(`/projects/${projectId}/versions/${version}/restore`))
}

/** 트랙 설정 바꾸기 결과. note는 대화에 남길 한 줄 (서버 기록과 같은 문장) */
export interface TrackChange {
  project: Project
  preview: Project | null
  note: string | null
}

/** 화면에서 악기를 바꾼다. 바로 새 버전이 되고, 미리보기가 있으면 미리보기에도 들어간다. */
/** 트랙 지우기 (× 버튼). 바로 새 버전이고 미리보기에서도 빠진다 */
export async function deleteTrack(projectId: string, trackId: string): Promise<TrackChange> {
  return parse(await fetch(`${BASE}/projects/${projectId}/tracks/${trackId}`, { method: 'DELETE' }))
}

export async function setInstrument(
  projectId: string,
  trackId: string,
  program: number,
): Promise<TrackChange> {
  return parse(
    await fetch(`${BASE}/projects/${projectId}/tracks/${trackId}/instrument`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ program }),
    }),
  )
}

/** 멜로디 미디에서 네 마디 멜로디를 읽는다 (서버에 저장하지 않는다). 멜로디가 없는 파일은 null */
export async function readPhrases(files: File[]): Promise<(Phrase | null)[]> {
  const body = new FormData()
  for (const f of files) body.append('files', f)
  return parse(await fetch(`${BASE}/samples/phrases`, { method: 'POST', body }))
}

/** 내 샘플 이름표 (backend app/tools/samples.py SampleInfo). 소리 파일은 보내지 않는다 */
export interface SampleInfo {
  id: string
  name: string
  kind: string
  root: number | null
  length: number
  sustained: boolean
  brightness: number
  drum: string | null
  groove: { bpm: number; beats: number; hits: [number, number, number][] } | null
  phrase?: Phrase | null
}

/** 화면에서 드럼 레인 하나의 소리를 내 샘플로 (null이면 그 레인의 샘플을 빼고 킷 소리로). 바로 새 버전 */
export async function setDrumSample(projectId: string, trackId: string, pitch: number, sample: SampleInfo | null): Promise<TrackChange> {
  return parse(
    await fetch(`${BASE}/projects/${projectId}/tracks/${trackId}/drum-sample`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pitch, sample }),
    }),
  )
}

/** 화면에서 트랙 소리를 내 샘플로 (null이면 샘플을 빼고 원래 악기로). 악기 바꾸기와 같이 바로 새 버전 */
export async function setSample(projectId: string, trackId: string, sample: SampleInfo | null): Promise<TrackChange> {
  return parse(
    await fetch(`${BASE}/projects/${projectId}/tracks/${trackId}/sample`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ sample }),
    }),
  )
}

export interface SamplePick {
  id: string
  name: string
  reason: string
  pitch?: number | null // 드럼 트랙이면 이 샘플을 넣을 레인(음 번호)
}

/** 트랙마다 어울리는 내 샘플 (좋은 순). 드럼 트랙은 쓰인 레인마다 */
export async function recommendSamples(projectId: string, samples: SampleInfo[]): Promise<Record<string, SamplePick[]>> {
  return parse(
    await fetch(`${BASE}/projects/${projectId}/samples/recommend`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ samples }),
    }),
  )
}

/** 화면에서 트랙 볼륨 · 팬을 바꾼다. 악기 바꾸기와 같이 바로 새 버전이 된다. */
export async function setMix(
  projectId: string,
  trackId: string,
  mix: { volume?: number; pan?: number },
): Promise<TrackChange> {
  return parse(
    await fetch(`${BASE}/projects/${projectId}/tracks/${trackId}/mix`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(mix),
    }),
  )
}

/** 피아노롤 직접 편집: 트랙의 음 목록을 통째로 바꾼다. baseVersion이 지금 버전과 다르면 409 */
export async function setNotes(
  projectId: string,
  trackId: string,
  baseVersion: number,
  notes: Note[],
  label: string,
): Promise<TrackChange> {
  return parse(
    await fetch(`${BASE}/projects/${projectId}/tracks/${trackId}/notes`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ base_version: baseVersion, notes, label }),
    }),
  )
}

/** 벨로시티 편집창: 음 순서(index)로 세기를 직접 바꾼다. baseVersion이 지금 버전과 다르면 409 */
export async function setVelocities(
  projectId: string,
  trackId: string,
  baseVersion: number,
  changes: { index: number; velocity: number }[],
): Promise<TrackChange> {
  return parse(
    await fetch(`${BASE}/projects/${projectId}/tracks/${trackId}/velocities`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ base_version: baseVersion, changes }),
    }),
  )
}

/** 드럼 레인 하나의 소리 고르기 (sound = 소리 id 또는 "default") */
export async function setDrumSound(projectId: string, trackId: string, pitch: number, sound: string): Promise<TrackChange> {
  return parse(
    await fetch(`${BASE}/projects/${projectId}/tracks/${trackId}/drum-sound`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pitch, sound }),
    }),
  )
}

/** 드럼 소리(레인)별 크기: 그 소리 음들의 세기에 scale을 곱한다 (MIDI에 그대로 남음) */
export async function setLane(projectId: string, trackId: string, pitch: number, scale: number): Promise<TrackChange> {
  return parse(
    await fetch(`${BASE}/projects/${projectId}/tracks/${trackId}/lane`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ pitch, scale }),
    }),
  )
}

export async function undo(projectId: string): Promise<Project> {
  return parse<Project>(await post(`/projects/${projectId}/undo`))
}

/** 저장된 프로젝트 다시 열기: 현재 버전 · 미리보기 · 대화 기록 */
export async function getSession(projectId: string): Promise<SessionData> {
  return parse<SessionData>(await fetch(`${BASE}/projects/${projectId}/session`))
}

/** 화성 분석 (조성 · 코드 · 로마숫자 · 기능). preview=true면 적용 전 미리보기를 분석한다 */
export async function getHarmony(projectId: string, preview = false): Promise<Harmony> {
  return parse<Harmony>(await fetch(`${BASE}/projects/${projectId}/harmony${preview ? '?preview=true' : ''}`))
}

/** 최근 프로젝트 (처음 화면의 이어서 하기) */
export async function recentProjects(): Promise<RecentProject[]> {
  return parse<RecentProject[]>(await fetch(`${BASE}/projects`))
}

/** 전체 곡 .mid (trackId를 주면 그 트랙 하나만) */
export function downloadMidi(projectId: string, trackId?: string): Promise<void> {
  return download(trackId ? `${exportUrl(projectId)}?track=${encodeURIComponent(trackId)}` : exportUrl(projectId))
}

/** 트랙마다 .mid 하나씩 + 전체 곡 .mid를 묶은 .zip */
export function downloadTracksZip(projectId: string): Promise<void> {
  return download(`${exportUrl(projectId)}/tracks`)
}

/** 브라우저가 만든 파일(Blob)을 이 이름으로 저장 */
export function saveBlob(blob: Blob, name: string) {
  const blobUrl = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = blobUrl
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(blobUrl), 1000)
}

/** 서버(ffmpeg)에서 바꿀 수 있는 음원 형식. 없으면 [] (WAV만) */
export async function audioFormats(): Promise<string[]> {
  return (await parse<{ formats: string[] }>(await fetch(`${BASE}/audio/formats`))).formats
}

/** WAV → MP3 · FLAC · OGG · M4A · MP4 (서버 ffmpeg) */
export async function convertAudio(wav: Blob, format: string, name: string): Promise<Blob> {
  const res = await fetch(`${BASE}/audio/convert?format=${format}&name=${encodeURIComponent(name)}`, {
    method: 'POST',
    headers: { 'Content-Type': 'audio/wav' },
    body: wav,
  })
  if (!res.ok) await parse(res)
  return res.blob()
}

/** 파일 내려받기. 서버 오류면 오류 문구가 .txt로 저장되지 않게 먼저 확인하고 ApiError를 던진다 */
async function download(url: string): Promise<void> {
  const res = await fetch(url)
  if (!res.ok) {
    await parse(res) // 서버가 보낸 오류 문구로 ApiError
    return
  }
  // 파일 이름은 Content-Disposition의 filename*=UTF-8''… 에서
  const header = res.headers.get('Content-Disposition') ?? ''
  const match = /filename\*=UTF-8''([^;]+)/i.exec(header)
  saveBlob(await res.blob(), match ? decodeURIComponent(match[1]) : 'project.mid')
}

export function exportUrl(projectId: string): string {
  return `${BASE}/projects/${projectId}/export`
}
