export const appLocales = ['zh-CN', 'zh-TW', 'en-US', 'ja-JP'] as const;

export type AppLocale = (typeof appLocales)[number];

export const defaultLocale: AppLocale = 'zh-CN';
export const localeStorageKey = 'app.locale';

export function isAppLocale(value: string): value is AppLocale {
  return appLocales.includes(value as AppLocale);
}

export function normalizeLocale(language?: string | null): AppLocale {
  if (!language) return defaultLocale;
  if (isAppLocale(language)) return language;

  const normalized = language.toLowerCase();
  if (normalized.startsWith('zh-cn') || normalized === 'zh') return 'zh-CN';
  if (normalized.startsWith('zh-tw') || normalized.startsWith('zh-hk')) return 'zh-TW';
  if (normalized.startsWith('en')) return 'en-US';
  if (normalized.startsWith('ja')) return 'ja-JP';
  return defaultLocale;
}
