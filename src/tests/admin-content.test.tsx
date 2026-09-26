import { afterEach, describe, expect, it, vi } from 'vitest';
import { useState } from 'react';
vi.mock('react-i18next', () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
import { LocalizedField } from '@/features/admin/components/localized-field';
import type { LocalizedValue } from '@/features/admin/localized-value';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MarkdownContent } from '@/components/molecules/markdown-content/markdown-content';
import { sceneService, toDraft, type Scene } from '@/features/admin/services/scene-service';
import { mediaService } from '@/features/admin/services/media-service';
import { localizedValueStatus } from '@/features/admin/localized-value';
import { setCsrfToken } from '@/services/http-client';
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  setCsrfToken(null);
});
describe('场景与素材', () => {
  it('数字集数可从零编辑成小数，文本集数保持文本', () => {
    function Episode({ initial }: { initial: LocalizedValue }) {
      const [value, setValue] = useState(initial);
      return (
        <>
          <LocalizedField name="episode" locale="zh-CN" value={value} onChange={setValue} />
          <output data-testid="raw">{JSON.stringify(value)}</output>
        </>
      );
    }
    const numeric = render(<Episode initial={{ 'zh-CN': 0, 'ja-JP': '第一話' }} />);
    fireEvent.change(screen.getByRole('spinbutton'), { target: { value: '1.5' } });
    fireEvent.blur(screen.getByRole('spinbutton'));
    expect(screen.getByTestId('raw')).toHaveTextContent('"zh-CN":1.5');
    expect(screen.getByTestId('raw')).toHaveTextContent('"ja-JP":"第一話"');
    numeric.unmount();
    render(<Episode initial="第一话" />);
    fireEvent.change(screen.getByRole('textbox'), { target: { value: '第二话' } });
    expect(screen.getByTestId('raw')).toHaveTextContent('"第二话"');
  });
  it('预览和阅读安全渲染 Markdown、GFM 和素材路径', () => {
    const { container } = render(
      <MarkdownContent>
        {
          '[危险](javascript:alert%281%29)\n\n<script>alert(1)</script>\n\n![](/media/abc)\n\n| 标题 | 值 |\n| --- | --- |\n| 一 | 二 |'
        }
      </MarkdownContent>,
    );
    expect(container.querySelector('script')).toBeNull();
    expect(container.querySelector('a')?.getAttribute('href')).not.toMatch(/^javascript:/);
    expect(container.querySelector('img')).toHaveAttribute('src', '/media/abc');
    expect(container.querySelector('table')).toBeInTheDocument();
  });
  it('保存原始多语言值与数字集数，更新携带版本，删除If-Match', async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response('{}', { status: 200 }));
    vi.stubGlobal('fetch', fetcher);
    const scene: Scene = {
      id: 's',
      animeId: 'a',
      title: { 'zh-CN': '', 'ja-JP': null },
      imageAlt: null,
      tags: [],
      episode: { 'zh-CN': 0, 'ja-JP': 2.5, 'en-US': '03' },
      description: { 'zh-CN': '', 'ja-JP': null },
      order: null,
      imageMediaId: 'm',
      imageUrl: null,
      thumbMediaId: null,
      thumbUrl: null,
      version: 8,
      createdAt: '',
      updatedAt: '',
    };
    const draft = toDraft(scene);
    await sceneService.save(draft, scene);
    const saved = JSON.parse(fetcher.mock.calls[0][1].body);
    expect(saved).toMatchObject({
      episode: scene.episode,
      description: scene.description,
      title: scene.title,
      version: 8,
    });
    expect(saved).not.toHaveProperty('id');
    expect(saved.title).not.toHaveProperty('en-US');
    fetcher.mockResolvedValue(new Response(null, { status: 204 }));
    await sceneService.remove(scene);
    expect(fetcher.mock.calls[1][1].headers.get('If-Match')).toBe('"8"');
    expect(localizedValueStatus(0, 'zh-CN').status).toBe('nonEmpty');
  });
  it('上传使用 FormData 和 CSRF，不强制 JSON Content-Type', async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response('{}', { status: 200 }));
    vi.stubGlobal('fetch', fetcher);
    setCsrfToken('csrf-test-token');
    const file = new File(['图片'], '图片.png', { type: 'image/png' });
    await mediaService.upload(file);
    const request = fetcher.mock.calls[0][1];
    expect(request.body.get('file')).toBe(file);
    expect(request.headers.has('Content-Type')).toBe(false);
    expect(request.headers.get('X-CSRF-Token')).toBe('csrf-test-token');
  });
});
