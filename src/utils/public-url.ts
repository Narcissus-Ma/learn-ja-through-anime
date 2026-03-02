export function publicUrl(path: string) {
  const baseUrl = import.meta.env.BASE_URL || '/';
  const base = baseUrl.endsWith('/') ? baseUrl : `${baseUrl}/`;
  const cleaned = path.replace(/^\/+/, '');
  return `${base}${cleaned}`;
}
