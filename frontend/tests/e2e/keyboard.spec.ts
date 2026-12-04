import { DWELL, expect, test } from './fixtures'

/** The keyboard grid gives the same feedback as the communication grid. */
test.describe('Keyboard: dwell selection and microphone feedback', () => {
  test.beforeEach(async ({ page, backend, gaze }) => {
    await page.goto('/')
    await expect.poll(() => gaze.isConnected).toBe(true)
    await page.getByRole('link', { name: 'Keyboard' }).click()
    await page.getByRole('button', { name: 'Start', exact: true }).click()
    await expect(page.getByRole('button', { name: 'I want water' })).toBeVisible()
    await expect.poll(() => backend.isSpeechConnected).toBe(true)
    expect(backend.predictionRequests).toBe(1)
  })

  test('looking at a key fills it, then selects it with the pop', async ({ page, backend, gaze }) => {
    const key = page.getByRole('button', { name: 'B', exact: true })
    await gaze.lookAt(key)

    await expect(key.getByTestId('dwell-fill')).toBeVisible()
    await expect.poll(() => backend.keyboardSelections.length, { timeout: 5_000 }).toBe(1)
    await expect(key).toHaveClass(/animate-selection-pop/)
    const selection = backend.keyboardSelections[0]
    expect(selection).toMatchObject({ selected_text: '#B', activation_mode: 'gaze_dwell', session_id: 1 })
    expect(selection.dwell_time_ms).toBeGreaterThanOrEqual(DWELL.startDelayMs + DWELL.dwellMs - 100)
    expect(selection.dwell_time_ms).toBeLessThan(DWELL.startDelayMs + DWELL.dwellMs + 500)
  })

  test('a click types too, and the gaze cursor is hidden until key G', async ({ page, backend, gaze }) => {
    await page.getByRole('button', { name: 'I want water' }).click()
    await expect.poll(() => backend.keyboardSelections.length).toBe(1)
    expect(backend.keyboardSelections[0]).toMatchObject({ selected_text: 'I want water', activation_mode: 'click', dwell_time_ms: null })

    gaze.lookAtPoint({ x: 10, y: 10 })
    const cursor = page.getByTestId('gaze-cursor')
    await expect(cursor).toHaveCount(0)
    await page.keyboard.press('g')
    await expect(cursor.first()).toBeVisible()
  })

  test('the microphone status and live words show, and the keys wait while the caregiver speaks', async ({ page, backend, gaze }) => {
    const status = page.locator('[data-capture-status]')
    const key = page.getByRole('button', { name: 'A', exact: true })
    await expect(status).toHaveAttribute('data-capture-status', 'listening', { timeout: 3_000 })

    backend.sendSpeechEvent('transcription_partial', { text: 'What do you' })
    await expect(status).toHaveAttribute('data-capture-status', 'speech')
    await expect(page.getByTestId('transcript-live')).toHaveText('What do you…')
    await expect(key).toBeDisabled()

    await gaze.lookAt(key)
    await page.waitForTimeout(DWELL.startDelayMs + DWELL.dwellMs + 300)
    expect(backend.keyboardSelections).toHaveLength(0)

    backend.choicesDelayMs = 800
    backend.sendSpeechEvent('transcription', { text: 'What do you want?' })
    await expect(status).toHaveAttribute('data-capture-status', 'processing')
    await expect(page.getByTestId('transcript-latest')).toHaveText('What do you want?')
    await expect(key).toBeDisabled()

    await expect(status).toHaveAttribute('data-capture-status', 'ready')
    await expect(key).toBeEnabled()
    await expect.poll(() => backend.keyboardSelections.length, { timeout: 5_000 }).toBe(1)
    expect(backend.keyboardSelections[0]).toMatchObject({ selected_text: '#A' })
  })
})
