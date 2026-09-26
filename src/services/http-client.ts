import type { components } from '@/types/api-contract';

export const authExpiredEvent = 'app:auth-expired';
export const dataChangedEvent = 'app:data-changed';
let authGeneration = 0;
let csrfToken: string | null = null;
export function setCsrfToken(token: string | null) {
  if (csrfToken !== token) authGeneration += 1;
  csrfToken = token;
}
export function invalidateData() {
  window.dispatchEvent(new Event(dataChangedEvent));
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details?: unknown,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}
interface RequestOptions extends RequestInit {
  suppressUnauthorized?: boolean;
}
export async function httpClient<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { suppressUnauthorized, ...init } = options;
  const requestGeneration = authGeneration;
  const method = (init.method ?? 'GET').toUpperCase();
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData))
    headers.set('Content-Type', 'application/json');
  if (!['GET', 'HEAD', 'OPTIONS'].includes(method) && csrfToken)
    headers.set('X-CSRF-Token', csrfToken);
  for (let attempt = 0; ; attempt += 1) {
    let response: Response;
    try {
      response = await fetch(path, {
        ...init,
        method,
        headers,
        credentials: 'include',
        cache: 'no-store',
      });
    } catch (error) {
      if (init.signal?.aborted) throw error;
      if (method === 'GET' && attempt < 1) continue;
      throw new ApiError(0, 'NETWORK_ERROR', 'NETWORK_ERROR');
    }
    if (!response.ok) {
      if (method === 'GET' && attempt < 1 && [502, 503, 504].includes(response.status)) continue;
      const body = (await response.json().catch(() => null)) as
        components['schemas']['ErrorResponse'] | null;
      const error = new ApiError(
        response.status,
        body?.error?.code ?? 'HTTP_ERROR',
        body?.error?.message ?? `HTTP ${response.status}`,
        body?.error?.fields,
      );
      if (response.status === 401 && !suppressUnauthorized && requestGeneration === authGeneration)
        window.dispatchEvent(new Event(authExpiredEvent));
      throw error;
    }
    if (method !== 'GET' && !path.startsWith('/api/v1/auth/')) invalidateData();
    return response.status === 204 ? (undefined as T) : ((await response.json()) as T);
  }
}
