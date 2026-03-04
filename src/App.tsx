import React, { useEffect, useMemo } from 'react';
import { ConfigProvider, theme as antdTheme } from 'antd';
import enUS from 'antd/locale/en_US';
import jaJP from 'antd/locale/ja_JP';
import zhCN from 'antd/locale/zh_CN';
import zhTW from 'antd/locale/zh_TW';
import { useTranslation } from 'react-i18next';

import { normalizeLocale, type AppLocale } from '@/features/i18n';
import { ThemeProvider, useTheme } from '@/features/theme';
import { AppRouter } from '@/router';

const antdLocaleMap: Record<AppLocale, typeof zhCN> = {
  'zh-CN': zhCN,
  'zh-TW': zhTW,
  'en-US': enUS,
  'ja-JP': jaJP,
};

function AppContainer() {
  const { theme } = useTheme();
  const { i18n } = useTranslation();
  const locale = normalizeLocale(i18n.resolvedLanguage ?? i18n.language);
  const antLocale = useMemo(() => antdLocaleMap[locale], [locale]);

  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);

  return (
    <ConfigProvider
      locale={antLocale}
      theme={{
        algorithm: theme === 'dark' ? antdTheme.darkAlgorithm : antdTheme.defaultAlgorithm,
        token: {
          colorPrimary: '#2F6FEB',
          borderRadius: 10,
          colorTextBase: theme === 'dark' ? 'rgba(243, 244, 246, 0.92)' : 'rgba(16, 24, 40, 0.92)',
          colorBgBase: theme === 'dark' ? '#0f172a' : '#ffffff',
          fontFamily:
            '"Hiragino Sans GB", "PingFang SC", "Microsoft YaHei", system-ui, -apple-system, Segoe UI, Roboto, sans-serif',
        },
      }}
    >
      <AppRouter />
    </ConfigProvider>
  );
}

export function App() {
  return (
    <ThemeProvider>
      <AppContainer />
    </ThemeProvider>
  );
}
