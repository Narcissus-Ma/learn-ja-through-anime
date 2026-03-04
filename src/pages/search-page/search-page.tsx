import React, { useEffect, useMemo, useState } from 'react';
import { Alert, Col, Empty, Input, Row, Skeleton, Typography } from 'antd';
import { useTranslation } from 'react-i18next';
import { useNavigate, useSearchParams } from 'react-router-dom';

import { SceneCard } from '@/components/molecules/scene-card';
import { useAppLocale } from '@/features/i18n';
import { contentService } from '@/features/library';
import type { Scene } from '@/features/library/types';

import styles from './search-page.module.less';

export function SearchPage() {
  const { t } = useTranslation();
  const locale = useAppLocale();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const q0 = searchParams.get('q') ?? '';
  const [q, setQ] = useState(q0);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [scenes, setScenes] = useState<Scene[]>([]);

  useEffect(() => {
    setQ(q0);
  }, [q0]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);

    contentService
      .getScenes(locale)
      .then((data) => {
        if (cancelled) return;
        setScenes(data);
        setLoading(false);
      })
      .catch((e) => {
        if (cancelled) return;
        setError(e instanceof Error ? e.message : String(e));
        setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [locale]);

  const filtered = useMemo(() => {
    const qq = q0.trim().toLowerCase();
    if (!qq) return [];
    return scenes.filter((s) => {
      const title = (s.title ?? '').toLowerCase();
      const tags = (s.tags ?? []).join(' ').toLowerCase();
      return title.includes(qq) || tags.includes(qq);
    });
  }, [q0, scenes]);

  if (loading) return <Skeleton active />;
  if (error) return <Alert type="error" showIcon message={t('common.loadFailed')} description={error} />;

  return (
    <div className={styles.root}>
      <Typography.Title level={3} className={styles.title}>
        {t('searchPage.title')}
      </Typography.Title>
      <Input.Search
        value={q}
        placeholder={t('searchPage.inputPlaceholder')}
        enterButton={t('common.search')}
        onChange={(e) => setQ(e.target.value)}
        onSearch={(value) => navigate(`/search?q=${encodeURIComponent(value.trim())}`)}
      />

      {!q0.trim() ? (
        <Empty description={t('searchPage.emptyQuery')} className={styles.empty} />
      ) : !filtered.length ? (
        <Empty description={t('searchPage.emptyResult')} className={styles.empty} />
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
