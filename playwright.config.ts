import { defineConfig } from '@playwright/test';

// 可用原始构建建立基线，默认始终校验当前生产构建。
const distDirectory = process.env.E2E_DIST_DIR ?? 'dist';
if (!['dist', 'output/playwright/original-dist'].includes(distDirectory)) {
  throw new Error('E2E_DIST_DIR 仅支持当前构建或已保存的原始构建目录');
}

export default defineConfig({
  testDir: './e2e',
  testMatch: '**/*.spec.ts',
  fullyParallel: false,
  forbidOnly: Boolean(process.env.CI),
  retries: 0,
  workers: 1,
  timeout: 30_000,
  outputDir: 'output/playwright/results',
  snapshotPathTemplate: '{testDir}/snapshots/t07/{platform}/{projectName}/{arg}{ext}',
  // 缺少基线时也应失败，只有人工审核后显式更新。
  updateSnapshots: 'none',
  reporter: [['list'], ['html', { outputFolder: 'output/playwright/report', open: 'never' }]],
  expect: { toHaveScreenshot: { animations: 'disabled', maxDiffPixels: 0 } },
  use: {
    baseURL: 'http://127.0.0.1:4173',
    browserName: 'chromium',
    locale: 'zh-CN',
    timezoneId: 'Asia/Shanghai',
    colorScheme: 'light',
    deviceScaleFactor: 1,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [
    { name: 'desktop', use: { viewport: { width: 1440, height: 1000 } } },
    { name: 'mobile', use: { viewport: { width: 390, height: 844 } } },
  ],
  webServer: [
    {
      command: 'uv run --project backend --frozen python scripts/serve-e2e.py',
      url: 'http://127.0.0.1:8765/health/ready',
      reuseExistingServer: false,
      gracefulShutdown: { signal: 'SIGTERM', timeout: 5000 },
      timeout: 30_000,
    },
    {
      command: `pnpm exec vite preview --host 127.0.0.1 --port 4173 --strictPort --outDir ${distDirectory}`,
      url: 'http://127.0.0.1:4173',
      env: { API_PROXY_TARGET: 'http://127.0.0.1:8765' },
      reuseExistingServer: false,
      gracefulShutdown: { signal: 'SIGTERM', timeout: 5000 },
      timeout: 30_000,
    },
  ],
});
