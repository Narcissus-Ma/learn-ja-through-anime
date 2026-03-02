export type Anime = {
  id: string;
  title: string;
  coverUrl: string;
  summary?: string;
  tags?: string[];
};

export type Scene = {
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
};

export type ContentIndex = {
  animes: Anime[];
  scenes: Scene[];
};

export type SceneNav = {
  prevSceneId: string | null;
  nextSceneId: string | null;
};
