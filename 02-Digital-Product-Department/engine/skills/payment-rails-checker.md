---
name: payment-rails-checker
description: "Write the Gate 0 test steps + record Boss's result — never"
---

# Skill: Payment-Rails Checker

**Role:** Write the Gate 0 test steps + record Boss's result — never
signs up itself.
**Status: Gate 0 NOT PASSED** — no rail approved (Polar candidate awaiting Boss's approval; Lemon Squeezy is DEAD).

## Rails (research report §2 — verified live 2026-11-12)

| Platform | For a BD founder? | Fee per sale | Payout | Verdict |
|---|---|---|---|---|
| **Lemon Squeezy** | **DEAD** — new store sign-ups closed 2026-11-16; payment processing stops 2027-03-31 | 5% + $0.50 was the old fee | Closed | **DEAD. Never test, never list.** |
| **Polar** | YES — BD is on the seller/payout list via Stripe Connect Express [STRONG INDICATION] | 5% + $0.50 (+1.5% non-US card); a $49 sale nets $46.05 | 7-day settlement for new orgs; account review up to 14 days | **Verified candidate — NOT approved. Activation BLOCKED until Boss approves it.** BD individual-vs-business eligibility: UNKNOWN — check before committing. |
| **Gumroad** | YES — bank payouts in BDT to a BD bank [VERIFIED] | 10% + $0.50 plus 2.9% + $0.30 card processing (≈12.9% + $0.80 effective); 30% via Discover | $100 min; weekly (BD payout day Tuesday); 7-day hold | Fallback. **LLC catch: register as an INDIVIDUAL in Bangladesh, not as MAINUDDIN LLC** — the bank account must be in the country where the business is registered, and the LLC is US-registered with no US bank. |
| **Paddle** | YES, conditional — BD is not on the unsupported-countries list [VERIFIED] | 5% + $0.50, all-inclusive | $100 min; monthly, by the 15th; wire or Payoneer (Payoneer is Boss's LOCKED — use wire; $15 SWIFT fee for BD: UNKNOWN) | Viable but gated by approval review; approval can be refused without reason. |
| **Etsy** | **NO** — BD is not on the eligible-countries list [VERIFIED] | — | — | **Hard no. Do not build on Etsy.** |

Worked example, $49 sale (US card): Polar keeps $46.05 (candidate, NOT approved); Gumroad ~$41.88. (Lemon Squeezy is DEAD — its old $46.05 figure no longer applies.) Cash timing (Polar):
sale → bank ≈ 1–2 weeks (7-day settlement for new orgs).

## Inputs

- `02-Digital-Product-Department/gate0-status.md` — the only true source
  for Gate 0 ("Status: PASSED" not written means NOT PASSED)
- Research report §2 + `notes/payment-rails-verification-20261112.md`
- Boss's result (pass / fail / what it said, screenshot if available)

## Step-by-step method

### Gate 0 test (Boss's step, ~15 min, $0 — after Boss approves a rail)
1. Boss approves a payment rail by name (Polar is the verified candidate — NOT approved; Lemon Squeezy is DEAD). No sign-up before the approval.
2. **Sign up on the approved rail as an individual** (not MAINUDDIN LLC — the LLC is
   US-registered with no US bank, so individual is the right path).
3. Look at the payout method — check whether BD bank payout is available.
4. Report the result: pass / fail / what it said (a screenshot helps).

### Depending on the result
- **Pass:** start the rest of Phase 2 — complete the PA list to 100, Gate 1
  (check the cadence against AAHA/PetDesk), QA the DRAFT kit, list it on the
  approved rail, launch.
- **Fail:** test the backup rail — **Gumroad** (BD bank payout exists, must
  register as an individual, not an LLC). If all rails are closed, the product
  track is KILLed — Boss is told.
- **All rails closed:** product track fully **KILL**ed — the kit will not be built,
  Boss will be told. A product cannot be built with no way to receive money.

### Recording the result
- When Boss reports the result (in the 3D office dashboard's Gate 0 room or in chat), Mira
  will update the top **Status line** of `gate0-status.md`. The Chief's code
  does not treat Gate 0 as passed on its own — only the Status line is the source.
- **Dead rail:** Lemon Squeezy is DEAD — new store sign-ups closed 2026-11-16;
  its old signup flow triaged toward Stripe Managed Payments, where Bangladesh
  is excluded. Never test it.

## Output format

- Gate 0 test steps (for Boss, 4 steps) + a record of the result: date, rail,
  result (PASSED / FAILED + reason), next rail (if any).
- The Status line's real state — never a guess.

## Gate

- This role has no gate — it is only checking + recording.
- But signing up is Boss's own step — Elora never logs in/signs up with
  Boss's password.

## Honest limits

- **Gate 0 NOT PASSED** — the test has not happened. No store has been opened on any rail yet.
- Lemon Squeezy is DEAD (sign-ups closed 2026-11-16; payment processing stops 2027-03-31) — so the
  customer list + files must stay exportable.
- Polar's BD individual-vs-business eligibility is **UNKNOWN** — it must be checked before
  committing.
- **Etsy is never in the plan** — closed for Bangladesh, hard no.
- **BOSS INPUT REQUIRED:** the Gate 0 test result — Boss will sign up himself
  and report it. Without this result, this role has nothing more to do.
