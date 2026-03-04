import { useEffect, useState } from 'react';

import { useAppLocale } from '@/features/i18n';
import { contentService } from '@/features/library/services/content.service';
import type { Scene, SceneNav } from '@/features/library/types';

type State = {
  scene: Scene | null;
  markdown: string | null;
  nav: SceneNav | null;
  loading: boolean;
  error: string | null;
};

export function useScene(sceneId: string) {
  const locale = useAppLocale();
  const [state, setState] = useState<State>({
    scene: null,
    markdown: null,
    nav: null,
    loading: true,
    error: null,
  });

  useEffect(() => {
    let cancelled = false;
    setState({ scene: null, markdown: null, nav: null, loading: true, error: null });

    (async () => {
      const scene = await contentService.getSceneById(sceneId, locale);
      if (!scene) return { scene: null, markdown: null, nav: null };
      const [markdown, nav] = await Promise.all([
        contentService.getSceneMarkdown(scene),
        contentService.getSceneNav(sceneId, locale),
      ]);
      return { scene, markdown, nav };
    })()
      .then((data) => {
        if (cancelled) return;
        setState({
          scene: data.scene,
          markdown: data.markdown,
          nav: data.nav,
          loading: false,
          error: null,
        });
      })
      .catch((e) => {
        if (cancelled) return;
        setState((s) => ({
          ...s,
          loading: false,
          error: e instanceof Error ? e.message : String(e),
        }));
      });

    return () => {
      cancelled = true;
    };
  }, [sceneId, locale]);

  return state;
}
