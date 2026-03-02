import type { Anime, ContentIndex, Scene, SceneNav } from '@/features/library/types';
import { publicUrl } from '@/utils/public-url';

function byOrderThenId(a: Scene, b: Scene) {
  const ao = a.order ?? Number.POSITIVE_INFINITY;
  const bo = b.order ?? Number.POSITIVE_INFINITY;
  if (ao !== bo) return ao - bo;
  return a.id.localeCompare(b.id);
}

class ContentService {
  private indexPromise: Promise<ContentIndex> | null = null;

  async getIndex(): Promise<ContentIndex> {
    if (!this.indexPromise) {
      this.indexPromise = fetch(publicUrl('data/index.json')).then(async (r) => {
        if (!r.ok) throw new Error(`Failed to load index.json: ${r.status}`);
        return (await r.json()) as ContentIndex;
      });
    }
    return this.indexPromise;
  }

  async getAnimes(): Promise<Anime[]> {
    const index = await this.getIndex();
    return index.animes;
  }

  async getScenes(): Promise<Scene[]> {
    const index = await this.getIndex();
    return index.scenes;
  }

  async getAnimeById(animeId: string): Promise<Anime | null> {
    const index = await this.getIndex();
    return index.animes.find((a) => a.id === animeId) ?? null;
  }

  async getSceneById(sceneId: string): Promise<Scene | null> {
    const index = await this.getIndex();
    return index.scenes.find((s) => s.id === sceneId) ?? null;
  }

  async getScenesByAnime(animeId: string): Promise<Scene[]> {
    const index = await this.getIndex();
    return index.scenes.filter((s) => s.animeId === animeId).sort(byOrderThenId);
  }

  async getSceneMarkdown(scene: Scene): Promise<string | null> {
    if (scene.description) return scene.description;
    if (!scene.descriptionPath) return null;
    const r = await fetch(publicUrl(scene.descriptionPath));
    if (!r.ok) throw new Error(`Failed to load markdown: ${r.status}`);
    return await r.text();
  }

  async getSceneNav(sceneId: string): Promise<SceneNav | null> {
    const scene = await this.getSceneById(sceneId);
    if (!scene) return null;
    const scenes = await this.getScenesByAnime(scene.animeId);
    const idx = scenes.findIndex((s) => s.id === sceneId);
    if (idx < 0) return { prevSceneId: null, nextSceneId: null };
    return {
      prevSceneId: scenes[idx - 1]?.id ?? null,
      nextSceneId: scenes[idx + 1]?.id ?? null,
    };
  }
}

export const contentService = new ContentService();
