import { useEffect, useRef, useState } from 'react';
import {
  sceneService,
  isDraftDirty,
  toDraft,
  type Scene,
  type SceneDraft,
} from '../services/scene-service';
const empty: SceneDraft = { id: '', animeId: '', title: {}, description: {} };
export function useSceneEditor(id?: string, animeId = '') {
  const [draft, setDraft] = useState<SceneDraft>(empty);
  const [initial, setInitial] = useState<SceneDraft>(empty);
  const [original, setOriginal] = useState<Scene | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(Boolean(id));
  const [saving, setSaving] = useState(false);
  const [revision, reload] = useState(0);
  const [saved, setSaved] = useState(false);
  const busy = useRef(false);
  const createdId = useRef<string>();
  useEffect(() => {
    const controller = new AbortController();
    const targetId = id ?? createdId.current;
    setError(null);
    setLoading(Boolean(targetId));
    setSaved(false);
    if (!targetId) {
      setDraft({ ...empty, animeId });
      setInitial({ ...empty, animeId });
      setOriginal(null);
      return () => controller.abort();
    }
    void sceneService
      .get(targetId, controller.signal)
      .then((value) => {
        if (controller.signal.aborted) return;
        setOriginal(value);
        setDraft(toDraft(value));
        setInitial(toDraft(value));
      })
      .catch((cause) => {
        if (!controller.signal.aborted) setError(cause);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [id, revision, animeId]);
  async function save() {
    if (busy.current) return;
    busy.current = true;
    setSaving(true);
    setError(null);
    setSaved(false);
    try {
      const result = await sceneService.save(draft, original);
      createdId.current = result.id;
      setOriginal(result);
      setDraft(toDraft(result));
      setInitial(toDraft(result));
      setSaved(true);
    } catch (cause) {
      setError(cause);
    } finally {
      busy.current = false;
      setSaving(false);
    }
  }
  return {
    draft,
    setDraft,
    original,
    error,
    loading,
    saving,
    saved,
    save,
    dirty: isDraftDirty(draft, initial),
    reload: () => reload((value) => value + 1),
  };
}
