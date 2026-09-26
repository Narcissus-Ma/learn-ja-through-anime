export interface Anime {
  sceneCount?: number;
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
