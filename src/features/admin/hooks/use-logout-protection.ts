import { useEffect, useRef, useState } from 'react';
import { useAuth } from '@/features/auth/auth-context';

export function useLogoutProtection(dirty: boolean, saving: boolean) {
  const { registerLogoutGuard } = useAuth();
  const [pending, setPending] = useState(false);
  const resolve = useRef<((approved: boolean) => void) | null>(null);
  useEffect(() => {
    const unregister = registerLogoutGuard(() => {
      if (saving) return Promise.resolve(false);
      if (!dirty) return Promise.resolve(true);
      setPending(true);
      return new Promise<boolean>((done) => {
        resolve.current = done;
      });
    });
    return () => {
      unregister();
      resolve.current?.(false);
      resolve.current = null;
      setPending(false);
    };
  }, [dirty, saving, registerLogoutGuard]);
  function confirm(approved: boolean) {
    if (saving && approved) return;
    resolve.current?.(approved);
    resolve.current = null;
    setPending(false);
  }
  return { pending, confirm };
}
