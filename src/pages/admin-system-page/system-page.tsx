import { Button, Spin } from 'antd';
import { useTranslation } from 'react-i18next';
import { useSystemInfo } from '@/features/admin/hooks/use-system-info';
import { AdminError } from '@/features/admin/components/admin-error';
import { PasswordForm } from '@/features/admin/components/password-form';
import { useAppLocale } from '@/features/i18n/use-app-locale';
import styles from './system-page.module.less';
export default function SystemPage() {
  const { t } = useTranslation();
  const locale = useAppLocale();
  const state = useSystemInfo();
  const bytes = (value: number) => `${new Intl.NumberFormat(locale).format(value)} B`;
  return (
    <>
      <div className={styles.heading}>
        <h2>{t('admin.system')}</h2>
        <Button onClick={state.reload} disabled={state.loading}>
          {t('system.refresh')}
        </Button>
      </div>
      <AdminError error={state.error} retry={state.reload} />
      <Spin spinning={state.loading}>
        {state.data && (
          <section className={styles.panel} aria-label={t('system.status')}>
            <h3>{t('system.status')}</h3>
            <dl className={styles.metrics}>
              {Object.entries(state.data.counts).map(([name, count]) => (
                <div key={name}>
                  <dt>{t(`admin.${name}`)}</dt>
                  <dd>{count}</dd>
                </div>
              ))}
              <div>
                <dt>{t('system.mediaBytes')}</dt>
                <dd>{bytes(state.data.mediaBytes)}</dd>
              </div>
            </dl>
            <dl className={styles.details}>
              <dt>{t('system.appVersion')}</dt>
              <dd>{state.data.appVersion}</dd>
              <dt>{t('system.databaseVersion')}</dt>
              <dd>{state.data.databaseVersion}</dd>
              <dt>{t('system.lastBackup')}</dt>
              <dd>
                {state.data.lastBackup ? (
                  <>
                    {state.data.lastBackup.name}
                    <br />
                    {new Date(state.data.lastBackup.createdAt).toLocaleString(locale)} ·{' '}
                    {bytes(state.data.lastBackup.size)}
                  </>
                ) : (
                  t('system.noBackup')
                )}
              </dd>
            </dl>
          </section>
        )}
      </Spin>
      <div className={styles.columns}>
        <div className={styles.panel}>
          <PasswordForm />
        </div>
        <section className={styles.panel} aria-label={t('system.backup')}>
          <h3>{t('system.backup')}</h3>
          <p>{t('system.offline')}</p>
          <p>{t('system.commands')}</p>
          <pre>
            <code>uv run python -m app.cli backup</code>
          </pre>
          <pre>
            <code>uv run python -m app.cli restore --archive /backups/备份文件.zip</code>
          </pre>
          <p>{t('system.replaceHint')}</p>
          <p>{t('system.backupScope')}</p>
          <p>{t('system.rollback')}</p>
        </section>
      </div>
    </>
  );
}
