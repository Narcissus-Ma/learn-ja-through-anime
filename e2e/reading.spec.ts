import { fileURLToPath } from 'node:url';

import { expect, test, type Page } from '@playwright/test';

import { authenticate } from './auth-helpers';

import index from './fixtures/legacy-content/index.json' with { type: 'json' };
import zhCN from '../src/features/i18n/locales/zh-CN/common.json' with { type: 'json' };
import zhTW from '../src/features/i18n/locales/zh-TW/common.json' with { type: 'json' };
import enUS from '../src/features/i18n/locales/en-US/common.json' with { type: 'json' };
import jaJP from '../src/features/i18n/locales/ja-JP/common.json' with { type: 'json' };

const translations = { 'zh-CN': zhCN, 'zh-TW': zhTW, 'en-US': enUS, 'ja-JP': jaJP };
const locales = ['zh-CN', 'zh-TW', 'en-US', 'ja-JP'] as const;
const themes = ['light', 'dark'] as const;
const anime = index.animes[0];
const scene = index.scenes[0];

async function preparePage(page: Page, locale = 'zh-CN', theme = 'light') {
  await authenticate(page);
  await page.addInitScript(
    ({ locale, theme }) => {
      if (!localStorage.getItem('app.locale')) localStorage.setItem('app.locale', locale);
      // 同时覆盖旧偏好兼容，后续切换以 app.locale 为准。
      if (!localStorage.getItem('i18nextLng')) localStorage.setItem('i18nextLng', locale);
      if (!localStorage.getItem('app.theme')) localStorage.setItem('app.theme', theme);
    },
    { locale, theme },
  );
  // 仅替换示例外链图片，不 mock 内容索引或笔记，基线不依赖图床状态。
  await page.route('https://placehold.co/**', async (route) => {
    const fixture = route.request().url().includes('800x1120') ? 'cover.svg' : 'scene.svg';
    await route.fulfill({
      path: fileURLToPath(new URL(`./fixtures/${fixture}`, import.meta.url)),
      contentType: 'image/svg+xml',
    });
  });
}

async function waitForContent(page: Page) {
  await expect(page.locator('.ant-skeleton')).toHaveCount(0);
  await expect(page.locator('.ant-alert-error')).toHaveCount(0);
  await expect
    .poll(() =>
      page.locator('main img').evaluateAll((images) =>
        images.every((image) => {
          const element = image as HTMLImageElement;
          return element.complete && element.naturalWidth > 0;
        }),
      ),
    )
    .toBe(true);
}

for (const locale of locales) {
  for (const theme of themes) {
    test(`${locale} ${theme} 四个阅读页面保持原貌`, async ({ page }) => {
      const errors: string[] = [];
      page.on('pageerror', (error) => errors.push(error.message));
      await preparePage(page, locale, theme);
      const text = translations[locale];
      const pages = [
        { name: 'home', path: '/#/', heading: text.home.title, cards: 1 },
        { name: 'anime', path: `/#/anime/${anime.id}`, heading: anime.title[locale], cards: 2 },
        { name: 'scene', path: `/#/scene/${scene.id}`, heading: text.scene.noteTitle, cards: 0 },
        {
          name: 'search',
          path: `/#/search?q=${encodeURIComponent(scene.tags[locale][0])}`,
          heading: text.searchPage.title,
          cards: 1,
        },
      ];

      for (const item of pages) {
        await page.goto(item.path);
        await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
        await expect(page.getByRole('heading', { name: item.heading, exact: true })).toBeVisible();
        await expect(page.locator('main .ant-card')).toHaveCount(item.cards);
        if (item.name === 'scene') {
          await expect(page.getByRole('button', { name: text.navigator.prev })).toBeDisabled();
          await expect(page.getByRole('button', { name: text.navigator.next })).toBeEnabled();
          await expect(page.getByText(text.scene.emptyNote, { exact: true })).toHaveCount(0);
        }
        await waitForContent(page);
        await expect(page).toHaveScreenshot(`${locale}-${theme}-${item.name}.png`, {
          fullPage: true,
        });
      }
      expect(errors).toEqual([]);
    });
  }
}

test('卡片跳转、上下篇、直链刷新和首页过滤', async ({ page }) => {
  await preparePage(page);
  await page.goto('/#/');
  await page.getByPlaceholder(zhCN.home.searchAnimePlaceholder).fill('不存在的动漫');
  await expect(page.getByText(zhCN.home.emptyAnime, { exact: true })).toBeVisible();
  await page.getByPlaceholder(zhCN.home.searchAnimePlaceholder).fill('');
  await page.locator('main .ant-card').first().click();
  await expect(page).toHaveURL(/#\/anime\/demo$/);
  await page.locator('main .ant-card').first().click();
  await expect(page).toHaveURL(/#\/scene\/demo-scene-01$/);
  await page.getByRole('button', { name: zhCN.navigator.next }).click();
  await expect(page).toHaveURL(/#\/scene\/demo-scene-02$/);
  await expect(page.getByRole('button', { name: zhCN.navigator.next })).toBeDisabled();
  await page.reload();
  await expect(
    page.getByRole('heading', { name: zhCN.scene.noteTitle, exact: true }),
  ).toBeVisible();
  await page.getByRole('button', { name: zhCN.navigator.prev }).click();
  await expect(page).toHaveURL(/#\/scene\/demo-scene-01$/);
});

test('语言和主题通过界面切换并在刷新后保留', async ({ page }) => {
  await preparePage(page);
  await page.goto('/#/');
  await page.getByRole('combobox', { name: zhCN.header.localeAriaLabel }).press('ArrowDown');
  await page.getByTitle(zhCN.locale['ja-JP'], { exact: true }).click();
  await expect(page.getByRole('heading', { name: jaJP.home.title, exact: true })).toBeVisible();
  await page.getByRole('button', { name: jaJP.header.themeAriaLabel }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await page.reload();
  await expect(page.getByRole('heading', { name: jaJP.home.title, exact: true })).toBeVisible();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
});

test('不存在的场景和搜索空状态', async ({ page }) => {
  await preparePage(page);
  await page.goto('/#/scene/missing');
  await expect(page.getByText(zhCN.scene.notFound, { exact: true })).toBeVisible();
  await page.goto('/#/search');
  await expect(page.getByText(zhCN.searchPage.emptyQuery, { exact: true })).toBeVisible();
  await page.getByPlaceholder(zhCN.searchPage.inputPlaceholder).fill('不存在的关键词');
  await page.getByPlaceholder(zhCN.searchPage.inputPlaceholder).press('Enter');
  await expect(page.getByText(zhCN.searchPage.emptyResult, { exact: true })).toBeVisible();
});
