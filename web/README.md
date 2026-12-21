# Web app (Phase 5)

The customer-facing app: **one photo + main size → choices (karat, weight version, stone type, optional
variations) → job progress → photoreal renders from 6–8 angles → approve or ask for changes → pay $20 →
download the metal STL, 3DM and spec sheet PDF.** Next.js App Router on Vercel (Node runtime); the heavy
engine job runs on GitHub Actions through `.github/workflows/engine.yml` (`engine/contract.py`).

| File | What |
|---|---|
| [`ENGINE_CONTRACT.md`](ENGINE_CONTRACT.md) | Inputs and callbacks between the app and `engine.yml` |
| [`ENV.md`](ENV.md) | Secrets, settings and the one-time Vercel setup |
| `app/` | Pages (`/`, `/design/[id]`, placeholder `/terms`, `/privacy`) and the API (`app/api/`) |
| `lib/engine.ts` | Starts engine stages (GitHub `workflow_dispatch`), verifies and applies callbacks |
| `lib/mock.ts` | The test engine: same contract, fake renders and files, used until `engine.yml` lands |
| `lib/store.ts` | Jobs and files in Vercel Blob (private), or `web/.data/` locally |
| `lib/payments.ts` | Stripe Checkout, test keys only |
| `tests/` | Playwright smoke tests (full flow, payment gate, callback security, phone layout) |

## Run it

```bash
cd web
npm ci
npm run dev                      # http://localhost:3000, mock engine + mock payments
npm run lint && npm run typecheck
npx playwright install chromium  # once
npm test                         # builds, starts the app with the mock engine, runs the smoke tests
```

CI runs the same three on GitHub Actions (`ci.yml`, job `web`). The coordinator only merges a PR when `web` is green.

## How a design moves

`analyzing` → `choose` → (`varying` → `pick_variation`) → `building` → `review` ⇄ (changes → `building`)
→ `approved` → `paid`. Any engine stage can end in `failed` (retry button). Production files are served only
after payment; the job link (`/design/<uuid>`) is the customer's access key, so keep it private.

Not done yet (deferred by the founder): Terms, Privacy and the branded-design acknowledgment (placeholders
only), accounts and order history, live Stripe keys.
