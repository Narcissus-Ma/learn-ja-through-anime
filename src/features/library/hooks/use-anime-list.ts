import { useEffect, useMemo, useState } from 'react';

import { useAppLocale } from '@/features/i18n';
import { contentService } from '@/features/library/services/content.service';
import type { Anime, Scene } from '@/features/library/types';

type State = {
  animes: Anime[];
  scenes: Scene[];
  loading: boolean;
  error: string | null;
};

export function useAnimeList(query: string) {
  const locale = useAppLocale();
  const [state, setState] = useState<State>({
    animes: [],
    scenes: [],
    loading: true,
    error: null,
  });

  useEffect(() => {
    let cancelled = false;
    setState((s) => ({ ...s, loading: true, error: null }));

    Promise.all([contentService.getAnimes(locale), contentService.getScenes(locale)])
      .then(([animes, scenes]) => {
        if (cancelled) return;
        setState({ animes, scenes, loading: false, error: null });
      })
      .catch((e) => {
        if (cancelled) return;
        setState((s) => ({
          ...s,
          loading: false,
          error: e instanceof Error ? e.message : String(e),
        }));
      });

    return () => {
      cancelled = true;
    };
  }, [locale]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return state.animes;
    return state.animes.filter((a) => a.title.toLowerCase().includes(q));
  }, [query, state.animes]);

  const sceneCountByAnimeId = useMemo(() => {
    const map = new Map<string, number>();
    for (const s of state.scenes) {
      map.set(s.animeId, (map.get(s.animeId) ?? 0) + 1);
    }
    return map;
  }, [state.scenes]);

  return {
    ...state,
    animes: filtered,
    sceneCountByAnimeId,
  };
}
