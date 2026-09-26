import { expect, test, type Page } from '@playwright/test';
import { readFile } from 'node:fs/promises';

import { authenticate, origin, testAccount } from './auth-helpers';

async function fillLogin(page: Page, within = page.getByRole('main')) {
  await within.getByLabel('用户名', { exact: true }).fill(testAccount.username);
  await within.getByLabel('密码', { exact: true }).fill(testAccount.password);
  await within.getByRole('button', { name: /^登\s*录$/ }).click();
}

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem('app.locale', 'zh-CN'));
});

test('匿名直链登录后回到原场景，刷新保留会话，退出后直链仍受保护', async ({ page }, testInfo) => {
  await page.goto('/#/scene/demo-scene-01');
  await expect(page).toHaveURL(/#\/login/);
  await expect(page.getByLabel('用户名', { exact: true })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath('login.png'), fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(
    true,
  );
  await fillLogin(page);
  await expect(page).toHaveURL(/#\/scene\/demo-scene-01$/);
  await expect(page.getByRole('heading', { name: '笔记', exact: true })).toBeVisible();
  await page.reload();
  await expect(page.getByRole('heading', { name: '笔记', exact: true })).toBeVisible();
  await page.getByRole('button', { name: '退出登录', exact: true }).click();
  await expect(page).toHaveURL(/#\/login/);
  expect((await page.request.get('/api/v1/auth/session')).status()).toBe(401);
  await page.goto('/#/scene/demo-scene-01');
  await expect(page).toHaveURL(/#\/login/);
});

test('错误密码不会进入阅读页面，外站 returnTo 不会跳转', async ({ page }) => {
  await page.goto('/#/login?returnTo=https%3A%2F%2Fevil.example%2F');
  await page.getByLabel('用户名', { exact: true }).fill(testAccount.username);
  await page.getByLabel('密码', { exact: true }).fill('错误的测试密码123456');
  await page.getByRole('button', { name: /^登\s*录$/ }).click();
  await expect(page.locator('.ant-alert-error')).toBeVisible();
  await fillLogin(page);
  await expect(page).toHaveURL(`${origin}/#/`);
});

test('会话过期重新登录后保留未提交的输入', async ({ page }) => {
  const session = await authenticate(page);
  await page.goto('/#/search?q=语法');
  const input = page.getByPlaceholder(/输入关键词/);
  await input.fill('尚未提交的搜索');
  const result = await page.request.post('/api/v1/auth/logout', {
    headers: { Origin: origin, 'X-CSRF-Token': session.csrfToken },
  });
  expect(result.status()).toBe(204);
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  await fillLogin(page, dialog);
  await expect(dialog).not.toBeVisible();
  await expect(input).toHaveValue('尚未提交的搜索');
});

test('API 保存后返回阅读能看到新内容，正文关键词可搜索', async ({ page }) => {
  const session = await authenticate(page);
  const headers = { Origin: origin, 'X-CSRF-Token': session.csrfToken };
  const original = await (await page.request.get('/api/v1/admin/scenes/demo-scene-01')).json();
  const editable = Object.fromEntries(
    Object.entries(original).filter(([key]) => !['id', 'createdAt', 'updatedAt'].includes(key)),
  );
  const marker = '仅正文独有关键词T07';
  const uploaded = await page.request.post('/api/v1/admin/media', {
    headers,
    multipart: {
      file: {
        name: '测试图片.png',
        mimeType: 'image/png',
        buffer: await readFile(new URL('./fixtures/protected-media.png', import.meta.url)),
      },
    },
  });
  expect(uploaded.status()).toBe(201);
  const media = await uploaded.json();
  const saved = await page.request.put('/api/v1/admin/scenes/demo-scene-01', {
    headers,
    data: {
      ...editable,
      imageUrl: null,
      imageMediaId: media.id,
      description: { ...(original.description as Record<string, string>), 'zh-CN': marker },
    },
  });
  expect(saved.status()).toBe(200);
  try {
    await page.goto(`/#/search?q=${encodeURIComponent(marker)}`);
    await expect(page.locator('main .ant-card')).toHaveCount(1);
    await page.goto('/#/scene/demo-scene-01');
    await expect(page.getByText(marker, { exact: true })).toBeVisible();
    const image = page.locator('main img').first();
    await expect(image).toHaveAttribute('src', media.url);
    await expect
      .poll(() => image.evaluate((element) => (element as HTMLImageElement).naturalWidth))
      .toBe(2);
  } finally {
    const restored = await page.request.put('/api/v1/admin/scenes/demo-scene-01', {
      headers,
      data: { ...editable, version: (await saved.json()).version },
    });
    expect(restored.status()).toBe(200);
    expect(
      (await page.request.delete(`/api/v1/admin/media/${media.id}`, { headers })).status(),
    ).toBe(204);
  }
});

test('匿名媒体和静态旧源不能下载', async ({ page }) => {
  expect((await page.request.get('/media/不存在')).status()).toBe(401);
  const result = await page.request.get('/data/index.json');
  expect(await result.text()).not.toContain('descriptionPathByLocale');
});

test('阅读接口失败时可点击重试恢复', async ({ page }) => {
  await authenticate(page);
  let failed = true;
  await page.route('**/api/v1/library/animes?*', async (route) => {
    if (!failed) return route.continue();
    await route.fulfill({
      status: 503,
      contentType: 'application/json',
      body: JSON.stringify({
        error: { code: 'STORAGE_UNAVAILABLE', message: '临时不可用', requestId: '测试请求' },
      }),
    });
  });
  await page.goto('/#/');
  await expect(page.locator('main .ant-alert-error')).toBeVisible();
  failed = false;
  await page.getByRole('button', { name: /^重\s*试$/ }).click();
  await expect(page.locator('main .ant-card')).toHaveCount(1);
  await expect(page.locator('main .ant-alert-error')).toHaveCount(0);
});
