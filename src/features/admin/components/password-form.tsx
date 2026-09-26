import { useRef, useState } from 'react';
import { Alert, Button, Form, Input } from 'antd';
import { useTranslation } from 'react-i18next';
import { systemService } from '../services/system-service';
import { AdminError } from './admin-error';
import { useAuth } from '@/features/auth/auth-context';
import { ApiError, authExpiredEvent } from '@/services/http-client';
interface PasswordFields {
  currentPassword: string;
  newPassword: string;
  confirmation: string;
}
export function PasswordForm() {
  const { t } = useTranslation();
  const { probe } = useAuth();
  const [form] = Form.useForm<PasswordFields>();
  const [error, setError] = useState<unknown>();
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const busy = useRef(false);
  async function submit(values: PasswordFields) {
    if (busy.current) return;
    busy.current = true;
    setSaving(true);
    setError(undefined);
    setSaved(false);
    try {
      await systemService.changePassword({
        currentPassword: values.currentPassword,
        newPassword: values.newPassword,
      });
      form.resetFields();
      setSaved(true);
      window.dispatchEvent(new Event(authExpiredEvent));
    } catch (cause) {
      setError(cause);
      if (cause instanceof ApiError && cause.status === 401) await probe();
    } finally {
      busy.current = false;
      setSaving(false);
    }
  }
  return (
    <section aria-label={t('system.password')}>
      <h3>{t('system.password')}</h3>
      <p>{t('system.passwordHint')}</p>
      <AdminError error={error} />
      {saved && <Alert type="success" message={t('system.passwordSaved')} />}
      <Form form={form} layout="vertical" disabled={saving} onFinish={submit} requiredMark={false}>
        <Form.Item
          name="currentPassword"
          label={t('system.currentPassword')}
          rules={[{ required: true, message: t('system.required') }]}
        >
          <Input.Password autoComplete="current-password" maxLength={128} />
        </Form.Item>
        <Form.Item
          name="newPassword"
          label={t('system.newPassword')}
          rules={[{ required: true, min: 12, max: 128, message: t('system.passwordLength') }]}
        >
          <Input.Password autoComplete="new-password" maxLength={128} />
        </Form.Item>
        <Form.Item
          name="confirmation"
          label={t('system.confirmPassword')}
          dependencies={['newPassword']}
          rules={[
            { required: true, message: t('system.required') },
            ({ getFieldValue }) => ({
              validator: (_, value: string) =>
                value === getFieldValue('newPassword')
                  ? Promise.resolve()
                  : Promise.reject(new Error(t('system.passwordMismatch'))),
            }),
          ]}
        >
          <Input.Password autoComplete="new-password" maxLength={128} />
        </Form.Item>
        <Button type="primary" htmlType="submit" loading={saving}>
          {t('system.password')}
        </Button>
      </Form>
    </section>
  );
}
