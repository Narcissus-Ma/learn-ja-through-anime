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

try {
  const legacy = localStorage.getItem('i18nextLng');
  if (!localStorage.getItem(localeStorageKey) && legacy)
    localStorage.setItem(localeStorageKey, normalizeLocale(legacy));
  localStorage.removeItem('i18nextLng');
} catch {
  /* 浏览器禁用存储时仍使用当前语言 */
}

const detector = new LanguageDetector();

const detection = {
  lookupLocalStorage: localeStorageKey,
  order: ['localStorage', 'navigator', 'htmlTag'],
  caches: ['localStorage'],
};
detector.init(undefined, detection);

i18n.on('languageChanged', (language) => {
  try {
    localStorage.setItem(localeStorageKey, normalizeLocale(language));
  } catch {
    /* 语言仍可在内存切换 */
  }
});

const detectedLanguage = detector.detect();
const initialLanguage = Array.isArray(detectedLanguage) ? detectedLanguage[0] : detectedLanguage;

if (!i18n.isInitialized) {
  i18n
    .use(detector)
    .use(initReactI18next)
    .init({
      resources,
      detection,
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
