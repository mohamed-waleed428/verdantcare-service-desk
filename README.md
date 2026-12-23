# VerdantCare: Office Plant Service Contracts

A service desk for VerdantCare Office Plants, a small business that installs
indoor plants and keeps them alive for offices, clinics, and shared spaces.
Built with Python, Flask, and SQLite.

![VerdantCare dashboard](screenshot.png)

## The problem

Office managers lose real money on plants nobody owns. Reception waters when
they remember, plants die in client-facing areas, and replacements come out
of the office budget. One demo client was losing about $2,646 a year to dead
plants and staff time. Doing nothing for 12 months costs the same again.

## The mechanism

- **Discovery before any pitch.** Each client starts with a hypothesis the
  client corrects, then 12 questions spread across the call: what triggered
  this now, how care works today, what it costs in staff hours and replaced
  plants, what success looks like, who approves, who pays, and when payments
  run. The proposal stays locked until the cost is quantified, the client did
  most of the talking, and a concrete next step is booked.
- **Three monthly plans, picked by the client.** Essential, Growth, and
  Premium, each with a clear included list, a clear not-included list, and a
  bonus instead of a discount. No hourly billing, where the cheapest offer
  wins and the work still has to be done.
- **An 8-part written agreement, generated from the client record.** Parties,
  scope with what is not included, timeline, payment, revisions, ownership,
  ending the contract, signatures. Deposit before work starts, balance due
  date stated, ownership passes only after full payment, portfolio right
  kept. If client access arrives late, delivery moves by the same number of
  days, exactly as the agreement says. Every number and date is checked
  before the agreement is produced.
- **Payment as a system, not a nicer email.** The approver, the payer, and
  the payment-run day are recorded at discovery. Invoices carry the PO
  number and a work summary so the paying person can approve without asking
  questions. Reminders are set once, in advance: three days before, due
  date, one week late, two weeks late with new work paused, final notice at
  30 days. Late terms are agreed in the contract, not invented later.
- **Revisions with a limit.** Two rounds of layout changes included. Extra
  rounds are priced and agreed in writing before the work starts.
- **A one-page case study, not a portfolio.** Problem with a number,
  mechanism, result. A result is only printed when it was measured. Until
  then the page says what will be counted after the first month.

## The result

The demo data shows the three stages a real client passes through: a dental
practice with discovery finished and a proposal ready, a law firm mid-install
whose late access moved delivery by the agreed days, and a clinic on a
monthly plan with a measured result and one overdue invoice already in the
reminder ladder. The test suite covers the discovery gate, the cost maths,
tier choice, contract checks, the reminder ladder, late fees, and the full
web flow.

## Included / not included

Included: discovery workspace, problem-cost calculator, three plan tiers,
agreement generator, invoice and reminder tracking, revision counter,
case-study page.

Not included: online payments, email sending, user accounts. Those plug in
per client when the business is ready for them.

## Run it

```bash
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000. Demo clients are created on first run.

## Tests

```bash
python tests/test_verdantcare.py
```
