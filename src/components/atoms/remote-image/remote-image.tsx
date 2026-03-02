import React, { useMemo, useState } from 'react';

type Props = React.ImgHTMLAttributes<HTMLImageElement> & {
  fallbackSrc?: string;
};

function svgDataUrl(svg: string) {
  return `data:image/svg+xml;charset=UTF-8,${encodeURIComponent(svg)}`;
}

const DEFAULT_FALLBACK = svgDataUrl(`
<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675" viewBox="0 0 1200 675">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#2F6FEB" stop-opacity="0.18"/>
      <stop offset="1" stop-color="#FF7A45" stop-opacity="0.14"/>
    </linearGradient>
  </defs>
  <rect width="1200" height="675" fill="rgba(16,24,40,0.06)"/>
  <rect x="36" y="36" width="1128" height="603" rx="18" fill="url(#g)"/>
  <g fill="rgba(16,24,40,0.55)">
    <rect x="84" y="470" width="420" height="18" rx="9"/>
    <rect x="84" y="508" width="320" height="14" rx="7" opacity="0.75"/>
  </g>
</svg>
`);

export function RemoteImage({ fallbackSrc, src, alt, ...rest }: Props) {
  const finalFallback = useMemo(() => fallbackSrc ?? DEFAULT_FALLBACK, [fallbackSrc]);
  const [failed, setFailed] = useState(false);

  const resolvedSrc = failed ? finalFallback : src;

  return (
    <img
      {...rest}
      src={resolvedSrc}
      alt={alt}
      loading={rest.loading ?? 'lazy'}
      onError={(e) => {
        setFailed(true);
        rest.onError?.(e);
      }}
    />
  );
}
