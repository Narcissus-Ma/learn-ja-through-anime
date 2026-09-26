import { useCallback, useEffect, useRef, useState } from 'react';
import { ApiError, dataChangedEvent } from '@/services/http-client';
interface QueryState<T> {
  source: (signal: AbortSignal) => Promise<T>;
  data: T;
  loading: boolean;
  error: string | null;
}
export function useLibraryQuery<T>(load: (signal: AbortSignal) => Promise<T>, initial: T) {
  const [state, setState] = useState<QueryState<T>>({
    source: load,
    data: initial,
    loading: true,
    error: null,
  });
  const [revision, setRevision] = useState(0);
  const generation = useRef(0);
  const refetch = useCallback(() => setRevision((value) => value + 1), []);
  useEffect(() => {
    window.addEventListener('focus', refetch);
    window.addEventListener(dataChangedEvent, refetch);
    return () => {
      window.removeEventListener('focus', refetch);
      window.removeEventListener(dataChangedEvent, refetch);
    };
  }, [refetch]);
  useEffect(() => {
    const controller = new AbortController();
    const current = ++generation.current;
    setState((previous) => ({
      ...previous,
      loading: previous.loading || previous.error !== null,
      error: null,
    }));
    void load(controller.signal)
      .then((data) => {
        if (!controller.signal.aborted && current === generation.current)
          setState({ source: load, data, loading: false, error: null });
      })
      .catch((error) => {
        if (error instanceof ApiError && error.status === 401) return;
        if (!controller.signal.aborted && current === generation.current)
          setState((previous) => ({
            ...previous,
            source: load,
            loading: false,
            error:
              error instanceof ApiError && error.status === 401
                ? null
                : error instanceof Error
                  ? error.message
                  : String(error),
          }));
      });
    return () => controller.abort();
  }, [load, revision]);
  return {
    data: state.data,
    loading: state.loading || state.source !== load,
    error: state.source === load ? state.error : null,
    refetch,
  };
}
