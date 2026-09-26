import React, { useMemo, useState } from 'react';
import { Button, Alert, Empty, Input, Row, Col, Skeleton, Typography } from 'antd';
import { useTranslation } from 'react-i18next';

import { AnimeCard } from '@/components/molecules/anime-card';
import { useAnimeList } from '@/features/library';

import styles from './home-page.module.less';

export function HomePage() {
  const { t } = useTranslation();
  const [q, setQ] = useState('');
  const { animes, loading, error, refetch, sceneCountByAnimeId } = useAnimeList(q);

  const content = useMemo(() => {
    if (loading) {
      return (
        <Row gutter={[14, 14]}>
          {Array.from({ length: 8 }).map((_, i) => (
            <Col key={i} xs={24} sm={12} md={8} lg={6}>
              <Skeleton active />
            </Col>
          ))}
        </Row>
      );
    }

    if (error) {
      return (
        <Alert
          type="error"
          showIcon
          message={t('common.dataLoadFailed')}
          description={error}
          action={<Button onClick={refetch}>{t('auth.retry')}</Button>}
        />
      );
    }

    if (!animes.length) {
      return <Empty description={t('home.emptyAnime')} className={styles.empty} />;
    }

    return (
      <Row gutter={[14, 14]}>
        {animes.map((a) => (
          <Col key={a.id} xs={24} sm={12} md={8} lg={6}>
            <AnimeCard anime={a} sceneCount={sceneCountByAnimeId.get(a.id) ?? 0} />
          </Col>
        ))}
      </Row>
    );
  }, [animes, error, loading, sceneCountByAnimeId, refetch, t]);

  return (
    <div className={styles.root}>
      <div className={styles.hero}>
        <Typography.Title level={2} className={styles.h1}>
          {t('home.title')}
        </Typography.Title>
        <Typography.Paragraph className={styles.lead}>{t('home.subtitle')}</Typography.Paragraph>
        <Input
          allowClear
          size="large"
          value={q}
          placeholder={t('home.searchAnimePlaceholder')}
          onChange={(e) => setQ(e.target.value)}
        />
      </div>
      <div className={styles.sectionTitleRow}>
        <Typography.Title level={4} className={styles.sectionTitle}>
          {t('home.libraryTitle')}
        </Typography.Title>
      </div>
      {content}
    </div>
  );
}
