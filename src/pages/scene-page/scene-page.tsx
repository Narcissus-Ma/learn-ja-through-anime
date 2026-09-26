import React, { useMemo } from 'react';
import { Button, Alert, Empty, Image, Skeleton, Tag, Typography } from 'antd';
import { MarkdownContent } from '@/components/molecules/markdown-content/markdown-content';
import { useTranslation } from 'react-i18next';
import { useNavigate, useParams } from 'react-router-dom';

import { SceneNavigator } from '@/components/molecules/scene-navigator';
import { useScene } from '@/features/library';
import { resolveImageUrl } from '@/utils/resolve-image-url';

import styles from './scene-page.module.less';

export function ScenePage() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const { sceneId = '' } = useParams();
  const { scene, markdown, nav, loading, error, refetch } = useScene(sceneId);

  const imageSrc = useMemo(() => resolveImageUrl(scene?.imageUrl ?? ''), [scene?.imageUrl]);
  const imageFallback = useMemo(
    () =>
      'data:image/svg+xml;charset=UTF-8,' +
      encodeURIComponent(
        `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675" viewBox="0 0 1200 675">
          <defs>
            <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" stop-color="#2F6FEB" stop-opacity="0.20"/>
              <stop offset="1" stop-color="#FF7A45" stop-opacity="0.16"/>
            </linearGradient>
          </defs>
          <rect width="1200" height="675" fill="rgba(16,24,40,0.06)"/>
          <rect x="36" y="36" width="1128" height="603" rx="18" fill="url(#g)"/>
          <text x="84" y="520" font-size="28" fill="rgba(16,24,40,0.55)" font-family="system-ui, -apple-system, Segoe UI, Roboto, sans-serif">${t(
            'scene.imageFailed',
          )}</text>
        </svg>`,
      ),
    [t],
  );

  if (loading) return <Skeleton active />;
  if (error)
    return (
      <Alert
        type="error"
        showIcon
        message={t('common.loadFailed')}
        description={error}
        action={<Button onClick={refetch}>{t('auth.retry')}</Button>}
      />
    );
  if (!scene) return <Empty description={t('scene.notFound')} />;
  if (!nav) return <Empty description={t('scene.navUnavailable')} />;

  return (
    <div className={styles.root}>
      <SceneNavigator animeId={scene.animeId} currentTitle={scene.title ?? scene.id} nav={nav} />

      <div className={styles.main}>
        <div className={styles.media}>
          <Image
            className={styles.image}
            src={imageSrc}
            alt={scene.imageAlt ?? scene.title ?? scene.id}
            fallback={imageFallback}
          />
          <div className={styles.meta}>
            <Typography.Text className={styles.muted}>
              <a onClick={() => navigate(`/anime/${scene.animeId}`)}>{t('scene.backToAnime')}</a>
            </Typography.Text>
            {scene.episode ? (
              <Typography.Text className={styles.muted}>
                {t('scene.source', { episode: scene.episode })}
              </Typography.Text>
            ) : null}
            {scene.tags?.length ? (
              <div className={styles.tags}>
                {scene.tags.map((t) => (
                  <Tag key={t} className={styles.tag}>
                    {t}
                  </Tag>
                ))}
              </div>
            ) : null}
          </div>
        </div>

        <div className={styles.note}>
          <Typography.Title level={4} className={styles.noteTitle}>
            {t('scene.noteTitle')}
          </Typography.Title>
          {markdown ? (
            <div className={styles.markdown}>
              <MarkdownContent>{markdown}</MarkdownContent>
            </div>
          ) : (
            <Empty description={t('scene.emptyNote')} />
          )}
        </div>
      </div>
    </div>
  );
}
