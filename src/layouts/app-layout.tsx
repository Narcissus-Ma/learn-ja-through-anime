import React from 'react';
import { Layout } from 'antd';
import { useTranslation } from 'react-i18next';
import { Outlet } from 'react-router-dom';

import { AppHeader } from '@/components/organisms/app-header';

import styles from './app-layout.module.less';

export function AppLayout() {
  const { t } = useTranslation();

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
          {t('layout.footerText')}
        </span>
      </Layout.Footer>
    </Layout>
  );
}
