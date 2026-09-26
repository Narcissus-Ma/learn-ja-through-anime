import { NavLink, Outlet } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import styles from './admin-page.module.less';
export function AdminPage() {
  const { t } = useTranslation();
  return (
    <section className={styles.shell}>
      <header className={styles.heading}>
        <div>
          <span className={styles.eyebrow}>{t('admin.workspace')}</span>
          <h1>{t('admin.heading')}</h1>
        </div>
        <NavLink to="/">{t('admin.reading')}</NavLink>
      </header>
      <nav aria-label={t('admin.navigation')} className={styles.nav}>
        {['animes', 'scenes', 'media', 'system'].map((item) => (
          <NavLink
            key={item}
            to={`/admin/${item}`}
            className={({ isActive }) => (isActive ? styles.active : '')}
          >
            {t(`admin.${item}`)}
          </NavLink>
        ))}
      </nav>
      <div className={styles.content}>
        <Outlet />
      </div>
    </section>
  );
}
export function AdminPending() {
  const { t } = useTranslation();
  return (
    <div>
      <h2>{t('admin.pending')}</h2>
      <p>{t('admin.pendingDescription')}</p>
    </div>
  );
}
