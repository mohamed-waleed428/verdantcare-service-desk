"""Business rules for VerdantCare Office Plants.

The workflow is discovery first, then a written agreement, then recurring
service. Nothing here guesses a price, a date, or a result: every number
comes from the client record or is checked before it is used.
"""
from datetime import date, timedelta

# 12 discovery questions, spread across the call. The first one is a
# hypothesis the client corrects, not a pitch.
DISCOVERY_QUESTIONS = [
    ("hypothesis", "Our guess: plants die because nobody owns watering. How close is that?"),
    ("trigger", "What made you look for help with this now?"),
    ("today", "Walk me through how plant care works in the office today."),
    ("owner", "Who is responsible when a plant starts dying?"),
    ("cost", "Roughly how many staff hours a month go into plant problems?"),
    ("replacements", "How many plants did you replace in the last year?"),
    ("tried", "What have you tried so far, and why did it not stick?"),
    ("success", "If this works, what looks different in three months?"),
    ("measure", "How will you know it worked? What would you count?"),
    ("approver", "Who approves a service like this?"),
    ("payer", "Who actually pays the invoice, and on which day of the month do payments run?"),
    ("next_step", "What is the concrete next step, and when do we meet again?"),
]

# Three monthly rooms. The client picks one. A bonus, never a discount.
TIERS = {
    "essential": {
        "name": "Essential",
        "monthly": 149,
        "visits": 2,
        "bonus": "Free plant health check in month one",
        "included": ["2 care visits a month", "Watering and feeding", "Dead leaf removal"],
        "not_included": ["Plant replacement", "New installations", "Weekend visits"],
    },
    "growth": {
        "name": "Growth",
        "monthly": 249,
        "visits": 4,
        "bonus": "Free seasonal rotation of 5 plants",
        "included": ["Weekly care visits", "Watering, feeding and pruning",
                     "Replacement of plants that die under our care"],
        "not_included": ["New installations", "Outdoor areas", "Weekend visits"],
    },
    "premium": {
        "name": "Premium",
        "monthly": 399,
        "visits": 8,
        "bonus": "Free quarterly redesign of one shared area",
        "included": ["Twice-weekly care visits", "Full care and pruning",
                     "Replacement guarantee", "Monthly condition report"],
        "not_included": ["Construction work", "Outdoor landscaping"],
    },
}

REVISIONS_INCLUDED = 2
EXTRA_REVISION_RATE = 35  # per extra round, agreed in writing first
LATE_FEE_PCT_PER_MONTH = 1.5
REMINDER_OFFSETS = [-3, 0, 7, 14, 30]  # days from the due date


def discovery_state(answers, client_talk_pct):
    """answers: dict of question key -> text. Ready only when the cost is
    quantified and a next step is booked. The client should do most of
    the talking."""
    answered = [k for k, _ in DISCOVERY_QUESTIONS if str(answers.get(k, "")).strip()]
    missing = [k for k, _ in DISCOVERY_QUESTIONS if k not in answered]
    return {
        "answered": len(answered),
        "total": len(DISCOVERY_QUESTIONS),
        "missing": missing,
        "client_talk_ok": client_talk_pct >= 60,
        "ready_for_proposal": not missing and client_talk_pct >= 60,
    }


def problem_cost(hours_lost_month, staff_hour_cost, plants_replaced_year, plant_cost):
    """What the problem costs now, and what doing nothing costs for a year."""
    if min(hours_lost_month, staff_hour_cost, plants_replaced_year, plant_cost) < 0:
        raise ValueError("cost inputs cannot be negative")
    monthly_staff = hours_lost_month * staff_hour_cost
    yearly = monthly_staff * 12 + plants_replaced_year * plant_cost
    return {
        "monthly_staff_cost": round(monthly_staff, 2),
        "yearly_cost": round(yearly, 2),
        "do_nothing_12_months": round(yearly, 2),
    }


def recommend_tier(plant_count, floors):
    if plant_count <= 20 and floors <= 1:
        return "essential"
    if plant_count <= 60 and floors <= 3:
        return "growth"
    return "premium"


def adjusted_delivery(planned_delivery, input_due, input_received):
    """If the client sends access or files late, delivery moves by the
    same number of days. Agreed in the contract, so no argument later."""
    late_days = max(0, (input_received - input_due).days)
    return planned_delivery + timedelta(days=late_days), late_days


def approval_missing(client, invoice):
    """An invoice the paying person can approve without asking questions
    needs these fields. Returns what is still missing."""
    required = {
        "approver": client.get("approver"),
        "payer": client.get("payer"),
        "payment_run_day": client.get("payment_run_day"),
        "po_number": invoice.get("po_number"),
        "amount": invoice.get("amount"),
        "due_date": invoice.get("due_date"),
        "work_summary": invoice.get("work_summary"),
    }
    return [k for k, v in required.items() if v in (None, "", 0)]


def reminder_schedule(due):
    labels = {-3: "Friendly heads-up", 0: "Due today", 7: "One week late",
              14: "Two weeks late, pause new work", 30: "Final notice"}
    return [{"date": due + timedelta(days=o), "offset": o, "label": labels[o]}
            for o in REMINDER_OFFSETS]


def invoice_state(amount, due, today, paid_amount=0):
    balance = round(amount - paid_amount, 2)
    days_late = max(0, (today - due).days)
    late_fee = round(balance * LATE_FEE_PCT_PER_MONTH / 100 * days_late / 30, 2) if balance > 0 else 0
    if balance <= 0:
        status = "paid"
    elif days_late == 0:
        status = "open"
    elif days_late < 14:
        status = "late"
    else:
        status = "overdue, pause new work"
    return {"balance": balance, "days_late": days_late,
            "late_fee": late_fee, "status": status}


def revision_quote(rounds_used):
    """Two rounds included. Extra rounds are priced before the work."""
    extra = max(0, rounds_used - REVISIONS_INCLUDED)
    return {"included": REVISIONS_INCLUDED, "extra_rounds": extra,
            "extra_cost": extra * EXTRA_REVISION_RATE}


def build_contract(client_name, tier_key, install_price, deposit,
                   start, delivery, input_due):
    """The 8-part agreement. Every number and date is checked first."""
    tier = TIERS[tier_key]
    if deposit <= 0 or deposit >= install_price:
        raise ValueError("deposit must be part of the price, paid before work starts")
    if delivery <= start:
        raise ValueError("delivery must be after the start date")
    if input_due > delivery:
        raise ValueError("client inputs are due before delivery")
    balance = install_price - deposit
    not_included = ", ".join(tier["not_included"]).lower()
    included = "; ".join(tier["included"]).lower()
    return f"""SERVICE AGREEMENT

1. Parties: VerdantCare Office Plants ("VerdantCare") and {client_name} ("Client").
2. Scope: Indoor plant installation plus the {tier['name']} plan: {included}.
   Not included: {not_included}. Anything not listed is quoted separately.
3. Timeline: Work starts {start.isoformat()}. Installation delivery {delivery.isoformat()}.
   Client provides access and floor plan by {input_due.isoformat()}. If they arrive
   late, delivery moves by the same number of days.
4. Payment: Installation price ${install_price}. Deposit ${deposit} before work
   starts. Balance ${balance} due within 15 days of delivery. {tier['name']} plan
   ${tier['monthly']} a month, invoiced on the 1st. Late balances carry
   {LATE_FEE_PCT_PER_MONTH}% a month, agreed here in advance.
5. Revisions: {REVISIONS_INCLUDED} rounds of layout changes included. Extra rounds
   ${EXTRA_REVISION_RATE} each, agreed in writing before the work starts.
6. Ownership: Plants and installed materials become the Client's after full
   payment. VerdantCare may show photos of the finished work in its portfolio.
7. Ending the contract: Either side can end this agreement with 30 days written
   notice. Client pays for work done up to that point.
8. Signatures: VerdantCare name, signature, date. Client name, signature, date.
"""


def case_study(client_name, yearly_cost, mechanism, measured_result=None):
    """One page: problem, mechanism, result. A result is only printed
    when it was actually measured."""
    result = measured_result or "Measured after the first month: plant losses and staff hours counted again."
    return {
        "problem": f"{client_name} was losing about ${yearly_cost:,.0f} a year to dead "
                   f"plants and staff time spent on plant problems.",
        "mechanism": mechanism,
        "result": result,
    }
