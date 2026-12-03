import { createI18n } from 'vue-i18n'

import en from '../../../src/i18n/locales/en.json'
import fr from '../../../src/i18n/locales/fr.json'

/** The app's real messages, without the localStorage lookup of src/i18n. */
export function createTestI18n(locale: 'en' | 'fr' = 'en') {
  return createI18n({ legacy: false, locale, fallbackLocale: 'en', messages: { en, fr } })
}
