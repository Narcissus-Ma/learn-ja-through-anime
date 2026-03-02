import React from 'react';
import { Button, Space, Typography } from 'antd';
import { LeftOutlined, RightOutlined } from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';

import type { SceneNav } from '@/features/library/types';

import styles from './scene-navigator.module.less';

type Props = {
  animeId: string;
  currentTitle?: string | null;
  nav: SceneNav;
};

export function SceneNavigator({ animeId, currentTitle, nav }: Props) {
  const navigate = useNavigate();

  return (
    <div className={styles.root}>
      <Space wrap>
        <Button onClick={() => navigate(`/anime/${animeId}`)}>← 返回动漫</Button>
        <Button
          disabled={!nav.prevSceneId}
          icon={<LeftOutlined />}
          onClick={() => nav.prevSceneId && navigate(`/scene/${nav.prevSceneId}`)}
        >
          上一
        </Button>
        <Button
          disabled={!nav.nextSceneId}
          onClick={() => nav.nextSceneId && navigate(`/scene/${nav.nextSceneId}`)}
        >
          下一
          <span className={styles.nextIcon} aria-hidden>
            <RightOutlined />
          </span>
        </Button>
      </Space>
      <Typography.Text className={styles.title} ellipsis>
        {currentTitle ?? ''}
      </Typography.Text>
    </div>
  );
}
