import { Alert, Button, Select, Spin, Typography } from 'antd';
import { Navigate, useSearchParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { LoginForm } from '@/features/auth/login-form';
import { useAuth } from '@/features/auth/auth-context';
import { safeReturnTo } from '@/features/auth/return-to';
import { appLocales, useAppLocale } from '@/features/i18n';
import { useTheme } from '@/features/theme';
import styles from './login-page.module.less';
export function LoginPage() {
  const { t, i18n } = useTranslation();
  const locale = useAppLocale();
  const { toggleTheme } = useTheme();
  const { status, probe } = useAuth();
  const [params] = useSearchParams();
  if (status === 'loading') return <Spin aria-label={t('auth.loading')} />;
  if (status === 'error')
    return (
      <Alert
        type="error"
        message={t('auth.requestFailed')}
        action={<Button onClick={() => void probe()}>{t('auth.retry')}</Button>}
      />
    );
  if (status === 'authenticated')
    return <Navigate to={safeReturnTo(params.get('returnTo'))} replace />;
  return (
    <main className={styles.root}>
      <section className={styles.card}>
        <div className={styles.tools}>
          <Select
            aria-label={t('header.localeAriaLabel')}
            value={locale}
            options={appLocales.map((value) => ({ value, label: t(`locale.${value}`) }))}
            onChange={(value) => void i18n.changeLanguage(value)}
          />
          <Button onClick={toggleTheme}>{t('header.themeAriaLabel')}</Button>
        </div>
        <Typography.Title level={2}>{t('header.brandTitle')}</Typography.Title>
        <p>{t('auth.welcome')}</p>
        <LoginForm />
      </section>
    </main>
  );
}
