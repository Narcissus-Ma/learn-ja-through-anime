import { Alert, Button, Modal, Spin } from 'antd';
import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useAuth } from './auth-context';
import { LoginForm } from './login-form';
export function RequireAuth() {
  const { status, probe } = useAuth();
  const location = useLocation();
  const { t } = useTranslation();
  if (status === 'loading') return <Spin aria-label={t('auth.loading')} />;
  if (status === 'error')
    return (
      <Alert
        type="error"
        message={t('auth.requestFailed')}
        action={<Button onClick={() => void probe()}>{t('auth.retry')}</Button>}
      />
    );
  if (status === 'anonymous')
    return (
      <Navigate
        to={`/login?returnTo=${encodeURIComponent(location.pathname + location.search + location.hash)}`}
        replace
      />
    );
  return (
    <>
      <div {...(status === 'expired' ? { inert: '' } : {})}>
        <Outlet />
      </div>
      <Modal
        open={status === 'expired'}
        title={t('auth.expiredTitle')}
        closable={false}
        maskClosable={false}
        keyboard={false}
        footer={null}
        destroyOnClose
      >
        <p>{t('auth.expiredDescription')}</p>
        <LoginForm />
      </Modal>
    </>
  );
}
