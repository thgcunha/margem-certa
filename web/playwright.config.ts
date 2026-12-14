import { defineConfig } from '@playwright/test';

const origem = 'http://127.0.0.1:5182';

export default defineConfig({
  testDir: './test',
  use: {
    baseURL: origem,
    viewport: { width: 375, height: 812 },
    ...(process.env.CHROME_EXECUTABLE && {
      launchOptions: { executablePath: process.env.CHROME_EXECUTABLE },
    }),
  },
  webServer: {
    command: 'npm run dev -- --host 127.0.0.1 --port 5182 --strictPort',
    url: `${origem}/login`,
    env: { VITE_API_URL: '/api' },
  },
});
