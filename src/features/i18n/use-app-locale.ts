import { useMemo } from 'react';
import { useTranslation } from 'react-i18next';

import { normalizeLocale } from './locale';

export function useAppLocale() {
  const { i18n } = useTranslation();
  return useMemo(
    () => normalizeLocale(i18n.resolvedLanguage ?? i18n.language),
    [i18n.language, i18n.resolvedLanguage],
  );
}
