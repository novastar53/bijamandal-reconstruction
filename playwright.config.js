import { defineConfig } from '@playwright/test';

const executablePath = process.env.BIJAMANDAL_CHROMIUM;
const liveUrl = process.env.BIJAMANDAL_VIEWER_URL;
const hardware = liveUrl || process.env.BIJAMANDAL_TEST_HARDWARE === '1';
export default defineConfig({
  testDir: './tests',
  timeout: 90_000,
  expect: { timeout: 20_000 },
  workers: 1,
  use: {
    baseURL: liveUrl || 'http://localhost:4173/bijamandal-reconstruction/',
    viewport: { width: 1280, height: 900 },
    launchOptions: {
      executablePath,
      args: hardware ? ['--enable-gpu'] : ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
    },
  },
  webServer: liveUrl ? undefined : {
    command: 'node tests/serve.mjs',
    url: 'http://localhost:4173/bijamandal-reconstruction/',
    reuseExistingServer: false,
  },
});
