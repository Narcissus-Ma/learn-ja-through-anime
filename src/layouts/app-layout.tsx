import React from 'react';
import { Layout } from 'antd';
import { Outlet } from 'react-router-dom';

import { AppHeader } from '@/components/organisms/app-header';

import styles from './app-layout.module.less';

export function AppLayout() {
  return (
    <Layout className={styles.shell}>
      <Layout.Header className={styles.header}>
        <AppHeader />
      </Layout.Header>
      <Layout.Content className={styles.content}>
        <div className={styles.inner}>
          <Outlet />
        </div>
      </Layout.Content>
      <Layout.Footer className={styles.footer}>
        <span className={styles.footerText}>
          静态站点 · Hash Router · 内容来自 public/data
        </span>
      </Layout.Footer>
    </Layout>
  );
}
