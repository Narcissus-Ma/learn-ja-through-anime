import { expect, it } from 'vitest';
it('迁移旧语言键且切换后持久化到 app.locale', async () => {
  localStorage.removeItem('app.locale');
  localStorage.setItem('i18nextLng', 'ja-JP');
  const { i18n } = await import('@/features/i18n/i18n');
  expect(i18n.language).toBe('ja-JP');
  expect(localStorage.getItem('i18nextLng')).toBeNull();
  expect(localStorage.getItem('app.locale')).toBe('ja-JP');
  await i18n.changeLanguage('zh-TW');
  expect(localStorage.getItem('app.locale')).toBe('zh-TW');
});
