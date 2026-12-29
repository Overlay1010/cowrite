import * as Tone from 'tone'
import type { Project, Track } from '../api/types'
import { gmProgramOf } from './catalog'
import { sampleMeta } from '../samples/library'
import { currentSet } from './soundset'

/**
 * 트랙 믹싱 (재생 · 음원 내보내기가 같이 쓴다). 패드: 마스터에 볼륨 · 리미터뿐이라 패드가 가운데에서 마른 채로 나오고
 * 맨 아래 음(G2쯤)이 베이스와 겹쳤다 — "스트링같은 패드도 너무 구려 그게 믹싱을 안해서 그런지몰라도" (2026-12-22).
 * 흔히 쓰는 출발 값으로: 낮은 소리 깎기 → 좌우로 넓히기 → 잔향 → 킥마다 살짝 눌리기. 들어 보고 값을 고친다.
 */
const LOW_CUT_HZ = 200
const REVERB = { decay: 2.5, wet: 0.25 }
const WIDEN = { frequency: 0.5, delayTime: 6, depth: 0.4, spread: 180, wet: 0.5 }
const DUCK_DB = -4 // 킥이 칠 때 줄이는 양
const DUCK_BACK = 0.15 // 초. 다시 돌아오는 시간
// 처리 전과 같은 크기로: 넓히기 · 잔향이 더해 [듣기71] 패드가 2.2dB 커졌다 (두 채널 팬의 +3dB는 이제 마스터에서 뺀다).
// shortcut: [듣기71] 패드 하나로 잰 값, 패드 샘플이 바뀌면 다시 잰다
const PAD_MAKEUP_DB = -2.2
const KICKS = new Set([35, 36])
/**
 * 록 기타: 깨끗한 일렉 기타 녹음을 앰프처럼 — 밀어 넣어 찌그러뜨리고 스피커 통처럼 높은 소리를 깎는다. GM 번호 → 미는 양과 되돌리는 양(dB).
 * 록 곡에 기타가 없어(피아노 · 스트링) "록은 록같진않고" (2026-12-23)
 */
const AMPS: Record<number, { drive: number; makeup: number }> = { 29: { drive: 30, makeup: -27 }, 30: { drive: 36, makeup: -29.5 } }

/**
 * 방 울림: 패드 말고는 모두 마른 채 가운데에서 나와 악기가 따로 놀았다. 모든 트랙을 한 잔향에 조금씩 보내 같은 방에서 치는 것처럼.
 * 베이스 · 킥은 흐려지지 않게 보내지 않는다 (드럼 트랙 하나에 킥이 섞여 있어도 잔향 앞에서 낮은 소리를 깎는다). 2026-12-25
 */
const ROOM = { decay: 1.8, preDelay: 0.02, wet: 1 }
const ROOM_LOW_CUT_HZ = 300
const SEND_DB = { drums: -9, others: -5 }

/** 켜고 끄기 (들어 보기 가 · 나 비교용) */
let enabled = true
export const setMixEnabled = (on: boolean) => {
  enabled = on
}

export interface TrackFx {
  input: Tone.ToneAudioNode
  ready: Promise<void>
  /** 이 트랙을 눌러야 할 박 (킥) */
  duckAt: number[]
  duck(time: number): void
  dispose(): void
}

const isPad = (track: Track) => {
  if (track.is_drum || track.audio) return false
  const mine = track.sample ? sampleMeta(track.sample.id) : undefined
  if (mine && mine.root !== null) return mine.kind === 'pad'
  const program = gmProgramOf(track)
  return (program >= 48 && program <= 55) || (program >= 88 && program <= 95) // 앙상블 · 합창 · 신스 패드
}

const isBass = (track: Track) => {
  const mine = track.sample ? sampleMeta(track.sample.id) : undefined
  if (mine && mine.root !== null) return mine.kind === 'bass'
  const program = gmProgramOf(track)
  return program >= 32 && program <= 39
}

/** 트랙을 두 채널 그대로 받는 팬. Tone.Panner는 한 채널로 합쳐 받아서 좌우로 녹음된 피아노 · 벨 · 건반이 다 가운데로 모였다 */
export function createPanner(pan: number): Tone.Panner {
  const panner = new Tone.Panner(pan)
  if (enabled) panner.channelCount = 2
  return panner
}

export interface Room {
  ready: Promise<void>
  /** 트랙의 마지막 소리(볼륨 · 음소거 뒤)를 방에 보낸다. 안 보내는 트랙이면 null */
  send(track: Track, from: Tone.ToneAudioNode): Tone.Volume | null
}

/** 모든 트랙이 같이 쓰는 방 (마스터마다 하나) */
export function createRoom(master: Tone.ToneAudioNode): Room {
  const low = new Tone.Filter({ frequency: ROOM_LOW_CUT_HZ, type: 'highpass', rolloff: -12 })
  const reverb = new Tone.Reverb(ROOM)
  low.chain(reverb, master)
  return {
    ready: reverb.ready,
    send(track, from) {
      // 오디오 루프는 이미 믹싱된 소리, 패드는 제 잔향이 있다
      if (!enabled || track.audio || isPad(track) || (!track.is_drum && isBass(track))) return null
      const send = new Tone.Volume(track.is_drum ? SEND_DB.drums : SEND_DB.others).connect(low)
      from.connect(send)
      return send
    },
  }
}

/**
 * 거친 808: 신스 베이스 2(39번) 트랙의 베이스 샘플을 밀어 넣어 찌그러뜨린다. 깨끗한 808은 배음이 없어 순하게 들렸다
 * — "드릴은 좀더 어둡고 공격적인 음악이야" (2026-12-29). 되돌리는 양은 처리 전과 같은 크기가 되게 음원으로 재서 맞춘 값
 */
const DRIVEN_BASS = { program: 39, drive: 20, makeup: -21 }

function bassFx(out: Tone.ToneAudioNode): TrackFx {
  const push = new Tone.Volume(DRIVEN_BASS.drive)
  const clip = new Tone.WaveShaper((x) => Math.tanh(x * 3), 4096)
  clip.oversample = '4x'
  const top = new Tone.Filter({ frequency: 3000, type: 'lowpass', rolloff: -12 })
  const back = new Tone.Volume(DRIVEN_BASS.makeup).connect(out)
  push.chain(clip, top, back)
  return {
    input: push,
    ready: Promise.resolve(),
    duckAt: [],
    duck() {},
    dispose() {
      for (const n of [push, clip, top, back]) n.dispose()
    },
  }
}

/**
 * 드릴의 가락 · 화음: 높은 소리를 깎아 묻고 좌우로 넓힌다. 사람이 만든 드릴 가락 음원 26개는 2kHz 위가 -26dB, 옆 소리가 가운데보다 4.3dB 작은데
 * 앱은 -19dB · 9.8dB로 날카롭고 가운데에 뭉쳐 있었다 — "너무 드럼빼고 다 너무 촌스러워 악기 소리가" (2026-12-29)
 */
const DUSK = { cut: 1200, widen: { ...WIDEN, wet: 0.6 }, makeup: -1.5 }
const GM_EFFECTS = 120 // 총소리 …

const isDusk = (track: Track, project: Project) =>
  project.band?.style === 'drill' && !track.is_drum && !track.audio && track.program < GM_EFFECTS && !isBass(track) && Object.values(project.band.tracks).includes(track.id)

function duskFx(out: Tone.ToneAudioNode): TrackFx {
  const top = new Tone.Filter({ frequency: DUSK.cut, type: 'lowpass', rolloff: -12 })
  const widen = new Tone.Chorus(DUSK.widen).start()
  const back = new Tone.Volume(DUSK.makeup).connect(out)
  top.chain(widen, back)
  return {
    input: top,
    ready: Promise.resolve(),
    duckAt: [],
    duck() {},
    dispose() {
      for (const n of [top, widen, back]) n.dispose()
    },
  }
}

/**
 * 앱이 지은 메인 루프: 원샷 하나를 마른 채 치니 날카롭고 음 사이가 뚝 끊겼다 — "케이팝빼고는 멜로디악기가 너무 촌스러운데" ([듣기129], 2026-12-29).
 * 높은 소리를 깎고 좌우로 넓힌 뒤 점8분 메아리로 빈 곳을 잇는다. 사람이 만든 멜로디 음원(샘플팩 127곡)의 가운데값: 2kHz 위 트랩 -25 · R&B -43dB, 옆 소리 -4dB
 */
const TUNE_CUT: Record<string, number> = { trap: 2200, rnb: 1100, kpop: 2200, pop: 2000, house: 1800, reggaeton: 1800, afrobeats: 1800, rage: 2600, plugg: 2000, jersey: 2400 } // 레이지는 밝은 리드가 얼굴
const TUNE = { widen: { ...WIDEN, wet: 0.5 }, echo: { feedback: 0.3, wet: 0.22 }, makeup: 1 } // 되돌리는 양은 세 곡에서 처리 전과 비교한 평균

const isTune = (track: Track, project: Project) =>
  !!track.sample && !!TUNE_CUT[project.band?.style ?? ''] && track.name.startsWith('Main Loop')

function tuneFx(project: Project, out: Tone.ToneAudioNode): TrackFx {
  const top = new Tone.Filter({ frequency: TUNE_CUT[project.band!.style], type: 'lowpass', rolloff: -12 })
  const widen = new Tone.Chorus(TUNE.widen).start()
  const echo = new Tone.PingPongDelay({ delayTime: (60 / project.tempo) * 0.75, maxDelay: 3, ...TUNE.echo })
  const back = new Tone.Volume(TUNE.makeup).connect(out)
  top.chain(widen, echo, back)
  return {
    input: top,
    ready: Promise.resolve(),
    duckAt: [],
    duck() {},
    dispose() {
      for (const n of [top, widen, echo, back]) n.dispose()
    },
  }
}

/** 앰프 없이 녹음된 기타일 때만 (다른 소리 세트의 29 · 30번은 이미 찌그러진 녹음) */
const ampOf = (track: Track) => (track.is_drum || track.audio || track.sample || currentSet().id !== 'hq' ? undefined : AMPS[gmProgramOf(track)])

function ampFx({ drive, makeup }: { drive: number; makeup: number }, out: Tone.ToneAudioNode): TrackFx {
  const low = new Tone.Filter({ frequency: 90, type: 'highpass', rolloff: -12 })
  const push = new Tone.Volume(drive)
  const clip = new Tone.WaveShaper((x) => Math.tanh(x * 3), 4096)
  clip.oversample = '4x'
  const mids = new Tone.Filter({ frequency: 1800, type: 'peaking', Q: 0.8, gain: 4 })
  const cab = new Tone.Filter({ frequency: 4500, type: 'lowpass', rolloff: -24 })
  const back = new Tone.Volume(makeup).connect(out)
  low.chain(push, clip, mids, cab, back)
  return {
    input: low,
    ready: Promise.resolve(),
    duckAt: [],
    duck() {},
    dispose() {
      for (const n of [low, push, clip, mids, cab, back]) n.dispose()
    },
  }
}

/** 트랙 소리가 지나갈 처리. 처리할 것이 없으면 null (그대로 페이더로) */
export function trackFx(track: Track, project: Project, out: Tone.ToneAudioNode): TrackFx | null {
  const amp = ampOf(track)
  if (amp) return ampFx(amp, out)
  if (track.sample && track.program === DRIVEN_BASS.program && isBass(track)) return bassFx(out)
  if (enabled && isDusk(track, project)) {
    const dusk = duskFx(out)
    const pad = isPad(track) ? padFx(project, dusk.input) : null // 패드는 제 처리(낮은 소리 깎기 · 잔향 · 킥에 눌리기)를 먼저 지난다
    return pad ? { ...pad, dispose: () => (pad.dispose(), dusk.dispose()) } : dusk
  }
  if (enabled && isTune(track, project)) return tuneFx(project, out)
  return enabled && isPad(track) ? padFx(project, out) : null
}

function padFx(project: Project, out: Tone.ToneAudioNode): TrackFx {
  const low = new Tone.Filter({ frequency: LOW_CUT_HZ, type: 'highpass', rolloff: -12 })
  const widen = new Tone.Chorus(WIDEN).start()
  const reverb = new Tone.Reverb(REVERB)
  const duck = new Tone.Gain(1)
  const makeup = new Tone.Volume(PAD_MAKEUP_DB).connect(out)
  low.chain(widen, reverb, duck, makeup)
  const dip = Tone.dbToGain(DUCK_DB)
  const kicks = project.tracks.filter((t) => t.is_drum).flatMap((t) => t.notes.filter((n) => KICKS.has(n.pitch)).map((n) => n.start))
  return {
    input: low,
    ready: reverb.ready,
    duckAt: [...new Set(kicks)].sort((a, b) => a - b),
    duck(time) {
      duck.gain.setValueAtTime(1, time)
      duck.gain.linearRampToValueAtTime(dip, time + 0.01)
      duck.gain.linearRampToValueAtTime(1, time + DUCK_BACK)
    },
    dispose() {
      for (const n of [low, widen, reverb, duck, makeup]) n.dispose()
    },
  }
}
