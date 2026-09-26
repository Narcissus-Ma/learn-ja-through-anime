import { act, renderHook, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { useLibraryQuery } from '@/features/library/hooks/use-library-query';
import { invalidateData } from '@/services/http-client';
afterEach(() => vi.restoreAllMocks());
it('参数变更取消旧请求，即使旧请求晚到也不能覆盖当前结果', async () => {
  let resolveOld: (value: string) => void = () => {};
  let oldSignal: AbortSignal | undefined;
  const old = (signal: AbortSignal) => {
    oldSignal = signal;
    return new Promise<string>((resolve) => {
      resolveOld = resolve;
    });
  };
  const next = vi.fn().mockResolvedValue('新数据');
  const hook = renderHook(({ load }) => useLibraryQuery(load, ''), { initialProps: { load: old } });
  hook.rerender({ load: next });
  await waitFor(() => expect(hook.result.current.data).toBe('新数据'));
  expect(oldSignal?.aborted).toBe(true);
  await act(async () => resolveOld('旧数据'));
  expect(hook.result.current.data).toBe('新数据');
  hook.unmount();
});
it('focus和写成功事件重新获取数据', async () => {
  const load = vi.fn().mockResolvedValue('当前数据');
  const hook = renderHook(() => useLibraryQuery(load, ''));
  await waitFor(() => expect(hook.result.current.loading).toBe(false));
  act(() => invalidateData());
  await waitFor(() => expect(load).toHaveBeenCalledTimes(2));
  act(() => window.dispatchEvent(new Event('focus')));
  await waitFor(() => expect(load).toHaveBeenCalledTimes(3));
  hook.unmount();
});

it('切换到新资源时进入加载态，不在新地址下展示旧资源', async () => {
  const old = vi.fn().mockResolvedValue('旧场景');
  const next = vi.fn(() => new Promise<string>(() => {}));
  const hook = renderHook(({ load }) => useLibraryQuery(load, ''), { initialProps: { load: old } });
  await waitFor(() => expect(hook.result.current.loading).toBe(false));
  hook.rerender({ load: next });
  expect(hook.result.current.loading).toBe(true);
  hook.unmount();
});

it('新资源失败后重试保持加载态，不恢复之前资源的数据视图', async () => {
  const old = vi.fn().mockResolvedValue('旧场景');
  const next = vi.fn().mockRejectedValue(new Error('暂时失败'));
  const hook = renderHook(({ load }) => useLibraryQuery(load, ''), { initialProps: { load: old } });
  await waitFor(() => expect(hook.result.current.data).toBe('旧场景'));
  hook.rerender({ load: next });
  await waitFor(() => expect(hook.result.current.error).toBe('暂时失败'));
  next.mockImplementation(() => new Promise<string>(() => {}));
  act(() => hook.result.current.refetch());
  expect(hook.result.current.loading).toBe(true);
  hook.unmount();
});
