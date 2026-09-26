import { useCallback } from 'react';
import { ApiError } from '@/services/http-client';
import { useAppLocale } from '@/features/i18n';
import { contentService } from '../services/content.service';
import { useLibraryQuery } from './use-library-query';
import type { Anime, Scene } from '../types';
interface AnimeData {
  anime: Anime | null;
  scenes: Scene[];
}
export function useAnime(id: string) {
  const locale = useAppLocale();
  const load = useCallback(
    async (signal: AbortSignal) => {
      try {
        const [anime, scenes] = await Promise.all([
          contentService.getAnimeById(id, locale, signal),
          contentService.getScenesByAnime(id, locale, signal),
        ]);
        return { anime, scenes };
      } catch (error) {
        if (error instanceof ApiError && error.status === 404) return { anime: null, scenes: [] };
        throw error;
      }
    },
    [id, locale],
  );
  return useLibraryQuery<AnimeData>(load, { anime: null, scenes: [] });
}
