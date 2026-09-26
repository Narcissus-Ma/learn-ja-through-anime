import React, { useEffect, useMemo, useState } from 'react';
import { Button, Input, Select, Space, Tooltip, Typography } from 'antd';
import {
  GithubOutlined,
  GlobalOutlined,
  MoonOutlined,
  SearchOutlined,
  SunOutlined,
} from '@ant-design/icons';
import { useTranslation } from 'react-i18next';
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom';

import { appLocales, type AppLocale, useAppLocale } from '@/features/i18n';
import { useAuth } from '@/features/auth/auth-context';
import { useTheme } from '@/features/theme';

import styles from './app-header.module.less';

export function AppHeader() {
  const { t, i18n } = useTranslation();
  const { logout } = useAuth();
  const [logoutError, setLogoutError] = useState(false);
  const { theme, toggleTheme } = useTheme();
  const locale = useAppLocale();
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();

  const currentQuery = useMemo(() => {
    if (!location.pathname.startsWith('/search')) return '';
    return searchParams.get('q') ?? '';
  }, [location.pathname, searchParams]);

  const [q, setQ] = useState(currentQuery);
  const localeOptions = useMemo(
    () =>
      appLocales.map((item) => ({
        value: item,
        label: t(`locale.${item}`),
      })),
    [t],
  );

  useEffect(() => {
    setQ(currentQuery);
  }, [currentQuery]);

  const handleSearch = () => {
    navigate(`/search?q=${encodeURIComponent(q.trim())}`);
  };

  const handleLanguageChange = (nextLocale: AppLocale) => {
    void i18n.changeLanguage(nextLocale);
  };

  return (
    <div className={styles.root}>
      <div className={styles.brand} onClick={() => navigate('/')}>
        <div className={styles.logo} aria-hidden />
        <div className={styles.brandText}>
          <Typography.Text className={styles.brandTitle}>{t('header.brandTitle')}</Typography.Text>
          <Typography.Text className={styles.brandSub}>{t('header.brandSub')}</Typography.Text>
        </div>
      </div>

      <div className={styles.spacer} />

      <Space.Compact className={styles.search}>
        <Input
          allowClear
          value={q}
          placeholder={t('header.searchPlaceholder')}
          prefix={<SearchOutlined />}
          onChange={(e) => setQ(e.target.value)}
          onPressEnter={handleSearch}
        />
        <Button type="primary" onClick={handleSearch}>
          {t('common.search')}
        </Button>
      </Space.Compact>

      <div className={styles.actions}>
        <Button onClick={() => navigate('/admin')}>{t('auth.admin')}</Button>
        <Button
          onClick={() => {
            void logout().catch(() => setLogoutError(true));
          }}
        >
          {t('auth.logout')}
        </Button>
        {logoutError && <span role="alert">{t('auth.requestFailed')}</span>}
        <Select
          className={styles.locale}
          value={locale}
          options={localeOptions}
          suffixIcon={<GlobalOutlined />}
          aria-label={t('header.localeAriaLabel')}
          onChange={handleLanguageChange}
        />
        <Tooltip title={theme === 'dark' ? t('header.themeToLight') : t('header.themeToDark')}>
          <Button
            className={styles.theme}
            type="text"
            aria-label={t('header.themeAriaLabel')}
            icon={theme === 'dark' ? <SunOutlined /> : <MoonOutlined />}
            onClick={toggleTheme}
          />
        </Tooltip>
        <Button
          className={styles.gh}
          type="text"
          icon={<GithubOutlined />}
          aria-label={t('header.githubAriaLabel')}
          href="https://github.com/"
          target="_blank"
        />
      </div>
    </div>
  );
}
