# Part 4 — No-Show Log + $ Tracker (DRAFT)

**Status: DRAFT — built in F7 (2026-11-28). Gate 0 NOT PASSED — not for sale, no listing, no delivery link.**

## What it is

A log (CSV template: `04-no-show-log-tracker.csv`) plus the three formulas below. The point is simple: the clinic sees its own loss with its own eyes, in its own numbers. The buyer-facing version is a Google Sheet; this file is the DRAFT source — the same columns and the same formulas.

## Columns (CSV template)

| Column | What goes in it |
|---|---|
| date | Date of the missed appointment (YYYY-MM-DD) |
| client_name | Client's name (as in the clinic's own records) |
| pet_name | Pet's name |
| appointment_time | Scheduled time (HH:MM) |
| status | No-show, Late-cancel, or Rebooked |
| rebooked_date | Date the appointment was rebooked for (blank if not rebooked) |
| visit_value_usd | That appointment's value in dollars (default 200 — see below) |

## The three formulas (Sheets syntax)

The clinic copies these into its own Sheet, with the log on a tab called `Log` and the summary on a tab called `Summary`. `Avg visit` is a cell the clinic can change (default 200).

1. **Missed appointments this month** — how many appointments were missed:
   `=COUNTIFS(Log!A:A, ">="&DATE(YEAR(TODAY()), MONTH(TODAY()), 1), Log!A:A, "<"&EOMONTH(TODAY(), 0)+1, Log!E:E, "No-show")`
   (Counts the rows dated this month whose status is No-show. Late-cancels are counted separately if the clinic wants them — same formula with "Late-cancel".)
2. **Estimated $ lost this month** — missed appointments × average visit value:
   `=Missed_this_month * Avg_visit_value`
   (Average visit value defaults to **$200** [VERIFIED — AVMA 2025 Pet Ownership and Demographics Sourcebook: $200 overall, $220 dog, $202 cat]. The clinic should replace 200 with its own average if it knows it — exam-only visits run $56–$129, so a clinic that mostly does exams should use its own number.)
3. **Recovery rate** — the share of missed appointments that got rebooked:
   `=Rebooked / Missed_this_month`
   (Rebooked = rows with a rebooked_date filled in. Format as a percentage.)

## Worked sample (test the formulas on this — the numbers below are the check)

The CSV template ships with 10 SAMPLE rows (clearly marked SAMPLE — not real clients). All 10 are dated in the same sample month, all 10 have status No-show, 4 of them have a rebooked_date, every visit_value_usd is 200.

- Missed this month: **10**
- Estimated $ lost this month: 10 × $200 = **$2,000**
- Recovery rate: 4 ÷ 10 = **40%**

If the clinic's Sheet shows anything else for the sample rows, a formula is wrong — fix it before using the tracker on real data.

## Why the $ figure matters (verified)

- No-show rate **~11%** [VERIFIED — AAHA via VetMedGuide / PetDesk, cited Aug 2024 Vet Practice News].
- Average vet visit **~$200** [VERIFIED — AVMA 2025].
- Arithmetic (labeled estimate): 25 appointments/day × 11% = 2.75 missed/day × 250 working days ≈ 688 missed appointments/year. At $200/visit ≈ **$137,600/year**. At exam-only $95 ≈ **$65,400/year**. A smaller clinic (15 appointments/day) ≈ $39k–$83k/year.
- Honest range used in the kit: **~$50k–$150k/year at risk for a typical clinic.**
- Real-clinic example: PAWS Clinic, 904 no-shows in 2025, 8–9 empty slots a day [VERIFIED — clinic Facebook post, 15 Jan 2026].

## How to use it

1. Log every no-show and late-cancel the same day it happens. Do not wait until the end of the week.
2. When an appointment is rebooked, fill in rebooked_date on the same row — do not add a second row.
3. Read the Summary tab at the end of each month. If the $ lost number is going up, the reminders (Part 1) or the rebooking (Part 2) need attention.
4. Never present the $ lost figure as money the clinic would certainly have collected — it is an estimate (missed appointments × average visit value), and some clients would have cancelled anyway.

## What this part does NOT do

- It does not replace the clinic's practice-management software (PIMS). It works alongside it — 76.5% of practices already use a PIMS [AVMA 2025 via VetAndTech — STRONG INDICATION].
- It does not invent revenue. Every number in it comes from the clinic's own log.
- The sample rows are SAMPLE data. Delete them before using the tracker on real appointments.
