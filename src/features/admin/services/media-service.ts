import { httpClient } from '@/services/http-client';
import type { components } from '@/types/api-contract';
export type Media = components['schemas']['MediaOutput'];
export type MediaPageResult = components['schemas']['PageResult_MediaOutput_'];
const base = '/api/v1/admin/media';
export const mediaService = {
  list: (page: number, unused: boolean, signal: AbortSignal) =>
    httpClient<MediaPageResult>(
      `${base}?${new URLSearchParams({ page: String(page), pageSize: '12', unused: String(unused) })}`,
      { signal },
    ),
  upload: (file: File) => {
    const body = new FormData();
    body.append('file', file);
    return httpClient<Media>(base, { method: 'POST', body });
  },
  remove: (id: string) =>
    httpClient<void>(`${base}/${encodeURIComponent(id)}`, { method: 'DELETE' }),
};
