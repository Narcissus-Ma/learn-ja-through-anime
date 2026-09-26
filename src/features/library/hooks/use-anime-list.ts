import { useCallback, useMemo } from 'react';
import { useAppLocale } from '@/features/i18n';
import { contentService } from '../services/content.service';
import { useLibraryQuery } from './use-library-query';
import type { Anime } from '../types';
export function useAnimeList(query: string) {
  const locale = useAppLocale();
  const load = useCallback(
    (signal: AbortSignal) => contentService.getAnimes(locale, signal),
    [locale],
  );
  const { data, ...state } = useLibraryQuery<Anime[]>(load, []);
  const animes = useMemo(
    () => data.filter((anime) => anime.title.toLowerCase().includes(query.trim().toLowerCase())),
    [data, query],
  );
  const sceneCountByAnimeId = useMemo(
    () => new Map(data.map((anime) => [anime.id, anime.sceneCount ?? 0])),
    [data],
  );
  return { ...state, animes, sceneCountByAnimeId };
}
