import { Alert, Button } from 'antd';
import { useTranslation } from 'react-i18next';
import { ApiError } from '@/services/http-client';
export function AdminError({ error, retry }: { error: unknown; retry?: () => void }) {
  const { t } = useTranslation();
  if (!error) return null;
  const conflict = error instanceof ApiError && error.code === 'VERSION_CONFLICT';
  const fields =
    error instanceof ApiError && Array.isArray(error.details)
      ? (error.details as { field: string; message: string }[])
      : [];
  return (
    <Alert
      type="error"
      showIcon
      message={t(conflict ? 'admin.conflict' : 'admin.failed')}
      description={
        <>
          {error instanceof ApiError && <p>{error.message}</p>}
          {fields.length ? (
            <ul>
              {fields.map((field, i) => (
                <li key={i}>
                  {field.field}: {field.message}
                </li>
              ))}
            </ul>
          ) : null}
        </>
      }
      action={
        retry && <Button onClick={retry}>{t(conflict ? 'admin.reload' : 'admin.retry')}</Button>
      }
    />
  );
}
