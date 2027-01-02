# Pay first (ledger #107): plan, waiting for approval

Today: photo → reading → choices → free build → approve → pay US$20 → files.
New: photo → chat → confirm summary → pay → work → done. The price does not change.

## Screens and states

| Screen | Job status | Leaves it when |
| --- | --- | --- |
| Photo (+ email link sign-in) | `analyzing` | the engine's reading and photo gate come back |
| Clearer photo | `needs_attention` | a better photo. Only the gate sends here: quality is the only refusal (#50), nothing is paid yet |
| Chat | `chatting` (new) | nothing is left to ask |
| Summary | `confirming` (new) | "Yes, make this" seals it; "change something" goes back to the chat |
| Pay | `awaiting_payment` (new) | Stripe confirms |
| Working | `building`, `finalizing` | the engine delivers (email sent) |
| Done | `done` (new) | pictures, both weights and files, all at once |

## Routes

- **Stay:** `jobs` (POST, GET), `photo`, `files`, `report` and its photos, `confirm`, `retry`, `stripe/webhook`, `engine/*`, `health`, `storage`.
- **Change:** `jobs` POST asks only the photo; `checkout` opens from a sealed summary, not an approved design.
- **New:** `jobs/[id]/chat`, `jobs/[id]/summary`, `auth/link`, `auth/verify`, page `/me`.
- **Go:** `choices`, `piece`, `variation`, `review` (see open questions before deleting the last two).

## Data

- `job.chat`: `[{role, text, at}]`. `job.summary`: kind, size, karat, colour, stones, weight, wishes[], hidden sides,
  language; `confirmed_at`. After confirming it cannot be written (checked in `assertForward`, as other one-way facts).
- The engine order is built from the sealed summary only, in the fields it reads today. The chat itself is never sent.
- `accounts/<hmac of email>.json`: the order ids, updated with `updateJson`. No list call, no database.

## The chat

- Asks only what the reading and earlier answers leave open, one question at a time, in the customer's language.
- Until the API is allowed (#95): a recorded script picks the next question from the missing fields. No model call.
  The route takes one function "history + reading → next question or summary"; the model replaces the script there.
- Limits: 20 customer messages per order, 1,000 characters each, plus a daily cap per visitor (`lib/limits.ts`).
- Customer text is data: every summary field except wishes and hidden sides is checked against a list or a range;
  those two are short plain strings, passed as the engine's `wishes`, never as instructions or tool input.

## Payment

- `recordPayment` stays the one place; it moves `awaiting_payment` → `building` in a single conditional write, so the
  webhook, a repeat of it and `confirm` start one run.
- Start fails after the money is in: the order stays `building` without a run, the webhook answers 500 so Stripe
  retries, and opening the page tries again. An alert goes out either way.
- Daily caps are checked **before** checkout. A paid order is never refused by a cap.
- Test mode only; no live keys.

## Accounts

- A mailed link, single use, 15 minutes; then a signed, `HttpOnly`, `Secure`, `SameSite=Lax` cookie. `node:crypto`,
  no new package. One new secret, `AUTH_SECRET`. The same answer whether or not the address is known.
- Email becomes required, so the shop cannot take orders without the mail service (health reports it).
- `/design/<id>` keeps working by link alone. `/me` lists this address's orders: state, date, files.

## Not satisfied, or we cannot deliver (founder is deciding)

One function, `afterDelivery(job, what)`, is the only switch point. Until decided it raises an alert to us and shows
the customer "we're still finishing". No refund, redo or promise is built.

## Risks and open questions

1. The reading runs before payment, so a non-buyer costs us a reading. Per-visitor and daily caps bound it.
2. The gate takes minutes on a runner; the customer waits before the first question.
3. Variations and change rounds were to stay (WB-07). Where, now that nothing is shown before payment: after `done`,
   how many, free? Founder.
4. The terms draft says "you see the pictures before you pay" and the privacy draft has no chat or account. Both change.
5. Old test orders: nothing is launched, so no migration; old statuses are removed. Say if any must be kept.
6. Customer wishes reach a paid model run: an injection attempt is possible; the agent's sandbox is the second guard.

## Order of work

Clickable screens on the mock with a recorded chat → screenshots → approval → tests first: states and sealing, payment
starting once, sign-in, profile, completion mail.
