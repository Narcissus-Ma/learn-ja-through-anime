import { Input, InputNumber, Select } from 'antd';
import { useTranslation } from 'react-i18next';
import { appLocales } from '@/features/i18n/locale';
import { localizedValueStatus, type LocalizedValue as Value } from '../localized-value';
interface Props {
  name: string;
  value: Value;
  locale: string;
  tags?: boolean;
  disabled?: boolean;
  onChange: (value: Value) => void;
}
export function LocalizedField({ name, value, locale, tags, disabled, onChange }: Props) {
  const { t } = useTranslation();
  const dictionary = value !== null && typeof value === 'object' && !Array.isArray(value);
  const raw = dictionary ? value[locale] : value;
  const mode =
    value === undefined ? 'missing' : value === null ? 'null' : dictionary ? 'localized' : 'common';
  function update(text: string) {
    const next = tags
      ? text === ''
        ? []
        : text.split('\n')
      : typeof raw === 'number' && text !== ''
        ? Number(text)
        : text;
    onChange(dictionary ? { ...value, [locale]: next } : next);
  }
  return (
    <div>
      <label htmlFor={`field-${name}`}>{t(`admin.${name}`)}</label>
      <Select
        disabled={disabled}
        aria-label={`${t(`admin.${name}`)} ${t('admin.storage')}`}
        value={mode}
        style={{ width: '100%', marginBlock: 8 }}
        onChange={(next) =>
          onChange(
            next === 'missing'
              ? undefined
              : next === 'null'
                ? null
                : next === 'localized'
                  ? { [locale]: raw ?? (tags ? [] : '') }
                  : (raw ?? (tags ? [] : '')),
          )
        }
        options={['missing', 'null', 'common', 'localized'].map((key) => ({
          value: key,
          label: t(`admin.${key}`),
        }))}
      />
      {mode !== 'missing' &&
        mode !== 'null' &&
        (typeof raw === 'number' ? (
          <InputNumber
            id={`field-${name}`}
            disabled={disabled}
            value={raw}
            onChange={(next) => {
              if (next !== null && Number.isFinite(next))
                onChange(dictionary ? { ...value, [locale]: next } : next);
            }}
          />
        ) : (
          <Input.TextArea
            disabled={disabled}
            id={`field-${name}`}
            rows={name === 'description' ? 12 : name === 'summary' ? 5 : 2}
            value={
              Array.isArray(raw)
                ? raw.join('\n')
                : typeof raw === 'string' || typeof raw === 'number'
                  ? raw
                  : ''
            }
            onChange={(event) => update(event.target.value)}
          />
        ))}
      {name === 'episode' && mode !== 'missing' && mode !== 'null' && (
        <Select
          aria-label={t('admin.episodeType')}
          disabled={disabled}
          value={typeof raw === 'number' ? 'number' : 'string'}
          options={[
            {
              value: 'number',
              label: t('admin.number'),
              disabled: raw !== undefined && raw !== null && !Number.isFinite(Number(raw)),
            },
            { value: 'string', label: t('admin.text') },
          ]}
          onChange={(type) => {
            const next = type === 'number' ? Number(raw ?? 0) : String(raw ?? '');
            onChange(dictionary ? { ...value, [locale]: next } : next);
          }}
        />
      )}
      {dictionary && (
        <div>
          <small>
            {raw === undefined
              ? t('admin.translationMissing')
              : raw === null
                ? t('admin.null')
                : t('admin.translationStored')}
          </small>{' '}
          <Select
            disabled={disabled}
            aria-label={`${t(`admin.${name}`)} ${t('admin.localeValue')}`}
            value={raw === undefined ? 'missing' : raw === null ? 'null' : 'value'}
            options={['missing', 'null', 'value'].map((key) => ({
              value: key,
              label: t(`admin.${key}`),
            }))}
            onChange={(next) => {
              const copy = { ...value };
              if (next === 'missing') delete copy[locale];
              else copy[locale] = next === 'null' ? null : tags ? [] : '';
              onChange(copy);
            }}
          />
        </div>
      )}
      <p>
        <small>
          {mode === 'common' && <>{t('admin.sharedLanguages')} </>}
          {appLocales
            .map(
              (language) =>
                `${language}: ${t(`admin.${localizedValueStatus(value, language).status}`)}`,
            )
            .join(' · ')}
        </small>
      </p>
      {tags && <small>{t('admin.tagsHint')}</small>}
    </div>
  );
}
