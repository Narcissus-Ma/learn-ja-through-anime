import { useState } from 'react';
import { Button, Empty, Input, Modal, Pagination, Spin } from 'antd';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useAppLocale } from '@/features/i18n/use-app-locale';
import { useAdminAnimes } from '@/features/admin/hooks/use-admin-animes';
import type { Anime } from '@/features/admin/services/anime-service';
import { RemoteImage } from '@/components/atoms/remote-image';
import { resolveImageUrl } from '@/utils/resolve-image-url';
import { AdminError } from '@/features/admin/components/admin-error';
import { ApiError } from '@/services/http-client';
import styles from '../admin-page/admin-page.module.less';
export default function AnimeListPage() {
  const { t } = useTranslation();
  const locale = useAppLocale();
  const list = useAdminAnimes();
  const [pending, setPending] = useState<Anime | null>(null);
  const deleteConflict = list.error instanceof ApiError && list.error.code === 'VERSION_CONFLICT';
  return (
    <>
      <h2>{t('admin.animes')}</h2>
      <div className={styles.toolbar}>
        <Input.Search
          aria-label={t('admin.filter')}
          placeholder={t('admin.filter')}
          onSearch={list.setQ}
          allowClear
          style={{ maxWidth: 360 }}
        />
        <Link to="/admin/animes/new">
          <Button type="primary">{t('admin.create')}</Button>
        </Link>
      </div>
      <AdminError error={list.error} retry={list.retry} />
      <Spin spinning={list.loading}>
        <div className={styles.cards}>
          {list.data?.items.map((anime) => (
            <article key={anime.id} className={styles.card}>
              <div className={styles.identity}>
                <RemoteImage
                  className={styles.cover}
                  src={resolveImageUrl(
                    anime.coverMediaId
                      ? `/media/${encodeURIComponent(anime.coverMediaId)}`
                      : anime.coverUrl,
                  )}
                  alt=""
                />
                <div>
                  <h3>
                    {typeof anime.title === 'string'
                      ? anime.title
                      : (anime.title?.[locale] ??
                        Object.values(anime.title ?? {}).find(Boolean) ??
                        anime.id)}
                  </h3>
                  <small>
                    {anime.id} · {t('admin.sceneCount', { count: anime.sceneCount })}
                  </small>
                  <p>
                    <small>
                      {t('admin.updated')}: {new Date(anime.updatedAt).toLocaleString(locale)}
                    </small>
                  </p>
                </div>
              </div>
              <div className={styles.actions}>
                <Link to={`/admin/animes/${encodeURIComponent(anime.id)}/edit`}>
                  <Button>{t('admin.edit')}</Button>
                </Link>
                <Button danger disabled={list.loading} onClick={() => setPending(anime)}>
                  {t('admin.delete')}
                </Button>
              </div>
            </article>
          ))}
        </div>
        {!list.loading && !list.error && list.data?.items.length === 0 && (
          <Empty description={t('admin.empty')} />
        )}
      </Spin>
      {list.data && (
        <Pagination
          current={list.page}
          total={list.data.total}
          pageSize={12}
          showSizeChanger={false}
          onChange={list.setPage}
        />
      )}
      <Modal
        open={Boolean(pending)}
        title={t('admin.deleteTitle')}
        okText={t('admin.delete')}
        cancelText={t('admin.cancel')}
        confirmLoading={list.deleting}
        okButtonProps={{ disabled: deleteConflict }}
        onCancel={() => {
          if (!list.deleting) setPending(null);
        }}
        onOk={() => {
          if (pending)
            void list.remove(pending).then((ok) => {
              if (ok) setPending(null);
            });
        }}
      >
        <p>{t('admin.deleteDescription', { id: pending?.id })}</p>
        <AdminError error={list.error} />
        {deleteConflict && (
          <>
            <p>{t('admin.deleteConflict')}</p>
            <Button
              onClick={() => {
                setPending(null);
                list.retry();
              }}
            >
              {t('admin.refreshDelete')}
            </Button>
          </>
        )}
      </Modal>
    </>
  );
}
