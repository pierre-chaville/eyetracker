import { expect, test } from './fixtures'

test.describe('Gaze connection: automatic reconnection', () => {
  test('Home shows the lost connection and reconnects when the bridge is back', async ({ page, gaze }) => {
    await page.goto('/')
    const status = page.getByRole('status').filter({ hasText: /^(Connected|Connecting…|Reconnecting…|Disconnected)$/ })
    await expect(status).toHaveText('Connected')

    gaze.refuseConnections = true
    await gaze.drop()

    await expect(status).toHaveText('Reconnecting…')
    await expect(page.getByRole('button', { name: 'Retry now' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Stop', exact: true })).toBeVisible()
    await expect.poll(() => gaze.connections.length, { timeout: 4_000 }).toBeGreaterThanOrEqual(2) // a refused retry

    gaze.refuseConnections = false
    await expect(status).toHaveText('Connected', { timeout: 10_000 })
    await expect(page.getByRole('button', { name: 'Retry now' })).toBeHidden()
  })

  test('"Retry now" connects at once instead of waiting for the next retry', async ({ page, gaze }) => {
    await page.goto('/')
    const status = page.getByRole('status').filter({ hasText: /^(Connected|Connecting…|Reconnecting…|Disconnected)$/ })
    await expect(status).toHaveText('Connected')

    gaze.refuseConnections = true
    await gaze.drop()
    await expect.poll(() => gaze.connections.length, { timeout: 4_000 }).toBe(2) // first retry after 1 s, refused
    gaze.refuseConnections = false

    const clickedAt = Date.now()
    await page.getByRole('button', { name: 'Retry now' }).click()

    await expect(status).toHaveText('Connected')
    expect(Date.now() - clickedAt).toBeLessThan(1_500) // the next automatic retry was 2 s away
  })

  test('"Stop" ends the retries', async ({ page, gaze }) => {
    await page.goto('/')
    const status = page.getByRole('status').filter({ hasText: /^(Connected|Connecting…|Reconnecting…|Disconnected)$/ })
    await expect(status).toHaveText('Connected')

    gaze.refuseConnections = true
    await gaze.drop()
    await page.getByRole('button', { name: 'Stop', exact: true }).click()

    await expect(status).toHaveText('Disconnected')
    const connections = gaze.connections.length
    await page.waitForTimeout(3_000)
    expect(gaze.connections.length).toBe(connections)
    await expect(page.getByRole('button', { name: 'Connect', exact: true })).toBeVisible()
  })

  test('Communicate shows a banner while reconnecting, and gaze selection works again after', async ({ page, backend, gaze }) => {
    await page.goto('/')
    await expect.poll(() => gaze.isConnected).toBe(true)
    await page.getByRole('link', { name: 'Communicate' }).click()
    await page.getByRole('button', { name: 'Start', exact: true }).click()
    await expect(page.getByRole('button', { name: 'Water' })).toBeVisible()
    const banner = page.getByText('Eye tracker connection lost. Reconnecting…')

    gaze.refuseConnections = true
    await gaze.drop()
    await expect(banner).toBeVisible()

    gaze.refuseConnections = false
    await expect(banner).toBeHidden({ timeout: 10_000 })

    await gaze.lookAt(page.getByRole('button', { name: 'Play' }))
    await expect.poll(() => backend.selections.length, { timeout: 5_000 }).toBe(1)
    expect(backend.selections[0]).toMatchObject({ choice_text: 'Play', activation_mode: 'gaze_dwell' })
  })
})
