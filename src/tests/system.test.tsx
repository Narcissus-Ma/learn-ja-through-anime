import { act, renderHook, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { useSystemInfo } from '@/features/admin/hooks/use-system-info';
import { systemService, type SystemInfo } from '@/features/admin/services/system-service';
import { authExpiredEvent, setCsrfToken } from '@/services/http-client';
const data: SystemInfo = {
  appVersion: '0.1.0',
  databaseVersion: 'importing',
  counts: { animes: 1, scenes: 2, media: 0 },
  mediaBytes: 0,
  lastBackup: null,
};
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  setCsrfToken(null);
});
it('刷新取消旧状态请求，晚到数据不覆盖最新状态', async () => {
  let finish: (value: SystemInfo) => void = () => {};
  let signal: AbortSignal | undefined;
  vi.spyOn(systemService, 'get')
    .mockImplementationOnce((s) => {
      signal = s;
      return new Promise((resolve) => {
        finish = resolve;
      });
    })
    .mockResolvedValue({ ...data, mediaBytes: 42 });
  const hook = renderHook(() => useSystemInfo());
  act(() => hook.result.current.reload());
  await waitFor(() => expect(hook.result.current.data?.mediaBytes).toBe(42));
  expect(signal?.aborted).toBe(true);
  await act(async () => finish(data));
  expect(hook.result.current.data?.mediaBytes).toBe(42);
});
it('状态失败后可重试恢复，不要求整页刷新', async () => {
  vi.spyOn(systemService, 'get')
    .mockRejectedValueOnce(new Error('临时不可用'))
    .mockResolvedValue(data);
  const hook = renderHook(() => useSystemInfo());
  await waitFor(() => expect(hook.result.current.error).toBeInstanceOf(Error));
  act(() => hook.result.current.reload());
  await waitFor(() => expect(hook.result.current.data).toEqual(data));
  expect(hook.result.current.error).toBeUndefined();
});
it('错误旧密码的401由表单探测区分，不直接误判会话过期且不重放改密', async () => {
  const fetcher = vi.fn().mockResolvedValue(
    new Response(
      JSON.stringify({
        error: { code: 'UNAUTHENTICATED', message: '认证失败', requestId: '测试' },
      }),
      { status: 401 },
    ),
  );
  vi.stubGlobal('fetch', fetcher);
  setCsrfToken('csrf-test-token');
  const expired = vi.fn();
  window.addEventListener(authExpiredEvent, expired);
  try {
    await expect(
      systemService.changePassword({
        currentPassword: '错误密码',
        newPassword: '新的测试密码123456',
      }),
    ).rejects.toMatchObject({ status: 401 });
    expect(fetcher).toHaveBeenCalledTimes(1);
    expect(expired).not.toHaveBeenCalled();
    expect(fetcher.mock.calls[0][1].headers.get('X-CSRF-Token')).toBe('csrf-test-token');
  } finally {
    window.removeEventListener(authExpiredEvent, expired);
  }
});
