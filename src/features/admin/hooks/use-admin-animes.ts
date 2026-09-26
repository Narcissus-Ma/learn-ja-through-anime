import { useEffect, useRef, useState } from 'react';
import { animeService, type Anime, type AnimePageResult } from '../services/anime-service';
export function useAdminAnimes() {
  const [q, setQ] = useState('');
  const [page, setPage] = useState(1);
  const [data, setData] = useState<AnimePageResult>();
  const [error, setError] = useState<unknown>();
  const [loading, setLoading] = useState(true);
  const [deleting, setDeleting] = useState(false);
  const [revision, setRevision] = useState(0);
  const busy = useRef(false);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(undefined);
    void animeService
      .list(q, page, controller.signal)
      .then((value) => {
        if (!controller.signal.aborted) setData(value);
      })
      .catch((cause) => {
        if (!controller.signal.aborted) setError(cause);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [q, page, revision]);
  async function remove(anime: Anime) {
    if (busy.current) return false;
    busy.current = true;
    setDeleting(true);
    setError(undefined);
    try {
      await animeService.remove(anime);
      if (data?.items.length === 1 && page > 1) setPage(page - 1);
      else setRevision((value) => value + 1);
      return true;
    } catch (cause) {
      setError(cause);
      return false;
    } finally {
      busy.current = false;
      setDeleting(false);
    }
  }
  return {
    q,
    setQ: (value: string) => {
      setQ(value);
      setPage(1);
    },
    page,
    setPage,
    data,
    error,
    loading,
    deleting,
    remove,
    retry: () => setRevision((value) => value + 1),
  };
}
