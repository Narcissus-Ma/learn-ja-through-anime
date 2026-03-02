import React from 'react';
import { ConfigProvider } from 'antd';

import { AppRouter } from '@/router';

export function App() {
  return (
    <ConfigProvider
      theme={{
        token: {
          colorPrimary: '#2F6FEB',
          borderRadius: 10,
          fontFamily:
            '"Hiragino Sans GB", "PingFang SC", "Microsoft YaHei", system-ui, -apple-system, Segoe UI, Roboto, sans-serif',
        },
      }}
    >
      <AppRouter />
    </ConfigProvider>
  );
}
