import { useState } from 'react';
import { Alert, Button, Form, Input } from 'antd';
import { useTranslation } from 'react-i18next';
import { useAuth, type Credentials } from './auth-context';
import { ApiError } from '@/services/http-client';
interface LoginFormProps {
  onSuccess?: () => void;
}
export function LoginForm({ onSuccess }: LoginFormProps) {
  const { t } = useTranslation();
  const { login } = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const submit = async (values: Credentials) => {
    setBusy(true);
    setError(null);
    try {
      await login(values);
      onSuccess?.();
    } catch (reason) {
      setError(
        reason instanceof ApiError && reason.status === 401
          ? t('auth.invalidCredentials')
          : t('auth.requestFailed'),
      );
    } finally {
      setBusy(false);
    }
  };
  return (
    <Form layout="vertical" onFinish={submit}>
      {error && <Alert type="error" message={error} role="alert" />}
      <Form.Item
        name="username"
        label={t('auth.username')}
        rules={[{ required: true, message: t('auth.required') }]}
      >
        <Input autoComplete="username" maxLength={64} />
      </Form.Item>
      <Form.Item
        name="password"
        label={t('auth.password')}
        rules={[{ required: true, message: t('auth.required') }]}
      >
        <Input.Password autoComplete="current-password" maxLength={128} />
      </Form.Item>
      <Button type="primary" htmlType="submit" loading={busy} block>
        {t('auth.login')}
      </Button>
    </Form>
  );
}
