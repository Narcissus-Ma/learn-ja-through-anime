import { useCallback } from 'react';
import { ApiError } from '@/services/http-client';
import { useAppLocale } from '@/features/i18n';
import { contentService } from '../services/content.service';
import { useLibraryQuery } from './use-library-query';
import type { Scene, SceneNav } from '../types';
interface SceneData {
  scene: Scene | null;
  markdown: string | null;
  nav: SceneNav | null;
}
export function useScene(id: string) {
  const locale = useAppLocale();
  const load = useCallback(
    async (signal: AbortSignal) => {
      try {
        return await contentService.getSceneById(id, locale, signal);
      } catch (error) {
        if (error instanceof ApiError && error.status === 404)
          return { scene: null, markdown: null, nav: null };
        throw error;
      }
    },
    [id, locale],
  );
  const { data, ...state } = useLibraryQuery<SceneData>(load, {
    scene: null,
    markdown: null,
    nav: null,
  });
  return { ...data, ...state };
}
