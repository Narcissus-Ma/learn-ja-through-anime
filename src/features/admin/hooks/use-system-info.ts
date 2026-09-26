import { useEffect, useState } from 'react';
import { systemService, type SystemInfo } from '../services/system-service';
export function useSystemInfo() {
  const [data, setData] = useState<SystemInfo>();
  const [error, setError] = useState<unknown>();
  const [loading, setLoading] = useState(true);
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(undefined);
    void systemService
      .get(controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) setData(result);
      })
      .catch((cause) => {
        if (!controller.signal.aborted) setError(cause);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [revision]);
  return { data, error, loading, reload: () => setRevision((value) => value + 1) };
}
