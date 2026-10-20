import { defineConfig, devices } from "@playwright/test";

const PORT = Number(process.env.PORT || 3100);

export default defineConfig({
  testDir: "./tests",
  timeout: 90_000,
  expect: { timeout: 20_000 },
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: { baseURL: `http://localhost:${PORT}`, trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile", use: { ...devices["Pixel 7"] }, testMatch: /mobile\.spec\.ts/ },
  ],
  webServer: {
    // production build with the mock engine and mock payments; no secrets needed
    command: `npm run build && npx next start -p ${PORT}`,
    url: `http://localhost:${PORT}/api/health`,
    timeout: 240_000,
    reuseExistingServer: !process.env.CI,
    env: {
      ENGINE_MODE: "mock",
      MOCK_SPEED: "0.15",
      ALLOW_MOCK_PAYMENTS: "1",
      ENGINE_CALLBACK_SECRET: "test-callback-secret",
      STRIPE_SECRET_KEY: "",
      BLOB_READ_WRITE_TOKEN: "",
      GITHUB_TOKEN: "",
    },
  },
});
