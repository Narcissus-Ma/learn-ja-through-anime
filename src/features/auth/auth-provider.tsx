import { useCallback, useEffect, useRef, useState, type PropsWithChildren } from 'react';
import { AuthContext, type AuthState, type Credentials, type Session } from './auth-context';
import {
  ApiError,
  authExpiredEvent,
  httpClient,
  invalidateData,
  setCsrfToken,
} from '@/services/http-client';

export function AuthProvider({ children }: PropsWithChildren) {
  const [status, setStatus] = useState<AuthState['status']>('loading');
  const [session, setSession] = useState<Session | null>(null);
  const generation = useRef(0);
  const logoutGuard = useRef<(() => Promise<boolean>) | null>(null);
  const logoutBusy = useRef(false);
  const registerLogoutGuard = useCallback((guard: () => Promise<boolean>) => {
    logoutGuard.current = guard;
    return () => {
      if (logoutGuard.current === guard) logoutGuard.current = null;
    };
  }, []);
  const accept = useCallback((next: Session) => {
    setCsrfToken(next.csrfToken);
    setSession(next);
    setStatus('authenticated');
  }, []);
  const probe = useCallback(async () => {
    const current = ++generation.current;
    try {
      const next = await httpClient<Session>('/api/v1/auth/session', {
        suppressUnauthorized: true,
      });
      if (current === generation.current) accept(next);
    } catch (error) {
      if (current !== generation.current) return;
      if (error instanceof ApiError && error.status === 401) setCsrfToken(null);
      setStatus((previous) => {
        if (error instanceof ApiError && error.status === 401)
          return previous === 'authenticated' || previous === 'expired' ? 'expired' : 'anonymous';
        return previous === 'authenticated' || previous === 'expired' ? previous : 'error';
      });
    }
  }, [accept]);
  useEffect(() => {
    void probe();
    return () => {
      generation.current += 1;
    };
  }, [probe]);
  useEffect(() => {
    const expire = () => {
      generation.current += 1;
      setCsrfToken(null);
      setStatus((state) => (state === 'authenticated' ? 'expired' : state));
    };
    window.addEventListener(authExpiredEvent, expire);
    return () => window.removeEventListener(authExpiredEvent, expire);
  }, []);
  useEffect(() => {
    if (status !== 'authenticated') return;
    const check = () => {
      void probe();
    };
    window.addEventListener('focus', check);
    const remaining = session ? Date.parse(session.expiresAt) - Date.now() : 0;
    const timer = window.setTimeout(check, Math.max(0, Math.min(remaining, 2147483647)));
    return () => {
      window.removeEventListener('focus', check);
      window.clearTimeout(timer);
    };
  }, [status, session, probe]);
  const login = useCallback(
    async (credentials: Credentials) => {
      const next = await httpClient<Session>('/api/v1/auth/login', {
        method: 'POST',
        body: JSON.stringify(credentials),
        suppressUnauthorized: true,
      });
      generation.current += 1;
      accept(next);
      invalidateData();
    },
    [accept],
  );
  const logout = useCallback(async () => {
    if (logoutBusy.current) return;
    logoutBusy.current = true;
    try {
      if (logoutGuard.current && !(await logoutGuard.current())) return;
      try {
        await httpClient<void>('/api/v1/auth/logout', {
          method: 'POST',
          suppressUnauthorized: true,
        });
      } catch (error) {
        if (!(error instanceof ApiError && error.status === 401)) throw error;
      }
      generation.current += 1;
      setCsrfToken(null);
      setSession(null);
      setStatus('anonymous');
      invalidateData();
    } finally {
      logoutBusy.current = false;
    }
  }, []);
  return (
    <AuthContext.Provider value={{ status, session, login, logout, probe, registerLogoutGuard }}>
      {children}
    </AuthContext.Provider>
  );
}
