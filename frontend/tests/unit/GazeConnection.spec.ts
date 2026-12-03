// @vitest-environment jsdom
import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import GazeConnectionAlert from '../../src/components/GazeConnectionAlert.vue'
import GazeConnectionStatus from '../../src/components/GazeConnectionStatus.vue'
import type { WSConnectionStatus } from '../../src/services/ws'
import { createTestI18n } from './helpers/i18n'

function mountWith<C>(component: C, status: WSConnectionStatus, locale: 'en' | 'fr' = 'en') {
  return mount(component as never, {
    props: { status },
    global: { plugins: [createTestI18n(locale)] },
  })
}

describe('GazeConnectionStatus', () => {
  it.each([
    ['connected', 'Connected', 'bg-green-500'],
    ['connecting', 'Connecting…', 'bg-amber-500'],
    ['reconnecting', 'Reconnecting…', 'bg-amber-500'],
    ['disconnected', 'Disconnected', 'bg-red-500'],
  ] as const)('shows "%s" as "%s" with a %s dot', (status, label, dotClass) => {
    const wrapper = mountWith(GazeConnectionStatus, status)

    expect(wrapper.text()).toBe(label)
    expect(wrapper.get('[aria-hidden="true"]').classes()).toContain(dotClass)
  })

  it('is a polite live region, so status changes are announced', () => {
    const wrapper = mountWith(GazeConnectionStatus, 'connected')

    expect(wrapper.attributes('role')).toBe('status')
    expect(wrapper.attributes('aria-live')).toBe('polite')
  })

  it('updates when the status changes', async () => {
    const wrapper = mountWith(GazeConnectionStatus, 'connected')

    await wrapper.setProps({ status: 'reconnecting' })

    expect(wrapper.text()).toBe('Reconnecting…')
  })

  it.each([
    ['connected', 'Connecté'],
    ['connecting', 'Connexion…'],
    ['reconnecting', 'Reconnexion…'],
    ['disconnected', 'Déconnecté'],
  ] as const)('is translated in French: "%s"', (status, label) => {
    expect(mountWith(GazeConnectionStatus, status, 'fr').text()).toBe(label)
  })
})

describe('GazeConnectionAlert', () => {
  it.each(['connected', 'connecting', 'disconnected'] as const)('shows nothing when %s', (status) => {
    const wrapper = mountWith(GazeConnectionAlert, status)

    expect(wrapper.text()).toBe('')
  })

  it('shows the connection-lost banner while reconnecting, without blocking the grid', () => {
    const wrapper = mountWith(GazeConnectionAlert, 'reconnecting')

    expect(wrapper.text()).toBe('Eye tracker connection lost. Reconnecting…')
    expect(wrapper.get('[role="status"] > div').classes()).toContain('pointer-events-none')
  })

  it('keeps its live region in the DOM so the banner is announced when it appears', async () => {
    const wrapper = mountWith(GazeConnectionAlert, 'connected')
    const region = wrapper.get('[role="status"]')
    expect(region.attributes('aria-live')).toBe('polite')

    await wrapper.setProps({ status: 'reconnecting' })

    expect(wrapper.get('[role="status"]').element).toBe(region.element)
    expect(region.text()).toContain('Reconnecting…')
  })

  it('is translated in French', () => {
    const wrapper = mountWith(GazeConnectionAlert, 'reconnecting', 'fr')

    expect(wrapper.text()).toBe('Connexion au suivi oculaire perdue. Reconnexion…')
  })
})

describe('locale files', () => {
  it('have the new connection keys in both languages', async () => {
    const en = (await import('../../src/i18n/locales/en.json')).default
    const fr = (await import('../../src/i18n/locales/fr.json')).default
    const keys = [
      'common.connecting',
      'common.reconnecting',
      'common.retryNow',
      'common.stop',
      'eyeTracking.connectionLost',
      'eyeTracking.reconnectingTitle',
      'eyeTracking.reconnectingMessage',
    ]
    const lookup = (messages: Record<string, unknown>, key: string) =>
      key.split('.').reduce<unknown>((node, part) => (node as Record<string, unknown>)?.[part], messages)

    for (const key of keys) {
      expect(typeof lookup(en, key), `en: ${key}`).toBe('string')
      expect(typeof lookup(fr, key), `fr: ${key}`).toBe('string')
    }
  })
})
