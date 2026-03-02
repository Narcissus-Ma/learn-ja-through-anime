export function resolveImageUrl(url?: string | null) {
  if (!url) return undefined;
  if (/^(https?:)?\/\//i.test(url)) return url;
  if (/^(data:|blob:)/i.test(url)) return url;

  const base = import.meta.env.VITE_IMAGE_BASE_URL;
  if (!base) return url;

  return `${base.replace(/\/+$/, '')}/${url.replace(/^\/+/, '')}`;
}
