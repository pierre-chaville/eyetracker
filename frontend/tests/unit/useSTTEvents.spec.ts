// @vitest-environment jsdom
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'

import { useSTTEvents } from '../../src/composables/useSTTEvents'
import { FakeWebSocket } from './helpers/fakeWebSocket'

type STT = ReturnType<typeof useSTTEvents>

function connected(): { stt: STT; socket: FakeWebSocket; unmount: () => void } {
  let stt!: STT
  const wrapper = mount({
    setup() {
      stt = useSTTEvents({ autoConnect: false })
      return () => null
    },
  })
  stt.connect()
  const socket = FakeWebSocket.last
  socket.serverOpen()
  return { stt, socket, unmount: () => wrapper.unmount() }
}

const message = (type: string, data: unknown = {}) => ({ type, data, timestamp: '2026-12-04T10:00:00' })

describe('useSTTEvents', () => {
  beforeEach(() => {
    FakeWebSocket.reset()
    vi.stubGlobal('WebSocket', FakeWebSocket)
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  it('shows interim words, then replaces them with the final sentence', () => {
    const { stt, socket } = connected()

    socket.serverMessage(message('speech_started'))
    socket.serverMessage(message('transcription_partial', { text: 'tu veux' }))
    expect([stt.isSpeaking.value, stt.partialText.value]).toEqual([true, 'tu veux'])

    socket.serverMessage(message('transcription', { text: 'Tu veux boire ?' }))
    expect([stt.isSpeaking.value, stt.partialText.value]).toEqual([false, ''])
    expect(stt.lastTranscription.value).toBe('Tu veux boire ?')
  })

  it('follows the microphone level', () => {
    const { stt, socket } = connected()

    socket.serverMessage(message('audio_level', { level: 0.62 }))

    expect(stt.audioLevel.value).toBe(0.62)
  })

  it('tracks the pause while the app speaks aloud and clears what was being heard', () => {
    const { stt, socket } = connected()
    socket.serverMessage(message('transcription_partial', { text: 'tu' }))
    socket.serverMessage(message('audio_level', { level: 0.5 }))

    socket.serverMessage(message('capture_paused'))
    expect(stt.isCapturePaused.value).toBe(true)
    expect([stt.partialText.value, stt.audioLevel.value, stt.isSpeaking.value]).toEqual(['', 0, false])

    socket.serverMessage(message('capture_resumed'))
    expect(stt.isCapturePaused.value).toBe(false)
  })

  it('dispatches each event to the handlers of its type', () => {
    const { stt, socket } = connected()
    const onPartial = vi.fn()
    const off = stt.on('transcription_partial', onPartial)

    socket.serverMessage(message('transcription_partial', { text: 'bon' }))
    off()
    socket.serverMessage(message('transcription_partial', { text: 'bonjour' }))

    expect(onPartial).toHaveBeenCalledTimes(1)
    expect(onPartial.mock.calls[0][0].data).toEqual({ text: 'bon' })
  })

  it('drops unknown or malformed messages with a warning', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {})
    const { stt, socket } = connected()
    const onAny = vi.fn()
    stt.on('transcription', onAny)

    socket.serverMessage(message('volume_changed', { level: 1 }))
    socket.serverMessage([1, 2])

    expect(warn).toHaveBeenCalledTimes(2)
    expect(onAny).not.toHaveBeenCalled()
  })

  it('forgets the level and the interim words when the stream drops', () => {
    vi.useFakeTimers()
    const { stt, socket } = connected()
    socket.serverMessage(message('audio_level', { level: 0.7 }))
    socket.serverMessage(message('transcription_partial', { text: 'tu' }))

    socket.serverDrop()

    expect([stt.audioLevel.value, stt.partialText.value, stt.isSpeaking.value]).toEqual([0, '', false])
    expect(stt.connectionStatus.value).not.toBe('connected')
    vi.useRealTimers()
  })
})
