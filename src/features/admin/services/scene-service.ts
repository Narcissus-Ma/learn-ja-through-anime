import { httpClient } from '@/services/http-client';
import type { components } from '@/types/api-contract';
type SceneSchema = components['schemas']['SceneAdminDetail'];
export interface Scene extends SceneSchema {
  id: string;
}
type DraftSchema = components['schemas']['SceneCreate'];
export interface SceneDraft extends DraftSchema {
  animeId: string;
}
export type SceneSummary = components['schemas']['SceneAdminSummary'];
export type ScenePageResult = components['schemas']['PageResult_SceneAdminSummary_'];
const base = '/api/v1/admin/scenes';
export const sceneService = {
  list: (q: string, page: number, signal: AbortSignal, animeId = '') =>
    httpClient<ScenePageResult>(
      `${base}?${new URLSearchParams({ q, page: String(page), pageSize: '12', ...(animeId ? { animeId } : {}) })}`,
      { signal },
    ),
  get: (id: string, signal: AbortSignal) =>
    httpClient<Scene>(`${base}/${encodeURIComponent(id)}`, { signal }),
  save: (draft: SceneDraft, original: Scene | null) => {
    const { id, ...fields } = draft;
    return httpClient<Scene>(original ? `${base}/${encodeURIComponent(original.id)}` : base, {
      method: original ? 'PUT' : 'POST',
      body: JSON.stringify(original ? { ...fields, version: original.version } : { ...fields, id }),
    });
  },
  remove: (scene: SceneSummary) =>
    httpClient<void>(`${base}/${encodeURIComponent(scene.id)}`, {
      method: 'DELETE',
      headers: { 'If-Match': `"${scene.version}"` },
    }),
};
export function toDraft(scene: Scene): SceneDraft {
  return {
    id: scene.id,
    animeId: scene.animeId,
    title: scene.title,
    imageAlt: scene.imageAlt,
    tags: scene.tags,
    episode: scene.episode,
    order: scene.order,
    description: scene.description,
    imageMediaId: scene.imageMediaId,
    imageUrl: scene.imageUrl,
    thumbMediaId: scene.thumbMediaId,
    thumbUrl: scene.thumbUrl,
  };
}
export function isDraftDirty(draft: SceneDraft, initial: SceneDraft) {
  return JSON.stringify(draft) !== JSON.stringify(initial);
}
