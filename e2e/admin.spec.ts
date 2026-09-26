import { fileURLToPath } from 'node:url';
import zhCN from '../src/features/i18n/locales/zh-CN/common.json' with { type: 'json' };
import zhTW from '../src/features/i18n/locales/zh-TW/common.json' with { type: 'json' };
import enUS from '../src/features/i18n/locales/en-US/common.json' with { type: 'json' };
import jaJP from '../src/features/i18n/locales/ja-JP/common.json' with { type: 'json' };
import { expect, test, type Page } from '@playwright/test';
import { authenticate, origin, testAccount } from './auth-helpers';

const cover = 'https://example.com/测试封面.png';
const writeHeaders = (csrfToken: string) => ({ Origin: origin, 'X-CSRF-Token': csrfToken });

async function cleanup(page: Page, id: string) {
  const session = await authenticate(page);
  const response = await page.request.get(`/api/v1/admin/animes/${id}`);
  if (response.status() === 404) return;
  expect(response.status()).toBe(200);
  const anime = await response.json();
  expect(
    (
      await page.request.delete(`/api/v1/admin/animes/${id}`, {
        headers: { ...writeHeaders(session.csrfToken), 'If-Match': `"${anime.version}"` },
      })
    ).status(),
  ).toBe(204);
}

async function seed(page: Page, id: string) {
  const session = await authenticate(page);
  const response = await page.request.post('/api/v1/admin/animes', {
    headers: writeHeaders(session.csrfToken),
    data: {
      id,
      title: { 'zh-CN': '管理测试动漫', 'en-US': null, 'ja-JP': '' },
      summary: '通用简介',
      tags: { 'zh-CN': [], 'ja-JP': null },
      coverUrl: cover,
    },
  });
  expect(response.status()).toBe(201);
  return session;
}

async function save(page: Page) {
  await page.getByRole('button', { name: /保\s*存$/ }).click();
}

async function select(page: Page, label: string, option: string) {
  await page
    .locator('.ant-select')
    .filter({ has: page.getByRole('combobox', { name: label, exact: true }) })
    .click();
  await page.locator('.ant-select-item-option-content').getByText(option, { exact: true }).click();
}

test.beforeEach(async ({ page }) => {
  page.setDefaultTimeout(8000);
  await page.addInitScript(() => {
    if (!localStorage.getItem('app.locale')) localStorage.setItem('app.locale', 'zh-CN');
  });
});

test('动漫创建、编辑、阅读与删除闭环，未填写的语言不保存回退内容', async ({ page }, testInfo) => {
  const id = `admin-create-${testInfo.project.name}`;
  await authenticate(page);
  try {
    await page.goto('/#/admin/animes');
    await page.getByRole('button', { name: '新增动漫', exact: true }).click();
    await page.getByLabel('稳定 ID', { exact: true }).fill(id);
    await page.getByLabel('标题', { exact: true }).fill('新建学习动漫');
    await select(page, '封面来源', '封面 URL');
    await page.getByRole('textbox', { name: '封面 URL', exact: true }).fill(cover);
    await save(page);
    await expect(page.getByText('保存成功', { exact: true })).toBeVisible();
    await expect(page.getByLabel('稳定 ID', { exact: true })).toBeDisabled();
    const created = await (await page.request.get(`/api/v1/admin/animes/${id}`)).json();
    expect(created.title).toEqual({ 'zh-CN': '新建学习动漫' });
    await page.getByRole('tab', { name: 'en-US', exact: true }).click();
    await expect(page.getByLabel('标题', { exact: true })).toHaveValue('');
    await page.getByRole('tab', { name: 'zh-CN', exact: true }).click();
    await page.getByLabel('标题', { exact: true }).fill('修改后的学习动漫');
    await save(page);
    await expect
      .poll(
        async () => (await (await page.request.get(`/api/v1/admin/animes/${id}`)).json()).version,
      )
      .toBe(2);
    await page.screenshot({ path: testInfo.outputPath('admin-editor.png'), fullPage: true });
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
    ).toBe(true);
    await page.goto(`/#/anime/${id}`);
    await expect(
      page.getByRole('heading', { name: '修改后的学习动漫', exact: true }),
    ).toBeVisible();
    await page.goto('/#/admin/animes');
    const filter = page.getByRole('searchbox', { name: '筛选动漫标题' });
    await filter.fill('修改后的学习动漫');
    await filter.press('Enter');
    await expect(page.locator('article')).toHaveCount(1);
    await page.getByRole('button', { name: /^删\s*除$/ }).click();
    await page
      .getByRole('dialog')
      .getByRole('button', { name: /^删\s*除$/ })
      .click();
    await expect(page.getByRole('dialog')).not.toBeVisible();
    expect((await page.request.get(`/api/v1/admin/animes/${id}`)).status()).toBe(404);
  } finally {
    await cleanup(page, id);
  }
});

test('编辑保留通用值、null、空数组和空字符串，多标签页冲突不覆盖草稿', async ({
  page,
  context,
}, testInfo) => {
  const id = `admin-conflict-${testInfo.project.name}`;
  await seed(page, id);
  const second = await context.newPage();
  try {
    await page.goto(`/#/admin/animes/${id}/edit`);
    await second.goto(`/#/admin/animes/${id}/edit`);
    await expect(second.getByLabel('标题', { exact: true })).toHaveValue('管理测试动漫');
    await page.getByLabel('标题', { exact: true }).fill('第一处已保存标题');
    await save(page);
    await expect(page.getByText('保存成功', { exact: true })).toBeVisible();
    await second.getByLabel('标题', { exact: true }).fill('第二处待保留草稿');
    await save(second);
    await expect(second.locator('.ant-alert-error')).toBeVisible();
    await expect(second.getByLabel('标题', { exact: true })).toHaveValue('第二处待保留草稿');
    const stored = await (await page.request.get(`/api/v1/admin/animes/${id}`)).json();
    expect(stored.title).toEqual({ 'zh-CN': '第一处已保存标题', 'en-US': null, 'ja-JP': '' });
    expect(stored.summary).toBe('通用简介');
    expect(stored.tags).toEqual({ 'zh-CN': [], 'ja-JP': null });
    await second.getByRole('button', { name: '重新加载', exact: true }).click();
    await second.getByRole('dialog').getByRole('button', { name: '重新加载', exact: true }).click();
    await expect(second.getByLabel('标题', { exact: true })).toHaveValue('第一处已保存标题');
  } finally {
    await second.close();
    await cleanup(page, id);
  }
});

test('未保存编辑拦截站内离开，会话过期登录后草稿仍在', async ({ page }, testInfo) => {
  const id = `admin-draft-${testInfo.project.name}`;
  const session = await seed(page, id);
  try {
    await page.goto(`/#/admin/animes/${id}/edit`);
    const title = page.getByLabel('标题', { exact: true });
    await title.fill('未保存的个人草稿');
    await page.getByRole('link', { name: '返回动漫列表', exact: true }).click();
    const leaveDialog = page.getByRole('dialog');
    await expect(leaveDialog).toBeVisible();
    await leaveDialog.getByRole('button', { name: '继续编辑', exact: true }).click();
    await expect(title).toHaveValue('未保存的个人草稿');
    expect(
      (
        await page.request.post('/api/v1/auth/logout', { headers: writeHeaders(session.csrfToken) })
      ).status(),
    ).toBe(204);
    await page.evaluate(() => window.dispatchEvent(new Event('focus')));
    const login = page.getByRole('dialog', { name: '会话已过期', exact: true });
    await expect(login.getByLabel('用户名', { exact: true })).toBeVisible();
    await login.getByLabel('用户名', { exact: true }).fill(testAccount.username);
    await login.getByLabel('密码', { exact: true }).fill(testAccount.password);
    await login.getByRole('button', { name: /^登\s*录$/ }).click();
    await expect(login).not.toBeVisible();
    await expect(title).toHaveValue('未保存的个人草稿');
    await save(page);
    await expect(page.getByText('保存成功', { exact: true })).toBeVisible();
  } finally {
    await cleanup(page, id);
  }
});

test('关联场景的动漫不能删除，管理接口失败可以重试', async ({ page }) => {
  await authenticate(page);
  let failed = true;
  await page.route('**/api/v1/admin/animes?*', async (route) => {
    if (!failed) return route.continue();
    await route.fulfill({
      status: 503,
      contentType: 'application/json',
      body: JSON.stringify({
        error: { code: 'STORAGE_UNAVAILABLE', message: '临时不可用', requestId: '管理测试' },
      }),
    });
  });
  await page.goto('/#/admin/animes');
  await expect(page.locator('.ant-alert-error')).toBeVisible();
  failed = false;
  await page.getByRole('button', { name: /^重\s*试$/ }).click();
  await expect(page.locator('article')).toHaveCount(1);
  await page.getByRole('button', { name: /^删\s*除$/ }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('button', { name: /^删\s*除$/ }).click();
  await expect(dialog.locator('.ant-alert-error')).toContainText('2');
  expect((await page.request.get('/api/v1/admin/animes/demo')).status()).toBe(200);
});

test('字段错误保留输入，分页和空结果可恢复', async ({ page }, testInfo) => {
  const prefix = `admin-page-${testInfo.project.name}`;
  const session = await authenticate(page);
  const ids: string[] = [];
  try {
    for (let index = 0; index < 13; index += 1) {
      const id = `${prefix}-${index}`;
      const response = await page.request.post('/api/v1/admin/animes', {
        headers: writeHeaders(session.csrfToken),
        data: { id, title: `${prefix} 动漫 ${index}`, coverUrl: cover },
      });
      expect(response.status()).toBe(201);
      ids.push(id);
    }
    await page.goto('/#/admin/animes');
    const filter = page.getByRole('searchbox', { name: '筛选动漫标题' });
    await filter.fill(prefix);
    await filter.press('Enter');
    await expect(page.locator('article')).toHaveCount(12);
    await page.locator('.ant-pagination-item-2').click();
    await expect(page.locator('article')).toHaveCount(1);
    await filter.fill('没有任何匹配的标题');
    await filter.press('Enter');
    await expect(page.getByText('暂无动漫', { exact: true })).toBeVisible();
    await page.getByRole('button', { name: '新增动漫', exact: true }).click();
    await page.getByLabel('稳定 ID', { exact: true }).fill(ids[0]);
    await page.getByLabel('标题', { exact: true }).fill('重复 ID 的草稿');
    await select(page, '封面来源', '封面 URL');
    await page.getByRole('textbox', { name: '封面 URL', exact: true }).fill(cover);
    await save(page);
    await expect(page.locator('.ant-alert-error')).toContainText('id');
    await expect(page.getByLabel('标题', { exact: true })).toHaveValue('重复 ID 的草稿');
    await page.getByLabel('稳定 ID', { exact: true }).fill('含中文的不合法ID');
    await save(page);
    await expect(page.locator('.ant-alert-error')).toContainText('id');
    await expect(page.getByLabel('标题', { exact: true })).toHaveValue('重复 ID 的草稿');
  } finally {
    for (const id of ids) await cleanup(page, id);
  }
});

test('浏览器后退和刷新都保护未保存的编辑', async ({ page }, testInfo) => {
  const id = `admin-leave-${testInfo.project.name}`;
  await seed(page, id);
  try {
    await page.goto('/#/admin/animes');
    await page
      .locator('article')
      .filter({ hasText: id })
      .getByRole('button', { name: /^编\s*辑$/ })
      .click();
    await page.getByLabel('标题', { exact: true }).fill('后退刷新都要保留');
    await page.goBack();
    const dialog = page.getByRole('dialog');
    await expect(dialog).toBeVisible();
    await dialog.getByRole('button', { name: '继续编辑', exact: true }).click();
    await expect(page.getByLabel('标题', { exact: true })).toHaveValue('后退刷新都要保留');
    const unload = page.waitForEvent('dialog');
    const reload = page.reload().catch(() => null);
    const confirmation = await unload;
    expect(confirmation.type()).toBe('beforeunload');
    await confirmation.dismiss();
    await reload;
    await expect(page.getByLabel('标题', { exact: true })).toHaveValue('后退刷新都要保留');
  } finally {
    await cleanup(page, id);
  }
});

test('退出登录前确认未保存草稿，取消保持登录与输入', async ({ page }, testInfo) => {
  const id = `admin-logout-${testInfo.project.name}`;
  await seed(page, id);
  try {
    await page.goto(`/#/admin/animes/${id}/edit`);
    await page.getByLabel('标题', { exact: true }).fill('退出前需要确认的草稿');
    await page.getByRole('button', { name: '退出登录', exact: true }).click();
    const dialog = page.getByRole('dialog', { name: '离开编辑页面？', exact: true });
    await expect(dialog).toBeVisible();
    expect((await page.request.get('/api/v1/auth/session')).status()).toBe(200);
    await dialog.getByRole('button', { name: '继续编辑', exact: true }).click();
    await expect(page.getByLabel('标题', { exact: true })).toHaveValue('退出前需要确认的草稿');
    await page.getByRole('button', { name: '退出登录', exact: true }).click();
    await dialog.getByRole('button', { name: '放弃更改并离开', exact: true }).click();
    await expect(page).toHaveURL(/#\/login/);
    expect((await page.request.get('/api/v1/auth/session')).status()).toBe(401);
  } finally {
    await cleanup(page, id);
  }
});

for (const [locale, words] of Object.entries({
  'zh-CN': zhCN,
  'zh-TW': zhTW,
  'en-US': enUS,
  'ja-JP': jaJP,
})) {
  test(`${locale} 管理界面四语言、主题与窄屏布局`, async ({ page }, testInfo) => {
    const errors: string[] = [];
    page.on('pageerror', (error) => errors.push(error.message));
    await authenticate(page);
    await page.addInitScript(
      ({ locale, theme }) => {
        localStorage.setItem('app.locale', locale);
        localStorage.setItem('app.theme', theme);
      },
      { locale, theme: ['en-US', 'ja-JP'].includes(locale) ? 'dark' : 'light' },
    );
    await page.route('https://placehold.co/**', (route) =>
      route.fulfill({
        path: fileURLToPath(new URL('./fixtures/cover.svg', import.meta.url)),
        contentType: 'image/svg+xml',
      }),
    );
    await page.goto('/#/admin');
    await expect(page).toHaveURL(/#\/admin\/animes$/);
    await expect(
      page.getByRole('heading', { name: words.admin.heading, exact: true }),
    ).toBeVisible();
    await expect(page.locator('article')).toHaveCount(1);
    await page.screenshot({
      path: `output/playwright/t08/${testInfo.project.name}-${locale}-list.png`,
      fullPage: true,
    });
    for (const section of ['scenes', 'media', 'system'] as const) {
      await page
        .getByRole('navigation', { name: words.admin.navigation })
        .getByRole('link', { name: words.admin[section], exact: true })
        .click();
      await expect(
        page.getByRole('heading', {
          name: words.admin[section],
          exact: true,
        }),
      ).toBeVisible();
    }
    await page.goto('/#/admin/animes/demo/edit');
    await expect(page.getByLabel(words.admin.title, { exact: true })).toBeVisible();
    await page.screenshot({
      path: `output/playwright/t08/${testInfo.project.name}-${locale}-editor.png`,
      fullPage: true,
    });
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
    ).toBe(true);
    expect(errors).toEqual([]);
  });
}
