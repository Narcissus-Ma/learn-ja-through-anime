export type LocalizedValue =
  number | string | string[] | Record<string, number | string | string[] | null> | null | undefined;

export function localizedValueStatus(value: LocalizedValue, locale: string) {
  const dictionary = value !== null && typeof value === 'object' && !Array.isArray(value);
  const raw = dictionary ? value[locale] : value;
  const status =
    raw === undefined
      ? 'missing'
      : raw === null
        ? 'null'
        : raw === '' || (Array.isArray(raw) && raw.length === 0)
          ? 'explicitEmpty'
          : 'nonEmpty';
  return { status, shared: !dictionary && value !== undefined && value !== null };
}
