import { useEffect, useRef, useState } from 'react';
import { mediaService, type MediaPageResult } from '../services/media-service';
export function useAdminMedia() {
  const [page, setPage] = useState(1);
  const [unused, setUnused] = useState(false);
  const [data, setData] = useState<MediaPageResult>();
  const [error, setError] = useState<unknown>();
  const [loading, setLoading] = useState(true);
  const [writing, setWriting] = useState(false);
  const [revision, setRevision] = useState(0);
  const busy = useRef(false);
  const retry = () => setRevision((value) => value + 1);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(undefined);
    void mediaService
      .list(page, unused, controller.signal)
      .then((value) => {
        if (!controller.signal.aborted) {
          setData(value);
          if (value.items.length === 0 && page > 1)
            setPage(Math.max(1, Math.ceil(value.total / 12)));
        }
      })
      .catch((cause) => {
        if (!controller.signal.aborted) setError(cause);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [page, unused, revision]);
  async function write<T>(action: () => Promise<T>) {
    if (busy.current) return;
    busy.current = true;
    setWriting(true);
    setError(undefined);
    try {
      const result = await action();
      retry();
      return { result };
    } catch (cause) {
      setError(cause);
    } finally {
      busy.current = false;
      setWriting(false);
    }
  }
  return {
    page,
    setPage,
    unused,
    setUnused: (value: boolean) => {
      setUnused(value);
      setPage(1);
    },
    data,
    error,
    loading,
    writing,
    retry,
    upload: (file: File) =>
      write(async () => {
        const media = await mediaService.upload(file);
        setPage(1);
        setUnused(false);
        return media;
      }),
    remove: (id: string) => write(() => mediaService.remove(id)),
  };
}
