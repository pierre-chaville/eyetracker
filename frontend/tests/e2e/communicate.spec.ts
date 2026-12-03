import { DWELL, expect, test } from './fixtures'

test.describe('Communicate: gaze dwell selection', () => {
  test.beforeEach(async ({ page, backend, gaze }) => {
    // As in real use: Home connects to the bridge, then the caregiver opens Communicate.
    await page.goto('/')
    await expect.poll(() => gaze.isConnected).toBe(true)
    await page.getByRole('link', { name: 'Communicate' }).click()
    await page.getByRole('button', { name: 'Start', exact: true }).click()
    await expect(page.getByRole('button', { name: 'Water' })).toBeVisible()
    expect(backend.choiceRequests).toBe(1)
  })

  test('looking at a choice fills it and selects it', async ({ page, backend, gaze }) => {
    await gaze.lookAt(page.getByRole('button', { name: 'Water' }))

    await expect.poll(() => backend.selections.length, { timeout: 5_000 }).toBe(1)
    const selection = backend.selections[0]
    expect(selection).toMatchObject({
      choice_id: 'c1',
      choice_text: 'Water',
      activation_mode: 'gaze_dwell',
      session_id: 1,
    })
    // Start delay + dwell, give or take a few frames.
    expect(selection.dwell_time_ms).toBeGreaterThanOrEqual(DWELL.startDelayMs + DWELL.dwellMs - 100)
    expect(selection.dwell_time_ms).toBeLessThan(DWELL.startDelayMs + DWELL.dwellMs + 500)

    await expect.poll(() => backend.choiceRequests).toBe(2) // next choices requested
    await expect(page.getByText('Water', { exact: true }).first()).toBeVisible()
  })

  test('looking away before the dwell completes selects nothing', async ({ page, backend, gaze }) => {
    const water = page.getByRole('button', { name: 'Water' })
    await gaze.lookAt(water)
    await page.waitForTimeout(DWELL.startDelayMs + DWELL.dwellMs / 2)

    // The centre cell shows the composed text: it is not a choice.
    const viewport = page.viewportSize()!
    gaze.lookAtPoint({ x: viewport.width / 2, y: viewport.height / 2 })
    await page.waitForTimeout(2 * (DWELL.startDelayMs + DWELL.dwellMs))
    expect(backend.selections).toHaveLength(0)

    await gaze.lookAt(water)
    await expect.poll(() => backend.selections.length).toBe(1)
  })

  test('a click selects too (mouse / touch fallback)', async ({ page, backend }) => {
    await page.getByRole('button', { name: 'Eat' }).click()

    await expect.poll(() => backend.selections.length).toBe(1)
    expect(backend.selections[0]).toMatchObject({ choice_text: 'Eat', activation_mode: 'click', dwell_time_ms: null })
  })
})
