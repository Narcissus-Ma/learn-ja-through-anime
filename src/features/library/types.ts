import type { AppLocale } from '@/features/i18n';

export interface LocalizedText {
  'zh-CN'?: string;
  'zh-TW'?: string;
  'en-US'?: string;
  'ja-JP'?: string;
}

export interface LocalizedTextList {
  'zh-CN'?: string[];
  'zh-TW'?: string[];
  'en-US'?: string[];
  'ja-JP'?: string[];
}

export interface AnimeRecord {
  id: string;
  title: string | LocalizedText;
  coverUrl: string;
  summary?: string | LocalizedText;
  tags?: string[] | LocalizedTextList;
}

export interface SceneRecord {
  id: string;
  animeId: string;
  title?: string | LocalizedText;
  imageUrl: string;
  thumbUrl?: string;
  imageAlt?: string | LocalizedText;
  descriptionPath?: string;
  descriptionPathByLocale?: Partial<Record<AppLocale, string>>;
  description?: string | LocalizedText;
  tags?: string[] | LocalizedTextList;
  episode?: string | number | LocalizedText;
  createdAt?: string;
  updatedAt?: string;
  order?: number;
}

export interface ContentIndex {
  animes: AnimeRecord[];
  scenes: SceneRecord[];
}

export interface Anime {
  id: string;
  title: string;
  coverUrl: string;
  summary?: string;
  tags?: string[];
}

export interface Scene {
  id: string;
  animeId: string;
  title?: string;
  imageUrl: string;
  thumbUrl?: string;
  imageAlt?: string;
  descriptionPath?: string;
  description?: string;
  tags?: string[];
  episode?: string | number;
  createdAt?: string;
  updatedAt?: string;
  order?: number;
}

export interface SceneNav {
  prevSceneId: string | null;
  nextSceneId: string | null;
}
