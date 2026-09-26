import { act, renderHook, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { AuthProvider } from '@/features/auth/auth-provider';
import { useAuth } from '@/features/auth/auth-context';
import { authExpiredEvent } from '@/services/http-client';
afterEach(() => vi.unstubAllGlobals());
const session = {
  username: '测试用户',
  csrfToken: 'token',
  expiresAt: new Date(Date.now() + 3600000).toISOString(),
};
it('启动探测、过期保留会话、重新登录恢复和退出清除', async () => {
  const fetcher = vi
    .fn()
    .mockImplementation(() => Promise.resolve(new Response(JSON.stringify(session))));
  vi.stubGlobal('fetch', fetcher);
  const hook = renderHook(() => useAuth(), { wrapper: AuthProvider });
  await waitFor(() => expect(hook.result.current.status).toBe('authenticated'));
  act(() => window.dispatchEvent(new Event(authExpiredEvent)));
  expect(hook.result.current.status).toBe('expired');
  expect(hook.result.current.session?.username).toBe('测试用户');
  await act(async () => hook.result.current.login({ username: '测试用户', password: '密码' }));
  expect(hook.result.current.status).toBe('authenticated');
  fetcher.mockResolvedValue(new Response(null, { status: 204 }));
  await act(async () => hook.result.current.logout());
  expect(hook.result.current.status).toBe('anonymous');
  expect(hook.result.current.session).toBeNull();
  hook.unmount();
});
it('初次401进入匿名，已认证后的focus401进入过期', async () => {
  const fetcher = vi
    .fn()
    .mockImplementation(() => Promise.resolve(new Response('{}', { status: 401 })));
  vi.stubGlobal('fetch', fetcher);
  const hook = renderHook(() => useAuth(), { wrapper: AuthProvider });
  await waitFor(() => expect(hook.result.current.status).toBe('anonymous'));
  fetcher.mockImplementation(() => Promise.resolve(new Response(JSON.stringify(session))));
  await act(async () => hook.result.current.login({ username: '测试用户', password: '密码' }));
  fetcher.mockImplementation(() => Promise.resolve(new Response('{}', { status: 401 })));
  act(() => window.dispatchEvent(new Event('focus')));
  await waitFor(() => expect(hook.result.current.status).toBe('expired'));
  hook.unmount();
});

it('过期事件之后旧会话探测晚到不能关闭重新登录弹窗', async () => {
  let resolveProbe: (response: Response) => void = () => {};
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(new Response(JSON.stringify(session)))
    .mockImplementation(
      () =>
        new Promise<Response>((resolve) => {
          resolveProbe = resolve;
        }),
    );
  vi.stubGlobal('fetch', fetcher);
  const hook = renderHook(() => useAuth(), { wrapper: AuthProvider });
  await waitFor(() => expect(hook.result.current.status).toBe('authenticated'));
  act(() => window.dispatchEvent(new Event('focus')));
  act(() => window.dispatchEvent(new Event(authExpiredEvent)));
  await act(async () => resolveProbe(new Response(JSON.stringify(session))));
  expect(hook.result.current.status).toBe('expired');
  hook.unmount();
});

it('退出守卫取消时保留会话，确认后才发送退出请求，等待确认期间禁止重复退出', async () => {
  const fetcher = vi
    .fn()
    .mockImplementation(() => Promise.resolve(new Response(JSON.stringify(session))));
  vi.stubGlobal('fetch', fetcher);
  const hook = renderHook(() => useAuth(), { wrapper: AuthProvider });
  await waitFor(() => expect(hook.result.current.status).toBe('authenticated'));
  let approve: (value: boolean) => void = () => {};
  const guard = vi.fn(
    () =>
      new Promise<boolean>((resolve) => {
        approve = resolve;
      }),
  );
  const unregister = hook.result.current.registerLogoutGuard(guard);
  let pending: Promise<void> = Promise.resolve();
  act(() => {
    pending = hook.result.current.logout();
    void hook.result.current.logout();
  });
  expect(guard).toHaveBeenCalledTimes(1);
  expect(fetcher).toHaveBeenCalledTimes(1);
  await act(async () => {
    approve(false);
    await pending;
  });
  expect(hook.result.current.status).toBe('authenticated');
  expect(fetcher).toHaveBeenCalledTimes(1);
  act(() => {
    pending = hook.result.current.logout();
  });
  fetcher.mockResolvedValue(new Response(null, { status: 204 }));
  await act(async () => {
    approve(true);
    await pending;
  });
  expect(hook.result.current.status).toBe('anonymous');
  expect(fetcher).toHaveBeenCalledTimes(2);
  unregister();
});

it('编辑器退出保护在保存中拒绝退出，取消确认保留草稿和会话', async () => {
  const { useLogoutProtection } = await import('@/features/admin/hooks/use-logout-protection');
  const fetcher = vi
    .fn()
    .mockImplementation(() => Promise.resolve(new Response(JSON.stringify(session))));
  vi.stubGlobal('fetch', fetcher);
  const hook = renderHook(
    ({ saving }) => ({ auth: useAuth(), protection: useLogoutProtection(true, saving) }),
    { wrapper: AuthProvider, initialProps: { saving: true } },
  );
  await waitFor(() => expect(hook.result.current.auth.status).toBe('authenticated'));
  await act(async () => hook.result.current.auth.logout());
  expect(fetcher).toHaveBeenCalledTimes(1);
  expect(hook.result.current.protection.pending).toBe(false);
  hook.rerender({ saving: false });
  let pending: Promise<void> = Promise.resolve();
  act(() => {
    pending = hook.result.current.auth.logout();
  });
  expect(hook.result.current.protection.pending).toBe(true);
  await act(async () => {
    hook.result.current.protection.confirm(false);
    await pending;
  });
  expect(hook.result.current.auth.status).toBe('authenticated');
  expect(fetcher).toHaveBeenCalledTimes(1);
});
