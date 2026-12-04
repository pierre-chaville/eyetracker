/**
 * Small synthesized sounds for the calibration procedure (no audio assets needed).
 * The AudioContext must be unlocked from a user gesture: call `unlockCalibrationAudio()`
 * from the click that starts the calibration.
 */
let audioCtx: AudioContext | null = null

function getContext(): AudioContext | null {
  if (typeof window === 'undefined') return null
  if (!audioCtx) {
    const Ctor =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext
    if (!Ctor) return null
    audioCtx = new Ctor()
  }
  return audioCtx
}

export function unlockCalibrationAudio(): void {
  const ctx = getContext()
  if (ctx && ctx.state === 'suspended') {
    void ctx.resume()
  }
}

function playNote(ctx: AudioContext, freq: number, start: number, duration: number, volume: number) {
  const osc = ctx.createOscillator()
  const gain = ctx.createGain()
  osc.type = 'triangle'
  osc.frequency.value = freq
  gain.gain.setValueAtTime(0.0001, start)
  gain.gain.exponentialRampToValueAtTime(volume, start + 0.02)
  gain.gain.exponentialRampToValueAtTime(0.0001, start + duration)
  osc.connect(gain).connect(ctx.destination)
  osc.start(start)
  osc.stop(start + duration + 0.05)
}

/** Cheerful rising arpeggio (C5 – E5 – G5 – C6). */
export function playRewardSound(): void {
  const ctx = getContext()
  if (!ctx) return
  if (ctx.state === 'suspended') void ctx.resume()
  const t0 = ctx.currentTime + 0.01
  const notes = [523.25, 659.25, 783.99, 1046.5]
  notes.forEach((freq, i) => {
    playNote(ctx, freq, t0 + i * 0.09, i === notes.length - 1 ? 0.5 : 0.18, 0.25)
  })
}

/** Short bright "pop" confirming a selection in the communication grid (G5 → C6). */
export function playSelectionSound(): void {
  const ctx = getContext()
  if (!ctx) return
  if (ctx.state === 'suspended') void ctx.resume()
  const t0 = ctx.currentTime + 0.005
  playNote(ctx, 783.99, t0, 0.09, 0.3)
  playNote(ctx, 1046.5, t0 + 0.06, 0.22, 0.3)
}

/** Soft rising pair (E5 → A5): the app started capturing what the caregiver says. */
export function playCaptureStartSound(): void {
  const ctx = getContext()
  if (!ctx) return
  if (ctx.state === 'suspended') void ctx.resume()
  const t0 = ctx.currentTime + 0.005
  playNote(ctx, 659.25, t0, 0.08, 0.15)
  playNote(ctx, 880, t0 + 0.07, 0.12, 0.15)
}

/** Soft falling pair (A4 → E4), lower than the start: the capture of the sentence ended. */
export function playCaptureEndSound(): void {
  const ctx = getContext()
  if (!ctx) return
  if (ctx.state === 'suspended') void ctx.resume()
  const t0 = ctx.currentTime + 0.005
  playNote(ctx, 440, t0, 0.08, 0.15)
  playNote(ctx, 329.63, t0 + 0.07, 0.16, 0.15)
}
