import { createContext, useContext } from 'react';
import type { components } from '@/types/api-contract';
export type Session = components['schemas']['SessionOutput'];
export type Credentials = components['schemas']['LoginInput'];
export interface AuthState {
  status: 'loading' | 'anonymous' | 'authenticated' | 'expired' | 'error';
  session: Session | null;
  login: (credentials: Credentials) => Promise<void>;
  logout: () => Promise<void>;
  registerLogoutGuard: (guard: () => Promise<boolean>) => () => void;
  probe: () => Promise<void>;
}
export const AuthContext = createContext<AuthState | null>(null);
export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error('缺少认证上下文');
  return value;
}
