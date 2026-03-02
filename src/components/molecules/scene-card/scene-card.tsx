import React from 'react';
import { Card, Tag, Typography } from 'antd';
import { useNavigate } from 'react-router-dom';

import { RemoteImage } from '@/components/atoms/remote-image';
import type { Scene } from '@/features/library/types';
import { resolveImageUrl } from '@/utils/resolve-image-url';
import { toExcerpt } from '@/utils/to-excerpt';

import styles from './scene-card.module.less';

type Props = {
  scene: Scene;
  descriptionText?: string | null;
};

export function SceneCard({ scene, descriptionText }: Props) {
  const navigate = useNavigate();

  return (
    <Card
      hoverable
      className={styles.card}
      onClick={() => navigate(`/scene/${scene.id}`)}
      cover={
        <div className={styles.coverWrap}>
          <RemoteImage
            className={styles.cover}
            src={resolveImageUrl(scene.thumbUrl ?? scene.imageUrl)}
            alt={scene.imageAlt ?? scene.title ?? scene.id}
          />
        </div>
      }
    >
      <Typography.Text className={styles.title} ellipsis>
        {scene.title ?? scene.id}
      </Typography.Text>

      {descriptionText ? (
        <Typography.Paragraph className={styles.excerpt} ellipsis={{ rows: 2 }}>
          {toExcerpt(descriptionText, 140)}
        </Typography.Paragraph>
      ) : null}

      {scene.tags?.length ? (
        <div className={styles.tags}>
          {scene.tags.slice(0, 6).map((t) => (
            <Tag key={t} className={styles.tag}>
              {t}
            </Tag>
          ))}
        </div>
      ) : null}
    </Card>
  );
}
