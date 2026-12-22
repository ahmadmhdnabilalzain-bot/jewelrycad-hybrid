// Stand-ins for GitHub, Stripe, Vercel Blob, the alert webhook and the mail service. Tests read what the app sent
// at GET /_state and steer it with POST /_control. usage: node tests/fakes/server.mjs <port>
import { createHash, randomUUID } from "node:crypto";
import { createServer } from "node:http";

const fresh = () => ({ dispatches: [], issues: [], alerts: [], mails: [], sessions: {}, idempotency: {}, stripeCreates: 0, fail: {}, slowWrites: 0, slowCheckout: 0, blobWrites: [] });
let state = fresh();
const blobs = new Map(); // path → { data, etag, type }

const read = async (req) => {
  const parts = [];
  for await (const c of req) parts.push(c);
  return Buffer.concat(parts);
};

function github(req, url, body) {
  if (state.fail.github) return [state.fail.github, { message: "token expired: ghp_secret" }];
  if (url.pathname.endsWith("/dispatches")) return state.dispatches.push(JSON.parse(body)), [204];
  if (url.pathname.endsWith("/issues")) return state.issues.push(JSON.parse(body)), [201, { number: state.issues.length }];
  return [404, {}];
}

function stripe(req, url, body) {
  if (state.fail.stripe) return [state.fail.stripe, { error: { type: "api_error", message: "down" } }];
  const [, , , , id, action] = url.pathname.split("/"); // /v1/checkout/sessions/<id>/<action>
  if (!id) {
    const key = req.headers["idempotency-key"];
    if (state.idempotency[key]) return [200, state.sessions[state.idempotency[key]]];
    const form = new URLSearchParams(body.toString());
    const sid = `cs_test_${randomUUID().replaceAll("-", "")}`;
    state.stripeCreates += 1;
    state.idempotency[key] = sid;
    state.sessions[sid] = {
      id: sid, object: "checkout.session", status: "open", payment_status: "unpaid", currency: "usd",
      amount_total: Number(form.get("line_items[0][price_data][unit_amount]")), url: `https://checkout.stripe.com/c/${sid}`,
      metadata: { order: form.get("metadata[order]") }, success_url: form.get("success_url"),
    };
    return [200, state.sessions[sid]];
  }
  const s = state.sessions[id];
  if (!s) return [404, { error: { type: "invalid_request_error", message: "No such checkout.session" } }];
  if (action === "expire") {
    if (s.status !== "open") return [400, { error: { type: "invalid_request_error", message: "not open" } }];
    Object.assign(s, { status: "expired", url: null });
  }
  return [200, s];
}

function blob(req, url, body) {
  if (state.fail.blob) return [state.fail.blob, { error: { code: "bad_request", message: "down" } }];
  const refuse = (status, code) => [status, { error: { code, message: code } }];
  const host = req.headers["x-fake-host"];
  const signed = url.searchParams.has("vercel-blob-signature");
  if (!signed && !req.headers.authorization) return refuse(403, "forbidden");
  const answer = (p) => ({ url: `https://store.private.blob.vercel-storage.com/${p}`, downloadUrl: "", pathname: p, size: blobs.get(p).data.length, contentType: blobs.get(p).type, contentDisposition: "", cacheControl: "", uploadedAt: new Date().toISOString(), etag: blobs.get(p).etag });
  if (host.endsWith(".blob.vercel-storage.com")) {
    const b = blobs.get(decodeURIComponent(url.pathname.slice(1)));
    return b ? [200, b.data, { "content-type": b.type, etag: b.etag }] : [404, "not found"];
  }
  const action = url.pathname.replace("/api/blob", "");
  if (action === "/signed-token") {
    const b = JSON.parse(body);
    const payload = Buffer.from(JSON.stringify({ storeId: "store", iat: Date.now(), ...b })).toString("base64url");
    return [200, { delegationToken: `${payload}.sig`, clientSigningToken: "k", validUntil: b.validUntil }];
  }
  if (action === "/delete") return JSON.parse(body).urls.forEach((u) => blobs.delete(new URL(u).pathname.slice(1))), [200, {}];
  const path = url.searchParams.get("pathname") ?? url.searchParams.get("url");
  if (req.method === "PUT") {
    const now = blobs.get(path);
    const match = req.headers["x-if-match"];
    if (match && now?.etag !== match) return refuse(412, "precondition_failed");
    if (!match && now && !signed && req.headers["x-allow-overwrite"] !== "1") return refuse(400, "bad_request");
    blobs.set(path, { data: body, type: req.headers["x-content-type"] ?? "application/octet-stream", etag: `"${createHash("md5").update(body).update(randomUUID()).digest("hex")}"` });
    state.blobWrites.push(path);
    return [200, answer(path)];
  }
  if (url.searchParams.has("url")) return blobs.has(path) ? [200, answer(path)] : refuse(404, "not_found");
  const prefix = url.searchParams.get("prefix") ?? "";
  return [200, { hasMore: false, blobs: [...blobs.keys()].filter((p) => p.startsWith(prefix)).map(answer) }];
}

const collect = (list) => (req, url, body) => (state.fail[list] ? [state.fail[list], {}] : (state[list].push(JSON.parse(body)), [200, { id: "x" }]));
const services = { "api.github.com": github, "api.stripe.com": stripe, "alerts.example.test": collect("alerts"), "api.resend.com": collect("mails") };

createServer(async (req, res) => {
  const url = new URL(req.url, "http://fake");
  const body = await read(req);
  let answer;
  if (url.pathname === "/_state") answer = [200, { ...state, blobs: [...blobs.keys()] }];
  else if (url.pathname === "/_blob") answer = blobs.has(url.searchParams.get("path")) ? [200, blobs.get(url.searchParams.get("path")).data] : [404, "none"];
  else if (url.pathname === "/_control") {
    const c = JSON.parse(body);
    if (c.reset) state = fresh();
    if (c.fail) state.fail = c.fail;
    if (c.slowWrites !== undefined) state.slowWrites = c.slowWrites;
    if (c.slowCheckout !== undefined) state.slowCheckout = c.slowCheckout;
    if (c.pay) Object.assign(state.sessions[c.pay], { status: "complete", payment_status: "paid", url: null });
    answer = [200, {}];
  } else {
    // a write that takes a moment lets requests that arrive together all read the old record first
    if (req.method === "PUT" && state.slowWrites) await new Promise((r) => setTimeout(r, state.slowWrites));
    answer = (services[req.headers["x-fake-host"]] ?? blob)(req, url, body);
    // Stripe has opened the payment page, but its answer takes a moment to arrive
    if (req.headers["idempotency-key"] && url.pathname === "/v1/checkout/sessions") await new Promise((r) => setTimeout(r, state.slowCheckout));
  }
  const [status, data, headers = {}] = answer;
  const raw = Buffer.isBuffer(data) || typeof data === "string";
  res.writeHead(status, { ...(raw ? {} : { "content-type": "application/json" }), ...headers });
  res.end(status === 204 ? undefined : raw ? data : JSON.stringify(data ?? {}));
}).listen(Number(process.argv[2]), "127.0.0.1");
