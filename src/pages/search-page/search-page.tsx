import React, { useEffect, useState } from 'react';
import { Button, Alert, Col, Empty, Input, Row, Skeleton, Typography } from 'antd';
import { useTranslation } from 'react-i18next';
import { useNavigate, useSearchParams } from 'react-router-dom';

import { SceneCard } from '@/components/molecules/scene-card';
import { useSearch } from '@/features/library/hooks/use-search';

import styles from './search-page.module.less';

export function SearchPage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const q0 = searchParams.get('q') ?? '';
  const [q, setQ] = useState(q0);

  const { loading, error, refetch, data: filtered } = useSearch(q0);

  useEffect(() => {
    setQ(q0);
  }, [q0]);

  if (loading) return <Skeleton active />;
  if (error)
    return (
      <Alert
        type="error"
        showIcon
        message={t('common.loadFailed')}
        description={error}
        action={<Button onClick={refetch}>{t('auth.retry')}</Button>}
      />
    );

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
