import zhCN from '../src/features/i18n/locales/zh-CN/common.json' with { type: 'json' };
import zhTW from '../src/features/i18n/locales/zh-TW/common.json' with { type: 'json' };
import enUS from '../src/features/i18n/locales/en-US/common.json' with { type: 'json' };
import jaJP from '../src/features/i18n/locales/ja-JP/common.json' with { type: 'json' };
import { expect, test, type Page, type Locator } from '@playwright/test';
import { fileURLToPath } from 'node:url';
import { authenticate, origin, testAccount } from './auth-helpers';

const fixture = fileURLToPath(new URL('./fixtures/protected-media.png', import.meta.url));
const headers = (token: string) => ({ Origin: origin, 'X-CSRF-Token': token });

async function select(page: Page, label: string, option: string) {
  await page
    .locator('.ant-select')
    .filter({ has: page.getByRole('combobox', { name: label, exact: true }) })
    .click();
  await page.locator('.ant-select-item-option-content').getByText(option, { exact: false }).click();
}
async function chooseMedia(page: Page, url: string) {
  await page
    .getByRole('dialog')
    .locator('article')
    .filter({ has: page.locator(`img[src="${url}"]`) })
    .getByRole('button', { name: '选择素材', exact: true })
    .click();
}
async function save(page: Page) {
  await page.getByRole('button', { name: /保\s*存$/ }).click();
  await expect(page.getByText('保存成功', { exact: true })).toBeVisible();
}
async function upload(page: Page, within: Page | Locator = page) {
  const result = page.waitForResponse(
    (response) =>
      response.url().endsWith('/api/v1/admin/media') && response.request().method() === 'POST',
  );
  await within.getByLabel('上传图片', { exact: true }).setInputFiles(fixture);
  const response = await result;
  expect(response.status()).toBe(201);
  return (await response.json()) as { id: string; url: string; originalName: string };
}
async function seedAnime(page: Page, id: string, token: string) {
  expect(
    (
      await page.request.post('/api/v1/admin/animes', {
        headers: headers(token),
        data: { id, title: id, coverUrl: 'https://example.com/cover.png' },
      })
    ).status(),
  ).toBe(201);
}
async function seedScene(page: Page, id: string, animeId: string, token: string) {
  expect(
    (
      await page.request.post('/api/v1/admin/scenes', {
        headers: headers(token),
        data: {
          id,
          animeId,
          title: { 'zh-CN': '原始场景', 'ja-JP': null },
          imageUrl: 'https://example.com/scene.png',
          episode: { 'zh-CN': 0, 'ja-JP': '第一话', 'en-US': null },
          tags: { 'zh-CN': [], 'ja-JP': null },
          description: { 'zh-CN': '原始笔记', 'ja-JP': '', 'en-US': null },
          order: 0,
        },
      })
    ).status(),
  ).toBe(201);
}
async function cleanup(page: Page, animes: string[], scenes: string[], media: string[]) {
  const session = await authenticate(page);
  for (const [kind, ids] of [
    ['scenes', scenes],
    ['animes', animes],
  ] as const) {
    for (const id of ids) {
      const get = await page.request.get(`/api/v1/admin/${kind}/${id}`);
      if (get.status() === 404) continue;
      expect(get.status()).toBe(200);
      const record = await get.json();
      expect(
        (
          await page.request.delete(`/api/v1/admin/${kind}/${id}`, {
            headers: { ...headers(session.csrfToken), 'If-Match': `"${record.version}"` },
          })
        ).status(),
      ).toBe(204);
    }
  }
  for (const id of media) {
    const response = await page.request.delete(`/api/v1/admin/media/${id}`, {
      headers: headers(session.csrfToken),
    });
    expect([204, 404]).toContain(response.status());
  }
}

test.beforeEach(async ({ page }) => {
  page.setDefaultTimeout(8000);
  await page.addInitScript(() => {
    if (!localStorage.getItem('app.locale')) localStorage.setItem('app.locale', 'zh-CN');
  });
});

test('建动漫、上传主图与正文图片、写多语言笔记、搜索阅读及再次修改', async ({ page }, testInfo) => {
  const animeId = `t09-anime-${testInfo.project.name}`;
  const sceneId = `t09-scene-${testInfo.project.name}`;
  const media: string[] = [];
  await authenticate(page);
  try {
    await page.goto('/#/admin/animes/new');
    await page.getByLabel('稳定 ID', { exact: true }).fill(animeId);
    await page.getByLabel('标题', { exact: true }).fill('T09 学习动漫');
    await select(page, '封面来源', '封面 URL');
    await page
      .getByRole('textbox', { name: '封面 URL', exact: true })
      .fill('https://example.com/cover.png');
    await save(page);
    await page.getByRole('link', { name: '添加场景', exact: true }).click();
    await page.getByLabel('稳定 ID', { exact: true }).fill(sceneId);
    await page.getByRole('button', { name: '选择主图素材', exact: true }).click();
    const picker = page.getByRole('dialog');
    const main = await upload(page, picker);
    media.push(main.id);
    await chooseMedia(page, main.url);
    await expect(picker).not.toBeVisible();
    await page.getByLabel('笔记正文', { exact: true }).fill('仅正文独有T09关键词\n\n**语法学习**');
    await page.getByRole('button', { name: '插入素材图片', exact: true }).click();
    const note = await upload(page, page.getByRole('dialog'));
    media.push(note.id);
    await chooseMedia(page, note.url);
    await page.getByRole('button', { name: '选择缩略图素材', exact: true }).click();
    await chooseMedia(page, note.url);
    await expect(page.getByLabel('笔记正文', { exact: true })).toHaveValue(
      new RegExp(`/media/${note.id}`),
    );
    await expect(page.getByRole('region', { name: 'Markdown 预览' })).toContainText('语法学习');
    await page.getByRole('tab', { name: 'ja-JP', exact: true }).click();
    await page.getByLabel('笔记正文', { exact: true }).fill('日本語のノート');
    await page.getByRole('tab', { name: 'zh-CN', exact: true }).click();
    await save(page);
    const stored = await (await page.request.get(`/api/v1/admin/scenes/${sceneId}`)).json();
    expect(stored.animeId).toBe(animeId);
    expect(stored.description['ja-JP']).toBe('日本語のノート');
    expect(stored.description['zh-CN']).toContain(`/media/${note.id}`);
    expect(stored.imageMediaId).toBe(main.id);
    expect(stored.imageUrl).toBeNull();
    expect(stored.thumbMediaId).toBe(note.id);
    await page.goto(`/#/admin/animes/${animeId}/edit`);
    await select(page, '封面来源', '封面素材 ID');
    await page.getByRole('button', { name: '选择封面素材', exact: true }).click();
    await chooseMedia(page, main.url);
    await save(page);
    const anime = await (await page.request.get(`/api/v1/admin/animes/${animeId}`)).json();
    expect(anime.coverMediaId).toBe(main.id);
    expect(anime.coverUrl).toBeNull();
    await page.goto('/#/search?q=仅正文独有T09关键词');
    await expect(page.locator('main .ant-card')).toHaveCount(1);
    await page.goto(`/#/scene/${sceneId}`);
    await expect(page.getByText('语法学习', { exact: true })).toBeVisible();
    await expect(page.locator(`main img[src="${note.url}"]`)).toBeVisible();
    await page.goto(`/#/admin/scenes/${sceneId}/edit`);
    await page.getByLabel('笔记正文', { exact: true }).fill('修改后的笔记T09');
    await save(page);
    await page.goto(`/#/scene/${sceneId}`);
    await expect(page.getByText('修改后的笔记T09', { exact: true })).toBeVisible();
  } finally {
    await cleanup(page, [animeId], [sceneId], media);
  }
});

test('移动场景更新计数、原值保真、冲突保留草稿且可重新加载', async ({
  page,
  context,
}, testInfo) => {
  const first = `t09-first-${testInfo.project.name}`;
  const second = `t09-second-${testInfo.project.name}`;
  const id = `t09-move-${testInfo.project.name}`;
  const session = await authenticate(page);
  await seedAnime(page, first, session.csrfToken);
  await seedAnime(page, second, session.csrfToken);
  await seedScene(page, id, first, session.csrfToken);
  const other = await context.newPage();
  try {
    await page.goto(`/#/admin/scenes/${id}/edit`);
    await other.goto(`/#/admin/scenes/${id}/edit`);
    await expect(other.getByLabel('笔记正文', { exact: true })).toHaveValue('原始笔记');
    await select(page, '所属动漫', second);
    await page.getByLabel('集数', { exact: true }).fill('1.5');
    await save(page);
    const stored = await (await page.request.get(`/api/v1/admin/scenes/${id}`)).json();
    expect(stored.episode).toEqual({ 'zh-CN': 1.5, 'ja-JP': '第一话', 'en-US': null });
    expect(stored.description).toEqual({ 'zh-CN': '原始笔记', 'ja-JP': '', 'en-US': null });
    expect(stored.tags).toEqual({ 'zh-CN': [], 'ja-JP': null });
    expect(
      (await (await page.request.get(`/api/v1/admin/animes/${first}`)).json()).sceneCount,
    ).toBe(0);
    expect(
      (await (await page.request.get(`/api/v1/admin/animes/${second}`)).json()).sceneCount,
    ).toBe(1);
    await other.getByLabel('笔记正文', { exact: true }).fill('不能丢失的冲突草稿');
    await other.getByRole('button', { name: /保\s*存$/ }).click();
    await expect(other.locator('.ant-alert-error')).toBeVisible();
    await expect(other.getByLabel('笔记正文', { exact: true })).toHaveValue('不能丢失的冲突草稿');
    await other.getByRole('button', { name: '重新加载', exact: true }).click();
    await other.getByRole('dialog').getByRole('button', { name: '重新加载', exact: true }).click();
    await expect(other.getByLabel('笔记正文', { exact: true })).toHaveValue('原始笔记');
  } finally {
    await other.close();
    await cleanup(page, [first, second], [id], []);
  }
});

test('素材上传失败可重试，主图与Markdown引用均受保护，取消草稿留下素材可清理', async ({
  page,
}, testInfo) => {
  const animeId = `t09-media-anime-${testInfo.project.name}`;
  const sceneId = `t09-media-scene-${testInfo.project.name}`;
  const session = await authenticate(page);
  const media: string[] = [];
  await seedAnime(page, animeId, session.csrfToken);
  await seedScene(page, sceneId, animeId, session.csrfToken);
  try {
    await page.goto('/#/admin/media');
    const invalid = page.waitForResponse(
      (response) =>
        response.url().endsWith('/api/v1/admin/media') && response.request().method() === 'POST',
    );
    await page.getByLabel('上传图片', { exact: true }).setInputFiles({
      name: '伪造图片.png',
      mimeType: 'image/png',
      buffer: Buffer.from('这不是图片'),
    });
    expect((await invalid).status()).toBe(422);
    await expect(page.locator('.ant-alert-error')).toBeVisible();
    const main = await upload(page);
    media.push(main.id);
    const note = await upload(page);
    media.push(note.id);
    const original = await (await page.request.get(`/api/v1/admin/scenes/${sceneId}`)).json();
    const editable = Object.fromEntries(
      Object.entries(original).filter(([key]) => !['id', 'createdAt', 'updatedAt'].includes(key)),
    );
    expect(
      (
        await page.request.put(`/api/v1/admin/scenes/${sceneId}`, {
          headers: headers(session.csrfToken),
          data: {
            ...editable,
            imageUrl: null,
            imageMediaId: main.id,
            description: { 'zh-CN': `![笔记图片](${note.url})` },
          },
        })
      ).status(),
    ).toBe(200);
    await page.reload();
    for (const id of media) {
      const card = page.locator('article').filter({ has: page.locator(`img[src="/media/${id}"]`) });
      await expect(card).toContainText(sceneId);
      await expect(card.getByRole('button', { name: /删\s*除$/ })).toBeDisabled();
      expect(
        (
          await page.request.delete(`/api/v1/admin/media/${id}`, {
            headers: headers(session.csrfToken),
          })
        ).status(),
      ).toBe(409);
    }
    await page.goto(`/#/admin/scenes/new?animeId=${animeId}`);
    await page.getByLabel('稳定 ID', { exact: true }).fill(`discard-${sceneId}`);
    await page.getByRole('button', { name: '选择主图素材', exact: true }).click();
    const unused = await upload(page, page.getByRole('dialog'));
    media.push(unused.id);
    await chooseMedia(page, unused.url);
    await page
      .getByRole('navigation', { name: '管理导航' })
      .getByRole('link', { name: '素材', exact: true })
      .click();
    await page
      .getByRole('dialog', { name: '离开编辑页面？' })
      .getByRole('button', { name: '放弃更改并离开', exact: true })
      .click();
    await page.getByRole('checkbox', { name: '仅未引用', exact: true }).check();
    const card = page.locator('article').filter({ has: page.locator(`img[src="${unused.url}"]`) });
    await expect(card).toBeVisible();
    await expect(
      page.locator('article').filter({ has: page.locator(`img[src="${main.url}"]`) }),
    ).toHaveCount(0);
    await card.getByRole('button', { name: /删\s*除$/ }).click();
    await page
      .getByRole('dialog')
      .getByRole('button', { name: /删\s*除$/ })
      .click();
    await expect(card).toHaveCount(0);
  } finally {
    await cleanup(page, [animeId], [sceneId], media);
  }
});

test('场景保存失败与会话过期保留正文，空笔记可保存并删除', async ({ page }, testInfo) => {
  const animeId = `t09-empty-anime-${testInfo.project.name}`;
  const sceneId = `t09-empty-scene-${testInfo.project.name}`;
  const session = await authenticate(page);
  await seedAnime(page, animeId, session.csrfToken);
  await seedScene(page, sceneId, animeId, session.csrfToken);
  try {
    await page.goto(`/#/admin/scenes/${sceneId}/edit`);
    await page.getByLabel('笔记正文', { exact: true }).fill('失败后仍在的正文');
    let fail = true;
    await page.route(`**/api/v1/admin/scenes/${sceneId}`, (route) => {
      if (route.request().method() !== 'PUT' || !fail) return route.continue();
      return route.fulfill({
        status: 503,
        contentType: 'application/json',
        body: JSON.stringify({
          error: { code: 'STORAGE_UNAVAILABLE', message: '临时不可用', requestId: '场景测试' },
        }),
      });
    });
    await page.getByRole('button', { name: /保\s*存$/ }).click();
    await expect(page.locator('.ant-alert-error')).toBeVisible();
    await expect(page.getByLabel('笔记正文', { exact: true })).toHaveValue('失败后仍在的正文');
    expect(
      (
        await page.request.post('/api/v1/auth/logout', { headers: headers(session.csrfToken) })
      ).status(),
    ).toBe(204);
    await page.evaluate(() => window.dispatchEvent(new Event('focus')));
    const login = page.getByRole('dialog', { name: '会话已过期', exact: true });
    await login.getByLabel('用户名', { exact: true }).fill(testAccount.username);
    await login.getByLabel('密码', { exact: true }).fill(testAccount.password);
    await login.getByRole('button', { name: /登\s*录$/ }).click();
    await expect(login).not.toBeVisible();
    await expect(page.getByLabel('笔记正文', { exact: true })).toHaveValue('失败后仍在的正文');
    fail = false;
    await page.getByLabel('笔记正文', { exact: true }).fill('');
    await save(page);
    await page.goto(`/#/scene/${sceneId}`);
    await expect(page.getByText('尚未填写描述', { exact: true })).toBeVisible();
    await page.goto('/#/admin/scenes');
    const card = page.locator('article').filter({ hasText: sceneId });
    await card.getByRole('button', { name: /删\s*除$/ }).click();
    await page
      .getByRole('dialog')
      .getByRole('button', { name: /删\s*除$/ })
      .click();
    await expect(card).toHaveCount(0);
    await page.goto(`/#/scene/${sceneId}`);
    await expect(page.getByText('找不到该场景', { exact: true })).toBeVisible();
  } finally {
    await cleanup(page, [animeId], [sceneId], []);
  }
});

test('场景动漫和标题标签筛选、分页、排序值及阅读导航更新', async ({ page }, testInfo) => {
  const animeId = `t09-list-${testInfo.project.name}`;
  const ids: string[] = [];
  const session = await authenticate(page);
  await seedAnime(page, animeId, session.csrfToken);
  try {
    for (let index = 0; index < 13; index += 1) {
      const id = `${animeId}-${index}`;
      expect(
        (
          await page.request.post('/api/v1/admin/scenes', {
            headers: headers(session.csrfToken),
            data: {
              id,
              animeId,
              title: `${animeId} 场景${index}`,
              tags: ['筛选特有标签'],
              order: index,
              imageUrl: 'https://example.com/image.png',
            },
          })
        ).status(),
      ).toBe(201);
      ids.push(id);
    }
    await page.goto('/#/admin/scenes');
    await select(page, '按动漫 ID 筛选', animeId);
    await expect(page.locator('article')).toHaveCount(12);
    await page.locator('.ant-pagination-item-2').click();
    await expect(page.locator('article')).toHaveCount(1);
    const filter = page.getByRole('searchbox', { name: '筛选场景标题或标签', exact: true });
    await filter.fill('筛选特有标签');
    await filter.press('Enter');
    await expect(page.locator('article')).toHaveCount(12);
    await filter.fill(`${animeId} 场景12`);
    await filter.press('Enter');
    await expect(page.locator('article')).toHaveCount(1);
    await page.getByRole('button', { name: /编\s*辑$/ }).click();
    await page.getByRole('spinbutton', { name: '排序', exact: true }).fill('-1');
    await save(page);
    const read = await (await page.request.get(`/api/v1/library/animes/${animeId}/scenes`)).json();
    expect(read.items[0].id).toBe(ids[12]);
    const detail = await (await page.request.get(`/api/v1/library/scenes/${ids[12]}`)).json();
    expect(detail.prevSceneId).toBeNull();
    expect(detail.nextSceneId).toBe(ids[0]);
  } finally {
    await cleanup(page, [animeId], ids, []);
  }
});

for (const [locale, words] of Object.entries({
  'zh-CN': zhCN,
  'zh-TW': zhTW,
  'en-US': enUS,
  'ja-JP': jaJP,
})) {
  for (const theme of ['light', 'dark']) {
    test(`${locale} ${theme} 场景素材界面和安全预览`, async ({ page }, testInfo) => {
      await authenticate(page);
      const errors: string[] = [];
      page.on('pageerror', (error) => errors.push(error.message));
      await page.addInitScript(
        ({ locale, theme }) => {
          localStorage.setItem('app.locale', locale);
          localStorage.setItem('app.theme', theme);
        },
        { locale, theme },
      );
      await page.route('https://placehold.co/**', (route) =>
        route.fulfill({
          path: fileURLToPath(new URL('./fixtures/scene.svg', import.meta.url)),
          contentType: 'image/svg+xml',
        }),
      );
      await page.goto('/#/admin/scenes');
      await expect(page.locator('article')).toHaveCount(2);
      await expect(page.locator('.ant-spin-spinning')).toHaveCount(0);
      await page.screenshot({
        path: `output/playwright/t09/${testInfo.project.name}-${locale}-${theme}-scenes.png`,
        fullPage: true,
        animations: 'disabled',
      });
      await page.goto('/#/admin/scenes/demo-scene-01/edit');
      await expect(page.getByLabel(words.admin.description, { exact: true })).toBeVisible();
      const preview = page.getByRole('region', { name: words.admin.preview });
      await expect(preview).toBeVisible();
      await page.screenshot({
        path: `output/playwright/t09/${testInfo.project.name}-${locale}-${theme}-editor.png`,
        fullPage: true,
        animations: 'disabled',
      });
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
      ).toBe(true);
      await page
        .getByLabel(words.admin.description, { exact: true })
        .fill(
          '[测试](javascript:alert%281%29)\n\n<script>alert(1)</script>\n\n| A | B |\n| --- | --- |\n| 1 | 2 |',
        );
      expect(await preview.locator('a').getAttribute('href')).not.toMatch(/^javascript:/);
      await expect(preview.locator('script')).toHaveCount(0);
      await expect(preview.locator('table')).toBeVisible();
      await page
        .getByRole('navigation', { name: words.admin.navigation })
        .getByRole('link', { name: words.admin.media, exact: true })
        .click();
      await page
        .getByRole('dialog')
        .getByRole('button', { name: words.admin.leave, exact: true })
        .click();
      await expect(page.getByLabel(words.admin.upload, { exact: true })).toBeVisible();
      await expect(page.locator('.ant-spin-spinning')).toHaveCount(0);
      await page.screenshot({
        path: `output/playwright/t09/${testInfo.project.name}-${locale}-${theme}-media.png`,
        fullPage: true,
        animations: 'disabled',
      });
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth),
      ).toBe(true);
      expect(errors).toEqual([]);
    });
  }
}
