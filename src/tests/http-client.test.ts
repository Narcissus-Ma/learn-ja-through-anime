import { afterEach, describe, expect, it, vi } from 'vitest';
import { authExpiredEvent, httpClient, setCsrfToken } from '@/services/http-client';
import { safeReturnTo } from '@/features/auth/return-to';
afterEach(() => {
  vi.unstubAllGlobals();
  setCsrfToken(null);
});
describe('HTTP 统一边界', () => {
  it('写请求携带内存 CSRF 和 cookie，失败不重试', async () => {
    setCsrfToken('test-csrf-token');
    const fetcher = vi.fn().mockResolvedValue(new Response('{}', { status: 503 }));
    vi.stubGlobal('fetch', fetcher);
    await expect(
      httpClient('/api/v1/admin/animes', { method: 'POST', body: '{}' }),
    ).rejects.toMatchObject({ status: 503 });
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(fetcher.mock.calls[0][1].headers.get('X-CSRF-Token')).toBe('test-csrf-token');
    expect(fetcher.mock.calls[0][1].credentials).toBe('include');
  });
  it('GET 暂时错误最多重试一次', async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response('{}', { status: 503 }));
    vi.stubGlobal('fetch', fetcher);
    await expect(httpClient('/api/v1/library/animes')).rejects.toMatchObject({ status: 503 });
    expect(fetcher).toHaveBeenCalledTimes(2);
  });
  it('401触发统一过期事件，登录失败不触发', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation(() => Promise.resolve(new Response('{}', { status: 401 }))),
    );
    const listener = vi.fn();
    window.addEventListener(authExpiredEvent, listener);
    await expect(httpClient('/api/v1/library/animes')).rejects.toMatchObject({ status: 401 });
    await expect(
      httpClient('/api/v1/auth/login', { method: 'POST', suppressUnauthorized: true }),
    ).rejects.toMatchObject({ status: 401 });
    expect(listener).toHaveBeenCalledTimes(1);
    window.removeEventListener(authExpiredEvent, listener);
  });
  it('422保留字段错误', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            error: {
              code: 'VALIDATION_ERROR',
              message: '参数错误',
              fields: [{ field: 'title', message: '必填' }],
            },
          }),
          { status: 422 },
        ),
      ),
    );
    await expect(httpClient('/api')).rejects.toMatchObject({
      code: 'VALIDATION_ERROR',
      details: [{ field: 'title', message: '必填' }],
    });
  });
  it.each([
    'https://evil.example',
    '//evil.example',
    '/\\evil.example',
    '/%2f%2fevil.example',
    '/%5cevil.example',
    '/login',
    '/login?q=a',
    '/%6cogin',
    '/login/',
    '/%0aevil',
    null,
  ])('拒绝非站内回跳 %s', (value) => expect(safeReturnTo(value)).toBe('/'));
  it('保留站内路径与搜索', () => expect(safeReturnTo('/search?q=雨')).toBe('/search?q=%E9%9B%A8'));
});

it('登录更新令牌后忽略旧请求迟到的401', async () => {
  let resolve: (response: Response) => void = () => {};
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation(
      () =>
        new Promise<Response>((done) => {
          resolve = done;
        }),
    ),
  );
  const listener = vi.fn();
  window.addEventListener(authExpiredEvent, listener);
  setCsrfToken('old-token');
  const pending = httpClient('/api/v1/library/animes');
  setCsrfToken('new-token');
  resolve(new Response('{}', { status: 401 }));
  await expect(pending).rejects.toMatchObject({ status: 401 });
  expect(listener).not.toHaveBeenCalled();
  window.removeEventListener(authExpiredEvent, listener);
});
