import { describe, expect, it } from 'vitest';
import { appLocales, isAppLocale, normalizeLocale } from '@/features/i18n/locale';

describe('语言识别', () => {
  it.each(appLocales)('保留受支持语言 %s', (locale) => {
    expect(normalizeLocale(locale)).toBe(locale);
    expect(isAppLocale(locale)).toBe(true);
  });

  it.each([
    ['zh', 'zh-CN'],
    ['ZH-CN', 'zh-CN'],
    ['zh-HK', 'zh-TW'],
    ['ZH-TW', 'zh-TW'],
    ['en-GB', 'en-US'],
    ['EN', 'en-US'],
    ['ja', 'ja-JP'],
    ['JA-JP', 'ja-JP'],
    ['fr-FR', 'zh-CN'],
    ['', 'zh-CN'],
    [null, 'zh-CN'],
    [undefined, 'zh-CN'],
  ])('将浏览器语言 %s 归一化为 %s', (input, expected) => {
    expect(normalizeLocale(input)).toBe(expected);
  });

  it('严格语言校验不接受别名和未知语言', () => {
    expect(isAppLocale('en')).toBe(false);
    expect(isAppLocale('fr-FR')).toBe(false);
  });
});
