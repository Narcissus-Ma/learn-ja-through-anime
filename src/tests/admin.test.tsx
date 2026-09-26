import { act, renderHook, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import {
  animeService,
  isDraftDirty,
  toDraft,
  type Anime,
} from '@/features/admin/services/anime-service';
import { useAnimeEditor } from '@/features/admin/hooks/use-anime-editor';
import { useAdminAnimes } from '@/features/admin/hooks/use-admin-animes';
import { ApiError } from '@/services/http-client';
const anime: Anime = {
  id: '作品',
  title: { 'ja-JP': '作品', 'zh-CN': '', 'en-US': null },
  summary: null,
  tags: ['共同'],
  coverUrl: null,
  coverMediaId: null,
  version: 3,
  createdAt: '2026-09-21T00:00:00Z',
  updatedAt: '2026-09-21T00:00:00Z',
  sceneCount: 0,
};
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});
it('序列化保留通用值、缺失翻译、null和显式空值，并携带版本', async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify(anime), { status: 200 }));
  vi.stubGlobal('fetch', fetcher);
  const draft = toDraft(anime);
  await animeService.save(draft, anime);
  const body = JSON.parse(fetcher.mock.calls[0][1].body);
  expect(body.title).toEqual(anime.title);
  expect(body.tags).toEqual(['共同']);
  expect(body.summary).toBeNull();
  expect(body.version).toBe(3);
  expect(body).not.toHaveProperty('id');
  expect(body.title).not.toHaveProperty('zh-TW');
});
it('缺失字段不序列化，显式空字符串和空数组不会丢失', async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response(JSON.stringify(anime), { status: 200 }));
  vi.stubGlobal('fetch', fetcher);
  await animeService.save({ id: '新作', title: '', tags: [] }, null);
  expect(JSON.parse(fetcher.mock.calls[0][1].body)).toEqual({ id: '新作', title: '', tags: [] });
});
it('删除携带带引号的乐观锁版本', async () => {
  const fetcher = vi.fn().mockResolvedValue(new Response(null, { status: 204 }));
  vi.stubGlobal('fetch', fetcher);
  await animeService.remove(anime);
  expect(fetcher.mock.calls[0][1].headers.get('If-Match')).toBe('"3"');
});
it('dirty区分missing、null和空值，恢复原值后清除', () => {
  const draft = toDraft(anime);
  expect(isDraftDirty(draft, toDraft(anime))).toBe(false);
  expect(isDraftDirty({ ...draft, summary: '' }, draft)).toBe(true);
  expect(isDraftDirty({ ...draft, summary: undefined }, draft)).toBe(true);
});
it.each([401, 409, 422, 0])('保存失败 %s 保留输入和原始版本', async (status) => {
  vi.spyOn(animeService, 'get').mockResolvedValue(anime);
  vi.spyOn(animeService, 'save').mockRejectedValue(new ApiError(status, 'ERROR', '错误'));
  const hook = renderHook(() => useAnimeEditor(anime.id));
  await waitFor(() => expect(hook.result.current.loading).toBe(false));
  act(() => hook.result.current.setDraft((previous) => ({ ...previous, title: '草稿' })));
  await act(async () => hook.result.current.save());
  expect(hook.result.current.draft.title).toBe('草稿');
  expect(hook.result.current.original?.version).toBe(3);
  expect(hook.result.current.dirty).toBe(true);
  expect(hook.result.current.error).toBeInstanceOf(ApiError);
});
it('提交锁阻止同一帧重复保存，成功后更新版本且清除dirty', async () => {
  vi.spyOn(animeService, 'get').mockResolvedValue(anime);
  let finish: (value: Anime) => void = () => {};
  const save = vi.spyOn(animeService, 'save').mockImplementation(
    () =>
      new Promise((resolve) => {
        finish = resolve;
      }),
  );
  const hook = renderHook(() => useAnimeEditor(anime.id));
  await waitFor(() => expect(hook.result.current.loading).toBe(false));
  act(() => {
    void hook.result.current.save();
    void hook.result.current.save();
  });
  expect(save).toHaveBeenCalledTimes(1);
  await act(async () => finish({ ...anime, version: 4 }));
  expect(hook.result.current.original?.version).toBe(4);
  expect(hook.result.current.dirty).toBe(false);
});
it('编辑草稿不因窗口focus被服务器数据覆盖', async () => {
  const get = vi.spyOn(animeService, 'get').mockResolvedValue(anime);
  const hook = renderHook(() => useAnimeEditor(anime.id));
  await waitFor(() => expect(hook.result.current.loading).toBe(false));
  act(() => {
    hook.result.current.setDraft((previous) => ({ ...previous, title: '草稿' }));
    window.dispatchEvent(new Event('focus'));
  });
  expect(get).toHaveBeenCalledTimes(1);
  expect(hook.result.current.draft.title).toBe('草稿');
});
it('列表筛选取消旧请求，迟到响应不能覆盖新列表', async () => {
  let old: (value: {
    items: Anime[];
    page: number;
    pageSize: number;
    total: number;
  }) => void = () => {};
  let signal: AbortSignal | undefined;
  vi.spyOn(animeService, 'list')
    .mockImplementationOnce((_q, _page, s) => {
      signal = s;
      return new Promise((resolve) => {
        old = resolve;
      });
    })
    .mockResolvedValue({ items: [], page: 1, pageSize: 12, total: 0 });
  const hook = renderHook(() => useAdminAnimes());
  act(() => hook.result.current.setQ('新筛选'));
  await waitFor(() => expect(hook.result.current.loading).toBe(false));
  expect(signal?.aborted).toBe(true);
  await act(async () => old({ items: [anime], page: 1, pageSize: 12, total: 1 }));
  expect(hook.result.current.data?.items).toEqual([]);
});

it('完整度区分所有存储状态，并标识四语言共享的通用值', async () => {
  const { localizedValueStatus } = await import('@/features/admin/localized-value');
  for (const locale of ['zh-CN', 'zh-TW', 'en-US', 'ja-JP']) {
    expect(localizedValueStatus(undefined, locale)).toEqual({ status: 'missing', shared: false });
    expect(localizedValueStatus(null, locale)).toEqual({ status: 'null', shared: false });
    expect(localizedValueStatus('', locale)).toEqual({ status: 'explicitEmpty', shared: true });
    expect(localizedValueStatus([], locale)).toEqual({ status: 'explicitEmpty', shared: true });
    expect(localizedValueStatus('作品', locale)).toEqual({ status: 'nonEmpty', shared: true });
  }
  const dictionary = { 'zh-CN': '', 'zh-TW': [], 'ja-JP': null };
  expect(localizedValueStatus(dictionary, 'zh-CN').status).toBe('explicitEmpty');
  expect(localizedValueStatus(dictionary, 'zh-TW').status).toBe('explicitEmpty');
  expect(localizedValueStatus(dictionary, 'ja-JP').status).toBe('null');
  expect(localizedValueStatus(dictionary, 'en-US').status).toBe('missing');
  expect(localizedValueStatus({ 'ja-JP': ['タグ'] }, 'ja-JP')).toEqual({
    status: 'nonEmpty',
    shared: false,
  });
});
