# Web app settings

Secrets live only in Vercel (project → Settings → Environment Variables) and GitHub (repo → Settings → Secrets and
variables → Actions). **Never commit them.** `web/.env*` is git-ignored. `/api/health` names what is missing, never a
value, and answers 503 until the setup is complete.

## Needed for real orders

| Name | Where | What it is |
|---|---|---|
| `BLOB_READ_WRITE_TOKEN` | Vercel | Private storage for photos, renders, files and orders. Set by connecting a **private** Blob store |
| `ENGINE_CALLBACK_SECRET` | Vercel **and** GitHub Actions secrets | The password between the app and the engine: a long random string (32 characters or more), the same in both places |
| `ENGINE_APP_URL` | GitHub Actions **variable** (not a secret) | The app's address, e.g. `https://example.com`. The engine only ever talks to this address |
| `GITHUB_TOKEN` | Vercel | Fine-grained token for only this repository, with **Actions: read and write** (starts the engine) and **Issues: read and write** (alerts). It needs no access to contents |
| `STRIPE_SECRET_KEY` | Vercel | Stripe **test** key, `sk_test_…` (the app refuses live keys on purpose) |
| `STRIPE_WEBHOOK_SECRET` | Vercel | Signing secret, `whsec_…`, of a Stripe webhook to `https://<app>/api/stripe/webhook` with the events `checkout.session.completed` and `checkout.session.async_payment_succeeded` |
| `PUBLIC_APP_URL` | Vercel | The app's public address, used in Stripe's return links and in emails. Default: Vercel's production address |

The engine also needs `ANTHROPIC_API_KEY` and `TRIPO_API_KEY` as GitHub Actions secrets.

## Recommended

| Name | Where | What it is |
|---|---|---|
| `ALERT_WEBHOOK_URL` | Vercel | Gets a short JSON message (`text`, `kind`, `reference`) when an order needs a person, e.g. a Slack incoming webhook. GitHub issues are opened as well |
| `SUPPORT_EMAIL` | Vercel | Shown with the order number on the payment and files pages, and in emails |
| `RESEND_API_KEY`, `MAIL_FROM` | Vercel | Email through Resend. With both set, the customer may leave an address and gets three messages: the link, "ready", and the files. Without them the app does not ask |

## Optional

| Name | Default | Meaning |
|---|---|---|
| `ENGINE_MODE` | `github` if `GITHUB_TOKEN` is set, else `mock` | `mock` is the built-in test engine. It makes no real designs, so Stripe is off with it |
| `ENGINE_AGENT_BUILD` | off | `on`: the jeweller agent makes builds, and the kinds only it makes (anklet) are offered. The repository variable of the same name must match |
| `ENGINE_MAX_SECONDS` | `2700` | No new build attempt starts after this many seconds |
| `MAX_DESIGNS_PER_CLIENT_PER_DAY` | `10` | Designs one visitor (IP address) may start in a day |
| `MAX_REPORTS_PER_CLIENT_PER_DAY` | `10` | Casting reports one visitor may send in a day |
| `MAX_BUILDS_PER_CLIENT_PER_DAY` | `12` | Builds one visitor may use in a day, change rounds and retries included |
| `MAX_RUNS_PER_DAY`, `MAX_BUILDS_PER_DAY` | `200`, `40` | Engine runs, and builds, for all visitors together: the most a day can cost |
| `GITHUB_REPO`, `ENGINE_WORKFLOW`, `ENGINE_REF` | this repository, `engine.yml`, `main` | What the app starts |
| `ALLOW_MOCK_PAYMENTS` | off | `1` = a pay button without Stripe. Development and tests only |
| `MOCK_SPEED` | `1` | Speed of the test engine (the tests use `0.15`) |

## First deployment

1. **Project:** <https://vercel.com/new>, import the repository, **Root Directory** `web`, **Deploy**.
2. **Storage:** Storage → Create → Blob, access **Private**, connect it to the project.
3. **Vercel:** add the settings above. **GitHub:** add the secrets, and the variable `ENGINE_APP_URL`.
4. **Stripe** (test mode): Developers → Webhooks → add the endpoint and the two events, and copy its signing secret.
5. **Redeploy**, then open `https://<app>/api/health`: `"ok": true, "engine": "github", "payments": "stripe", "storage": "blob"`.

Preview deployments sit behind Vercel's login, so neither the engine nor Stripe can reach them. Use the production address
for real runs, or set a Protection Bypass for Automation.
