// @vitest-environment jsdom
import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import ChoiceCell from '../../src/components/ChoiceCell.vue'
import type { Choice } from '../../src/types/api'

/**
 * ChoiceCell is the content of a grid cell; the clickable <button>, its dwell progress and its
 * label are provided by Communicate.vue.
 */
function mountCell(choice: Choice | null, isHighlighted = false) {
  return mount(ChoiceCell, { props: { choice, isHighlighted } })
}

describe('ChoiceCell', () => {
  it('renders nothing without a choice', () => {
    const wrapper = mountCell(null)
    expect(wrapper.find('div').exists()).toBe(false)
    expect(wrapper.text()).toBe('')
  })

  it('shows the pictogram with the choice text as alternative text', () => {
    const wrapper = mountCell({ id: '1', text: 'Boire', pictogram_url: 'https://example.test/p.png' })

    const img = wrapper.get('img')
    expect(img.attributes('src')).toBe('https://example.test/p.png')
    expect(img.attributes('alt')).toBe('Boire')
    expect(wrapper.text()).toBe('Boire')
    expect(wrapper.get('img + div').classes()).toContain('text-lg')
  })

  it('falls back to the emoji icon, with a larger text', () => {
    const wrapper = mountCell({ id: '2', text: 'Manger', icon: '🍎' })

    expect(wrapper.find('img').exists()).toBe(false)
    expect(wrapper.text()).toContain('🍎')
    const label = wrapper.findAll('div').at(-1)
    expect(label?.classes()).toContain('text-3xl')
  })

  it('hides a pictogram that fails to load, keeping the text', async () => {
    const wrapper = mountCell({ id: '3', text: 'Dormir', pictogram_url: 'https://example.test/broken.png' })

    await wrapper.get('img').trigger('error')

    expect((wrapper.get('img').element as HTMLImageElement).style.display).toBe('none')
    expect(wrapper.text()).toBe('Dormir')
  })

  it('uses the highlight colour when the gaze is on the cell', async () => {
    const wrapper = mountCell({ id: '4', text: 'Oui' })
    const label = () => wrapper.findAll('div').at(-1)!

    expect(label().classes()).toContain('text-gray-700')

    await wrapper.setProps({ isHighlighted: true })
    expect(label().classes()).toContain('text-primary-700')
    expect(label().classes()).not.toContain('text-gray-700')
  })

  it('shows a pictogram without text with an empty alt (decorative)', () => {
    const wrapper = mountCell({ id: '5', pictogram_url: 'https://example.test/p.png' })
    expect(wrapper.get('img').attributes('alt')).toBe('')
  })
})
