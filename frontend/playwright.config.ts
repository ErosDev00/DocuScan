import { defineConfig } from "@playwright/test";

// Utilise le Chromium installé par `npx playwright install chromium`.
// Variables facultatives (environnements sans accès au téléchargement de Playwright) :
//   PLAYWRIGHT_CHROMIUM_PATH=/chemin/vers/chromium   PLAYWRIGHT_CHROMIUM_ARGS="--no-sandbox ..."
const executablePath = process.env.PLAYWRIGHT_CHROMIUM_PATH || undefined;
const args = (process.env.PLAYWRIGHT_CHROMIUM_ARGS || "").split(" ").filter(Boolean);

export default defineConfig({
  testDir: "./e2e",
  timeout: 90_000,
  expect: { timeout: 20_000 },
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL || "http://localhost:8080",
    viewport: { width: 1366, height: 900 },
    locale: "fr-FR",
    screenshot: "only-on-failure",
    launchOptions: { executablePath, args },
  },
});
