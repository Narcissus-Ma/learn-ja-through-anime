import React from 'react';
import { Card, Tag, Typography } from 'antd';
import { useNavigate } from 'react-router-dom';

import { RemoteImage } from '@/components/atoms/remote-image';
import type { Anime } from '@/features/library/types';
import { resolveImageUrl } from '@/utils/resolve-image-url';

import styles from './anime-card.module.less';

type Props = {
  anime: Anime;
  sceneCount?: number;
};

export function AnimeCard({ anime, sceneCount }: Props) {
  const navigate = useNavigate();

  return (
    <Card
      hoverable
      className={styles.card}
      onClick={() => navigate(`/anime/${anime.id}`)}
      cover={
        <div className={styles.coverWrap}>
          <RemoteImage
            className={styles.cover}
            src={resolveImageUrl(anime.coverUrl)}
            alt={anime.title}
          />
        </div>
      }
    >
      <div className={styles.titleRow}>
        <Typography.Text className={styles.title} ellipsis>
          {anime.title}
        </Typography.Text>
        {typeof sceneCount === 'number' ? (
          <Typography.Text className={styles.count}>
            {sceneCount}
          </Typography.Text>
        ) : null}
      </div>
      {anime.tags?.length ? (
        <div className={styles.tags}>
          {anime.tags.slice(0, 4).map((t) => (
            <Tag key={t} className={styles.tag}>
              {t}
            </Tag>
          ))}
        </div>
      ) : null}
      {anime.summary ? (
        <Typography.Paragraph className={styles.summary} ellipsis={{ rows: 2 }}>
          {anime.summary}
        </Typography.Paragraph>
      ) : null}
    </Card>
  );
}
