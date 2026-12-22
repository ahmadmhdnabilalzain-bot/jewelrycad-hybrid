import { expect, test } from "@playwright/test";
import { approved, CHOICES, control, finishBuild, getJob, lastRun, readPhoto, state, webhook } from "./shop";

test.beforeEach(() => control({ reset: true }));

const sessions = async () => Object.values((await state()).sessions);

test("WEB-02: pressing Pay again leads to the same payment page", async ({ request }) => {
  const { id } = await approved(request);
  const pay = async () => (await request.post(`/api/jobs/${id}/checkout`)).json();
  const [a, b] = await Promise.all([pay(), pay()]);
  const c = await pay();
  expect(a.url).toContain("checkout.stripe.com");
  expect([b.url, c.url]).toEqual([a.url, a.url]);
  expect((await state()).stripeCreates).toBe(1);
});

test("WEB-02: an expired payment page is replaced by a new one", async ({ request }) => {
  const { id } = await approved(request);
  const first = (await (await request.post(`/api/jobs/${id}/checkout`)).json()).url;
  await request.post(`/api/jobs/${id}/review`, { data: { action: "changes", text: "thinner band" } });
  expect((await sessions()).map((s) => s.status)).toEqual(["expired"]);
  await finishBuild(request, await lastRun());
  await request.post(`/api/jobs/${id}/review`, { data: { action: "approve" } });
  const second = (await (await request.post(`/api/jobs/${id}/checkout`)).json()).url;
  expect(second).not.toBe(first);
  expect((await sessions()).filter((s) => s.status === "open")).toHaveLength(1);
});

test("WEB-02: the webhook marks the order paid without the customer coming back, once", async ({ request }) => {
  const { id } = await approved(request);
  await request.post(`/api/jobs/${id}/checkout`);
  const [s] = await sessions();
  expect((await webhook(request, s.id)).status()).toBe(200); // reported, but not paid: nothing changes
  expect((await getJob(request, id)).paid).toBe(false);
  await control({ pay: s.id });
  expect((await webhook(request, s.id, "whsec_wrong")).status()).toBe(400);
  expect((await getJob(request, id)).paid).toBe(false);
  expect((await Promise.all([1, 2, 3].map(() => webhook(request, s.id)))).map((r) => r.status())).toEqual([200, 200, 200]);
  expect(await getJob(request, id)).toMatchObject({ paid: true, status: "paid" });
  expect((await state()).alerts).toEqual([]);
  expect(await (await request.post(`/api/jobs/${id}/checkout`)).json()).toEqual({ paid: true });
});

test("WEB-02: a paid order is found even when neither webhook nor return arrived", async ({ request }) => {
  const { id } = await approved(request);
  await request.post(`/api/jobs/${id}/checkout`);
  await control({ pay: (await sessions())[0].id });
  // the customer presses Pay again instead of paying twice they get their files
  expect(await (await request.post(`/api/jobs/${id}/checkout`)).json()).toEqual({ paid: true });
  expect((await getJob(request, id)).paid).toBe(true);
  expect((await state()).stripeCreates).toBe(1);
});

test("WEB-02: the return URL alone proves nothing", async ({ request }) => {
  const mine = await approved(request);
  await request.post(`/api/jobs/${mine.id}/checkout`);
  const other = await approved(request);
  await request.post(`/api/jobs/${other.id}/checkout`);
  const [mySession, otherSession] = await sessions();
  await control({ pay: otherSession.id });
  const confirm = (session_id?: string) => request.post(`/api/jobs/${mine.id}/confirm`, { data: { session_id } });
  for (const sid of [undefined, "cs_test_invented", mySession.id, otherSession.id]) expect((await confirm(sid)).status()).toBe(402);
  await control({ pay: mySession.id });
  expect((await confirm(mySession.id)).status()).toBe(200);
  expect((await confirm(mySession.id)).status()).toBe(200);
});

test("WEB-02: a second payment for one order is kept for a refund and reported", async ({ request }) => {
  const { id } = await approved(request);
  await request.post(`/api/jobs/${id}/checkout`);
  const [s] = await sessions();
  await control({ pay: s.id });
  await webhook(request, s.id);
  const other = await approved(request);
  await request.post(`/api/jobs/${other.id}/checkout`);
  const [, second] = await sessions();
  await control({ pay: second.id });
  const forFirst = JSON.stringify({ id: "evt_1", object: "event", type: "checkout.session.completed", data: { object: { ...second, payment_status: "paid", currency: "usd", metadata: s.metadata } } });
  const { default: Stripe } = await import("stripe");
  const signature = Stripe.webhooks.generateTestHeaderString({ payload: forFirst, secret: "whsec_fake" });
  for (let i = 0; i < 2; i++) expect((await request.post("/api/stripe/webhook", { data: forFirst, headers: { "stripe-signature": signature, "Content-Type": "application/json" } })).status()).toBe(200);
  expect((await state()).alerts.map((a) => a.kind)).toEqual(["paid_twice"]);
  expect((await getJob(request, id)).paid).toBe(true);
});

test("WEB-18: changes are possible after approving, until it is paid", async ({ request }) => {
  const { id } = await approved(request);
  await request.post(`/api/jobs/${id}/checkout`);
  await control({ pay: (await sessions())[0].id });
  const refused = await request.post(`/api/jobs/${id}/review`, { data: { action: "changes", text: "thinner band" } });
  expect(refused.status()).toBe(409);
  expect((await getJob(request, id)).status).toBe("paid");
});

test("WEB-02: when Stripe is down the customer is asked to wait, in plain words", async ({ request }) => {
  const { id } = await approved(request);
  await control({ fail: { stripe: 500 } });
  const res = await request.post(`/api/jobs/${id}/checkout`);
  expect(res.status()).toBe(500);
  expect((await res.json()).error).toBe("We hit a snag on our side. Please try again in a minute.");
  await control({ fail: {} });
  expect((await (await request.post(`/api/jobs/${id}/checkout`)).json()).url).toBeTruthy();
});

test("WEB-02: a payment page opened while the design was changing is never offered again", async ({ request }) => {
  const { id } = await approved(request);
  await control({ slowCheckout: 3000 }); // the change request gets in between Stripe opening the page and its answer
  const paying = request.post(`/api/jobs/${id}/checkout`);
  await expect.poll(async () => (await state()).stripeCreates).toBe(1);
  await request.post(`/api/jobs/${id}/review`, { data: { action: "changes", text: "thinner band" } });
  expect((await paying).status()).toBe(409);
  await control({ slowCheckout: 0 });
  await finishBuild(request, await lastRun());
  await request.post(`/api/jobs/${id}/review`, { data: { action: "approve" } });
  const { url } = await (await request.post(`/api/jobs/${id}/checkout`)).json();
  const open = (await sessions()).filter((s) => s.status === "open");
  expect(open).toHaveLength(1);
  expect(url).toContain(open[0].id);
});

test("WEB-23: the files email also goes out when the payment came before the approval", async ({ request }) => {
  const { id } = await readPhoto(request);
  await request.post(`/api/jobs/${id}/choices`, { data: { ...CHOICES, email: "someone@example.test" } });
  await finishBuild(request, await lastRun());
  await request.post(`/api/jobs/${id}/review`, { data: { action: "approve" } });
  await request.post(`/api/jobs/${id}/checkout`);
  const [s] = await sessions();
  await request.post(`/api/jobs/${id}/review`, { data: { action: "changes", text: "thinner band" } });
  await control({ pay: s.id }); // paid at the last moment, heard of only now
  await webhook(request, s.id);
  await finishBuild(request, await lastRun());
  await request.post(`/api/jobs/${id}/review`, { data: { action: "approve" } });
  expect((await getJob(request, id)).status).toBe("paid");
  expect((await state()).mails.map((m) => m.subject)).toContain("Your factory files");
});
