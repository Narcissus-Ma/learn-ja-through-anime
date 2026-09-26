import { useEffect, useState } from 'react';
import { animeService, type Anime } from '../services/anime-service';
export function useAnimeNames(ids: string[]) {
  const key = [...new Set(ids)].sort().join('\n');
  const [names, setNames] = useState<Record<string, Anime['title']>>({});
  useEffect(() => {
    const controller = new AbortController();
    void Promise.all(
      key
        .split('\n')
        .filter(Boolean)
        .map(async (id) => {
          try {
            const anime = await animeService.get(id, controller.signal);
            return [id, anime.title] as const;
          } catch {
            return [id, id] as const;
          }
        }),
    ).then((entries) => {
      if (!controller.signal.aborted) setNames(Object.fromEntries(entries));
    });
    return () => controller.abort();
  }, [key]);
  return names;
}
