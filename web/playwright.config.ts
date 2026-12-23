import path from "node:path";
import { defineConfig, devices } from "@playwright/test";

const PORT = Number(process.env.PORT || 3100);
const ENGINE_PORT = PORT + 1; // the same build, set up like production, with stand-ins for every outside service
const FAKE_PORT = PORT + 2;
export const FAKE_URL = `http://127.0.0.1:${FAKE_PORT}`;

// a developer's own .env must not leak into the tests
const NOTHING_REAL = {
  ENGINE_CALLBACK_SECRET: "test-callback-secret",
  STRIPE_SECRET_KEY: "",
  STRIPE_WEBHOOK_SECRET: "",
  BLOB_READ_WRITE_TOKEN: "",
  GITHUB_TOKEN: "",
  ALERT_WEBHOOK_URL: "",
  RESEND_API_KEY: "",
};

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
    { name: "desktop", use: { ...devices["Desktop Chrome"] }, testIgnore: /engine\// },
    { name: "mobile", use: { ...devices["Pixel 7"] }, testMatch: /mobile\.spec\.ts/ },
    {
      name: "engine",
      use: { ...devices["Desktop Chrome"], baseURL: `http://localhost:${ENGINE_PORT}` },
      testMatch: /engine\/.*\.spec\.ts/,
      // one at a time: the tests read the last thing the app sent to the shared stand-ins
      workers: 1,
      fullyParallel: false,
    },
  ],
  webServer: [
    {
      // production build with the mock engine and mock payments; no secrets needed
      command: `npm run build && npx next start -p ${PORT}`,
      url: `http://localhost:${PORT}/api/health`,
      timeout: 240_000,
      reuseExistingServer: !process.env.CI,
      env: {
        ...NOTHING_REAL,
        ENGINE_MODE: "mock",
        MOCK_SPEED: "0.15",
        ALLOW_MOCK_PAYMENTS: "1",
        PUBLIC_APP_URL: `http://localhost:${PORT}`,
        MAX_DESIGNS_PER_CLIENT_PER_DAY: "100000",
        MAX_REPORTS_PER_CLIENT_PER_DAY: "100000",
        MAX_RUNS_PER_DAY: "100000",
        MAX_BUILDS_PER_DAY: "100000",
        MAX_BUILDS_PER_CLIENT_PER_DAY: "100000",
      },
    },
    { command: `node tests/fakes/server.mjs ${FAKE_PORT}`, url: `${FAKE_URL}/_state`, reuseExistingServer: !process.env.CI },
    {
      command: `npx next start -p ${ENGINE_PORT}`,
      url: `http://localhost:${ENGINE_PORT}/api/health`,
      reuseExistingServer: !process.env.CI,
      env: {
        ...NOTHING_REAL,
        NODE_OPTIONS: `--require ${path.resolve("tests/fakes/preload.cjs")}`,
        FAKE_SERVICES_URL: FAKE_URL,
        ENGINE_MODE: "github",
        ENGINE_AGENT_BUILD: "on",
        GITHUB_TOKEN: "fake-github-token",
        STRIPE_SECRET_KEY: "sk_test_fake",
        STRIPE_WEBHOOK_SECRET: "whsec_fake",
        BLOB_READ_WRITE_TOKEN: "vercel_blob_rw_store_fake",
        VERCEL_BLOB_RETRIES: "0",
        RESEND_API_KEY: "re_fake",
        MAIL_FROM: "Studio <studio@example.test>",
        SUPPORT_EMAIL: "help@example.test",
        ALERT_WEBHOOK_URL: "https://alerts.example.test/hook",
        PUBLIC_APP_URL: `http://localhost:${ENGINE_PORT}`,
        MAX_DESIGNS_PER_CLIENT_PER_DAY: "3",
        MAX_RUNS_PER_DAY: "100000",
        MAX_BUILDS_PER_DAY: "100000",
        MAX_BUILDS_PER_CLIENT_PER_DAY: "6",
      },
    },
  ],
});
