import React, { useMemo, useState } from 'react';
import {
  Button,
  Alert,
  Breadcrumb,
  Col,
  Empty,
  Input,
  Row,
  Select,
  Skeleton,
  Tag,
  Typography,
} from 'antd';
import { useTranslation } from 'react-i18next';
import { useNavigate, useParams } from 'react-router-dom';

import { SceneCard } from '@/components/molecules/scene-card';
import { RemoteImage } from '@/components/atoms/remote-image';
import { useAppLocale } from '@/features/i18n';
import { useAnime } from '@/features/library/hooks/use-anime';
import { resolveImageUrl } from '@/utils/resolve-image-url';

import styles from './anime-page.module.less';

export function AnimePage() {
  const { t } = useTranslation();
  const locale = useAppLocale();
  const { animeId } = useParams();
  const navigate = useNavigate();

  const { loading, error, refetch, data: loaded } = useAnime(animeId ?? '');

  const [q, setQ] = useState('');
  const [tag, setTag] = useState<string | null>(null);

  const tags = useMemo(() => {
    const set = new Set<string>();
    for (const s of loaded.scenes) for (const t of s.tags ?? []) set.add(t);
    return Array.from(set).sort((a, b) => a.localeCompare(b, locale));
  }, [loaded.scenes, locale]);

  const filtered = useMemo(() => {
    const qq = q.trim().toLowerCase();
    return loaded.scenes.filter((s) => {
      if (tag && !(s.tags ?? []).includes(tag)) return false;
      if (!qq) return true;
      return (
        (s.title ?? '').toLowerCase().includes(qq) ||
        (s.tags ?? []).some((t) => t.toLowerCase().includes(qq))
      );
    });
  }, [loaded.scenes, q, tag]);

  if (!animeId) return null;

  if (loading) {
    return <Skeleton active />;
  }

  if (error) {
    return (
      <Alert
        type="error"
        showIcon
        message={t('common.loadFailed')}
        description={error}
        action={<Button onClick={refetch}>{t('auth.retry')}</Button>}
      />
    );
  }

  if (!loaded.anime) {
    return <Empty description={t('anime.notFound')} className={styles.empty} />;
  }

  return (
    <div className={styles.root}>
      <Breadcrumb
        items={[
          { title: <a onClick={() => navigate('/')}>{t('anime.breadcrumbHome')}</a> },
          { title: loaded.anime.title },
        ]}
      />

      <div className={styles.header}>
        <div className={styles.coverWrap}>
          <RemoteImage
            className={styles.cover}
            src={resolveImageUrl(loaded.anime.coverUrl)}
            alt={loaded.anime.title}
          />
        </div>
        <div className={styles.meta}>
          <Typography.Title level={3} className={styles.title}>
            {loaded.anime.title}
          </Typography.Title>
          {loaded.anime.summary ? (
            <Typography.Paragraph className={styles.summary}>
              {loaded.anime.summary}
            </Typography.Paragraph>
          ) : null}
          <div className={styles.metaRow}>
            <Typography.Text className={styles.muted}>
              {t('anime.sceneCount', { count: loaded.scenes.length })}
            </Typography.Text>
          </div>
          {loaded.anime.tags?.length ? (
            <div className={styles.tags}>
              {loaded.anime.tags.map((t) => (
                <Tag key={t} className={styles.animeTag}>
                  {t}
                </Tag>
              ))}
            </div>
          ) : null}
        </div>
      </div>

      <div className={styles.filters}>
        <Input
          allowClear
          value={q}
          placeholder={t('anime.sceneFilterPlaceholder')}
          onChange={(e) => setQ(e.target.value)}
        />
        <Select
          allowClear
          value={tag}
          placeholder={t('anime.tagFilterPlaceholder')}
          onChange={(v) => setTag(v ?? null)}
          options={tags.map((t) => ({ value: t, label: t }))}
        />
      </div>

      {!filtered.length ? (
        <Empty description={t('anime.emptyScene')} className={styles.empty} />
      ) : (
        <Row gutter={[14, 14]}>
          {filtered.map((s) => (
            <Col key={s.id} xs={24} sm={12} md={8} lg={8}>
              <SceneCard scene={s} />
            </Col>
          ))}
        </Row>
      )}
    </div>
  );
}
