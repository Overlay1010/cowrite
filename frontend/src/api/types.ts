// 백엔드 app/models/project.py 와 같은 모양을 유지한다.

export interface Note {
  pitch: number // MIDI 음 번호 (60 = C4)
  start: number // 시작 박
  duration: number // 길이(박)
  velocity: number
}

export interface Track {
  id: string
  name: string
  program: number
  /** 사용자가 악기를 직접 골랐음 (0이어도 트랙 이름으로 짐작하지 않음) */
  program_set: boolean
  is_drum: boolean
  volume: number // 트랙 볼륨 0~127 (MIDI CC7, 기본 100)
  pan: number // 좌우 -64(왼쪽) ~ 63(오른쪽), 0 가운데
  /** 드럼만: 레인(음 번호)별로 킷 대신 고른 소리 id. 이 앱에만 저장 (MIDI에는 없음) */
  drum_sounds: Record<string, string>
  /** 드럼만: 레인(음 번호)별로 쓰는 내 샘플. 이 브라우저에 없으면 킷 소리 */
  drum_samples?: Record<string, SampleRef>
  /** 오디오 트랙: 음표 대신 루프 파일을 그대로 (MIDI에는 안 담김) */
  audio?: AudioClip | null
  /** 멜로디 트랙만: 악기 대신 쓰는 내 샘플 (소리 파일은 이 브라우저에만, samples/library.ts). 없으면 program 악기 */
  sample?: SampleRef | null
  notes: Note[]
}

/** 오디오 트랙의 루프 (백엔드 app/models/project.py AudioClip) */
export interface AudioClip {
  sample: SampleRef
  bpm: number // 루프의 원래 템포
  beats: number // 루프 한 번의 길이 (그 템포의 박)
  start: number // 곡에서 시작 박
  end: number // 곡에서 끝 박
}

export interface SampleRef {
  id: string
  name: string
  leveled?: boolean // 들리는 크기로 맞춰 재생 (없으면 예전 크기)
}

export interface Project {
  id: string
  version: number
  name: string
  tempo: number
  time_signature: [number, number]
  tracks: Track[]
  warnings: string[]
  band?: { style: string; tracks: Record<string, string> } | null // 앱이 깐 밴드 (백엔드 BandPlan)
}

// 백엔드 app/agent/loop.py · app/api/chat.py

export interface ToolStep {
  name: string
  args: Record<string, unknown>
  ok: boolean
  summary: string // 도구 결과 요약 또는 오류 메시지
  changed_notes: number
  changed_settings: boolean // 템포처럼 음표 말고 곡 설정이 바뀜
  view?: { reharm?: ReharmView; arrange?: ArrangeView; genres?: GenreView } | null // 화면에만 보내는 도구 결과
}

// 백엔드 app/tools/arrange.py arrange의 view: 계획표 · 실행 결과 · 점검

export interface ArrangePart {
  role: 'drums' | 'bass' | 'pad' | 'keys' | 'arp'
  bars: string // "전체" · "5~16마디"
  ok: boolean
  summary: string // 생성기 결과 또는 못 깐 이유
  tracks?: string[] // 만든 트랙 이름
  auto?: boolean // 계획에 없었는데 점검 뒤 코드가 더한 파트 ("더 꽉 차게" 구간이 안 찼을 때)
}

export interface ArrangeView {
  style: string | null
  progression: string[] | null
  parts: ArrangePart[] // 실행한 순서대로
  lift: { bars: [number, number]; energy: 'higher' | 'lower' }[]
  problems: string[] // 점검에서 걸린 것 (비면 깨끗)
  kick_lock: number | null // 베이스가 킥과 같이 친 비율
  rub_beats: number // 문제 기준 아래로 짧게 스치는 반음 부딪힘 (박, 없으면 0)
  fixes: string[] // 점검에 걸려 코드가 고친 것 (다시 깔기 · 부딪히는 음 빼기)
}

// 백엔드 app/tools/genres.py offer의 view: 장르를 말하지 않았을 때 고를 셋

export interface GenreView {
  version: number // 카드를 만든 버전 (곡이 바뀌면 못 쓴다)
  args: Record<string, unknown> // 카드를 깔 때 그대로 돌려보내는 편곡 인자
  options: { style: string; title: string; sounds: string }[]
  more: { style: string; title: string }[] // 나머지 장르 (어울리는 순서)
}

// 백엔드 app/tools/harmony.py suggest_reharmonization의 view

export interface ReharmSuggestion {
  style: '가볍게' | '재지하게' | '색다르게'
  feel: string // 이 제안의 느낌 한 줄
  chords: ChordSpan[] // 곡 전체 (범위 밖은 원래 코드 그대로)
  changes: string[] // "3마디 F → Dm9 (같은 기능)"
  rubs: string[] // 약박에서 살짝 부딪히는 멜로디 음
}

export interface ReharmView {
  base: ChordSpan[] // 제안을 계산한 지금 코드
  suggestions: ReharmSuggestion[]
  bars: [number, number] | null // 제안한 마디 범위 (곡 전체면 null) — "이걸로 바꾸기"가 같은 범위로 바꾼다
}

export interface ChatResponse {
  reply: string
  steps: ToolStep[]
  preview: Project | null // 적용 전 미리보기 (이번 명령까지 쌓인 것)
  base_version: number
  model: string
  llm_calls: number
  input_tokens: number
  output_tokens: number
}

// 백엔드 app/api/projects.py VersionOut
export interface VersionInfo {
  version: number
  label: string // 무엇을 바꿨는지 한 줄
  current: boolean
  created_at: string // ISO 시각 (예전 기록은 빈 문자열)
}

// 백엔드 app/api/chat.py SessionOut · app/agent/session.py 화면 기록

export interface LogEntry {
  role: 'user' | 'agent' | 'note'
  text: string
  selection?: string // 사용자 메시지와 함께 보낸 고른 부분 설명
  steps?: ToolStep[]
  meta?: string
  made_preview?: boolean
}

export interface SessionData {
  project: Project
  preview: Project | null
  base_version: number | null
  log: LogEntry[]
}

// 백엔드 app/api/projects.py RecentOut
export interface RecentProject {
  id: string
  name: string
  version: number
  updated_at: string // ISO 시각, 메모리 저장소면 빈 문자열
}

// 백엔드 app/api/chat.py HarmonyOut (화성 분석)

/** T 토닉 · S 서브도미넌트 · D 도미넌트 · 부속(부속 딸림화음) · 차용(다른 조에서 빌린 화음) · ''(N.C.) */
export type ChordFunction = 'T' | 'S' | 'D' | '부속' | '차용' | ''

export interface ChordSpan {
  start: number // 박
  end: number
  name: string // "Fmaj9", "C/E", "N.C."
  roman: string // "IVmaj7", "V7/ii"
  function: ChordFunction
}

export interface Harmony {
  key: {
    name: string // "C major" / "A minor"
    tonic: number // 0 = C
    mode: 'major' | 'minor'
    confidence: number // 1등과 2등 점수 차 (클수록 확실)
    alternatives: string[] // 다음 후보
  } | null // 음이 없거나 드럼뿐이면 null
  chords: ChordSpan[]
}
