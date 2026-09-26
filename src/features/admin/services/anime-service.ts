import { httpClient } from '@/services/http-client';
import type { components } from '@/types/api-contract';
type AnimeSchema = components['schemas']['AnimeAdmin'];
export interface Anime extends AnimeSchema {
  id: string;
}
type DraftSchema = components['schemas']['AnimeCreate'];
export interface AnimeDraft extends DraftSchema {
  id?: string;
}
type PageSchema = components['schemas']['PageResult_AnimeAdmin_'];
export interface AnimePageResult extends PageSchema {
  items: Anime[];
}
const base = '/api/v1/admin/animes';
export const animeService = {
  list: (q: string, page: number, signal: AbortSignal) =>
    httpClient<AnimePageResult>(
      `${base}?${new URLSearchParams({ q, page: String(page), pageSize: '12' })}`,
      { signal },
    ),
  get: (id: string, signal: AbortSignal) =>
    httpClient<Anime>(`${base}/${encodeURIComponent(id)}`, { signal }),
  save: (draft: AnimeDraft, original: Anime | null) => {
    const { id, ...fields } = draft;
    return httpClient<Anime>(original ? `${base}/${encodeURIComponent(original.id)}` : base, {
      method: original ? 'PUT' : 'POST',
      body: JSON.stringify(original ? { ...fields, version: original.version } : { ...fields, id }),
    });
  },
  remove: (anime: Anime) =>
    httpClient<void>(`${base}/${encodeURIComponent(anime.id)}`, {
      method: 'DELETE',
      headers: { 'If-Match': `"${anime.version}"` },
    }),
};
export function toDraft(anime: Anime): AnimeDraft {
  return {
    id: anime.id,
    title: anime.title,
    summary: anime.summary,
    tags: anime.tags,
    coverUrl: anime.coverUrl,
    coverMediaId: anime.coverMediaId,
  };
}
export function isDraftDirty(draft: AnimeDraft, initial: AnimeDraft) {
  return JSON.stringify(draft) !== JSON.stringify(initial);
}
