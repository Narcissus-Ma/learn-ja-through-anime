import { expect, type Page } from '@playwright/test';

export const testAccount = { username: '阅读测试', password: '仅供本机测试123456' };
export const origin = 'http://127.0.0.1:4173';

export async function authenticate(page: Page) {
  const response = await page.request.post('/api/v1/auth/login', {
    data: testAccount,
    headers: { Origin: origin },
  });
  expect(response.status()).toBe(200);
  return (await response.json()) as { csrfToken: string };
}
