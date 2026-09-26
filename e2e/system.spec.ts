import { expect, test } from '@playwright/test';
import { authenticate, origin, testAccount } from './auth-helpers';
import zhCN from '../src/features/i18n/locales/zh-CN/common.json' with { type: 'json' };
import zhTW from '../src/features/i18n/locales/zh-TW/common.json' with { type: 'json' };
import enUS from '../src/features/i18n/locales/en-US/common.json' with { type: 'json' };
import jaJP from '../src/features/i18n/locales/ja-JP/common.json' with { type: 'json' };

test.beforeEach(async ({ page }) => {
  page.setDefaultTimeout(8000);
  await page.addInitScript(() => {
    if (!localStorage.getItem('app.locale')) localStorage.setItem('app.locale', 'zh-CN');
  });
});

test('系统状态需要登录，接口错误可重试，网页没有恢复执行按钮', async ({ page }) => {
  expect((await page.request.get('/api/v1/admin/system')).status()).toBe(401);
  await authenticate(page);
  let fail = true;
  await page.route('**/api/v1/admin/system', (route) =>
    fail
      ? route.fulfill({
          status: 503,
          contentType: 'application/json',
          body: JSON.stringify({
            error: { code: 'STORAGE_UNAVAILABLE', message: '暂时不可用', requestId: '系统测试' },
          }),
        })
      : route.continue(),
  );
  await page.goto('/#/admin/system');
  await expect(page.locator('.ant-alert-error')).toBeVisible();
  fail = false;
  await page.getByRole('button', { name: /重\s*试$/ }).click();
  const status = page.getByRole('region', { name: '数据概览' });
  await expect(status).toContainText('0.1.0');
  await expect(status).toContainText('暂无成功备份');
  const result = await page.request.get('/api/v1/admin/system');
  expect(result.headers()['cache-control']).toContain('no-store');
  expect((await result.json()).counts).toEqual({ animes: 1, scenes: 2, media: 0 });
  await expect(page.getByRole('button', { name: /恢复|备份/ })).toHaveCount(0);
});

test('修改密码校验旧密码与确认值，成功后撤销所有会话并用新密码登录', async ({ page, browser }) => {
  await authenticate(page);
  const second = await browser.newContext({ baseURL: origin });
  const nextPassword = '新的本机测试密码123456';
  let changed = false;
  try {
    expect(
      (
        await second.request.post('/api/v1/auth/login', {
          headers: { Origin: origin },
          data: testAccount,
        })
      ).status(),
    ).toBe(200);
    await page.goto('/#/admin/system');
    await page.getByLabel('当前密码', { exact: true }).fill('错误的旧密码');
    await page.getByLabel('新密码', { exact: true }).fill(nextPassword);
    await page.getByLabel('确认新密码', { exact: true }).fill('不同的确认密码123456');
    await page.getByRole('button', { name: /修改密码$/ }).click();
    await expect(page.getByText('两次新密码不一致', { exact: true })).toBeVisible();
    await page.getByLabel('确认新密码', { exact: true }).fill(nextPassword);
    await page.getByRole('button', { name: /修改密码$/ }).click();
    await expect(page.locator('.ant-alert-error')).toBeVisible();
    await expect(page.getByRole('dialog')).toHaveCount(0);
    await expect(page.getByLabel('新密码', { exact: true })).toHaveValue(nextPassword);
    await page.getByLabel('当前密码', { exact: true }).fill(testAccount.password);
    const result = page.waitForResponse(
      (response) =>
        response.url().endsWith('/auth/password') && response.request().method() === 'PUT',
    );
    await page.getByRole('button', { name: /修改密码$/ }).click();
    expect((await result).status()).toBe(204);
    changed = true;
    expect((await second.request.get('/api/v1/auth/session')).status()).toBe(401);
    const login = page.getByRole('dialog', { name: '会话已过期', exact: true });
    await login.getByLabel('用户名', { exact: true }).fill(testAccount.username);
    await login.getByLabel('密码', { exact: true }).fill(nextPassword);
    await login.getByRole('button', { name: /登\s*录$/ }).click();
    await expect(login).not.toBeVisible();
    await expect(page.getByLabel('新密码', { exact: true })).toHaveValue('');
    await expect(page.getByText('密码已更新，请重新登录。', { exact: true })).toBeVisible();
  } finally {
    if (changed) {
      const login = await page.request.post('/api/v1/auth/login', {
        headers: { Origin: origin },
        data: { ...testAccount, password: nextPassword },
      });
      expect(login.status()).toBe(200);
      const session = await login.json();
      expect(
        (
          await page.request.put('/api/v1/auth/password', {
            headers: { Origin: origin, 'X-CSRF-Token': session.csrfToken },
            data: { currentPassword: nextPassword, newPassword: testAccount.password },
          })
        ).status(),
      ).toBe(204);
    }
    await second.close();
  }
});

for (const [locale, words] of Object.entries({
  'zh-CN': zhCN,
  'zh-TW': zhTW,
  'en-US': enUS,
  'ja-JP': jaJP,
})) {
  test(`${locale} 系统页主题和手机布局`, async ({ page }, testInfo) => {
    await authenticate(page);
    await page.addInitScript(
      ({ locale }) => {
        localStorage.setItem('app.locale', locale);
        localStorage.setItem('app.theme', ['en-US', 'ja-JP'].includes(locale) ? 'dark' : 'light');
      },
      { locale },
    );
    await page.goto('/#/admin/system');
    await expect(page.getByRole('region', { name: words.system.status })).toBeVisible();
    await expect(page.getByLabel(words.system.currentPassword, { exact: true })).toBeVisible();
    await page.screenshot({
      path: `output/playwright/t10/${testInfo.project.name}-${locale}-system.png`,
      fullPage: true,
      animations: 'disabled',
    });
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
    ).toBe(true);
  });
}
