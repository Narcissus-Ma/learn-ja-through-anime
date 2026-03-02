import React, { useMemo, useState } from 'react';
import { Alert, Empty, Input, Row, Col, Skeleton, Typography } from 'antd';

import { AnimeCard } from '@/components/molecules/anime-card';
import { useAnimeList } from '@/features/library';

import styles from './home-page.module.less';

export function HomePage() {
  const [q, setQ] = useState('');
  const { animes, loading, error, sceneCountByAnimeId } = useAnimeList(q);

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
      return <Alert type="error" showIcon message="数据加载失败" description={error} />;
    }

    if (!animes.length) {
      return (
        <Empty
          description="暂无动漫数据"
          className={styles.empty}
        />
      );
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
  }, [animes, error, loading, sceneCountByAnimeId]);

  return (
    <div className={styles.root}>
      <div className={styles.hero}>
        <Typography.Title level={2} className={styles.h1}>
          通过动漫截图，做可复习的日语笔记
        </Typography.Title>
        <Typography.Paragraph className={styles.lead}>
          把每一个“我终于懂了”的瞬间，沉淀成可检索、可连续浏览的场景卡片。
        </Typography.Paragraph>
        <Input
          allowClear
          size="large"
          value={q}
          placeholder="搜索动漫标题…"
          onChange={(e) => setQ(e.target.value)}
        />
      </div>
      <div className={styles.sectionTitleRow}>
        <Typography.Title level={4} className={styles.sectionTitle}>
          动漫库
        </Typography.Title>
      </div>
      {content}
    </div>
  );
}
