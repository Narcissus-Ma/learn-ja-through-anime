import { useTranslation } from 'react-i18next';
import { MediaLibrary } from '@/features/admin/components/media-library';
export default function MediaPage() {
  const { t } = useTranslation();
  return (
    <>
      <h2>{t('admin.media')}</h2>
      <MediaLibrary />
    </>
  );
}
