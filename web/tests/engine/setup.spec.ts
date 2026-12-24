import { spawn } from "node:child_process";
import { expect, test } from "@playwright/test";
import { createJob, PNG } from "../helpers";

const PORT = 3190;

/** The same build with other settings, for as long as one test needs it. */
async function withApp(env: Record<string, string>, run: (log: () => string) => Promise<void>) {
  const app = spawn(process.execPath, ["node_modules/next/dist/bin/next", "start", "-p", String(PORT)], {
    env: { ...process.env, ENGINE_MODE: "mock", BLOB_READ_WRITE_TOKEN: "", GITHUB_TOKEN: "", STRIPE_SECRET_KEY: "", ENGINE_CALLBACK_SECRET: "", ...env },
  });
  let said = "";
  for (const out of [app.stdout, app.stderr]) out.on("data", (d) => (said += d));
  try {
    await expect.poll(() => fetch(`http://localhost:${PORT}/api/health`).then((r) => r.status, () => 0), { timeout: 30_000 }).toBeGreaterThan(0);
    await run(() => said);
  } finally {
    app.kill();
  }
}
const at = (path: string) => `http://localhost:${PORT}${path}`;

test("WEB-12: with the mock engine nothing real can be sold, and health says so", async ({ request }) => {
  await withApp({ STRIPE_SECRET_KEY: "sk_test_x" }, async () => {
    const res = await request.get(at("/api/health"));
    expect(res.status()).toBe(503);
    expect(await res.json()).toMatchObject({ ok: false, engine: "mock", payments: "off" });
    // and there is no secret anyone could know
    for (const secret of ["mock-secret", "", "undefined"])
      expect((await request.get(at("/api/engine/runs/x"), { headers: { Authorization: `Bearer ${secret}` } })).status()).toBe(401);
  });
});

test("WEB-07: when the day's engine runs are used up, new designs wait until tomorrow", async ({ playwright }) => {
  await withApp({ MAX_RUNS_PER_DAY: "0" }, async () => {
    const request = await playwright.request.newContext({ baseURL: at("") });
    const res = await createJob(request);
    expect(res.status()).toBe(503);
    expect((await res.json()).error).toContain("fully booked for today");
    await request.dispose();
  });
});

test("WEB-12: production without storage, secrets or alerts is not healthy", async ({ request }) => {
  await withApp({ ENGINE_MODE: "github", VERCEL_ENV: "production", STRIPE_SECRET_KEY: "sk_test_x", STRIPE_WEBHOOK_SECRET: "", ALERT_WEBHOOK_URL: "" }, async () => {
    const { ok, problems } = await (await request.get(at("/api/health"))).json();
    expect(ok).toBe(false);
    for (const name of ["GITHUB_TOKEN", "ENGINE_CALLBACK_SECRET", "STRIPE_WEBHOOK_SECRET", "BLOB_READ_WRITE_TOKEN", "alerts"])
      expect(problems.join("\n")).toContain(name);
  });
});

test("WB-12: an engine without an alert webhook is said loudly at start, and in health; it still starts", async ({ request }) => {
  await withApp({ ENGINE_MODE: "github", GITHUB_TOKEN: "x", ENGINE_CALLBACK_SECRET: "y", ALERT_WEBHOOK_URL: "" }, async (log) => {
    await expect.poll(log).toContain('"event":"config_problem"');
    expect(log()).toContain("ALERT_WEBHOOK_URL is not set");
    const res = await request.get(at("/api/health"));
    expect((await res.json()).problems.join()).toContain("ALERT_WEBHOOK_URL");
  });
});

test("WB-09: the live site does not serve the legal drafts", async ({ request }) => {
  await withApp({ VERCEL_ENV: "production" }, async () => {
    for (const name of ["terms", "privacy", "retention"]) expect((await request.get(at(`/draft/${name}`))).status(), name).toBe(404);
  });
});

test("WB-04: without the agent setting, the kinds only the agent makes are not offered", async ({ page }) => {
  await withApp({ ENGINE_AGENT_BUILD: "" }, async () => {
    await page.goto(at("/"));
    await expect(page.getByRole("button", { name: "Bracelet" })).toBeVisible();
    await expect(page.getByRole("button", { name: "Anklet" })).toHaveCount(0);
    const res = await page.request.post(at("/api/jobs"), {
      multipart: { photo: { name: "a.png", mimeType: "image/png", buffer: PNG }, piece_type: "anklet", size: '{"kind":"length","value":"23","unit":"cm"}' },
    });
    expect(res.status()).toBe(400);
  });
});
