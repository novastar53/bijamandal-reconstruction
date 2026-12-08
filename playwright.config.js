import { defineConfig } from '@playwright/test';

const executablePath = process.env.BIJAMANDAL_CHROMIUM;
export default defineConfig({
  testDir: './tests',
  timeout: 90_000,
  expect: { timeout: 20_000 },
  workers: 1,
  use: {
    baseURL: 'http://localhost:4173/bijamandal-reconstruction/',
    viewport: { width: 1280, height: 900 },
    launchOptions: {
      executablePath,
      args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
    },
  },
  webServer: {
    command: 'node tests/serve.mjs',
    url: 'http://localhost:4173/bijamandal-reconstruction/',
    reuseExistingServer: false,
  },
});
