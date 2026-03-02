import React, { useEffect, useMemo, useState } from 'react';
import { Alert, Col, Empty, Input, Row, Skeleton, Typography } from 'antd';
import { useNavigate, useSearchParams } from 'react-router-dom';

import { SceneCard } from '@/components/molecules/scene-card';
import { contentService } from '@/features/library';
import type { Scene } from '@/features/library/types';

import styles from './search-page.module.less';

export function SearchPage() {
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
      .getScenes()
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
  }, []);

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
  if (error) return <Alert type="error" showIcon message="加载失败" description={error} />;

  return (
    <div className={styles.root}>
      <Typography.Title level={3} className={styles.title}>
        搜索
      </Typography.Title>
      <Input.Search
        value={q}
        placeholder="输入关键词（标题 / 标签）"
        enterButton
        onChange={(e) => setQ(e.target.value)}
        onSearch={(value) => navigate(`/search?q=${encodeURIComponent(value.trim())}`)}
      />

      {!q0.trim() ? (
        <Empty description="输入关键词开始搜索" className={styles.empty} />
      ) : !filtered.length ? (
        <Empty description="没有匹配结果" className={styles.empty} />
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
