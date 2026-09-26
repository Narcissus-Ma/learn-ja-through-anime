import { useEffect, useRef, useState } from 'react';
import {
  animeService,
  isDraftDirty,
  toDraft,
  type Anime,
  type AnimeDraft,
} from '../services/anime-service';
const empty: AnimeDraft = { id: '', title: {} };
export function useAnimeEditor(id?: string) {
  const [draft, setDraft] = useState<AnimeDraft>(empty);
  const [initial, setInitial] = useState<AnimeDraft>(empty);
  const [original, setOriginal] = useState<Anime | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(Boolean(id));
  const [saving, setSaving] = useState(false);
  const [revision, reload] = useState(0);
  const [saved, setSaved] = useState(false);
  const busy = useRef(false);
  useEffect(() => {
    const controller = new AbortController();
    setError(null);
    setLoading(Boolean(id));
    setSaved(false);
    if (!id) {
      setDraft(empty);
      setInitial(empty);
      setOriginal(null);
      return () => controller.abort();
    }
    void animeService
      .get(id, controller.signal)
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
  }, [id, revision]);
  async function save() {
    if (busy.current) return;
    busy.current = true;
    setSaving(true);
    setError(null);
    setSaved(false);
    try {
      const result = await animeService.save(draft, original);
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
