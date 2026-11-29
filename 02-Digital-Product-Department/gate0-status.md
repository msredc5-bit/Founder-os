# Gate 0 — Payment Rail Approval + Signup Test

**Status: NOT PASSED (2026-11-16; no rail approved; Lemon Squeezy DEAD; Polar candidate awaiting Boss's approval)**

> DRAFT — FOUNDER OS F7 re-definition (2026-11-28). This file is the
> Gate 0 status record. It is the ONLY place that can record a pass.

## What Gate 0 is now (F7 re-definition)

Gate 0 passes only when BOTH of these are true:

1. **Boss approves a payment rail.** The rail is a DECISION-GATED
   configuration (see `gate0.py`). No rail is approved today.
2. **The signup/payout test is run on that approved rail** and the
   store opens, the $49 product can be listed, and the payout country
   shows as Bangladesh with Boss's own bank account connected.

Until both are true, the kit is DRAFT only: no listing, no sale, no
delivery link, no launch. Every code path that would launch or sell
fail-closes with `blocked-gate0`.

## The dead rail — Lemon Squeezy is DEAD

Lemon Squeezy is DEAD (sign-ups closed 2026-11-16; payment processing
stops 2027-03-31). Do not go to the Lemon Squeezy site — it is DEAD
(sign-ups closed 2026-11-16). Never test it, never list on it, never
send a buyer there. Any code or doc that still names Lemon Squeezy (DEAD) as a
live rail is stale and must be fixed (see `scripts/check_gate0.py`
check 9, which greps the live files for exactly this).

## The candidate — Polar (verified, NOT approved)

Polar was VERIFIED 2026-11-26 as the replacement candidate:

- Starter plan: $0/month. Fee: 5% + $0.50 per sale — a $49 kit sale
  costs $2.95 in fees and keeps $46.05 (non-US card +1.5% → $3.69).
- Payout: Stripe Connect Express to Boss's OWN Bangladesh bank
  account. Wise/Payoneer/Revolut virtual accounts will NOT work.
- Account review can take up to 14 days; $10 minimum payout; 7-day
  settlement delay for new orgs.

**Activation is BLOCKED until Boss approves Polar.** Boss has not
approved Polar (asked 2026-11-26, still unanswered). Do NOT sign up,
do NOT create a Polar account, do NOT start the review. The signup
test is Boss's own step, after his approval.

## The backup — Gumroad

Gumroad pays Bangladesh creators as an INDIVIDUAL, not as the LLC.
Fee ~12.9% + $0.80 effective; $100 minimum payout. Backup only — it
is not the candidate and is not approved either.

## The test (once a rail is approved)

Boss's steps, in order:

1. Create the account on the approved rail.
2. Add the $49 product (Vet No-Show Recovery Kit).
3. Connect payout to his own Bangladesh bank account and confirm
   Bangladesh shows as the payout country.
4. Confirm the store opens and the product page loads.

Once the rail is approved and the test is run, this file records a
pass with a date and the evidence. Until then the status line above
stays NOT PASSED.

## History

- 2026-11-16: the old Gate 0 test (2026-11-16) was the Lemon Squeezy signup test; it is DEAD and was never run. Gate 0 was NOT PASSED.
- 2026-11-26: Polar VERIFIED as the replacement candidate. Boss's
  approval still pending.
- 2026-11-28 (F7): Gate 0 re-defined in code (`gate0.py`) with the rail
  as a decision-gated configuration. Lemon Squeezy (DEAD) references removed from live Gate 0 code. Kit built as DRAFT (6/6 parts) without the rail.
