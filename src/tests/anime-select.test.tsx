import { afterEach, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { AnimeSelect } from '@/features/admin/components/anime-select';
import { animeService, type Anime } from '@/features/admin/services/anime-service';
vi.mock('react-i18next', () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock('@/features/i18n/use-app-locale', () => ({ useAppLocale: () => 'zh-CN' }));
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});
it('加载更多失败后重试当前页，不跳页、不重复已有选项', async () => {
  const anime = (id: string): Anime => ({
    id,
    title: id,
    summary: null,
    tags: null,
    coverUrl: null,
    coverMediaId: null,
    version: 1,
    sceneCount: 0,
    createdAt: '',
    updatedAt: '',
  });
  const list = vi
    .spyOn(animeService, 'list')
    .mockResolvedValueOnce({ items: [anime('第一页')], total: 3, page: 1, pageSize: 12 })
    .mockRejectedValueOnce(new Error('失败'))
    .mockResolvedValueOnce({ items: [anime('第二页')], total: 3, page: 2, pageSize: 12 })
    .mockResolvedValueOnce({ items: [anime('第三页')], total: 3, page: 3, pageSize: 12 });
  render(<AnimeSelect value="" onChange={() => undefined} />);
  await waitFor(() => expect(list).toHaveBeenCalledTimes(1));
  fireEvent.mouseDown(screen.getByRole('combobox'));
  const more = await screen.findByRole('button', { name: 'admin.moreAnimes' });
  await waitFor(() => expect(more).toBeEnabled());
  fireEvent.click(more);
  await screen.findByText('admin.failed');
  await waitFor(() => expect(more).toBeEnabled());
  fireEvent.click(more);
  await waitFor(() => expect(list).toHaveBeenCalledTimes(3));
  expect(list.mock.calls.map((call) => call[1])).toEqual([1, 2, 2]);
  await waitFor(() => expect(more).toBeEnabled());
  expect(document.querySelectorAll('.ant-select-item-option-content')).toHaveLength(2);
  fireEvent.click(more);
  await waitFor(() => expect(list).toHaveBeenCalledTimes(4));
  expect(list.mock.calls.map((call) => call[1])).toEqual([1, 2, 2, 3]);
  await waitFor(() =>
    expect(document.querySelectorAll('.ant-select-item-option-content')).toHaveLength(3),
  );
});
