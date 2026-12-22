# Web app (Phase 5)

The customer-facing app: **one photo + main size → choices (karat, weight version, stone type, optional
variations) → job progress → photoreal renders from 6–8 angles → approve or ask for changes → pay $20 →
download the metal STL, 3DM and spec sheet PDF.** Next.js App Router on Vercel (Node runtime); the heavy
engine job runs on GitHub Actions through `.github/workflows/engine.yml` (`engine/contract.py`).

| File | What |
|---|---|
| [`ENGINE_CONTRACT.md`](ENGINE_CONTRACT.md) | How the app and the engine talk |
| [`ENV.md`](ENV.md) | Secrets, settings and the one-time setup |
| `app/` | Pages (`/`, `/design/[id]`, placeholder `/terms`, `/privacy`) and the API (`app/api/`) |
| `components/flow/` | One component for each step of a design |
| `lib/orders.ts` | What a customer can do with a design, step by step |
| `lib/engine.ts`, `lib/engineReports.ts` | Start an engine run; take in what it reports |
| `lib/payments.ts` | Stripe Checkout (test keys only) and its webhook |
| `lib/store.ts`, `lib/blobstore.ts` | Jobs and files in private Vercel Blob storage, or `web/.data/` locally. Every change of a job is atomic |
| `lib/limits.ts`, `lib/alerts.ts`, `lib/mail.ts` | Daily caps; what needs a person; the customer's emails |
| `lib/mock.ts`, `lib/mockEngine.ts` | The test engine: same contract, drawn renders and placeholder files |
| `tests/` | Playwright: the customer's flow on the test engine, and `tests/engine/` with GitHub, Stripe, storage and mail replaced by local stand-ins (`tests/fakes/`) |

## Run it

```bash
cd web
npm ci
npm run dev                      # http://localhost:3000, mock engine + mock payments
npm run lint && npm run typecheck
npx playwright install chromium  # once
npm test                         # builds the app and runs every test, with no outside service
```

CI runs the same three on GitHub Actions (`ci.yml`, job `web`). The coordinator only merges a PR when `web` is green.

## How a design moves

`analyzing` → `choose` → (`varying` → `pick_variation`) → `building` → `review` → `approved` → `paid`. Changes can be asked
for in `review` and `approved`, and lead back to `building`. A build that needs a person is `finalizing` and goes on to
`review` when it is done; the customer never sees it as a failure. `needs_attention` asks for a better photo; `failed`
(only before a build) offers to try again.

Payment is confirmed by Stripe's webhook and, when the customer comes back first, by asking Stripe. Production files are
served only after that, through links that expire. The page's address is the customer's key to the order: the app never
logs it or passes it on.

Not done yet (deferred by the founder): terms, privacy and the branded-design acknowledgment (placeholders only),
accounts, live Stripe keys.
