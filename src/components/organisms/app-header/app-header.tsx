import React, { useMemo, useState } from 'react';
import { Button, Input, Space, Typography } from 'antd';
import { GithubOutlined, SearchOutlined } from '@ant-design/icons';
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom';

import styles from './app-header.module.less';

export function AppHeader() {
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();

  const currentQuery = useMemo(() => {
    if (!location.pathname.startsWith('/search')) return '';
    return searchParams.get('q') ?? '';
  }, [location.pathname, searchParams]);

  const [q, setQ] = useState(currentQuery);

  return (
    <div className={styles.root}>
      <div className={styles.brand} onClick={() => navigate('/')}>
        <div className={styles.logo} aria-hidden />
        <div className={styles.brandText}>
          <Typography.Text className={styles.brandTitle}>
            Learn JA
          </Typography.Text>
          <Typography.Text className={styles.brandSub}>
            through Anime
          </Typography.Text>
        </div>
      </div>

      <div className={styles.spacer} />

      <Space.Compact className={styles.search}>
        <Input
          allowClear
          value={q}
          placeholder="全站搜索（标题 / 标签）"
          prefix={<SearchOutlined />}
          onChange={(e) => setQ(e.target.value)}
          onPressEnter={() => navigate(`/search?q=${encodeURIComponent(q.trim())}`)}
        />
        <Button
          type="primary"
          onClick={() => navigate(`/search?q=${encodeURIComponent(q.trim())}`)}
        >
          搜索
        </Button>
      </Space.Compact>

      <Button
        className={styles.gh}
        type="text"
        icon={<GithubOutlined />}
        href="https://github.com/"
        target="_blank"
      />
    </div>
  );
}
