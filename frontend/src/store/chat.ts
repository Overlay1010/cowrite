import { create } from 'zustand'
import { chatStream } from '../api/client'
import type { LogEntry, ToolStep } from '../api/types'
import { changedTrackIds } from '../diff'
import { selectionLabel } from '../selection'
import { useProject } from './project'
import { freshSampleInfos, loopsStale } from '../samples/library'

export type LiveStep = ToolStep & { running?: boolean }

export interface ChatMessage {
  id: number
  role: 'user' | 'agent' | 'error' | 'note'
  text: string
  steps?: LiveStep[]
  /** 에이전트가 아직 일하는 중 (진행 상황을 실시간으로 채우는 메시지) */
  live?: boolean
  /** 지금 하는 일 한 줄 ("생각하는 중…", "세기 조절 중…") */
  status?: string
  /** 모델 · LLM 호출 수 · 걸린 시간 (평가 때 참고) */
  meta?: string
  madePreview?: boolean
  /** 사용자 메시지와 함께 보낸 고른 부분 ("Rhodes · 5~6마디") */
  selection?: string
  /** 'note'에 되돌리기 버튼을 붙일지 */
  canUndo?: boolean
}

interface ChatState {
  messages: ChatMessage[]
  sending: boolean
  /** withSelection=false: 화면에서 고른 부분을 싣지 않는다 (리하모니 카드처럼 범위를 말에 담아 보낼 때) */
  send: (text: string, withSelection?: boolean) => Promise<void>
  /** 적용 · 취소 · 되돌리기 같은 일을 대화에 한 줄로 남긴다 */
  note: (text: string, canUndo?: boolean) => void
}

let nextId = 1

// 도구 이름을 사람 말로 (진행 상황 · 실행한 도구 목록에 보여 줌)
const TOOL_LABELS: Record<string, string> = {
  transpose: '조옮김',
  shift_octave: '옥타브 이동',
  quantize: '박자 정리',
  adjust_velocity: '세기 조절',
  swing: '스윙 넣기',
  set_tempo: '템포 바꾸기',
  set_instrument: '악기 · 드럼 킷 바꾸기',
  delete_notes: '음 지우기',
  set_length: '음 길이 바꾸기',
  copy_bars: '마디 복사',
  humanize: '사람 느낌 넣기',
  velocity_ramp: '점점 세기 바꾸기',
  set_mix: '볼륨 · 팬 바꾸기',
  duplicate_track: '트랙 복제',
  set_drum_sound: '드럼 소리 바꾸기',
  vary_hats: '하이햇 손보기',
  get_project_info: '트랙 확인',
  analyze_harmony: '화성 분석',
  suggest_reharmonization: '리하모니 제안',
  apply_chords: '제안대로 코드 바꾸기',
  suggest_chords: '어울리는 코드 찾기',
  choose_chords: '코드 정하기',
  generate_chords: '코드 깔기',
  generate_bassline: '베이스 만들기',
  generate_melody: '멜로디 만들기',
  add_sections: '곡 구간 잇기',
  shape_sections: '이은 구간 다듬기',
  read_rhythm: '구간 리듬 읽기',
  play_sections: '구간마다 연주 짜기',
  list_sounds: '악기 후보 보기',
  set_sounds: '악기 고르기',
  restyle_melody: '멜로디 리듬 바꾸기',
  generate_drums: '드럼 만들기',
  arrange: '편곡 한 번에',
  use_sample: '내 샘플로 바꾸기',
  groove_from_loop: '루프 리듬 옮기기',
  add_loop: '루프 깔기',
  add_track: '트랙 추가',
  delete_track: '트랙 지우기',
  suggest_instruments: '악기 추천',
  start_over: '미리보기 버리고 다시 시작',
}
export const toolLabel = (name: string) => TOOL_LABELS[name] ?? name

export const useChat = create<ChatState>((set, get) => ({
  messages: [],
  sending: false,

  note: (text, canUndo = false) =>
    set({ messages: [...get().messages.map((m) => ({ ...m, canUndo: false })), { id: nextId++, role: 'note', text, canUndo }] }),

  send: async (raw, withSelection = true) => {
    const text = raw.trim()
    const { project, selection } = useProject.getState()
    if (!text || !project || get().sending) return
    const picked = withSelection && selection ? { ...selection, label: selectionLabel(project, selection) } : null

    const add = (m: Omit<ChatMessage, 'id'>) => set({ messages: [...get().messages, { id: nextId++, ...m }] })
    add({ role: 'user', text, selection: picked?.label })
    // 진행 상황을 채워 갈 에이전트 메시지
    const liveId = nextId++
    set({ sending: true, messages: [...get().messages, { id: liveId, role: 'agent', text: '', steps: [], live: true, status: '생각하는 중…' }] })
    const update = (fn: (m: ChatMessage) => ChatMessage) =>
      set({ messages: get().messages.map((m) => (m.id === liveId ? fn(m) : m)) })
    const trackName = (id: string) => project.tracks.find((t) => t.id === id)?.name ?? id
    const startedAt = performance.now()
    try {
      const sent = picked && { track_ids: picked.trackIds, beats: picked.beats, pitches: picked.pitches, label: picked.label }
      if (loopsStale()) update((m) => ({ ...m, status: '내 루프를 새 방식으로 다시 읽는 중…' }))
      const samples = await freshSampleInfos()
      const r = await chatStream(project.id, text, (e) => {
        if (e.kind === 'thinking') {
          update((m) => ({ ...m, status: e.round === 1 ? '생각하는 중…' : '결과를 보고 다음 할 일을 정하는 중…' }))
        } else if (e.kind === 'tool_start') {
          const ids = Array.isArray(e.args.track_ids) ? (e.args.track_ids as string[]).map(trackName).join(', ') : ''
          const label = toolLabel(e.name)
          const running: LiveStep = { name: e.name, args: e.args, ok: true, summary: `${label} 중…${ids ? ` (${ids})` : ''}`, changed_notes: 0, changed_settings: false, running: true }
          update((m) => ({ ...m, status: `${label} 중…`, steps: [...(m.steps ?? []), running] }))
        } else {
          update((m) => {
            const steps = [...(m.steps ?? [])]
            const i = steps.findIndex((s) => s.running)
            if (i >= 0) steps[i] = e.step
            else steps.push(e.step)
            return { ...m, steps }
          })
        }
      }, sent, samples)
      const secs = ((performance.now() - startedAt) / 1000).toFixed(1)
      update(() => ({
        id: liveId,
        role: 'agent',
        text: r.reply,
        steps: r.steps,
        meta: `${r.model} · LLM ${r.llm_calls}회 · ${secs}초`,
        madePreview: r.steps.some((s) => s.ok && (s.changed_notes > 0 || s.changed_settings)),
      }))
      const store = useProject.getState()
      store.setPreview(r.preview, r.base_version)
      // 지금 보고 있는 트랙이 안 바뀌었으면 바뀐 트랙으로 옮겨서 바로 보이게
      const changed = changedTrackIds(store.project!, r.preview)
      if (changed.size && !changed.has(store.selectedTrackId ?? '')) store.selectTrack([...changed][0])
    } catch (e) {
      // 진행 중이던 메시지는 지우고 오류로 바꾼다
      set({ messages: get().messages.filter((m) => m.id !== liveId) })
      add({ role: 'error', text: e instanceof Error ? e.message : String(e) })
    } finally {
      set({ sending: false })
    }
  },
}))

// 새 파일을 열면 대화를 비운다 (백엔드도 프로젝트마다 대화가 따로다).
useProject.subscribe((state, prev) => {
  if (state.project?.id !== prev.project?.id) useChat.setState({ messages: [], sending: false })
})

/** 저장된 프로젝트를 열고 대화 기록까지 다시 그린다 (새로고침 · 이어서 하기) */
export async function reopen(projectId: string): Promise<boolean> {
  const log = await useProject.getState().open(projectId)
  if (log === null) {
    history.replaceState(null, '', location.pathname)
    return false
  }
  // 프로젝트가 바뀌면 위 구독이 대화를 비우므로, 그 뒤에 채운다
  useChat.setState({ messages: log.map(fromLog) })
  return true
}

const fromLog = (e: LogEntry): ChatMessage => ({
  id: nextId++,
  role: e.role,
  text: e.text,
  selection: e.selection,
  steps: e.steps,
  meta: e.meta,
  madePreview: e.made_preview,
})
