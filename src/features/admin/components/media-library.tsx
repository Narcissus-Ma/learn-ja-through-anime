import { useState } from 'react';
import { Button, Checkbox, Empty, Modal, Pagination, Spin } from 'antd';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { useAdminMedia } from '../hooks/use-admin-media';
import type { Media } from '../services/media-service';
import { AdminError } from './admin-error';
import { RemoteImage } from '@/components/atoms/remote-image';
import styles from '@/pages/admin-page/admin-page.module.less';
interface Props {
  onSelect?: (media: Media) => void;
}
export function MediaLibrary({ onSelect }: Props) {
  const { t } = useTranslation();
  const list = useAdminMedia();
  const [pending, setPending] = useState<Media | null>(null);
  return (
    <>
      <div className={styles.toolbar}>
        <label>
          {t('admin.upload')}
          <input
            type="file"
            accept="image/jpeg,image/png,image/webp"
            aria-label={t('admin.upload')}
            disabled={list.writing}
            onChange={(event) => {
              const file = event.target.files?.[0];
              event.target.value = '';
              if (file) void list.upload(file);
            }}
          />
        </label>
        <Checkbox checked={list.unused} onChange={(event) => list.setUnused(event.target.checked)}>
          {t('admin.unusedOnly')}
        </Checkbox>
      </div>
      <AdminError error={list.error} retry={list.retry} />
      <Spin spinning={list.loading || list.writing}>
        <div className={styles.cards}>
          {list.data?.items.map((media) => (
            <article className={styles.card} key={media.id}>
              <div className={styles.identity}>
                <RemoteImage className={styles.cover} src={media.url} alt="" />
                <div>
                  <h3>{media.originalName}</h3>
                  <small>
                    {media.size.toLocaleString()} B · {media.width} × {media.height}
                  </small>
                  <p>
                    <small>
                      {new Date(media.createdAt).toLocaleString()} ·{' '}
                      {t('admin.references', { count: media.referenceCount })}
                    </small>
                  </p>
                  {media.status === 'deleting' && <p>{t('admin.deletingMedia')}</p>}
                  {media.references.map((reference, index) => (
                    <p key={index}>
                      <Link
                        to={`/admin/${reference.ownerType === 'anime' ? 'animes' : 'scenes'}/${encodeURIComponent(reference.ownerId)}/edit`}
                      >
                        {reference.ownerId} · {reference.field}
                      </Link>
                    </p>
                  ))}
                </div>
              </div>
              {onSelect ? (
                <Button
                  disabled={list.writing || media.status !== 'ready'}
                  onClick={() => onSelect(media)}
                >
                  {t('admin.selectMedia')}
                </Button>
              ) : (
                <Button
                  danger
                  disabled={list.writing || media.referenceCount > 0}
                  onClick={() => setPending(media)}
                >
                  {t(media.status === 'deleting' ? 'admin.retryDelete' : 'admin.delete')}
                </Button>
              )}
            </article>
          ))}
        </div>
        {!list.loading && list.data?.items.length === 0 && (
          <Empty description={t('admin.emptyMedia')} />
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
        title={t('admin.deleteMediaTitle')}
        okText={t('admin.delete')}
        cancelText={t('admin.cancel')}
        confirmLoading={list.writing}
        onCancel={() => {
          if (!list.writing) setPending(null);
        }}
        onOk={() => {
          if (pending)
            void list.remove(pending.id).then((result) => {
              if (result) setPending(null);
            });
        }}
      >
        <p>{t('admin.deleteMediaDescription', { name: pending?.originalName })}</p>
        <AdminError error={list.error} />
      </Modal>
    </>
  );
}
export function MediaPicker({
  label,
  disabled,
  onSelect,
}: Props & { label: string; disabled?: boolean }) {
  const [open, setOpen] = useState(false);
  const { t } = useTranslation();
  return (
    <>
      <Button disabled={disabled} onClick={() => setOpen(true)}>
        {label}
      </Button>
      <Modal
        open={open}
        width={850}
        title={t('admin.media')}
        footer={null}
        destroyOnClose
        onCancel={() => setOpen(false)}
      >
        <MediaLibrary
          onSelect={(media) => {
            onSelect?.(media);
            setOpen(false);
          }}
        />
      </Modal>
    </>
  );
}
