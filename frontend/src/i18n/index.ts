import i18n from 'i18next';
import { initReactI18next } from 'react-i18next';
import en from './en.json';
import es from './es.json';

export const SUPPORTED_UI_LANGUAGES = ['en', 'es'] as const;
export type SupportedUiLanguage = (typeof SUPPORTED_UI_LANGUAGES)[number];
export const DEFAULT_UI_LANGUAGE: SupportedUiLanguage = 'en';
export const LANGUAGE_STORAGE_KEY = 'support-agent-language';

export const DEFAULT_LANGUAGES = [
  { code: 'en', label: 'EN' },
  { code: 'es', label: 'ES' },
] as const;

/**
 * Resolve a language code to a concrete UI language.
 * Fallback is English.
 */
export function resolveUiLanguage(code: string): SupportedUiLanguage {
  if (SUPPORTED_UI_LANGUAGES.includes(code as SupportedUiLanguage)) {
    return code as SupportedUiLanguage;
  }
  return DEFAULT_UI_LANGUAGE;
}

i18n.use(initReactI18next).init({
  resources: {
    en: { translation: en },
    es: { translation: es },
  },
  lng: DEFAULT_UI_LANGUAGE,
  fallbackLng: DEFAULT_UI_LANGUAGE,
  interpolation: {
    escapeValue: false,
  },
});

export default i18n;
