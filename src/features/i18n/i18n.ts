import i18n from 'i18next';
import LanguageDetector from 'i18next-browser-languagedetector';
import { initReactI18next } from 'react-i18next';

import enUSCommon from './locales/en-US/common.json';
import jaJPCommon from './locales/ja-JP/common.json';
import zhCNCommon from './locales/zh-CN/common.json';
import zhTWCommon from './locales/zh-TW/common.json';
import { appLocales, defaultLocale, localeStorageKey, normalizeLocale } from './locale';

const resources = {
  'zh-CN': { common: zhCNCommon },
  'zh-TW': { common: zhTWCommon },
  'en-US': { common: enUSCommon },
  'ja-JP': { common: jaJPCommon },
};

const detector = new LanguageDetector();

detector.init({
  lookupLocalStorage: localeStorageKey,
  order: ['localStorage', 'navigator', 'htmlTag'],
  caches: ['localStorage'],
});

const detectedLanguage = detector.detect();
const initialLanguage = Array.isArray(detectedLanguage) ? detectedLanguage[0] : detectedLanguage;

if (!i18n.isInitialized) {
  i18n
    .use(detector)
    .use(initReactI18next)
    .init({
      resources,
      ns: ['common'],
      defaultNS: 'common',
      supportedLngs: appLocales,
      fallbackLng: defaultLocale,
      lng: normalizeLocale(initialLanguage),
      interpolation: { escapeValue: false },
      returnNull: false,
    });
}

export { i18n };
