import { useCallback } from 'react';
import { useAppLocale } from '@/features/i18n';
import { contentService } from '../services/content.service';
import { useLibraryQuery } from './use-library-query';
import type { Scene } from '../types';
export function useSearch(query: string) {
  const locale = useAppLocale();
  const load = useCallback(
    (signal: AbortSignal) =>
      query.trim() ? contentService.search(query, locale, signal) : Promise.resolve([]),
    [query, locale],
  );
  return useLibraryQuery<Scene[]>(load, []);
}
