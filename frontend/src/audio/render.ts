import * as Tone from 'tone'
import type { Project, Track } from '../api/types'
import { createVoice, playEvents } from './instruments'
import { useSamples } from '../samples/library'
import { createMaster, once } from './master'
import { createPanner, createRoom, trackFx } from './mix'

// 음원 내보내기: 재생과 같은 악기 · 볼륨 · 팬 · 효과로 곡을 오프라인(실시간보다 빠르게)으로 녹음한다.
// 결과는 WAV. 다른 형식(MP3 등)은 이 WAV를 서버에서 ffmpeg로 바꾼다 (api/client.ts convertAudio).

const SAMPLE_RATE = 44100
const TAIL_SECONDS = 2.5 // 마지막 음 뒤 울림(잔향 · 릴리스)까지

const faderDb = (volume: number) => (volume <= 0 ? -Infinity : 40 * Math.log10(volume / 100))

const TRIES = 3 // 악기 소리를 다시 불러오는 횟수 (늦게 온 파일은 브라우저가 갖고 있어 다음 번엔 바로 열린다)

/** silenced: 음소거 · 솔로로 안 들리는 트랙 (들리는 그대로 내보낸다) */
export async function renderMix(project: Project, silenced: Record<string, boolean> = {}): Promise<AudioBuffer> {
  const bpb = (project.time_signature[0] * 4) / project.time_signature[1]
  const tracks = project.tracks.filter((t) => !silenced[t.id] && playEvents(t, bpb).length)
  if (!tracks.length) throw new Error('들리는 트랙이 없어요. 음소거 · 솔로를 확인해 주세요.')
  const endBeats = Math.max(...tracks.flatMap((t) => playEvents(t, bpb).map((n) => n.start + n.duration)))
  const seconds = (endBeats * 60) / project.tempo + TAIL_SECONDS
  await useSamples.getState().load()

  // 악기 녹음을 못 불러오면 합성음으로 대신 나는데, 재생과 달리 아무 말 없이 그대로 내보냈다 — 재즈 베이스가 합성음으로 바뀌어
  // 5dB 커지고 찢어졌다 ([듣기82]). 다시 불러오고, 그래도 안 되면 틀린 소리로 내보내지 않는다
  let missing: string[] = []
  for (let i = 0; i < TRIES; i++) {
    missing = []
    const buffer = await renderOnce(project, tracks, seconds, bpb, missing)
    if (!missing.length) return buffer
  }
  throw new Error(`악기 소리를 불러오지 못했어요: ${missing.join(' · ')}. 인터넷 연결을 확인하고 다시 해 주세요.`)
}

/** 한 번 녹음한다. 악기를 못 불러온 트랙 이름을 missing에 담고, 있으면 소리 없이 끝낸다 */
async function renderOnce(project: Project, tracks: Track[], seconds: number, bpb: number, missing: string[]): Promise<AudioBuffer> {
  const rendered = await Tone.Offline(async ({ transport }) => {
    transport.bpm.value = project.tempo
    transport.timeSignature = [project.time_signature[0], project.time_signature[1]]
    const ticks = (beats: number) => `${Math.round(beats * transport.PPQ)}i`
    const master = createMaster()
    const room = createRoom(master)
    const voices = tracks.map((track) => {
      const voice = createVoice(track, project.tempo)
      const panner = createPanner(Math.max(-1, Math.min(1, track.pan / 64))).connect(master)
      const fader = new Tone.Volume(faderDb(track.volume)).connect(panner)
      const fx = trackFx(track, project, fader)
      room.send(track, panner)
      voice.output.connect(fx?.input ?? fader)
      for (const n of playEvents(track, bpb)) {
        transport.schedule(once((time) => voice.play(n.pitch, ticks(n.duration), time, n.velocity, n.start)), ticks(n.start))
      }
      for (const beat of fx?.duckAt ?? []) transport.schedule(once((time) => fx!.duck(time)), ticks(beat))
      return { track, voice, ready: [voice.ready, fx?.ready] }
    })
    // 샘플 · 잔향을 다 불러온 뒤 시작 (Offline은 이 함수가 끝날 때까지 기다린다)
    await Promise.all([room.ready, ...voices.flatMap((v) => v.ready)])
    missing.push(...voices.filter((v) => v.voice.fallback).map((v) => v.track.name))
    if (!missing.length) transport.start(0) // 여기서 던지면 Tone이 오프라인 공간에 갇힌다
  }, seconds, 2, SAMPLE_RATE)

  const buffer = rendered.get()
  if (!buffer) throw new Error('음원을 만들지 못했어요.')
  return buffer
}

/** AudioBuffer → 16비트 PCM WAV */
export function toWav(buffer: AudioBuffer): Blob {
  const channels = buffer.numberOfChannels
  const frames = buffer.length
  const dataBytes = frames * channels * 2
  const view = new DataView(new ArrayBuffer(44 + dataBytes))
  const text = (at: number, s: string) => [...s].forEach((c, i) => view.setUint8(at + i, c.charCodeAt(0)))
  text(0, 'RIFF')
  view.setUint32(4, 36 + dataBytes, true)
  text(8, 'WAVE')
  text(12, 'fmt ')
  view.setUint32(16, 16, true) // fmt 크기
  view.setUint16(20, 1, true) // PCM
  view.setUint16(22, channels, true)
  view.setUint32(24, buffer.sampleRate, true)
  view.setUint32(28, buffer.sampleRate * channels * 2, true)
  view.setUint16(32, channels * 2, true)
  view.setUint16(34, 16, true)
  text(36, 'data')
  view.setUint32(40, dataBytes, true)
  const data = Array.from({ length: channels }, (_, c) => buffer.getChannelData(c))
  let at = 44
  for (let i = 0; i < frames; i++) {
    for (let c = 0; c < channels; c++) {
      const s = Math.max(-1, Math.min(1, data[c][i])) // 넘치는 소리는 자른다
      view.setInt16(at, s < 0 ? s * 0x8000 : s * 0x7fff, true)
      at += 2
    }
  }
  return new Blob([view], { type: 'audio/wav' })
}

/** 가장 큰 소리 (0~1). 1에 닿으면 소리가 깨졌을 수 있다 */
export function peakOf(buffer: AudioBuffer): number {
  let peak = 0
  for (let c = 0; c < buffer.numberOfChannels; c++) {
    const d = buffer.getChannelData(c)
    for (let i = 0; i < d.length; i++) peak = Math.max(peak, Math.abs(d[i]))
  }
  return peak
}
