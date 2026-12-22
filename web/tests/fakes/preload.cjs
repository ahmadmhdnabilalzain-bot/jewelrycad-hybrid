// Loaded into the test app with NODE_OPTIONS=--require: every request to an outside service goes to the fake one
// (server.mjs) instead. Anything not on the list is refused, so a test can never reach the internet.
// eslint-disable-next-line @typescript-eslint/no-require-imports -- node --require only loads CommonJS
const { Agent } = require("undici");

const FAKE = process.env.FAKE_SERVICES_URL;
const faked = (host) => ["api.github.com", "api.stripe.com", "vercel.com", "alerts.example.test", "api.resend.com"].includes(host) || host.endsWith(".blob.vercel-storage.com");

class ToFake extends Agent {
  dispatch(options, handler) {
    const { hostname } = new URL(options.origin);
    if (hostname === "localhost" || hostname === "127.0.0.1") return super.dispatch(options, handler);
    if (!faked(hostname)) throw new Error(`tests must not call ${hostname}`);
    const extra = Array.isArray(options.headers) ? [...options.headers, "x-fake-host", hostname] : { ...options.headers, "x-fake-host": hostname };
    return super.dispatch({ ...options, origin: FAKE, headers: extra }, handler);
  }
}

// the slot both Node's own fetch and the undici package read their dispatcher from
globalThis[Symbol.for("undici.globalDispatcher.1")] = new ToFake();
