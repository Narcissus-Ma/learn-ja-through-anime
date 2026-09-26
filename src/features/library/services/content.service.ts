import { defaultLocale, type AppLocale } from '@/features/i18n/locale';
import { httpClient } from '@/services/http-client';
import type { components } from '@/types/api-contract';
import type { Anime, Scene } from '../types';
type Schemas = components['schemas'];
export function adaptAnime(record: Schemas['AnimeRead']): Anime {
  return {
    ...record,
    coverUrl: record.coverUrl ?? '',
    summary: record.summary ?? undefined,
    tags: record.tags ?? undefined,
  };
}
export function adaptScene(record: Schemas['SceneSummary']): Scene {
  return {
    ...record,
    imageUrl: record.imageUrl ?? '',
    thumbUrl: record.thumbUrl ?? undefined,
    title: record.title ?? undefined,
    imageAlt: record.imageAlt ?? undefined,
    tags: record.tags ?? undefined,
    episode: record.episode ?? undefined,
    order: record.order ?? undefined,
  };
}
const query = (locale: AppLocale) => `locale=${encodeURIComponent(locale)}`;
export const contentService = {
  async getAnimes(locale: AppLocale = defaultLocale, signal?: AbortSignal) {
    const data = await httpClient<Schemas['Items_AnimeRead_']>(
      `/api/v1/library/animes?${query(locale)}`,
      { signal },
    );
    return data.items.map(adaptAnime);
  },
  async getAnimeById(id: string, locale: AppLocale = defaultLocale, signal?: AbortSignal) {
    return adaptAnime(
      await httpClient<Schemas['AnimeRead']>(
        `/api/v1/library/animes/${encodeURIComponent(id)}?${query(locale)}`,
        { signal },
      ),
    );
  },
  async getScenesByAnime(id: string, locale: AppLocale = defaultLocale, signal?: AbortSignal) {
    const data = await httpClient<Schemas['Items_SceneSummary_']>(
      `/api/v1/library/animes/${encodeURIComponent(id)}/scenes?${query(locale)}`,
      { signal },
    );
    return data.items.map(adaptScene);
  },
  async getSceneById(id: string, locale: AppLocale = defaultLocale, signal?: AbortSignal) {
    const data = await httpClient<Schemas['SceneDetail']>(
      `/api/v1/library/scenes/${encodeURIComponent(id)}?${query(locale)}`,
      { signal },
    );
    return {
      scene: { ...adaptScene(data), description: data.description ?? undefined },
      markdown: data.description,
      nav: { prevSceneId: data.prevSceneId, nextSceneId: data.nextSceneId },
    };
  },
  async search(q: string, locale: AppLocale = defaultLocale, signal?: AbortSignal) {
    const data = await httpClient<Schemas['Items_SceneSummary_']>(
      `/api/v1/library/search?q=${encodeURIComponent(q)}&${query(locale)}`,
      { signal },
    );
    return data.items.map(adaptScene);
  },
};
