import { useState } from 'react';
import { Button, Empty, Input, Modal, Pagination, Spin } from 'antd';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useAppLocale } from '@/features/i18n/use-app-locale';
import { AnimeSelect } from '@/features/admin/components/anime-select';
import { useAnimeNames } from '@/features/admin/hooks/use-anime-names';
import { useAdminScenes } from '@/features/admin/hooks/use-admin-scenes';
import type { SceneSummary } from '@/features/admin/services/scene-service';
import { RemoteImage } from '@/components/atoms/remote-image';
import { resolveImageUrl } from '@/utils/resolve-image-url';
import { AdminError } from '@/features/admin/components/admin-error';
import { ApiError } from '@/services/http-client';
import styles from '../admin-page/admin-page.module.less';
export default function SceneListPage() {
  const { t } = useTranslation();
  const locale = useAppLocale();
  const list = useAdminScenes();
  const names = useAnimeNames(list.data?.items.map((scene) => scene.animeId) ?? []);
  const [pending, setPending] = useState<SceneSummary | null>(null);
  const deleteConflict = list.error instanceof ApiError && list.error.code === 'VERSION_CONFLICT';
  return (
    <>
      <h2>{t('admin.scenes')}</h2>
      <div className={styles.toolbar}>
        <Input.Search
          aria-label={t('admin.filterScenes')}
          placeholder={t('admin.filterScenes')}
          onSearch={list.setQ}
          allowClear
          style={{ maxWidth: 360 }}
        />
        <div style={{ maxWidth: 360, width: '100%' }}>
          <AnimeSelect filter value={list.animeId} onChange={list.setAnimeId} />
        </div>
        <Link to="/admin/scenes/new">
          <Button type="primary">{t('admin.createScene')}</Button>
        </Link>
      </div>
      <AdminError error={list.error} retry={list.retry} />
      <Spin spinning={list.loading}>
        <div className={styles.cards}>
          {list.data?.items.map((scene) => (
            <article key={scene.id} className={styles.card}>
              <div className={styles.identity}>
                <RemoteImage
                  className={styles.cover}
                  src={resolveImageUrl(
                    scene.thumbMediaId
                      ? `/media/${encodeURIComponent(scene.thumbMediaId)}`
                      : (scene.thumbUrl ??
                          (scene.imageMediaId
                            ? `/media/${encodeURIComponent(scene.imageMediaId)}`
                            : scene.imageUrl)),
                  )}
                  alt=""
                />
                <div>
                  <h3>
                    {typeof scene.title === 'string'
                      ? scene.title
                      : (scene.title?.[locale] ??
                        Object.values(scene.title ?? {}).find(Boolean) ??
                        scene.id)}
                  </h3>
                  <small>
                    {scene.id} ·{' '}
                    {typeof names[scene.animeId] === 'string'
                      ? (names[scene.animeId] as string)
                      : ((names[scene.animeId] as Record<string, string> | null)?.[locale] ??
                        scene.animeId)}{' '}
                    · {t('admin.order')}: {scene.order ?? '—'}
                  </small>
                  <p>
                    <small>
                      {t('admin.updated')}: {new Date(scene.updatedAt).toLocaleString(locale)}
                    </small>
                  </p>
                </div>
              </div>
              <div className={styles.actions}>
                <Link to={`/admin/scenes/${encodeURIComponent(scene.id)}/edit`}>
                  <Button>{t('admin.edit')}</Button>
                </Link>
                <Button danger disabled={list.loading} onClick={() => setPending(scene)}>
                  {t('admin.delete')}
                </Button>
              </div>
            </article>
          ))}
        </div>
        {!list.loading && !list.error && list.data?.items.length === 0 && (
          <Empty description={t('admin.emptyScenes')} />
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
        title={t('admin.deleteSceneTitle')}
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
        <p>{t('admin.deleteSceneDescription', { id: pending?.id })}</p>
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
