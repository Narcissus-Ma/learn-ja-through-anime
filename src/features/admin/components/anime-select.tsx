import { useEffect, useState } from 'react';
import { Button, Select } from 'antd';
import { useTranslation } from 'react-i18next';
import { useAppLocale } from '@/features/i18n/use-app-locale';
import { animeService, type Anime } from '../services/anime-service';
import { AdminError } from './admin-error';
interface Props {
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
  filter?: boolean;
}
export function AnimeSelect({ value, onChange, disabled, filter }: Props) {
  const { t } = useTranslation();
  const locale = useAppLocale();
  const [q, setQ] = useState('');
  const [page, setPage] = useState(1);
  const [items, setItems] = useState<Anime[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<unknown>();
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(undefined);
    void animeService
      .list(q, page, controller.signal)
      .then((result) => {
        if (!controller.signal.aborted) {
          setItems((previous) => (page === 1 ? result.items : [...previous, ...result.items]));
          setTotal(result.total);
        }
      })
      .catch((cause) => {
        if (!controller.signal.aborted) setError(cause);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [q, page, revision]);
  return (
    <>
      <Select
        id={filter ? 'scene-filter-anime' : 'scene-anime'}
        aria-label={t(filter ? 'admin.filterAnime' : 'admin.animeId')}
        showSearch
        allowClear={filter}
        disabled={disabled}
        loading={loading}
        value={value || undefined}
        style={{ width: '100%', minWidth: 200 }}
        filterOption={false}
        onSearch={(query) => {
          setQ(query);
          setPage(1);
        }}
        onChange={(next) => onChange(next ?? '')}
        options={items.map((anime) => ({
          value: anime.id,
          label: `${typeof anime.title === 'string' ? anime.title : (anime.title?.[locale] ?? anime.id)} · ${anime.id}`,
        }))}
        popupRender={(menu) => (
          <>
            {menu}
            {items.length < total && (
              <Button
                disabled={loading}
                onClick={() => {
                  if (error) setRevision((previous) => previous + 1);
                  else setPage((previous) => previous + 1);
                }}
              >
                {t('admin.moreAnimes')}
              </Button>
            )}
          </>
        )}
      />
      <AdminError error={error} retry={() => setRevision((previous) => previous + 1)} />
    </>
  );
}
