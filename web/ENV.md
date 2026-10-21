# Web app secrets and settings

Secrets live only in Vercel (project → Settings → Environment Variables) and GitHub (repo → Settings →
Secrets and variables → Actions). **Never commit them.** `web/.env*` is git-ignored.

## Secrets (the founder pastes these)

| Name | Where | What it is | How to get it |
|---|---|---|---|
| `GITHUB_TOKEN` | Vercel | Fine-grained token that starts the engine job and reads its result files | github.com → Settings → Developer settings → Fine-grained tokens → *Generate*: Repository access **Only `jewelrycad-hybrid`**; permissions **Actions: Read and write**, **Contents: Read-only**, **Issues: Read and write** (factory casting reports open a `field-report` issue); expiry 1 year |
| `STRIPE_SECRET_KEY` | Vercel | Stripe **test** key, `sk_test_…` (live keys are refused by the app on purpose) | dashboard.stripe.com → toggle **Test mode** → Developers → API keys → Secret key |
| `BLOB_READ_WRITE_TOKEN` | Vercel | Storage for photos, renders and files | Set automatically when a Blob store is connected (step 2 below); nothing to paste |
| `ENGINE_CALLBACK_SECRET` | Vercel **and** GitHub Actions secrets | Shared password the engine job uses to report back | Any long random string (at least 32 characters); paste the **same** value in both places |

## Settings (optional, with defaults)

| Name | Default | Meaning |
|---|---|---|
| `ENGINE_MODE` | `github` if `GITHUB_TOKEN` is set, else `mock` | `mock` runs the built-in test engine (no real designs) |
| `GITHUB_REPO` | `ahmadmhdnabilalzain-bot/jewelrycad-hybrid` | Where `engine.yml` lives |
| `ENGINE_WORKFLOW` | `engine.yml` | Workflow file name |
| `ENGINE_REF` | `main` | Branch the job runs from |
| `PUBLIC_APP_URL` | Vercel production URL | Address the engine calls back to. Set it if you use a custom domain |
| `ALLOW_MOCK_PAYMENTS` | off | `1` = a test "pay" button without Stripe. Dev and tests only; never in production |
| `MOCK_SPEED` | `1` | Mock engine speed factor (tests use `0.15`) |

## One-time deployment (about 5 minutes, only pasting)

1. **Create the project:** open <https://vercel.com/new>, import `ahmadmhdnabilalzain-bot/jewelrycad-hybrid`,
   set **Root Directory** to `web`, and click **Deploy**. Framework, install and build commands come from
   `web/vercel.json`.
2. **Storage:** in the project, open **Storage → Create → Blob**, choose **Private** access, and connect it to
   the project (all environments). This adds `BLOB_READ_WRITE_TOKEN`. From here the app works end to end with the test engine (Vercel's
   disk is read-only, so storage is required).
3. **Secrets:** in **Settings → Environment Variables**, paste `GITHUB_TOKEN`, `STRIPE_SECRET_KEY` and
   `ENGINE_CALLBACK_SECRET` (Production and Preview).
4. **Engine secret:** in GitHub, **Settings → Secrets and variables → Actions → New repository secret**:
   `ENGINE_CALLBACK_SECRET`, the same value as in step 3.
5. **Redeploy** (Deployments → ⋯ → Redeploy). Check `https://<your-app>/api/health`: it should say
   `"engine":"github","payments":"stripe","storage":"blob"`.

Notes:
- Until `engine.yml` is merged, keep `ENGINE_MODE=mock` in Vercel, or the app tries to start a workflow that does
  not exist yet.
- Preview deployments sit behind Vercel's login (Deployment Protection), so the engine cannot call back to
  them. Run real engine jobs against the production URL, or add a Protection Bypass for Automation.
- Payment is confirmed when the customer returns from Stripe Checkout (the app asks Stripe directly), so no
  webhook is needed for test mode.
