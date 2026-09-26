import { afterEach, describe, expect, it, vi } from 'vitest';
import { contentService } from '@/features/library/services/content.service';
import { resolveImageUrl } from '@/utils/resolve-image-url';
afterEach(() => vi.unstubAllGlobals());
const response = (body: unknown) => new Response(JSON.stringify(body), { status: 200 });
describe('真实内容 API', () => {
  it('动漫列表采用服务端本地化和计数，每次读取最新数据', async () => {
    const fetcher = vi.fn().mockResolvedValue(
      response({
        items: [
          {
            id: 'a',
            title: '标题',
            coverUrl: '/media/a.webp',
            summary: null,
            tags: null,
            sceneCount: 3,
          },
        ],
      }),
    );
    vi.stubGlobal('fetch', fetcher);
    const list = await contentService.getAnimes('ja-JP');
    expect(list[0]).toMatchObject({ sceneCount: 3, coverUrl: '/media/a.webp' });
    fetcher.mockResolvedValue(response({ items: [] }));
    expect(await contentService.getAnimes('ja-JP')).toEqual([]);
    expect(fetcher).toHaveBeenCalledWith(
      '/api/v1/library/animes?locale=ja-JP',
      expect.objectContaining({ credentials: 'include' }),
    );
  });
  it('场景详情一次获取正文和导航', async () => {
    const fetcher = vi.fn().mockResolvedValue(
      response({
        id: 's',
        animeId: 'a',
        imageUrl: null,
        description: '正文',
        prevSceneId: 'p',
        nextSceneId: null,
      }),
    );
    vi.stubGlobal('fetch', fetcher);
    expect(await contentService.getSceneById('s')).toMatchObject({
      markdown: '正文',
      nav: { prevSceneId: 'p', nextSceneId: null },
    });
    expect(fetcher).toHaveBeenCalledTimes(1);
  });
  it('搜索发送 q 和 locale，支持取消', async () => {
    const fetcher = vi.fn().mockResolvedValue(response({ items: [] }));
    vi.stubGlobal('fetch', fetcher);
    const signal = new AbortController().signal;
    await contentService.search('雨 & 晴', 'zh-TW', signal);
    expect(fetcher).toHaveBeenCalledWith(
      '/api/v1/library/search?q=%E9%9B%A8%20%26%20%E6%99%B4&locale=zh-TW',
      expect.objectContaining({ signal }),
    );
  });
  it('本地素材不拼接外部图片地址', () => {
    vi.stubEnv('VITE_IMAGE_BASE_URL', 'https://外部.example');
    expect(resolveImageUrl('/media/image.webp')).toBe('/media/image.webp');
    vi.unstubAllEnvs();
  });
});
