import { defaultLocale, type AppLocale } from '@/features/i18n/locale';
import type {
  Anime,
  AnimeRecord,
  ContentIndex,
  LocalizedText,
  LocalizedTextList,
  Scene,
  SceneNav,
  SceneRecord,
} from '@/features/library/types';
import { publicUrl } from '@/utils/public-url';

function byOrderThenId(a: Scene, b: Scene) {
  const ao = a.order ?? Number.POSITIVE_INFINITY;
  const bo = b.order ?? Number.POSITIVE_INFINITY;
  if (ao !== bo) return ao - bo;
  return a.id.localeCompare(b.id);
}

function resolveLocalizedText(
  value: string | LocalizedText | undefined,
  locale: AppLocale,
): string | undefined {
  if (!value) return undefined;
  if (typeof value === 'string') return value;
  return (
    value[locale] ??
    value[defaultLocale] ??
    Object.values(value).find((item) => typeof item === 'string' && item.length > 0)
  );
}

function resolveLocalizedList(
  value: string[] | LocalizedTextList | undefined,
  locale: AppLocale,
): string[] | undefined {
  if (!value) return undefined;
  if (Array.isArray(value)) return value;
  return (
    value[locale] ??
    value[defaultLocale] ??
    Object.values(value).find((item): item is string[] => Array.isArray(item))
  );
}

function resolveEpisode(
  value: string | number | LocalizedText | undefined,
  locale: AppLocale,
): string | number | undefined {
  if (typeof value === 'number' || typeof value === 'string') return value;
  return resolveLocalizedText(value, locale);
}

function resolveDescriptionPath(record: SceneRecord, locale: AppLocale): string | undefined {
  if (!record.descriptionPathByLocale) return record.descriptionPath;
  return (
    record.descriptionPathByLocale[locale] ??
    record.descriptionPathByLocale[defaultLocale] ??
    Object.values(record.descriptionPathByLocale).find((item) => typeof item === 'string') ??
    record.descriptionPath
  );
}

function localizeAnime(record: AnimeRecord, locale: AppLocale): Anime {
  return {
    id: record.id,
    title: resolveLocalizedText(record.title, locale) ?? record.id,
    coverUrl: record.coverUrl,
    summary: resolveLocalizedText(record.summary, locale),
    tags: resolveLocalizedList(record.tags, locale),
  };
}

function localizeScene(record: SceneRecord, locale: AppLocale): Scene {
  return {
    id: record.id,
    animeId: record.animeId,
    title: resolveLocalizedText(record.title, locale),
    imageUrl: record.imageUrl,
    thumbUrl: record.thumbUrl,
    imageAlt: resolveLocalizedText(record.imageAlt, locale),
    descriptionPath: resolveDescriptionPath(record, locale),
    description: resolveLocalizedText(record.description, locale),
    tags: resolveLocalizedList(record.tags, locale),
    episode: resolveEpisode(record.episode, locale),
    createdAt: record.createdAt,
    updatedAt: record.updatedAt,
    order: record.order,
  };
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

  async getAnimes(locale: AppLocale = defaultLocale): Promise<Anime[]> {
    const index = await this.getIndex();
    return index.animes.map((record) => localizeAnime(record, locale));
  }

  async getScenes(locale: AppLocale = defaultLocale): Promise<Scene[]> {
    const index = await this.getIndex();
    return index.scenes.map((record) => localizeScene(record, locale));
  }

  async getAnimeById(animeId: string, locale: AppLocale = defaultLocale): Promise<Anime | null> {
    const index = await this.getIndex();
    const anime = index.animes.find((item) => item.id === animeId);
    if (!anime) return null;
    return localizeAnime(anime, locale);
  }

  async getSceneById(sceneId: string, locale: AppLocale = defaultLocale): Promise<Scene | null> {
    const index = await this.getIndex();
    const scene = index.scenes.find((item) => item.id === sceneId);
    if (!scene) return null;
    return localizeScene(scene, locale);
  }

  async getScenesByAnime(animeId: string, locale: AppLocale = defaultLocale): Promise<Scene[]> {
    const index = await this.getIndex();
    return index.scenes
      .filter((record) => record.animeId === animeId)
      .map((record) => localizeScene(record, locale))
      .sort(byOrderThenId);
  }

  async getSceneMarkdown(scene: Scene): Promise<string | null> {
    if (scene.description) return scene.description;
    if (!scene.descriptionPath) return null;
    const r = await fetch(publicUrl(scene.descriptionPath));
    if (!r.ok) throw new Error(`Failed to load markdown: ${r.status}`);
    return await r.text();
  }

  async getSceneNav(sceneId: string, locale: AppLocale = defaultLocale): Promise<SceneNav | null> {
    const scene = await this.getSceneById(sceneId, locale);
    if (!scene) return null;
    const scenes = await this.getScenesByAnime(scene.animeId, locale);
    const idx = scenes.findIndex((s) => s.id === sceneId);
    if (idx < 0) return { prevSceneId: null, nextSceneId: null };
    return {
      prevSceneId: scenes[idx - 1]?.id ?? null,
      nextSceneId: scenes[idx + 1]?.id ?? null,
    };
  }
}

export const contentService = new ContentService();
