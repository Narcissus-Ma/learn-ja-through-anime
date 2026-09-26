import { httpClient } from '@/services/http-client';
import type { components } from '@/types/api-contract';

export type SystemInfo = components['schemas']['SystemInfo'];
export const systemService = {
  get: (signal: AbortSignal) => httpClient<SystemInfo>('/api/v1/admin/system', { signal }),
  changePassword: (payload: components['schemas']['PasswordInput']) =>
    httpClient<void>('/api/v1/auth/password', {
      method: 'PUT',
      suppressUnauthorized: true,
      body: JSON.stringify(payload),
    }),
};
