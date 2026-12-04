import { DWELL, expect, test } from './fixtures'

/** What the caregiver sees of the microphone, and the grid waiting while they speak. */
test.describe('Communicate: microphone capture status', () => {
  test.beforeEach(async ({ page, backend, gaze }) => {
    await page.goto('/')
    await expect.poll(() => gaze.isConnected).toBe(true)
    await page.getByRole('link', { name: 'Communicate' }).click()
    await page.getByRole('button', { name: 'Start', exact: true }).click()
    await expect(page.getByRole('button', { name: 'Water' })).toBeVisible()
    await expect.poll(() => backend.isSpeechConnected).toBe(true)
  })

  test('goes from listening to speech, processing and ready, then listens again', async ({ page, backend }) => {
    const status = page.locator('[data-capture-status]')
    const water = page.getByRole('button', { name: 'Water' })
    await expect(status).toHaveAttribute('data-capture-status', 'listening')
    await expect(status).toContainText('Listening')
    await expect(water).toBeEnabled()

    // The meter moves with the voice
    backend.sendSpeechEvent('audio_level', { level: 0.7 })
    await expect(page.locator('[data-lit="true"]')).toHaveCount(7)

    // Words appear as they are spoken; the grid waits
    backend.sendSpeechEvent('speech_started')
    backend.sendSpeechEvent('transcription_partial', { text: 'Do you want' })
    await expect(status).toHaveAttribute('data-capture-status', 'speech')
    await expect(status).toContainText('Hearing you')
    await expect(page.getByTestId('transcript-live')).toHaveText('Do you want…')
    await expect(water).toBeDisabled()

    // Sentence finished: processing until the new choices arrive
    backend.choicesDelayMs = 800
    backend.sendSpeechEvent('transcription', { text: 'Do you want to drink?' })
    await expect(status).toHaveAttribute('data-capture-status', 'processing')
    await expect(water).toBeDisabled()
    await expect(page.getByTestId('transcript-latest')).toHaveText('Do you want to drink?')

    await expect(status).toHaveAttribute('data-capture-status', 'ready')
    await expect(water).toBeEnabled()
    expect(backend.choiceRequests).toBe(2)
    await expect(status).toHaveAttribute('data-capture-status', 'listening', { timeout: 3_000 })
  })

  test('no gaze selection while the caregiver speaks', async ({ page, backend, gaze }) => {
    backend.sendSpeechEvent('speech_started')
    backend.sendSpeechEvent('transcription_partial', { text: 'Do you' })
    await expect(page.locator('[data-capture-status]')).toHaveAttribute('data-capture-status', 'speech')

    const water = page.getByRole('button', { name: 'Water' })
    await gaze.lookAt(water)
    for (let i = 0; i < 3; i += 1) {
      // Keep the speech going (new words) for longer than a full dwell
      await page.waitForTimeout(DWELL.startDelayMs + DWELL.dwellMs)
      backend.sendSpeechEvent('transcription_partial', { text: `Do you want ${i}` })
    }
    expect(backend.selections).toHaveLength(0)

    backend.sendSpeechEvent('transcription', { text: 'Do you want to play?' })
    await expect(water).toBeEnabled()
    await expect.poll(() => backend.selections.length, { timeout: 5_000 }).toBe(1)
  })

  test('room noise (voice activity without words) does not lock the grid', async ({ page, backend }) => {
    const status = page.locator('[data-capture-status]')
    await expect(status).toHaveAttribute('data-capture-status', 'listening', { timeout: 3_000 })

    for (let i = 0; i < 3; i += 1) {
      backend.sendSpeechEvent('speech_started')
      backend.sendSpeechEvent('audio_level', { level: 0.6 })
      await page.waitForTimeout(300)
      await expect(status).toHaveAttribute('data-capture-status', 'listening')
    }
    await expect(page.getByRole('button', { name: 'Water' })).toBeEnabled()
  })

  test('shows the pause while the app speaks aloud', async ({ page, backend }) => {
    const status = page.locator('[data-capture-status]')

    backend.sendSpeechEvent('capture_paused')
    await expect(status).toHaveAttribute('data-capture-status', 'paused')
    await expect(status).toContainText('Microphone paused while the voice speaks')
    await expect(page.getByTestId('level-meter')).toHaveCount(0)

    backend.sendSpeechEvent('capture_resumed')
    await expect(status).toHaveAttribute('data-capture-status', /listening|ready/)
  })
})

test.describe('Communicate: capture sounds setting', () => {
  /** Count the notes the page plays (each tone is two Web Audio oscillators). */
  async function countNotes(page: import('@playwright/test').Page) {
    await page.addInitScript(() => {
      const w = window as unknown as { notesPlayed: number }
      w.notesPlayed = 0
      const original = AudioContext.prototype.createOscillator
      AudioContext.prototype.createOscillator = function (this: AudioContext) {
        w.notesPlayed += 1
        return original.call(this)
      }
    })
    return () => page.evaluate(() => (window as unknown as { notesPlayed: number }).notesPlayed)
  }

  async function startAndSpeak(page: import('@playwright/test').Page, backend: import('./fixtures').FakeBackend, gaze: import('./fixtures').FakeGazeBridge) {
    await page.goto('/')
    await expect.poll(() => gaze.isConnected).toBe(true)
    await page.getByRole('link', { name: 'Communicate' }).click()
    await page.getByRole('button', { name: 'Start', exact: true }).click()
    await expect.poll(() => backend.isSpeechConnected).toBe(true)
    const status = page.locator('[data-capture-status]')
    await expect(status).toHaveAttribute('data-capture-status', 'listening', { timeout: 3_000 })
    backend.sendSpeechEvent('transcription_partial', { text: 'Do you want' })
    await expect(status).toHaveAttribute('data-capture-status', 'speech')
    backend.sendSpeechEvent('transcription', { text: 'Do you want to drink?' })
    await expect(status).toHaveAttribute('data-capture-status', /processing|ready/)
  }

  test('a tone at the start and another at the end of the sentence by default', async ({ page, backend, gaze }) => {
    const notesPlayed = await countNotes(page)

    await startAndSpeak(page, backend, gaze)

    await expect.poll(notesPlayed).toBe(4)
  })

  test('no tone when the setting is off', async ({ page, backend, gaze }) => {
    backend.captureSound = false
    const notesPlayed = await countNotes(page)

    await startAndSpeak(page, backend, gaze)

    await page.waitForTimeout(300)
    expect(await notesPlayed()).toBe(0)
  })
})
