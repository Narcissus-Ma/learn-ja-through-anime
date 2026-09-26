import { useState } from 'react';
import { Input, Select } from 'antd';
import { useTranslation } from 'react-i18next';
import { MediaPicker } from './media-library';
interface Props {
  name: string;
  url?: string | null;
  mediaId?: string | null;
  disabled?: boolean;
  onChange: (url: string | null, mediaId: string | null) => void;
}
export function ImageField({ name, url, mediaId, disabled, onChange }: Props) {
  const { t } = useTranslation();
  const [mode, setMode] = useState<string>();
  const active = mode ?? (mediaId ? 'media' : url ? 'url' : 'none');
  return (
    <div>
      <label htmlFor={`${name}-mode`}>{t(`admin.${name}`)}</label>
      <Select
        id={`${name}-mode`}
        aria-label={t(`admin.${name}`)}
        disabled={disabled}
        value={active}
        style={{ width: '100%' }}
        options={['none', 'url', 'media'].map((value) => ({
          value,
          label: t(`admin.image-${value}`),
        }))}
        onChange={(value) => {
          setMode(value);
          onChange(null, null);
        }}
      />
      {active === 'url' && (
        <Input
          aria-label={t(`admin.${name}Url`)}
          disabled={disabled}
          value={url ?? ''}
          onChange={(event) => onChange(event.target.value, null)}
        />
      )}
      {active === 'media' && <p>{mediaId ?? t('admin.noMedia')}</p>}
      <MediaPicker
        label={t(`admin.pick-${name}`)}
        disabled={disabled}
        onSelect={(media) => {
          setMode('media');
          onChange(null, media.id);
        }}
      />
    </div>
  );
}
