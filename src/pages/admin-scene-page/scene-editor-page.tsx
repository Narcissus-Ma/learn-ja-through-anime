import { useEffect, useState } from 'react';
import { Alert, Button, Input, Modal, Spin, Tabs } from 'antd';
import { Link, useBlocker, useParams, useSearchParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { appLocales } from '@/features/i18n/locale';
import { useAppLocale } from '@/features/i18n/use-app-locale';
import { useLogoutProtection } from '@/features/admin/hooks/use-logout-protection';
import { useSceneEditor } from '@/features/admin/hooks/use-scene-editor';
import { AdminError } from '@/features/admin/components/admin-error';
import { LocalizedField } from '@/features/admin/components/localized-field';
import type { SceneDraft } from '@/features/admin/services/scene-service';
import { AnimeSelect } from '@/features/admin/components/anime-select';
import { ImageField } from '@/features/admin/components/image-field';
import { MarkdownContent } from '@/components/molecules/markdown-content/markdown-content';
import { MediaPicker } from '@/features/admin/components/media-library';
import { ApiError } from '@/services/http-client';
import styles from '../admin-page/admin-page.module.less';
export default function SceneEditorPage() {
  const { sceneId } = useParams();
  return <SceneEditor key={sceneId ?? 'new'} sceneId={sceneId} />;
}
function SceneEditor({ sceneId }: { sceneId?: string }) {
  const [params] = useSearchParams();
  const editor = useSceneEditor(sceneId, params.get('animeId') ?? '');
  const { t } = useTranslation();
  const appLocale = useAppLocale();
  const [locale, setLocale] = useState<string>(appLocale);
  const [reloadConfirm, setReloadConfirm] = useState(false);
  const blocker = useBlocker(editor.dirty || editor.saving);
  const logoutProtection = useLogoutProtection(editor.dirty, editor.saving);
  useEffect(() => {
    function beforeUnload(event: BeforeUnloadEvent) {
      if (editor.dirty || editor.saving) {
        event.preventDefault();
        event.returnValue = '';
      }
    }
    window.addEventListener('beforeunload', beforeUnload);
    return () => window.removeEventListener('beforeunload', beforeUnload);
  }, [editor.dirty, editor.saving]);
  const setField = <K extends keyof SceneDraft>(key: K, value: SceneDraft[K]) =>
    editor.setDraft((previous) => {
      const next = { ...previous };
      if (value === undefined) delete next[key];
      else next[key] = value;
      return next;
    });

  if (editor.loading) return <Spin aria-label={t('admin.loading')} />;
  if (sceneId && !editor.original) return <AdminError error={editor.error} retry={editor.reload} />;
  return (
    <>
      <div className={styles.toolbar}>
        <h2>{t(editor.original ? 'admin.edit' : 'admin.createScene')}</h2>
        <Link to="/admin/scenes">{t('admin.backScenes')}</Link>
      </div>
      <AdminError
        error={editor.error}
        retry={
          editor.error instanceof ApiError &&
          editor.error.code === 'VERSION_CONFLICT' &&
          !editor.saving
            ? () => setReloadConfirm(true)
            : undefined
        }
      />
      {editor.saved && <Alert type="success" message={t('admin.saved')} />}
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          void editor.save();
        }}
      >
        <div>
          <label htmlFor="scene-id">{t('admin.id')}</label>
          <Input
            id="scene-id"
            value={editor.draft.id ?? ''}
            disabled={Boolean(editor.original) || editor.saving}
            onChange={(event) => setField('id', event.target.value)}
            required
          />
          <small>{t('admin.idHint')}</small>
        </div>
        <fieldset disabled={editor.saving} style={{ border: 0, padding: 0, minWidth: 0 }}>
          <Tabs
            activeKey={locale}
            onChange={setLocale}
            items={appLocales.map((value) => ({ key: value, label: value }))}
          />
          <div className={styles.cards}>
            {(['title', 'imageAlt', 'tags', 'episode', 'description'] as const).map((name) => (
              <LocalizedField
                key={name}
                name={name}
                value={editor.draft[name]}
                locale={locale}
                tags={name === 'tags'}
                disabled={editor.saving}
                onChange={(value) => setField(name, value as SceneDraft[typeof name])}
              />
            ))}
          </div>
          <MediaPicker
            label={t('admin.insertMedia')}
            disabled={editor.saving}
            onSelect={(media) => {
              const value = editor.draft.description;
              const dictionary = value !== null && typeof value === 'object';
              const raw = dictionary ? value[locale] : value;
              const next = `${raw ?? ''}\n\n![](/media/${encodeURIComponent(media.id)})`;
              setField(
                'description',
                dictionary || value == null
                  ? { ...(dictionary ? value : {}), [locale]: next }
                  : next,
              );
            }}
          />
          <section aria-label={t('admin.preview')} className={styles.preview}>
            <h3>{t('admin.preview')}</h3>
            <MarkdownContent>
              {typeof editor.draft.description === 'string'
                ? editor.draft.description
                : (editor.draft.description?.[locale] ?? '')}
            </MarkdownContent>
          </section>
          <label htmlFor="scene-anime">{t('admin.animeId')}</label>
          <AnimeSelect
            value={editor.draft.animeId}
            disabled={editor.saving}
            onChange={(value) => setField('animeId', value)}
          />
          <label htmlFor="scene-order">{t('admin.order')}</label>
          <Input
            id="scene-order"
            type="number"
            step="any"
            value={editor.draft.order ?? ''}
            disabled={editor.saving}
            onChange={(event) =>
              setField('order', event.target.value === '' ? null : Number(event.target.value))
            }
          />
          <ImageField
            key={`image-${editor.original?.version}`}
            name="image"
            url={editor.draft.imageUrl}
            mediaId={editor.draft.imageMediaId}
            disabled={editor.saving}
            onChange={(imageUrl, imageMediaId) =>
              editor.setDraft((previous) => ({ ...previous, imageUrl, imageMediaId }))
            }
          />
          <ImageField
            key={`thumb-${editor.original?.version}`}
            name="thumb"
            url={editor.draft.thumbUrl}
            mediaId={editor.draft.thumbMediaId}
            disabled={editor.saving}
            onChange={(thumbUrl, thumbMediaId) =>
              editor.setDraft((previous) => ({ ...previous, thumbUrl, thumbMediaId }))
            }
          />
        </fieldset>
        <div className={styles.actions}>
          <Button type="primary" htmlType="submit" loading={editor.saving}>
            {t('admin.save')}
          </Button>
          {editor.dirty && <span>{t('admin.unsaved')}</span>}
        </div>
      </form>
      <Modal
        open={blocker.state === 'blocked' || logoutProtection.pending}
        title={t('admin.leaveTitle')}
        okText={t('admin.leave')}
        cancelText={t('admin.stay')}
        okButtonProps={{ disabled: editor.saving }}
        onOk={() => {
          if (logoutProtection.pending) logoutProtection.confirm(true);
          else if (blocker.state === 'blocked') blocker.proceed();
        }}
        onCancel={() => {
          if (logoutProtection.pending) logoutProtection.confirm(false);
          else if (blocker.state === 'blocked') blocker.reset();
        }}
      >
        <p>{t('admin.leaveDescription')}</p>
      </Modal>
      <Modal
        open={reloadConfirm}
        title={t('admin.reloadTitle')}
        okText={t('admin.reload')}
        cancelText={t('admin.cancel')}
        onOk={() => {
          setReloadConfirm(false);
          editor.reload();
        }}
        onCancel={() => setReloadConfirm(false)}
      >
        <p>{t('admin.leaveDescription')}</p>
      </Modal>
    </>
  );
}
