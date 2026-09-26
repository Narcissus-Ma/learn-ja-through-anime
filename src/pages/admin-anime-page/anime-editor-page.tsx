import { useEffect, useState } from 'react';
import { Alert, Button, Input, Modal, Select, Spin, Tabs } from 'antd';
import { Link, useBlocker, useParams } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { appLocales } from '@/features/i18n/locale';
import { useAppLocale } from '@/features/i18n/use-app-locale';
import { useLogoutProtection } from '@/features/admin/hooks/use-logout-protection';
import { useAnimeEditor } from '@/features/admin/hooks/use-anime-editor';
import { AdminError } from '@/features/admin/components/admin-error';
import { LocalizedField } from '@/features/admin/components/localized-field';
import type { AnimeDraft } from '@/features/admin/services/anime-service';
import { MediaPicker } from '@/features/admin/components/media-library';
import { ApiError } from '@/services/http-client';
import styles from '../admin-page/admin-page.module.less';
export default function AnimeEditorPage() {
  const { animeId } = useParams();
  return <AnimeEditor key={animeId ?? 'new'} animeId={animeId} />;
}
function AnimeEditor({ animeId }: { animeId?: string }) {
  const editor = useAnimeEditor(animeId);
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
  const setField = <K extends keyof AnimeDraft>(key: K, value: AnimeDraft[K]) =>
    editor.setDraft((previous) => {
      const next = { ...previous };
      if (value === undefined) delete next[key];
      else next[key] = value;
      return next;
    });
  const cover = editor.draft.coverMediaId ? 'media' : editor.draft.coverUrl ? 'url' : 'none';
  const [coverMode, setCoverMode] = useState<string | null>(null);
  if (editor.loading) return <Spin aria-label={t('admin.loading')} />;
  if (animeId && !editor.original) return <AdminError error={editor.error} retry={editor.reload} />;
  return (
    <>
      <div className={styles.toolbar}>
        <h2>{t(editor.original ? 'admin.edit' : 'admin.create')}</h2>
        <Link to="/admin/animes">{t('admin.back')}</Link>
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
      {editor.saved && (
        <Alert
          type="success"
          message={t('admin.saved')}
          action={
            <Link to={`/admin/scenes/new?animeId=${encodeURIComponent(editor.original?.id ?? '')}`}>
              {t('admin.addScene')}
            </Link>
          }
        />
      )}
      <form
        className={styles.form}
        onSubmit={(event) => {
          event.preventDefault();
          void editor.save();
        }}
      >
        <div>
          <label htmlFor="anime-id">{t('admin.id')}</label>
          <Input
            id="anime-id"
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
            {(['title', 'summary', 'tags'] as const).map((name) => (
              <LocalizedField
                key={name}
                name={name}
                value={editor.draft[name]}
                locale={locale}
                tags={name === 'tags'}
                disabled={editor.saving}
                onChange={(value) => setField(name, value as AnimeDraft[typeof name])}
              />
            ))}
          </div>
          <label htmlFor="cover-mode">{t('admin.cover')}</label>
          <Select
            id="cover-mode"
            disabled={editor.saving}
            aria-label={t('admin.cover')}
            value={coverMode ?? cover}
            style={{ width: '100%' }}
            onChange={(mode) => {
              setCoverMode(mode);
              editor.setDraft((previous) => ({ ...previous, coverUrl: null, coverMediaId: null }));
            }}
            options={['none', 'url', 'media'].map((value) => ({
              value,
              label: t(`admin.cover-${value}`),
            }))}
          />
          {(coverMode ?? cover) !== 'none' && (
            <div style={{ marginTop: 16 }}>
              <label htmlFor="cover-value">
                {t((coverMode ?? cover) === 'url' ? 'admin.cover-url' : 'admin.cover-media')}
              </label>
              <Input
                id="cover-value"
                value={
                  (coverMode ?? cover) === 'url'
                    ? (editor.draft.coverUrl ?? '')
                    : (editor.draft.coverMediaId ?? '')
                }
                onChange={(event) =>
                  setField(
                    (coverMode ?? cover) === 'url' ? 'coverUrl' : 'coverMediaId',
                    event.target.value,
                  )
                }
              />
              {(coverMode ?? cover) === 'media' && (
                <MediaPicker
                  label={t('admin.pick-cover')}
                  disabled={editor.saving}
                  onSelect={(media) =>
                    editor.setDraft((previous) => ({
                      ...previous,
                      coverUrl: null,
                      coverMediaId: media.id,
                    }))
                  }
                />
              )}
            </div>
          )}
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
          setCoverMode(null);
          editor.reload();
        }}
        onCancel={() => setReloadConfirm(false)}
      >
        <p>{t('admin.leaveDescription')}</p>
      </Modal>
    </>
  );
}
